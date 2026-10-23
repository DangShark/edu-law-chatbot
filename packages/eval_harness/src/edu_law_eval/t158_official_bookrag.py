"""T158: the official BookRAG code on our Tree / Graph / Mapping, on the BookRAG-routed cases.

Question (user, 20/10/2026): is the gap of the BookRAG branch caused by (a) BookRAG not fitting
the legal domain, (b) our graph/mapping, or (c) our own BookRAG branch? The official code
(``sam234990/BookRAG``) runs unmodified on the algorithm layer (``bookrag_official_runtime``)
over our index converted to its data model (``bookrag_official_index``).

Cases: the 360-case benchmark cases whose final route under the best measured configuration
(router V4 + thinking DEEP) was HIERARCHICAL_RAG, read from saved runs (T151 dev/held-out,
T157 Gate A fresh rows, G4 retrieval for the held-out stress set). Only grounded cases run:
the official code has no clarification or abstention step.

Arms (``ARMS``): official ``standard`` end-to-end on Graph v2 (the graph of our branch);
retrieval-only ablations ``wo_graph``/``wo_text`` (their LLM requests equal the standard arm's
and replay from the shared journal); ``standard`` retrieval on Legal Rule Graph v1; and the
official answer agent on the saved context of our branch (separates generation from
retrieval). Our branch is read from the saved rows, never re-run.

Retrieval is scored by the repository scorer (``visible_context`` + ``score_retrieval_case``)
on the official context in pipeline order, plus a quote-visibility variant that is neutral to
unit granularity, applied identically to our saved contexts. Answers use the same pinned
DeepSeek judge as T151; the official answer has no structured citations, so its citation
axis is 0 by construction and conclusion/reasoning are the comparable axes.

T159 E2 (ADR-0111) adds the version-aware rungs ``OFFICIAL_LRG_LABELED`` → ``_VMASK`` →
``_EDIFF`` (``bookrag_official_version``) on the same sample. Their freeze may import the
finished arms and the shared journal of an earlier freeze (``--import-from``), with the hash of
every imported file recorded, so unchanged planner/entity requests replay and step 0 is reused.
An answer longer than the judge input contract is recorded as ``EVALUATION_FAILED`` /
``ANSWER_TOO_LARGE`` (0 points, as the judge already does for ``INPUT_TOO_LARGE``).
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import threading
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval import bookrag_official_index as official_index
from edu_law_eval.answer_judge import (
    AnswerJudge,
    AnswerStage,
    JudgeEvidence,
    JudgeInput,
    JudgeResult,
    JudgeStatus,
)
from edu_law_eval.benchmark_paths import GOLD_360_V1, T140_SPLIT_V1
from edu_law_eval.bookrag_official_runtime import (
    OFFICIAL_COMMIT,
    RERANKER_CACHE,
    RERANKER_FILES,
    RERANKER_REVISION,
    BudgetStop,
    CachedEmbedder,
    CallGate,
    OfficialBookRAG,
    OfficialLLM,
    SharedReranker,
    ensure_reranker,
    load_official,
    ordered_node_ids,
)
from edu_law_eval.bookrag_official_version import (
    Rung,
    VersionAwareOfficialBookRAG,
    load_alignments,
)
from edu_law_eval.development_quality_check import (
    _case_context,
    _expected_behavior,
    _gold_judge_evidence,
    evidence_requirement_groups,
)
from edu_law_eval.diagnostic_budget import append_receipt
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t140_dev_answer import CountedJudgeProvider
from edu_law_eval.t157_bookindex_offline import STRESS_MANIFESTS, stress_categories
from edu_law_eval.version_leakage import (
    applicable_documents,
    first_unique,
    leakage,
    subquery_purity,
    unit_document,
)

DATASET = Path(GOLD_360_V1)
SPLIT = Path(T140_SPLIT_V1)
BUNDLE = Path("data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017")
RULE_GRAPH = Path("data/indexes/legal-rule-graph-v1-20261018")
OURS = "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024"
ANSWER_ROWS = (Path("tmp/t151/dev-v1/run/cases.jsonl"), Path("tmp/t151/heldout-v1/run/cases.jsonl"),
               Path("tmp/t157/live-v1/answers/cases.jsonl"))
G4_RETRIEVAL = Path("tmp/t153/g4-v1/retrieval.jsonl")
T151_SUMMARY = Path("tmp/t151/dev-v1/run-summary.json")
REVISED_AFTER_T151 = frozenset({"pilot-057"})  # T154 gold revision; T157 re-ran it fresh
OFFICIAL_FILES = (
    "Core/rag/gbc_rag.py", "Core/rag/gbc_plan.py", "Core/rag/gbc_retrieval.py",
    "Core/rag/gbc_answer.py", "Core/rag/gbc_utils.py", "Core/rag/base_rag.py",
    "Core/Index/Tree.py", "Core/Index/Graph.py", "Core/provider/rerank.py",
    "Core/prompts/gbc_prompt.py", "Core/utils/utils.py", "Core/utils/table_utils.py",
    "Core/Common/Memory.py", "Core/Common/Message.py", "Core/configs/rag/gbc_config.py")
SOURCES = Path("packages/eval_harness/src/edu_law_eval")
FROZEN = (DATASET, SPLIT, BUNDLE / "citation-tree.json", BUNDLE / "source/graph.json",
          BUNDLE / "source/mapping.json", RULE_GRAPH / "manifest.json", *STRESS_MANIFESTS,
          *ANSWER_ROWS, G4_RETRIEVAL, T151_SUMMARY,
          *(SOURCES / n for n in ("bookrag_official_index.py", "bookrag_official_runtime.py",
                                  "t158_official_bookrag.py", "bookrag_official_version.py",
                                  "version_leakage.py")),
          Path("packages/rag_engine/src/edu_law_rag/providers/empiriolabs.py"),
          Path("packages/rag_engine/src/edu_law_rag/workflow/version_plan.py"),
          Path("packages/rag_engine/src/edu_law_rag/workflow/question_scope.py"))
CASE_CAP = 60
# The judge input contract (`JudgeInput.answer`); a longer answer cannot be judged.
ANSWER_LIMIT = int(JudgeInput.model_fields["answer"].metadata[0].max_length)
JUDGE_ATTEMPTS = 2
SAMPLE_SEED = 20261020
# User 20/10: thinking allowed. Free-text answer/synthesis calls think (DEEP profile, budget
# 1024, as our branch generates); JSON planner/entity/section calls do not (T157: planner
# with thinking failed on 11% of cases).
TEXT_PROFILE = "text-think1024"


@dataclass(frozen=True)
class Arm:
    name: str
    graph: str  # "graph-v2" | "lrg-v1"
    variant: str
    answer: bool
    on_ours: bool = False  # official answer agent over our saved context
    rung: Rung | None = None  # T159 E2 version-aware rung (cumulative)


ARMS = {arm.name: arm for arm in (
    Arm("OFFICIAL_LRG_LABELED", "lrg-v1", "standard", answer=True, rung=Rung.LABELED),
    Arm("OFFICIAL_LRG_VMASK", "lrg-v1", "standard", answer=True, rung=Rung.VMASK),
    Arm("OFFICIAL_LRG_EDIFF", "lrg-v1", "standard", answer=True, rung=Rung.EDIFF),
    Arm("OFFICIAL_GV2", "graph-v2", "standard", answer=True),
    Arm("OFFICIAL_GV2_WO_GRAPH", "graph-v2", "wo_graph", answer=False),
    Arm("OFFICIAL_GV2_WO_TEXT", "graph-v2", "wo_text", answer=False),
    Arm("OFFICIAL_LRG", "lrg-v1", "standard", answer=True),
    Arm("OFFICIAL_LRG_WO_GRAPH", "lrg-v1", "wo_graph", answer=False),
    Arm("OFFICIAL_ANSWER_ON_OURS", "graph-v2", "standard", answer=True, on_ours=True),
)}


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _literal(value: Any) -> Any:
    """Saved T151 rows hold some fields as Python reprs."""
    if isinstance(value, str) and value[:1] in "{[(":
        try:
            return ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return value
    return value


def our_rows(root: Path) -> dict[str, dict[str, Any]]:
    """Saved rows of the best measured configuration (V4 + PLAN_SOLVE_V1 + thinking DEEP)."""
    rows: dict[str, dict[str, Any]] = {}
    for path in ANSWER_ROWS:
        for row in _rows(root / path):
            if row["method"] != OURS:
                continue
            if path.parts[1] == "t151" and row["caseId"] in REVISED_AFTER_T151:
                continue
            rows[row["caseId"]] = {k: _literal(v) for k, v in row.items()}
    return rows


def routed_cases(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Dataset cases whose saved final route was HIERARCHICAL_RAG, with the route source."""
    rows = our_rows(root)
    source: dict[str, str] = {}
    for case_id, row in rows.items():
        if (row.get("workflowResponse") or {}).get("route") == "HIERARCHICAL_RAG":
            source[case_id] = "ANSWER_ROW"
    for record in _rows(root / G4_RETRIEVAL):
        if record["method"] == "ADAPTIVE_V4" and record["caseId"] not in rows \
                and record["initialRoute"] == "HIERARCHICAL_RAG":
            source[record["caseId"]] = "G4_RETRIEVAL"
    cases = json.loads((root / DATASET).read_text("utf-8"))
    return [c for c in cases if c["caseId"] in source], source


