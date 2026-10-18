"""Rescore captured retrieval contexts without rerouting or model calls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, summarize_records, visible_context
from edu_law_eval.retrieval_scoring import METRIC_PROTOCOL_VERSION, score_retrieval_case


def _verify_sources(root: Path, hashes: dict[str, str]) -> None:
    for relative, expected in hashes.items():
        name = relative.replace("\\", "/")
        if not name.startswith(("data/", "configs/retrieval/")):
            continue
        path = (root / name).resolve()
        boundary = root / ("data" if name.startswith("data/") else "configs/retrieval")
        if not path.is_relative_to(boundary):
            raise ValueError("Saved source hash path escapes locked source roots")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Saved source hash differs: {name}")


def rescore_saved_retrieval(
    *,
    repository_root: Path,
    candidate_path: Path,
    hybrid_artifact: Path,
    comparison_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    root, output = repository_root.resolve(), output_dir.resolve()
    if not output.is_relative_to(root / "tmp"):
        raise ValueError("Rescoring output must stay under repository tmp/")
    if output == comparison_dir.resolve():
        raise ValueError("Rescoring must not overwrite the original comparison")
    benchmark_hash = hashlib.sha256(candidate_path.read_bytes()).hexdigest()
    cases = {
        case["caseId"]: case
        for case in json.loads(candidate_path.read_text(encoding="utf-8"))
        if case["caseType"] in GROUNDED_TYPES
    }
    hybrid = json.loads(hybrid_artifact.read_text(encoding="utf-8"))
    manifest = json.loads((comparison_dir / "manifest.json").read_text(encoding="utf-8"))
    if hybrid["benchmarkSha256"] != benchmark_hash:
        raise ValueError("Saved benchmark hash differs")
    _verify_sources(root, hybrid["inputHashes"])
    _verify_sources(root, manifest["inputHashes"])
    sources = bookrag_sources(root)
    records = {
        (record["caseId"], record["variant"]): record
        for record in (
            json.loads(line)
            for line in (comparison_dir / "cases.jsonl").read_text(encoding="utf-8").splitlines()
        )
    }
    for case in hybrid["cases"]:
        evidence = []
        for node in case["after"]["nodeIds"]:
            source = sources.resolve(node)
            evidence.append(
                Evidence(
                    node_id=node,
                    document_id=source.document_id,
                    text=source.excerpt,
                    hierarchy_path=source.hierarchy_path,
                    page_start=source.canonical_page_start,
                    page_end=source.canonical_page_end,
                    score=1,
                    retrieval_methods=(RetrievalMethod.DENSE,),
                    covered_node_ids=source.covered_node_ids,
                )
            )
        text_bytes = sum(len(item.text.encode("utf-8")) for item in evidence)
        if text_bytes != case["after"]["textBytes"]:
            raise ValueError("Reconstructed Hybrid text bytes differ")
        record = {
            "caseId": case["caseId"],
            "variant": "HYBRID_ONLY",
            "status": "READY",
            "initialRoute": "HYBRID_RAG",
            "finalRoute": "HYBRID_RAG",
            "escalationReason": None,
            "trace": {"providerCallCount": 0},
            "textBytes": text_bytes,
            "evidence": [item.model_dump(mode="json", by_alias=True) for item in evidence],
        }
        records[(case["caseId"], "HYBRID_ONLY")] = record
    expected = {
        (case, variant) for case in cases for variant in ("HYBRID_ONLY", "BOOKRAG_ONLY", "ADAPTIVE")
    }
    if set(records) != expected:
        raise ValueError("Saved variants do not cover the same grounded cases")
    rescored = []
    for (case_id, _), original in records.items():
        record = dict(original)
        selected_evidence = tuple(Evidence.model_validate(item) for item in record["evidence"])
        units = visible_context(selected_evidence, sources)
        record["originalScore"] = record.get("score")
        record["score"] = (
            None
            if record["status"] == "ERROR"
            else score_retrieval_case(
                evidence_requirement_groups(cases[case_id]),
                units,
            ).model_dump(mode="json", by_alias=True)
        )
        record["scoringContext"] = [unit.model_dump(mode="json", by_alias=True) for unit in units]
        rescored.append(record)
    report = {
        "protocol": METRIC_PROTOCOL_VERSION,
        "benchmarkSha256": benchmark_hash,
        "modelOrNetworkCalls": 0,
        "contextReconstructedHybrid": True,
        "limitations": ["CANDIDATE_UNREVIEWED", "Rescore only; no retrieval changes"],
        **summarize_records(rescored, len(cases), include_hybrid=True),
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "rescored-cases.jsonl").write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in rescored),
        encoding="utf-8",
    )
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
