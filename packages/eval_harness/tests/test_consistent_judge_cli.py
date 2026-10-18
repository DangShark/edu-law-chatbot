"""The saved-judge CLI delegates to its public API behind the live-call flag."""

from pathlib import Path
from typing import Any

import pytest
from edu_law_eval import cli


def test_saved_judge_cli_requires_live_confirmation_before_calling_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden_call(**kwargs: Any) -> None:
        raise AssertionError("No API call without the explicit live flag")

    monkeypatch.setattr(cli, "run_saved_answer_judgment", forbidden_call)
    monkeypatch.setattr(
        "sys.argv",
        [
            "edu-law-eval",
            "answer-judge-consistent",
            "--source-dir",
            "tmp/source",
            "--output-dir",
            "tmp/judged",
        ],
    )

    with pytest.raises(SystemExit, match="confirm-live-api"):
        cli.main()


def test_saved_judge_cli_forwards_paths_to_public_api_without_workflow_logic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def record_call(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return {
            "variants": {
                "ADAPTIVE": {
                    "runStatus": "COMPLETE",
                    "postVerifierAnswer": {"strictAnswerSuccess": 0},
                }
            }
        }

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "run_saved_answer_judgment", record_call)
    monkeypatch.setattr(
        "sys.argv",
        [
            "edu-law-eval",
            "answer-judge-consistent",
            "--source-dir",
            "tmp/source",
            "--output-dir",
            "tmp/judged",
            "--env-file",
            "synthetic.env",
            "--confirm-live-api",
        ],
    )

    cli.main()

    assert calls == [
        {
            "repository_root": tmp_path,
            "source_dir": tmp_path / "tmp/source",
            "output_dir": tmp_path / "tmp/judged",
            "env_path": tmp_path / "synthetic.env",
        }
    ]
