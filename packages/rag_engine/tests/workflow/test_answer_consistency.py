"""T164-R self-consistency: three drafts in different context orders, one chosen by Qwen."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.answer_consistency import KEEP, ConsistencySelector, orderings
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.grounded import GroundedAnswerProfile, GroundedDraft
from edu_law_rag.workflow.runtime import build_workflow_runtime

DOC = "vnu_qd_3626_2022"
PACK = tuple(Evidence(node_id=f"n{i}", document_id=DOC, text=f"Quy định số {i}.",
                      hierarchy_path=(f"Điều {i}",), page_start=1, page_end=1,
                      retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)
             for i in range(10))


def draft_json(text: str) -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": text, "references": [{"evidenceId": "E1", "nodeId": "n0"}]}],
        "missingInformation": None}]}, ensure_ascii=False)


def test_orders_keep_the_head_shuffle_the_tail_and_are_reproducible() -> None:
    orders = orderings(PACK, "Câu hỏi?")
    assert len(orders) == 3 and orders[0] == PACK
    assert all(order[:KEEP] == PACK[:KEEP] for order in orders)
    assert len({tuple(item.node_id for item in order) for order in orders}) == 3
    assert all(sorted(order, key=lambda e: e.node_id) == sorted(PACK, key=lambda e: e.node_id)
               for order in orders)
    assert orders == orderings(PACK, "Câu hỏi?") and orders != orderings(PACK, "Câu khác?")
    assert orderings(PACK[:KEEP + 1], "Câu hỏi?") == (PACK[:KEEP + 1],)


def test_the_selector_returns_the_chosen_draft_or_the_first_on_invalid_output() -> None:
    drafts = [GroundedDraft(), GroundedDraft()]
    chosen = FakeJsonChatProvider(model="fake", responses=('{"choice":"A2"}',))
    assert asyncio.run(ConsistencySelector(chosen).choose("Q?", drafts))[0] == 1
    broken = FakeJsonChatProvider(model="fake", responses=("không phải JSON",) * 3)
    index, info = asyncio.run(ConsistencySelector(broken).choose("Q?", drafts))
    assert index == 0 and info["status"] == "FALLBACK"


class Retriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        return PACK


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="3626/2022",
            document_title="Quy chế", hierarchy_path=("Điều 0",), excerpt="Quy định số 0.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=1, canonical_page_end=1)


def test_the_chosen_draft_is_the_one_verified_and_answered() -> None:
    supported = ('{"claims":[{"supported":true}],"complete":true,"applicable":true,'
                 '"granular":true}')
    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"required":false,"missingSlots":[],"question":null}',
        '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        draft_json("Bản thứ nhất."), draft_json("Bản thứ hai."), draft_json("Bản thứ ba."),
        '{"choice":"A2"}', supported, supported))
    workflow = AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                hybrid_retriever=Retriever(), sources=Sources(),
                                # COMPACT_V2: no holistic audit call to script.
                                answer_profile=GroundedAnswerProfile.COMPACT_V2,
                                consistency_selector=ConsistencySelector(provider))
    response = asyncio.run(workflow.run(
        "Quy định là gì?", QuestionContext(document_id=DOC), request_id="sc",
        reasoning_mode=ReasoningMode.DEEP)).response  # as the harness forces; FAST is not sampled

    assert response.type == "ANSWER"  # type: ignore[attr-defined]
    assert "Bản thứ hai." in response.answer  # type: ignore[attr-defined]
    choice_call = provider.calls[5]
    assert "Bản thứ nhất." in choice_call[1].content and "Bản thứ ba." in choice_call[1].content


def test_the_recorded_context_is_the_order_the_chosen_draft_cited() -> None:
    """Bug 01/11: the verification snapshot kept the ranked order, so a judge mapped the
    chosen draft's E# labels onto the wrong units."""
    supported = ('{"claims":[{"supported":true}],"complete":true,"applicable":true,'
                 '"granular":true}')
    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"required":false,"missingSlots":[],"question":null}',
        '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        draft_json("Bản thứ nhất."), draft_json("Bản thứ hai."), draft_json("Bản thứ ba."),
        '{"choice":"A3"}', supported, supported))
    workflow = AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                hybrid_retriever=Retriever(), sources=Sources(),
                                answer_profile=GroundedAnswerProfile.COMPACT_V2,
                                consistency_selector=ConsistencySelector(provider))
    run = asyncio.run(workflow.run("Quy định là gì?", QuestionContext(document_id=DOC),
                                   request_id="sc", reasoning_mode=ReasoningMode.DEEP))

    chosen = orderings(PACK, "Quy định là gì?")[2]
    verified = [s for s in run.context_snapshots if s.stage == "verification"][-1]
    assert tuple(verified.evidence) == chosen != PACK


def test_the_flag_is_validated(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_SELF_CONSISTENCY"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_SELF_CONSISTENCY": "K5"})


