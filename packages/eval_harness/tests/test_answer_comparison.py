"""Offline contracts for the same-question, three-branch answer comparison."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from edu_law_eval import answer_comparison
from edu_law_eval.answer_judge import AnswerStage, JudgeInput, JudgeResult, JudgeStatus
from edu_law_eval.contracts import Behavior
from edu_law_eval.retrieval_scoring import (
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)
from edu_law_rag.workflow.contracts import QuestionContext, Route

VARIANTS = ("BOOKRAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")


def _case(case_id: str) -> dict[str, Any]:
    return {
        "caseId": case_id,
        "caseType": "SCENARIO_CALCULATION",
        "candidateStatus": "CANDIDATE_UNREVIEWED",
        "question": f"User question {case_id}?",
        "requiredClaims": [
            {"claimId": "claim", "supportOptions": [{"allOfEvidenceIds": ["gold-1"]}]}
        ],
        "evidence": [{"evidenceId": "gold-1", "nodeId": "required"}],
        "referenceAnswer": "Reference visible to the judge, never the workflow.",
    }


def _result(case: dict[str, Any], *, answered: bool) -> dict[str, Any]:
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=("required",)),)),)
    units = (FinalContextUnit(node_id="required", text="Selected provision."),)
    judge_score = JudgeResult(
        case_id=case["caseId"],
        stage=AnswerStage.POST_VERIFIER,
        status=JudgeStatus.SCORED if answered else JudgeStatus.NO_ANSWER,
        citation_score=int(answered),
        reasoning_score=int(answered),
        conclusion_score=int(answered),
    )
    return {
        "caseId": case["caseId"],
        "caseType": case["caseType"],
        "candidateStatus": case["candidateStatus"],
        "question": case["question"],
        "expectedBehavior": "GROUNDED_ANSWER",
        "expectedResponseType": "ANSWER",
        "actualResponseType": "ANSWER" if answered else "CLARIFICATION",
        "behaviorMatched": answered,
        "latencyMs": 2.0,
        "workflowResponse": {"type": "ANSWER" if answered else "CLARIFICATION", "trace": {}},
        "candidateEvidenceIds": ["required"],
        "finalContext": [],
        "judgeContextPolicy": "FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE",
        "judgeContextEvidenceIds": [],
        "retrievalScore": score_retrieval_case(groups, units).model_dump(
            mode="json", by_alias=True
        ),
        "judgeScore": judge_score.model_dump(mode="json", by_alias=True),
    }


def _offline_dependencies(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[dict[str, Any]], list[bool]]:
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    calls: list[dict[str, Any]] = []
    closed: list[bool] = []
    runtime = SimpleNamespace(sources=object(), close=lambda: closed.append(True))
    monkeypatch.setattr(answer_comparison, "build_workflow_runtime", lambda *args: runtime)
    monkeypatch.setattr(answer_comparison, "make_deepseek_judge_settings", lambda *args: object())
    monkeypatch.setattr(
        answer_comparison,
        "judge_config_manifest",
        lambda *args: SimpleNamespace(model_dump=lambda **kwargs: {"model": "offline-judge"}),
    )
    monkeypatch.setattr(
        answer_comparison,
        "DeepSeekOpenAIChatClient",
        lambda *args: SimpleNamespace(close=lambda: None),
    )
    monkeypatch.setattr(answer_comparison, "AnswerJudge", lambda *args: object())

    async def run_case(
        *, runtime: Any, judge: Any, case: dict[str, Any], retrieval_route: Route | None = None
    ) -> dict[str, Any]:
        calls.append({"caseId": case["caseId"], "route": retrieval_route, "case": case})
        return _result(case, answered=case["caseId"] != "missing")

    monkeypatch.setattr(answer_comparison, "run_candidate_answer_case", run_case)
    return calls, closed


def _write_dataset(root: Path, cases: list[dict[str, Any]]) -> Path:
    path = root / "cases.json"
    path.write_text(json.dumps(cases), encoding="utf-8")
    return path


def test_answer_comparison_runs_every_case_in_each_branch_and_resumes_exact_pairs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cases = [_case("answered"), _case("missing")]
    source = _write_dataset(tmp_path, cases)
    output = tmp_path / "tmp/answer-comparison"
    calls, closed = _offline_dependencies(monkeypatch)

    def run() -> dict[str, Any]:
        return asyncio.run(
            answer_comparison.run_answer_comparison(
                repository_root=tmp_path, candidate_path=source, output_dir=output
            )
        )

    report = run()

    assert report["attemptCount"] == 6
    assert set(report["variants"]) == set(VARIANTS)
    assert {(call["caseId"], call["route"]) for call in calls} == {
        (case["caseId"], route)
        for case in cases
        for route in (Route.HIERARCHICAL_RAG, None, Route.HYBRID_RAG)
    }
    assert len(calls) == 6
    for aggregate in report["variants"].values():
        assert aggregate["expectedCaseCount"] == aggregate["completedCaseCount"] == 2
        assert aggregate["postVerifierAnswer"]["eligibleCount"] == 2
        assert aggregate["postVerifierAnswer"]["strictAnswerSuccess"] == 0.5
    manifest = json.loads((output / "manifest.json").read_text("utf-8"))
    assert manifest["variants"] == list(VARIANTS)
    records = [
        json.loads(line) for line in (output / "cases.jsonl").read_text("utf-8").splitlines()
    ]
    assert len(records) == 6
    assert {(record["caseId"], record["variant"]) for record in records} == {
        (case["caseId"], variant) for case in cases for variant in VARIANTS
    }
    assert run()["attemptCount"] == 6
    assert len(calls) == 6
    assert closed

    # A partially completed journal must skip exact case/variant pairs, not the entire case.
    journal = output / "cases.jsonl"
    journal.write_text("\n".join(json.dumps(item) for item in records[:-1]) + "\n", "utf-8")
    assert run()["attemptCount"] == 6
    assert len(calls) == 7
    assert calls[-1]["caseId"] == "missing"
    assert calls[-1]["route"] is Route.HYBRID_RAG


def test_answer_comparison_refuses_changed_checkpoint_before_more_model_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _write_dataset(tmp_path, [_case("answered")])
    calls, _ = _offline_dependencies(monkeypatch)
    output = tmp_path / "tmp/answer-comparison"

    def run() -> None:
        asyncio.run(
            answer_comparison.run_answer_comparison(
                repository_root=tmp_path, candidate_path=source, output_dir=output
            )
        )

    run()
    source.write_text(json.dumps([_case("changed")]), encoding="utf-8")
    with pytest.raises(ValueError, match="Checkpoint inputs/code differ"):
        run()
    assert len(calls) == 3


@pytest.mark.parametrize("outside_tmp", [False, True])
def test_answer_comparison_rejects_non_grounded_cases_and_output_outside_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, outside_tmp: bool
) -> None:
    cases = [_case("answered"), {**_case("non-grounded"), "caseType": "CLARIFICATION"}]
    source = _write_dataset(tmp_path, cases)
    calls, _ = _offline_dependencies(monkeypatch)
    output = tmp_path / ("outputs" if outside_tmp else "tmp/answer-comparison")

    with pytest.raises(ValueError):
        asyncio.run(
            answer_comparison.run_answer_comparison(
                repository_root=tmp_path, candidate_path=source, output_dir=output
            )
        )
    assert calls == []
    assert not (output / "cases.jsonl").exists()


def test_public_answer_summary_uses_requested_denominator_and_keeps_no_answers() -> None:
    results = [_result(_case("answered"), answered=True), _result(_case("missing"), answered=False)]

    summary = answer_comparison.summarize_candidate_answers(results, expected=50)

    assert summary["expectedCaseCount"] == 50
    assert summary["completedCaseCount"] == 2
    assert summary["postVerifierAnswer"]["eligibleCount"] == 2
    assert summary["postVerifierAnswer"]["strictAnswerSuccess"] == 0.5
    assert summary["diagnostics"]["noAnswerCaseIds"] == ["missing"]


def test_opt_in_all_types_keeps_non_grounded_pairs_and_manifest_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cases = [_case("grounded"), {**_case("clarify"), "caseType": "CLARIFICATION"}]
    source = _write_dataset(tmp_path, cases)
    calls, _ = _offline_dependencies(monkeypatch)
    output = tmp_path / "tmp/all-types"
    report = asyncio.run(answer_comparison.run_answer_comparison(
        repository_root=tmp_path, candidate_path=source, output_dir=output,
        include_non_grounded=True, defer_judging=True,
    ))
    assert len(calls) == 6
    assert report["manifest"]["caseIds"] == ["grounded", "clarify"]
    assert report["manifest"]["deferJudging"] is True
    assert report["manifest"]["candidatePath"] == "cases.json"


def test_deferred_judge_does_not_call_provider_or_assign_fake_zero() -> None:
    class ForbiddenProvider:
        def complete_json(self, *args: Any) -> str:
            raise AssertionError("Deferred judge must not call the network")

    judge = answer_comparison._DeferredJudge(ForbiddenProvider(), object())
    score = judge.evaluate(JudgeInput(case_id="grounded", stage=AnswerStage.POST_VERIFIER,
        expected_behavior=Behavior.GROUNDED_ANSWER, question="Synthetic question?",
        answer="Synthetic answer"))
    assert score.error_type == "DEFERRED_JUDGING"
    assert score.strict_success is None


@pytest.mark.parametrize("route", [None, Route.HIERARCHICAL_RAG, Route.HYBRID_RAG])
def test_candidate_answer_case_passes_question_only_to_workflow_and_gold_only_to_judge(
    route: Route | None,
) -> None:
    case = _case("isolation")
    case["userContext"] = {"providedFacts": ["GOLD ONLY FACT"]}
    case["evidence"][0].update({"documentId": "doc", "quote": "GOLD ONLY QUOTE"})
    workflow_calls: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    judge_inputs: list[Any] = []

    class Workflow:
        async def run(
            self, question: str, context: QuestionContext, **kwargs: Any
        ) -> SimpleNamespace:
            workflow_calls.append((question, context.model_dump(exclude_none=True), kwargs))
            response = SimpleNamespace(
                type="ABSTENTION",
                model_dump=lambda **kwargs: {"type": "ABSTENTION"},
            )
            return SimpleNamespace(response=response, audit=None)

    class Judge:
        def evaluate(self, value: Any) -> JudgeResult:
            judge_inputs.append(value)
            return JudgeResult(
                case_id=case["caseId"],
                stage=AnswerStage.POST_VERIFIER,
                status=JudgeStatus.NO_ANSWER,
                citation_score=0,
                reasoning_score=0,
                conclusion_score=0,
            )

    result = asyncio.run(
        answer_comparison.run_candidate_answer_case(
            runtime=SimpleNamespace(workflow=Workflow(), sources=object()),
            judge=Judge(),
            case=case,
            retrieval_route=route,
        )
    )

    assert len(workflow_calls) == 1
    question, context, kwargs = workflow_calls[0]
    assert question == case["question"] and context == {}
    assert kwargs.get("retrieval_route") == route
    assert "GOLD ONLY" not in json.dumps((question, context, kwargs))
    assert len(judge_inputs) == 1
    assert judge_inputs[0].reference_answer == case["referenceAnswer"]
    assert judge_inputs[0].gold_evidence[0].text == "GOLD ONLY QUOTE"
    assert judge_inputs[0].context == {"providedFacts": "GOLD ONLY FACT"}
    assert result["judgeScore"]["status"] == "NO_ANSWER"
