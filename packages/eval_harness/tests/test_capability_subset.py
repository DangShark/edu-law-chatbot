"""F40.1: a deterministic stratified subset of a locked bank (synthetic test-v1 cases only)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from capability_fixture import N_A, N_C3, N_L1, write_run
from edu_law_eval.capability.cli import main
from edu_law_eval.capability.dataset import load_committed_benchmark
from edu_law_eval.capability.pipeline import score_runs, write_outputs
from edu_law_eval.capability.run_contract import RunContractError, load_run
from edu_law_eval.capability.subset import (
    CaseSubset,
    SubsetError,
    load_subset,
    restrict,
    select_subset,
    stratum,
)
from test_capability_heldout import RecordingJudge, case, claim, ev, scorer, shared, write_bank

__all__ = ["shared"]  # pytest fixture re-exported from the held-out tests


def bank_cases() -> list[dict[str, Any]]:
    """20 cases: A0/ABSTAIN 4, A1/READ 6, A2/APPLY 6 (two pairs + 2), A5/COMPUTE 4 (two pairs)."""
    items = []
    for i in range(1, 5):
        items.append(case(f"test-{i:03d}", "A0", "NA", [],
                          [claim("claim-1", "chưa-đủ-căn-cứ", "REQUIRED")], operation="ABSTAIN"))
    for i in range(5, 11):
        items.append(case(f"test-{i:03d}", "A1", "LEXICAL" if i % 2 else "PARAPHRASE",
                          [ev("ev-1", "ANCHOR", N_L1, "REQUIRED")],
                          [claim("claim-1", "ý-chính", "REQUIRED", "ev-1")], operation="READ",
                          freshness="VARIANT" if i % 3 == 0 else "NEW_SOURCE"))
    a2 = [ev("ev-1", "ANCHOR", N_A, "ACCEPTABLE"), ev("ev-2", "TARGET", N_C3, "REQUIRED")]
    a2_claims = [claim("claim-1", "ý-đích", "REQUIRED", "ev-2")]
    for i, pair in zip(range(11, 15), ("pair-01", "pair-01", "pair-02", "pair-02"), strict=True):
        items.append(case(f"test-{i:03d}", "A2", "HIDDEN" if i % 2 else "LEXICAL", a2,
                          a2_claims, pair=pair))
    for i in (15, 16):
        items.append(case(f"test-{i:03d}", "A2", "LEXICAL", a2, a2_claims))
    for i, pair in zip(range(17, 21), ("pair-03", "pair-03", "pair-04", "pair-04"), strict=True):
        items.append(case(f"test-{i:03d}", "A5", "HIDDEN" if i % 2 else "LEXICAL", a2,
                          a2_claims, operation="COMPUTE", pair=pair))
    return items


@pytest.fixture()
def bank(tmp_path: Path) -> tuple[Path, Path]:
    return write_bank(tmp_path / "bank", bank_cases())


def test_subset_keeps_each_stratum_share_and_pairs(bank: tuple[Path, Path]) -> None:
    bench = load_committed_benchmark(*bank)
    subset = select_subset(bench, 10, trials=50)
    assert subset == select_subset(bench, 10, trials=50)  # deterministic
    assert subset.size == len(subset.caseIds) == 10
    assert subset.strata == {"A0/ABSTAIN": 2, "A1/READ": 3, "A2/APPLY": 3, "A5/COMPUTE": 2}
    chosen = restrict(bench, subset, "f" * 64)
    assert Counter(map(stratum, chosen.cases)) == Counter(subset.strata)
    pairs = Counter(c.pair_id for c in chosen.cases if c.pair_id)
    assert all(n == 2 for n in pairs.values())
    assert [c.case_id for c in chosen.cases] == sorted(subset.caseIds)  # bank order


def test_restrict_refuses_other_bank_split_pair_and_unknown_ids(bank: tuple[Path, Path]) -> None:
    bench = load_committed_benchmark(*bank)
    good = select_subset(bench, 10, trials=5)
    with pytest.raises(SubsetError, match="another bank"):
        restrict(bench, good.model_copy(update={"datasetSha256": "0" * 64}), "f" * 64)
    split = good.model_copy(update={"caseIds": ("test-001", "test-017"), "size": 2})
    with pytest.raises(SubsetError, match="splits pairs"):  # test-018 is test-017's partner
        restrict(bench, split, "f" * 64)
    unknown = good.model_copy(update={"caseIds": (*good.caseIds[:-1], "test-999")})
    with pytest.raises(SubsetError, match="unknown"):
        restrict(bench, unknown, "f" * 64)


def test_cli_subset_writes_once_and_scores_only_its_cases(
        bank: tuple[Path, Path], tmp_path: Path, shared: Any,
        capsys: pytest.CaptureFixture[str]) -> None:
    dataset, commitment = bank
    out = tmp_path / "subset.json"
    args = ["subset", "--dataset", str(dataset), "--commitment", str(commitment),
            "--size", "10", "--trials", "20", "--output", str(out)]
    assert main(args) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert sum(receipt["counts"]["stratum"].values()) == 10
    CaseSubset.model_validate_json(out.read_bytes())
    with pytest.raises(SubsetError, match="never redrawn"):
        main(args)

    full = load_committed_benchmark(dataset, commitment)
    chosen = load_subset(out, full)
    answers = {c.case_id: {"responseType": "ANSWER", "answerText": "chưa-đủ-căn-cứ"}
               for c in chosen.cases}
    run = write_run(tmp_path / "run", chosen, "LIGHTRAG", answers)
    assert main(["validate", "--dataset", str(dataset), "--commitment", str(commitment),
                 "--run", str(run), "--case-ids", str(out)]) == 0
    with pytest.raises(RunContractError, match="missing"):  # the full bank wants 20 records
        load_run(run, full)

    result = score_runs(chosen, [load_run(run, chosen)], scorer(chosen, RecordingJudge(), shared))
    write_outputs(tmp_path / "score", chosen, [load_run(run, chosen)], result,
                  judge_manifest={"provider": "FAKE"}, tree_sha256="t", judge_calls=0)
    meta = json.loads((tmp_path / "score/report.json").read_text(encoding="utf-8"))["meta"]
    assert meta["caseSubset"] == {"sha256": chosen.subset_sha256, "cases": 10}
    assert len(result.rows) == 10


def test_manifest_names_retry_runs_and_recovered_records() -> None:
    from edu_law_eval.capability.run_contract import RunManifest

    base = {"schemaVersion": "capability-run-v1", "system": "RAPTOR", "runId": "r",
            "datasetSha256": "0" * 64, "createdAt": "now", "codeRevision": "x",
            "configSha256": "0" * 64, "answerModel": "m", "contextBudgetBytes": 24000}
    assert RunManifest.model_validate(base).run_folders == ()  # older runs stay valid
    merged = RunManifest.model_validate({**base, "runFolders": ["r1", "r2"],
                                         "retriedCases": ["test-002"],
                                         "recoveredCases": ["test-006"],
                                         "recoveryNote": "citation ids from answer text"})
    assert merged.retried_cases == ("test-002",)
    with pytest.raises(ValueError, match="recovery policy"):
        RunManifest.model_validate({**base, "recoveredCases": ["test-006"]})
