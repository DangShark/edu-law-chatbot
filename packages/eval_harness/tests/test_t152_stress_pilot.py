from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t152_stress_pilot as t152

ROOT = Path(__file__).resolve().parents[3]


def write_pilot(root: Path, categories: dict[str, str]) -> None:
    dataset = root / t152.DATASET
    dataset.parent.mkdir(parents=True)
    dataset.write_text(json.dumps([{"caseId": cid} for cid in categories]), encoding="utf-8")
    (root / t152.MANIFEST).write_text(json.dumps({
        "datasetSha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "cases": {cid: {"category": cat} for cid, cat in categories.items()},
    }), encoding="utf-8")


def test_real_pilot_matches_its_manifest_and_covers_every_category() -> None:
    cases, categories = t152.load_pilot(ROOT)
    assert len(cases) == 15 and set(categories.values()) == set(t152.CATEGORIES)
    assert all(list(categories.values()).count(c) == 3 for c in t152.CATEGORIES)
    manifest = json.loads((ROOT / t152.MANIFEST).read_text("utf-8"))
    assert manifest["review"]["status"] == "AGENT_REVIEWED"
    assert manifest["review"]["independentHumanReview"] is False
    assert {entry["split"] for entry in manifest["cases"].values()} == {"DEV"}


def test_load_refuses_a_dataset_that_drifted(tmp_path: Path) -> None:
    write_pilot(tmp_path, {"pilot-501": "STRUCTURE"})
    (tmp_path / t152.DATASET).write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="manifest hash"):
        t152.load_pilot(tmp_path)


def test_load_refuses_unknown_categories(tmp_path: Path) -> None:
    write_pilot(tmp_path, {"pilot-501": "IMPLICIT"})
    with pytest.raises(ValueError, match="categories"):
        t152.load_pilot(tmp_path)


def test_metrics_are_grouped_by_method_and_category() -> None:
    def row(cid: str, method: str, recall: float) -> dict[str, Any]:
        return {"caseId": cid, "method": method, "recallAt5": recall, "mrrAt5": recall,
                "finalContextRecall": 1.0}

    report = t152.by_category(
        [row("a", "HYBRID_T141", 1.0), row("b", "HYBRID_T141", 0.0), row("a", "BOOKRAG", 1.0)],
        {"a": "STRUCTURE", "b": "CHANGE"})
    assert report["HYBRID_T141"]["ALL"]["recallAt5"] == 0.5
    assert report["HYBRID_T141"]["CHANGE"]["n"] == 1.0
    assert report["BOOKRAG"]["STRUCTURE"]["recallAt5"] == 1.0


def test_freeze_refuses_reuse_and_detects_drift(tmp_path: Path, monkeypatch: Any) -> None:
    write_pilot(tmp_path, {"pilot-501": "STRUCTURE"})
    monkeypatch.setattr(t152, "FROZEN", (t152.DATASET,))
    output = tmp_path / "tmp" / "pilot"
    t152.freeze(tmp_path, output)
    with pytest.raises(ValueError, match="new output"):
        t152.freeze(tmp_path, output)
    t152.check_freeze(tmp_path, output)
    (tmp_path / t152.DATASET).write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        t152.check_freeze(tmp_path, output)
    assert t152.METHODS[1][0] == "BOOKRAG" and t152.METHODS[2][0] == "ADAPTIVE_V4"
