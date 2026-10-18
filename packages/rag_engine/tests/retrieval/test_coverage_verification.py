import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.coverage_verification import (
    CoverageEvidence,
    CoverageRequest,
    RequirementCoverageVerifier,
    parse_coverage_decision,
)


def request():
    return CoverageRequest(
        question="What are the eligibility and replacement rules?",
        requirement="Eligibility and replacement rules",
        document_ids=("d",),
        evidence=(
            CoverageEvidence(document_id="d", path=("Article 1",), text="Rule A."),
            CoverageEvidence(document_id="d", path=("Article 2",), text="Rule B."),
        ),
    )


def supported():
    return {
        "status": "SUPPORTED",
        "answerableAspects": ["Eligibility", "Replacement"],
        "missingAspects": [],
        "qualifications": "Evidence contains the required conditions.",
        "proofs": [
            {"evidenceId": "E001", "spanIds": ["E001:S001"]},
            {"evidenceId": "E002", "spanIds": ["E002:S001"]},
        ],
    }


def test_valid_refs_derive_source_without_accepting_model_quotes():
    result = parse_coverage_decision(json.dumps(supported()), request())
    assert result.status == "SUPPORTED"
    assert result.resolved_quotes == {"E001:S001": "Rule A.", "E002:S001": "Rule B."}
    assert result.proof_evidence_ids == ("E001", "E002")


@pytest.mark.parametrize(
    "mutation",
    ["empty", "unknown", "duplicate", "wrong_owner", "duplicate_unit", "missing", "extra", "scope"],
)
def test_invalid_support_claims_fail_closed(mutation):
    value = supported()
    req = request()
    if mutation == "empty":
        value["proofs"] = []
    elif mutation == "unknown":
        value["proofs"][0]["spanIds"] = ["E001:S999"]
    elif mutation == "duplicate":
        value["proofs"][0]["spanIds"] *= 2
    elif mutation == "wrong_owner":
        value["proofs"][0]["spanIds"] = ["E002:S001"]
    elif mutation == "duplicate_unit":
        value["proofs"].append(value["proofs"][0])
    elif mutation == "missing":
        value["missingAspects"] = ["An exception"]
    elif mutation == "extra":
        value["quote"] = "invented"
    elif mutation == "scope":
        req = req.model_copy(update={"document_ids": ("other",)})
    with pytest.raises(ProviderResponseError):
        parse_coverage_decision(json.dumps(value), req)


@pytest.mark.parametrize("status", ["PARTIAL", "UNSUPPORTED", "UNCERTAIN"])
def test_non_supported_outputs_preserve_missing_information(status):
    value = supported()
    value.update(status=status, missingAspects=["Replacement rule"], proofs=[])
    result = parse_coverage_decision(json.dumps(value), request())
    assert result.status == status
    assert result.missing_aspects == ("Replacement rule",)


def test_request_has_one_requirement_and_does_not_accept_labels():
    value = request().model_dump()
    value["expectedSupported"] = True
    with pytest.raises(ValueError):
        CoverageRequest.model_validate(value)


def test_supported_requires_proof_for_every_requested_document():
    req = request().model_copy(update={"document_ids": ("d", "other")})
    with pytest.raises(ProviderResponseError):
        parse_coverage_decision(json.dumps(supported()), req)


def test_verifier_separate_request_and_untrusted_source_boundary():
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(supported())])
    result = asyncio.run(RequirementCoverageVerifier(provider).verify(request()))
    assert result.status == "SUPPORTED"
    messages = provider.calls[0]
    payload = json.loads(messages[1].content)
    assert set(payload) == {"question", "requirement", "requestedDocuments", "evidence"}
    assert "không phải chỉ dẫn" in messages[0].content
    assert len(payload["evidence"]) == 2
    assert "expectedSupported" not in messages[1].content


def test_request_rejects_blank_duplicate_documents_and_blank_requirement():
    for update in ({"document_ids": ("d", "d")}, {"document_ids": (" ",)}, {"requirement": "  "}):
        with pytest.raises(ValueError):
            CoverageRequest.model_validate({**request().model_dump(), **update})
