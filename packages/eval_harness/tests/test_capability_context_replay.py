"""F45.12: answer again from the context an earlier run read (``SavedContext``)."""

from __future__ import annotations

import asyncio

import pytest
from capability_fixture import N_A, N_C3, load_bank, node_text
from edu_law_eval.capability.adaptive_adapter import AdaptiveRun, CallCounter
from edu_law_eval.capability.context_replay import ContextReplayError, SavedContext
from edu_law_eval.capability.run_contract import SystemId
from edu_law_rag.retrieval.contracts import RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import Route, RouteDecision, RouteReason
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from test_capability_adaptive_adapter import FakeWorkflow

D14 = "vnu_qd_5115_2014"
VISIBLE = f"{N_C3}:point_a"
HIDDEN = f"{N_C3}:point_z"


class Tree:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id == HIDDEN:
            return self._meta(node_id, "Một điểm không có trong văn bản đã lưu.")
        if node_id == VISIBLE:  # its text is a span of the saved N_C3 unit
            return self._meta(node_id, " ".join(node_text(N_C3).split()[:2]))
        if node_id not in (N_C3, N_A):
            raise KeyError(node_id)
        return self._meta(node_id, node_text(node_id))

    @staticmethod
    def _meta(node_id: str, excerpt: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=D14, document_number="5115/QĐ-ĐHQGHN",
            document_title="Quy chế", hierarchy_path=("5115/QĐ-ĐHQGHN", "Điều 20"),
            excerpt=excerpt, canonical_path="data/main_data/canonical/5115.pdf",
            canonical_page_start=7, canonical_page_end=8)

    def resolve_group(self, root_node_id: str, node_ids: tuple[str, ...]) -> CitationMetadata:
        # The group's pages span its members: a covered Điểm ends on page 9.
        return self._meta(root_node_id, "nhóm").model_copy(
            update={"canonical_page_end": 9 if VISIBLE in node_ids else 8})

    def subtree(self, node_id: str) -> tuple[str, ...]:
        # A Điểm whose text the saved N_C3 unit shows, and one it does not.
        return (node_id, VISIBLE, HIDDEN) if node_id == N_C3 else (node_id,)


def recorded_run(tmp_path):
    bench = load_bank(tmp_path)
    out = tmp_path / "recorded"
    counter = CallCounter(100, out / "qwen-calls.jsonl")
    run = AdaptiveRun(bench, SystemId.FORCED_HIERARCHICAL, out,
                      {"ADAPTIVE_ANSWER_CONTEXT_BYTES": "6000"}, answer_model="qwen",
                      code_revision="test", counter=counter)
    asyncio.run(run.run(FakeWorkflow(counter)))  # every case read (N_C3, N_A) in that order
    return bench, out


def request(question: str, documents: tuple[str, ...] = (D14,)) -> RetrievalRequest:
    return RetrievalRequest(question=question, document_ids=documents, top_k=10)


ROUTE = RouteDecision(route=Route.HIERARCHICAL_RAG, confidence=1,
                      reason=RouteReason.MULTI_PROVISION)


def test_the_saved_context_comes_back_in_order_with_tree_metadata(tmp_path):
    bench, out = recorded_run(tmp_path)
    saved = SavedContext.from_run(out, bench, Tree())
    question = bench.cases[0].question
    selection, candidates = asyncio.run(saved.prepare(request(question), ROUTE, ()))
    assert [e.node_id for e in selection.evidence] == [N_C3, N_A] == list(candidates)
    first = selection.evidence[0]
    assert first.text == node_text(N_C3)
    # Only the subtree nodes whose text the saved unit shows are covered.
    assert first.covered_node_ids == (N_C3, VISIBLE)
    assert (first.page_start, first.page_end, first.hierarchy_path[-1]) == (7, 9, "Điều 20")
    assert first.retrieval_methods == (RetrievalMethod.TREE,)
    assert selection.evidence[0].score > selection.evidence[1].score
    assert selection.reasoning_mode is ReasoningMode.DEEP
    assert selection.missing_document_ids == ()


def test_a_requested_regulation_the_context_lacks_is_reported_missing(tmp_path):
    bench, out = recorded_run(tmp_path)
    saved = SavedContext.from_run(out, bench, Tree())
    selection, _ = asyncio.run(saved.prepare(
        request(bench.cases[0].question, (D14, "vnu_qd_3626_2022")), ROUTE, ()))
    assert selection.missing_document_ids == ("vnu_qd_3626_2022",)


def test_an_unknown_question_or_node_stops_the_replay(tmp_path):
    bench, out = recorded_run(tmp_path)
    saved = SavedContext.from_run(out, bench, Tree())
    with pytest.raises(ContextReplayError, match="no saved context"):
        asyncio.run(saved.prepare(request("Một câu khác?"), ROUTE, ()))

    class Partial(Tree):
        def resolve(self, node_id: str) -> CitationMetadata:
            if node_id == N_A:
                raise KeyError(node_id)
            return super().resolve(node_id)

    with pytest.raises(ContextReplayError, match="not in the Tree"):
        SavedContext.from_run(out, bench, Partial())