def test_a_branch_outside_the_consistency_routes_answers_with_one_draft() -> None:
    """T164-F (user 07/11): self-consistency on the Hierarchical branch only — a Hybrid answer
    writes one draft and never calls the selector."""
    from edu_law_rag.workflow.contracts import Route

    supported = ('{"claims":[{"supported":true}],"complete":true,"applicable":true,'
                 '"granular":true}')
    provider = FakeJsonChatProvider(model="fake", responses=(
        '{"required":false,"missingSlots":[],"question":null}',
        '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        draft_json("Bản duy nhất."), supported, supported))
    workflow = AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                hybrid_retriever=Retriever(), sources=Sources(),
                                answer_profile=GroundedAnswerProfile.COMPACT_V2,
                                consistency_selector=ConsistencySelector(provider),
                                consistency_routes=(Route.HIERARCHICAL_RAG,))
    response = asyncio.run(workflow.run(
        "Quy định là gì?", QuestionContext(document_id=DOC), request_id="sc",
        reasoning_mode=ReasoningMode.DEEP)).response

    assert "Bản duy nhất." in response.answer  # type: ignore[attr-defined]
    # clarification, route, one draft, one semantic check — three drafts and a choice would
    # make at least six calls.
    assert len(provider.calls) == 4
    assert not any('"choice"' in call[0].content for call in provider.calls)


def test_the_routes_flag_maps_to_branches_and_is_validated(tmp_path: Path) -> None:
    from edu_law_rag.workflow.contracts import Route
    from edu_law_rag.workflow.runtime import CONSISTENCY_ROUTES

    assert CONSISTENCY_ROUTES["ALL"] is None  # the 01/11 pilot arm: every branch
    assert CONSISTENCY_ROUTES["HIERARCHICAL_RAG"] == (Route.HIERARCHICAL_RAG,)
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_SELF_CONSISTENCY_ROUTES"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_SELF_CONSISTENCY_ROUTES": "BOTH"})


def test_a_default_deep_mode_answers_every_question_as_the_harness_forced_it() -> None:
    """T164-F (user 07/11): the served app has no harness to force DEEP; the default mode makes
    a question that would pick FAST answer in DEEP (and so reach self-consistency)."""
    from edu_law_rag.workflow.contracts import Route

    supported = ('{"claims":[{"supported":true}],"complete":true,"applicable":true,'
                 '"granular":true}')

    def workflow(default: ReasoningMode | None) -> tuple[AdaptiveWorkflow, FakeJsonChatProvider]:
        provider = FakeJsonChatProvider(model="fake", responses=(
            '{"required":false,"missingSlots":[],"question":null}',
            '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
            draft_json("Bản thứ nhất."), draft_json("Bản thứ hai."), draft_json("Bản thứ ba."),
            '{"choice":"A2"}', supported, supported))
        return AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                hybrid_retriever=Retriever(), sources=Sources(),
                                answer_profile=GroundedAnswerProfile.COMPACT_V2,
                                consistency_selector=ConsistencySelector(provider),
                                consistency_routes=(Route.HYBRID_RAG,),
                                default_reasoning_mode=default), provider

    deep, deep_calls = workflow(ReasoningMode.DEEP)
    run = asyncio.run(deep.run("Quy định là gì?", QuestionContext(document_id=DOC),
                               request_id="d"))
    assert run.response.type == "ANSWER" and "Bản thứ hai." in run.response.answer  # type: ignore[attr-defined]
    auto, auto_calls = workflow(None)
    asyncio.run(auto.run("Quy định là gì?", QuestionContext(document_id=DOC), request_id="a"))
    assert len(auto_calls.calls) < len(deep_calls.calls)  # FAST: one draft, no selector call


INSUFFICIENT = json.dumps({"sections": [{
    "questionId": "Q1", "status": "INSUFFICIENT_EVIDENCE", "claims": [],
    "missingInformation": ("Ba quy chế chỉ quy định thời hạn rút học phần, "
                           "không quy định số lần.")}]},
    ensure_ascii=False)


def test_unregulated_abstains_with_the_explanation_and_no_repair() -> None:
    """T164-F P2 (user 08/11): a draft declaring every part unsupported becomes an abstention
    carrying the model's explanation; OFF keeps the 07/11 behaviour (a repair is tried)."""
    from edu_law_rag.workflow.grounded import NotRegulatedProfile

    def run(profile: NotRegulatedProfile) -> tuple[object, FakeJsonChatProvider]:
        provider = FakeJsonChatProvider(model="fake", responses=(
            '{"required":false,"missingSlots":[],"question":null}',
            '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
            INSUFFICIENT, INSUFFICIENT, INSUFFICIENT, INSUFFICIENT, INSUFFICIENT))
        workflow = AdaptiveWorkflow(provider=provider, retriever=Retriever(),
                                    hybrid_retriever=Retriever(), sources=Sources(),
                                    answer_profile=GroundedAnswerProfile.COMPACT_V2,
                                    not_regulated=profile)
        response = asyncio.run(workflow.run(
            "Được rút học phần mấy lần?", QuestionContext(document_id=DOC), request_id="n",
            reasoning_mode=ReasoningMode.DEEP)).response
        return response, provider

    response, provider = run(NotRegulatedProfile.ABSTAIN_V1)
    assert response.type == "ABSTENTION"  # type: ignore[attr-defined]
    # User 09/11: the conclusion comes first, then the model's explanation.
    assert response.reason.startswith("Chưa đủ căn cứ trong ba quy chế")  # type: ignore[attr-defined]
    assert response.reason.endswith("không quy định số lần.")  # type: ignore[attr-defined]
    assert len(provider.calls) == 3  # clarification, route, one draft — no repair
    assert "KHI QUY CHẾ KHÔNG QUY ĐỊNH" in provider.calls[2][0].content
    old, old_provider = run(NotRegulatedProfile.OFF)
    assert len(old_provider.calls) > 3
    assert "KHI QUY CHẾ KHÔNG QUY ĐỊNH" not in old_provider.calls[2][0].content


def test_the_unregulated_rules_join_the_answer_prompt_only_when_enabled() -> None:
    from edu_law_rag.workflow.grounded import (
        NOT_REGULATED_RULES,
        GroundedDraft,
        declares_insufficient,
    )

    assert "INSUFFICIENT_EVIDENCE" in NOT_REGULATED_RULES and "ĐỐI TƯỢNG" in NOT_REGULATED_RULES
    assert not declares_insufficient(GroundedDraft())
    assert declares_insufficient(GroundedDraft.model_validate_json(INSUFFICIENT))
