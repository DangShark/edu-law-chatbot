from pathlib import Path

ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)
PROCESSED = ROOT / "data/processed"
LEGACY = ROOT / "output/archives/legacy-processed"

# 28/10 (T165): Graph v5 artifacts moved out of the repo with the gradient ER experiment.
CURRENT_FILES = {
    "clean-graph-v4-2.json",
    "clean-tree-v1-1.json",
    # 26/10: extraction fix of v1-1 (source_corrections); consumers still bind v1-1 until rebuilt.
    "clean-tree-v1-2.json",
    "entity-tree-mapping-v4-2.json",
    "review-correction-v4-2.manifest.json",
}


def test_processed_contains_only_current_tree_graph_and_mapping_artifacts() -> None:
    assert {path.name for path in PROCESSED.iterdir() if path.is_file()} == CURRENT_FILES


def test_legacy_tree_graph_and_mapping_are_available_outside_data() -> None:
    assert len(tuple(LEGACY.iterdir())) == 22
    assert (LEGACY / "clean-tree.json").is_file()
    assert (LEGACY / "clean-graph-v4-1.json").is_file()
    assert (LEGACY / "entity-tree-mapping-v4-1.json").is_file()
