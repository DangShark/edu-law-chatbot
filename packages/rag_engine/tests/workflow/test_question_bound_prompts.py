"""Question-bound profile payloads preserve caller/source boundaries and legacy OFF."""

import asyncio
import copy
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow import question_bound
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import (
    Citation,
    ContextSlot,
    QuestionContext,
    VerificationStatus,
)
from edu_law_rag.workflow.grounded import (
    ClaimReference,
    GroundedClaim,
    GroundedDraft,
    GroundedGenerator,
    GroundedSection,
    QuestionPart,
)
from edu_law_rag.workflow.source_catalog import quote_catalog
from edu_law_rag.workflow.verification import CitationVerifier

QUESTION = "Xin tra cứu riêng quy tắc này."
RULE = "A review may be requested."
DOC = "synthetic"
CALLER = QuestionContext(cohort_code="QH2022")
NORMALIZED = QuestionContext(cohort_code="QH2022", program="Synthetic inferred program")
PARTS = (QuestionPart(question_id="Q1", question="Tra cứu quy tắc."),)


class Sources:
    def __init__(self, *, foreign=False):
        self.foreign = foreign

    def resolve(self, node):
        texts = {"rule": RULE, "exception": "A mandatory exception changes the conclusion."}
        return CitationMetadata(
            node_id=node, document_id="foreign" if self.foreign else DOC,
            document_number="SYNTHETIC", document_title="Synthetic",
            hierarchy_path=("Article", node), excerpt=texts[node],
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=7, canonical_page_end=7,
        )


def evidence(node="rule"):
    source = Sources().resolve(node)
    return Evidence(node_id=node, document_id=DOC, text=source.excerpt,
                    hierarchy_path=source.hierarchy_path, page_start=7, page_end=7,
                    retrieval_methods=(RetrievalMethod.TREE,), score=1)


def provider(*responses):
    return FakeJsonChatProvider(model="offline", responses=[json.dumps(item) for item in responses])


def grounded_payload():
    return {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [{
        "text": "Review is permitted on request.",
        "references": [{"evidenceId": "E1", "nodeId": "rule"}],
    }]}]}


def semantic_payload():
    return {"claims": [{"supported": True}], "complete": True,
            "applicable": True, "granular": True}


def draft():
    claim = GroundedClaim(text="Review is permitted on request.", references=(
        ClaimReference(evidence_id="E1", node_id="rule"),
    ))
    source = Sources().resolve("rule")
    citation = Citation(evidence_id="E1", node_id="rule", document_id=DOC,
                        document_number=source.document_number,
                        hierarchy_path=source.hierarchy_path, canonical_page=7)
    return GroundedDraft(answer=claim.text, claims=(claim,), citations=(citation,), sections=(
        GroundedSection(question_id="Q1", status="ANSWERED", claims=(claim,)),
    ))


def release_payload():
    return {"required": False, "missingSlots": [], "question": None,
            "answerableConditionally": False, "requirements": [], "release": {
                "kind": "IRRELEVANT_PENDING", "reason": "Only the rule was requested.",
                "inputQuote": None,
                "evidenceRefs": [{"evidenceId": "E1", "nodeId": "rule", "quote": RULE}],
            }}


def frame():
    return question_bound.build_question_frame(
        QUESTION, CALLER, NORMALIZED, question_parts=PARTS, required_document_ids=(DOC,),
    )


def assert_profile_payload(messages, shown=None):
    if shown is None:
        shown = (evidence(),)
    assert "QUESTION_BOUND_V1" in messages[0].content
    payload = json.loads(messages[1].content)
    assert payload["questionFrame"] == json.loads(json.dumps(frame()))
    assert payload["quoteCatalog"] == json.loads(json.dumps(quote_catalog(shown, Sources())))
    assert payload["questionFrame"]["callerContext"].get("program") is None
    assert payload["questionFrame"]["normalizedContext"]["program"] == NORMALIZED.program
    assert "expectedAnswer" not in payload
    return payload


