"""Independent source-bound verifier contract tests; no network or real case IDs."""

import asyncio
import copy
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import Citation, QuestionContext, VerificationStatus
from edu_law_rag.workflow.grounded import (
    ClaimReference,
    GroundedClaim,
    GroundedDraft,
    GroundedSection,
    GroundedSectionStatus,
    QuestionPart,
)
from edu_law_rag.workflow.verification import CitationVerifier

OPERATIVE = "Applicants who submit the signed form before noon may request review."
NEIGHBOR = "The review office opens from Monday to Friday."


class SyntheticSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        excerpts = {"rule": OPERATIVE, "neighbor": NEIGHBOR, "article": OPERATIVE + " " + NEIGHBOR}
        if node_id not in excerpts:
            raise KeyError(node_id)
        return CitationMetadata(
            node_id=node_id,
            document_id="synthetic-regulation",
            document_number="SYNTHETIC/2001",
            document_title="Synthetic test regulation",
            hierarchy_path=("Article 1", node_id),
            excerpt=excerpts[node_id],
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def evidence() -> tuple[Evidence, ...]:
    return (
        Evidence(
            node_id="article",
            document_id="synthetic-regulation",
            text=OPERATIVE + " " + NEIGHBOR,
            covered_node_ids=("rule", "neighbor"),
            hierarchy_path=("Article 1",),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.LEXICAL,),
            score=1.0,
        ),
    )


def draft(*, node_id: str = "rule") -> GroundedDraft:
    claim = GroundedClaim(
        text="The applicant may request review, but approval is not automatic.",
        references=(ClaimReference(evidence_id="E1", node_id=node_id),),
    )
    return GroundedDraft(
        answer=claim.text,
        claims=(claim,),
        citations=(
            Citation(
                evidence_id="E1",
                node_id=node_id,
                document_id="synthetic-regulation",
                document_number="SYNTHETIC/2001",
                hierarchy_path=("Article 1", node_id),
                canonical_page=1,
            ),
        ),
    )


def review(*, supported: bool = True) -> dict:
    return {
        "claims": [
            {
                "supported": supported,
                "ruleQuotes": (
                    [{"evidenceId": "E1", "nodeId": "rule", "quote": OPERATIVE}]
                    if supported
                    else []
                ),
                "application": (
                    "The supplied signed form was submitted before noon; "
                    "only review may be requested."
                ),
            }
        ],
        "complete": True,
        "applicable": True,
        "granular": True,
    }


def verify(provider, *, prepared_draft=None, question_parts=()):
    return asyncio.run(
        CitationVerifier(
            provider,
            SyntheticSources(),
            rule_bound_review=True,
        ).verify(
            "A signed form was submitted before noon. Can the applicant request review?",
            QuestionContext(),
            evidence(),
            prepared_draft or draft(),
            question_parts=question_parts,
        )
    )


@pytest.mark.parametrize("supported", [True, False])
def test_rule_bound_review_preserves_positive_and_negative_semantic_verdict(supported):
    provider = FakeJsonChatProvider(
        model="fake", responses=(json.dumps(review(supported=supported)),)
    )
    result = verify(provider)
    assert result.deterministic_pass is True
    assert result.semantic_pass is supported
    assert result.status is (VerificationStatus.PASS if supported else VerificationStatus.FAIL)
    assert result.issues == (() if supported else ("UNSUPPORTED_CLAIM_1",))


@pytest.mark.parametrize(
    "mutation",
    [
        {"ruleQuotes": []},
        {
            "ruleQuotes": [
                {
                    "evidenceId": "E1",
                    "nodeId": "rule",
                    "quote": "Invented permission to obtain approval.",
                }
            ]
        },
        {"ruleQuotes": [{"evidenceId": "E2", "nodeId": "rule", "quote": OPERATIVE}]},
        {"ruleQuotes": [{"evidenceId": "E1", "nodeId": "neighbor", "quote": NEIGHBOR}]},
        {"ruleQuotes": [{"evidenceId": "E1", "nodeId": "invented", "quote": OPERATIVE}]},
        {"ruleQuotes": [{"evidenceId": "E1", "nodeId": "rule", "quote": "may"}]},
        {"ruleQuotes": [{"evidenceId": "E1", "nodeId": "rule", "quote": "x" * 601}]},
        {"ruleQuotes": [{"evidenceId": "E1", "nodeId": "rule", "quote": NEIGHBOR}]},
        {"application": ""},
        {"application": " "},
        {"application": "x" * 601},
        {
            "ruleQuotes": [
                {"evidenceId": "E1", "nodeId": "rule", "quote": OPERATIVE, "trusted": True}
            ]
        },
    ],
)
def test_invalid_rule_witness_never_becomes_legal_pass(mutation):
    payload = review()
    payload["claims"][0].update(mutation)
    invalid = json.dumps(payload)
    provider = FakeJsonChatProvider(model="fake", responses=(invalid, invalid))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 2
    assert provider.calls[0][1].content == provider.calls[1][1].content


