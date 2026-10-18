import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.telemetry import capture_workflow_telemetry, measure_stage
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator, QuestionPart
from test_grounded import FakeSources, evidence


def sections(ids):
    return json.dumps(
        {
            "sections": [
                {
                    "questionId": identifier,
                    "status": "ANSWERED",
                    "missingInformation": None,
                    "claims": [
                        {
                            "text": "Quy định có nguồn.",
                            "references": [{"evidenceId": "E1", "nodeId": "child"}],
                        }
                    ],
                }
                for identifier in ids
            ]
        }
    )


@pytest.mark.parametrize(
    "expected_ids,wrong_ids",
    [
        (["Q1", "Q2"], ["Q1", "Q1"]),
        (["Q1", "Q2"], ["Q1"]),
        (["Q1", "Q2"], ["Q2", "Q1"]),
        (["Q1", "Q2", "Q3", "Q4"], ["Q1", "Q2", "Q3", "Q3"]),
        (["Q1", "Q2", "Q3", "Q4"], ["Q4", "Q3", "Q2", "Q1"]),
        (["Q1", "Q2", "Q3", "Q4"], ["Q1", "Q2", "Q4"]),
    ],
)
def test_alignment_rejection_is_distinct_and_correction_names_only_expected_ids(
    expected_ids, wrong_ids,
):
    provider = FakeJsonChatProvider(
        model="fake", responses=[sections(wrong_ids), sections(expected_ids)]
    )
    parts = tuple(
        QuestionPart(question_id=identifier, question=f"Điều kiện {identifier}?")
        for identifier in expected_ids
    )
    with capture_workflow_telemetry() as telemetry, measure_stage("generation"):
        draft = asyncio.run(
            GroundedGenerator(provider, FakeSources()).generate(
                "Hai điều kiện?", QuestionContext(), (evidence(),), question_parts=parts
            )
        )
    assert [section.question_id for section in draft.sections] == expected_ids
    assert telemetry.output_attempts[0].error_code == "INVALID_SCHEMA"
    assert telemetry.output_attempts[0].field_paths == ("sections.questionId",)
    correction = provider.calls[1][0].content
    assert "SECTION_ALIGNMENT" in correction
    assert "questionId: " + ", ".join(expected_ids) in correction
    assert provider.calls[0][1].content == provider.calls[1][1].content
    assert len(provider.calls) == 2


def test_persistent_alignment_failure_keeps_two_attempt_cap_and_original_input():
    provider = FakeJsonChatProvider(model="fake", responses=[sections(["Q2"])] * 2)
    parts = (QuestionPart(question_id="Q1", question="Điều kiện?"),)
    with capture_workflow_telemetry() as telemetry, pytest.raises(ProviderResponseError):
        asyncio.run(GroundedGenerator(provider, FakeSources()).generate(
            "Điều kiện?", QuestionContext(), (evidence(),), question_parts=parts,
        ))
    assert len(provider.calls) == 2
    assert len(telemetry.output_attempts) == 2
    assert all(item.error_code == "INVALID_SCHEMA" for item in telemetry.output_attempts)
    assert provider.calls[0][1].content == provider.calls[1][1].content


def test_valid_four_part_output_needs_no_correction():
    identifiers = ["Q1", "Q2", "Q3", "Q4"]
    provider = FakeJsonChatProvider(model="fake", responses=[sections(identifiers)])
    draft = asyncio.run(GroundedGenerator(provider, FakeSources()).generate(
        "Bốn điều kiện?", QuestionContext(), (evidence(),),
        question_parts=tuple(
            QuestionPart(question_id=identifier, question=f"Điều kiện {identifier}?")
            for identifier in identifiers
        ),
    ))
    assert [section.question_id for section in draft.sections] == identifiers
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    ("output", "code", "path"),
    [
        ('{"sections":', "INVALID_JSON", "$"),
        ('{"sections":[]}', "INVALID_SCHEMA", "sections"),
        (
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":[],"missingInformation":null}]}',
            "INVALID_SCHEMA",
            "sections.0",
        ),
    ],
)
def test_syntax_and_payload_validation_are_not_conflated(output, code, path):
    provider = FakeJsonChatProvider(model="fake", responses=[output])
    with (
        capture_workflow_telemetry() as telemetry,
        measure_stage("generation"),
        pytest.raises(ProviderResponseError),
    ):
        asyncio.run(
            GroundedGenerator(provider, FakeSources(), max_response_attempts=1).generate(
                "Điều kiện?", QuestionContext(), (evidence(),)
            )
        )
    assert telemetry.output_attempts[0].error_code == code
    assert path in telemetry.output_attempts[0].field_paths


def test_alignment_correction_does_not_echo_untrusted_question_id_or_raw_payload():
    provider = FakeJsonChatProvider(
        model="fake", responses=[sections(["SECRET-output-id"]), sections(["Q1"])]
    )
    with capture_workflow_telemetry() as telemetry:
        asyncio.run(
            GroundedGenerator(provider, FakeSources()).generate(
                "Điều kiện?", QuestionContext(), (evidence(),)
            )
        )
    assert "SECRET-output-id" not in provider.calls[1][0].content
    assert "SECRET-output-id" not in repr(telemetry)
