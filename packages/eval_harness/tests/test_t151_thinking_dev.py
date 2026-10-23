from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import t151_thinking_dev as t151
from edu_law_eval.diagnostic_budget import DiagnosticBudget, wrap_diagnostic_providers
from edu_law_rag.providers.query_factory import build_query_providers

ENV = {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "EMPIRIOLABS_API_KEY": "test-only-key"}


def row(case: str, kind: str, ok: bool, *, fail: bool = False, error: bool = False,
        matched: bool = False) -> dict[str, Any]:
    score = 1 if ok else 0
    return {"caseId": case, "caseType": kind, "behaviorMatched": matched,
            "actualResponseType": "ERROR" if error else "ANSWER",
            "judgeScore": {"citationScore": 1, "reasoningScore": score, "conclusionScore": score},
            "verificationAudit": {"finalResult": {"status": "FAIL"} if fail else None}}


def arms(target_on: list[bool], *, direct_on: bool = True, behavior_on: bool = True,
         fails: int = 0, errors: int = 0) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    off = [row(f"s{i}", "SCENARIO_CALCULATION", i < 5) for i in range(10)]
    off += [row("d", "DIRECT", True), row("b", "CLARIFICATION", False, matched=True)]
    on = [row(f"s{i}", "SCENARIO_CALCULATION", ok, fail=i < fails, error=i < errors)
          for i, ok in enumerate(target_on)]
    on += [row("d", "DIRECT", direct_on), row("b", "CLARIFICATION", False, matched=behavior_on)]
    return off, on


def test_gate_passes_on_a_clear_paired_gain() -> None:
    result = t151.gate(*arms([True] * 7 + [False] * 3))
    assert result["winsLosses"] == [2, 0] and result["pass"] is True
    assert result["behaviorCases"] == 1 and result["shared"] == 12


@pytest.mark.parametrize(("kwargs", "failed"), [
    ({"direct_on": False}, "directNotLower"),
    ({"behavior_on": False}, "behaviorNotLower"),
    ({"fails": 3}, "verifierFail"),
    ({"errors": 3}, "providerErrors"),
])
def test_gate_fails_on_each_guard(kwargs: dict[str, Any], failed: str) -> None:
    result = t151.gate(*arms([True] * 7 + [False] * 3, **kwargs))
    assert result["checks"][failed] is False and result["pass"] is False


def test_gate_requires_the_target_gain() -> None:
    result = t151.gate(*arms([True] * 5 + [False] * 5))
    assert result["checks"]["targetGain"] is False and result["pass"] is False


def test_telemetry_groups_tokens_latency_and_truncation_by_arm_and_role() -> None:
    def start(call: int, method: str, role: str) -> dict[str, Any]:
        return {"event": "START", "call": call, "method": method, "role": role}

    def finish(call: int, ms: float, reason: str, reasoning: int,
               code: str | None = None) -> dict[str, Any]:
        return {"event": "FINISH", "call": call, "errorCode": code, "elapsedMs": ms,
                "wireResponse": {"finishReason": reason, "usage": {
                    "prompt_tokens": 100, "completion_tokens": 50,
                    "completion_tokens_details": {"reasoning_tokens": reasoning}}}}

    report = t151.telemetry([
        start(1, t151.ON, "deep"), finish(1, 1000, "stop", 400),
        start(2, t151.ON, "deep"), finish(2, 9000, "length", 1024, "TRUNCATED"),
        start(3, t151.OFF, "deep"), finish(3, 500, "stop", 0),
    ])
    deep_on = report[f"{t151.ON}/deep"]
    assert deep_on["calls"] == 2 and deep_on["reasoningTokens"] == 1424
    assert deep_on["finishReasons"] == {"stop": 1, "length": 1}
    assert deep_on["errors"] == {"TRUNCATED": 1} and deep_on["medianMs"] == 5000
    assert report[f"{t151.OFF}/deep"]["p90Ms"] is None


def test_freeze_refuses_reuse_and_detects_drift(tmp_path: Path, monkeypatch: Any) -> None:
    (tmp_path / "input.txt").write_text("a", encoding="utf-8")
    monkeypatch.setattr(t151, "FROZEN", (Path("input.txt"),))
    output = tmp_path / "tmp" / "run"
    t151.freeze(tmp_path, output)
    with pytest.raises(ValueError, match="new output"):
        t151.freeze(tmp_path, output)
    t151.check_freeze(tmp_path, output)
    (tmp_path / "input.txt").write_text("b", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        t151.check_freeze(tmp_path, output)


def test_only_deep_thinking_is_admitted_and_only_on_request(tmp_path: Path) -> None:
    budget = DiagnosticBudget(tmp_path / "calls", "DEVELOPMENT")
    with build_query_providers(ENV, development_deep_thinking=True) as providers:
        with pytest.raises(ValueError, match="non-thinking"):
            wrap_diagnostic_providers(providers, budget)
        wrapped = wrap_diagnostic_providers(providers, budget, allow_deep_thinking=True)
        assert wrapped.deep.settings.enable_thinking is True
        assert wrapped.fast.settings.enable_thinking is False
        with pytest.raises(ValueError, match="non-thinking"):
            wrap_diagnostic_providers(replace(providers, fast=providers.deep), budget,
                                      allow_deep_thinking=True)
    assert any(path == Path("packages/rag_engine/src/edu_law_rag/providers/empiriolabs.py")
               for path in t151.FROZEN)


def test_heldout_freeze_requires_the_exact_dev_configuration(tmp_path: Path,
                                                            monkeypatch: Any) -> None:
    import json

    from edu_law_eval import t151_heldout

    (tmp_path / "input.txt").write_text("a", encoding="utf-8")
    monkeypatch.setattr(t151_heldout, "FROZEN", (Path("input.txt"),))
    dev = tmp_path / t151_heldout.DEV_FREEZE
    dev.parent.mkdir(parents=True)
    dev.write_text(json.dumps({"hashes": {"input.txt": t151_heldout._sha(
        tmp_path / "input.txt")}}), encoding="utf-8")
    output = tmp_path / "tmp" / "heldout"
    t151_heldout.freeze(tmp_path, output)
    t151_heldout.check_freeze(tmp_path, output)
    (output / "run").mkdir()
    with pytest.raises(ValueError, match="already started"):
        t151_heldout.check_freeze(tmp_path, output)
    (tmp_path / "input.txt").write_text("b", encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the T151 dev freeze"):
        t151_heldout.freeze(tmp_path, tmp_path / "tmp" / "other")