def stratified_sample(root: Path, size: int) -> list[str]:
    """Seeded sample of grounded routed cases that have a saved answer of our branch.

    Proportional to case type (stress cases form their own stratum), largest remainders.
    """
    cases, _ = routed_cases(root)
    ours = our_rows(root)
    stress = stress_categories(root)
    pool = [c for c in cases if c["caseType"] in GROUNDED_TYPES and c["caseId"] in ours]
    strata: dict[str, list[str]] = defaultdict(list)
    for case in pool:
        strata["STRESS" if case["caseId"] in stress else str(case["caseType"])].append(
            str(case["caseId"]))
    quota = {k: size * len(v) / len(pool) for k, v in strata.items()}
    counts = {k: int(q) for k, q in quota.items()}
    for key in sorted(quota, key=lambda k: counts[k] - quota[k])[:size - sum(counts.values())]:
        counts[key] += 1

    def rank(case_id: str) -> str:
        return hashlib.sha256(f"{SAMPLE_SEED}:{case_id}".encode()).hexdigest()

    return sorted(cid for key, ids in strata.items() for cid in sorted(ids, key=rank)[:counts[key]])


IMPORTED_FILES = ("cases.jsonl", "judged.jsonl")


def import_finished(source: Path, output: Path, arms: Sequence[str]) -> dict[str, str]:
    """Copy the shared journal and finished arms of an earlier freeze (T159 E2 step 0)."""
    imported: dict[str, str] = {}
    copies = [Path("journal.jsonl"), *(Path(a) / f for a in arms for f in IMPORTED_FILES)]
    for relative in copies:
        origin = source / relative
        if not origin.is_file():
            if relative.name == "judged.jsonl":
                continue  # an arm may still be judged in the new freeze
            raise ValueError(f"Missing file to import: {origin}")
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(origin.read_bytes())
        imported[relative.as_posix()] = _sha(target)
    return imported


