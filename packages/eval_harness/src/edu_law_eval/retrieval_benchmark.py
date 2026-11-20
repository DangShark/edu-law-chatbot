"""Frozen answerable retrieval benchmark using current routing and native baselines.

Only orchestration lives here: sampling, retrieval, scoring and physical calls
remain owned by the existing packages. No answer generation or judge is called.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import ExitStack, contextmanager
from pathlib import Path
from time import monotonic
from typing import Any

import numpy as np
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.standard.index import load_index_config
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.runtime import build_workflow_runtime, load_hierarchical_rag_config

from edu_law_eval.answer_sample import proportional_allocation
from edu_law_eval.baseline_comparison import NativeEncoderBridge, validate_common_profile
from edu_law_eval.baseline_inventory import BaselinePaths, audit_baseline_inventory
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite
from edu_law_eval.development_quality_check import (
    _sample_coverage,
    evidence_requirement_groups,
    load_candidate_cases,
    select_stratified_sample,
)
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.native_baselines import open_native_retrievers
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import (
    METRIC_PROTOCOL_VERSION,
    FinalContextUnit,
    score_retrieval_case,
)

METHODS = ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")
METRICS = ("recallAt5", "mrrAt5", "finalContextRecall")
PROTOCOL = {
    "identity": "T138_RETRIEVAL100_20261016_V1",
    "methods": list(METHODS), "sampleSize": 100, "seed": 20261016,
    "physicalCallCap": 1000, "perCaseCallCap": 10, "deadlineSeconds": 14400,
    "judgeCalls": 0, "generationCalls": 0, "wholeCaseRetry": False,
    "resume": False, "contextBytes": 36000, "nativeCandidateTopK": 100,
    "secondaryNativeTopK": 5, "metricProtocol": METRIC_PROTOCOL_VERSION,
    "approval": "USER_CONFIRMED_20261016_CHAT_ENVELOPE",
    "heldOut": False, "humanReviewed": False,
}


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, value: Any) -> None:
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def freeze_retrieval_sample(
    root: Path, source: Path, output: Path, *, seed: int = 20261016,
) -> dict[str, Any]:
    root, source, output = root.resolve(), source.resolve(), output.resolve()
    if not source.is_relative_to(root) or source.suffix != ".json":
        raise ValueError("Candidate source must be repository JSON")
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Sample must stay under repository tmp")
    cases = load_candidate_cases(source)
    eligible = [c for c in cases if c["caseType"] in GROUNDED_TYPES
                and str(c.get("referenceAnswer", "")).strip() and c.get("evidence")
                and evidence_requirement_groups(c)]
    ids = {c["caseId"] for c in eligible}
    allocation = proportional_allocation(dict(Counter(c["caseType"] for c in eligible)), 100)
    selected, attempt = select_stratified_sample(eligible, seed=seed, allocation=allocation)
    content = (json.dumps(selected, ensure_ascii=False, indent=2) + "\n").encode("utf8")
    manifest = {
        "protocol": PROTOCOL["identity"], "seed": seed, "size": 100,
        "sourcePath": source.relative_to(root).as_posix(), "sourceSha256": _hash(source),
        "sampleSha256": hashlib.sha256(content).hexdigest(), "eligibleCount": len(eligible),
        "allocation": allocation, "selectionAttempt": attempt,
        "coverage": _sample_coverage(selected), "caseIds": [c["caseId"] for c in selected],
        "excluded": [{"caseId": c["caseId"], "caseType": c["caseType"],
                      "reason": "NO_GROUNDED_REFERENCE_EVIDENCE"}
                     for c in cases if c["caseId"] not in ids],
        "selectionPolicy": "Proportional type random; unique families; all styles/forms/years; "
                           ">=8 multi-document; metadata constraints only, never scores",
        "status": "CANDIDATE_UNREVIEWED_DEVELOPMENT_ONLY",
    }
    if output.exists():
        if (not (output / "sample-manifest.json").is_file()
            or json.loads((output / "sample-manifest.json").read_text("utf8")) != manifest
            or (output / "sample.json").read_bytes() != content):
            raise ValueError("Frozen sample inputs differ")
        return manifest
    output.mkdir(parents=True)
    (output / "sample.json").write_bytes(content)
    _write_new(output / "sample-manifest.json", manifest)
    return manifest


class RetrievalBudget(DiagnosticBudget):
    """Reuse physical transport journal/stops, with the separately approved envelope."""

    def __init__(self, directory: Path, *, clock: Callable[[], float] = monotonic):
        super().__init__(directory, "SMOKE", clock=clock)
        self.cap, self.workflow_limit = 1000, 10

    def _check(self) -> None:
        if self.clock() >= self.started + 14400:
            self.stop_reason = "BATCH_DEADLINE"
        if self.stop_reason:
            raise DiagnosticStop(self.stop_reason)

    def reserve(self, role: str, messages: Sequence[ChatMessage]) -> int:
        if role not in ("decision", "planner"):
            self.stop_reason = "DISABLED_ROLE_CALLED"
            raise DiagnosticStop(self.stop_reason)
        return super().reserve(role, messages)


def summarize_benchmark(records: Sequence[Mapping[str, Any]], *, expected: int) -> dict[str, Any]:
    result = {}
    for method in METHODS:
        rows = [r for r in records if r["method"] == method]
        if len(rows) > expected:
            raise ValueError("Duplicate or excess method results")
        stats: dict[str, Any] = {
            "expected": expected, "completed": len(rows), "notRun": expected - len(rows),
            "statusCounts": dict(Counter(r["status"] for r in rows)),
            "allEvidenceFoundCount": sum(
                bool(r.get("score") and r["score"]["finalContextRecall"] == 1) for r in rows
            ),
        }
        for metric in METRICS:
            stats[metric] = sum((r.get("score") or {}).get(metric) or 0 for r in rows) / expected
        stats["meanLatencyMs"] = (
            sum(r.get("elapsedMs", 0) for r in rows) / len(rows) if rows else None
        )
        stats["precisionStatus"] = "INCOMPLETE_RELEVANCE_LABELS"
        result[method] = stats
    return result


def _snapshot(root: Path, paths: BaselinePaths, inventory: Mapping[str, Any],
              sample_dir: Path) -> dict[str, str]:
    config = load_hierarchical_rag_config(root)
    files = [p for name in ("rag_engine", "eval_harness")
             for p in (root / "packages" / name / "src").rglob("*.py")]
    files.extend((root / "configs/retrieval").glob("*.yaml"))
    hybrid = load_index_config(root / "configs/retrieval/standard-v1-3.yaml")
    files.extend((root / hybrid.manifest_path, root / hybrid.clean_tree_path,
                  root / hybrid.index_path / "meta.json",
                  root / config.model_cache_path / "model-manifest.json"))
    # Qdrant local reads preserve SQLite bytes; lock files are process metadata.
    files.extend((root / hybrid.index_path).rglob("*.sqlite"))
    if hybrid.sparse_model_cache_path:
        files.extend(p for p in (root / hybrid.sparse_model_cache_path).rglob("*")
                     if p.is_file() and p.suffix in (".json", ".onnx", ".txt"))
    files.extend(sample_dir.iterdir())
    files.append(root / GOLD_360_V1)
    files.extend(p for p in (root / config.bundle_path).iterdir() if p.is_file())
    files.extend(paths.root / p for p in inventory["fileHashes"])
    files.extend((root / "data/main_data/canonical").glob("*.pdf"))
    return {str(p.resolve()): _hash(p) for p in sorted(set(files)) if p.is_file()}


def _check_inputs(inputs: Mapping[str, str]) -> None:
    if any(not Path(p).is_file() or _hash(Path(p)) != digest for p, digest in inputs.items()):
        raise ValueError("Frozen input drift")


def prepare_benchmark(root: Path, baseline_root: Path, output: Path) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Benchmark artifacts must stay under repository tmp")
    if (output / "freeze.json").exists():
        raise ValueError("Freeze exists; no overwrite")
    sample = freeze_retrieval_sample(
        root, root / GOLD_360_V1, output / "sample",
    )
    paths = BaselinePaths.from_root(baseline_root)
    config = load_hierarchical_rag_config(root)
    inventory = audit_baseline_inventory(paths, root / config.bundle_path / "citation-tree.json")
    freeze = {
        **PROTOCOL, "sampleManifest": sample, "baselineRoot": str(paths.root),
        "activeBundle": config.bundle_path.as_posix(), "baselineInventory": inventory,
        "inputHashes": _snapshot(root, paths, inventory, output / "sample"),
    }
    _write_new(output / "freeze.json", freeze)
    (output / "freeze.sha256").write_text(_hash(output / "freeze.json"), encoding="ascii")
    return freeze


@contextmanager
def open_benchmark_suite(
    root: Path, output: Path, freeze: Mapping[str, Any], environment: Mapping[str, str],
    budget: RetrievalBudget, graph_options: Mapping[str, Any] | None = None,
) -> Iterator[CommonWorkflowSuite]:
    paths = BaselinePaths.from_root(Path(freeze["baselineRoot"]))
    with ExitStack() as resources:
        providers = resources.enter_context(build_query_providers(environment))
        providers = wrap_diagnostic_providers(providers, budget)
        runtime = build_workflow_runtime(root, environment, providers=providers)
        resources.callback(runtime.close)
        if runtime.dense_encoder is None:
            raise ValueError("Pinned encoder required")
        native = resources.enter_context(open_native_retrievers(
            paths, embedder=NativeEncoderBridge(runtime.dense_encoder), repository_root=root,
            log_path=output / "native-unused.jsonl", graph_options=graph_options,
        ))
        chunks = [json.loads(line) for line in
                  (paths.dense_index / "chunks.jsonl").read_text("utf8").splitlines() if line]
        tree_path = root / freeze["activeBundle"] / "citation-tree.json"
        tree = json.loads(tree_path.read_text("utf8"))
        bridge = CanonicalChunkBridge(
            chunks=chunks, sources=runtime.sources,
            node_ids=[n["nodeId"] for d in tree["documents"] for n in d["nodes"]],
        )
        if bridge.audit()["unmappedChunkIds"]:
            raise ValueError("Unmapped native chunks")
        yield CommonWorkflowSuite(
            native=native, bridge=bridge, adaptive=runtime.workflow,
            decision=AsyncChatAdapter(providers.decision), fast=AsyncChatAdapter(providers.fast),
            deep=AsyncChatAdapter(providers.deep), context_bytes=36000,
        )


async def collect_retrieval(
    suite: CommonWorkflowSuite, method: str, question: str, case_id: str,
) -> dict[str, Any]:
    """No gold enters the runtime. Native metrics retain native chunk IDs/text."""
    workflow = suite.adaptive if method == "ADAPTIVE" else suite.workflows[method]
    if method != "ADAPTIVE":
        preparer = suite.preparers[method]
        preparer.raw_hits, preparer.selected_hits = (), ()
    result = await workflow.retrieve(
        question, QuestionContext(), request_id=f"t138-{case_id}-{method}",
        **({"hybrid_only": True} if method != "ADAPTIVE" else {}),
    )
    trace = result.trace.model_dump(mode="json", by_alias=True)
    raw: list[dict[str, Any]] = []
    if method == "ADAPTIVE":
        units = visible_context(result.evidence, suite.bridge.sources)
    else:
        preparer = suite.preparers[method]
        units = suite.bridge.metric_units(preparer.selected_hits)
        if result.status == "ERROR":
            units = ()
        raw = [dict(chunkId=h.chunk_id, text=h.text, score=h.score, metadata=h.metadata)
               for h in preparer.raw_hits]
    return {
        "caseId": case_id, "method": method, "status": result.status,
        "errorCode": result.error_code, "trace": trace,
        "metricContext": [u.model_dump(mode="json", by_alias=True) for u in units],
        "evidence": [e.model_dump(mode="json", by_alias=True) for e in result.evidence],
        "candidateIds": list(result.candidate_ids), "rawNativeCandidates": raw,
        "textBytes": sum(len(e.text.encode("utf8")) for e in result.evidence),
        "diagnostics": result.diagnostics,
    }


def _read_freeze(output: Path) -> dict[str, Any]:
    if _hash(output / "freeze.json") != (output / "freeze.sha256").read_text("ascii"):
        raise ValueError("Freeze manifest drift")
    freeze: dict[str, Any] = json.loads((output / "freeze.json").read_text("utf8"))
    if any(freeze.get(key) != value for key, value in PROTOCOL.items()):
        raise ValueError("Protocol differs from approved envelope")
    _check_inputs(freeze["inputHashes"])
    return freeze


async def preflight_benchmark(root: Path, output: Path,
                              environment: Mapping[str, str]) -> dict[str, Any]:
    """Validate factories/indexes/bridge and exercise three native paths, zero network."""
    root, output = root.resolve(), output.resolve()
    freeze = _read_freeze(output)
    profile = validate_common_profile(environment)
    budget = RetrievalBudget(output / "preflight-budget")
    cases = json.loads((output / "sample/sample.json").read_text("utf8"))
    records = []
    with open_benchmark_suite(root, output, freeze, environment, budget) as suite:
        bridge = suite.bridge.audit()
        for method in METHODS[:-1]:
            # No active budget: any accidental LLM call is rejected before transport.
            row = await collect_retrieval(suite, method, cases[0]["question"], cases[0]["caseId"])
            if row["status"] != "READY" or not row["evidence"] or budget.calls:
                raise ValueError("Native offline preflight failed")
            records.append(row)
    _check_inputs(freeze["inputHashes"])
    receipt = {
        "status": "PASS_OFFLINE_ONLY", "physicalCalls": budget.calls,
        "freezeSha256": _hash(output / "freeze.json"), "queryProfile": profile,
        "bridgeAudit": bridge, "nativeProbes": records,
    }
    _write_new(output / "preflight.json", receipt)
    return receipt


def export_report(output: Path, freeze: Mapping[str, Any], records: list[dict[str, Any]],
                  *, stop: str | None, calls: int, drift: bool = False) -> dict[str, Any]:
    cases = json.loads((output / "sample/sample.json").read_text("utf8"))
    stats = summarize_benchmark(records, expected=100)
    by_type = {kind: summarize_benchmark(
        [r for r in records if r["caseType"] == kind], expected=count,
    ) for kind, count in freeze["sampleManifest"]["allocation"].items()}
    by_year = {}
    for year in (2010, 2014, 2022):
        ids = {c["caseId"] for c in cases
               if year in c["applicability"]["requestedRegulationYears"]}
        by_year[str(year)] = summarize_benchmark(
            [r for r in records if r["caseId"] in ids], expected=len(ids),
        )
    paired: dict[str, Any] = {}
    keyed = {(r["caseId"], r["method"]): r for r in records}
    rng = np.random.default_rng(20261016)
    if len(records) == 400 and not drift:
        for method in METHODS[:-1]:
            paired[method] = {}
            for metric in METRICS:
                delta = np.array([
                    ((keyed[(c["caseId"], "ADAPTIVE")].get("score") or {}).get(metric) or 0)
                    - ((keyed[(c["caseId"], method)].get("score") or {}).get(metric) or 0)
                    for c in cases
                ])
                boot = delta[rng.integers(0, 100, size=(10000, 100))].mean(axis=1)
                paired[method][metric] = {
                    "adaptiveMinusBaseline": float(delta.mean()),
                    "ci95": np.quantile(boot, [.025, .975]).tolist(),
                    "wins": int((delta > 0).sum()), "losses": int((delta < 0).sum()),
                    "ties": int((delta == 0).sum()),
                }
    native = {method: {
        metric: sum((r.get("nativeTop5Score") or {}).get(metric) or 0
                    for r in records if r["method"] == method) / 100
        for metric in METRICS
    } for method in METHODS[:-1]}
    summary = {
        "protocol": PROTOCOL,
        "status": "COMPLETE" if len(records) == 400 and not stop else "INCOMPLETE",
        "stopReason": stop, "inputDrift": drift, "physicalCalls": calls,
        "overall": stats, "byType": by_type, "byRequestedYear": by_year,
        "secondaryNativeTop5": native, "pairedBootstrap": paired,
        "initialRoutes": dict(Counter(r["trace"].get("initialRoute") for r in records
                                      if r["method"] == "ADAPTIVE")),
        "errors": [{"caseId": r["caseId"], "method": r["method"], "errorCode": r["errorCode"]}
                   for r in records if r["status"] == "ERROR"],
    }
    _write_new(output / "summary.json", summary)
    with (output / "results.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        columns = ["caseId", "caseType", "question", "method", "status", "errorCode",
                   *METRICS, "elapsedMs", "textBytes", "providerCallCount"]
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in records:
            writer.writerow({
                **{k: row.get(k) for k in columns if k not in METRICS},
                **{k: (row.get("score") or {}).get(k, 0) for k in METRICS},
                "providerCallCount": row["trace"].get("providerCallCount", 0),
            })
    lines = [
        "# Báo cáo đánh giá retrieval — 100 câu ngẫu nhiên phân tầng", "",
        f"Ngày 16/10/2026. Trạng thái: **{summary['status']}**. Physical Qwen calls: **{calls}**; "
        "judge/generation: **0/0**.", "",
        "## Mẫu và điều kiện đo", "",
        "Nguồn gold-300-candidates-v1.json: 268 câu có đáp án/evidence, loại 32 câu thiếu "
        "evidence (11 clarification, 21 insufficient). Lấy 100 câu: 29 trực tiếp, 22 tổng hợp/"
        "so sánh, 49 tình huống/tính toán; seed 20261016, không trùng question family. "
        "Mẫu chọn trước khi chạy; giữ nguyên nội dung nguồn.", "",
        "Coverage mẫu: "
        f"`{json.dumps(freeze['sampleManifest']['coverage'], ensure_ascii=False)}`.", "",
        f"Adaptive dùng runtime LEGACY, LLM router thật, Qwen3.5-4B/EmpirioLabs temperature=0, "
        f"thinking/web OFF, index `{freeze['activeBundle']}`, pinned AITeamVN 2048. "
        "Dừng ở public workflow.retrieve, gồm clarification/router/planner/selection hiện hành; "
        "không sinh đáp án, verifier hoặc judge. Không ép route và không ghép nhánh theo gold.", "",
        "B1/B2/B3 dùng retriever native từ D:/base_line_KLTN và citation bridge hiện có. "
        "B1/B2 cùng chunk store/embedding; B3 là entity graph traversal, không là nhánh "
        "Hierarchy của Adaptive. Bảng chính dùng adapter đang có: top100 candidates → lọc "
        "scope bằng question analyzer → document-balanced whole chunks, cùng budget 36.000 UTF-8 "
        "bytes; không canonical text expansion/rerank/fallback. Chunk và legal-family khác đơn vị, "
        "cùng top5 không có nghĩa cùng lượng text. Bảng native top5 bên dưới giữ cấu hình top_k=5 "
        "gốc, không scope/packing; không trộn hai điều kiện.", "",
        "## Kết quả chính — selected context", "",
        "| Phương pháp | Recall@5 | MRR@5 | Final-context recall | "
        "Đủ toàn bộ căn cứ | Lỗi | Chưa chạy |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method, s in stats.items():
        lines.append(f"| {method} | {s['recallAt5']:.4f} | {s['mrrAt5']:.4f} | "
                     f"{s['finalContextRecall']:.4f} | {s['allEvidenceFoundCount']}/100 | "
                     f"{s['statusCounts'].get('ERROR', 0)} | {s['notRun']} |")
    lines.extend(["", "Recall@5 là tỷ lệ nhóm yêu cầu evidence được đáp ứng bởi 5 unit đầu; "
                  "MRR@5 là nghịch đảo vị trí unit chứa căn cứ liên quan đầu tiên; "
                  "Final-context recall tính trên toàn bộ context đã chọn. Chỉ credit nguồn/"
                  "fragments thực sự hiện trong text theo scorer 2.2, "
                  "không credit node ID đơn thuần. "
                  "Mỗi câu có trọng số bằng nhau. ERROR/clarification/abstention không có context "
                  "nhận 0, không loại khỏi mẫu số100. Nếu INCOMPLETE, NOT_RUN hiển thị riêng và "
                  "điểm /100 chỉ là lower bound, không là phép đo đầy đủ.", "",
                  "Precision@5 **INCOMPLETE** vì chưa có relevance labels đầy đủ cho những unit "
                  "ngoài gold; không tự gán chúng là không liên quan.", "",
                  "## Theo loại câu hỏi", "",
                  "| Loại | N | Phương pháp | Recall@5 | MRR@5 | Final-context recall |",
                  "|---|---:|---|---:|---:|---:|"])
    for kind, methods in by_type.items():
        for method, s in methods.items():
            lines.append(f"| {kind} | {s['expected']} | {method} | {s['recallAt5']:.4f} | "
                         f"{s['mrrAt5']:.4f} | {s['finalContextRecall']:.4f} |")
    lines.extend(["", "## Đối chứng native top5", "",
                  "| Phương pháp | Recall@5 | MRR@5 |", "|---|---:|---:|"])
    for method, s in native.items():
        lines.append(f"| {method} | {s['recallAt5']:.4f} | {s['mrrAt5']:.4f} |")
    lines.extend(["", "## So sánh cặp Adaptive trừ baseline", "",
                  "Bootstrap paired 10.000 lần, seed20261016; CI95% descriptive, không điều chỉnh "
                  "multiple comparisons; mẫu development có exposure, "
                  "không suy causal/legal superiority.",
                  "", "| Baseline | Metric | Delta | CI95% | Thắng / thua / hòa |",
                  "|---|---|---:|---|---|"])
    for method, metrics in paired.items():
        for metric, s in metrics.items():
            lo, hi = s["ci95"]
            lines.append(f"| {method} | {metric} | {s['adaptiveMinusBaseline']:+.4f} | "
                         f"[{lo:+.4f}, {hi:+.4f}] | {s['wins']} / {s['losses']} / {s['ties']} |")
    lines.extend(["", "## Giới hạn và kiểm chứng", "",
                  f"Router ban đầu: `{json.dumps(summary['initialRoutes'])}`. "
                  f"Stop reason: `{stop}`. Input drift: `{drift}`.", "",
                  "Các candidate vẫn CANDIDATE_UNREVIEWED; unique families trong mẫu không làm "
                  "mẫu thành held-out. Retrieval coverage không chứng minh đáp án đúng pháp lý, "
                  "không đóng quality gate T109/T116 hoặc mở T137. Không đổi runtime/defaults/gold/"
                  "scorer để nâng điểm. Cần human/source review và held-out protocol riêng "
                  "để kết luận cuối.", "",
                  "Artifact: [mẫu](sample/sample.json), "
                  "[manifest mẫu](sample/sample-manifest.json), "
                  "[freeze](freeze.json), [raw cases](live/cases.jsonl), "
                  "[physical calls](live/budget/attempts.jsonl), [CSV](results.csv), "
                  "[JSON đầy đủ, gồm breakdown theo năm](summary.json).",
                  "", f"Source SHA256: `{freeze['sampleManifest']['sourceSha256']}`.",
                  f"Sample SHA256: `{freeze['sampleManifest']['sampleSha256']}`.", ""])
    (output / "report.md").write_text("\n".join(lines), encoding="utf8")
    return summary


async def run_benchmark(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Output must be under repository tmp")
    freeze = _read_freeze(output)
    preflight = json.loads((output / "preflight.json").read_text("utf8"))
    if (preflight.get("status") != "PASS_OFFLINE_ONLY"
        or preflight.get("freezeSha256") != _hash(output / "freeze.json")
        or preflight.get("physicalCalls") != 0):
        raise ValueError("Offline preflight required before live reservation")
    validate_common_profile(environment)
    live = output / "live"
    live.mkdir(exist_ok=False)
    budget = RetrievalBudget(live / "budget")
    records: list[dict[str, Any]] = []
    stop = None
    drift = False
    try:
        with open_benchmark_suite(root, live, freeze, environment, budget) as suite:
            bridge, native = suite.bridge, suite.native
            _write_new(live / "bridge-audit.json", bridge.audit())
            cases = json.loads((output / "sample/sample.json").read_text("utf8"))
            # Recheck mutable code/config each case; full large artifact hashes pre/post.
            small_inputs = {p: h for p, h in freeze["inputHashes"].items()
                            if Path(p).suffix in (".py", ".yaml") or "sample" in p}
            for case in cases:
                _check_inputs(small_inputs)
                for method in METHODS:
                    budget.begin(case["caseId"], method)
                    before = budget.calls
                    started = monotonic()
                    record = await collect_retrieval(
                        suite, method, case["question"], case["caseId"],
                    )
                    retrieval_elapsed_ms = (monotonic() - started) * 1000
                    budget.end()
                    # Gold crosses the retrieval boundary only here.
                    groups = evidence_requirement_groups(case)
                    record["score"] = None if record["status"] == "ERROR" else score_retrieval_case(
                        groups,
                        [FinalContextUnit.model_validate(u) for u in record["metricContext"]],
                    ).model_dump(mode="json", by_alias=True)
                    if method != "ADAPTIVE":
                        secondary_started = monotonic()
                        hits = native.retrieve(method, case["question"], top_k=5)
                        record["nativeTop5Context"] = [u.model_dump(mode="json", by_alias=True)
                                                      for u in bridge.metric_units(hits)]
                        record["nativeTop5Score"] = score_retrieval_case(
                            groups, bridge.metric_units(hits),
                        ).model_dump(mode="json", by_alias=True)
                        record["secondaryNativeElapsedMs"] = (
                            monotonic() - secondary_started
                        ) * 1000
                    record.update(caseType=case["caseType"], question=case["question"],
                                  elapsedMs=retrieval_elapsed_ms,
                                  physicalCalls=budget.calls - before)
                    if method != "ADAPTIVE" and budget.calls != before:
                        raise ValueError("Native baseline unexpectedly called LLM")
                    append_receipt(live / "cases.jsonl", record)
                    records.append(record)
                    print(f"{len(records)}/400 {case['caseId']} {method} "
                          f"{record['status']} calls={budget.calls}", flush=True)
                    if budget.stop_reason:
                        raise DiagnosticStop(budget.stop_reason)
                    budget._check()
    except (DiagnosticStop, ValueError, OSError) as exc:
        stop = budget.stop_reason or type(exc).__name__
        if isinstance(exc, ValueError) and "drift" in str(exc).lower():
            drift = True
    finally:
        try:
            _check_inputs(freeze["inputHashes"])
        except ValueError:
            drift, stop = True, "INPUT_DRIFT"
        _write_new(live / "counter.json", {"calls": budget.calls, "stopReason": stop,
                                          "elapsedSeconds": monotonic() - budget.started})
        summary = export_report(output, freeze, records, stop=stop, calls=budget.calls, drift=drift)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "preflight", "run"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--baseline-root", type=Path, default=Path("D:/base_line_KLTN"))
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if args.mode == "prepare":
        frozen = prepare_benchmark(root, args.baseline_root, args.output_dir)
        print(json.dumps({"sample": frozen["sampleManifest"]["coverage"],
                          "bundle": frozen["activeBundle"]}, ensure_ascii=True))
        return
    if args.mode == "run" and not args.confirm_live_api:
        raise SystemExit("run requires --confirm-live-api and approved T138 envelope")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; never inspect/log credentials.
    if args.mode == "preflight":
        result = asyncio.run(preflight_benchmark(root, args.output_dir, dict(os.environ)))
    else:
        result = asyncio.run(run_benchmark(root, args.output_dir, dict(os.environ)))
    print(json.dumps({"status": result["status"], "calls": result["physicalCalls"]}))


if __name__ == "__main__":
    main()