def test_pure_question_frame_keeps_original_question_facts_parts_and_scope():
    caller_before, normalized_before = CALLER.model_dump(), NORMALIZED.model_dump()
    parts = PARTS + (QuestionPart(question_id="Q2", question="Nêu điều kiện."),)
    value = question_bound.build_question_frame(
        QUESTION, CALLER, NORMALIZED, question_parts=parts, required_document_ids=(DOC, "other"),
    )
    assert value["profile"] == "QUESTION_BOUND_V1"
    assert value["question"] == QUESTION
    assert value["callerContext"]["cohortCode"] == "QH2022"
    assert value["callerContext"].get("program") is None
    assert value["normalizedContext"]["program"] == NORMALIZED.program
    assert value["questionParts"] == [part.model_dump(by_alias=True) for part in parts]
    assert tuple(value["requiredDocumentIds"]) == (DOC, "other")
    assert CALLER.model_dump() == caller_before and NORMALIZED.model_dump() == normalized_before


def test_question_frame_uses_full_question_as_q1_without_adding_facts_or_scope():
    value = question_bound.build_question_frame(QUESTION, CALLER, NORMALIZED)
    assert value["questionParts"] == [{"questionId": "Q1", "question": QUESTION}]
    assert tuple(value["requiredDocumentIds"]) == ()


@pytest.mark.parametrize("repair", [False, True])
def test_generation_and_repair_share_question_frame_catalog_without_extra_calls(repair):
    p = provider(grounded_payload())
    result = asyncio.run(GroundedGenerator(
        p, Sources(), question_bound_answerability=True,
    ).generate(QUESTION, NORMALIZED, (evidence(),), caller_context=CALLER,
               question_parts=PARTS, required_document_ids=(DOC,),
               repair_feedback="Correct the prior application." if repair else None))
    assert result.citations[0].node_id == "rule"
    assert len(p.calls) == 1
    payload = assert_profile_payload(p.calls[0])
    assert payload["question"] == QUESTION
    assert payload["evidence"][0]["text"] == RULE


def test_post_retrieval_clarification_uses_same_frame_not_normalized_caller_facts():
    p = provider(release_payload())
    pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PERIOD,),
                                    question="Which term?")
    result = asyncio.run(ClarificationAgent(
        p, source_bound_release=True, sources=Sources(), question_bound_answerability=True,
    ).resolve(QUESTION, NORMALIZED, (evidence(),), pending, caller_context=CALLER,
              question_parts=PARTS, required_document_ids=(DOC,)))
    assert result.required is False
    assert len(p.calls) == 1
    assert_profile_payload(p.calls[0])


def test_verifier_semantic_and_holistic_share_frame_but_keep_relevant_citation_gate():
    shown = (evidence(), evidence("exception"))
    p = provider(semantic_payload(), {
        "evidenceAudit": [{"evidenceId": "E1", "relevant": True, "covered": True},
                          {"evidenceId": "E2", "relevant": True, "covered": True}],
        "consistent": True, "applicable": True,
    })
    result = asyncio.run(CitationVerifier(
        p, Sources(), question_bound_answerability=True,
    ).verify(QUESTION, NORMALIZED, shown, draft(), caller_context=CALLER,
             question_parts=PARTS, required_document_ids=(DOC,)))
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is True
    assert result.issues == ("INCOMPLETE_EVIDENCE", "UNCOVERED_RELEVANT_EVIDENCE:E2")
    assert len(p.calls) == 2
    for messages in p.calls:
        assert_profile_payload(messages, shown)