def freeze(root: Path, output: Path, checkout: Path, sample: int | None = None,
           import_from: Path | None = None, import_arms: Sequence[str] = ()
           ) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    commit = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], check=True,
                            capture_output=True, text=True).stdout.strip()
    if not commit.startswith(OFFICIAL_COMMIT):
        raise ValueError(f"Official checkout is at {commit}, expected {OFFICIAL_COMMIT}")
    dirty = subprocess.run(["git", "-C", str(checkout), "status", "--porcelain", "--", "Core"],
                           check=True, capture_output=True, text=True).stdout.strip()
    if dirty:
        raise ValueError("Official checkout has local changes under Core/")
    model = ensure_reranker(root)
    cases, source = routed_cases(root)
    output.mkdir(parents=True)
    payload = {
        "schemaVersion": "t158-official-bookrag-freeze-v1",
        "officialCheckout": {"commit": commit, "files": {
            f: _sha(checkout / f) for f in OFFICIAL_FILES}},
        "reranker": {"revision": RERANKER_REVISION,
                     "files": {f: _sha(model / f) for f in RERANKER_FILES}},
        "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN},
        "cases": {c["caseId"]: {"caseType": c["caseType"], "routeSource": source[c["caseId"]]}
                  for c in cases},
        "sample": stratified_sample(root, sample) if sample else None,
        "sampleSeed": SAMPLE_SEED, "textProfile": TEXT_PROFILE,
    }
    if import_from is not None:
        earlier = json.loads((import_from / "freeze.json").read_text("utf-8"))
        if earlier.get("sample") != payload["sample"]:
            raise ValueError("The imported freeze has a different sample")
        payload["imported"] = {"from": import_from.relative_to(root).as_posix(),
                               "freezeSha256": _sha(import_from / "freeze.json"),
                               "files": import_finished(import_from, output, import_arms)}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path, checkout: Path) -> dict[str, Any]:
    frozen: dict[str, Any] = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, d in frozen["hashes"].items() if _sha(root / p) != d]
    drift += [f for f, d in frozen["officialCheckout"]["files"].items()
              if _sha(checkout / f) != d]
    drift += [f for f, d in frozen["reranker"]["files"].items()
              if _sha(root / RERANKER_CACHE / f) != d]
    if drift:
        raise ValueError(f"Inputs changed since the T158 freeze: {drift}")
    return frozen


def build_index(root: Path, graph: str) -> official_index.OfficialIndexData:
    tree = official_index.build_tree(
        json.loads((root / BUNDLE / "citation-tree.json").read_text("utf-8")))
    if graph == "graph-v2":
        return official_index.graph_v2_index(
            tree, json.loads((root / BUNDLE / "source/graph.json").read_text("utf-8")),
            json.loads((root / BUNDLE / "source/mapping.json").read_text("utf-8")),
            name=graph)
    return official_index.legal_rule_graph_index(tree, root / RULE_GRAPH, name=graph)


# --- scoring -------------------------------------------------------------------------------

