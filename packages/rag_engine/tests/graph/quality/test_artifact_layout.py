from pathlib import Path

ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)
PROCESSED = ROOT / "data/processed"
LEGACY = ROOT / "output/archives/legacy-processed"

CURRENT_FILES = {
    "canonical-entities-v5.json",
    "clean-graph-v4-2.json",
    "clean-graph-v5.json",
    "clean-tree-v1-1.json",
    "entity-redirects-v5.json",
    "entity-tree-mapping-v4-2.json",
    "entity-tree-mapping-v5.json",
    "graph-build-v5.manifest.json",
    "graph-unresolved-v5.json",
    "review-correction-v4-2.manifest.json",
}


def test_processed_contains_only_current_tree_graph_and_mapping_artifacts() -> None:
    assert {path.name for path in PROCESSED.iterdir() if path.is_file()} == CURRENT_FILES


def test_legacy_tree_graph_and_mapping_are_available_outside_data() -> None:
    assert len(tuple(LEGACY.iterdir())) == 22
    assert (LEGACY / "clean-tree.json").is_file()
    assert (LEGACY / "clean-graph-v4-1.json").is_file()
    assert (LEGACY / "entity-tree-mapping-v4-1.json").is_file()
