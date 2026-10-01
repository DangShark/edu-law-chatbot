import hashlib
from pathlib import Path

import yaml
from edu_law_rag.graph.entities.batch import prepare_closed_entity_extraction_batch

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


def test_prepare_v4_batch_is_deterministic_and_reports_target_coverage(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "entity-contexts-v4.jsonl"
    manifest_path = tmp_path / "entity-contexts-v4.manifest.json"
    config_path = tmp_path / "entity-extraction-v4.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "4.0",
                "cleanTreePath": str(
                    REPO_ROOT / "output/archives/legacy-processed/clean-tree.json"
                ),
                "canonicalEntitySetPath": str(
                    REPO_ROOT / "data/graph_extraction/canonical-entities-v2.json"
                ),
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "smokeReportPath": str(tmp_path / "entity-smoke-v4.json"),
                "smokeContextIds": [],
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "entity-extraction-v4-closed-coverage-deepseek-json",
                "maxTargetsPerContext": 12,
                "maxContextCharacters": 50000,
                "maxOutputTokens": 32768,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    first = prepare_closed_entity_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )
    first_bytes = batch_path.read_bytes()
    second = prepare_closed_entity_extraction_batch(
        config_path=config_path, repository_root=REPO_ROOT
    )

    assert first == second
    assert first.batch_sha256 == hashlib.sha256(first_bytes).hexdigest()
    assert first.provision_target_count == first.concept_target_count
    assert first.provision_context_count > 0
    assert first.concept_context_count > 0
    assert first.max_targets_per_context == 12
    smoke_ids = first.recommended_smoke_context_ids
    assert sum(":provision:" in context_id for context_id in smoke_ids) == 3
    assert sum(":concept:" in context_id for context_id in smoke_ids) == 3
    for document_id in (
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    ):
        assert sum(f":{document_id}:" in context_id for context_id in smoke_ids) == 2
