"""T157K live harness helpers (ADR-0109): replay, budget, gates — no network."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t157_bookindex_live as live
from edu_law_eval.t153_g3_offline import request_key
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import output_schema

MESSAGES = [ChatMessage(role="system", content="s"), ChatMessage(role="user", content="u")]


class Live:
    model = "qwen"

    def __init__(self) -> None:
        self.calls = 0

    def complete_json(self, messages: Any) -> str:
        self.calls += 1
        return "live"


def test_replay_answers_recorded_requests_and_calls_live_otherwise() -> None:
    schema = {"type": "object"}
    recorded = {request_key([m.model_dump() for m in MESSAGES], schema): "recorded"}
    client = Live()
    replay = live.ReplayThenLive(client, recorded)
    with output_schema(schema):
        assert replay.complete_json(MESSAGES) == "recorded"
    # The output schema is part of the identity: another schema is a new request.
    with output_schema({"type": "array"}):
        assert replay.complete_json(MESSAGES) == "live"
    assert (replay.hits, client.calls) == (1, 1)


def test_gate_r_budget_admits_the_deep_planner_but_not_generation_roles(tmp_path: Path) -> None:
    budget = live.GateRBudget(tmp_path / "budget")
    budget.begin("pilot-001", "BOOKINDEX_V3")
    assert budget.reserve("deep", MESSAGES) == 1
    assert budget.reserve("planner", MESSAGES) == 2
    with pytest.raises(live.DiagnosticStop):
        budget.reserve("fast", MESSAGES)
    assert budget.cap == live.RETRIEVAL_QWEN_CAP


def record(method: str, case: str, recall: float, status: str = "READY") -> dict[str, Any]:
    score = None if status == "ERROR" else {"recallAt5": recall, "mrrAt5": recall,
                                            "finalContextRecall": 1.0}
    return {"method": method, "caseId": case, "status": status, "score": score}


def test_gate_r_counts_errors_as_zero_and_needs_a_stress_gain() -> None:
    categories = {"pilot-501": "STRUCTURE", "pilot-502": "CHANGE"}
    records = [
        record(live.BASE, "pilot-001", 1.0), record(live.CAND, "pilot-001", 1.0),
        record(live.BASE, "pilot-501", 0.0), record(live.CAND, "pilot-501", 1.0),
        record(live.BASE, "pilot-502", 1.0), record(live.CAND, "pilot-502", 1.0),
    ]
    passed = live.gate_retrieval(records, categories)
    assert passed["pass"] and passed["shared"] == 3
    records[-1] = record(live.CAND, "pilot-502", 0.0, status="ERROR")
    failed = live.gate_retrieval(records, categories)
    assert not failed["checks"]["noStressGroupLower"]
    assert failed["metrics"][live.CAND]["STRESS_CHANGE"]["recallAt5"] == 0.0


def answer(case: str, case_type: str, strict: bool, route: str = "HIERARCHICAL_RAG") -> dict:
    score = 1.0 if strict else 0.0
    return {"caseId": case, "caseType": case_type, "actualResponseType": "ANSWER",
            "judgeScore": {"citationScore": score, "reasoningScore": score,
                           "conclusionScore": score},
            "workflowResponse": {"route": route, "trace": {"initialRoute": route}}}


def test_routing_filter_and_t151_reuse_exclude_revised_gold() -> None:
    assert live.routed_to_bookrag(answer("a", "DIRECT", True))
    assert not live.routed_to_bookrag(answer("a", "DIRECT", True, route="HYBRID_RAG"))
    rows = live._t151_rows(Path.cwd())
    assert "pilot-057" not in rows and len(rows) == 140


def test_gate_a_counts_stress_cases_as_targets() -> None:
    base = {"s": answer("pilot-501", "DIRECT", False), "d": answer("d", "DIRECT", True),
            "t": answer("t", "SCENARIO_CALCULATION", True)}
    cand = {**base, "s": answer("pilot-501", "DIRECT", True)}
    result = live.gate_answers(base, cand, {"s"})
    assert result["stressCases"] == 1 and result["winsLosses"] == [1, 0]
    assert result["strictTarget"] == {"base": 0.5, "candidate": 1.0}
    assert result["checks"]["directNotLower"] and result["pass"]
