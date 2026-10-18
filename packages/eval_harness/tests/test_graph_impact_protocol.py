from copy import deepcopy

import pytest
from edu_law_eval.graph_impact_protocol import CONDITIONS, build_pilot_plan, extract_saved_plans


def cases():
    return [
        dict(caseId=f"{kind}-{i}", caseType=kind, question=f"question {i}")
        for kind in ("DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION")
        for i in range(7)
    ]


def test_metadata_sample_is_deterministic_and_has_exact_five_condition_coverage():
    source = cases()
    plan = build_pilot_plan(source)
    assert plan == build_pilot_plan(list(reversed(source)))
    assert len(plan["cases"]) == 12 and len(plan["slots"]) == 60
    for case in plan["cases"]:
        assert {s["method"] for s in plan["slots"] if s["caseId"] == case["caseId"]} == set(
            CONDITIONS
        )
    assert len({(s["caseId"], s["method"]) for s in plan["slots"]}) == 60
    bad = deepcopy(source)
    bad.append(bad[0])
    with pytest.raises(ValueError):
        build_pilot_plan(bad)


def test_saved_plans_bind_question_role_and_repaired_response_without_gold():
    case = {"caseId": "a", "question": "original question"}
    start = {
        "event": "START",
        "call": 1,
        "caseId": "a",
        "method": "T_HIERARCHY",
        "role": "planner",
        "messages": [{"role": "user", "content": "original question"}],
    }
    finish = {
        "event": "FINISH",
        "call": 1,
        "status": "RESPONSE",
        "responseText": '{"category":"SINGLE_HOP","subqueries":["search"],"entities":[]}',
    }
    result = extract_saved_plans([case], [start, finish])
    assert result["a"]["subqueries"] == ["search"]
    bad = deepcopy(start)
    bad["messages"][0]["content"] = "other question"
    with pytest.raises(ValueError, match="question"):
        extract_saved_plans([case], [bad, finish])
    assert extract_saved_plans([case], [{**start, "role": "deep"}, finish]) == {}


def test_replay_query_encoder_uses_identical_vectors_across_releases():
    from edu_law_eval.graph_impact_replay import MemoEncoder

    class Encoder:
        calls = []

        def embed_documents(self, texts):
            self.calls.append(list(texts))
            return [[len(t)] for t in texts]

    original = Encoder()
    memo = MemoEncoder(original)
    assert memo.embed_documents(["a", "bb"]) == [[1], [2]]
    assert memo.embed_documents(["bb", "a", "ccc"]) == [[2], [1], [3]]
    assert original.calls == [["a", "bb"], ["ccc"]]
