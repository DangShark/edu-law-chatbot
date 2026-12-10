"""F69 (user 10/12/2026): ``run-adaptive --parallel N`` answers N cases at a time, as the final
test-v2 passes did through a script outside the repository; without it the arm runs one by one."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from edu_law_eval.capability import cli

ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data/benchmarks/test-v2-200.json"
COMMITMENT = ROOT / "data/benchmarks/test-v2.commitment.json"


def _run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *extra: str) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    async def fake_arm(root: Path, benchmark: Any, system: Any, output: Path, **kwargs: Any
                       ) -> dict[str, Any]:
        seen.update(kwargs, system=system.value, cases=len(benchmark.cases))
        return {"complete": True}

    monkeypatch.setattr(cli, "run_adaptive_arm", fake_arm)
    code = cli.main(["run-adaptive", "--dataset", str(DATASET), "--commitment", str(COMMITMENT),
                     "--system", "ADAPTIVE", "--output", str(tmp_path / "run"), "--live",
                     "--qwen-cap", "10", "--repository-root", str(tmp_path), *extra])
    assert code == 0
    return seen


def test_parallel_reaches_the_arm_and_defaults_to_one(monkeypatch: pytest.MonkeyPatch,
                                                      tmp_path: Path) -> None:
    assert _run(monkeypatch, tmp_path)["parallel"] == 1
    seen = _run(monkeypatch, tmp_path, "--parallel", "3")
    assert seen["parallel"] == 3 and seen["system"] == "ADAPTIVE" and seen["cases"] == 200


def test_parallel_below_one_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, "--parallel", "0")
