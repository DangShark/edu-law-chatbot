"""Metadata-only diagnostic selection and literal source packets, before model output."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.baseline_comparison import _digest, _write_new
from edu_law_eval.v6_receipt import PROTOCOL_DIR

SOURCE_FILE = "tmp/t117/v6-fixed12-source-20261014.json"
AUDIT_FILE = "tmp/t117/v6-random24-selection-20261014.json"
TYPES = ("DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION")
METHODS = ("B1_DENSE", "B2_HYBRID", "B3_GRAPH", "ADAPTIVE")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def _select(cases: Sequence[Mapping[str, Any]], kind: str, seed: str, count: int) -> list[str]:
    families = [row for row in cases if row["caseType"] == kind]
    if len({row["questionFamilyId"] for row in families}) != len(families):
        raise ValueError("Selection requires unique frozen families")
    if len(families) < count:
        raise ValueError("Not enough families for declared selection")
    return [str(row["caseId"]) for row in sorted(families, key=lambda row:
        _hash(f"{seed}:{row['questionFamilyId']}"))[:count]]


def fixed_ids(cases: Sequence[Mapping[str, Any]]) -> list[str]:
    return [case_id for kind in TYPES for case_id in
            _select(cases, kind, "t117-fixed12-v1:20261013", 4)]


def random_audit_pairs(cases: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    return [{"caseId": case_id, "method": method, "caseType": kind}
            for kind in TYPES for method in METHODS for case_id in
            _select(cases, kind, f"t117-audit-v5:20261013:{method}", 2)]


def validate_source_packet(packet: Mapping[str, Any]) -> None:
    if packet.get("reviewProvenance") != "USER_DELEGATED_AI":
        raise ValueError("Explicit review provenance required")
    for case in packet["cases"]:
        if set(case) != {"caseId", "question", "context", "evidence",
                         "requiredDocumentIds", "questionParts"}:
            raise ValueError("Unexpected source packet fields; no reference or claim text")
        QuestionContext.model_validate(case["context"])
        evidence = [Evidence.model_validate(value) for value in case["evidence"]]
        if not evidence or len(json.dumps(case["evidence"], ensure_ascii=False).encode()) > 36000:
            raise ValueError("CONTEXT_INCOMPLETE or source byte cap exceeded")
        if set(case["requiredDocumentIds"]) != {item.document_id for item in evidence}:
            raise ValueError("Source document coverage differs")


def prepare_v6_sources(root: Path) -> dict[str, Any]:
    """Select full cited articles with surrounding conditions; no answers in query payload."""
    sample = root / PROTOCOL_DIR / "sample/sample.json"
    cases = json.loads(sample.read_text(encoding="utf8"))
    by_id = {case["caseId"]: case for case in cases}
    sources = bookrag_sources(root)
    controls, audit = [], []
    source_hashes = {str(sample): _digest(sample)}
    for case_id in fixed_ids(cases):
        case = by_id[case_id]
        articles = sorted({entry["nodeId"].split(":clause_")[0]
                           for entry in case["evidence"]})
        evidence = []
        for node_id in articles:
            meta = sources.resolve(node_id)
            canonical = root / meta.canonical_path
            source_hashes[str(canonical)] = _digest(canonical)
            evidence.append(Evidence(
                node_id=node_id, document_id=meta.document_id, text=meta.excerpt,
                hierarchy_path=meta.hierarchy_path, page_start=meta.canonical_page_start,
                page_end=meta.canonical_page_end, score=1,
                covered_node_ids=meta.covered_node_ids,
                retrieval_methods=(RetrievalMethod.TREE,),
            ).model_dump(mode="json", by_alias=True))
        controls.append({"caseId": case_id, "question": case["question"], "context": {},
            "evidence": evidence,
            "requiredDocumentIds": sorted({item["documentId"] for item in evidence}),
            "questionParts": [{"questionId": "Q1", "question": case["question"]}]})
        for entry in case["evidence"]:
            meta = sources.resolve(entry["nodeId"])
            if " ".join(entry["quote"].split()) not in " ".join(meta.excerpt.split()):
                raise ValueError(f"Source quote differs for {case_id}")
            audit.append({"caseId": case_id, "nodeId": entry["nodeId"],
                "quote": entry["quote"], "canonicalPath": meta.canonical_path,
                "page": entry["canonicalPdfPage"], "parentArticleIncluded": True})
    packet = {"profile": "V6_FIXED12_LITERAL_V1", "cases": controls,
              "reviewProvenance": "USER_DELEGATED_AI", "inputHashes": source_hashes,
              "reviewStatus": "PENDING_SOURCE_REVIEW", "sourceAudit": audit}
    validate_source_packet(packet)
    _write_new(root / SOURCE_FILE, packet)
    _write_new(root / AUDIT_FILE, {"pairs": random_audit_pairs(cases),
        "sampleSha256": _digest(sample), "selectionBeforeOutputs": True})
    return packet


def validate_v6_sources(root: Path) -> dict[str, Any]:
    packet: dict[str, Any] = json.loads((root / SOURCE_FILE).read_text(encoding="utf8"))
    validate_source_packet(packet)
    if packet.get("reviewStatus") != "SOURCE_REVIEWED":
        raise ValueError("Fixed source review incomplete")
    sample_path = root / PROTOCOL_DIR / "sample/sample.json"
    sample = json.loads(sample_path.read_text(encoding="utf8"))
    if [case["caseId"] for case in packet["cases"]] != fixed_ids(sample):
        raise ValueError("Fixed selection differs from frozen metadata")
    selected = json.loads((root / AUDIT_FILE).read_text(encoding="utf8"))
    if selected != {"pairs": random_audit_pairs(sample),
                    "sampleSha256": _digest(sample_path), "selectionBeforeOutputs": True}:
        raise ValueError("Random review selection differs")
    sources = bookrag_sources(root)
    by_id = {case["caseId"]: case for case in sample}
    for case in packet["cases"]:
        if case["question"] != by_id[case["caseId"]]["question"] or case["context"] != {}:
            raise ValueError("Fixed question or context differs")
        for value in case["evidence"]:
            evidence = Evidence.model_validate(value)
            metadata = sources.resolve(evidence.node_id)
            if evidence.text != metadata.excerpt or evidence.document_id != metadata.document_id:
                raise ValueError("Fixed source text differs from canonical resolver")
    if any(not Path(path).resolve().is_relative_to(root) or _digest(Path(path)) != sha
           for path, sha in packet["inputHashes"].items()):
        raise ValueError("INPUT_DRIFT: source packet inputs changed")
    return packet
