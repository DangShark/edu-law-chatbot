"""Local source-vector checks and saved-plan graph-only retrieval comparisons."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.retrieval.bookrag.bundle import load_bundle, read_json, sha256
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.bookrag.full_release import entity_vector_inputs
from edu_law_rag.retrieval.bookrag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.bookrag.planner import QueryPlanner
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore, query_variants
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import analyze_question
from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.baseline_comparison import _write_new
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.graph_impact_protocol import (
    NEW_BUNDLE,
    OLD_BUNDLE,
    PARENT_BUNDLE,
    SAMPLE,
    extract_saved_plans,
)
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import (
    RetrievalCaseScore,
    score_retrieval_case,
    summarize_retrieval,
)


def saved_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]


class MemoEncoder:
    def __init__(self, encoder: Any):
        self.encoder = encoder
        self.vectors: dict[str, Any] = {}

    @property
    def model_name(self) -> str:
        return str(self.encoder.model_name)

    def embed_query(self, text: str) -> Any:
        return self.embed_documents([text])[0]

    def embed_documents(self, texts: Any) -> Any:
        missing = list(dict.fromkeys(t for t in texts if t not in self.vectors))
        if missing:
            self.vectors.update(zip(missing, self.encoder.embed_documents(missing), strict=True))
        return [self.vectors[t] for t in texts]


class _NoNetwork:
    model = "OFFLINE_NO_PROVIDER"

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        raise RuntimeError("Offline replay must not invoke a provider")


def run_graph_replay(root: Path, output: Path) -> dict[str, Any]:
    if output.exists() or not output.resolve().is_relative_to((root / "tmp").resolve()):
        raise ValueError("Replay requires a new output under tmp")
    config = load_bookrag_config(root)
    if config.bundle_path != NEW_BUNDLE:
        raise ValueError("Active graph differs from reviewed release")
    encoder = load_encoder(root, config.model_cache_path)
    before = read_json(root / PARENT_BUNDLE / "source/graph.json")
    after = read_json(root / NEW_BUNDLE / "source/graph.json")
    old_inputs, new_inputs = entity_vector_inputs(before), entity_vector_inputs(after)
    changed = sorted(k for k in new_inputs if new_inputs[k] != old_inputs[k])
    store = EmbeddingStore(root / NEW_BUNDLE / "vectors.npz")
    recomputed = np.asarray(encoder.embed_documents([new_inputs[k] for k in changed]))
    persisted = store.matrix("entities", changed)
    cosine = np.sum(recomputed * persisted, axis=1)
    if len(changed) != 28 or not np.all(cosine > 0.9999):
        raise ValueError("Changed labels do not match pinned recomputed vectors")
    with (
        np.load(root / PARENT_BUNDLE / "vectors.npz", allow_pickle=False) as old,
        np.load(root / NEW_BUNDLE / "vectors.npz", allow_pickle=False) as new,
    ):
        ids = list(map(str, old["ids__entities"]))
        diff = {
            ids[i]
            for i in range(len(ids))
            if not np.array_equal(old["vectors__entities"][i], new["vectors__entities"][i])
        }
        if (
            diff != set(changed)
            or not np.array_equal(old["ids__entities"], new["ids__entities"])
            or not np.array_equal(old["vectors__families"], new["vectors__families"])
            or not np.array_equal(old["ids__families"], new["ids__families"])
        ):
            raise ValueError("Unexpected vector-row changes")
    cases = read_json(root / SAMPLE)
    source_dir = root / "tmp/t121a/development-20261014"
    plans = extract_saved_plans(cases, saved_lines(source_dir / "attempts.jsonl"))
    old_rows = {
        r["caseId"]: r
        for r in saved_lines(source_dir / "cases.jsonl")
        if r["method"] == "T_HIERARCHY"
    }
    sources = SourceResolver(
        clean_tree_path=root / NEW_BUNDLE / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )
    memo = MemoEncoder(encoder)
    output.mkdir(parents=True)
    rows = []
    hashes = {
        str(root / p): sha256(root / p)
        for p in (
            SAMPLE,
            Path("tmp/t121a/development-20261014/attempts.jsonl"),
            Path("tmp/t121a/development-20261014/cases.jsonl"),
        )
    }
    for release in (OLD_BUNDLE, PARENT_BUNDLE, NEW_BUNDLE):
        cfg = config.model_copy(update={"bundle_path": release})
        records, allowed, graph = load_bundle(root, cfg)
        embeddings = EmbeddingStore(root / release / "vectors.npz", memo)
        operators = PaperStyleRetriever(records, allowed, graph, embeddings)
        retriever = BookRAGRetriever(operators, QueryPlanner(_NoNetwork()), sources=sources)
        for case in cases:
            if case["caseType"] not in GROUNDED_TYPES:
                continue
            key = case["caseId"]
            if key not in plans:
                rows.append({"caseId": key, "release": release.name, "status": "NO_SAVED_PLAN"})
                continue
            trace = old_rows[key]["postVerifier"]["response"].get("trace") or {}
            context = QuestionContext.model_validate(trace.get("normalizedContext") or {})
            documents = analyze_question(case["question"], context).document_ids
            embeddings.encode_queries(query_variants(case["question"], plans[key]))
            result = operators.retrieve(
                case["question"], plans[key], document_ids=documents, context_bytes=36000
            )
            evidence = retriever.evidence_for_result(result)
            score = score_retrieval_case(
                evidence_requirement_groups(case),
                visible_context(evidence, sources),
                evaluate_precision=True,
            )
            rows.append(
                {
                    "caseId": key,
                    "release": release.name,
                    "status": "COMPLETE",
                    "documentIds": documents,
                    "plan": plans[key],
                    "evidence": [e.model_dump(mode="json", by_alias=True) for e in evidence],
                    "score": score.model_dump(mode="json", by_alias=True),
                }
            )
        hashes[str(root / release / "manifest.json")] = sha256(root / release / "manifest.json")
        print(f"Replay {release.name}: complete", flush=True)
    if any(sha256(Path(p)) != h for p, h in hashes.items()):
        raise ValueError("Replay source drift")
    query_hash = hashlib.sha256(
        b"".join(
            key.encode() + np.asarray(value, dtype=np.float32).tobytes()
            for key, value in sorted(memo.vectors.items())
        )
    ).hexdigest()
    report: dict[str, Any] = {
        "scope": "FIXED_SAVED_PLAN_GRAPH_REPLAY_NOT_FULL_WORKFLOW",
        "providerCalls": 0,
        "recomputedLabelRows": len(changed),
        "minimumRecomputedCosine": float(cosine.min()),
        "fullReembeddingRequired": False,
        "queryVectorHash": query_hash,
        "inputHashes": hashes,
        "methods": {},
    }
    for release in (OLD_BUNDLE, PARENT_BUNDLE, NEW_BUNDLE):
        selected = [r for r in rows if r["release"] == release.name]
        report["methods"][release.name] = {
            "planned": len(selected),
            "missingPlans": sum(r["status"] != "COMPLETE" for r in selected),
            "scores": summarize_retrieval(
                [
                    RetrievalCaseScore.model_validate(r["score"])
                    for r in selected
                    if r["status"] == "COMPLETE"
                ]
            ).model_dump(mode="json", by_alias=True),
        }
    with (output / "cases.json").open("x", encoding="utf-8") as stream:
        json.dump(rows, stream, ensure_ascii=False)
    _write_new(output / "report.json", report)
    return report
