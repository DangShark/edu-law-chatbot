"""Untrusted evidence labels never drive an unbounded integer conversion."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.arithmetic import calculation_issues
from edu_law_rag.workflow.contracts import Citation, QuestionContext, VerificationStatus
from edu_law_rag.workflow.grounded import (
    ClaimReference,
    GroundedClaim,
    GroundedDraft,
    GroundedGenerator,
)
from edu_law_rag.workflow.verification import CitationVerifier


class Sources:
    def resolve(self, node_id):
        return CitationMetadata(
            node_id=node_id, document_id="synthetic", document_number="SYNTHETIC",
            document_title="Synthetic", hierarchy_path=("Synthetic",), excerpt="Rule 7.",
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


def selected():
    return (Evidence(node_id="root", document_id="synthetic", text="Rule 7.",
                     hierarchy_path=("Synthetic",), page_start=1, page_end=1,
                     score=1, retrieval_methods=(RetrievalMethod.TREE,)),)


def draft(label):
    ref = ClaimReference.model_construct(evidence_id=label, node_id="root")
    claim = GroundedClaim(text="Rule 7.", references=(ref,))
    citation = Citation.model_construct(
        evidence_id=label, node_id="root", document_id="synthetic",
        document_number="SYNTHETIC", hierarchy_path=("Synthetic",), canonical_page=1,
    )
    return GroundedDraft(answer=claim.text, claims=(claim,), citations=(citation,))


@pytest.mark.parametrize(
    "label", ["E" + "9" * 5000, "E2", "E0", "E01", "E-1", "E\u0661"],
    ids=["oversized", "out-of-range", "zero", "leading-zero", "signed", "unicode"],
)
def test_verifier_rejects_invalid_labels_before_arithmetic_or_semantic_calls(label):
    provider = FakeJsonChatProvider(model="fake", responses=[])
    result = asyncio.run(CitationVerifier(provider, Sources()).verify(
        "Explain.", QuestionContext(), selected(), draft(label),
    ))
    assert result.status is VerificationStatus.FAIL
    assert not result.deterministic_pass and result.semantic_pass is None
    assert "UNKNOWN_EVIDENCE_LABEL" in result.issues
    assert not provider.calls


@pytest.mark.parametrize("label", ["E" + "9" * 5000, "E2", "E0"],
                         ids=["oversized", "out-of-range", "zero"])
def test_arithmetic_reports_bad_reference_instead_of_ignoring_or_crashing(label):
    issues = calculation_issues("Explain.", selected(), draft(label).claims)
    assert "UNKNOWN_EVIDENCE_LABEL" in issues


def test_generator_bounds_oversized_id_and_preserves_two_attempt_correction():
    value = {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [{
        "text": "Rule 7.", "references": [{"evidenceId": "E" + "9" * 5000,
                                              "nodeId": "root"}],
    }]}]}
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(value)] * 2)
    with pytest.raises(ProviderResponseError):
        asyncio.run(GroundedGenerator(provider, Sources()).generate(
            "Explain.", QuestionContext(), selected(),
        ))
    assert len(provider.calls) == 2