@pytest.mark.parametrize("role", ["generation", "clarification", "verification"])
def test_explicit_off_keeps_legacy_system_payload_and_call_count_identical(role):
    captures = []
    for settings in ({}, {"question_bound_answerability": False}):
        if role == "generation":
            p = provider(grounded_payload())
            asyncio.run(GroundedGenerator(p, Sources(), **settings).generate(
                QUESTION, NORMALIZED, (evidence(),), question_parts=PARTS,
            ))
        elif role == "clarification":
            p = provider(release_payload())
            pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PERIOD,),
                                            question="Which term?")
            asyncio.run(ClarificationAgent(p, sources=Sources(), source_bound_release=True,
                                           **settings).resolve(
                QUESTION, NORMALIZED, (evidence(),), pending,
            ))
        else:
            p = provider(semantic_payload())
            asyncio.run(CitationVerifier(p, Sources(), **settings).verify(
                QUESTION, NORMALIZED, (evidence(),), draft(),
            ))
        captures.append(copy.deepcopy(p.calls))
        assert len(p.calls) == 1
        assert "QUESTION_BOUND_V1" not in p.calls[0][0].content
        payload = json.loads(p.calls[0][1].content)
        assert "questionFrame" not in payload and "quoteCatalog" not in payload
    assert captures[0] == captures[1]


@pytest.mark.parametrize("defect", ["missing_release", "source_as_caller_fact", "foreign_source"])
def test_question_bound_profile_cannot_bypass_existing_source_or_release_guards(defect):
    value = release_payload()
    if defect == "missing_release":
        value["release"] = None
    elif defect == "source_as_caller_fact":
        value["release"].update(kind="DECISIVE_FACT", inputQuote=RULE)
    p = provider(value, value)
    pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PERIOD,),
                                    question="Which term?")
    with pytest.raises(ProviderResponseError):
        asyncio.run(ClarificationAgent(
            p, source_bound_release=True, sources=Sources(foreign=defect == "foreign_source"),
            question_bound_answerability=True,
        ).resolve(QUESTION, NORMALIZED, (evidence(),), pending, caller_context=CALLER,
                  question_parts=PARTS, required_document_ids=(DOC,)))
    assert len(p.calls) == 2


@pytest.mark.parametrize("enabled", [False, True])
def test_initial_clarification_profile_keeps_raw_caller_and_full_question(enabled):
    question = "Em có được xem xét trường hợp này không?"
    p = provider({"required": False, "missingSlots": [], "question": None})
    result = asyncio.run(ClarificationAgent(
        p, sources=Sources(), source_bound_release=True,
        question_bound_answerability=enabled,
    ).evaluate(question, CALLER))
    assert result.required is False
    assert len(p.calls) == 1
    payload = json.loads(p.calls[0][1].content)
    if enabled:
        assert "QUESTION_BOUND_V1" in p.calls[0][0].content
        value = payload["questionFrame"]
        assert value["question"] == question
        assert value["questionParts"] == [{"questionId": "Q1", "question": question}]
        assert value["callerContext"]["cohortCode"] == CALLER.cohort_code
        assert value["callerContext"].get("program") is None
    else:
        assert "QUESTION_BOUND_V1" not in p.calls[0][0].content
        assert "questionFrame" not in payload and "quoteCatalog" not in payload


@pytest.mark.parametrize("consumer,conflict", [
    ("clarification", "sources_first_presentation"),
    ("generation", "sources_first_presentation"),
    ("verification", "sources_first_presentation"),
    ("verification", "rule_bound_review"),
    ("verification", "server_owned_rule_witnesses"),
    ("verification", "isolated_rule_review"),
    ("verification", "source_first_rule_review"),
    ("verification", "premise_bound_rule_review"),
    ("verification", "frozen_requirement_review"),
])
def test_conflicting_research_profile_is_rejected_before_any_provider_call(consumer, conflict):
    p = provider()
    settings = {"question_bound_answerability": True, conflict: True}
    with pytest.raises(ValueError):
        if consumer == "clarification":
            ClarificationAgent(p, sources=Sources(), **settings)
        elif consumer == "generation":
            GroundedGenerator(p, Sources(), **settings)
        else:
            CitationVerifier(p, Sources(), **settings)
    assert p.calls == ()
