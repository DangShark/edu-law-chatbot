from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import EvidenceRequirementGroup, score_retrieval_case
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata


class Sources:
    def resolve(self, node: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node,
            document_id="doc",
            document_number="test",
            document_title="Test",
            hierarchy_path=("doc", node),
            excerpt=f"Rule text for {node}.",
            canonical_path="source.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


@pytest.fixture
def saved(tmp_path: Path) -> SimpleNamespace:
    source = tmp_path / "tmp/source"
    source.mkdir(parents=True)
    sources = Sources()
    units = tuple(
        Evidence(
            node_id=f"n{i}",
            document_id="doc",
            text=f"Rule text for n{i}.",
            hierarchy_path=("doc", f"n{i}"),
            page_start=1,
            page_end=1,
            score=1,
            retrieval_methods=(RetrievalMethod.TREE,),
        )
        for i in range(6)
    )
    group = EvidenceRequirementGroup.model_validate({"anyOf": [{"allOf": ["n5"]}]})
    score = score_retrieval_case(
        (group,), visible_context(units, sources), evaluate_precision=True
    ).model_dump(mode="json", by_alias=True)
    case = {
        "caseId": "test",
        "caseType": "DIRECT",
        "question": "Find the last rule",
        "evidence": [{"evidenceId": "hidden-gold", "nodeId": "n5"}],
        "requiredClaims": [
            {"claimId": "g", "supportOptions": [{"allOfEvidenceIds": ["hidden-gold"]}]}
        ],
    }
    candidate = tmp_path / "tmp/candidates.json"
    candidate.write_text(json.dumps([case]), encoding="utf-8")
    manifest = {
        "inputHashes": {"tmp/candidates.json": hashlib.sha256(candidate.read_bytes()).hexdigest()},
        "caseIds": ["test"],
        "protocol": "test",
    }
    (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    records = [
        {
            "caseId": "test",
            "variant": variant,
            "question": case["question"],
            "status": "READY",
            "finalRoute": route,
            "score": score,
            "evidence": [u.model_dump(mode="json", by_alias=True) for u in units],
            "scoringContext": [
                u.model_dump(mode="json", by_alias=True) for u in visible_context(units, sources)
            ],
            "textBytes": sum(len(u.text.encode()) for u in units),
        }
        for variant, route in (
            ("HIERARCHICAL_RAG_ONLY", "HIERARCHICAL_RAG"),
            ("ADAPTIVE", "HIERARCHICAL_RAG"),
            ("HYBRID_ONLY", "HYBRID_RAG"),
        )
    ]
    (source / "cases.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
    )
    return SimpleNamespace(
        root=tmp_path,
        source=source,
        candidate=candidate,
        output=tmp_path / "tmp/reranked",
        records=records,
    )
