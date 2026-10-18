"""Caller-owned source references cannot be invented by semantic review output."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import Citation, QuestionContext, VerificationStatus
from edu_law_rag.workflow.grounded import ClaimReference, GroundedClaim, GroundedDraft
from edu_law_rag.workflow.verification import CitationVerifier


class Sources:
    def resolve(self, node_id):
        rules = {
            "first": "A signed request permits review, but not automatic approval.",
            "second": "The applicant must be notified before the second meeting.",
        }
        return CitationMetadata(
            node_id=node_id,
            document_id="synthetic",
            document_number="SYNTHETIC/2001",
            document_title="Synthetic regulation",
            hierarchy_path=("Article 1", node_id),
            excerpt=rules[node_id],
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def materials(two_claims=False):
    nodes = ("first", "second") if two_claims else ("first",)
    evidence = tuple(
        Evidence(
            node_id=node,
            document_id="synthetic",
            text=Sources().resolve(node).excerpt,
            hierarchy_path=("Article 1", node),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.LEXICAL,),
            score=1,
        )
        for node in nodes
    )
    claims = tuple(
        GroundedClaim(
            text=(
                "Review may be requested; approval is not automatic."
                if node == "first"
                else "The applicant must be notified before the next meeting."
            ),
            references=(ClaimReference(evidence_id=f"E{index}", node_id=node),),
        )
        for index, node in enumerate(nodes, 1)
    )
    citations = tuple(
        Citation(
            evidence_id=f"E{index}",
            node_id=node,
            document_id="synthetic",
            document_number="SYNTHETIC/2001",
            hierarchy_path=("Article 1", node),
            canonical_page=1,
        )
        for index, node in enumerate(nodes, 1)
    )
    return evidence, GroundedDraft(
        answer="\n".join(claim.text for claim in claims),
        claims=claims,
        citations=citations,
    )


def review(supported=True, rule_matches=True):
    return {
        "claims": [
            {
                "supported": supported,
                "sourceIndices": [0] if supported else [],
                "claimRequirement": "Permission to request review, not automatic approval.",
                "sourceRequirement": "A signed application permits a review request only.",
                "ruleMatches": rule_matches,
                "application": (
                    "The signed request satisfies the predicate; "
                    "approval remains discretionary."
                ),
            }
        ],
        "complete": True,
        "applicable": True,
        "granular": True,
    }


def verify(provider, *, two_claims=False):
    evidence, draft = materials(two_claims)
    return asyncio.run(
        CitationVerifier(
            provider,
            Sources(),
            rule_bound_review=True,
            server_owned_rule_witnesses=True,
        ).verify(
            "A signed request was submitted. What follows?", QuestionContext(), evidence, draft
        )
    )


@pytest.mark.parametrize(
    "supported,rule_matches,expected",
    [
        (True, True, VerificationStatus.PASS),
        (False, True, VerificationStatus.FAIL),
        (True, False, VerificationStatus.FAIL),
        (False, False, VerificationStatus.FAIL),
    ],
)
def test_valid_semantic_verdicts_remain_distinct_from_schema_failure(
    supported,
    rule_matches,
    expected,
):
    provider = FakeJsonChatProvider(
        model="fake", responses=(json.dumps(review(supported, rule_matches)),)
    )
    result = verify(provider)
    assert result.status is expected
    assert result.deterministic_pass is True
    assert result.semantic_pass is (expected is VerificationStatus.PASS)
    assert result.issues == (
        () if expected is VerificationStatus.PASS else ("UNSUPPORTED_CLAIM_1",)
    )
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    "mutation",
    [
        {"sourceIndices": []},
        {"sourceIndices": [-1]},
        {"sourceIndices": [1]},
        {"sourceIndices": [0, 0]},
        {"sourceIndices": ["0"]},
        {"sourceIndices": [True]},
        {"claimRequirement": ""},
        {"claimRequirement": " "},
        {"claimRequirement": "x" * 161},
        {"sourceRequirement": ""},
        {"sourceRequirement": "x" * 161},
        {"application": ""},
        {"application": "x" * 601},
        {"evidenceId": "E99"},
        {"ruleQuotes": []},
    ],
)
def test_wrong_local_source_index_or_witness_shape_fails_closed(mutation):
    invalid = review()
    invalid["claims"][0].update(mutation)
    content = json.dumps(invalid)
    provider = FakeJsonChatProvider(model="fake", responses=(content, content))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 2
    assert provider.calls[0][1].content == provider.calls[1][1].content


def test_source_indices_are_per_claim_not_flattened_across_other_claims():
    invalid = review()
    invalid["claims"].append(review()["claims"][0])
    invalid["claims"][1] = {**invalid["claims"][1], "sourceIndices": [1]}
    # Claim 2 has one own cited source at index 0; global source 1 is not its local index.
    content = json.dumps(invalid)
    provider = FakeJsonChatProvider(model="fake", responses=(content, content))
    with pytest.raises(ProviderResponseError):
        verify(provider, two_claims=True)
    assert len(provider.calls) == 2


def test_unsupported_false_does_not_allow_out_of_bounds_source_indices():
    invalid = review(supported=False)
    invalid["claims"][0]["sourceIndices"] = [5]
    content = json.dumps(invalid)
    provider = FakeJsonChatProvider(model="fake", responses=(content, content))
    with pytest.raises(ProviderResponseError):
        verify(provider)
    assert len(provider.calls) == 2


def test_schema_correction_keeps_original_input_and_preserves_negative_verdict():
    invalid = review()
    invalid["claims"][0]["sourceIndices"] = [1]
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(invalid),
            json.dumps(review(rule_matches=False)),
        ),
    )
    result = verify(provider)
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert len(provider.calls) == 2


def test_server_owned_flag_default_preserves_original_rule_quote_contract():
    evidence, draft = materials()
    content = {
        "claims": [
            {
                "supported": True,
                "ruleQuotes": [
                    {
                        "evidenceId": "E1",
                        "nodeId": "first",
                        "quote": Sources().resolve("first").excerpt,
                    }
                ],
                "application": "The signed request satisfies the condition.",
            }
        ],
        "complete": True,
        "applicable": True,
        "granular": True,
    }
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(content),))
    result = asyncio.run(
        CitationVerifier(provider, Sources(), rule_bound_review=True).verify(
            "A signed request was submitted.",
            QuestionContext(),
            evidence,
            draft,
        )
    )
    assert result.status is VerificationStatus.PASS