def official_units(node_ids: Sequence[str], sources: Any) -> tuple[Evidence, ...]:
    """One unit per official tree node, its own clean-Tree text, in pipeline order."""
    units = []
    for rank, node_id in enumerate(node_ids):
        own = sources.resolve_own(node_id) if hasattr(sources, "resolve_own") else \
            sources.resolve(node_id)
        if not own.excerpt.strip():
            continue
        units.append(Evidence(
            node_id=node_id, document_id=own.document_id, text=own.excerpt,
            hierarchy_path=own.hierarchy_path, page_start=own.canonical_page_start,
            page_end=max(own.canonical_page_start, own.canonical_page_end),
            retrieval_methods=(RetrievalMethod.TREE, RetrievalMethod.GRAPH),
            score=1.0 / (rank + 1)))
    return tuple(units)


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_score(case: Mapping[str, Any], units: Sequence[tuple[str, str]]) -> dict[str, float]:
    """Gold quotes visible in (document, text) units: top 5 and whole context.

    A requirement group is met when every quote of one support option appears in the text of
    the presented units of its document. Neutral to how large a unit is.
    """
    quotes = {e["evidenceId"]: (str(e["documentId"]), _normalized(str(e["quote"])))
              for e in case.get("evidence", ())}

    def met(window: Sequence[tuple[str, str]]) -> float:
        text: defaultdict[str, str] = defaultdict(str)
        for document, body in window:
            text[document] += " " + _normalized(body)
        groups = case.get("requiredClaims", ())
        hits = sum(any(all(quotes[i][1] in text[quotes[i][0]] for i in o["allOfEvidenceIds"])
                       for o in claim["supportOptions"]) for claim in groups)
        return hits / len(groups) if groups else 0.0

    return {"quoteRecallAt5": met(units[:5]), "quoteContextRecall": met(units)}


def score_units(case: Mapping[str, Any], units: Sequence[Evidence], sources: Any
                ) -> dict[str, Any]:
    score = score_retrieval_case(evidence_requirement_groups(case),
                                 visible_context(tuple(units), sources))
    return {**score.model_dump(mode="json", by_alias=True),
            **quote_score(case, [(u.document_id, u.text) for u in units]),
            "contextBytes": sum(len(u.text.encode("utf-8")) for u in units),
            "units": len(units)}


def _ancestor_at(index: official_index.OfficialIndexData, depth: int) -> dict[str, int]:
    parent = {n.index_id: n.parent_id for n in index.nodes}

    def path(i: int) -> list[int]:
        chain = [i]
        while parent[chain[-1]] is not None:
            chain.append(parent[chain[-1]])  # type: ignore[arg-type]
        return chain[::-1]

    return {n.node_id: p[depth] for n in index.nodes if n.node_id is not None
            and len(p := path(n.index_id)) > depth}


def scope_diagnostics(case: Mapping[str, Any], trace: Mapping[str, Any],
                      index: official_index.OfficialIndexData) -> dict[str, Any]:
    """Where gold was lost: entity link (GT-Link) → section scope → final ranking."""
    gold = {str(e["nodeId"]) for e in case.get("evidence", ())}
    section_of = _ancestor_at(index, official_index.ARTICLE_SELECT_DEPTH)
    sections = {s for step in trace["iterations"] for s in step["retrievalSectionIds"]}
    linked = {s for step in trace["iterations"] for s in step["linkedSectionIds"]}
    by_key = {e.key: e for e in index.entities}
    node_of = index.node_of
    entity_nodes = {node_of[i] for step in trace["iterations"] for values in
                    step["entityMap"].values() for key in values if key in by_key
                    for i in by_key[key].source_ids if i in node_of}
    context = set(ordered_node_ids(trace))

    def share(found: Iterable[str]) -> float:
        return len(gold & set(found)) / len(gold) if gold else 0.0

    return {
        "goldNodes": len(gold),
        "goldViaEntityLink": share(entity_nodes),
        "goldInLinkedSections": share(n for n in gold if section_of.get(n) in linked),
        "goldInScope": share(n for n in gold if section_of.get(n) in sections),
        "goldInContext": share(context),
        "linkedSections": len(linked), "scopeSections": len(sections),
        "mappedEntities": sum(len(v) for s in trace["iterations"] for v in s["entityMap"].values()),
    }


# --- live arms -----------------------------------------------------------------------------

def _official_stack(root: Path, checkout: Path, output: Path, environment: Mapping[str, str],
                    cap: int) -> Any:
    from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig
    from edu_law_rag.retrieval.bookrag.encoder import load_encoder

    providers = build_query_providers(environment, development_deep_thinking=True)
    # JSON calls use the PLANNER budget (1024): the official call gets ``5000 - input`` tokens
    # (about 1000 for the section list), so a runaway ID list fails as it would there.
    gate = CallGate(output / "journal.jsonl", providers.planner, cap=cap, case_cap=CASE_CAP,
                    text_client=providers.deep, text_profile=TEXT_PROFILE)
    encoder = load_encoder(root, BookRAGConfig(bundle_path=BUNDLE).model_cache_path)
    return providers, gate, CachedEmbedder(encoder.embed_documents)


