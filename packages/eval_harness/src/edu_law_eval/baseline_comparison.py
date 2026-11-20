"""Serial, protocol-gated COMMON_WORKFLOW comparison; judgment is a later stage."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatSettings
from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.standard.embeddings import DenseEncoder
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.runtime import build_workflow_runtime, load_hierarchical_rag_config
from numpy.typing import NDArray

from edu_law_eval import retrieval_scoring
from edu_law_eval.answer_judge import JUDGE_PROMPT_SHA256
from edu_law_eval.baseline_inventory import (
    ENCODER_CONTRACT,
    BaselinePaths,
    audit_baseline_inventory,
)
from edu_law_eval.benchmark_paths import resolve_recorded_path
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.common_baseline_workflow import (
    COMMON_WORKFLOW_PROFILE,
    CommonWorkflowSuite,
    run_common_case,
)
from edu_law_eval.development_protocol import validate_run_pairs
from edu_law_eval.development_quality_check import evidence_requirement_groups, load_candidate_cases
from edu_law_eval.native_baselines import open_native_retrievers
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.retrieval_scoring import (
    FinalContextUnit,
    RetrievalCaseScore,
    score_retrieval_case,
    summarize_retrieval,
)

_ROLES = {
    "decision": 1024,
    "fast": 8192,
    "deep": 16384,
    "planner": 1024,
    "rerank": 2048,
    "support": 4096,
}


class ComparisonWriter(Protocol):
    def __call__(self, *, repository_root: Path, output_dir: Path,
                 suite: CommonWorkflowSuite, cases: Sequence[Mapping[str, Any]],
                 manifest: Mapping[str, Any]) -> Awaitable[dict[str, Any]]: ...


@dataclass(frozen=True)
class ComparisonHooks:
    """Additive execution policy; no replacement of retrieval or common agents."""

    transform_providers: Callable[[QueryProviders], QueryProviders]
    writer: ComparisonWriter


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_frozen_common_protocol(root: Path, protocol: Path) -> dict[str, Any]:
    root, protocol = root.resolve(), protocol.resolve()
    if not protocol.is_relative_to(root / "tmp"):
        raise ValueError("Frozen protocol must be a repository tmp directory")
    lock = json.loads((protocol / "protocol-manifest.json").read_text(encoding="utf-8"))
    source = resolve_recorded_path(root, lock["sourcePath"]).resolve()
    if (
        not source.is_relative_to(root)
        or source.suffix != ".json"
        or source.name.startswith(".env")
    ):
        raise ValueError("Invalid frozen dataset source path")
    if lock["schemaVersion"] != "development-protocol-lock-v1" or any(
        _digest(path) != lock[key]
        for path, key in (
            (source, "sourceSha256"),
            (protocol / "sample/sample.json", "sampleSha256"),
            (protocol / "protocol.md", "protocolSha256"),
        )
    ):
        raise ValueError("Frozen source/sample/protocol drift")
    if _digest(Path(retrieval_scoring.__file__)) != lock["scorerSha256"]:
        raise ValueError("Frozen scorer drift")
    if lock["judgePromptSha256"] != JUDGE_PROMPT_SHA256:
        raise ValueError("Frozen judge prompt drift")
    if lock["answerStage"] != "POST_VERIFIER" or lock["secondaryAnswerStage"] != "PRE_VERIFIER":
        raise ValueError("Frozen answer stages differ")
    if lock.get("commonWorkflowProfile") != COMMON_WORKFLOW_PROFILE:
        raise ValueError("Frozen common condition differs; freeze a new reviewed protocol")
    return dict(lock)


def _inputs_unchanged(manifest: Mapping[str, Any]) -> bool:
    return all(
        not Path(path).name.startswith(".env")
        and Path(path).is_file()
        and _digest(Path(path)).casefold() == expected.casefold()
        for path, expected in manifest.get("inputHashes", {}).items()
    )


def validate_common_profile(environment: Mapping[str, str]) -> dict[str, Any]:
    if environment.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS":
        raise ValueError("Common comparison requires EMPIRIOLABS")
    for key, expected in (
        ("HIERARCHICAL_RAG_SELECTION_POLICY", "FUSED"),
        ("HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE", "DISABLED"),
        ("RETRIEVAL_RERANKER", "DISABLED"),
        ("HIERARCHICAL_RAG_SUPPORT_MODE", "DISABLED"),
        ("EDU_LAW_MODAL_ENABLED", "0"),
    ):
        if environment.get(key, expected) != expected:
            raise ValueError("Comparison experiments must remain frozen/disabled")
    try:
        budgets = {
            role: int(environment.get(f"EMPIRIOLABS_{role.upper()}_MAX_TOKENS", str(default)))
            for role, default in _ROLES.items()
        }
        timeout = float(environment.get("EMPIRIOLABS_TIMEOUT_SECONDS", "240"))
    except ValueError:
        raise ValueError("Invalid common query profile") from None
    if budgets != _ROLES or timeout != 240:
        raise ValueError("Query budgets differ from the frozen common profile")
    settings = EmpirioLabsChatSettings.from_mapping(environment, max_tokens=1024)
    return {
        "provider": "EMPIRIOLABS",
        "model": settings.model,
        "revision": "UNKNOWN",
        "temperature": 0,
        "thinking": False,
        "webSearch": False,
        "maxTokens": budgets,
        "timeoutSeconds": timeout,
        "transportRetries": 0,
        "contextBytes": 36000,
    }


class NativeEncoderBridge:
    """Reuse the hash-validated runtime encoder; no second model or native download."""

    model_name = ENCODER_CONTRACT["embedding_model"]
    revision = ENCODER_CONTRACT["embedding_revision"]
    dimension = 1024
    query_prefix = passage_prefix = ""
    max_sequence_length = 2048

    def __init__(self, encoder: DenseEncoder) -> None:
        if encoder.model_name != self.model_name:
            raise ValueError("Native and Adaptive encoder identities differ")
        self.encoder = encoder

    def encode_query(self, text: str) -> NDArray[np.float32]:
        vector: NDArray[np.float32] = np.asarray(self.encoder.embed_query(text), dtype=np.float32)
        if vector.shape != (1024,) or not np.isfinite(vector).all():
            raise ValueError("Native encoder returned invalid query vector")
        return vector


def _append(path: Path, record: Mapping[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _write_new(path: Path, value: Mapping[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


async def write_common_comparison(
    *,
    repository_root: Path,
    output_dir: Path,
    suite: CommonWorkflowSuite,
    cases: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any],
) -> dict[str, Any]:
    """No resume/retry/best-of: interrupted inputs remain in their original folder."""
    root, output = repository_root.resolve(), output_dir.resolve()
    if not output.is_relative_to(root / "tmp") or output == root / "tmp":
        raise ValueError("Comparison output must be a run directory under tmp")
    if output.exists():
        raise ValueError("Use a new output directory; existing runs are immutable")
    if not _inputs_unchanged(manifest):
        raise ValueError("Frozen comparison inputs drifted before execution")
    pairs = [(method, str(case["caseId"])) for case in cases for method in suite.methods]
    if not cases or tuple(manifest["methods"]) != suite.methods:
        raise ValueError("Comparison methods differ from the frozen protocol")
    validate_run_pairs(manifest, pairs)
    groups_by_case = {
        str(case["caseId"]): evidence_requirement_groups(case)
        if case["caseType"] in GROUNDED_TYPES
        else ()
        for case in cases
    }
    if any(
        not groups_by_case[str(case["caseId"])]
        for case in cases
        if case["caseType"] in GROUNDED_TYPES
    ):
        raise ValueError("Grounded comparison cases require evidence groups")
    output.mkdir(parents=True)
    _write_new(output / "manifest.json", manifest)
    records = []
    for case in cases:
        for method in suite.methods:
            case_id = str(case["caseId"])
            _append(
                output / "attempts.jsonl", {"caseId": case_id, "method": method, "event": "START"}
            )
            record = await run_common_case(
                suite,
                method=method,
                question=str(case["question"]),
                context=QuestionContext(),
                request_id=f"common-{case_id}-{method}",
            )
            # Gold/reference crosses the scoring boundary only AFTER the workflow.
            groups = groups_by_case[case_id]
            score = score_retrieval_case(
                groups,
                [FinalContextUnit.model_validate(unit) for unit in record["metricContext"]],
                evaluate_precision=True,
            )
            record.update(
                caseId=case_id,
                caseType=case["caseType"],
                retrievalScore=score.model_dump(mode="json", by_alias=True),
            )
            if method != "ADAPTIVE":
                raw_units = suite.bridge.metric_units(suite.preparers[method].raw_hits)
                record["rawNativeRetrievalScore"] = score_retrieval_case(
                    groups,
                    raw_units,
                    evaluate_precision=True,
                ).model_dump(mode="json", by_alias=True)
            _append(output / "cases.jsonl", record)
            for item in prepare_common_judge_inputs(record, case):
                _append(
                    output / "judge-inputs.jsonl",
                    {
                        "caseId": case_id,
                        "method": method,
                        "stage": item.stage.value,
                        "input": item.model_dump(mode="json", by_alias=True),
                    },
                )
            _append(
                output / "attempts.jsonl",
                {
                    "caseId": case_id,
                    "method": method,
                    "event": "FINISH",
                    "responseType": record["postVerifier"]["response"]["type"],
                },
            )
            records.append(record)
    validate_run_pairs(manifest, [(record["method"], record["caseId"]) for record in records])
    methods: dict[str, Any] = {}
    for method in suite.methods:
        selected = [record for record in records if record["method"] == method]
        methods[method] = {
            "caseCount": len(selected),
            "workflowErrorCaseIds": [
                record["caseId"]
                for record in selected
                if record["postVerifier"]["response"]["type"] == "ERROR"
            ],
            "retrieval": summarize_retrieval(
                [RetrievalCaseScore.model_validate(record["retrievalScore"]) for record in selected]
            ).model_dump(mode="json", by_alias=True),
        }
    errors = sum(len(value["workflowErrorCaseIds"]) for value in methods.values())
    report = {
        "schemaVersion": "common-baseline-comparison-v1",
        "status": "MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS" if errors else "GENERATION_COMPLETE",
        "expectedPairs": len(pairs),
        "completedPairs": len(records),
        "methods": methods,
        "judgeStatus": "NOT_SCORED",
        "legalReview": "NOT_PERFORMED",
    }
    report["inputIntegrity"] = "PASS" if _inputs_unchanged(manifest) else "CHANGED"
    if report["inputIntegrity"] != "PASS":
        report["status"] = "INPUTS_CHANGED_DO_NOT_COMPARE"
    _write_new(output / "report.json", report)
    return report


async def run_native_baseline_comparison(
    *,
    repository_root: Path,
    baseline_root: Path,
    protocol_dir: Path,
    output_dir: Path,
    environment: Mapping[str, str],
    confirm_live_api: bool,
    protocol_reviewed: bool,
    hooks: ComparisonHooks | None = None,
) -> dict[str, Any]:
    """Operator CLI boundary. No dotenv, cloud deployment, judge or baseline writes."""
    if not confirm_live_api or not protocol_reviewed:
        raise ValueError("Live opt-in and T110C protocol review are required")
    root = repository_root.resolve()
    output = output_dir.resolve()
    if not output.is_relative_to(root / "tmp") or output == root / "tmp" or output.exists():
        raise ValueError("Use a new comparison output directory under tmp")
    protocol = protocol_dir.resolve()
    lock_file = protocol / "protocol-manifest.json"
    lock = load_frozen_common_protocol(root, protocol)
    sample = protocol / "sample/sample.json"
    profile = validate_common_profile(environment)
    for key in (
        "provider",
        "model",
        "temperature",
        "thinking",
        "webSearch",
        "maxTokens",
        "timeoutSeconds",
        "transportRetries",
        "contextBytes",
    ):
        if profile[key] != lock["queryProfile"][key]:
            raise ValueError("Actual query profile differs from frozen protocol")
    cases = load_candidate_cases(sample)
    validate_run_pairs(
        lock,
        [(method, str(case["caseId"])) for case in cases for method in CommonWorkflowSuite.methods],
    )
    paths = BaselinePaths.from_root(baseline_root)
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    inventory = audit_baseline_inventory(paths, tree_path)
    config = load_hierarchical_rag_config(root)
    if config.context_bytes != profile["contextBytes"]:
        raise ValueError("Adaptive context budget differs from common profile")
    if _digest(tree_path) != _digest(root / config.bundle_path / "citation-tree.json"):
        raise ValueError("Adaptive and native bridge canonical Trees differ")
    with ExitStack() as resources:
        providers = resources.enter_context(build_query_providers(environment))
        if hooks is not None:
            providers = hooks.transform_providers(providers)
        runtime = build_workflow_runtime(root, environment, providers=providers)
        resources.callback(runtime.close)
        if runtime.dense_encoder is None:
            raise ValueError("Comparison requires the pinned runtime encoder")
        native = resources.enter_context(
            open_native_retrievers(
                paths,
                embedder=NativeEncoderBridge(runtime.dense_encoder),
                repository_root=root,
                log_path=root / "tmp/t115/native-logger-unused.jsonl",
            )
        )
        chunks = [
            json.loads(line)
            for line in (paths.dense_index / "chunks.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        tree = json.loads(tree_path.read_text(encoding="utf-8"))
        bridge = CanonicalChunkBridge(
            chunks=chunks,
            sources=runtime.sources,
            node_ids=[
                node["nodeId"] for document in tree["documents"] for node in document["nodes"]
            ],
        )
        if bridge.audit()["unmappedChunkIds"]:
            raise ValueError("Native citation bridge has unmapped chunks")
        suite = CommonWorkflowSuite(
            native=native,
            bridge=bridge,
            adaptive=runtime.workflow,
            decision=AsyncChatAdapter(providers.decision),
            fast=AsyncChatAdapter(providers.fast),
            deep=AsyncChatAdapter(providers.deep),
            context_bytes=config.context_bytes,
        )
        source_hashes = {
            path.relative_to(root).as_posix(): _digest(path)
            for package in ("rag_engine", "eval_harness")
            for path in (root / "packages" / package / "src").rglob("*.py")
        }
        bundle_manifest = json.loads(
            (root / config.bundle_path / "manifest.json").read_text(encoding="utf-8")
        )
        inputs = {
            str(root / relative): expected for relative, expected in source_hashes.items()
        } | {
            str(paths.root / relative): expected
            for relative, expected in inventory["fileHashes"].items()
        }
        for path in (
            tree_path,
            sample,
            lock_file,
            protocol / "protocol.md",
            resolve_recorded_path(root, lock["sourcePath"]),
            root / "configs/retrieval/hierarchical-rag-v1.yaml",
            root / "configs/retrieval/standard-v1-3.yaml",
            root / config.bundle_path / "manifest.json",
            root / config.model_cache_path / "model-manifest.json",
        ):
            inputs[str(path)] = _digest(path)
        inputs.update(
            {
                str(root / config.bundle_path / relative): expected
                for relative, expected in bundle_manifest["files"].items()
            }
        )
        inputs.update(
            {
                str(root / relative): expected
                for relative, expected in bundle_manifest["canonicalFiles"].items()
            }
        )
        manifest = {
            "schemaVersion": "common-baseline-run-v1",
            "condition": "COMMON_WORKFLOW",
            "createdAt": datetime.now(UTC).isoformat(),
            "caseIds": lock["caseIds"],
            "methods": list(suite.methods),
            "queryProfile": profile,
            "commonWorkflowProfile": dict(COMMON_WORKFLOW_PROFILE),
            "protocolLockSha256": _digest(lock_file),
            "sampleSha256": _digest(sample),
            "protocolReview": "OPERATOR_ATTESTED_T110C_REVIEW",
            "heldOut": False,
            "humanReviewed": False,
            "baselineInventory": inventory,
            "sourceHashes": source_hashes,
            "inputHashes": inputs,
            "canonicalTreeSha256": _digest(tree_path),
            "bridgeAudit": bridge.audit(),
            "nativeRetrievalTopK": 100,
            "commonGenerationRole": "DEEP_NON_THINKING",
            "generationMaxTokens": profile["maxTokens"]["deep"],
            "nativeAdaptations": [
                "top_k=100 (original final top_k=5); Hybrid candidate breadth=max(20,top_k)",
                "scope filter plus document-balanced whole-chunk UTF-8 budget; "
                "no canonical text replacement",
                "shared clarification/generator/verifier/repair; not legacy baseline generators",
                "B3 remains entity graph traversal, without dense query encoder "
                "or HierarchicalRAG fallback",
            ],
            "answerStages": ["PRE_VERIFIER", "POST_VERIFIER"],
            "judgeStatus": "NOT_SCORED",
            "judgeProfile": lock["judgeProfile"],
            "judgePromptSha256": JUDGE_PROMPT_SHA256,
            "limitations": [
                "Native chunk/family/article units have unequal size",
                "Development only",
                "Mapping/coverage is not human-reviewed legal correctness",
            ],
        }
        writer = hooks.writer if hooks is not None else write_common_comparison
        return await writer(
            repository_root=root, output_dir=output_dir, suite=suite, cases=cases, manifest=manifest
        )
