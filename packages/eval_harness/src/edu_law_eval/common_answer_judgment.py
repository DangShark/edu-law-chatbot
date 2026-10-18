"""Prepare blinded, stage-specific saved inputs for the existing pointwise judge."""

from collections.abc import Mapping
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.answer_format import render_grounded_sections
from edu_law_rag.workflow.answer_led import AnswerLedDraft
from edu_law_rag.workflow.answer_led_execution import compile_outcome
from edu_law_rag.workflow.contracts import (
    AnswerResponse,
    Route,
    WorkflowResponse,
    WorkflowResponseAdapter,
    WorkflowTrace,
)
from edu_law_rag.workflow.diagnostics import PrivateDraftAdapter
from edu_law_rag.workflow.grounded import QuestionPart

from edu_law_eval.answer_judge import AnswerStage, JudgeInput
from edu_law_eval.development_quality_check import make_candidate_judge_input


def prepare_common_judge_inputs(
    record: Mapping[str, Any],
    case: Mapping[str, Any],
) -> tuple[JudgeInput, JudgeInput]:
    """No method label enters the judge; no judgment/model call is performed here."""
    post = WorkflowResponseAdapter.validate_python(record["postVerifier"]["response"])
    final = tuple(Evidence.model_validate(item) for item in record["finalContext"])
    post_input = make_candidate_judge_input(case=case, response=post, evidence=final)
    raw_draft = record["preVerifier"]["draft"]
    initial = tuple(Evidence.model_validate(item) for item in record["preVerifier"]["context"])
    pre: WorkflowResponse | None = None
    if raw_draft is not None:
        draft = PrivateDraftAdapter.validate_python(raw_draft)
        if isinstance(draft, AnswerLedDraft):
            snapshot = record["contextSnapshots"][0]
            parts = tuple(QuestionPart.model_validate(p) for p in snapshot["questionParts"])
            pre = compile_outcome(draft, parts, request_id="saved-pre-verifier",
                                  route=Route.HYBRID_RAG, trace=WorkflowTrace())
        elif draft.citations and draft.claims:
            pre = AnswerResponse(
                request_id="saved-pre-verifier",
                route=Route.HYBRID_RAG,
                answer=render_grounded_sections(draft.sections, draft.citations),
                citations=draft.citations,
            )
    pre_input = make_candidate_judge_input(case=case, response=pre, evidence=initial).model_copy(
        update={"stage": AnswerStage.PRE_VERIFIER}
    )
    return pre_input, post_input
