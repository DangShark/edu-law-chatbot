import hashlib
import json
from pathlib import Path

import pytest
import yaml
from edu_law_rag.graph.relations.batch import prepare_relation_extraction_batch
from edu_law_rag.graph.relations.extraction import (
    RelationExtractionContext,
    load_relation_extraction_contexts,
    load_relation_extraction_contexts_v2,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_relation_contexts_cover_chapters_and_unsectioned_decision_bodies() -> None:
    contexts = load_relation_extraction_contexts(
        clean_tree_path=REPO_ROOT / "data/processed/clean-tree.json",
        entity_candidates_path=(REPO_ROOT / "data/graph_extraction/entity-candidates-v3.json"),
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
                "entityCandidatesPath": ("data/graph_extraction/entity-candidates-v3.json"),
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

    first = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
    first_bytes = batch_path.read_bytes()
    second = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)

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
                "entityCandidatesPath": ("data/graph_extraction/entity-candidates-v3.json"),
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
        prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)


def test_v2_relation_contexts_use_only_canonical_entities() -> None:
    contexts = load_relation_extraction_contexts_v2(
        clean_tree_path=REPO_ROOT / "data/processed/clean-tree.json",
        canonical_entity_set_path=(REPO_ROOT / "data/graph_extraction/canonical-entities-v2.json"),
        max_context_characters=450_000,
    )
    redirects = yaml.safe_load(
        (REPO_ROOT / "data/graph_extraction/entity-redirects-v2.json").read_text(encoding="utf-8")
    )
    redirected_ids = {item["sourceEntityId"] for item in redirects["redirects"]}
    entity_ids = {entity.entity_id for context in contexts for entity in context.entities}

    assert len(contexts) == 167
    assert all(len(context.allowed_relation_types) == 6 for context in contexts)
    assert redirected_ids.isdisjoint(entity_ids)


def test_prepare_v2_relation_batch_is_deterministic_and_canonical(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "relation-contexts-v6.jsonl"
    manifest_path = tmp_path / "relation-contexts-v6.manifest.json"
    config_path = tmp_path / "relation-extraction-v2.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v2.json"),
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": ("relation-extraction-v6-canonical-regulates-deepseek-json"),
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    first = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
    first_bytes = batch_path.read_bytes()
    second = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)

    assert first == second
    assert batch_path.read_bytes() == first_bytes
    assert first.context_count == 167
    assert first.max_output_tokens == 65_536


def test_prepare_relation_v4_batch_uses_the_adjudicated_canonical_catalog(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "relation-contexts-v4.jsonl"
    manifest_path = tmp_path / "relation-contexts-v4.manifest.json"
    config_path = tmp_path / "relation-extraction-v4.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v4.json"),
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": ("relation-extraction-v6-canonical-regulates-deepseek-json"),
                "maxContextCharacters": 450_000,
                "maxLocalEntitiesPerContext": 15,
                "maxConceptProvisionPairsPerContext": 24,
                "maxNodesPerContext": 8,
                "maxNodeProvisionProductPerContext": 32,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    manifest = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)

    assert manifest.context_count > 167
    assert (
        manifest.canonical_entity_set_sha256
        == hashlib.sha256(
            (REPO_ROOT / "data/graph_extraction/canonical-entities-v4.json").read_bytes()
        ).hexdigest()
    )
    assert batch_path.is_file()

    contexts = load_relation_extraction_contexts_v2(
        clean_tree_path=REPO_ROOT / "data/processed/clean-tree.json",
        canonical_entity_set_path=(REPO_ROOT / "data/graph_extraction/canonical-entities-v4.json"),
        max_context_characters=450_000,
        max_local_entities_per_context=15,
        max_concept_provision_pairs_per_context=24,
        max_nodes_per_context=8,
        max_node_provision_product_per_context=32,
    )
    assert max(len(context.local_entity_ids) for context in contexts) <= 15
    assert max(len(context.nodes) for context in contexts) <= 8
    assert (
        max(
            len(context.nodes)
            * sum(
                entity.entity_type.value == "PROVISION"
                and entity.entity_id in context.local_entity_ids
                for entity in context.entities
            )
            for context in contexts
        )
        <= 32
    )
    assert (
        max(
            sum(
                entity.entity_type.value == "PROVISION"
                and entity.entity_id in context.local_entity_ids
                for entity in context.entities
            )
            * sum(
                entity.entity_type.value == "LEGAL_CONCEPT"
                and entity.entity_id in context.local_entity_ids
                for entity in context.entities
            )
            for context in contexts
        )
        <= 24
    )
    assert max(len(context.entities) for context in contexts) < 100

    article_44_contexts = tuple(
        context
        for context in contexts
        if context.context_id.startswith(
            "relation-context:vnu_qd_3626_2022:attached_regulation:article_44"
        )
    )
    target_node_id = "node:vnu_qd_3626_2022:attached_regulation:article_36:clause_3"
    canonical = yaml.safe_load(
        (REPO_ROOT / "data/graph_extraction/canonical-entities-v4.json").read_text(encoding="utf-8")
    )
    expected_target_ids = {
        entity["entityId"]
        for entity in canonical["entities"]
        if entity["entityType"] == "PROVISION"
        and any(evidence["nodeId"] == target_node_id for evidence in entity.get("evidence", []))
    }
    assert expected_target_ids
    assert expected_target_ids.issubset(
        {entity.entity_id for context in article_44_contexts for entity in context.entities}
    )

    partitioned_article_5 = tuple(
        context
        for context in contexts
        if context.context_id.startswith(
            "relation-context:vnu_qd_5115_2014:attached_regulation:article_5:part_"
        )
    )
    unpartitioned_article_5 = next(
        context
        for context in load_relation_extraction_contexts_v2(
            clean_tree_path=REPO_ROOT / "data/processed/clean-tree.json",
            canonical_entity_set_path=(
                REPO_ROOT / "data/graph_extraction/canonical-entities-v4.json"
            ),
            max_context_characters=450_000,
        )
        if context.context_id == "relation-context:vnu_qd_5115_2014:attached_regulation:article_5"
    )
    assert len(partitioned_article_5) > 1
    assert set().union(
        *(set(context.local_entity_ids) for context in partitioned_article_5)
    ) == set(unpartitioned_article_5.local_entity_ids)


