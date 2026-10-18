import json
from pathlib import Path

import pytest
from edu_law_eval.evaluation_split import build_split, load_split, write_split


def _cases() -> list[dict[str, str]]:
    cases = [{"caseId": f"g-{i}", "caseType": "DIRECT"} for i in range(10)]
    cases += [{"caseId": f"c-{i}", "caseType": "CLARIFICATION"} for i in range(5)]
    cases += [{"caseId": f"n-{i}", "caseType": "INSUFFICIENT_EVIDENCE"} for i in range(4)]
    return cases


def test_split_is_deterministic_disjoint_and_keeps_analysed_in_dev() -> None:
    first = build_split(_cases(), {"g-1", "g-2", "c-0"}, seed=7)
    second = build_split(_cases(), {"c-0", "g-2", "g-1"}, seed=7)
    assert first == second
    dev, held = set(first["devCaseIds"]), set(first["heldOutCaseIds"])
    assert not dev & held
    assert dev | held == {case["caseId"] for case in _cases()}
    assert {"g-1", "g-2", "c-0"} <= dev
    # Unanalysed grounded cases are never moved to dev.
    assert {case for case in dev if case.startswith("g-")} == {"g-1", "g-2"}
    assert first["devCounts"] == {"CLARIFICATION": 2, "DIRECT": 2, "INSUFFICIENT_EVIDENCE": 2}


def test_split_rejects_unknown_analysed_ids() -> None:
    with pytest.raises(ValueError, match="missing"):
        build_split(_cases(), {"absent"}, seed=1)


def test_written_split_refuses_overwrite_and_detects_dataset_drift(tmp_path: Path) -> None:
    dataset = tmp_path / "gold.json"
    dataset.write_text(json.dumps(_cases()), encoding="utf-8")
    analysed = tmp_path / "manifest.json"
    analysed.write_text(json.dumps({"caseIds": ["g-1"]}), encoding="utf-8")
    output = tmp_path / "split.json"
    write_split(dataset, [analysed], output, seed=3, exposure_note="test")
    assert load_split(output, dataset)["exposureNote"] == "test"
    with pytest.raises(ValueError, match="exists"):
        write_split(dataset, [analysed], output, seed=3, exposure_note="test")
    dataset.write_text(json.dumps(_cases()[:-1]), encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        load_split(output, dataset)
