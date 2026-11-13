"""T164-R NN1: a smaller context for the answer step only, both branches."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import EvidenceSelection, ReasoningMode
from edu_law_rag.workflow.runtime import build_workflow_runtime
from test_grounded import FakeSources


def unit(name: str, document: str, size: int) -> Evidence:
    return Evidence(node_id=name, document_id=document, text="x" * size,
                    hierarchy_path=("Điều 1",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=0.5)


class NoRetrieval:
    async def retrieve(self, request: Any) -> tuple[Evidence, ...]:
        return ()


def engine(budget: int | None) -> AdaptiveWorkflow:
    return AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                            retriever=NoRetrieval(), sources=FakeSources(),
                            answer_context_bytes=budget)


def selection(*units: Evidence) -> EvidenceSelection:
    return EvidenceSelection(evidence=units, reasoning_mode=ReasoningMode.DEEP,
                             candidate_count=len(units), selected_count=len(units))


def test_the_hierarchical_pack_keeps_its_order_within_the_answer_budget() -> None:
    pack = selection(unit("a", "d1", 400), unit("b", "d2", 400), unit("c", "d1", 400))

    capped = engine(900)._answer_context(pack, Route.HIERARCHICAL_RAG, ("d1", "d2"))
    assert [item.node_id for item in capped.evidence] == ["a", "b"]
    assert capped.selected_count == 2 and capped.missing_document_ids == ()


def test_the_hybrid_context_keeps_every_requested_document_within_the_budget() -> None:
    pack = selection(unit("a", "d1", 400), unit("b", "d1", 400), unit("c", "d2", 400))

    capped = engine(900)._answer_context(pack, Route.HYBRID_RAG, ("d1", "d2"))
    assert {item.document_id for item in capped.evidence} == {"d1", "d2"}
    assert len(capped.evidence) == 2


def test_the_answer_budget_is_validated(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="positive"):
        engine(0)
    for value in ("3000", "40000", "18KB"):
        with pytest.raises(ProviderSettingsError, match="ANSWER_CONTEXT_BYTES"):
            build_workflow_runtime(tmp_path, {"ADAPTIVE_ANSWER_CONTEXT_BYTES": value})