def test_prepare_v2_relation_repair_batch_has_explicit_target_coverage(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "relation-repair-v1.jsonl"
    manifest_path = tmp_path / "relation-repair-v1.manifest.json"
    config_path = tmp_path / "relation-repair-v1.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v2.json"),
                "sourceGraphPath": "data/processed/clean-graph-v2.json",
                "sourceContextBatchPath": ("data/graph_extraction/relation-contexts-v6.jsonl"),
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v10-coverage-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    manifest = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
    lines = batch_path.read_text(encoding="utf-8").splitlines()

    assert manifest.context_count == len(lines)
    assert (
        manifest.source_graph_sha256
        == hashlib.sha256(
            (REPO_ROOT / "data/processed/clean-graph-v2.json").read_bytes()
        ).hexdigest()
    )
    assert (
        manifest.source_context_batch_sha256
        == hashlib.sha256(
            (REPO_ROOT / "data/graph_extraction/relation-contexts-v6.jsonl").read_bytes()
        ).hexdigest()
    )
    assert all('"auditEntityIds":["entity:' in line for line in lines)


def test_prepare_v4_ownership_repair_targets_only_unmapped_provisions(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "relation-ownership-repair-v4.jsonl"
    manifest_path = tmp_path / "relation-ownership-repair-v4.manifest.json"
    config_path = tmp_path / "relation-ownership-repair-v4.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v4.json"),
                "sourceGraphPath": ("data/processed/clean-graph-v4-repaired.json"),
                "sourceContextBatchPath": ("data/graph_extraction/relation-contexts-v4.jsonl"),
                "repairTargetMode": "MISSING_PROVISION_OWNERSHIP",
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v10-coverage-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    manifest = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
    contexts = tuple(
        RelationExtractionContext.model_validate_json(line)
        for line in batch_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )

    assert manifest.repair_target_mode == "MISSING_PROVISION_OWNERSHIP"
    assert manifest.context_count == 10
    assert all(len(context.audit_entity_ids) == 1 for context in contexts)
    assert all(
        next(
            entity for entity in context.entities if entity.entity_id == context.audit_entity_ids[0]
        ).entity_type.value
        == "PROVISION"
        for context in contexts
    )


