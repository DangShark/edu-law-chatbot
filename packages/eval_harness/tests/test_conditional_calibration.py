"""Two-batch development confirmation never spends the second batch on a failed gate."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval import judge_calibration_run as module


def test_pair_cli_exposes_explicit_confirmation_and_never_selects_legacy():
    from edu_law_eval.cli import _parser

    args = _parser().parse_args([
        "judge-calibration-confirm", "--development-dir", "dev", "--confirmation-dir", "fresh",
        "--output-dir", "tmp/pair", "--allow-delegated-ai", "--confirm-live-api",
    ])
    assert args.confirm_live_api and args.allow_delegated_ai
    assert args.development_dir == Path("dev")
    assert args.confirmation_dir == Path("fresh")
    assert not hasattr(args, "instruction_profile")


@pytest.mark.parametrize("first_gate", ["PASS", "FAIL", "INCOMPLETE"])
def test_confirmation_batch_only_runs_after_first_pass(tmp_path, monkeypatch, first_gate):
    calls = []

    def frozen(**kwargs):
        prefix = "dev" if kwargs["frozen_dir"].name == "dev" else "fresh"
        return SimpleNamespace(reviews=[SimpleNamespace(family_id=f"{prefix}-{i}")
                                        for i in range(8)])

    def run(**kwargs):
        calls.append(kwargs["frozen_dir"].name)
        return {"gate": first_gate if len(calls) == 1 else "PASS", "providerCalls": 32}

    monkeypatch.setattr(module, "validate_frozen_calibration", frozen)
    monkeypatch.setattr(module, "_hash", lambda path: "initial-freeze")
    monkeypatch.setattr(module, "run_frozen_judge_calibration", run)
    report = module.run_conditional_judge_calibration(
        repository_root=tmp_path, development_dir=Path("dev"), confirmation_dir=Path("fresh"),
        output_dir=tmp_path / "tmp/pair", provider=None, sources=None,
        confirm_live_api=True, allow_delegated_ai=True,
    )
    assert calls == (["dev", "fresh"] if first_gate == "PASS" else ["dev"])
    assert report["totalProviderCalls"] == (64 if first_gate == "PASS" else 32)
    assert report["confirmationStatus"] == ("COMPLETE" if first_gate == "PASS"
                                              else "SKIPPED_BY_DEVELOPMENT_GATE")


def test_pair_cannot_confirm_on_reused_families(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "validate_frozen_calibration", lambda **kwargs: SimpleNamespace(
        reviews=[SimpleNamespace(family_id="same")]))
    monkeypatch.setattr(module, "_hash", lambda path: "initial-freeze")
    with pytest.raises(ValueError, match="famil|overlap"):
        module.run_conditional_judge_calibration(
            repository_root=tmp_path, development_dir=Path("dev"), confirmation_dir=Path("fresh"),
            output_dir=tmp_path / "tmp/pair", provider=None, sources=None,
            confirm_live_api=True,
        )
    assert not (tmp_path / "tmp/pair").exists()


def test_pair_rejects_coherent_confirmation_refreeze_after_development(tmp_path, monkeypatch):
    calls = []
    replaced = False

    def frozen(**kwargs):
        return SimpleNamespace(reviews=[SimpleNamespace(family_id=kwargs["frozen_dir"].name)])

    def digest(path):
        return "replacement" if replaced and path.parent.name == "fresh" else "initial"

    def run(**kwargs):
        nonlocal replaced
        calls.append(kwargs["frozen_dir"].name)
        replaced = True
        return {"gate": "PASS", "providerCalls": 32}

    monkeypatch.setattr(module, "validate_frozen_calibration", frozen)
    monkeypatch.setattr(module, "_hash", digest)
    monkeypatch.setattr(module, "run_frozen_judge_calibration", run)
    with pytest.raises(ValueError, match="snapshot|freeze.*changed"):
        module.run_conditional_judge_calibration(
            repository_root=tmp_path, development_dir=Path("dev"), confirmation_dir=Path("fresh"),
            output_dir=tmp_path / "tmp/pair", provider=None, sources=None, confirm_live_api=True,
        )
    assert calls == ["dev"]
