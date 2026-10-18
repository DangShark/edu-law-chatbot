import asyncio

from edu_law_eval.answer_judge import AnswerJudge, AnswerStage
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.common_baseline_workflow import run_common_case
from edu_law_rag.workflow.contracts import QuestionContext
from test_common_baseline_workflow import DOC, NODE, QUESTION, TEXT, suite


def test_shared_blinded_judge_inputs_and_stage_are_identical_for_equal_answers():
    runtime, _, _, _ = suite()
    case = {
        "caseId": "one",
        "question": QUESTION,
        "caseType": "DIRECT",
        "referenceAnswer": "Quy định đăng ký học phần.",
        "evidence": [{"evidenceId": "G1", "nodeId": NODE, "documentId": DOC, "quote": TEXT}],
    }
    inputs = []
    for method in runtime.methods:
        record = asyncio.run(
            run_common_case(
                runtime,
                method=method,
                question=QUESTION,
                context=QuestionContext(document_id=DOC),
                request_id=method,
            )
        )
        inputs.append(prepare_common_judge_inputs(record, case))
    assert all(pair[0].stage is AnswerStage.PRE_VERIFIER for pair in inputs)
    assert all(pair[1].stage is AnswerStage.POST_VERIFIER for pair in inputs)
    assert all(pair == inputs[0] for pair in inputs)
    # Judge identity excludes method/route; source contract and actual evidence remain.
    judge = AnswerJudge(None, runtime.bridge.sources)
    assert len({judge.input_identity(item) for pair in inputs for item in pair}) == 1
