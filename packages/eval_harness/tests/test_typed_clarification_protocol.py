"""T136 identity, order, and physical budget are independent from old experiments."""

import pytest
from edu_law_eval.typed_clarification_experiment import TypedClarificationBudget
from edu_law_eval.typed_clarification_protocol import POLICY, ordered_slots
from edu_law_rag.providers.chat import ChatMessage


def test_exact_new_inventory_and_budget(tmp_path):
    cases = [{"caseId": f"case-{i}", "pairId": f"family-{i // 2}"} for i in range(24)]
    slots = ordered_slots(cases)
    assert len(slots) == POLICY["slots"] == 144
    budget = TypedClarificationBudget(tmp_path / "new")
    assert (budget.cap, budget.workflow_limit, budget.calls, budget.prior_calls) == (4608, 32, 0, 0)
    with pytest.raises(FileExistsError):
        TypedClarificationBudget(tmp_path / "new")
    with pytest.raises(TypeError):
        TypedClarificationBudget(tmp_path / "carry", prior_calls=1)


def test_budget_stops_before_33rd_physical_attempt_and_on_wire_drift(tmp_path):
    from edu_law_eval.diagnostic_budget import DiagnosticStop

    budget = TypedClarificationBudget(tmp_path / "new")
    budget.begin("case", "NATIVE:LEGACY")
    messages = [ChatMessage(role="user", content="Test")]
    for _ in range(32):
        budget.finish(budget.reserve("deep", messages), response="{}",
                      wire={"model": "qwen3-5-4b"})
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("deep", messages)
    assert budget.calls == 32
    other = TypedClarificationBudget(tmp_path / "drift")
    other.begin("case", "NATIVE:LEGACY")
    other.finish(other.reserve("deep", messages), response="{}", wire={"model": "other"})
    with pytest.raises(DiagnosticStop, match="MODEL_DRIFT"):
        other.reserve("deep", messages)


def test_freeze_json_roundtrip_preserves_tuple_spans_and_rejects_label_policy_drift(
    tmp_path, monkeypatch,
):
    import json
    from types import SimpleNamespace

    from edu_law_eval import typed_clarification_protocol as protocol
    from edu_law_eval.baseline_comparison import _digest

    cases = [{"caseId": f"case-{i}", "pairId": f"family-{i // 2}"} for i in range(24)]
    review = [{"visibleSpans": ({"text": "Nguồn không thay đổi"},)}]
    packet = tmp_path / protocol.PACKET
    packet.parent.mkdir(parents=True)
    packet.write_text(json.dumps({"cases": cases, "sourceReview": review}), encoding="utf-8")
    recipe = tmp_path / "docs/evaluation/t130c-controls-v1.json"
    recipe.parent.mkdir(parents=True)
    recipe.write_text("{}", encoding="utf-8")
    native = tmp_path / "chunks.jsonl"
    native.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(protocol, "PACKET_SHA", _digest(packet))
    monkeypatch.setattr(protocol, "build_fixed_control_contexts",
                        lambda *args: (cases, review, native))
    monkeypatch.setattr(protocol, "authored_inputs", lambda *args: {})
    monkeypatch.setattr(protocol, "load_bookrag_config", lambda *args: SimpleNamespace(
        bundle_path=tmp_path / "bookrag-aiteamvn-2048-v1-full-reviewed-20261015"))
    path = tmp_path / "tmp/t136/protocol/freeze.json"
    manifest = protocol.prepare_freeze(tmp_path, path)
    from edu_law_eval.typed_clarification_experiment import workflow_options

    assert manifest["profileOptions"] == {p: workflow_options(p) for p in protocol.PROFILES}
    assert protocol.validate_freeze(tmp_path, path) == manifest
    assert manifest["sourceReview"][0]["visibleSpans"] == list(review[0]["visibleSpans"])
    with pytest.raises(ValueError):
        protocol.prepare_freeze(tmp_path, path)
    changed = json.loads(path.read_text(encoding="utf-8"))
    changed["policy"]["maxCalls"] = 4609
    path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="drift"):
        protocol.validate_freeze(tmp_path, path)
    review[0]["visibleSpans"] = ({"text": "Nguồn đã bị sửa"},)
    with pytest.raises(ValueError, match="source review drift"):
        protocol.prepare_freeze(tmp_path, tmp_path / "tmp/t136/other.json")
