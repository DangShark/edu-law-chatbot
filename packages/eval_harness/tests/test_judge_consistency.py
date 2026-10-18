"""Synthetic regression checks for batch-local, blinded judge consistency."""

import json
from collections.abc import Sequence

from edu_law_eval import answer_judge
from edu_law_eval.answer_judge import (
    AnswerJudge,
    AnswerStage,
    JudgeCitation,
    JudgeEvidence,
    JudgeInput,
    JudgeResult,
    JudgeStatus,
)
from edu_law_eval.contracts import Behavior
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.retrieval.sources import CitationMetadata


class ChangingProvider:
    """Expose inconsistency instead of returning the same answer on every call."""

    model = "synthetic-independent-judge"

    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[ChatMessage, ...]] = []

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.calls.append(tuple(messages))
        return self.responses.pop(0)


class SyntheticSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id != "synthetic-rule:clause-1":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id=node_id,
            document_id="synthetic-document",
            document_number="SYNTHETIC/1",
            document_title="Synthetic test fixture",
            hierarchy_path=("Synthetic rule", "Clause 1"),
            excerpt="An application requires a completed form.",
            canonical_path="synthetic/source.pdf",
            canonical_page_start=2,
            canonical_page_end=2,
        )


def _input(case_id: str = "synthetic-a") -> JudgeInput:
    evidence = JudgeEvidence(
        node_id="synthetic-rule:clause-1",
        document_id="synthetic-document",
        text="An application requires a completed form.",
        evidence_id="E1",
    )
    return JudgeInput(
        case_id=case_id,
        stage=AnswerStage.POST_VERIFIER,
        expected_behavior=Behavior.GROUNDED_ANSWER,
        question="What is required for this synthetic application?",
        context={"program": "synthetic-program"},
        reference_answer="A completed form is required.",
        gold_evidence=(evidence,),
        retrieved_evidence=(evidence,),
        answer="A completed form is required.",
        citations=(
            JudgeCitation(
                node_id=evidence.node_id,
                document_id=evidence.document_id,
                canonical_page=2,
                evidence_id="E1",
            ),
        ),
    )


def _response(score: int) -> str:
    return json.dumps(
        {
            "citationScore": score,
            "reasoningScore": score,
            "conclusionScore": score,
            "citationReason": f"Synthetic citation score {score}.",
            "reasoningReason": f"Synthetic reasoning score {score}.",
            "conclusionReason": f"Synthetic conclusion score {score}.",
            "errorType": None,
        }
    )


def _scores(result: JudgeResult) -> tuple[int | None, int | None, int | None]:
    return result.citation_score, result.reasoning_score, result.conclusion_score


def test_identical_blinded_inputs_share_one_score_preserving_case_and_stage() -> None:
    provider = ChangingProvider(_response(1), _response(0))
    first = _input()
    second = first.model_copy(update={"case_id": "synthetic-b", "stage": AnswerStage.PRE_VERIFIER})

    results = answer_judge.evaluate_consistent_inputs(
        AnswerJudge(provider, SyntheticSources()), (first, second)
    )

    assert isinstance(results, tuple)
    assert len(results) == 2
    assert [_scores(result) for result in results] == [(1, 1, 1), (1, 1, 1)]
    assert [(result.case_id, result.stage) for result in results] == [
        (first.case_id, first.stage),
        (second.case_id, second.stage),
    ]
    assert all(result.status is JudgeStatus.SCORED for result in results)
    assert len(provider.calls) == 1
    payload = json.loads(provider.calls[0][1].content)
    assert "caseId" not in payload and "stage" not in payload


def test_batch_keeps_input_order_when_equal_payloads_are_nonadjacent() -> None:
    provider = ChangingProvider(_response(1), _response(0), _response(0))
    first = _input("synthetic-first")
    different = first.model_copy(
        update={"case_id": "synthetic-middle", "answer": "No form is required."}
    )
    duplicate = first.model_copy(update={"case_id": "synthetic-last"})

    results = answer_judge.evaluate_consistent_inputs(
        AnswerJudge(provider, SyntheticSources()), (first, different, duplicate)
    )

    assert [result.case_id for result in results] == [
        "synthetic-first",
        "synthetic-middle",
        "synthetic-last",
    ]
    assert [_scores(result) for result in results] == [(1, 1, 1), (0, 0, 0), (1, 1, 1)]
    assert len(provider.calls) == 2


