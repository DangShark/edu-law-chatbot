"""Generate claims before bounded indices; enforce uniqueness locally."""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator, QuestionPart

DOCUMENTS = ("vnu_qd_5115_2014", "vnu_qd_3626_2022")


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        index = int(node_id.removeprefix("clause-"))
        return CitationMetadata(
            node_id=node_id, document_id=DOCUMENTS[index], document_number=str(index + 1),
            document_title="Test source", hierarchy_path=("Clause",), excerpt="Selected rule.",
            canonical_path="source.pdf", canonical_page_start=1, canonical_page_end=1,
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
            node_id=f"clause-{index}", document_id=document, text="Selected rule.",
            hierarchy_path=("Clause",), page_start=1, page_end=1, score=1,
            retrieval_methods=(RetrievalMethod.DENSE,),
        )
        for index, document in enumerate(DOCUMENTS)
    )


def _payload(parts: int, *, duplicate_indices: bool = False) -> str:
    claim = {
        "text": "Synthetic combined conclusion.",
        "references": [{"evidenceId": f"E{index + 1}", "nodeId": f"clause-{index}"}
                       for index in range(2)],
    }
    return json.dumps({
        "documentCoverage": {
            document: {"status": "ANSWERED", "claimIndices": [0] * 80 if duplicate_indices else [0],
                       "missingInformation": None}
            for document in DOCUMENTS
        },
        "sections": [{"questionId": f"Q{index + 1}", "status": "ANSWERED", "claims": [claim],
                      "missingInformation": None} for index in range(parts)],
    })


@pytest.mark.parametrize("part_count", (1, 2, 4))
def test_guided_coverage_follows_claims_and_is_bounded_by_question_parts(part_count: int) -> None:
    provider = CaptureProvider((_payload(part_count),))
    parts = tuple(QuestionPart(question_id=f"Q{index + 1}", question=f"Question {index}?")
                  for index in range(part_count))

    asyncio.run(GroundedGenerator(provider, Sources()).generate(
        "Compare selected rules.", QuestionContext(), _evidence(), question_parts=parts,
        required_document_ids=DOCUMENTS,
    ))

    schema = provider.schemas[0]
    assert schema is not None
    indices = schema["$defs"]["AnsweredDocumentCoverage"]["properties"]["claimIndices"]
    # vLLM XGrammar rejects uniqueItems; local validation must enforce it.
    assert "uniqueItems" not in indices
    assert list(schema["properties"]).index("sections") < list(schema["properties"]).index(
        "documentCoverage"
    )
    assert indices["maxItems"] == 20 * part_count
    assert indices["items"]["maximum"] == 20 * part_count - 1


def test_duplicate_index_retry_identifies_invalid_field_without_accepting_duplicates() -> None:
    provider = CaptureProvider((_payload(1, duplicate_indices=True), _payload(1)))

    draft = asyncio.run(GroundedGenerator(provider, Sources()).generate(
        "Compare selected rules.", QuestionContext(), _evidence(), required_document_ids=DOCUMENTS,
    ))

    assert len(provider.calls) == 2 and len(draft.claims) == 1
    feedback = provider.calls[1][0].content.split("schema sau:", 1)[0]
    assert "claimIndices" in feedback
    assert "unique" in feedback.casefold()
    assert current_output_schema() is None
