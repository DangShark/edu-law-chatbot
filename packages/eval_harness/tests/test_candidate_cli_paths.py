"""Cleanup must select current data for new runs and frozen data for rescore."""
from pathlib import Path

from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.cli import _parser


def test_new_evaluation_defaults_select_merged_candidates() -> None:
    parser = _parser()
    retrieval = parser.parse_args(["retrieval-comparison", "--output-dir", "tmp/new-run"])
    quality = parser.parse_args(["development-quality-check"])
    merged = Path(GOLD_360_V1)
    assert retrieval.candidates == quality.candidates == merged


def test_saved_rescore_default_preserves_original_candidate_annotations() -> None:
    args = _parser().parse_args([
        "retrieval-rescore", "--hybrid-artifact", "tmp/hybrid.json",
        "--comparison-dir", "tmp/comparison", "--output-dir", "tmp/rescore",
    ])
    assert args.candidates == Path(
        "output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json"
    )
