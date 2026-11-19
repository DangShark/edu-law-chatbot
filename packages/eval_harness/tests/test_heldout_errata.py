"""Gold-only errata for a locked held-out bank (test-v2 errata-01, 19/11/2026); synthetic cases."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from capability_fixture import write_run
from edu_law_eval.capability.cli import main
from edu_law_eval.capability.dataset import BenchmarkIntegrityError, load_committed_benchmark
from edu_law_eval.capability.pipeline import score_runs, write_outputs
from edu_law_eval.capability.run_contract import load_run
from test_capability_heldout import RecordingJudge, records, scorer, shared, write_bank

__all__ = ["shared"]  # the module-scoped fixture, re-exported for pytest


def errata_ops() -> list[dict[str, Any]]:
    return [
        {"caseId": "test-003", "op": "set", "path": ["referenceAnswer"],
         "old": "Đáp án mẫu test-003.", "new": "Đáp án mẫu đã sửa.", "reason": "r"},
        *({"caseId": cid, "op": "set", "path": ["requiredClaims", {"claimId": "claim-1"}, "text"],
           "old": "ý-đích", "new": "ý-đích-đã-sửa", "reason": "r"}
          for cid in ("test-004", "test-005")),
        {"caseId": "test-001", "op": "append", "path": ["nearestProvisions"],
         "new": "node:vnu_qd_5115_2014:attached_regulation:article_19", "reason": "r"},
    ]


def write_errata(directory: Path, dataset: Path, **override: Any) -> Path:
    body = {"schemaVersion": "test-v2-errata/1.0", "erratumId": "errata-01",
            "appliesTo": {"sha256": hashlib.sha256(dataset.read_bytes()).hexdigest()},
            "changedCases": ["test-001", "test-003", "test-004", "test-005"],
            "questionChanged": [], "operations": errata_ops(), **override}
    path = directory / "errata-01.json"
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return path


def test_errata_change_the_gold_but_keep_the_locked_key(tmp_path: Path) -> None:
    dataset, commitment = write_bank(tmp_path)
    locked = load_committed_benchmark(dataset, commitment)
    errata = write_errata(tmp_path, dataset)
    bench = load_committed_benchmark(dataset, commitment, errata)
    assert bench.sha256 == locked.sha256  # runs made on the locked questions stay valid
    assert bench.errata is not None and bench.errata.erratumId == "errata-01"
    assert bench.errata.sha256 == hashlib.sha256(errata.read_bytes()).hexdigest()
    cases = bench.by_id()
    assert cases["test-003"].reference_answer == "Đáp án mẫu đã sửa."
    assert [c.text for c in cases["test-004"].required_claims] == ["ý-đích-đã-sửa"]
    assert cases["test-001"].nearest_node_ids[-1].endswith("article_19")
    assert [c.question for c in bench.cases] == [c.question for c in locked.cases]
    locked_file = json.loads(dataset.read_text(encoding="utf-8"))
    assert locked_file[2]["referenceAnswer"] == "Đáp án mẫu test-003."


@pytest.mark.parametrize(("override", "message"), [
    ({"appliesTo": {"sha256": "0" * 64}}, "another bank"),
    ({"questionChanged": ["test-003"]}, "may not change a question"),
    ({"changedCases": ["test-003"]}, "changedCases"),
    ({"operations": [{"caseId": "test-003", "op": "set", "path": ["referenceAnswer"],
                      "old": "giá trị cũ khác", "new": "x", "reason": "r"}],
      "changedCases": ["test-003"]}, "not the recorded old value"),
    ({"operations": [{"caseId": "test-003", "op": "set", "path": ["question"],
                      "old": "Câu hỏi test-003?", "new": "x", "reason": "r"}],
      "changedCases": ["test-003"]}, "may not change 'question'"),
    ({"operations": [{"caseId": "test-003", "op": "set", "path": ["axes", "reach"],
                      "old": "LEXICAL", "new": "HIDDEN", "reason": "r"}],
      "changedCases": ["test-003"]}, "may not change 'axes'"),
    ({"operations": [{"caseId": "test-004", "op": "set",
                      "path": ["requiredClaims", {"claimId": "claim-9"}, "text"],
                      "old": "x", "new": "y", "reason": "r"}],
      "changedCases": ["test-004"]}, "matches 0 items"),
])
def test_errata_that_do_not_apply_cleanly_are_refused(tmp_path: Path, override: dict[str, Any],
                                                       message: str) -> None:
    dataset, commitment = write_bank(tmp_path)
    with pytest.raises(BenchmarkIntegrityError, match=message):
        load_committed_benchmark(dataset, commitment, write_errata(tmp_path, dataset, **override))


def test_corrected_gold_must_still_hold_every_invariant(tmp_path: Path) -> None:
    dataset, commitment = write_bank(tmp_path)
    ops = [{"caseId": "test-003", "op": "set",
            "path": ["requiredClaims", {"claimId": "claim-1"}, "tier"],
            "old": "REQUIRED", "new": "OPTIONAL", "reason": "r"}]
    errata = write_errata(tmp_path, dataset, operations=ops, changedCases=["test-003"])
    with pytest.raises(BenchmarkIntegrityError, match="no REQUIRED claim"):
        load_committed_benchmark(dataset, commitment, errata)


def test_a_locked_run_scores_against_the_corrected_gold(tmp_path: Path, shared: Any) -> None:
    dataset, commitment = write_bank(tmp_path)
    locked = load_committed_benchmark(dataset, commitment)
    run_dir = write_run(tmp_path / "a", locked, "ADAPTIVE", records())
    bench = load_committed_benchmark(dataset, commitment, write_errata(tmp_path, dataset))
    runs = [load_run(run_dir, bench)]
    judge = RecordingJudge()
    result = score_runs(bench, runs, scorer(bench, judge, shared))
    rows = {r["caseId"]: r for r in result.rows}
    # The answer still says "ý-đích", which no longer contains the corrected claim.
    assert rows["test-004"]["conclusion"] == 0
    assert any("ý-đích-đã-sửa" in json.dumps(body, ensure_ascii=False) for _, body in judge.calls)
    write_outputs(tmp_path / "out", bench, runs, result, judge_manifest={"provider": "FAKE"},
                  tree_sha256="t", judge_calls=len(judge.calls))
    meta = json.loads((tmp_path / "out/report.json").read_text(encoding="utf-8"))["meta"]
    assert meta["datasetSha256"] == locked.sha256
    assert meta["errata"]["erratumId"] == "errata-01"
    assert meta["errata"]["changedCases"] == ["test-001", "test-003", "test-004", "test-005"]


def test_cli_validates_a_locked_run_with_errata(tmp_path: Path, capsys: Any) -> None:
    dataset, commitment = write_bank(tmp_path)
    bench = load_committed_benchmark(dataset, commitment)
    run = write_run(tmp_path / "a", bench, "ADAPTIVE", records())
    assert main(["validate", "--dataset", str(dataset), "--commitment", str(commitment),
                 "--errata", str(write_errata(tmp_path, dataset)), "--run", str(run)]) == 0
    assert '"ADAPTIVE"' in capsys.readouterr().out


def lock_r2(tmp_path: Path, *, compatible: bool) -> tuple[Path, Path, Path, Any]:
    """r1 bank + a run made on it; r2 = r1 with errata applied, committed with or without r1 as
    a question-compatible lock (LOCK-R2, 19/11/2026)."""
    from edu_law_eval.capability.errata import apply_errata, load_errata

    r1_dataset, r1_commitment = write_bank(tmp_path / "r1")
    r1 = load_committed_benchmark(r1_dataset, r1_commitment)
    run = write_run(tmp_path / "run", r1, "ADAPTIVE", records())
    errata, _ = load_errata(write_errata(tmp_path, r1_dataset))
    corrected = apply_errata(json.loads(r1_dataset.read_text(encoding="utf-8")), errata,
                             locked_sha256=r1.sha256)
    earlier = {"lockVersion": "r1", "datasetSha256": r1.sha256, "via": "errata-01"}
    extra = {"questionCompatibleDatasets": [earlier]} if compatible else {}
    r2_dataset, r2_commitment = write_bank(tmp_path / "r2", corrected, **extra)
    return r2_dataset, r2_commitment, run, r1


def test_a_new_lock_scores_runs_made_on_an_earlier_lock_with_the_same_questions(
        tmp_path: Path, shared: Any) -> None:
    dataset, commitment, run_dir, r1 = lock_r2(tmp_path, compatible=True)
    r2 = load_committed_benchmark(dataset, commitment)
    assert r2.sha256 != r1.sha256 and r2.question_compatible_sha256 == (r1.sha256,)
    assert r2.errata is None
    runs = [load_run(run_dir, r2)]
    judge = RecordingJudge()
    result = score_runs(r2, runs, scorer(r2, judge, shared))
    assert {r["caseId"]: r for r in result.rows}["test-004"]["conclusion"] == 0  # r2 gold
    write_outputs(tmp_path / "out", r2, runs, result, judge_manifest={"provider": "FAKE"},
                  tree_sha256="t", judge_calls=len(judge.calls))
    meta = json.loads((tmp_path / "out/report.json").read_text(encoding="utf-8"))["meta"]
    assert meta["datasetSha256"] == r2.sha256
    assert meta["questionCompatibleDatasetSha256"] == [r1.sha256]


def test_runs_and_subsets_from_an_undeclared_lock_are_refused(tmp_path: Path) -> None:
    from edu_law_eval.capability.run_contract import RunContractError
    from edu_law_eval.capability.subset import (
        SubsetError,
        load_subset,
        select_subset,
        write_subset,
    )

    dataset, commitment, run_dir, r1 = lock_r2(tmp_path, compatible=False)
    r2 = load_committed_benchmark(dataset, commitment)
    with pytest.raises(RunContractError, match="another dataset"):
        load_run(run_dir, r2)
    subset_file = tmp_path / "subset.json"
    write_subset(subset_file, select_subset(r1, 2, trials=10))
    with pytest.raises(SubsetError, match="another bank"):
        load_subset(subset_file, r2)
    declared = load_committed_benchmark(*lock_r2(tmp_path / "ok", compatible=True)[:2])
    assert len(load_subset(subset_file, declared).cases) == 2


def test_an_erratum_on_the_new_lock_still_scores_runs_from_the_earlier_lock(
        tmp_path: Path) -> None:
    dataset, commitment, run_dir, r1 = lock_r2(tmp_path, compatible=True)
    with pytest.raises(BenchmarkIntegrityError, match="another bank"):
        load_committed_benchmark(dataset, commitment, tmp_path / "errata-01.json")  # made for r1
    ops = [{"caseId": "test-003", "op": "set", "path": ["referenceAnswer"],
            "old": "Đáp án mẫu đã sửa.", "new": "Đáp án mẫu sửa lần hai.", "reason": "r"}]
    (tmp_path / "e02").mkdir()
    r2_errata = write_errata(tmp_path / "e02", dataset, operations=ops, changedCases=["test-003"])
    bench = load_committed_benchmark(dataset, commitment, r2_errata)
    assert bench.errata is not None and bench.question_compatible_sha256 == (r1.sha256,)
    assert bench.by_id()["test-003"].reference_answer == "Đáp án mẫu sửa lần hai."
    assert len(load_run(run_dir, bench).records) == 5
