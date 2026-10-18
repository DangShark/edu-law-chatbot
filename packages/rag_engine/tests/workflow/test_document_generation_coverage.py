"""Requested document coverage is explicit without inventing unsupported claims."""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator, QuestionPart
from edu_law_rag.workflow.verification import CitationVerifier

DOCUMENTS = ("vnu_qd_5115_2014", "vnu_qd_3626_2022")


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        index = int(node_id.removeprefix("clause-"))
        return CitationMetadata(
            node_id=node_id,
            document_id=DOCUMENTS[index],
            document_number=("5115/2014", "3626/2022")[index],
            document_title="Test regulation",
            hierarchy_path=("Article", "Clause"),
            excerpt=f"Selected rule from version {index}.",
            canonical_path=f"source-{index}.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


class CaptureProvider(FakeJsonChatProvider):
    def __init__(self, responses: Sequence[str]) -> None:
        super().__init__(model="offline", responses=responses)
        self.schemas: list[dict[str, Any] | None] = []

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.schemas.append(current_output_schema())
        return await super().complete_json(messages)


def _evidence() -> tuple[Evidence, ...]:
    return tuple(
        Evidence(
            node_id=f"clause-{index}",
            document_id=document,
            text=f"Selected rule from version {index}.",
            hierarchy_path=("Article", "Clause"),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.DENSE,),
            score=1,
        )
        for index, document in enumerate(DOCUMENTS)
    )


def _claim(*indices: int) -> dict[str, Any]:
    return {
        "text": "A synthetic conclusion for this structural test.",
        "references": [
            {"evidenceId": f"E{index + 1}", "nodeId": f"clause-{index}"}
            for index in indices
        ],
    }


def _coverage(status: str = "ANSWERED", indices: tuple[int, ...] = (0,)) -> dict[str, Any]:
    return {
        "status": status,
        "claimIndices": list(indices),
        "missingInformation": (
            "Missing relevant source material." if status == "INSUFFICIENT_EVIDENCE" else None
        ),
    }


def _payload(
    claims: list[dict[str, Any]], coverage: dict[str, Any] | None
) -> str:
    value: dict[str, Any] = {
        "sections": [
            {
                "questionId": "Q1",
                "status": "ANSWERED",
                "claims": claims,
                "missingInformation": None,
            }
        ]
    }
    if coverage is not None:
        value["documentCoverage"] = coverage
    return json.dumps(value)


def _generate(provider: CaptureProvider, *, attempts: int = 1):
    return asyncio.run(
        GroundedGenerator(provider, Sources(), max_response_attempts=attempts).generate(
            "Compare the selected rules between the two requested regulations.",
            QuestionContext(),
            _evidence(),
            required_document_ids=DOCUMENTS,
        )
    )


def test_generation_schema_requires_each_requested_document_without_public_shape_change() -> None:
    coverage = {document: _coverage() for document in DOCUMENTS}
    provider = CaptureProvider((_payload([_claim(0, 1)], coverage),))

    draft = _generate(provider)

    schema = provider.schemas[0]
    assert schema is not None
    assert "documentCoverage" in schema["required"]
    requirement = schema["properties"]["documentCoverage"]
    assert requirement["type"] == "object"
    assert requirement["additionalProperties"] is False
    assert set(requirement["required"]) == set(DOCUMENTS)
    assert set(requirement["properties"]) == set(DOCUMENTS)
    assert {citation.document_id for citation in draft.citations} == set(DOCUMENTS)
    assert "documentCoverage" not in draft.model_dump(mode="json", by_alias=True)


def test_sections_that_silently_omit_a_requested_document_are_retried_locally() -> None:
    incomplete = _payload([_claim(1)], {DOCUMENTS[1]: _coverage()})
    complete = _payload([_claim(0, 1)], {document: _coverage() for document in DOCUMENTS})
    provider = CaptureProvider((incomplete, complete))

    draft = _generate(provider, attempts=2)

    assert len(provider.calls) == 2
    retry_instruction = provider.calls[1][0].content
    assert DOCUMENTS[0] in retry_instruction
    assert "document" in retry_instruction.casefold()
    assert {citation.document_id for citation in draft.citations} == set(DOCUMENTS)
    assert draft.claims[0].references[0].node_id == "clause-0"
    assert current_output_schema() is None


@pytest.mark.parametrize(
    "coverage",
    (
        {DOCUMENTS[1]: _coverage()},
        {DOCUMENTS[0]: _coverage(), DOCUMENTS[1]: _coverage()},
        {DOCUMENTS[0]: _coverage(indices=(9,)), DOCUMENTS[1]: _coverage()},
        {DOCUMENTS[0]: _coverage(indices=()), DOCUMENTS[1]: _coverage()},
    ),
)
def test_document_coverage_cannot_assert_an_uncited_or_missing_claim(
    coverage: dict[str, Any],
) -> None:
    provider = CaptureProvider((_payload([_claim(1)], coverage),))

    with pytest.raises(ProviderResponseError):
        _generate(provider)