def test_same_document_uncited_node_is_not_a_witness_for_the_cited_rule():
    payload = review()
    payload["claims"][0]["ruleQuotes"] = [
        {"evidenceId": "E1", "nodeId": "rule", "quote": OPERATIVE},
    ]
    provider = FakeJsonChatProvider(
        model="fake", responses=(json.dumps(payload), json.dumps(payload))
    )
    with pytest.raises(ProviderResponseError):
        verify(provider, prepared_draft=draft(node_id="neighbor"))
    assert len(provider.calls) == 2


def test_invalid_witness_correction_does_not_rewrite_question_answer_or_sources():
    invalid = review()
    invalid["claims"][0]["ruleQuotes"][0]["quote"] = "A made-up rule unsupported by the source."
    valid = review(supported=False)
    provider = FakeJsonChatProvider(
        model="fake", responses=(json.dumps(invalid), json.dumps(valid))
    )
    result = verify(provider)
    assert result.status is VerificationStatus.FAIL
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert len(provider.calls) == 2
    assert provider.calls[0][1].content == provider.calls[1][1].content
    assert provider.calls[0][0].content != provider.calls[1][0].content


@pytest.mark.parametrize("missing_field", ["ruleQuotes", "application"])
def test_rule_bound_fields_cannot_be_omitted(missing_field):
    invalid = review()
    del invalid["claims"][0][missing_field]
    content = json.dumps(invalid)
    provider = FakeJsonChatProvider(model="fake", responses=(content, content))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 2


def test_legacy_default_still_accepts_legacy_boolean_wire_shape():
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(
                {
                    "claims": [{"supported": True}],
                    "complete": True,
                    "applicable": True,
                    "granular": True,
                }
            ),
        ),
    )
    result = asyncio.run(
        CitationVerifier(provider, SyntheticSources()).verify(
            "Can the applicant request review?",
            QuestionContext(),
            evidence(),
            draft(),
        )
    )
    assert result.status is VerificationStatus.PASS
    assert len(provider.calls) == 1


def test_unknown_citation_still_fails_before_opt_in_semantic_review():
    provider = FakeJsonChatProvider(model="fake", responses=())
    result = verify(provider, prepared_draft=draft(node_id="invented"))
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert provider.calls == ()


def test_rule_review_claim_count_is_corrected_at_most_once():
    invalid = review()
    invalid["claims"] = []
    content = json.dumps(invalid)
    provider = FakeJsonChatProvider(model="fake", responses=(content, content))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 2


def test_holistic_audit_has_actual_nodes_sections_and_question_parts():
    base = draft()
    second = base.claims[0].model_copy(
        update={"text": "A review request does not guarantee approval."}
    )
    claims = (base.claims[0], second)
    section = GroundedSection(
        question_id="Q1",
        status=GroundedSectionStatus.ANSWERED,
        claims=claims,
    )
    prepared = base.model_copy(update={
        "answer": "\n".join(claim.text for claim in claims),
        "claims": claims,
        "sections": (section,),
    })
    semantic = review()
    semantic["claims"].append(copy.deepcopy(semantic["claims"][0]))
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(semantic),
            json.dumps(
                {
                    "evidenceAudit": [{"evidenceId": "E1", "relevant": True, "covered": True}],
                    "consistent": True,
                    "applicable": True,
                }
            ),
        ),
    )
    part = QuestionPart(
        question_id="Q1", question="Can review be requested and is approval automatic?"
    )
    result = verify(provider, prepared_draft=prepared, question_parts=(part,))
    assert result.status is VerificationStatus.PASS
    holistic = json.loads(provider.calls[1][1].content)
    assert holistic["evidence"][0]["nodeId"] == "article"
    assert holistic["evidence"][0]["coveredNodeIds"] == ["rule", "neighbor"]
    assert holistic["questionParts"] == [part.model_dump(by_alias=True)]
    assert holistic["sections"] == [section.model_dump(mode="json", by_alias=True)]