def run_arm(root: Path, output: Path, checkout: Path, environment: Mapping[str, str], arm: Arm,
            *, cap: int, workers: int, case_ids: Sequence[str] | None = None) -> dict[str, Any]:
    frozen = check_freeze(root, output, checkout)
    cases, _ = routed_cases(root)
    sample = set(frozen.get("sample") or frozen["cases"])
    cases = [c for c in cases if c["caseId"] in sample and c["caseType"] in GROUNDED_TYPES
             and (case_ids is None or c["caseId"] in case_ids)]
    ours = our_rows(root)
    if arm.on_ours:
        cases = [c for c in cases if c["caseId"] in ours and ours[c["caseId"]].get("finalContext")]
    sink = output / arm.name / "cases.jsonl"
    sink.parent.mkdir(parents=True, exist_ok=True)
    done = {r["caseId"] for r in _rows(sink)} if sink.exists() else set()
    todo = [c for c in cases if c["caseId"] not in done]
    sources = bookrag_sources(root)
    index = build_index(root, arm.graph)
    providers, gate, embedder = _official_stack(root, checkout, output, environment, cap)
    lock = threading.Lock()
    stop: dict[str, str | None] = {"reason": None}
    try:
        with load_official(checkout) as modules:
            reranker = SharedReranker(modules, ensure_reranker(root))
            options: dict[str, Any] = {
                "llm": OfficialLLM(gate), "embedder": embedder, "reranker": reranker,
                "variant": arm.variant, "select_depth": official_index.ARTICLE_SELECT_DEPTH,
                "workdir": output / arm.name / "index"}
            official = (
                OfficialBookRAG(modules, index, **options) if arm.rung is None
                else VersionAwareOfficialBookRAG(
                    modules, index, rung=arm.rung,
                    alignments=load_alignments(root / RULE_GRAPH), **options))

            def one(case: dict[str, Any]) -> None:
                if stop["reason"]:
                    return
                gate.begin_case(str(case["caseId"]))
                record: dict[str, Any] = {"caseId": case["caseId"], "caseType": case["caseType"],
                                          "arm": arm.name, "status": "READY", "error": None}
                try:
                    if arm.on_ours:
                        record.update(_answer_on_ours(modules, official, case,
                                                      ours[case["caseId"]]))
                    else:
                        trace = official.run_case(str(case["question"]), answer=arm.answer)
                        units = official_units(ordered_node_ids(trace), sources)
                        record.update({"trace": trace, "answer": trace["answer"] or None,
                                       "nodeIds": [u.node_id for u in units],
                                       "score": score_units(case, units, sources),
                                       "diagnostics": scope_diagnostics(case, trace, index)})
                except BudgetStop as halt:
                    if halt.reason != "CASE_CAP":
                        stop["reason"] = halt.reason
                        gate.end_case()
                        return  # NOT_RUN: global stop, the case is not recorded
                    record.update(status="ERROR", error="CASE_CAP")
                except Exception as error:  # noqa: BLE001 - recorded as a scored ERROR row
                    record.update(status="ERROR", error=f"{type(error).__name__}: {error}"[:300])
                record["calls"] = gate.end_case()
                with lock:
                    append_receipt(sink, record)
                print(f"{arm.name} {case['caseId']} {record['status']} calls={gate.calls} "
                      f"replays={gate.replays}", flush=True)

            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(one, todo))
            reranker_seconds = reranker.seconds
    finally:
        providers.close()
    summary = {"arm": arm.name, "cases": len(cases), "recorded": len(_rows(sink)),
               "qwenCalls": gate.calls, "replays": gate.replays, "failures": gate.failures,
               "stopReason": stop["reason"], "rerankerSeconds": round(reranker_seconds, 1)}
    append_receipt(output / "runs.jsonl", summary)
    return summary


def _answer_on_ours(modules: Any, official: OfficialBookRAG, case: Mapping[str, Any],
                    row: Mapping[str, Any]) -> dict[str, Any]:
    """Official ``answer_simple_question`` over the context our branch generated from."""
    text_type = modules.tree.NodeType.TEXT
    nodes = [{"index_id": i, "type": text_type, "content": str(u["text"]),
              "page": int(u.get("pageStart") or 1) - 1}
             for i, u in enumerate(row["finalContext"]) if str(u.get("text", "")).strip()]
    answer, partials = official.rag.answer.answer_simple_question(
        query=str(case["question"]), retrieved_nodes=nodes, entities=None)
    return {"answer": answer or None, "partialAnswers": len(partials),
            "nodeIds": [str(u["nodeId"]) for u in row["finalContext"]]}


