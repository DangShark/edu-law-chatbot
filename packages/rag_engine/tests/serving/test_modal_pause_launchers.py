"""Run real launchers offline: pause must precede credentials, CLI, and HTTP."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
LAUNCHERS = [
    ("modal_qwen/client.ps1", []),
    ("modal_qwen/evaluate-answer.ps1", []),
    ("modal_qwen/evaluate-coverage.ps1", ["-OutputDir", "tmp/modal-pause-test"]),
    ("modal_qwen/evaluate-retrieval.ps1", []),
    ("modal_qwen/evaluate-support.ps1", []),
    ("modal_qwen/rerank-evidence.ps1", []),
    ("modal_reranker/run-experiment.ps1", []),
]


@pytest.mark.skipif(os.name != "nt", reason="Windows operational launchers")
@pytest.mark.parametrize("launcher,args", LAUNCHERS)
def test_launcher_stops_before_credentials_or_network(launcher: str, args: list[str]) -> None:
    environment = dict(os.environ)
    environment.pop("EDU_LAW_MODAL_ENABLED", None)
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
         str(ROOT / "apps" / launcher), *args],
        cwd=ROOT, env=environment, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode != 0
    assert "Modal usage is paused" in result.stderr
