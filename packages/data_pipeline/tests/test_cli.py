import json
from pathlib import Path

import pytest
from edu_law_data.cli import build_parser, run

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_prepare_markdown_cli_has_safe_reproducible_defaults() -> None:
    args = build_parser().parse_args(["data", "prepare-markdown"])

    assert args.repo_root == Path(".")
    assert args.config == Path("configs/data/corpus.yaml")
    assert args.output == Path("data/interim_markdown")
    assert args.dpi == 300
    assert args.no_render_vlm is False


def test_vlm_extract_cli_is_separate_and_resumable_by_default() -> None:
    args = build_parser().parse_args(
        ["data", "vlm-extract", "--limit", "2", "--review-only"]
    )

    assert args.limit == 2
    assert args.overwrite is False
    assert args.review_only is True


def test_tree_candidate_cli_does_not_require_an_env_file() -> None:
    args = build_parser().parse_args(["data", "build-tree-candidates"])

    assert args.input == Path("data/interim_markdown")
    assert args.candidate == Path(
        "data/interim_markdown/tree_candidates/candidate-tree.json"
    )
    assert args.report == Path(
        "data/interim_markdown/reports/tree-candidate-validation.json"
    )


def test_tree_candidate_cli_runs_without_vlm_arguments(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    candidate_path = tmp_path / "candidate.json"
    report_path = tmp_path / "report.json"

    exit_code = run(
        [
            "data",
            "build-tree-candidates",
            "--repo-root",
            str(REPO_ROOT),
            "--candidate",
            str(candidate_path),
            "--report",
            str(report_path),
        ]
    )
    captured = capsys.readouterr()
    summary = json.loads(captured.out)

    assert exit_code == 0
    assert summary["totalDocuments"] == 3
    assert summary["totalNodes"] == 1513
    assert candidate_path.is_file()
    assert report_path.is_file()


def test_tree_audit_cli_commands_have_separate_safe_defaults() -> None:
    prepare = build_parser().parse_args(["data", "prepare-tree-audit"])
    audit = build_parser().parse_args(["data", "audit-tree-candidates", "--limit", "10"])
    review = build_parser().parse_args(["data", "prepare-tree-review"])
    suggest = build_parser().parse_args(
        ["data", "suggest-tree-review", "--limit", "5", "--offline-conservative"]
    )
    publish = build_parser().parse_args(["data", "publish-clean-tree"])

    assert prepare.sample_per_stratum == 1
    assert prepare.manifest == Path(
        "data/interim_markdown/tree_audit/audit-manifest.json"
    )
    assert audit.limit == 10
    assert audit.env_file == Path(".env")
    assert audit.report == Path("data/interim_markdown/tree_audit/audit-report.json")
    assert review.review == Path("data/interim_markdown/tree_audit/human-review.json")
    assert suggest.limit == 5
    assert suggest.output == Path(
        "data/interim_markdown/tree_audit/review-suggestions.json"
    )
    assert suggest.human_review == Path(
        "data/interim_markdown/tree_audit/human-review.json"
    )
    assert suggest.offline_conservative is True
    assert publish.output == Path("output/archives/legacy-processed/clean-tree.json")
    assert publish.quality_report == Path("data/reports/clean-tree-quality.json")


def test_prepare_tree_audit_cli_is_offline_and_covers_real_candidate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path = tmp_path / "audit-manifest.json"

    exit_code = run(
        [
            "data",
            "prepare-tree-audit",
            "--repo-root",
            str(REPO_ROOT),
            "--manifest",
            str(manifest_path),
        ]
    )
    summary = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert summary["totalTargets"] == 1513
    assert summary["mandatoryReviewNodes"] > 0
    assert manifest_path.is_file()
