"""F70 (user 10/12/2026): a question the API accepts never fails inside the workflow for its
length. Before, the API took 4.000 characters and QuestionPart only 2.000: a 3.840-character
question answered 500 INTERNAL_ERROR (demo QA). Now both read MAX_QUESTION_CHARACTERS."""

from __future__ import annotations

from edu_law_api.app import AnswerRequest, create_app
from edu_law_rag.workflow.contracts import MAX_QUESTION_CHARACTERS, GeneralAnswerResponse
from edu_law_rag.workflow.grounded import QuestionPart
from fastapi.testclient import TestClient


class Workflow:
    def __init__(self) -> None:
        self.questions: list[str] = []

    async def answer(self, question: str, context: object, *, request_id: str
                     ) -> GeneralAnswerResponse:
        self.questions.append(question)
        return GeneralAnswerResponse(request_id=request_id, answer="Ngoài phạm vi.")


class Runtime:
    def __init__(self) -> None:
        self.workflow = Workflow()
        self.sources = None

    def close(self) -> None:
        pass


def _limit(model: type, field: str) -> int:
    metadata = model.model_fields[field].metadata  # type: ignore[attr-defined]
    return next(item.max_length for item in metadata if hasattr(item, "max_length"))


def test_the_api_and_every_question_part_share_one_limit() -> None:
    assert MAX_QUESTION_CHARACTERS == 2000
    assert _limit(AnswerRequest, "question") == _limit(QuestionPart, "question")
    QuestionPart(question_id="Q1", question="x" * MAX_QUESTION_CHARACTERS)


def test_a_longer_question_is_refused_at_the_door_not_inside_the_workflow() -> None:
    runtime = Runtime()
    with TestClient(create_app(runtime_factory=lambda: runtime)) as client:
        longest = client.post("/api/v1/answers",
                              json={"question": "a" * MAX_QUESTION_CHARACTERS, "context": {}})
        longer = client.post("/api/v1/answers",
                             json={"question": "a" * (MAX_QUESTION_CHARACTERS + 1), "context": {}})
    assert longest.status_code == 200
    assert longer.status_code == 422
    assert longer.json()["error"]["code"] == "VALIDATION_ERROR"
    assert runtime.workflow.questions == ["a" * MAX_QUESTION_CHARACTERS]
