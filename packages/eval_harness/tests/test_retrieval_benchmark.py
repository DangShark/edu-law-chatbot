"""Retrieval report contracts: reproducibility, honest denominators and no generation."""

import asyncio
import hashlib
import json
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval.diagnostic_budget import DiagnosticStop
from edu_law_eval.retrieval_benchmark import (
    METHODS,
    PROTOCOL,
    RetrievalBudget,
    collect_retrieval,
    freeze_retrieval_sample,
    run_benchmark,
    summarize_benchmark,
)
from edu_law_rag.workflow.contracts import WorkflowTrace

ROOT = Path(__file__).resolve().parents[3]


def test_sample_preserves_source_rows_and_covers_all_answerable_types(tmp_path):
    source = tmp_path / "gold.json"
    original = json.loads((ROOT / "data/benchmarks/gold-300-candidates-v1.json").read_text("utf8"))
    source.write_text(json.dumps(original, ensure_ascii=False), encoding="utf8")
    output = tmp_path / "tmp/sample"
    manifest = freeze_retrieval_sample(tmp_path, source, output)
    assert freeze_retrieval_sample(tmp_path, source, output) == manifest
    rows = json.loads((output / "sample.json").read_text("utf8"))
    assert len(rows) == len({r["questionFamilyId"] for r in rows}) == 100
    # Proportional to the live benchmark composition (360 cases since ADR-0108/T153D).
    assert Counter(r["caseType"] for r in rows) == {
        "DIRECT": 26, "SYNTHESIS_COMPARISON": 29, "SCENARIO_CALCULATION": 45,
    }
    by_id = {r["caseId"]: r for r in original}
    assert all(row == by_id[row["caseId"]] for row in rows)
    assert len(manifest["excluded"]) == 32
    assert set(manifest["coverage"]["sourceForms"]) == {"PROSE", "TABLE", "EXCEPTION", "FORMULA"}
    assert set(manifest["coverage"]["questionStyles"]) == {"NATURAL", "FORMAL", "ABBREVIATED"}
    with pytest.raises(ValueError, match="differ"):
        freeze_retrieval_sample(tmp_path, source, output, seed=99)


def test_errors_and_not_run_stay_in_fixed_denominator():
    records = [
        {"method": "ADAPTIVE", "status": "READY", "score": {
            "recallAt5": 1., "mrrAt5": .5, "finalContextRecall": 1.,
        }},
        {"method": "ADAPTIVE", "status": "ERROR", "score": None},
    ]
    stats = summarize_benchmark(records, expected=4)["ADAPTIVE"]
    assert stats["recallAt5"] == .25
    assert stats["mrrAt5"] == .125
    assert stats["finalContextRecall"] == .25
    assert stats["notRun"] == 2
    assert stats["statusCounts"] == {"READY": 1, "ERROR": 1}


def test_budget_rejects_answer_roles_and_enforces_deadline(tmp_path):
    clock = [0.]
    budget = RetrievalBudget(tmp_path / "budget", clock=lambda: clock[0])
    budget.begin("q1", "ADAPTIVE")
    with pytest.raises(DiagnosticStop, match="DISABLED_ROLE"):
        budget.reserve("deep", [])
    other = RetrievalBudget(tmp_path / "other", clock=lambda: clock[0])
    clock[0] = 14400.
    with pytest.raises(DiagnosticStop, match="DEADLINE"):
        other.begin("q1", "ADAPTIVE")


def test_budget_physical_and_case_caps_cannot_be_carried(tmp_path):
    budget = RetrievalBudget(tmp_path / "budget")
    budget.begin("q1", "ADAPTIVE")
    for _ in range(10):
        budget.reserve("decision", [])
    with pytest.raises(DiagnosticStop, match="WORKFLOW_CAP"):
        budget.reserve("planner", [])
    budget2 = RetrievalBudget(tmp_path / "second")
    budget2.calls = 1000
    budget2.begin("q1", "ADAPTIVE")
    with pytest.raises(DiagnosticStop, match="BATCH_CAP"):
        budget2.reserve("planner", [])
    with pytest.raises(FileExistsError):
        RetrievalBudget(tmp_path / "budget")


@pytest.mark.parametrize("method", ["ADAPTIVE", "B1_DENSE", "B2_HYBRID", "B3_GRAPH"])
def test_public_retrieval_boundary_never_calls_generation_or_passes_gold(method):
    calls = []

    class Workflow:
        async def retrieve(self, question, context, **options):
            calls.append((question, options))
            return SimpleNamespace(
                status="READY", trace=WorkflowTrace(), evidence=(), candidate_ids=(),
                error_code=None, diagnostics={},
            )

        async def run(self, *args, **kwargs):
            raise AssertionError("Answer generation must never run")

    suite = SimpleNamespace(
        adaptive=Workflow(), workflows={method: Workflow()},
        bridge=SimpleNamespace(sources=None, metric_units=lambda _: ()),
        preparers={method: SimpleNamespace(selected_hits=(), raw_hits=())},
    )
    record = asyncio.run(collect_retrieval(suite, method, "question only", "id1"))
    assert record["method"] == method
    assert len(calls) == 1 and calls[0][0] == "question only"
    assert calls[0][1] == {
        "request_id": f"t138-id1-{method}",
        **({"hybrid_only": True} if method != "ADAPTIVE" else {}),
    }