# --- judging -------------------------------------------------------------------------------

def judge_arm(root: Path, output: Path, checkout: Path, environment: Mapping[str, str],
              arm: Arm, *, cap: int) -> dict[str, Any]:
    check_freeze(root, output, checkout)
    settings = make_deepseek_judge_settings(environment)
    manifest = judge_config_manifest(settings).model_dump(mode="json", by_alias=True)
    if manifest != json.loads((root / T151_SUMMARY).read_text("utf-8"))["judge"]:
        raise ValueError("Judge configuration differs from the one that scored our branch")
    cases = {c["caseId"]: c for c in json.loads((root / DATASET).read_text("utf-8"))}
    sources = bookrag_sources(root)
    ours = our_rows(root)
    sink = output / arm.name / "judged.jsonl"
    done = {r["caseId"] for r in _rows(sink)} if sink.exists() else set()
    provider = CountedJudgeProvider(DeepSeekOpenAIChatClient(settings), cap=cap)
    judge = AnswerJudge(provider, sources, max_attempts=JUDGE_ATTEMPTS)
    for row in _rows(output / arm.name / "cases.jsonl"):
        if row["caseId"] in done:
            continue
        case = cases[row["caseId"]]
        answer = (row.get("answer") or None) if row["status"] == "READY" else None
        if answer is not None and len(answer) > ANSWER_LIMIT:
            # Outside the judge input contract: scored like the judge's INPUT_TOO_LARGE, no call.
            result = JudgeResult(case_id=str(case["caseId"]), stage=AnswerStage.POST_VERIFIER,
                                 status=JudgeStatus.EVALUATION_FAILED,
                                 error_type="ANSWER_TOO_LARGE")
            append_receipt(sink, {"caseId": row["caseId"], "arm": arm.name,
                                  "judgeScore": result.model_dump(mode="json", by_alias=True)})
            print(f"judge {arm.name} {row['caseId']} ANSWER_TOO_LARGE ({len(answer)})", flush=True)
            continue
        if arm.on_ours:
            context = [(str(u["nodeId"]), str(u["documentId"]), str(u["text"]))
                       for u in ours[row["caseId"]]["finalContext"][:5]]
        else:
            context = [(u.node_id, u.document_id, u.text)
                       for u in official_units(row.get("nodeIds") or (), sources)[:5]]
        item = JudgeInput(
            case_id=str(case["caseId"]), stage=AnswerStage.POST_VERIFIER,
            expected_behavior=_expected_behavior(case), question=str(case["question"]),
            context=_case_context(case), reference_answer=case.get("referenceAnswer"),
            gold_evidence=_gold_judge_evidence(case),
            retrieved_evidence=tuple(JudgeEvidence(node_id=n, document_id=d, text=t[:20_000])
                                     for n, d, t in context),
            answer=answer, citations=())
        result = judge.evaluate(item)
        append_receipt(sink, {"caseId": row["caseId"], "arm": arm.name,
                              "judgeScore": result.model_dump(mode="json", by_alias=True)})
        print(f"judge {arm.name} {row['caseId']} {result.status} c={result.conclusion_score} "
              f"r={result.reasoning_score} calls={provider.calls}", flush=True)
    return {"arm": arm.name, "judgeCalls": provider.calls, "judge": manifest}


# --- report --------------------------------------------------------------------------------

METRICS = ("recallAt5", "mrrAt5", "finalContextRecall", "quoteRecallAt5", "quoteContextRecall",
           "units", "contextBytes")


