"""Replay actual clarification guards; valid syntax is not legal correctness."""

import asyncio
import json

import pytest
from edu_law_eval.saved_workflow_diagnostics import (
    _restore_grounding_evidence,
    replay_grounding_decision,
)
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata


class Sources:
    def resolve(self, node):
        if node != "root":
            raise KeyError(node)
        return CitationMetadata(
            node_id=node, document_id="synthetic", document_number="Synthetic",
            document_title="Synthetic", hierarchy_path=("Synthetic",),
            excerpt="Only approved programs qualify.",
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


def replay(value):
    shown = Evidence(
        node_id="root", document_id="synthetic", hierarchy_path=("Synthetic",),
        text="Only approved programs qualify.", page_start=1, page_end=1,
        score=1, retrieval_methods=(RetrievalMethod.TREE,),
    )
    payload = {
        "question": "Please decide my personal eligibility.", "context": {},
        "pending": {"required": True, "missingSlots": ["PROGRAM"],
                    "question": "Which program?"},
    }
    return asyncio.run(replay_grounding_decision(
        payload, (shown,), Sources(), [json.dumps(value)] * 2,
    ))


def test_full_resolve_replay_detects_missing_release_after_schema_pass():
    result = replay({
        "required": False, "missingSlots": [], "question": None,
        "answerableConditionally": False, "requirements": [], "release": None,
    })
    assert result["outcome"] == "ERROR"
    assert [r["reason"] for r in result["rejections"]] == ["DOMAIN_MISSING_RELEASE"] * 2
    assert result["responsesConsumed"] == 2


def test_replay_keeps_source_mismatch_distinct_from_schema_failure():
    result = replay({
        "required": True, "missingSlots": ["PROGRAM"], "question": "Which program?",
        "answerableConditionally": False, "requirements": [{
            "slot": "PROGRAM", "evidenceId": "E1", "nodeId": "root",
            "quote": "Unapproved programs qualify.", "reason": "It affects eligibility.",
        }],
    })
    assert result["outcome"] == "ERROR"
    assert {r["reason"] for r in result["rejections"]} == {"SOURCE_QUOTE"}


def test_admitted_clarification_is_only_contract_valid_not_semantic_certification():
    result = replay({
        "required": True, "missingSlots": ["PROGRAM"], "question": "Which program?",
        "answerableConditionally": False, "requirements": [{
            "slot": "PROGRAM", "evidenceId": "E1", "nodeId": "root",
            "quote": "Only approved programs qualify.", "reason": "It affects eligibility.",
        }],
    })
    assert result["outcome"] == "CONTRACT_VALID_NOT_SEMANTIC_CERTIFICATION"
    assert result["rejections"] == []
    assert result["responsesConsumed"] == 1


def test_unknown_schema_field_does_not_get_reclassified_as_missing_evidence():
    result = replay({"required": True, "badField": "text"})
    assert result["outcome"] == "ERROR"
    assert {r["category"] for r in result["rejections"]} == {"SCHEMA"}


def test_saved_native_chunks_with_shared_node_keep_distinct_text_and_pages():
    raw = [Evidence(
        node_id="root", document_id="synthetic", hierarchy_path=("Synthetic",),
        text=text, page_start=page, page_end=page, score=1,
        retrieval_methods=(RetrievalMethod.TREE,),
    ).model_dump(mode="json", by_alias=True)
        for text, page in (("First chunk.", 1), ("Second chunk.", 2))]
    shown = [{"nodeId": r["nodeId"], "text": r["text"], "coveredNodeIds": []} for r in raw]
    restored = _restore_grounding_evidence(raw, shown, Sources())
    assert [(r.text, r.page_start) for r in restored] == [("First chunk.", 1), ("Second chunk.", 2)]
    shown[0]["text"] = "Changed payload."
    with pytest.raises(ValueError, match="presentation"):
        _restore_grounding_evidence(raw, shown, Sources())


def test_heading_replay_uses_expanded_page_bounds_from_actual_owner():
    article = "node:synthetic:regulation:article_2"
    leaf = article + ":clause_1"

    class HeadingSources(Sources):
        def resolve(self, node):
            meta = super().resolve("root")
            return meta.model_copy(update={
                "node_id": node, "canonical_page_start": 1 if node == article else 2,
                "canonical_page_end": 2,
                "source_fragments": ("Điều 2. Synthetic",) if node == article else (),
            })

    raw = Evidence(
        node_id=leaf, document_id="synthetic", hierarchy_path=("Synthetic",),
        text="Body.", page_start=2, page_end=2, score=1,
        retrieval_methods=(RetrievalMethod.TREE,),
    ).model_dump(mode="json", by_alias=True)
    shown = [{"nodeId": leaf, "text": "Điều 2. Synthetic\nBody.", "coveredNodeIds": []}]
    restored = _restore_grounding_evidence([raw], shown, HeadingSources())
    assert (restored[0].page_start, restored[0].page_end) == (1, 2)
