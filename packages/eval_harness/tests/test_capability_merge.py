"""F41: a system run in two disjoint parts joins into one run over the whole bank."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from capability_fixture import write_run
from edu_law_eval.capability.cli import main
from edu_law_eval.capability.dataset import load_committed_benchmark
from edu_law_eval.capability.merge import merge_runs
from edu_law_eval.capability.run_contract import RunContractError, load_run
from test_capability_heldout import write_bank


def part(tmp_path: Path, bench, ids: set[str], name: str, **manifest) -> Path:
    piece = dataclasses.replace(bench, cases=tuple(c for c in bench.cases if c.case_id in ids))
    answers = {c.case_id: {"responseType": "ANSWER", "answerText": f"đáp {c.case_id}"}
               for c in piece.cases}
    run = write_run(tmp_path / name, piece, "RAPTOR", answers)
    if manifest:
        path = run / "run-manifest.json"
        path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), **manifest}),
                        encoding="utf-8")
    return run


@pytest.fixture()
def bench(tmp_path: Path):
    return load_committed_benchmark(*write_bank(tmp_path / "bank"))


def test_two_disjoint_parts_become_one_valid_run(bench, tmp_path: Path) -> None:
    ids = [c.case_id for c in bench.cases]
    first = part(tmp_path, bench, set(ids[:2]), "a", runId="raptor-a",
                 recoveredCases=[ids[0]], recoveryNote="citation ids from answer text")
    second = part(tmp_path, bench, set(ids[2:]), "b", runId="raptor-b",
                  retriedCases=[ids[3]], codeRevision="other")
    receipt = merge_runs([first, second], bench, tmp_path / "merged")
    assert receipt["records"] == len(ids) and receipt["parts"] == ["raptor-a", "raptor-b"]
    run = load_run(tmp_path / "merged", bench)
    assert [r.case_id for r in run.records] == ids  # bank order
    manifest = run.manifest
    assert manifest.recovered_cases == (ids[0],) and manifest.retried_cases == (ids[3],)
    assert manifest.code_revision == "test + other"
    assert manifest.recovery_note == "citation ids from answer text"
    original = (first / "records.jsonl").read_text(encoding="utf-8").splitlines()[0]
    merged = (tmp_path / "merged/records.jsonl").read_text(encoding="utf-8").splitlines()
    assert merged[0] == original
    with pytest.raises(RunContractError, match="never overwritten"):
        merge_runs([first, second], bench, tmp_path / "merged")


def test_parts_must_be_one_system_and_cover_the_bank_once(bench, tmp_path: Path) -> None:
    ids = [c.case_id for c in bench.cases]
    first = part(tmp_path, bench, set(ids[:3]), "a")
    overlap = part(tmp_path, bench, set(ids[2:]), "b")
    with pytest.raises(RunContractError, match="more than one part"):
        merge_runs([first, overlap], bench, tmp_path / "m1")
    short = part(tmp_path, bench, {ids[3]}, "c")
    with pytest.raises(RunContractError, match="do not cover"):
        merge_runs([first, short], bench, tmp_path / "m2")
    other_config = part(tmp_path, bench, set(ids[3:]), "d", configSha256="1" * 64)
    with pytest.raises(RunContractError, match="config_sha256 differs"):
        merge_runs([first, other_config], bench, tmp_path / "m3")
    accepted = merge_runs([first, other_config], bench, tmp_path / "m5",
                          accept_config_difference="only export code differs")
    note = load_run(tmp_path / "m5", bench).manifest.merge_note
    assert accepted["records"] == len(ids) and note is not None
    assert note.startswith("only export code differs") and "=111111111111" in note
    with pytest.raises(RunContractError, match="needs a reason"):
        merge_runs([first, other_config], bench, tmp_path / "m6", accept_config_difference=" ")
    other_system = part(tmp_path, bench, set(ids[3:]), "e", system="LIGHTRAG")
    with pytest.raises(RunContractError, match="system differs"):
        merge_runs([first, other_system], bench, tmp_path / "m4")
    assert not (tmp_path / "m1").exists() and not (tmp_path / "m4").exists()


def test_cli_merge_runs(bench, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dataset, commitment = tmp_path / "bank/test-bank.json", tmp_path / "bank/test-commitment.json"
    ids = [c.case_id for c in bench.cases]
    first = part(tmp_path, bench, set(ids[:1]), "a")
    second = part(tmp_path, bench, set(ids[1:]), "b")
    assert main(["merge-runs", "--dataset", str(dataset), "--commitment", str(commitment),
                 "--run", str(first), "--run", str(second), "--output", str(tmp_path / "m")]) == 0
    assert json.loads(capsys.readouterr().out)["records"] == len(ids)
