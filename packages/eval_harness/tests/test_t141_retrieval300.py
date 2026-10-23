import json
from pathlib import Path

import pytest
from edu_law_eval.t141_retrieval300 import (
    ADAPTIVE,
    build_report,
    check_freeze,
    grounded_cases,
    side_summary,
)
from edu_law_rag.workflow.article_merge import EvidenceUnitProfile

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").is_file()
            and (p / "data").is_dir())


def _row(case_id: str, recall: float, top5: int | None = 100, kind: str = "DIRECT") -> dict:
    return {"caseId": case_id, "caseType": kind, "status": "READY", "top5Bytes": top5,
            "score": {"recallAt5": recall, "mrrAt5": recall, "finalContextRecall": recall}}


def test_grounded_cases_cover_the_t140_split() -> None:
    # T141 ran on 268 (125 dev + 143 held-out); ADR-0108 added pilot-501…515 (dev, T155) and
    # pilot-516…560 (15 dev + 30 held-out, T153D).
    cases, sides = grounded_cases(ROOT)
    assert len(cases) == 328
    assert sum(s == "dev" for s in sides.values()) == 155
    assert sum(s == "heldout" for s in sides.values()) == 173


def test_t141_differs_from_t140_only_by_the_evidence_unit_profile() -> None:
    t141, t140 = dict(ADAPTIVE["ADAPTIVE_T141"]), dict(ADAPTIVE["ADAPTIVE_T140"])
    assert t141.pop("evidence_unit_profile") is EvidenceUnitProfile.ARTICLE_MERGE_V1
    assert t141 == t140


def test_side_summary_counts_missing_as_zero_and_averages_known_bytes() -> None:
    rows = {"a": _row("a", 1.0, 200), "b": _row("b", 0.0, None)}
    stats = side_summary(rows, ["a", "b", "c"])
    assert stats["recallAt5"] == pytest.approx(1 / 3)
    assert stats["notRun"] == 1 and stats["top5Bytes"] == 200


def test_report_splits_sides_and_pairs_t141_against_each_method() -> None:
    rows = {"ADAPTIVE_T141": {"d": _row("d", 1.0), "h": _row("h", 1.0)},
            "B2_HYBRID": {"d": _row("d", 1.0), "h": _row("h", 0.0)}}
    report = build_report(rows, {"d": "dev", "h": "heldout"})
    assert report["summary"]["heldout"]["B2_HYBRID"]["recallAt5"] == 0.0
    assert report["summary"]["dev"]["ADAPTIVE_T141"]["recallAt5"] == 1.0
    assert report["pairedT141"]["all"]["B2_HYBRID"]["recallAt5"]["wins"] == 1
    assert set(report["byCaseType"]) == {"DIRECT"}


def test_freeze_drift_refuses_the_run(tmp_path: Path) -> None:
    (tmp_path / "input.txt").write_text("a", encoding="utf-8")
    output = tmp_path / "out"
    output.mkdir()
    (output / "freeze.json").write_text(json.dumps(
        {"hashes": {"input.txt": "0" * 64}}), encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        check_freeze(tmp_path, output)
