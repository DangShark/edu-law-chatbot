from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_rag.cli import main


def test_entity_smoke_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["extract-entity-smoke"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_full_entity_extraction_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["extract-entities"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_entity_failure_retry_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["retry-entity-failures"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_relation_smoke_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["extract-relation-smoke"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_consolidate_entities_is_offline_and_reports_counts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[Path, Path]] = []

    def fake_build(
        *,
        extraction_report_path: Path,
        output_path: Path,
        repository_root: Path,
    ) -> object:
        assert repository_root == tmp_path.resolve()
        calls.append((extraction_report_path, output_path))
        return SimpleNamespace(
            source_context_count=167,
            raw_candidate_count=12,
            candidate_count=10,
        )

    monkeypatch.setattr("edu_law_rag.cli.build_entity_candidate_set", fake_build)

    exit_code = main(
        [
            "consolidate-entities",
            "--repository-root",
            str(tmp_path),
            "--report",
            "full.json",
            "--output",
            "candidates.json",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls == [
        ((tmp_path / "full.json").resolve(), (tmp_path / "candidates.json").resolve())
    ]
    assert '"candidateCount": 10' in captured.out


def test_consolidate_relations_is_offline_and_reports_counts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[Path, Path]] = []

    def fake_build(
        *,
        extraction_report_path: Path,
        output_path: Path,
        repository_root: Path,
    ) -> object:
        assert repository_root == tmp_path.resolve()
        calls.append((extraction_report_path, output_path))
        return SimpleNamespace(
            source_context_count=167,
            raw_candidate_count=80,
            candidate_count=72,
        )

    monkeypatch.setattr("edu_law_rag.cli.build_relation_candidate_set", fake_build)

    exit_code = main(
        [
            "consolidate-relations",
            "--repository-root",
            str(tmp_path),
            "--report",
            "relation-full.json",
            "--output",
            "relation-candidates.json",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls == [
        (
            (tmp_path / "relation-full.json").resolve(),
            (tmp_path / "relation-candidates.json").resolve(),
        )
    ]
    assert '"candidateCount": 72' in captured.out
