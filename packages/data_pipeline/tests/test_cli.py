from pathlib import Path

from edu_law_data.cli import build_parser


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
