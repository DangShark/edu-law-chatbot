"""T157J E0 harness helpers (ADR-0109): grouping, structural share and summaries, 0 LLM."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from edu_law_eval import t157_bookindex_offline as e0


def test_stress_cases_are_grouped_by_category_and_others_by_case_type() -> None:
    categories = {"pilot-501": "STRUCTURE"}
    assert e0.group_of({"caseId": "pilot-501", "caseType": "SYNTHESIS_COMPARISON"},
                       categories) == "STRESS_STRUCTURE"
    assert e0.group_of({"caseId": "pilot-002", "caseType": "DIRECT"}, categories) == "DIRECT"


def test_repository_stress_manifests_cover_all_sixty_cases() -> None:
    categories = e0.stress_categories(Path.cwd())
    assert len(categories) == 60
    assert set(categories.values()) == {"STRUCTURE", "CHANGE", "REFERENCE", "AGGREGATE",
                                        "MULTIHOP"}


def test_structural_share_reads_family_and_relation_origins() -> None:
    diagnostics = {"bookIndex": {"familyOrigins": {"a": "TEXT", "b": "ENTITY_SELECT"}},
                   "bookIndexRelations": {"c": "REFERENCE"}}
    assert e0.origin_share(diagnostics, ["a", "b", "c", "d"]) == 0.5
    assert e0.origin_share({}, ["a"]) is None


def test_summaries_report_overall_gold300_stress_and_group_rows() -> None:
    rows = [
        {"group": "DIRECT", "recallAt5": 1.0, "mrrAt5": 1.0, "finalContextRecall": 1.0,
         "structuralTop5Share": 0.2},
        {"group": "STRESS_REFERENCE", "recallAt5": 0.0, "mrrAt5": 0.0,
         "finalContextRecall": 1.0, "structuralTop5Share": None},
    ]
    report = e0._summaries(rows)
    assert set(report) == {"ALL", "GOLD300", "STRESS", "DIRECT", "STRESS_REFERENCE"}
    assert report["ALL"]["cases"] == 2 and report["ALL"]["recallAt5"] == 0.5
    assert report["GOLD300"]["structuralTop5Share"] == 0.2
    assert "structuralTop5Share" not in report["STRESS"]


def test_run_refuses_outputs_outside_repository_tmp() -> None:
    # Checked before any journal, index or model is opened.
    with pytest.raises(ValueError, match="repository tmp"):
        asyncio.run(e0.run(Path.cwd(), Path.cwd() / "not-tmp" / "out", [e0.PAPER]))
    assert not (Path.cwd() / "not-tmp").exists()
