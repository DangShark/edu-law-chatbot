"""Offline stage ordering and authority guards; provider constructors never run."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import branch_ablation_pipeline as pipeline
from edu_law_eval import branch_ablation_runner as runner


@pytest.mark.parametrize("drift", [None, "missing", "escape", "freeze", "content"])
def test_generation_and_judge_seals_require_exact_safe_inventory(tmp_path, drift):
    path = tmp_path / "report.json"
    path.write_text("{}", encoding="utf-8")
    seal = {"freezeSha256": "fixed", "artifactHashes": {"report.json": runner._digest(path)}}
    if drift == "missing":
        seal["artifactHashes"].clear()
    elif drift == "escape":
        seal["artifactHashes"]["../outside.json"] = "unsafe"
    elif drift == "freeze":
        seal["freezeSha256"] = "different"
    elif drift == "content":
        path.write_text("changed", encoding="utf-8")
    (tmp_path / "settled.json").write_text(json.dumps(seal), encoding="utf-8")
    if drift:
        with pytest.raises(ValueError):
            runner.validate_seal(tmp_path, {"report.json"}, "fixed")
    else:
        runner.validate_seal(tmp_path, {"report.json"}, "fixed")


def forbidden(*args, **kwargs):
    pytest.fail("A client or private environment loader crossed an offline guard")


@pytest.mark.parametrize("batch", ["SMOKE", "DEVELOPMENT", "UNKNOWN"])
def test_measurement_requires_live_optin_before_protocol_or_client_construction(
    tmp_path, monkeypatch, batch,
):
    monkeypatch.setattr(runner, "validate_branch_protocol", forbidden)
    monkeypatch.setattr(runner, "run_native_baseline_comparison", forbidden)
    with pytest.raises(ValueError):
        asyncio.run(runner.run_branch_measurement(
            tmp_path, {}, batch=batch, confirm_live_api=False,
        ))


def test_unknown_batch_rejected_before_protocol_or_client_even_with_optin(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "validate_branch_protocol", forbidden)
    monkeypatch.setattr(runner, "run_native_baseline_comparison", forbidden)
    with pytest.raises(ValueError):
        asyncio.run(runner.run_branch_measurement(
            tmp_path, {}, batch="UNKNOWN", confirm_live_api=True,
        ))


@pytest.mark.parametrize("batch", ["SMOKE", "DEVELOPMENT"])
@pytest.mark.parametrize("occupied", ["output", "reservation"])
def test_existing_output_or_reservation_is_not_permission_to_resume(
    tmp_path, monkeypatch, batch, occupied,
):
    monkeypatch.setattr(runner, "validate_branch_protocol", lambda root: {})
    monkeypatch.setattr(runner, "run_native_baseline_comparison", forbidden)
    monkeypatch.setattr(runner, "validate_branch_run", forbidden)
    if occupied == "output":
        (tmp_path / runner.BATCH_DIRS[batch]).mkdir(parents=True)
    else:
        path = tmp_path / runner.PROTOCOL_DIR / f"{batch.lower()}-reservation.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        asyncio.run(runner.run_branch_measurement(
            tmp_path, {}, batch=batch, confirm_live_api=True,
        ))


@pytest.mark.parametrize("gate", ["FAIL", "INCOMPLETE"])
def test_development_cannot_open_after_unsuccessful_smoke(tmp_path, monkeypatch, gate):
    monkeypatch.setattr(runner, "validate_branch_protocol", lambda root: {})
    seen = []

    def validate_run(root, batch):
        seen.append(batch)
        return {"gate": gate}

    monkeypatch.setattr(runner, "validate_branch_run", validate_run)
    monkeypatch.setattr(runner, "run_native_baseline_comparison", forbidden)
    with pytest.raises(ValueError, match="smoke"):
        asyncio.run(runner.run_branch_measurement(
            tmp_path, {}, batch="DEVELOPMENT", confirm_live_api=True,
        ))
    assert seen == ["SMOKE"]
    assert not (tmp_path / runner.BATCH_DIRS["DEVELOPMENT"]).exists()
    assert not (tmp_path / runner.PROTOCOL_DIR / "development-reservation.json").exists()


def test_saved_judge_requires_optin_before_artifact_read_or_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "validate_branch_run", forbidden)
    monkeypatch.setattr(runner, "DeepSeekOpenAIChatClient", forbidden)
    with pytest.raises(ValueError):
        runner.judge_branch_answers(tmp_path, {}, confirm_live_api=False)


def test_saved_judge_does_not_run_when_development_gate_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "validate_branch_run", lambda root, batch: {"gate": "FAIL"})
    monkeypatch.setattr(runner, "DeepSeekOpenAIChatClient", forbidden)
    with pytest.raises(ValueError, match="Development"):
        runner.judge_branch_answers(tmp_path, {}, confirm_live_api=True)


def test_milestone_requires_optin_before_private_environment_or_stage(tmp_path, monkeypatch):
    for name in ("validate_branch_protocol", "load_dotenv", "validate_common_profile",
                 "run_branch_measurement", "judge_branch_answers", "write_branch_report"):
        monkeypatch.setattr(pipeline, name, forbidden)
    with pytest.raises(ValueError):
        asyncio.run(pipeline.run_milestone(tmp_path, confirm_live_api=False))


def test_protocol_drift_stops_before_loading_any_private_configuration(tmp_path, monkeypatch):
    def drift(root):
        raise ValueError("INPUT_DRIFT")

    monkeypatch.setattr(pipeline, "validate_branch_protocol", drift)
    for name in ("load_dotenv", "validate_common_profile", "run_branch_measurement",
                 "judge_branch_answers", "write_branch_report"):
        monkeypatch.setattr(pipeline, name, forbidden)
    with pytest.raises(ValueError, match="INPUT_DRIFT"):
        asyncio.run(pipeline.run_milestone(tmp_path, confirm_live_api=True))


@pytest.mark.parametrize("smoke_gate,development_gate,expected", [
    ("FAIL", "PASS_DIAGNOSTIC_ONLY", ["validate", "private-config-stub", "profile", "SMOKE",
                                      "report"]),
    ("PASS_DIAGNOSTIC_ONLY", "FAIL", ["validate", "private-config-stub", "profile", "SMOKE",
                                      "DEVELOPMENT", "report"]),
    ("PASS_DIAGNOSTIC_ONLY", "PASS_DIAGNOSTIC_ONLY",
     ["validate", "private-config-stub", "profile", "SMOKE", "DEVELOPMENT", "JUDGE", "report"]),
])
def test_milestone_executes_only_authorized_settled_stage_chain(
    tmp_path, monkeypatch, smoke_gate, development_gate, expected,
):
    calls = []
    monkeypatch.setattr(pipeline, "os", SimpleNamespace(environ={"SYNTHETIC": "offline"}))
    monkeypatch.setattr(pipeline, "validate_branch_protocol",
                        lambda root: calls.append("validate"))
    # Stub the loader itself; never inspect or create the workspace's real .env.
    monkeypatch.setattr(pipeline, "load_dotenv",
                        lambda *args, **kwargs: calls.append("private-config-stub"))
    monkeypatch.setattr(pipeline, "validate_common_profile",
                        lambda environment: calls.append("profile"))

    async def measurement(root, environment, *, batch, confirm_live_api):
        assert root == tmp_path
        assert confirm_live_api is True
        calls.append(batch)
        return {"gate": smoke_gate if batch == "SMOKE" else development_gate}

    def judge(root, environment, *, confirm_live_api):
        assert root == tmp_path and confirm_live_api is True
        calls.append("JUDGE")
        return {"gate": "COMPLETE_PROVISIONAL"}

    def report(root):
        assert root == tmp_path
        calls.append("report")
        return {"measurementStatus": "SYNTHETIC_REPORT"}

    monkeypatch.setattr(pipeline, "run_branch_measurement", measurement)
    monkeypatch.setattr(pipeline, "judge_branch_answers", judge)
    monkeypatch.setattr(pipeline, "write_branch_report", report)
    result = asyncio.run(pipeline.run_milestone(tmp_path, confirm_live_api=True))
    assert calls == expected
    assert result == {"measurementStatus": "SYNTHETIC_REPORT"}