def test_each_judge_visible_field_difference_requires_its_own_evaluation() -> None:
    base = _input()
    updates = (
        {"question": "Is a form required for this synthetic application?"},
        {"answer": "A signed and completed form is required."},
        {"reference_answer": "A signed and completed form is required."},
        {"context": {"program": "another-synthetic-program"}},
        {"citations": (base.citations[0].model_copy(update={"canonical_page": 3}),)},
        {
            "retrieved_evidence": (
                base.retrieved_evidence[0].model_copy(update={"text": "A different context."}),
            )
        },
        {
            "gold_evidence": (
                base.gold_evidence[0].model_copy(update={"text": "A different reference rule."}),
            )
        },
        {"expected_behavior": Behavior.CLARIFICATION},
    )
    inputs = (base,) + tuple(
        base.model_copy(update={**update, "case_id": f"synthetic-changed-{index}"})
        for index, update in enumerate(updates)
    )
    # The non-grounded behavior is evaluated locally without a provider call.
    provider = ChangingProvider(*(_response(index % 2) for index in range(8)))

    results = answer_judge.evaluate_consistent_inputs(
        AnswerJudge(provider, SyntheticSources()), inputs
    )

    assert len(results) == len(inputs)
    assert [result.case_id for result in results] == [item.case_id for item in inputs]
    assert len(provider.calls) == 8
    assert len({call[1].content for call in provider.calls}) == 8
    assert results[5].citation_score == 0
    assert results[5].error_type == "INVALID_CITATION"
    assert results[-1].status is JudgeStatus.NOT_APPLICABLE


def test_equal_inputs_are_rejudged_in_a_new_batch_without_a_persistent_cache() -> None:
    provider = ChangingProvider(_response(1), _response(0))
    judge = AnswerJudge(provider, SyntheticSources())
    inputs = (_input(), _input("synthetic-duplicate"))

    first = answer_judge.evaluate_consistent_inputs(judge, inputs)
    second = answer_judge.evaluate_consistent_inputs(judge, inputs)

    assert [_scores(result) for result in first] == [(1, 1, 1), (1, 1, 1)]
    assert [_scores(result) for result in second] == [(0, 0, 0), (0, 0, 0)]
    assert len(provider.calls) == 2


def test_no_answer_and_non_grounded_results_keep_status_metadata_and_zero_policy() -> None:
    provider = ChangingProvider()
    absent = _input("synthetic-absent").model_copy(update={"answer": None})
    duplicate = absent.model_copy(
        update={"case_id": "synthetic-absent-copy", "stage": AnswerStage.PRE_VERIFIER}
    )
    non_grounded = _input("synthetic-non-grounded").model_copy(
        update={"expected_behavior": Behavior.CLARIFICATION}
    )

    results = answer_judge.evaluate_consistent_inputs(
        AnswerJudge(provider, SyntheticSources()), (absent, duplicate, non_grounded)
    )

    assert [result.case_id for result in results] == [
        absent.case_id,
        duplicate.case_id,
        non_grounded.case_id,
    ]
    assert results[1].stage is AnswerStage.PRE_VERIFIER
    for result in results[:2]:
        assert result.status is JudgeStatus.NO_ANSWER
        assert _scores(result) == (0, 0, 0)
        assert result.strict_success == 0
        assert result.error_type == "NO_ANSWER"
    assert results[2].status is JudgeStatus.NOT_APPLICABLE
    assert _scores(results[2]) == (None, None, None)
    assert provider.calls == []


def test_failed_evaluation_is_shared_as_failure_without_retrying_for_a_better_score() -> None:
    provider = ChangingProvider("not JSON", _response(1))
    judge = AnswerJudge(provider, SyntheticSources(), max_attempts=1)
    first = _input("synthetic-failed")
    duplicate = first.model_copy(
        update={"case_id": "synthetic-failed-copy", "stage": AnswerStage.PRE_VERIFIER}
    )

    results = answer_judge.evaluate_consistent_inputs(judge, (first, duplicate))

    assert [result.case_id for result in results] == [first.case_id, duplicate.case_id]
    assert [result.stage for result in results] == [first.stage, duplicate.stage]
    for result in results:
        assert result.status is JudgeStatus.EVALUATION_FAILED
        assert _scores(result) == (None, None, None)
        assert result.strict_success is None
        assert result.error_type == "JUDGE_OUTPUT_SCHEMA_ERROR"
    assert len(provider.calls) == 1


def test_input_identity_includes_resolved_canonical_metadata_and_source_excerpt() -> None:
    class RevisedSources(SyntheticSources):
        def resolve(self, node_id: str) -> CitationMetadata:
            return (
                super()
                .resolve(node_id)
                .model_copy(
                    update={
                        "excerpt": "The canonical source now requires a signed form.",
                        "document_number": "SYNTHETIC/2",
                        "hierarchy_path": ("Revised synthetic rule", "Clause 1"),
                    }
                )
            )

    provider = ChangingProvider()
    item = _input()
    original = AnswerJudge(provider, SyntheticSources())
    revised = AnswerJudge(provider, RevisedSources())

    assert original.input_identity(item) != revised.input_identity(item)
    assert original.input_identity(item) == original.input_identity(
        item.model_copy(update={"case_id": "another-case", "stage": AnswerStage.PRE_VERIFIER})
    )
    assert provider.calls == []
