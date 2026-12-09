"""F68 (user 09/12/2026): under LATEX_V1 every grounded draft is asked to copy a formula of the
sources in their LaTeX notation; the LaTeX the model returns reaches the answer unchanged."""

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
    FORMULA_RULES,
    FormulaNotationProfile,
    GroundedAnswerProfile,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime

DOC = "vnu_qd_3079_2010"
# A synthetic provision in the notation of the converted sources (not a regulation's text).
SOURCE = "Điểm trung bình được tính theo công thức:\n$$\nS = \\frac{\\sum_{i=1}^{n} x_i}{n}\n$$"
FORMULA = "$S = \\frac{\\sum_{i=1}^{n} x_i}{n}$"
EVIDENCE = (Evidence(node_id="n1", document_id=DOC, text=SOURCE, hierarchy_path=("Điều 1",),
                     page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,),
                     score=1.0),)
CLARIFICATION = '{"required":false,"missingSlots":[],"question":null}'
HYBRID = '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'
SUPPORTED = '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}'
# json.dumps writes each LaTeX backslash as \\ — the escaping the rule asks of the model.
DRAFT = json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
    {"text": f"Điểm trung bình tính theo công thức {FORMULA}.",
     "references": [{"evidenceId": "E1", "nodeId": "n1"}]}],
    "missingInformation": None}]}, ensure_ascii=False)


class Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return EVIDENCE


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="3079/2010",
            document_title="Quy chế", hierarchy_path=("Điều 1",), excerpt=SOURCE,
            canonical_path="data/main_data/canonical/3079.pdf",
            canonical_page_start=1, canonical_page_end=1)


def _run(notation: FormulaNotationProfile) -> tuple[object, FakeJsonChatProvider]:
    provider = FakeJsonChatProvider(model="fake",
                                    responses=(CLARIFICATION, HYBRID, DRAFT, SUPPORTED))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=Retriever(), hybrid_retriever=Retriever(), sources=Sources(),
        answer_profile=GroundedAnswerProfile.COMPACT_V2, formula_notation=notation)
    response = asyncio.run(workflow.run(
        "Điểm trung bình tính thế nào?", QuestionContext(document_id=DOC), request_id="f68",
        reasoning_mode=ReasoningMode.DEEP)).response
    return response, provider


def test_the_rule_shows_latex_in_dollars_and_asks_json_escaping() -> None:
    assert "$S = \\frac{\\sum_{i=1}^{n} x_i}{n}$" in FORMULA_RULES
    assert '"\\\\sum"' in FORMULA_RULES  # the model reads "\\sum": JSON escaping of \sum
    assert "Phép tính:" in FORMULA_RULES  # the calculation line keeps its own notation


def test_latex_v1_asks_the_generation_and_the_formula_reaches_the_answer() -> None:
    response, provider = _run(FormulaNotationProfile.LATEX_V1)
    generation = provider.calls[2]
    assert generation[0].role == "system" and "CÔNG THỨC" in generation[0].content
    assert response.type == "ANSWER"  # type: ignore[attr-defined]
    assert FORMULA in response.answer  # type: ignore[attr-defined]


def test_off_keeps_the_measured_prompt() -> None:
    _, provider = _run(FormulaNotationProfile.OFF)
    assert all("CÔNG THỨC" not in message.content for call in provider.calls for message in call)


def test_the_served_profile_turns_it_on_and_a_wrong_value_is_refused(tmp_path: Path) -> None:
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_FORMULA_NOTATION"] == "LATEX_V1"
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_FORMULA_NOTATION"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_FORMULA_NOTATION": "MATHML"})