def _mean(values: Sequence[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def our_scores(root: Path, case: Mapping[str, Any], row: Mapping[str, Any] | None,
               g4: Mapping[str, Any] | None, sources: Any) -> dict[str, Any]:
    """Saved retrieval score of our branch plus the quote variant over its saved context."""
    if row is not None:
        score = dict(row.get("retrievalScore") or {})
        context = row.get("finalContext") or []
        units = [(str(u["documentId"]), str(u["text"])) for u in context]
        return {**score, **quote_score(case, units),
                "contextBytes": sum(len(t.encode("utf-8")) for _, t in units),
                "units": len(units)}
    assert g4 is not None
    score = dict(_literal(g4["score"]) or {})
    ids = _literal(g4["evidenceIds"]) or []
    units = [(sources.resolve(i).document_id, sources.resolve(i).excerpt) for i in ids]
    return {**score, **quote_score(case, units), "contextBytes": int(g4["contextBytes"]),
            "units": len(ids), "reconstructedQuoteText": True}


def version_leakage_table(cases: Mapping[str, Mapping[str, Any]],
                          rows: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """ADR-0111 §5 on official rows: VLR@5, VLR of the context and subquery purity.

    Units an EDIFF rung added on purpose (``ediffNodeIds``) are left out of the purity of their
    subquery; they are counted in VLR only if they lie outside the question's regulations."""
    top5, context, leaky, purity = [], [], [], []
    for case_id, row in rows.items():
        applicability = applicable_documents(cases[case_id])
        if applicability is None or row["status"] != "READY":
            continue
        node_ids = [str(n) for n in row.get("nodeIds") or ()]
        head = leakage([unit_document(n) for n in first_unique(node_ids)],
                       applicability.documents)
        if head is not None:
            top5.append(head)
            leaky.append(float(head > 0))
        whole = leakage([unit_document(n) for n in dict.fromkeys(node_ids)],
                        applicability.documents)
        if whole is not None:
            context.append(whole)
        for step in (row.get("trace") or {}).get("iterations") or ():
            added = set(step.get("ediffNodeIds") or ())
            value = subquery_purity(str(step["subQuery"]), [
                unit_document(n) for n in step["nodeIds"] if n not in added])
            if value is not None:
                purity.append(value)
    return {"cases": len(top5), "vlrAt5": _mean(top5), "leakyCaseShareAt5": _mean(leaky),
            "vlrContext": _mean(context), "subqueryPurity": _mean(purity),
            "subqueries": len(purity)}


def _group(case: Mapping[str, Any], stress: Mapping[str, str]) -> str:
    return f"STRESS_{stress[case['caseId']]}" if case["caseId"] in stress else case["caseType"]


def report(root: Path, output: Path) -> dict[str, Any]:
    cases, _ = routed_cases(root)
    sample = json.loads((output / "freeze.json").read_text("utf-8")).get("sample")
    if sample:
        cases = [c for c in cases if c["caseId"] in set(sample)]
    grounded = [c for c in cases if c["caseType"] in GROUNDED_TYPES]
    by_id = {c["caseId"]: c for c in grounded}
    stress = stress_categories(root)
    sources = bookrag_sources(root)
    ours = our_rows(root)
    g4 = {r["caseId"]: r for r in _rows(root / G4_RETRIEVAL) if r["method"] == "ADAPTIVE_V4"}
    scores: dict[str, dict[str, dict[str, Any]]] = {"OURS_BOOKRAG_BRANCH": {
        cid: our_scores(root, c, ours.get(cid), g4.get(cid), sources) for cid, c in by_id.items()}}
    answers: dict[str, dict[str, dict[str, Any]]] = {"OURS_BOOKRAG_BRANCH": {
        cid: dict(ours[cid].get("judgeScore") or {}) for cid in by_id if cid in ours}}
    diagnostics: dict[str, dict[str, dict[str, Any]]] = {}
    status: dict[str, Counter[str]] = {}
    arm_rows: dict[str, dict[str, dict[str, Any]]] = {}
    plans: dict[str, Counter[str]] = {}
    for arm in ARMS.values():
        sink = output / arm.name / "cases.jsonl"
        if not sink.exists():
            continue
        rows = {r["caseId"]: r for r in _rows(sink) if r["caseId"] in by_id}
        if not arm.on_ours:
            arm_rows[arm.name] = rows
        status[arm.name] = Counter(r["status"] for r in rows.values())
        if not arm.on_ours:
            zero = {m: 0.0 for m in METRICS}
            scores[arm.name] = {cid: (r.get("score") or zero) for cid, r in rows.items()}
            diagnostics[arm.name] = {cid: r["diagnostics"] for cid, r in rows.items()
                                     if r.get("diagnostics")}
            plans[arm.name] = Counter(((r.get("trace") or {}).get("plan") or {})
                                      .get("query_type", "ERROR") for r in rows.values())
        judged = output / arm.name / "judged.jsonl"
        if judged.exists():
            answers[arm.name] = {r["caseId"]: r["judgeScore"] for r in _rows(judged)
                                 if r["caseId"] in by_id}

    def table(per_case: Mapping[str, Mapping[str, Any]], ids: Iterable[str]) -> dict[str, Any]:
        rows = [per_case[i] for i in ids if i in per_case]
        return {"n": len(rows), **{m: _mean([float(r.get(m) or 0.0) for r in rows])
                                   for m in METRICS}}

    groups: dict[str, list[str]] = defaultdict(list)
    for cid, case in by_id.items():
        groups[_group(case, stress)].append(cid)
        groups["ALL"].append(cid)
    retrieval = {name: {g: table(per, ids) for g, ids in sorted(groups.items())}
                 for name, per in scores.items()}
    shared = set.intersection(*(set(per) for per in scores.values())) if scores else set()
    retrieval_shared = {name: table(per, shared) for name, per in scores.items()}

    def axes(per_case: Mapping[str, Mapping[str, Any]], ids: Iterable[str]) -> dict[str, Any]:
        rows = [per_case[i] for i in ids if i in per_case]
        out: dict[str, Any] = {"n": len(rows)}
        for axis in ("conclusionScore", "reasoningScore", "citationScore"):
            out[axis] = _mean([float(r.get(axis) or 0) for r in rows])
        out["strict"] = _mean([float(all(r.get(a) == 1 for a in (
            "citationScore", "reasoningScore", "conclusionScore"))) for r in rows])
        out["evaluationFailed"] = sum(r.get("status") == "EVALUATION_FAILED" for r in rows)
        return out

    answer_shared = set.intersection(*(set(per) for per in answers.values())) if answers else set()
    answer_table = {name: {"shared": axes(per, answer_shared),
                           **{g: axes(per, [i for i in ids if i in answer_shared])
                              for g, ids in sorted(groups.items()) if g != "ALL"}}
                    for name, per in answers.items()}
    wins = {}
    base = answers.get("OURS_BOOKRAG_BRANCH", {})
    for name, per in answers.items():
        if name == "OURS_BOOKRAG_BRANCH":
            continue
        pairs = [(float(per[i].get("conclusionScore") or 0),
                  float(base[i].get("conclusionScore") or 0)) for i in answer_shared]
        wins[name] = {"officialBetter": sum(a > b for a, b in pairs),
                      "oursBetter": sum(b > a for a, b in pairs),
                      "tie": sum(a == b for a, b in pairs)}
    diag = {name: {k: _mean([float(d[k]) for d in per.values()]) for k in (
        "goldViaEntityLink", "goldInLinkedSections", "goldInScope", "goldInContext",
        "linkedSections", "scopeSections", "mappedEntities")} for name, per in diagnostics.items()}
    behavior = [c for c in cases if c["caseType"] not in GROUNDED_TYPES]
    version_tables = {name: version_leakage_table(by_id, per) for name, per in arm_rows.items()}

    def conclusion(name: str) -> float | None:
        value = answer_table.get(name, {}).get("shared", {}).get("conclusionScore")
        return float(value) if value is not None else None

    closure: dict[str, float] = {}
    ours_c, step0_c = conclusion("OURS_BOOKRAG_BRANCH"), conclusion("OFFICIAL_LRG")
    for name, arm in ARMS.items():
        value = conclusion(name)
        if (arm.rung is not None and value is not None and ours_c is not None
                and step0_c is not None and ours_c != step0_c):
            closure[name] = round((value - step0_c) / (ours_c - step0_c), 4)
    result = {
        "schemaVersion": "t158-report-v1", "routedCases": len(cases),
        "groundedCases": len(grounded),
        "behaviorCases": {"n": len(behavior), "oursMatched": sum(
            bool(ours.get(c["caseId"], {}).get("behaviorMatched")) for c in behavior),
            "officialSupportsClarificationOrAbstention": False},
        "status": {k: dict(v) for k, v in status.items()},
        "planTypes": {k: dict(v) for k, v in plans.items()},
        "retrieval": retrieval, "retrievalSharedCases": len(shared),
        "retrievalShared": retrieval_shared,
        "answers": answer_table, "answerSharedCases": len(answer_shared),
        "conclusionWinsVsOurs": wins, "diagnostics": diag,
        # T159 E2 (ADR-0111): version leakage per arm and the gap each rung closes.
        "versionLeakage": version_tables, "gapClosureVsStep0": closure,
    }
    (output / "report.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "run", "judge", "report"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, default=Path("D:/BookRAG"))
    parser.add_argument("--arm", choices=sorted(ARMS))
    parser.add_argument("--cap", type=int, default=0, help="Hard call cap for this invocation")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--cases", nargs="*", help="Subset of case IDs (smoke)")
    parser.add_argument("--sample", type=int, help="Freeze a stratified sample of this size")
    parser.add_argument("--import-from", type=Path, help="Earlier freeze to import from (T159)")
    parser.add_argument("--import-arms", nargs="*", default=(), help="Finished arms to import")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    checkout = args.checkout.resolve()
    if args.mode == "freeze":
        frozen = freeze(root, output, checkout, args.sample,
                        args.import_from.resolve() if args.import_from else None,
                        args.import_arms)
        print(json.dumps({"cases": len(frozen["cases"]), "sample": frozen["sample"],
                          "types": Counter(v["caseType"] for v in frozen["cases"].values())}))
        return
    if args.mode == "report":
        print(json.dumps(report(root, output), indent=1, ensure_ascii=False)[:4000])
        return
    if not args.confirm_live_api or args.arm is None or args.cap <= 0:
        raise SystemExit("Live T158 runs need --arm, --cap > 0 and --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    arm = ARMS[args.arm]
    if args.mode == "run":
        result = run_arm(root, output, checkout, environment, arm, cap=args.cap,
                         workers=args.workers, case_ids=args.cases)
    else:
        result = judge_arm(root, output, checkout, environment, arm, cap=args.cap)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
