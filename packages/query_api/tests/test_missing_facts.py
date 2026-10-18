import json

import pytest
from edu_law_api.app import create_app
from edu_law_rag.workflow.contracts import ClarificationResponse, MissingFact
from fastapi.testclient import TestClient
from test_app_answers import FakeRuntime


@pytest.mark.parametrize("facts", [False, True])
def test_rest_sse_and_done_preserve_missing_information_without_private_reasons(facts):
    expected = [{"name": "GPA", "question": "GPA của bạn?"}]
    response = ClarificationResponse(
        request_id="test",
        question="GPA của bạn?" if facts else "Khóa nào?",
        missing_slots=() if facts else ("COHORT",),
        missing_facts=(MissingFact(**expected[0]),) if facts else (),
    )
    with TestClient(create_app(runtime_factory=lambda: FakeRuntime(response))) as client:
        body = client.post("/api/v1/answers", json={"question": "Đủ điều kiện?"}).json()
        with client.stream(
            "POST", "/api/v1/answer-streams", json={"question": "Đủ điều kiện?"}
        ) as stream:
            lines = list(stream.iter_lines())
    event = json.loads(lines[lines.index("event: clarification") + 1].removeprefix("data: "))
    final = json.loads(lines[lines.index("event: done") + 1].removeprefix("data: "))
    assert final == body
    for item in (body, event, final):
        if facts:
            assert item["missingSlots"] == [] and item["missingFacts"] == expected
        else:
            assert item["missingSlots"] == ["COHORT"] and "missingFacts" not in item
        assert "ruleReferences" not in item
