from __future__ import annotations

import copy
import json
from pathlib import Path

from edu_law_eval import t149_benchmark_rescore as t149
from edu_law_eval.benchmark_paths import GOLD_360_V1

ROOT = Path(__file__).resolve().parents[3]


def _cases() -> list[dict]:
    return json.loads((ROOT / GOLD_360_V1).read_text("utf-8"))


def test_only_cases_with_changed_evidence_groups_are_reported() -> None:
    current = _cases()
    previous = copy.deepcopy(current)
    assert t149.changed_case_ids(previous, current) == []
    grounded = next(c for c in previous if t149._groups(c) is not None)
    grounded["evidence"][0]["nodeId"] = "node:other"
    behavior = next(c for c in previous if t149._groups(c) is None)
    behavior["question"] = "đổi câu hỏi không đổi căn cứ"
    assert t149.changed_case_ids(previous, current) == [grounded["caseId"]]


def test_summary_counts_missing_rows_as_zero() -> None:
    rows = {"a": {"recallAt5": 1.0, "mrrAt5": 0.5, "finalContextRecall": 1.0}}
    stats = t149.summarize(rows, ["a", "b"])
    assert stats == {"n": 2, "missing": 1, "recallAt5": 0.5, "mrrAt5": 0.25,
                     "finalContextRecall": 0.5}