def test_prepare_selective_relation_repair_uses_exact_cross_node_cases(
    tmp_path: Path,
) -> None:
    batch_path = tmp_path / "relation-selective-v4-1.jsonl"
    manifest_path = tmp_path / "relation-selective-v4-1.manifest.json"
    cases_path = tmp_path / "relation-selective-cases-v4-1.json"
    config_path = tmp_path / "relation-selective-v4-1.yaml"
    clean_tree_path = REPO_ROOT / "data/processed/clean-tree.json"
    graph_path = REPO_ROOT / "data/processed/clean-graph-v4-final.json"
    cases_path.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "cleanTreeSha256": hashlib.sha256(clean_tree_path.read_bytes()).hexdigest(),
                "sourceGraphSha256": hashlib.sha256(graph_path.read_bytes()).hexdigest(),
                "cases": [
                    {
                        "caseId": "isolate-cleanup:hinh-thuc-dao-tao",
                        "targetEntityId": "entity:legal_concept:b319bfd4c360be3dfc12cb13",
                        "endpointEntityId": "entity:provision:5885675d99cd2f5c880c105b",
                        "nodeIds": [
                            "node:vnu_qd_3079_2010:attached_regulation:article_7",
                            "node:vnu_qd_3079_2010:attached_regulation:article_14",
                        ],
                    },
                    {
                        "caseId": "isolate-cleanup:tin-chi-khong-dat",
                        "targetEntityId": "entity:legal_concept:e0333e67542280716473c845",
                        "endpointEntityId": "entity:provision:bbeb105122fe1927b305a065",
                        "nodeIds": [
                            "node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_c"
                        ],
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v4.json"),
                "sourceGraphPath": "data/processed/clean-graph-v4-final.json",
                "selectiveRepairCasesPath": str(cases_path),
                "repairTargetMode": "SELECTIVE_CASES",
                "batchPath": str(batch_path),
                "manifestPath": str(manifest_path),
                "fullReportPath": str(tmp_path / "relation-selective-full-v4-1.json"),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v10-coverage-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    manifest = prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
    contexts = tuple(
        RelationExtractionContext.model_validate_json(line)
        for line in batch_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )

    assert manifest.repair_target_mode == "SELECTIVE_CASES"
    assert (
        manifest.selective_repair_cases_sha256
        == hashlib.sha256(cases_path.read_bytes()).hexdigest()
    )
    assert manifest.context_count == 2
    assert {context.audit_entity_ids for context in contexts} == {
        ("entity:legal_concept:b319bfd4c360be3dfc12cb13",),
        ("entity:legal_concept:e0333e67542280716473c845",),
    }
    assert {node.node_id for context in contexts for node in context.nodes} == {
        "node:vnu_qd_3079_2010:attached_regulation:article_7",
        "node:vnu_qd_3079_2010:attached_regulation:article_14",
        "node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_c",
    }


def test_selective_relation_repair_rejects_hash_drift(tmp_path: Path) -> None:
    cases_path = tmp_path / "invalid-selective-cases.json"
    config_path = tmp_path / "invalid-selective-config.yaml"
    cases_path.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "cleanTreeSha256": "0" * 64,
                "sourceGraphSha256": "0" * 64,
                "cases": [
                    {
                        "caseId": "isolate-cleanup:invalid",
                        "targetEntityId": "entity:legal_concept:b319bfd4c360be3dfc12cb13",
                        "endpointEntityId": "entity:provision:5885675d99cd2f5c880c105b",
                        "nodeIds": ["node:vnu_qd_3079_2010:attached_regulation:article_7"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    config_path.write_text(
        yaml.safe_dump(
            {
                "schemaVersion": "2.0",
                "cleanTreePath": "data/processed/clean-tree.json",
                "canonicalEntitySetPath": ("data/graph_extraction/canonical-entities-v4.json"),
                "sourceGraphPath": "data/processed/clean-graph-v4-final.json",
                "selectiveRepairCasesPath": str(cases_path),
                "repairTargetMode": "SELECTIVE_CASES",
                "batchPath": str(tmp_path / "batch.jsonl"),
                "manifestPath": str(tmp_path / "manifest.json"),
                "fullReportPath": str(tmp_path / "report.json"),
                "provider": "FPT_MARKETPLACE",
                "model": "DeepSeek-V4-Flash",
                "promptVersion": "relation-extraction-v10-coverage-deepseek-json",
                "maxContextCharacters": 450_000,
                "maxOutputTokens": 65_536,
                "timeoutSeconds": 600,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="hashes do not match"):
        prepare_relation_extraction_batch(config_path=config_path, repository_root=REPO_ROOT)
