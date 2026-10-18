"""Generic regressions identified by live diagnostics; no benchmark replay or network."""
import asyncio
import json

import pytest
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.document_coverage import DocumentCoverageError
from test_document_generation_coverage import (
    DOCUMENTS,
    CaptureProvider,
    _claim,
    _coverage,
    _generate,
    _payload,
)
from test_evidence_clarification import _evidence, _pending
from test_evidence_clarification import _payload as _clar_payload


def test_valid_json_with_wrong_document_claim_links_is_schema_not_syntax_error():
    provider = CaptureProvider((_payload(
        [_claim(0), _claim(1)],
        {document: _coverage(indices=(0, 1)) for document in DOCUMENTS},
    ),))
    with capture_workflow_telemetry() as telemetry, pytest.raises(DocumentCoverageError):
        _generate(provider)
    assert telemetry.output_attempts[0].error_code == "INVALID_SCHEMA"
    assert telemetry.output_attempts[0].field_paths == ("documentCoverage.claimIndices",)


def test_grounded_clarification_corrects_contradictory_flags_with_same_input():
    invalid = _clar_payload(required=True, conditional=True)
    corrected = _clar_payload(required=True, conditional=False)
    provider = FakeJsonChatProvider(
        model="fake", responses=(json.dumps(invalid), json.dumps(corrected)),
    )
    with capture_workflow_telemetry() as telemetry:
        decision = asyncio.run(ClarificationAgent(provider).resolve(
            "Xác định lộ trình của riêng tôi.", QuestionContext(), _evidence(), _pending(),
        ))
    assert decision.required and not decision.answerable_conditionally
    assert len(provider.calls) == 2
    assert provider.calls[0][1].content == provider.calls[1][1].content
    assert telemetry.output_attempts[0].error_code == "INVALID_SCHEMA"
    correction = provider.calls[1][0].content
    assert "answerableConditionally=false" in correction
    assert "supported=false" not in correction


def test_grounded_clarification_never_accepts_persistent_invented_quote():
    invalid = _clar_payload(required=True, conditional=False)
    invalid["requirements"][0]["quote"] = "UNTRUSTED-PRIVATE-QUOTE"
    provider = FakeJsonChatProvider(model="fake", responses=(json.dumps(invalid),) * 2)
    from edu_law_rag.providers.chat import ProviderResponseError

    with capture_workflow_telemetry() as telemetry, pytest.raises(ProviderResponseError):
        asyncio.run(ClarificationAgent(provider).resolve(
            "Xác định lộ trình của riêng tôi.", QuestionContext(), _evidence(), _pending(),
        ))
    assert len(provider.calls) == 2
    assert len(telemetry.output_attempts) == 2
    assert "UNTRUSTED-PRIVATE-QUOTE" not in repr(telemetry)
    assert "UNTRUSTED-PRIVATE-QUOTE" not in provider.calls[1][0].content
