"""Same-question comparisons of the adaptive system and both forced branches."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from edu_law_eval import retrieval_comparison
from edu_law_eval.retrieval_scoring import (
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision, WorkflowTrace
from edu_law_rag.workflow.engine import AdaptiveWorkflow, RetrievalRun

VARIANTS = ("HIERARCHICAL_RAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")
METRICS = ("recallAt5", "mrrAt5", "finalContextRecall")


def _evidence() -> Evidence:
    return Evidence(
        node_id="required",
        document_id="vnu_qd_3626_2022",
        text="Complete selected provision.",
        hierarchy_path=("Article",),
        page_start=1,
        page_end=1,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=1,
    )


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id,
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Test source",
            hierarchy_path=("Article",),
            excerpt="Complete selected provision.",
            canonical_path="test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def _case() -> dict[str, Any]:
    return {
        "caseId": "pilot-synthetic",
        "caseType": "DIRECT",
        "candidateStatus": "CANDIDATE_UNREVIEWED",
        "question": "Question supplied to retrieval without gold hints?",
        "requiredClaims": [
            {"claimId": "claim", "supportOptions": [{"allOfEvidenceIds": ["gold-1"]}]}
        ],
        "evidence": [{"evidenceId": "gold-1", "nodeId": "required"}],
        "referenceAnswers": {"answer": "GOLD ANSWER MUST NOT BE SENT"},
    }


def test_three_variant_runner_forces_baselines_and_keeps_input_question_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    case = _case()
    benchmark = tmp_path / "cases.json"
    benchmark.write_text(json.dumps([case]), encoding="utf-8")
    calls: list[dict[str, Any]] = []
    closed: list[bool] = []

    class Workflow:
        async def retrieve(
            self,
            question: str,
            context: QuestionContext,
            *,
            request_id: str,
            hierarchical_rag_only: bool = False,
            hybrid_only: bool = False,
        ) -> RetrievalRun:
            assert not (hierarchical_rag_only and hybrid_only)
            calls.append(
                {
                    "question": question,
                    "context": context.model_dump(exclude_none=True),
                    "hierarchical_rag": hierarchical_rag_only,
                    "hybrid": hybrid_only,
                }
            )
            if hierarchical_rag_only:
                return RetrievalRun(status="ABSTENTION", trace=WorkflowTrace())
            return RetrievalRun(
                status="READY",
                evidence=(_evidence(),),
                trace=WorkflowTrace(
                    initial_route=Route.HYBRID_RAG,
                    route_decision=RouteDecision(
                        route="HYBRID_RAG", confidence=1, reason="DIRECT_PROVISION"
                    ),
                ),
            )

    monkeypatch.setattr(
        retrieval_comparison,
        "build_workflow_runtime",
        lambda *args: SimpleNamespace(
            workflow=Workflow(), sources=Sources(), close=lambda: closed.append(True)
        ),
    )

    def run(include_hybrid: bool) -> dict[str, Any]:
        return asyncio.run(
            retrieval_comparison.run_retrieval_comparison(
                repository_root=tmp_path,
                candidate_path=benchmark,
                output_dir=tmp_path / "tmp/three-variants",
                include_hybrid=include_hybrid,
            )
        )

    report = run(True)

    assert report["attemptCount"] == 3
    assert calls == [
        {"question": case["question"], "context": {}, "hierarchical_rag": True, "hybrid": False},
        {"question": case["question"], "context": {}, "hierarchical_rag": False, "hybrid": False},
        {"question": case["question"], "context": {}, "hierarchical_rag": False, "hybrid": True},
    ]
    assert set(report["variants"]) == set(VARIANTS)
    assert all(report["variants"][variant]["runStatus"] == "COMPLETE" for variant in VARIANTS)
    manifest = json.loads((tmp_path / "tmp/three-variants/manifest.json").read_text("utf-8"))
    assert manifest["variants"] == list(VARIANTS)
    for metric in METRICS:
        adaptive = report["pairedAgainstHybrid"]["ADAPTIVE"][metric]
        hierarchical_rag = report["pairedAgainstHybrid"]["HIERARCHICAL_RAG_ONLY"][metric]
        assert adaptive["pairedCaseCount"] == hierarchical_rag["pairedCaseCount"] == 1
        assert adaptive["variantMinusHybrid"] == 0 and adaptive["ties"] == 1
        assert hierarchical_rag["variantMinusHybrid"] == -1 and hierarchical_rag["hybridWins"] == 1
    assert run(True)["attemptCount"] == 3 and len(calls) == 3
    with pytest.raises(ValueError, match="Checkpoint inputs/code differ"):
        run(False)
    assert len(closed) == 2


def _record(case_id: str, variant: str, hit: bool) -> dict[str, Any]:
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("required",)),)),)
    units = (FinalContextUnit(node_id="required", text="Visible provision."),) if hit else ()
    return {
        "caseId": case_id,
        "variant": variant,
        "status": "READY" if hit else "ABSTENTION",
        "score": score_retrieval_case(groups, units).model_dump(mode="json", by_alias=True),
        "initialRoute": None,
        "finalRoute": None,
        "escalationReason": None,
        "textBytes": 0,
        "trace": {"providerCallCount": 0},
    }


def test_three_variant_summary_reports_paired_wins_losses_and_macro_delta() -> None:
    records = [
        _record("1", "HYBRID_ONLY", False),
        _record("1", "ADAPTIVE", True),
        _record("1", "HIERARCHICAL_RAG_ONLY", False),
        _record("2", "HYBRID_ONLY", True),
        _record("2", "ADAPTIVE", False),
        _record("2", "HIERARCHICAL_RAG_ONLY", True),
        _record("3", "HYBRID_ONLY", True),
        _record("3", "ADAPTIVE", True),
        _record("3", "HIERARCHICAL_RAG_ONLY", False),
    ]

    summary = retrieval_comparison.summarize_records(records, expected=3)

    assert set(summary["variants"]) == set(VARIANTS)
    for metric in METRICS:
        adaptive = summary["pairedAgainstHybrid"]["ADAPTIVE"][metric]
        hierarchical_rag = summary["pairedAgainstHybrid"]["HIERARCHICAL_RAG_ONLY"][metric]
        assert adaptive == {
            "pairedCaseCount": 3,
            "variantMinusHybrid": 0,
            "variantWins": 1,
            "hybridWins": 1,
            "ties": 1,
        }
        assert hierarchical_rag["pairedCaseCount"] == 3
        assert hierarchical_rag["variantMinusHybrid"] == pytest.approx(-1 / 3)
        assert hierarchical_rag["variantWins"] == 0
        assert hierarchical_rag["hybridWins"] == 1
        assert hierarchical_rag["ties"] == 2
        assert summary["paired"][metric]["pairedCaseCount"] == 3


class RecordingRetriever:
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self.evidence = evidence
        self.calls = 0

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.calls += 1
        return self.evidence


def test_forced_hybrid_engine_bypasses_clarification_router_and_hierarchy() -> None:
    provider = FakeJsonChatProvider(model="offline", responses=())
    hierarchy = RecordingRetriever(())
    hybrid = RecordingRetriever((_evidence(),))
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=hierarchy, hybrid_retriever=hybrid, sources=Sources()
    )

    result = asyncio.run(
        workflow.retrieve(
            "Tôi có đủ điều kiện chuyển chương trình theo quy chế 2022 không?",
            QuestionContext(),
            request_id="forced-hybrid",
            hybrid_only=True,
        )
    )

    assert result.status == "READY" and result.trace.initial_route is Route.HYBRID_RAG
    assert hybrid.calls == 1 and hierarchy.calls == 0 and not provider.calls
    assert "clarification" not in result.trace.stage_timings_ms
    assert "routing" not in result.trace.stage_timings_ms
    assert "generation" not in result.trace.stage_timings_ms


def test_engine_rejects_both_forced_baselines_before_calls() -> None:
    provider = FakeJsonChatProvider(model="offline", responses=())
    hierarchy, hybrid = RecordingRetriever(()), RecordingRetriever(())
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=hierarchy, hybrid_retriever=hybrid, sources=Sources()
    )

    with pytest.raises(ValueError, match="Cannot force both"):
        asyncio.run(
            workflow.retrieve(
                "Question?",
                QuestionContext(),
                request_id="both",
                hierarchical_rag_only=True,
                hybrid_only=True,
            )
        )
    assert hierarchy.calls == hybrid.calls == 0 and not provider.calls


def test_forced_hybrid_does_not_escalate_when_hybrid_returns_no_evidence() -> None:
    provider = FakeJsonChatProvider(model="offline", responses=())
    hierarchy = RecordingRetriever((_evidence(),))
    hybrid = RecordingRetriever(())
    workflow = AdaptiveWorkflow(
        provider=provider, retriever=hierarchy, hybrid_retriever=hybrid, sources=Sources()
    )

    result = asyncio.run(
        workflow.retrieve(
            "Theo quy chế 2022, điều kiện học là gì?",
            QuestionContext(),
            request_id="empty-forced-hybrid",
            hybrid_only=True,
        )
    )

    assert result.status == "ABSTENTION" and not result.evidence
    assert result.trace.retrieval_escalation_reason is None
    assert hybrid.calls == 1 and hierarchy.calls == 0 and not provider.calls
