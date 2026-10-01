from collections import Counter
from pathlib import Path

from edu_law_eval.contracts import Behavior, ExpectedRoute, ReviewStatus
from edu_law_eval.dataset import load_reviewed_dataset

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_development_set_is_reviewed_balanced_and_grounded_in_clean_tree() -> None:
    dataset = load_reviewed_dataset(
        data_path=REPO_ROOT / "data/benchmarks/development-v1.jsonl",
        manifest_path=REPO_ROOT / "data/benchmarks/development-v1.manifest.json",
        clean_tree_path=REPO_ROOT / "output/archives/legacy-processed/clean-tree.json",
    )

    routes = Counter(case.expected_route for case in dataset.cases)
    behaviors = Counter(case.behavior for case in dataset.cases)
    assert 20 <= len(dataset.cases) <= 30
    assert all(case.review_status is ReviewStatus.REVIEWED for case in dataset.cases)
    assert routes[ExpectedRoute.STANDARD_RAG] >= 8
    assert routes[ExpectedRoute.HIERARCHICAL_RAG] >= 3
    assert routes[ExpectedRoute.GENERAL_LLM] >= 2
    assert behaviors[Behavior.CLARIFICATION] >= 2
    assert behaviors[Behavior.ABSTENTION] >= 2
    assert dataset.manifest.case_count == len(dataset.cases)
