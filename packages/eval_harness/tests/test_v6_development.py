import asyncio
import hashlib
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import v6_development
from edu_law_eval.baseline_comparison import _digest
from edu_law_eval.diagnostic_protocol import METHODS


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(v6_development, "validate_v6_sources", lambda root: {})
    protocol = tmp_path / v6_development.PROTOCOL_DIR
    protocol.mkdir(parents=True)
    source = tmp_path / "runtime.py"
    source.write_text("unchanged", encoding="utf8")
    inputs = {str(source): _digest(source)}
    smoke_report = tmp_path / v6_development.SMOKE_DIR / "report.json"
    smoke_report.parent.mkdir(parents=True)
    smoke_report.write_text('{"gate":"PASS_DIAGNOSTIC_ONLY"}', encoding="utf8")
    inputs[str(smoke_report)] = _digest(smoke_report)
    for name in v6_development.HARNESS_FILES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("authored harness", encoding="utf8")
    monkeypatch.setattr(v6_development, "validate_v6_receipt", lambda root: {
        "inputHashes": dict(inputs), "physicalCalls": 54,
        "baselineRoot": str(tmp_path / "baselines"), "gate": "PASS_DIAGNOSTIC_ONLY",
    })

    def scan(root, existing):
        scanned = dict(existing)
        scanned.update({str(path): _digest(path) for path in
                        (root / "packages").rglob("*.py")})
        return scanned

    monkeypatch.setattr(v6_development, "_authored_inputs", scan)
    return tmp_path, source


def test_execution_overlay_keeps_smoke_snapshot_and_caps_separate(workspace):
    root, _ = workspace
    frozen = v6_development.freeze_v6_development(root)
    assert frozen["generationMaxCalls"] == 6400
    assert frozen["generationJudgeCalls"] == 0
    assert frozen["judgeMaxCalls"] == 720
    assert frozen["fixedEvidenceStatus"] == "REQUIRES_SEPARATE_SOURCE_FREEZE"
    assert frozen["priorPhysicalCalls"] == 0
    assert frozen["smokePhysicalCalls"] == 54
    assert frozen["liveStatus"] == "NOT_RUN"
    assert v6_development.validate_v6_development(root) == frozen


def test_overlay_freeze_cannot_be_replaced(workspace):
    root, _ = workspace
    v6_development.freeze_v6_development(root)
    with pytest.raises(ValueError, match="exists"):
        v6_development.freeze_v6_development(root)


@pytest.mark.parametrize("drift", ["runtime", "harness", "new_runtime", "cap", "prior", "profile"])
def test_overlay_rejects_changed_or_new_authored_inputs_and_budget_drift(workspace, drift):
    root, source = workspace
    v6_development.freeze_v6_development(root)
    if drift == "runtime":
        source.write_text("modified", encoding="utf8")
    elif drift == "harness":
        (root / v6_development.HARNESS_FILES[0]).write_text("modified", encoding="utf8")
    elif drift == "new_runtime":
        (root / "packages/unfrozen.py").write_text("new logic", encoding="utf8")
    else:
        path = root / v6_development.EXECUTION_FILE
        overlay = json.loads(path.read_text(encoding="utf8"))
        key, value = {"cap": ("generationMaxCalls", 6401),
                      "prior": ("priorPhysicalCalls", 1),
                      "profile": ("profile", "v5")}[drift]
        overlay[key] = value
        path.write_text(json.dumps(overlay), encoding="utf8")
    with pytest.raises(ValueError):
        v6_development.validate_v6_development(root)


def test_unrecognized_new_runtime_rejected_before_freeze(workspace):
    root, _ = workspace
    (root / "packages/injected.py").write_text("new runtime", encoding="utf8")
    with pytest.raises(ValueError, match="unfrozen"):
        v6_development.freeze_v6_development(root)
    assert not (root / v6_development.EXECUTION_FILE).exists()


