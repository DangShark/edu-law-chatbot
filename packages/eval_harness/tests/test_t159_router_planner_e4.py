from collections import Counter, defaultdict
from types import SimpleNamespace

from edu_law_eval import t159_router_planner_e4 as e4


def _row(case_id: str, strict: bool, route: str = "HIERARCHICAL_RAG", *,
         case_type: str = "SCENARIO_CALCULATION", stages: tuple[str, ...] = ("generation",),
         fallback: str | None = None) -> dict:
    score = int(strict)
    return {"caseId": case_id, "caseType": case_type, "behaviorMatched": True,
            "workflowResponse": {"route": route, "trace": {
                "initialRoute": route, "routeDecision": {"fallbackCause": fallback},
                "providerCalls": [{"stage": s} for s in stages], "failures": []}},
            "judgeScore": {"citationScore": score, "reasoningScore": score,
                           "conclusionScore": score}}


def test_baseline_calls_add_router_and_planner_to_generation_side_calls() -> None:
    assert e4.baseline_calls(_row("a", True, stages=("routing", "generation", "verification"))) == 4
    assert e4.baseline_calls(_row("b", True, "HYBRID_RAG", stages=("generation",))) == 2


def test_plan_errors_count_router_fallbacks_and_planning_failures() -> None:
    assert e4.plan_errors(_row("a", True, fallback="INVALID_JSON")) == 1
    assert e4.plan_errors(_row("a", True, fallback="LOW_CONFIDENCE")) == 0
    row = _row("a", True)
    row["workflowResponse"]["trace"]["failures"] = [{"stage": "retrieval_planning"}]
    assert e4.plan_errors(row) == 1


def test_call_counter_attributes_calls_to_the_running_case() -> None:
    counts: dict = defaultdict(Counter)
    budget = SimpleNamespace(_active=("case-1", "M"))
    client = SimpleNamespace(complete_json=lambda messages: "{}", model="m")
    counter = e4.CallCounter(client, "planner", budget, counts)  # type: ignore[arg-type]
    counter.complete_json([])
    counter.complete_json([])
    assert counts == {"case-1": Counter({"planner": 2})}
    assert counter.model == "m"


def test_gate_passes_when_quality_holds_and_calls_drop() -> None:
    base = {f"c{i}": _row(f"c{i}", True, stages=("generation", "verification"))
            for i in range(4)}
    arm = {i: _row(i, True) for i in base}
    calls = {i: {"decision": 1, "deep": 2} for i in base}  # planner skipped: 4 → 3 calls
    result = e4.compare_arm(base, arm, calls, stress={})
    assert result["callsPerQuestion"] == {"base": 4.0, "candidate": 3.0, "reduction": 0.25}
    assert result["plannerSkipped"] == 4 and result["routeAgreement"] == 1.0
    assert result["pass"]


def test_gate_fails_on_quality_drop_or_small_saving() -> None:
    base = {f"c{i}": _row(f"c{i}", True, stages=("generation", "verification"))
            for i in range(4)}
    worse = {"c0": _row("c0", False)}
    result = e4.compare_arm(base, worse, {"c0": {"decision": 1, "deep": 2}}, stress={})
    assert not result["checks"]["devNotLower"] and not result["pass"]
    same = {i: _row(i, True) for i in base}
    full = {i: {"decision": 1, "planner": 1, "deep": 2} for i in base}
    assert not e4.compare_arm(base, same, full, stress={})["checks"]["efficiency"]


def test_arm_caps_stay_inside_the_approved_envelope() -> None:
    assert sum(a.qwen_cap for a in e4.ARMS.values()) <= 1400
    assert sum(a.judge_cap for a in e4.ARMS.values()) <= 400


def test_budget_directory_never_reuses_an_existing_one(tmp_path) -> None:
    assert e4.budget_directory(tmp_path, "A") == tmp_path / "A-budget"
    (tmp_path / "A-budget").mkdir()
    (tmp_path / "A-budget-2").mkdir()
    assert e4.budget_directory(tmp_path, "A") == tmp_path / "A-budget-3"


def _journal(case_id: str, start: int, roles: list[str], router_text: str) -> list[dict]:
    events = []
    for offset, role in enumerate(roles):
        call = start + offset
        events.append({"event": "START", "call": call, "caseId": case_id, "role": role})
        text = router_text if offset == 0 else "{}"
        events.append({"event": "FINISH", "call": str(call), "status": "RESPONSE",
                       "responseText": text})
    return events


def test_reconstruct_calls_reads_router_plan_and_live_generation() -> None:
    import json as _json
    route = {"route": "HIERARCHICAL_RAG", "confidence": 0.9, "reason": "MULTI_PROVISION"}
    good = _json.dumps({**route, "subqueries": ["a"], "entities": []})
    bad = _json.dumps({**route, "subqueries": [], "entities": []})
    base = {"k": _row("k", True, stages=("generation", "verification")),
            "b": _row("b", True), "h": _row("h", True, "HYBRID_RAG",
                                           stages=("generation", "verification"))}
    rows = {"k": _row("k", True), "b": _row("b", True), "h": _row("h", True, "HYBRID_RAG")}
    journal = (_journal("k", 1, ["decision", "deep", "deep", "decision"], good)
               + _journal("b", 10, ["decision", "deep"], bad)
               + _journal("h", 20, ["decision"], good))
    calls = e4.reconstruct_calls(base, rows, journal)
    assert calls["k"] == {"decision": 1, "planner": 0, "generation": 3}
    assert calls["b"] == {"decision": 1, "planner": 1, "generation": 1}
    assert calls["h"] == {"decision": 1, "planner": 0, "generation": 2}  # baseline's


def test_freeze_imports_an_interrupted_run(tmp_path, monkeypatch) -> None:
    root = tmp_path
    (root / "tmp" / "old" / "UNIFIED_V1").mkdir(parents=True)
    (root / "tmp" / "old" / "freeze.json").write_text("{}", "utf-8")
    (root / "tmp" / "old" / "UNIFIED_V1" / "cases.jsonl").write_text("{}\n", "utf-8")
    monkeypatch.setattr(e4, "FROZEN", ())
    payload = e4.freeze(root, root / "tmp" / "new", root / "tmp" / "old")
    assert list(payload["imported"]["files"]) == ["UNIFIED_V1/cases.jsonl"]
    assert (root / "tmp" / "new" / "UNIFIED_V1" / "cases.jsonl").read_text("utf-8") == "{}\n"
