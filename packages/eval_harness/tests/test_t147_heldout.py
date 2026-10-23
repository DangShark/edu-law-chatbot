from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_eval import t147_heldout as t147


def metrics(r: float, m: float, f: float) -> dict[str, float]:
    return {"recallAt5": r, "mrrAt5": m, "finalContextRecall": f}


def facts(strict: float, direct: float, behavior: int) -> dict[str, float]:
    return {"strict": strict, "directStrict": direct, "behaviorMatched": behavior}


def test_heldout_cases_need_the_explicit_one_shot_confirmation() -> None:
    root = Path(__file__).resolve().parents[3]
    with pytest.raises(ValueError, match="confirmation"):
        t147.heldout_cases(root, confirmed=False, grounded_only=True)
    grounded = t147.heldout_cases(root, confirmed=True, grounded_only=True)
    every = t147.heldout_cases(root, confirmed=True, grounded_only=False)
    # T147 ran on 143/159; ADR-0108 (T153D) added 30 grounded held-out cases (pilot-516…560).
    assert (len(grounded), len(every)) == (173, 189)


def test_gate_requires_every_pre_registered_criterion() -> None:
    retrieval = {"candidate": metrics(.95, .91, .985), "baseline": metrics(.94, .90, .99)}
    answers = {"candidate": facts(.84, .92, 3), "baseline": facts(.80, .92, 3)}
    assert t147.gate(retrieval, answers)["decision"] == "PASS"
    assert t147.gate(retrieval, {**answers, "candidate": facts(.80, .92, 3)})["A1"] is False
    assert t147.gate(retrieval, {**answers, "candidate": facts(.84, .90, 3)})["A2"] is False
    assert t147.gate(retrieval, {**answers, "candidate": facts(.84, .92, 2)})["A3"] is False
    worse = {**retrieval, "candidate": metrics(.95, .91, .98)}  # FCR 0.01 below: beyond 0.006
    assert t147.gate(worse, answers)["R1"] is False


def test_paired_bootstrap_is_deterministic_and_centered() -> None:
    result = t147.paired_bootstrap([0, 0, 1, 1], [1, 1, 1, 1], rounds=2000)
    assert result == t147.paired_bootstrap([0, 0, 1, 1], [1, 1, 1, 1], rounds=2000)
    assert result["mean"] == .5 and result["low"] <= .5 <= result["high"]


def test_freeze_refuses_drift_from_the_dev_freeze_and_a_second_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "tmp").mkdir()
    source = tmp_path / "config.yaml"
    source.write_text("a", encoding="utf-8")
    dev = tmp_path / "tmp" / "dev-freeze.json"
    dev.write_text(json.dumps({"hashes": {"config.yaml": t147._sha(source)}}), encoding="utf-8")
    monkeypatch.setattr(t147, "FROZEN", (Path("config.yaml"),))
    monkeypatch.setattr(t147, "DEV_FREEZE", Path("tmp/dev-freeze.json"))
    monkeypatch.setattr(t147, "verify_dataset_revision", lambda root, dev: {"dataset": "same"})
    output = tmp_path / "tmp" / "heldout"
    t147.freeze(tmp_path, output)
    with pytest.raises(ValueError, match="once"):
        t147.freeze(tmp_path, output)
    source.write_text("b", encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        t147.freeze(tmp_path, tmp_path / "tmp" / "other")


def test_dataset_is_accepted_only_through_the_recorded_revision(tmp_path: Path) -> None:
    def write(relative: Path, text: str) -> str:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return t147._sha(path)

    previous = write(t147.PREVIOUS_DATASET, "old gold")
    current = write(t147.DATASET, "new gold")
    write(t147.LOCK, json.dumps({"sourceSha256": current}))
    write(t147.SPLIT, json.dumps({"sourceSha256": current, "sourceRevision": {
        "task": "T146", "previousSourceSha256": previous}}))
    dev = {t147.DATASET.as_posix(): previous}
    assert t147.verify_dataset_revision(tmp_path, dev)["revision"] == "T146"
    write(t147.LOCK, json.dumps({"sourceSha256": "other"}))
    with pytest.raises(ValueError, match="recorded revision"):
        t147.verify_dataset_revision(tmp_path, dev)
