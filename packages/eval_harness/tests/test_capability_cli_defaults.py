import json
from pathlib import Path

from edu_law_eval.capability.cli import DEFAULT_COMMITMENT

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "pyproject.toml").is_file())


def test_default_commitment_is_the_locked_test_v2_benchmark() -> None:
    commitment = json.loads((ROOT / DEFAULT_COMMITMENT).read_text(encoding="utf-8"))

    assert commitment["benchmark"] == "test-v2"
    assert commitment["status"] == "LOCKED"
