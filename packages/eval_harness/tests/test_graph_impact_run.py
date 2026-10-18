import pytest
from edu_law_eval.graph_impact_run import ImpactBudget, audit_impact_journal, graph_condition


def test_condition_identity_never_converts_adaptive_into_forced_hierarchy():
    assert graph_condition("A_OLD") == ("ADAPTIVE", None)
    assert graph_condition("A_NEW") == ("ADAPTIVE", None)
    assert graph_condition("T_NEW")[1].value == "HIERARCHICAL_RAG"
    assert graph_condition("N_HYBRID") == ("B2_HYBRID", None)
    with pytest.raises(ValueError):
        graph_condition("unknown")


def test_approved_counter_and_model_stop_do_not_reset_between_conditions(tmp_path):
    from edu_law_rag.providers.chat import ProviderRequestError

    budget = ImpactBudget(tmp_path / "out")
    assert budget.cap == 1920 and budget.workflow_limit == 32
    budget.begin("same", "A_OLD")
    call = budget.reserve("decision", [])
    budget.finish(call, response="{}", wire={"model": "qwen3-5-4b"})
    budget.end()
    budget.begin("same", "A_NEW")
    assert budget.calls == 1 and budget.workflow_calls == 0
    call = budget.reserve("decision", [])
    budget.finish(call, response="{}", wire={"model": "wrong"})
    with pytest.raises(ProviderRequestError):
        budget.reserve("deep", [])
    assert budget.calls == 2 and budget.stop_reason == "MODEL_DRIFT"


def test_lineage_audit_preserves_condition_identity():
    assert audit_impact_journal([], [{"caseId": "a", "method": "A_NEW"}]) == []
    with pytest.raises(ValueError):
        audit_impact_journal([], [{"caseId": "a", "method": "wrong"}])


def test_local_resource_failure_does_not_consume_live_reservation(monkeypatch, tmp_path):
    import asyncio
    from contextlib import contextmanager
    from types import SimpleNamespace

    import edu_law_eval.graph_impact_run as module

    @contextmanager
    def clients(_):
        yield SimpleNamespace()

    @contextmanager
    def unavailable(*args, **kwargs):
        raise RuntimeError("local index locked")
        yield  # pragma: no cover

    protocol = tmp_path / module.DIRECTORY
    protocol.mkdir(parents=True)
    (protocol / "freeze.json").write_text("{}")
    (protocol / "sample.json").write_text("[]")
    monkeypatch.setattr(
        module,
        "validate_graph_impact",
        lambda _: {"releaseBlocks": ["NEW", "OLD"], "baselineRoot": str(tmp_path)},
    )
    monkeypatch.setattr(module, "validate_common_profile", lambda _: {})
    monkeypatch.setattr(module, "build_query_providers", clients)
    monkeypatch.setattr(module, "validate_diagnostic_providers", lambda _: None)
    monkeypatch.setattr(module, "wrap_diagnostic_providers", lambda p, b: p)
    monkeypatch.setattr(module, "open_suite", unavailable)
    with pytest.raises(RuntimeError, match="locked"):
        asyncio.run(module.run_pilot(tmp_path, {}))
    assert not (protocol / "generation-reservation.json").exists()
