from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
import yaml
from edu_law_eval import hierarchical_pilot

REPO_ROOT = Path(__file__).resolve().parents[3]


def _pilot_arguments(tmp_path: Path) -> dict[str, Any]:
    """Use real policy schemas but never open the repository's live index."""
    config_dir = tmp_path / "configs/retrieval"
    config_dir.mkdir(parents=True)
    for filename in ("standard-v1.yaml", "hierarchical-v4-1.yaml"):
        source = REPO_ROOT / "configs/retrieval" / filename
        (config_dir / filename).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return {
        "repository_root": tmp_path,
        "standard_config_path": config_dir / "standard-v1.yaml",
        "hierarchical_config_path": config_dir / "hierarchical-v4-1.yaml",
        "development_data_path": tmp_path / "development.jsonl",
        "development_manifest_path": tmp_path / "development.manifest.json",
        "graph_path": tmp_path / "data/processed/clean-graph-v4-1.json",
        "mapping_path": tmp_path / "data/processed/entity-tree-mapping-v4-1.json",
        "redirects_path": tmp_path / "data/graph_extraction/entity-redirects-v4-1.json",
    }


def _forbid_runtime_resources(*args: Any, **kwargs: Any) -> None:
    raise AssertionError("runtime resources opened before artifact binding validation")


@pytest.mark.parametrize(
    ("mismatch", "expected_message"),
    [
        ("graph", "(?i)graph"),
        ("mapping", "(?i)mapping"),
        ("redirects", "(?i)redirect"),
        ("missing_redirects", "(?i)redirect"),
        ("tree", "(?i)tree"),
        ("standard_config", "(?i)standard"),
    ],
)
def test_pilot_rejects_artifact_mismatch_before_runtime_resources(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mismatch: str,
    expected_message: str,
) -> None:
    arguments = _pilot_arguments(tmp_path)
    if mismatch in {"graph", "mapping", "redirects"}:
        arguments[f"{mismatch}_path"] = tmp_path / f"other-{mismatch}.json"
    elif mismatch == "missing_redirects":
        arguments["redirects_path"] = None
    else:
        config_path = arguments["hierarchical_config_path"]
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        if mismatch == "tree":
            config["cleanTreePath"] = "data/processed/other-tree.json"
        else:
            config["standardConfigPath"] = "configs/retrieval/other-standard.yaml"
            other_standard = tmp_path / config["standardConfigPath"]
            other_standard.write_text(
                arguments["standard_config_path"].read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    for boundary in (
        "QdrantClient",
        "create_dense_encoder",
        "create_sparse_encoder",
    ):
        monkeypatch.setattr(hierarchical_pilot, boundary, _forbid_runtime_resources)

    with pytest.raises(ValueError, match=expected_message):
        asyncio.run(hierarchical_pilot.run_local_hierarchical_pilot(**arguments))


@pytest.mark.parametrize("relative_artifacts", [False, True])
def test_pilot_accepts_consistent_absolute_or_repository_relative_artifact_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative_artifacts: bool
) -> None:
    arguments = _pilot_arguments(tmp_path)
    if relative_artifacts:
        for name in ("graph_path", "mapping_path", "redirects_path"):
            arguments[name] = arguments[name].relative_to(tmp_path)
    monkeypatch.setattr(hierarchical_pilot, "QdrantClient", _forbid_runtime_resources)

    # Reaching this boundary proves the preflight accepts the matching configuration.
    # No Qdrant index, model cache or external endpoint is accessed.
    with pytest.raises(AssertionError, match="runtime resources opened"):
        asyncio.run(hierarchical_pilot.run_local_hierarchical_pilot(**arguments))


def test_pilot_accepts_archived_legacy_artifacts_with_locked_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arguments = _pilot_arguments(tmp_path)
    archive = tmp_path / "output/archives/legacy-processed"
    archive.mkdir(parents=True)
    for name in ("clean-graph-v4-1.json", "entity-tree-mapping-v4-1.json"):
        (archive / name).write_text("{}", encoding="utf-8")
    arguments["graph_path"] = archive / "clean-graph-v4-1.json"
    arguments["mapping_path"] = archive / "entity-tree-mapping-v4-1.json"
    monkeypatch.setattr(hierarchical_pilot, "QdrantClient", _forbid_runtime_resources)

    with pytest.raises(AssertionError, match="runtime resources opened"):
        asyncio.run(hierarchical_pilot.run_local_hierarchical_pilot(**arguments))
