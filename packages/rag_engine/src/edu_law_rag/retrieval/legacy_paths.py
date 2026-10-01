"""Resolve retired, hash-unchanged artifact paths without editing locked configs."""

from pathlib import Path

_LEGACY_NAMES = frozenset(
    {
        "clean-tree.json",
        "clean-graph.json",
        "clean-graph-v2.json",
        "clean-graph-v3.json",
        "clean-graph-v4.json",
        "clean-graph-v4-1.json",
        "clean-graph-v4-final.json",
        "clean-graph-v4-repaired.json",
        "entity-tree-mapping.json",
        "entity-tree-mapping-v2.json",
        "entity-tree-mapping-v3.json",
        "entity-tree-mapping-v4.json",
        "entity-tree-mapping-v4-1.json",
        "entity-tree-mapping-v4-final.json",
        "entity-tree-mapping-v4-repaired.json",
    }
)


def resolve_legacy_artifact(repository_root: Path, candidate: Path) -> Path:
    """Use the local archive only for an absent, known retired processed artifact."""
    root = repository_root.resolve()
    if candidate.parent != root / "data/processed" or candidate.name not in _LEGACY_NAMES:
        return candidate
    if candidate.exists():
        return candidate
    archived = root / "output/archives/legacy-processed" / candidate.name
    return archived if archived.is_file() else candidate


__all__ = ["resolve_legacy_artifact"]