def test_live_opt_in_checked_before_reading_configuration_or_receipts(tmp_path):
    with pytest.raises(ValueError, match="live"):
        asyncio.run(v6_development.run_v6_development(
            repository_root=tmp_path, output_dir=tmp_path, environment={},
            confirm_live_api=False,
        ))


def test_source_dependency_checked_before_freeze_or_transport(workspace, monkeypatch):
    root, _ = workspace

    def incomplete(root):
        raise ValueError("Fixed source review incomplete")

    monkeypatch.setattr(v6_development, "validate_v6_sources", incomplete)
    with pytest.raises(ValueError, match="source review"):
        v6_development.freeze_v6_development(root)
    assert not (root / v6_development.EXECUTION_FILE).exists()


def test_model_alias_drift_stops_future_physical_calls(tmp_path):
    from edu_law_eval.diagnostic_budget import DiagnosticStop

    budget = v6_development.V6Budget(tmp_path / "budget", "DEVELOPMENT")
    budget.begin("case", "ADAPTIVE")
    call = budget.reserve("deep", [])
    budget.finish(call, response='{}', wire={"model": "unexpected"})
    with pytest.raises(DiagnosticStop, match="MODEL_DRIFT"):
        budget.reserve("deep", [])
    assert budget.calls == 1


def test_one_reservation_for_original_protocol_not_per_output(workspace, monkeypatch):
    root, _ = workspace
    v6_development.freeze_v6_development(root)
    captured = []

    async def comparison(**kwargs):
        wrapped = kwargs["hooks"].transform_providers(SimpleNamespace())
        captured.append(wrapped)
        return {"status": "test-provider-boundary"}

    monkeypatch.setattr(v6_development, "run_native_baseline_comparison", comparison)
    monkeypatch.setattr(v6_development, "wrap_diagnostic_providers", lambda p, b: b)
    for index in (1, 2):
        call = v6_development.run_v6_development(
            repository_root=root, output_dir=root / f"tmp/run-{index}",
            environment={}, confirm_live_api=True,
        )
        if index == 1:
            assert asyncio.run(call)["status"] == "test-provider-boundary"
        else:
            with pytest.raises(ValueError, match="reserved"):
                asyncio.run(call)
    assert len(captured) == 1
    assert captured[0].batch == "DEVELOPMENT" and captured[0].cap == 6400
    assert captured[0].prior_calls == 0
    assert not (root / "tmp/run-2").exists()


def test_runtime_drift_at_provider_boundary_stops_before_reservation(workspace, monkeypatch):
    root, source = workspace
    v6_development.freeze_v6_development(root)

    async def comparison(**kwargs):
        source.write_text("changed after preflight", encoding="utf8")
        kwargs["hooks"].transform_providers(SimpleNamespace())
        pytest.fail("Drift must fail before inference")

    monkeypatch.setattr(v6_development, "run_native_baseline_comparison", comparison)
    with pytest.raises(ValueError):
        asyncio.run(v6_development.run_v6_development(
            repository_root=root, output_dir=root / "tmp/run", environment={},
            confirm_live_api=True,
        ))
    assert not (root / v6_development.RESERVATION_FILE).exists()


