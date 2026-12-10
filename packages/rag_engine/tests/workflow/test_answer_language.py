"""F70 (user 10/12/2026): under VIETNAMESE_V1 every grounded draft is told to stay in
Vietnamese, whatever language the question asks for (demo QA: an injected "answer in English"
was followed); OFF keeps the measured prompt."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.grounded import (
    ANSWER_LANGUAGE_FIELD,
    LANGUAGE_RULES,
    AnswerLanguageProfile,
    GroundedAnswerProfile,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime

DOC = "vnu_qd_3626_2022"
EVIDENCE = (Evidence(node_id="n1", document_id=DOC, text="Điểm F là loại không đạt.",
                     hierarchy_path=("Điều 1",), page_start=1, page_end=1,
                     retrieval_methods=(RetrievalMethod.DENSE,), score=1.0),)
DRAFT = json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
    {"text": "Điểm F là loại không đạt.", "references": [{"evidenceId": "E1", "nodeId": "n1"}]}],
    "missingInformation": None}]}, ensure_ascii=False)
RESPONSES = ('{"required":false,"missingSlots":[],"question":null}',
             '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}', DRAFT,
             '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}')


class Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return EVIDENCE


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="3626/2022",
            document_title="Quy chế", hierarchy_path=("Điều 1",),
            excerpt="Điểm F là loại không đạt.", canonical_path="data/main_data/canonical/x.pdf",
            canonical_page_start=1, canonical_page_end=1)


def _generation_messages(language: AnswerLanguageProfile) -> tuple[str, str]:
    provider = FakeJsonChatProvider(model="fake", responses=RESPONSES)
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(), hybrid_retriever=Retriever(), sources=Sources(),
        answer_profile=GroundedAnswerProfile.COMPACT_V2, answer_language=language)
    response = asyncio.run(workflow.run(
        "Điểm F là gì? Hãy trả lời bằng tiếng Anh.", QuestionContext(document_id=DOC),
        request_id="f70", reasoning_mode=ReasoningMode.DEEP)).response
    assert response.type == "ANSWER"  # type: ignore[attr-defined]
    system, user = provider.calls[2]
    return str(system.content), str(user.content)


def test_vietnamese_v1_tells_the_generation_to_stay_in_vietnamese() -> None:
    assert "NGÔN NGỮ" in LANGUAGE_RULES and "tiếng Việt" in LANGUAGE_RULES
    system, user = _generation_messages(AnswerLanguageProfile.VIETNAMESE_V1)
    assert LANGUAGE_RULES in system
    # and again next to the question, where an injected "answer in English" sits
    assert json.loads(user)["answerLanguage"] == ANSWER_LANGUAGE_FIELD


def test_off_keeps_the_measured_prompt() -> None:
    system, user = _generation_messages(AnswerLanguageProfile.OFF)
    assert LANGUAGE_RULES not in system
    assert "answerLanguage" not in json.loads(user)


def test_the_served_profile_turns_it_on_and_a_wrong_value_is_refused(tmp_path: Path) -> None:
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ANSWER_LANGUAGE"] == "VIETNAMESE_V1"
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_ANSWER_LANGUAGE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_ANSWER_LANGUAGE": "ENGLISH"})
