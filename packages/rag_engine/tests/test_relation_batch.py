import hashlib
from pathlib import Path

import pytest
import yaml
from edu_law_rag.relation_batch import prepare_relation_extraction_batch
from edu_law_rag.relation_extraction import load_relation_extraction_contexts

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_relation_contexts_cover_chapters_and_unsectioned_decision_bodies() -> None:
    contexts = load_relation_extraction_contexts(
        clean_tree_path=REPO_ROOT / "data/processed/clean-tree.json",
        entity_candidates_path=(
            REPO_ROOT / "data/graph_extraction/entity-candidates-v3.json"
        ),
        max_context_characters=450_000,
    )

    assert len(contexts) == 167
    assert {context.document_id for context in contexts} == {
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    }
    assert all(context.local_entity_ids for context in contexts)
    assert all(len(context.model_dump_json(by_alias=True)) <= 450_000 for context in contexts)
    assert max(len(context.model_dump_json(by_alias=True)) for context in contexts) < 150_000
    assert all(
        sum(node.node_type == "ARTICLE" for node in context.nodes) == 1
        for context in contexts
        if not context.context_id.endswith(":decision_body")
    )
    assert any(context.context_id.endswith(":decision_body") for context in contexts)


def test_prepare_relation_batch_is_deterministic_and_offline(tmp_path: Path) -> None:
    batch_path = tmp_path / "relation-contexts.jsonl"
    manifest_path = tmp_path / "relation-contexts.manifest.json"
    config_path = tmp_path / "relation-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "1.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "entityCandidatesPath": (
                    "data/graph_extraction/entity-candidates-v3.json"
                ),
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v5-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 16_384,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    first = prepare_relation_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )
    first_bytes = batch_path.read_bytes()
    second = prepare_relation_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )

    assert first == second
    assert batch_path.read_bytes() == first_bytes
    assert first.context_count == 167
    assert first.decision_body_context_count == 3
    assert first.article_context_count == 164
    assert first.batch_sha256 == hashlib.sha256(first_bytes).hexdigest()
    assert first.max_context_characters <= 450_000
    assert first.max_output_tokens == 16_384
    assert manifest_path.is_file()


def test_prepare_relation_batch_rejects_output_outside_artifact_roots(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "unsafe-relation-extraction.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "1.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "entityCandidatesPath": (
                    "data/graph_extraction/entity-candidates-v3.json"
                ),
                "batchPath": "data/processed/relations.jsonl",
                "manifestPath": str(tmp_path / "manifest.json"),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v5-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 16_384,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="approved artifact directories"):
        prepare_relation_extraction_batch(
            config_path=config_path, repository_root=REPO_ROOT
        )
