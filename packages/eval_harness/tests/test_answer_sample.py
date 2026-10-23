"""Frozen proportional samples must cover the declared benchmark dimensions."""

import json
from collections import Counter
from pathlib import Path

import pytest
from edu_law_eval.answer_sample import freeze_answer_sample, proportional_allocation
from edu_law_eval.benchmark_paths import GOLD_360_V1

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / GOLD_360_V1


def test_proportional_quotas_and_minimum_type_coverage() -> None:
    assert proportional_allocation({"a": 77, "b": 60, "c": 131, "d": 11, "e": 21}, 50) == {
        "a": 13, "b": 10, "c": 22, "d": 2, "e": 3,
    }
    assert proportional_allocation({"a": 99, "b": 1}, 2) == {"a": 1, "b": 1}
    with pytest.raises(ValueError):
        proportional_allocation({"a": 1, "b": 1}, 1)


def test_frozen_sample_reproducible_unchanged_and_covers_dimensions(tmp_path: Path) -> None:
    source = tmp_path / "source.json"
    source.write_bytes(SOURCE.read_bytes())
    output = tmp_path / "tmp/sample"
    first = freeze_answer_sample(repository_root=tmp_path, candidate_path=source,
                                 output_dir=output, size=50, seed=20261008)
    second = freeze_answer_sample(repository_root=tmp_path, candidate_path=source,
                                  output_dir=output, size=50, seed=20261008)
    assert first == second
    cases = json.loads((output / "sample.json").read_text("utf-8"))
    originals = {c["caseId"]: c for c in json.loads(source.read_text("utf-8"))}
    assert len(cases) == len({c["questionFamilyId"] for c in cases}) == 50
    assert all(c == originals[c["caseId"]] for c in cases)
    assert Counter(c["caseType"] for c in cases) == first["allocation"]
    coverage = first["coverage"]
    assert set(coverage["sourceForms"]) == {"PROSE", "TABLE", "FORMULA", "EXCEPTION"}
    assert set(coverage["questionStyles"]) == {"NATURAL", "FORMAL", "ABBREVIATED"}
    assert set(coverage["regulationYears"]) == {"2010", "2014", "2022"}
    assert coverage["sourceScopes"]["MULTI_DOCUMENT"] >= 8
    with pytest.raises(ValueError, match="differ"):
        freeze_answer_sample(repository_root=tmp_path, candidate_path=source,
                             output_dir=output, size=50, seed=20261009)
    with pytest.raises(ValueError, match="tmp"):
        freeze_answer_sample(repository_root=tmp_path, candidate_path=source,
                             output_dir=tmp_path / "outside", size=50, seed=20261008)