def test_explicit_document_insufficiency_does_not_fabricate_citation_or_bypass_verifier() -> None:
    coverage = {
        DOCUMENTS[0]: _coverage("INSUFFICIENT_EVIDENCE", ()),
        DOCUMENTS[1]: _coverage(),
    }
    provider = CaptureProvider((_payload([_claim(1)], coverage),))

    draft = _generate(provider)
    verifier_provider = FakeJsonChatProvider(model="offline", responses=())
    result = asyncio.run(
        CitationVerifier(verifier_provider, Sources()).verify(
            "Compare the requested versions.", QuestionContext(), _evidence(), draft,
            required_document_ids=DOCUMENTS,
        )
    )

    assert {citation.document_id for citation in draft.citations} == {DOCUMENTS[1]}
    assert result.status == "FAIL"
    assert f"MISSING_DOCUMENT_COVERAGE:{DOCUMENTS[0]}" in result.issues
    assert not verifier_provider.calls


def test_document_contract_preserves_all_question_parts_in_requested_order() -> None:
    coverage = {DOCUMENTS[0]: _coverage(indices=(0,)), DOCUMENTS[1]: _coverage(indices=(1,))}
    content = json.loads(_payload([_claim(0)], coverage))
    content["sections"].append(
        {
            "questionId": "Q2", "status": "CONDITIONAL",
            "claims": [_claim(1)], "missingInformation": None,
        }
    )
    provider = CaptureProvider((json.dumps(content),))
    parts = (
        QuestionPart(question_id="Q1", question="What is the earlier rule?"),
        QuestionPart(question_id="Q2", question="What is the later conditional rule?"),
    )

    draft = asyncio.run(
        GroundedGenerator(provider, Sources(), max_response_attempts=1).generate(
            "Compare both rules.", QuestionContext(), _evidence(),
            question_parts=parts, required_document_ids=DOCUMENTS,
        )
    )

    assert tuple(section.question_id for section in draft.sections) == ("Q1", "Q2")
    assert tuple(section.status for section in draft.sections) == ("ANSWERED", "CONDITIONAL")
    assert len(draft.claims) == 2 and len(draft.citations) == 2


def test_multidocument_legacy_answer_cannot_silently_drop_requested_document() -> None:
    provider = CaptureProvider((_payload([_claim(1)], None),))

    with pytest.raises(ProviderResponseError):
        _generate(provider)


def test_single_document_generation_keeps_existing_wire_contract() -> None:
    provider = CaptureProvider((_payload([_claim(0)], None),))

    draft = asyncio.run(
        GroundedGenerator(provider, Sources(), max_response_attempts=1).generate(
            "Explain the selected rule.", QuestionContext(), _evidence(),
            required_document_ids=(DOCUMENTS[0],),
        )
    )

    assert len(draft.claims) == 1 and draft.citations[0].document_id == DOCUMENTS[0]
    schema = provider.schemas[0]
    assert schema is not None and "documentCoverage" not in schema["required"]


def test_invalid_citation_is_not_retried_or_filled_from_another_document() -> None:
    coverage = {document: _coverage() for document in DOCUMENTS}
    unsupported = _claim(1)
    unsupported["references"][0]["evidenceId"] = "E1"
    provider = CaptureProvider((_payload([unsupported], coverage),))

    with pytest.raises(ProviderResponseError, match="uncovered node"):
        _generate(provider, attempts=2)

    assert len(provider.calls) == 1


@pytest.mark.parametrize("indices", ((True,), (0, 0)))
def test_claim_indices_are_strict_unique_integers(indices: tuple[Any, ...]) -> None:
    coverage = {document: _coverage() for document in DOCUMENTS}
    coverage[DOCUMENTS[0]]["claimIndices"] = list(indices)
    provider = CaptureProvider((_payload([_claim(0, 1)], coverage),))
    with pytest.raises(ProviderResponseError):
        _generate(provider)


def test_document_retry_does_not_accumulate_previous_schema_or_history() -> None:
    incomplete = _payload([_claim(1)], {DOCUMENTS[1]: _coverage()})
    complete = _payload([_claim(0, 1)], {document: _coverage() for document in DOCUMENTS})
    provider = CaptureProvider((incomplete, incomplete, complete))
    draft = _generate(provider, attempts=3)
    assert len(provider.calls) == 3
    assert len(provider.calls[1]) == len(provider.calls[2]) == 2
    assert provider.calls[1][0].content == provider.calls[2][0].content
    assert len(draft.citations) == 2


def test_coverage_retry_never_masks_a_subsequent_invalid_citation() -> None:
    incomplete = _payload([_claim(1)], {DOCUMENTS[1]: _coverage()})
    invalid = _claim(1)
    invalid["references"][0]["evidenceId"] = "E1"
    coverage = {document: _coverage() for document in DOCUMENTS}
    provider = CaptureProvider((incomplete, _payload([invalid], coverage)))
    with pytest.raises(ProviderResponseError, match="uncovered node"):
        _generate(provider, attempts=3)
    assert len(provider.calls) == 2
