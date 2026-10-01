from pathlib import Path

from edu_law_rag.retrieval.legacy_paths import resolve_legacy_artifact


def test_missing_legacy_artifact_resolves_to_local_archive(tmp_path: Path) -> None:
    archived = tmp_path / "output/archives/legacy-processed/clean-graph-v4-1.json"
    archived.parent.mkdir(parents=True)
    archived.write_text("{}", encoding="utf-8")

    assert resolve_legacy_artifact(
        tmp_path, tmp_path / "data/processed/clean-graph-v4-1.json"
    ) == archived


def test_current_or_unknown_artifact_is_never_redirected(tmp_path: Path) -> None:
    archive = tmp_path / "output/archives/legacy-processed"
    archive.mkdir(parents=True)
    (archive / "clean-graph-v4-2.json").write_text("{}", encoding="utf-8")
    (archive / "other.json").write_text("{}", encoding="utf-8")

    for name in ("clean-graph-v4-2.json", "other.json"):
        original = tmp_path / "data/processed" / name
        assert resolve_legacy_artifact(tmp_path, original) == original


def test_existing_legacy_path_takes_precedence_over_archive(tmp_path: Path) -> None:
    original = tmp_path / "data/processed/clean-tree.json"
    original.parent.mkdir(parents=True)
    original.write_text("original", encoding="utf-8")
    archived = tmp_path / "output/archives/legacy-processed/clean-tree.json"
    archived.parent.mkdir(parents=True)
    archived.write_text("archived", encoding="utf-8")

    assert resolve_legacy_artifact(tmp_path, original) == original