def test_generation_writer_keeps_all_200_outcomes_and_original_fail(workspace, monkeypatch):
    root, _ = workspace
    frozen = v6_development.freeze_v6_development(root)
    cases = [{"caseId": f"case-{i}", "caseType": "CLARIFICATION", "question": "q"}
             for i in range(50)]

    async def fail_case(*args, **kwargs):
        raise RuntimeError("Local typed runtime failure")

    real_writer = v6_development.write_diagnostic_batch

    async def writer(**kwargs):
        return await real_writer(**kwargs, run_case=fail_case)

    async def comparison(**kwargs):
        kwargs["hooks"].transform_providers(SimpleNamespace())
        return await kwargs["hooks"].writer(
            repository_root=root, output_dir=kwargs["output_dir"],
            suite=SimpleNamespace(methods=METHODS), cases=cases,
            manifest={"inputHashes": frozen["inputHashes"], "methods": list(METHODS)},
        )

    monkeypatch.setattr(v6_development, "write_diagnostic_batch", writer)
    monkeypatch.setattr(v6_development, "run_native_baseline_comparison", comparison)
    monkeypatch.setattr(v6_development, "wrap_diagnostic_providers", lambda p, b: p)
    output = root / "tmp/failed-development"
    report = asyncio.run(v6_development.run_v6_development(
        repository_root=root, output_dir=output, environment={}, confirm_live_api=True,
    ))
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text().splitlines()]
    assert len(rows) == 200 and sum(row["status"] == "NOT_RUN" for row in rows) == 199
    assert sum(row["status"] == "ERROR" for row in rows) == 1
    assert report["gate"] == "FAIL" and report["status"] == "INCOMPLETE"
    assert report["qualityAcceptance"] == "NOT_ESTABLISHED"
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["judgeCalls"] == 0
    assert manifest["executionProfile"] == "v6"
    assert manifest["judgeQualification"] == "PROVISIONAL_UNCALIBRATED"
    execution = root / v6_development.EXECUTION_FILE
    expected = hashlib.sha256(execution.read_bytes()).hexdigest()
    assert manifest["inputHashes"][str(execution)] == expected


def test_settled_error_outputs_keep_pre_post_and_do_not_become_quality_pass(workspace, monkeypatch):
    from edu_law_rag.workflow.contracts import ErrorResponse

    root, _ = workspace
    frozen = v6_development.freeze_v6_development(root)
    cases = [{"caseId": f"case-{i}", "caseType": "CLARIFICATION", "question": "q"}
             for i in range(50)]
    response = ErrorResponse(request_id="r", code="PROVIDER_OUTPUT_ERROR", message="guarded")
    pre = {"draft": {"answer": "raw draft retained"}}

    async def settled_error(*args, **kwargs):
        return {"preVerifier": pre,
                "postVerifier": {"response": response.model_dump(mode="json", by_alias=True)}}

    real_writer = v6_development.write_diagnostic_batch

    async def writer(**kwargs):
        return await real_writer(**kwargs, run_case=settled_error)

    async def comparison(**kwargs):
        kwargs["hooks"].transform_providers(SimpleNamespace())
        return await kwargs["hooks"].writer(
            repository_root=root, output_dir=kwargs["output_dir"],
            suite=SimpleNamespace(methods=METHODS), cases=cases,
            manifest={"inputHashes": frozen["inputHashes"], "methods": list(METHODS)},
        )

    monkeypatch.setattr(v6_development, "write_diagnostic_batch", writer)
    monkeypatch.setattr(v6_development, "run_native_baseline_comparison", comparison)
    monkeypatch.setattr(v6_development, "wrap_diagnostic_providers", lambda p, b: p)
    output = root / "tmp/settled-errors"
    report = asyncio.run(v6_development.run_v6_development(
        repository_root=root, output_dir=output, environment={}, confirm_live_api=True,
    ))
    rows = [json.loads(line) for line in (output / "cases.jsonl").read_text().splitlines()]
    assert len(rows) == 200 and all(row["status"] == "COMPLETE" for row in rows)
    assert all(row["preVerifier"] == pre for row in rows)
    assert all(row["postVerifier"]["response"]["type"] == "ERROR" for row in rows)
    assert [{k: row[k] for k in ("caseId", "method", "entrypoint")} for row in rows] == (
        v6_development.diagnostic_pairs(cases, "DEVELOPMENT")
    )
    assert report["strictTechnicalGate"] == "FAIL"
    assert report["gate"] == "DIAGNOSTIC_ONLY"
    assert report["measurementStatus"] == "COMPLETE_WITH_WORKFLOW_ERRORS"
    assert report["qualityAcceptance"] == "NOT_ESTABLISHED"
