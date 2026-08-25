import hashlib
from pathlib import Path

import pytest
import yaml
from edu_law_rag.entity_batch import prepare_entity_extraction_batch

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_prepare_entity_batch_is_deterministic_and_makes_no_network_call(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "entity-contexts.jsonl"
    manifest_path = tmp_path / "entity-contexts.manifest.json"
    config_path = tmp_path / "entity-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "1.0",
                "cleanTreePath": str(REPO_ROOT / "data/processed/clean-tree.json"),
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "entity-extraction-v3-deepseek-json",
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    first = prepare_entity_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )
    first_bytes = batch_path.read_bytes()
    second = prepare_entity_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )

    assert first == second
    assert batch_path.read_bytes() == first_bytes
    assert first.context_count == 167
    assert first.document_context_count == 3
    assert first.article_context_count == 164
    assert first.batch_sha256 == hashlib.sha256(first_bytes).hexdigest()
    assert first.max_context_characters <= 50_000
    assert manifest_path.is_file()


def test_prepare_entity_batch_rejects_output_that_could_overwrite_clean_tree(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "unsafe-entity-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "1.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "batchPath": "data/processed/clean-tree.json",
                "manifestPath": str(tmp_path / "manifest.json"),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "entity-extraction-v3-deepseek-json",
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="approved artifact directories"):
        prepare_entity_extraction_batch(
            config_path=config_path, repository_root=REPO_ROOT
        )
