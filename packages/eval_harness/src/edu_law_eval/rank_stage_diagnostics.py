"""Offline introspection of actual ranker locals; no production algorithm fork."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Any


@contextmanager
def capture_locals(
    target: Callable[..., Any], fields: tuple[str, ...]
) -> Iterator[list[dict[str, Any]]]:
    """Capture only a specified function on this thread; preserve profiler ownership."""
    if sys.getprofile() is not None:
        raise ValueError("An existing profiler owns this thread")
    code = target.__code__
    observations: list[dict[str, Any]] = []

    def capture(frame: FrameType, event: str, arg: Any) -> None:
        if event == "return" and frame.f_code is code and arg is not None:
            if not all(key in frame.f_locals for key in fields):
                raise ValueError("Ranker local contract changed")
            observations.append({key: frame.f_locals[key] for key in fields})

    sys.setprofile(capture)
    try:
        yield observations
    finally:
        sys.setprofile(None)


def merge_rankings(rankings: Sequence[Sequence[str]]) -> list[str]:
    """Diagnostic RRF merge on identical family IDs, independent of gold labels."""
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        if len(ranking) != len(set(ranking)):
            raise ValueError("Duplicate ranked unit")
        for index, key in enumerate(ranking):
            scores[key] += 1 / (20 + index)
    return sorted(scores, key=lambda key: (-scores[key], key))


def diagnose_rank_stages(root: Path, output: Path) -> dict[str, Any]:
    """Observe dense/lexical/PPR/Skyline/merge/packing on one frozen family universe."""
    import numpy as np
    from edu_law_rag.retrieval.bookrag.bundle import load_bundle, read_json
    from edu_law_rag.retrieval.bookrag.encoder import load_encoder
    from edu_law_rag.retrieval.bookrag.operators import PaperStyleRetriever
    from edu_law_rag.retrieval.bookrag.planner import QueryPlanner
    from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
    from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore, query_variants
    from edu_law_rag.workflow.runtime import bookrag_sources, load_bookrag_config

    from edu_law_eval.baseline_comparison import _digest, _write_new
    from edu_law_eval.development_quality_check import evidence_requirement_groups
    from edu_law_eval.graph_impact_protocol import NEW_BUNDLE, SAMPLE, extract_saved_plans
    from edu_law_eval.graph_impact_replay import MemoEncoder, _NoNetwork, saved_lines
    from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
    from edu_law_eval.retrieval_scoring import (
        CoveredExcerpt,
        FinalContextUnit,
        score_retrieval_case,
    )

    if output.exists() or not output.resolve().is_relative_to((root / "tmp").resolve()):
        raise ValueError("Use a new rank diagnostic output below tmp")
    config = load_bookrag_config(root)
    if config.bundle_path != NEW_BUNDLE:
        raise ValueError("Active bundle differs from the user-approved release")
    paths = [
        SAMPLE,
        Path("tmp/t121a/development-20261014/attempts.jsonl"),
        Path("tmp/t129/replay-20261015/cases.json"),
        Path("configs/retrieval/bookrag-v1.yaml"),
        config.bundle_path / "manifest.json",
        config.bundle_path / "vectors.npz",
        Path("packages/rag_engine/src/edu_law_rag/retrieval/bookrag/operators.py"),
        Path("packages/rag_engine/src/edu_law_rag/retrieval/bookrag/selection.py"),
    ]
    hashes = {str(p): _digest(root / p) for p in paths}
    cases = [c for c in read_json(root / SAMPLE) if c["caseType"] in GROUNDED_TYPES]
    plans = extract_saved_plans(cases, saved_lines(root / paths[1]))
    saved = {r["caseId"]: r for r in read_json(root / paths[2]) if r["release"] == NEW_BUNDLE.name}
    if len(cases) != 45 or set(plans) != {c["caseId"] for c in cases}:
        raise ValueError("Incomplete development plan inventory")
    records, allowed, bundle = load_bundle(root, config)
    sources = bookrag_sources(root)
    memo = MemoEncoder(load_encoder(root, config.model_cache_path))
    embeddings = EmbeddingStore(root / config.bundle_path / "vectors.npz", memo)
    operators = PaperStyleRetriever(records, allowed, bundle, embeddings)
    retriever = BookRAGRetriever(operators, QueryPlanner(_NoNetwork()), sources=sources)
    units = {}
    for fid, family in operators.family_index.families.items():
        meta = sources.resolve_group(fid, family.member_node_ids)
        units[fid] = FinalContextUnit(
            node_id=fid,
            text=meta.excerpt,
            document_id=family.document_id,
            covered_excerpts=tuple(
                CoveredExcerpt(
                    node_id=n,
                    excerpt=sources.resolve(n).excerpt,
                    source_fragments=sources.resolve(n).source_fragments,
                )
                for n in family.member_node_ids
            ),
        )
    fields = (
        "query",
        "dense_rank",
        "lexical_rank",
        "text_rrf",
        "graph_norm",
        "ranking",
        "candidates",
    )
    rows = []
    output.mkdir(parents=True)
    for case in cases:
        key = case["caseId"]
        embeddings.encode_queries(query_variants(case["question"], plans[key]))
        with capture_locals(PaperStyleRetriever.rank_families, fields) as observed:
            result = operators.retrieve(
                case["question"],
                plans[key],
                document_ids=tuple(saved[key]["documentIds"]),
                context_bytes=36000,
            )
        if len(observed) != len(result["graphTrace"]):
            raise ValueError("Missing rank-stage observations")
        for o, trace in zip(observed, result["graphTrace"], strict=True):
            if list(o["ranking"]) != trace["familyIds"] or o["query"] != trace["query"]:
                raise ValueError("Observed rank differs from real operator output")
        stages: dict[str, list[str]] = {}
        stages["dense"] = merge_rankings([o["dense_rank"] for o in observed])
        stages["lexical"] = merge_rankings([o["lexical_rank"] for o in observed])
        stages["textRRF"] = merge_rankings(
            [sorted(o["text_rrf"], key=lambda k: (-o["text_rrf"][k], k)) for o in observed]
        )
        stages["PPR"] = merge_rankings(
            [sorted(o["graph_norm"], key=lambda k: (-o["graph_norm"][k], k)) for o in observed]
        )
        stages["skylineMerged"] = merge_rankings([o["ranking"] for o in observed])
        stages["headingPriority"] = result["rankedFamilyIds"]
        stages["selectedFamilies"] = result["selectionTrace"]["selectedFamilies"]
        groups = evidence_requirement_groups(case)
        scores = {
            stage: score_retrieval_case(groups, [units[f] for f in ids]).model_dump(
                mode="json", by_alias=True
            )
            for stage, ids in stages.items()
        }
        actual = retriever.evidence_for_result(result)
        actual_score = score_retrieval_case(groups, visible_context(actual, sources)).model_dump(
            mode="json", by_alias=True
        )
        expected = saved[key]
        parity = [e.model_dump(mode="json", by_alias=True) for e in actual] == expected[
            "evidence"
        ] and actual_score == expected["score"]
        rows.append(
            {
                "caseId": key,
                "plan": plans[key],
                "documentIds": expected["documentIds"],
                "rankings": stages,
                "scores": scores,
                "actualScore": actual_score,
                "savedReplayExactParity": parity,
                "selectionTrace": result["selectionTrace"],
                "rankObservations": [
                    {**o, "candidates": sorted(o["candidates"])} for o in observed
                ],
            }
        )
        print(f"rank {key}: observed {len(observed)} queries, saved parity={parity}", flush=True)
    if any(_digest(root / p) != h for p, h in hashes.items()):
        raise ValueError("Rank input drift")
    # Diagnostic-only queries: never add benchmark vectors to a serving bundle.
    texts = sorted(memo.vectors)
    np.savez_compressed(
        output / "query-vectors.npz",
        texts=np.array(texts),
        vectors=np.asarray([memo.vectors[t] for t in texts], dtype=np.float32),
    )
    query_hash = hashlib.sha256(
        b"".join(
            t.encode() + np.asarray(memo.vectors[t], dtype=np.float32).tobytes() for t in texts
        )
    ).hexdigest()
    summary = {}
    for stage in rows[0]["scores"]:
        summary[stage] = {
            metric: sum(r["scores"][stage][metric] for r in rows) / len(rows)
            for metric in ("recallAt5", "mrrAt5", "finalContextRecall")
        }
    with (output / "cases.json").open("x", encoding="utf-8") as stream:
        json.dump(rows, stream, ensure_ascii=False)
    report = {
        "status": "COMPLETE_OFFLINE_SAME_FAMILY_DIAGNOSTIC",
        "providerCalls": 0,
        "caseCount": len(rows),
        "queryCount": len(texts),
        "queryVectorHash": query_hash,
        "exactSavedParity": sum(r["savedReplayExactParity"] for r in rows),
        "inputHashes": hashes,
        "stages": summary,
        "limits": [
            "Unbudgeted intermediate family ranks are diagnostic only",
            "PPR/text use actual locals; intermediate merged views are diagnostic retrievers",
            "Fresh local vectors are saved; T129 parity is checked rather than assumed",
        ],
    }
    _write_new(output / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(diagnose_rank_stages(Path.cwd(), args.output), ensure_ascii=False))
