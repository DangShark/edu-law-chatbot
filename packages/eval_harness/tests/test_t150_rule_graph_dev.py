from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t150_rule_graph_dev as t150
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile


def row(case: str, kind: str, ok: bool, fail: bool = False) -> dict[str, Any]:
    score = 1 if ok else 0
    return {"caseId": case, "caseType": kind,
            "judgeScore": {"citationScore": 1, "reasoningScore": score, "conclusionScore": score},
            "verificationAudit": {"finalResult": {"status": "FAIL"} if fail else None}}


def arms(candidate_target: list[bool], *, direct: bool = True,
         extra_fails: int = 0) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    baseline = [row(f"s{i}", "SCENARIO_CALCULATION", i < 5) for i in range(10)]
    baseline += [row("d1", "DIRECT", True)]
    candidate = [row(f"s{i}", "SCENARIO_CALCULATION", ok, fail=i < extra_fails)
                 for i, ok in enumerate(candidate_target)]
    candidate += [row("d1", "DIRECT", direct)]
    return baseline, candidate


def test_gate_passes_on_a_paired_gain_without_direct_or_verifier_loss() -> None:
    result = t150.gate_a(*arms([True] * 6 + [False] * 4))
    assert result["strictTarget"] == {"baseline": 0.5, "candidate": 0.6}
    assert result["winsLosses"] == [1, 0]
    assert result["pass"] is True


@pytest.mark.parametrize(("candidate", "kwargs", "failed"), [
    ([True] * 5 + [False] * 5, {}, "targetGain"),
    ([True] * 6 + [False] * 4, {"direct": False}, "directNotLower"),
    ([True] * 6 + [False] * 4, {"extra_fails": 3}, "verifierFail"),
])
def test_gate_fails_on_each_criterion(candidate: list[bool], kwargs: dict[str, Any],
                                      failed: str) -> None:
    result = t150.gate_a(*arms(candidate, **kwargs))
    assert result["checks"][failed] is False and result["pass"] is False


def test_freeze_refuses_reuse_and_detects_drift(tmp_path: Path, monkeypatch: Any) -> None:
    source = tmp_path / "input.txt"
    source.write_text("a", encoding="utf-8")
    monkeypatch.setattr(t150, "frozen_paths", lambda release: (Path("input.txt"),))
    output = tmp_path / "tmp" / "run"
    t150.freeze(tmp_path, output, Path("data/indexes/release"))
    with pytest.raises(ValueError, match="new output"):
        t150.freeze(tmp_path, output, Path("data/indexes/release"))
    assert t150.check_freeze(tmp_path, output) == (Path("data/indexes/release"),
                                                   BookRAGAnswerProfile.RULE_GRAPH_V1)
    source.write_text("b", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        t150.check_freeze(tmp_path, output)


def test_freeze_records_the_rule_check_candidate(tmp_path: Path, monkeypatch: Any) -> None:
    (tmp_path / "input.txt").write_text("a", encoding="utf-8")
    monkeypatch.setattr(t150, "frozen_paths", lambda release: (Path("input.txt"),))
    output = tmp_path / "tmp" / "run"
    t150.freeze(tmp_path, output, Path("r"), BookRAGAnswerProfile.RULE_CHECK_V1)
    assert t150.check_freeze(tmp_path, output)[1] is BookRAGAnswerProfile.RULE_CHECK_V1
    with pytest.raises(ValueError, match="Unsupported"):
        t150.freeze(tmp_path, tmp_path / "tmp" / "other", Path("r"),
                    BookRAGAnswerProfile.PLAN_SOLVE_V1)
    assert Path("packages/rag_engine/src/edu_law_rag/workflow/rule_check.py") in t150.FROZEN_CODE