@pytest.mark.parametrize("fatal", [False, True])
def test_full_orchestration_keeps_error_runs_once_and_seals_outputs(tmp_path, monkeypatch, fatal):
    import edu_law_eval.retrieval_benchmark as module

    source = tmp_path / "source.json"
    source.write_bytes((ROOT / "data/benchmarks/gold-300-candidates-v1.json").read_bytes())
    output = tmp_path / "tmp/measurement"
    sample = freeze_retrieval_sample(tmp_path, source, output / "sample")
    freeze = {**PROTOCOL, "sampleManifest": sample, "inputHashes": {}, "activeBundle": "fake"}
    manifest = output / "freeze.json"
    manifest.write_text(json.dumps(freeze), encoding="utf8")
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    (output / "freeze.sha256").write_text(digest)
    (output / "preflight.json").write_text(json.dumps({
        "status": "PASS_OFFLINE_ONLY", "freezeSha256": digest, "physicalCalls": 0,
    }))
    seen = []
    budgets = []

    @contextmanager
    def fake_suite(*args):
        budgets.append(args[-1])
        yield SimpleNamespace(
            bridge=SimpleNamespace(audit=lambda: {}, metric_units=lambda _: ()),
            native=SimpleNamespace(retrieve=lambda *args, **kwargs: ()),
        )

    async def fake_collect(suite, method, question, case_id):
        seen.append((case_id, method))
        if fatal and len(seen) == 4:
            budgets[0].stop_reason = "AUTH_FAILURE"
        return {
            "caseId": case_id, "method": method,
            "status": "ERROR" if len(seen) == 4 else "READY", "errorCode": None,
            "metricContext": [], "trace": {}, "textBytes": 0,
        }

    monkeypatch.setattr(module, "open_benchmark_suite", fake_suite)
    monkeypatch.setattr(module, "collect_retrieval", fake_collect)
    monkeypatch.setattr(module, "validate_common_profile", lambda _: {})
    result = asyncio.run(run_benchmark(tmp_path, output, {}))
    assert len(seen) == len(set(seen)) == (4 if fatal else 400)
    assert [m for _, m in seen[:4]] == list(METHODS)
    assert result["status"] == ("INCOMPLETE" if fatal else "COMPLETE")
    assert result["overall"]["ADAPTIVE"]["statusCounts"] == (
        {"ERROR": 1} if fatal else {"ERROR": 1, "READY": 99}
    )
    assert result["overall"]["ADAPTIVE"]["expected"] == 100
    assert result["physicalCalls"] == 0
    assert (output / "report.md").is_file()
    assert len((output / "live/cases.jsonl").read_text("utf8").splitlines()) == len(seen)
    with pytest.raises(FileExistsError):
        asyncio.run(run_benchmark(tmp_path, output, {}))


def test_input_drift_prevents_any_reservation(tmp_path):
    import edu_law_eval.retrieval_benchmark as module

    data = tmp_path / "source.json"
    data.write_text("changed")
    with pytest.raises(ValueError, match="drift"):
        module._check_inputs({str(data): "frozen_old_hash"})


def test_hybrid_vector_bytes_are_frozen_and_drift_blocks_live(tmp_path, monkeypatch):
    import edu_law_eval.retrieval_benchmark as module
    from edu_law_eval.baseline_inventory import BaselinePaths

    db = tmp_path / "data/hybrid/collection/name/storage.sqlite"
    db.parent.mkdir(parents=True)
    db.write_bytes(b"old vector bytes")
    (tmp_path / "data/book").mkdir()
    sample = tmp_path / "tmp/measurement/sample"
    sample.mkdir(parents=True)
    monkeypatch.setattr(module, "load_bookrag_config", lambda _: SimpleNamespace(
        bundle_path=Path("data/book"), model_cache_path=Path("data/cache"),
    ))
    monkeypatch.setattr(module, "load_index_config", lambda _: SimpleNamespace(
        manifest_path=Path("data/manifest.json"), clean_tree_path=Path("data/tree.json"),
        index_path=Path("data/hybrid"), sparse_model_cache_path=None,
    ))
    inputs = module._snapshot(tmp_path, BaselinePaths(tmp_path), {"fileHashes": {}}, sample)
    assert str(db.resolve()) in inputs
    output = sample.parent
    freeze = output / "freeze.json"
    freeze.write_text(json.dumps({**PROTOCOL, "inputHashes": inputs}), encoding="utf8")
    (output / "freeze.sha256").write_text(hashlib.sha256(freeze.read_bytes()).hexdigest())
    db.write_bytes(b"different vector bytes")
    with pytest.raises(ValueError, match="drift"):
        asyncio.run(run_benchmark(tmp_path, output, {}))
    assert not (output / "live").exists()


def test_transport_streak_stops_but_semantic_failure_does_not(tmp_path):
    from edu_law_rag.providers.chat import (
        ProviderRequestError,
        ProviderResponseCode,
        ProviderResponseError,
    )

    budget = RetrievalBudget(tmp_path / "budget")
    budget.begin("q1", "ADAPTIVE")
    budget.reserve("decision", [])
    budget.finish(1, error=ProviderResponseError(
        "not JSON", code=ProviderResponseCode.INVALID_JSON,
    ))
    assert budget.stop_reason is None
    for index in range(3):
        budget.reserve("planner", [])
        budget.finish(index + 2, error=ProviderRequestError("transport failure"))
    with pytest.raises(DiagnosticStop, match="TRANSPORT_STREAK"):
        budget.reserve("planner", [])


def test_invalid_provider_envelope_is_fatal(tmp_path):
    from edu_law_rag.providers.chat import ProviderResponseError

    budget = RetrievalBudget(tmp_path / "budget")
    budget.begin("q1", "ADAPTIVE")
    budget.reserve("decision", [])
    budget.finish(1, error=ProviderResponseError("invalid wire envelope"))
    with pytest.raises(DiagnosticStop, match="RESPONSE_CONTRACT_DRIFT"):
        budget.reserve("planner", [])
