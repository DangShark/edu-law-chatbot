from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_eval import t163_graph_gate as gate
from edu_law_rag.retrieval.rule_graph import graph_v3 as g
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(ROOT / gate.TREE)


@pytest.fixture(scope="module")
def dev() -> list[dict]:
    rows = {r["caseId"]: r for r in json.loads((ROOT / gate.DATASET).read_text("utf-8"))}
    split = json.loads((ROOT / gate.SPLIT).read_text("utf-8"))
    return [rows[i] for i in split["devCaseIds"]]


def test_gold_steps_select_relations_per_group(dev: list[dict]) -> None:
    r2 = gate.gold_steps(dev, *gate.GROUPS["r2"][:2])
    assert r2 and {s[1] for s in r2} <= {"REFERS_TO", "EXCEPTION_TO"}
    r34 = gate.gold_steps(dev, *gate.GROUPS["r3r4"][:2])
    assert r34 and "SAME_PARENT" not in {s[1] for s in r34}


def test_empty_graph_joins_nothing_and_gate_is_pending_without_audit(tree: TreeIndex,
                                                                      dev: list[dict]) -> None:
    measured = gate.measure(g.GraphIndex(tree, []), dev)
    assert all(v["joined"] == 0 and v["steps"] > 0 for v in measured.values())
    verdict = gate.evaluate(measured, {"deterministic": None, "model": None})
    assert verdict["passed"] is None and verdict["checks"]["r2"] is False


def test_reference_edges_join_most_r2_steps_without_any_model(tree: TreeIndex,
                                                             dev: list[dict]) -> None:
    measured = gate.measure(g.GraphIndex(tree, g.reference_edges(tree)), dev)
    assert measured["r2"]["rate"] >= gate.THRESHOLDS["r2"]
    assert measured["r2"]["chanceRate"] < 0.1
    verdict = gate.evaluate({**measured, "r1": {**measured["r1"], "rate": 1.0},
                             "r3r4": {**measured["r3r4"], "rate": 1.0}},
                            {"deterministic": 0.96, "model": 0.89})
    assert verdict["checks"]["precision.model"] is False and verdict["passed"] is False


def test_run_gate_refuses_to_overwrite(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.json"
    receipt.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="exists"):
        gate.run_gate(ROOT, Path("unused.jsonl"), receipt, {})
