import hashlib
import json
from pathlib import Path

from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    SupportingEvidence,
)
from edu_law_rag.graph.publication.builder import (
    EntityTreeMapping,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.graph.quality.audit import (
    analyze_clean_tree,
    analyze_entity_graph_quality,
    analyze_tree_mapping_quality,
    build_processed_artifact_quality_report,
)


def _tree_payload(*nodes: dict[str, object]) -> dict[str, object]:
    return {
        "schemaVersion": "1.0",
        "status": "PUBLISHED_CLEAN",
        "documents": [
            {
                "documentId": "fixture_document",
                "nodes": list(nodes),
            }
        ],
    }


def _node(
    node_id: str,
    *,
    node_type: str,
    parent_node_id: str | None,
    text: str = "Nội dung",
) -> dict[str, object]:
    return {
        "nodeId": node_id,
        "nodeType": node_type,
        "parentNodeId": parent_node_id,
        "normalizedText": text,
        "reviewStatus": "REVIEWED",
    }


def test_tree_audit_distinguishes_leaf_nodes_from_isolated_nodes() -> None:
    payload = _tree_payload(
        _node("node:fixture", node_type="DOCUMENT", parent_node_id=None),
        _node(
            "node:fixture:part",
            node_type="DOCUMENT_PART",
            parent_node_id="node:fixture",
        ),
        _node(
            "node:fixture:part:article_1",
            node_type="ARTICLE",
            parent_node_id="node:fixture:part",
        ),
    )

    summary = analyze_clean_tree(payload)

    assert summary.document_count == 1
    assert summary.node_count == 3
    assert summary.root_count == 1
    assert summary.weak_component_count == 1
    assert summary.leaf_node_count == 1
    assert summary.isolated_node_count == 0
    assert summary.orphan_node_count == 0
    assert summary.unreachable_node_count == 0
    assert summary.cycle_count == 0
    assert summary.is_structurally_valid is True


def test_tree_audit_reports_orphan_as_unreachable_and_isolated() -> None:
    payload = _tree_payload(
        _node("node:fixture", node_type="DOCUMENT", parent_node_id=None),
        _node(
            "node:fixture:orphan",
            node_type="ARTICLE",
            parent_node_id="node:fixture:missing",
        ),
    )

    summary = analyze_clean_tree(payload)

    assert summary.weak_component_count == 2
    assert summary.isolated_node_count == 2
    assert summary.orphan_node_count == 1
    assert summary.orphan_node_ids == ("node:fixture:orphan",)
    assert summary.unreachable_node_count == 1
    assert summary.unreachable_node_ids == ("node:fixture:orphan",)
    assert summary.is_structurally_valid is False


def _entity(
    entity_id: str,
    entity_type: EntityType,
    canonical_name: str,
    *,
    aliases: tuple[str, ...] = (),
) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        canonical_name=canonical_name,
        aliases=aliases,
        evidence=(SupportingEvidence(node_id="node:fixture", quote="Nội dung"),),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture-model",
        prompt_version="fixture-v1",
    )


def test_graph_audit_separates_full_and_semantic_isolates() -> None:
    document = _entity("entity:document:1", EntityType.DOCUMENT, "Văn bản")
    provision = _entity("entity:provision:1", EntityType.PROVISION, "Điều 1")
    concept = _entity(
        "entity:concept:1",
        EntityType.LEGAL_CONCEPT,
        "Điểm trung bình chung",
        aliases=("GPA",),
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(document, provision, concept),
        relations=(
            GraphRelation(
                relation_id="relation:mapped:1",
                relation_type=RelationType.MAPPED_TO,
                source_entity_id=provision.entity_id,
                target_entity_id=document.entity_id,
                evidence=(SupportingEvidence(node_id="node:fixture", quote="Điều 1"),),
                confidence=1,
                review_status=ReviewStatus.APPROVED,
                model_name="fixture-model",
                prompt_version="fixture-v1",
            ),
        ),
    )

    summary = analyze_entity_graph_quality(graph)

    assert summary.entity_count == 3
    assert summary.relation_count == 1
    assert summary.full_isolated_entity_count == 1
    assert summary.full_isolated_entity_type_counts == {"LEGAL_CONCEPT": 1}
    assert summary.semantic_isolated_entity_count == 3
    assert summary.structural_only_entity_count == 2
    assert summary.structural_only_entity_type_counts == {
        "DOCUMENT": 1,
        "PROVISION": 1,
    }
    assert summary.full_component_size_distribution == (2, 1)
    assert summary.semantic_component_size_distribution == (1, 1, 1)


def test_graph_audit_fails_provision_ownership_when_mapped_to_is_missing() -> None:
    document = _entity("entity:document:1", EntityType.DOCUMENT, "Văn bản").model_copy(
        update={
            "evidence": (
                SupportingEvidence(
                    node_id="node:vnu_qd_3079_2010",
                    quote="Quyết định 3079/QĐ-ĐHQGHN",
                ),
            )
        }
    )
    provision = _entity("entity:provision:1", EntityType.PROVISION, "Điều 1").model_copy(
        update={
            "evidence": (
                SupportingEvidence(
                    node_id="node:vnu_qd_3079_2010:attached_regulation:article_1",
                    quote="Điều 1",
                ),
            )
        }
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(document, provision),
        relations=(),
    )

    summary = analyze_entity_graph_quality(graph)

    assert summary.provision_count == 1
    assert summary.mapped_provision_count == 0
    assert summary.missing_mapped_to_provision_count == 1
    assert summary.missing_mapped_to_provision_ids == (provision.entity_id,)
    assert summary.multiple_mapped_to_provision_count == 0
    assert summary.mismatched_mapped_to_provision_count == 0
    assert summary.is_provision_ownership_complete is False


def test_graph_audit_accepts_exact_document_consistent_mapped_to() -> None:
    document = _entity("entity:document:1", EntityType.DOCUMENT, "Văn bản").model_copy(
        update={
            "evidence": (
                SupportingEvidence(
                    node_id="node:vnu_qd_3079_2010",
                    quote="Quyết định 3079/QĐ-ĐHQGHN",
                ),
            )
        }
    )
    provision = _entity("entity:provision:1", EntityType.PROVISION, "Điều 1").model_copy(
        update={
            "evidence": (
                SupportingEvidence(
                    node_id="node:vnu_qd_3079_2010:attached_regulation:article_1",
                    quote="Điều 1",
                ),
            )
        }
    )
    relation = GraphRelation(
        relation_id="relation:mapped:1",
        relation_type=RelationType.MAPPED_TO,
        source_entity_id=provision.entity_id,
        target_entity_id=document.entity_id,
        evidence=provision.evidence,
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture-model",
        prompt_version="fixture-v1",
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(document, provision),
        relations=(relation,),
    )

    summary = analyze_entity_graph_quality(graph)

    assert summary.mapped_provision_count == 1
    assert summary.missing_mapped_to_provision_count == 0
    assert summary.multiple_mapped_to_provision_count == 0
    assert summary.mismatched_mapped_to_provision_count == 0
    assert summary.is_provision_ownership_complete is True


def test_graph_audit_reports_alias_phrases_shared_by_multiple_entities() -> None:
    first = _entity(
        "entity:concept:1",
        EntityType.LEGAL_CONCEPT,
        "Điểm trung bình chung",
        aliases=("GPA",),
    )
    second = _entity(
        "entity:concept:2",
        EntityType.LEGAL_CONCEPT,
        "Điểm trung bình chung tích lũy",
        aliases=("gpa",),
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(first, second),
        relations=(),
    )

    summary = analyze_entity_graph_quality(graph)

    assert summary.alias_collision_count == 1
    assert summary.entities_in_alias_collisions == 2
    assert summary.alias_collisions[0].normalized_phrase == "gpa"
    assert summary.alias_collisions[0].entity_ids == (
        "entity:concept:1",
        "entity:concept:2",
    )
    assert summary.alias_collisions[0].entity_types == ("LEGAL_CONCEPT",)


def test_mapping_audit_accepts_complete_evidence_grounding() -> None:
    document = _entity("entity:document:1", EntityType.DOCUMENT, "VÄƒn báº£n")
    provision = _entity("entity:provision:1", EntityType.PROVISION, "Äiá»u 1")
    relation = GraphRelation(
        relation_id="relation:mapped:1",
        relation_type=RelationType.MAPPED_TO,
        source_entity_id=provision.entity_id,
        target_entity_id=document.entity_id,
        evidence=(SupportingEvidence(node_id="node:fixture", quote="Äiá»u 1"),),
        confidence=1,
        review_status=ReviewStatus.APPROVED,
        model_name="fixture-model",
        prompt_version="fixture-v1",
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(document, provision),
        relations=(relation,),
    )
    mapping = TreeMappingArtifact(
        clean_tree_sha256="a" * 64,
        entity_mapping_count=2,
        relation_mapping_count=1,
        entity_mappings=(
            EntityTreeMapping(
                entity_id=document.entity_id,
                supporting_node_ids=("node:fixture",),
            ),
            EntityTreeMapping(
                entity_id=provision.entity_id,
                supporting_node_ids=("node:fixture",),
            ),
        ),
        relation_mappings=(
            RelationTreeMapping(
                relation_id=relation.relation_id,
                supporting_node_ids=("node:fixture",),
            ),
        ),
    )

    summary = analyze_tree_mapping_quality(graph, mapping, known_tree_node_ids={"node:fixture"})

    assert summary.unmapped_entity_count == 0
    assert summary.unmapped_relation_count == 0
    assert summary.duplicate_mapping_count == 0
    assert summary.unknown_graph_identity_count == 0
    assert summary.unknown_tree_node_count == 0
    assert summary.evidence_mismatch_count == 0
    assert summary.is_consistent is True


def test_mapping_audit_reports_duplicate_unknown_and_evidence_mismatch() -> None:
    concept = _entity(
        "entity:concept:1",
        EntityType.LEGAL_CONCEPT,
        "Äiá»ƒm trung bÃ¬nh chung",
    )
    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(concept,),
        relations=(),
    )
    mapping = TreeMappingArtifact(
        clean_tree_sha256="a" * 64,
        entity_mapping_count=3,
        relation_mapping_count=0,
        entity_mappings=(
            EntityTreeMapping(
                entity_id=concept.entity_id,
                supporting_node_ids=("node:other",),
            ),
            EntityTreeMapping(
                entity_id=concept.entity_id,
                supporting_node_ids=("node:other",),
            ),
            EntityTreeMapping(
                entity_id="entity:unknown",
                supporting_node_ids=("node:missing",),
            ),
        ),
    )

    summary = analyze_tree_mapping_quality(
        graph, mapping, known_tree_node_ids={"node:fixture", "node:other"}
    )

    assert summary.duplicate_mapping_count == 1
    assert summary.unknown_graph_identity_count == 1
    assert summary.unknown_tree_node_count == 1
    assert summary.evidence_mismatch_count == 1
    assert summary.evidence_mismatch_ids == ("entity:concept:1",)
    assert summary.is_consistent is False


def _write_json(path: Path, payload: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_processed_fixture(repository_root: Path) -> tuple[Path, Path, Path, Path]:
    processed = repository_root / "output/archives/legacy-processed"
    tree_path = processed / "clean-tree.json"
    graph_path = processed / "clean-graph.json"
    mapping_path = processed / "entity-tree-mapping.json"
    manifest_path = processed / "clean-graph.manifest.json"
    document_ids = (
        "vnu_qd_3079_2010",
        "vnu_qd_3626_2022",
        "vnu_qd_5115_2014",
    )
    tree_hash = _write_json(
        tree_path,
        {
            "schemaVersion": "1.0",
            "status": "PUBLISHED_CLEAN",
            "documents": [
                {
                    "documentId": document_id,
                    "nodes": [
                        _node(
                            f"node:{document_id}",
                            node_type="DOCUMENT",
                            parent_node_id=None,
                        )
                    ],
                }
                for document_id in document_ids
            ],
        },
    )
    entity = _entity(
        "entity:document:1",
        EntityType.DOCUMENT,
        "Quy cháº¿ Ä‘Ã o táº¡o",
    ).model_copy(
        update={
            "evidence": (
                SupportingEvidence(
                    node_id="node:vnu_qd_3079_2010",
                    quote="Ná»™i dung",
                ),
            )
        }
    )
    graph = EntityGraph(clean_tree_sha256=tree_hash, entities=(entity,))
    graph_hash = _write_json(graph_path, graph.model_dump(mode="json", by_alias=True))
    mapping = TreeMappingArtifact(
        clean_tree_sha256=tree_hash,
        entity_mapping_count=1,
        relation_mapping_count=0,
        entity_mappings=(
            EntityTreeMapping(
                entity_id=entity.entity_id,
                supporting_node_ids=("node:vnu_qd_3079_2010",),
            ),
        ),
    )
    mapping_hash = _write_json(mapping_path, mapping.model_dump(mode="json", by_alias=True))
    _write_json(
        manifest_path,
        {
            "schemaVersion": "1.0",
            "status": "PUBLISHED_CLEAN",
            "cleanTreeSha256": tree_hash,
            "entityCandidatesSha256": "b" * 64,
            "relationCandidatesSha256": "c" * 64,
            "reviewManifestSha256": "d" * 64,
            "graphSha256": graph_hash,
            "mappingSha256": mapping_hash,
            "unresolvedReportSha256": "e" * 64,
            "documentIds": list(document_ids),
            "entityCandidateCount": 1,
            "relationCandidateCount": 0,
            "approvedEntityCount": 1,
            "approvedRelationCount": 0,
            "unresolvedCount": 0,
        },
    )
    return tree_path, graph_path, mapping_path, manifest_path


def test_processed_artifact_audit_writes_hash_bound_report(tmp_path: Path) -> None:
    paths = _write_processed_fixture(tmp_path)
    report_path = tmp_path / "data/reports/processed-artifact-quality-v1.json"

    report = build_processed_artifact_quality_report(
        clean_tree_path=paths[0],
        graph_path=paths[1],
        mapping_path=paths[2],
        manifest_path=paths[3],
        output_path=report_path,
        repository_root=tmp_path,
    )

    assert report.status == "PASS"
    assert report.tree.is_structurally_valid is True
    assert report.mapping.is_consistent is True
    assert report.integrity.is_consistent is True
    assert report_path.is_file()
    persisted = json.loads(report_path.read_text(encoding="utf-8"))
    assert persisted["hashes"]["cleanTreeSha256"] == report.hashes.clean_tree_sha256


def test_processed_artifact_audit_accepts_published_v2_paths(tmp_path: Path) -> None:
    tree_path, graph_v1, mapping_v1, manifest_v1 = _write_processed_fixture(tmp_path)
    graph_path = graph_v1.with_name("clean-graph-v2.json")
    mapping_path = mapping_v1.with_name("entity-tree-mapping-v2.json")
    manifest_path = manifest_v1.with_name("clean-graph-v2.manifest.json")
    graph_v1.rename(graph_path)
    mapping_v1.rename(mapping_path)
    manifest_v1.rename(manifest_path)

    report = build_processed_artifact_quality_report(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        manifest_path=manifest_path,
        output_path=tmp_path / "data/reports/processed-artifact-quality-v2.json",
        repository_root=tmp_path,
    )

    assert report.status == "PASS"


def test_processed_artifact_audit_accepts_published_v3_paths(tmp_path: Path) -> None:
    tree_path, graph_v1, mapping_v1, manifest_v1 = _write_processed_fixture(tmp_path)
    graph_path = graph_v1.with_name("clean-graph-v3.json")
    mapping_path = mapping_v1.with_name("entity-tree-mapping-v3.json")
    manifest_path = manifest_v1.with_name("clean-graph-v3.manifest.json")
    graph_v1.rename(graph_path)
    mapping_v1.rename(mapping_path)
    manifest_v1.rename(manifest_path)

    report = build_processed_artifact_quality_report(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        manifest_path=manifest_path,
        output_path=tmp_path / "data/reports/processed-artifact-quality-v3.json",
        repository_root=tmp_path,
    )

    assert report.status == "PASS"


def test_processed_artifact_audit_accepts_hash_bound_repaired_v4_paths(
    tmp_path: Path,
) -> None:
    tree_path, graph_v1, mapping_v1, manifest_v1 = _write_processed_fixture(tmp_path)
    graph_path = graph_v1.with_name("clean-graph-v4-repaired.json")
    mapping_path = mapping_v1.with_name("entity-tree-mapping-v4-repaired.json")
    manifest_path = manifest_v1.with_name("isolate-repair-v4.manifest.json")
    graph_v1.rename(graph_path)
    mapping_v1.rename(mapping_path)
    source_manifest = json.loads(manifest_v1.read_text(encoding="utf-8"))
    _write_json(
        manifest_path,
        {
            "schemaVersion": "4.0",
            "status": "PUBLISHED_CLEAN",
            "cleanTreeSha256": source_manifest["cleanTreeSha256"],
            "documentIds": source_manifest["documentIds"],
            "sourceGraphSha256": "a" * 64,
            "sourceMappingSha256": "b" * 64,
            "isolateAuditSha256": "c" * 64,
            "graphSha256": hashlib.sha256(graph_path.read_bytes()).hexdigest(),
            "mappingSha256": hashlib.sha256(mapping_path.read_bytes()).hexdigest(),
            "entityCount": 1,
            "relationCount": 0,
            "appliedRepairCount": 0,
            "appliedCaseIds": [],
        },
    )
    manifest_v1.unlink()

    report = build_processed_artifact_quality_report(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        manifest_path=manifest_path,
        output_path=tmp_path / "data/reports/processed-artifact-quality-v4.json",
        repository_root=tmp_path,
    )

    assert report.status == "PASS"


def test_processed_artifact_audit_accepts_hash_bound_final_v4_paths(
    tmp_path: Path,
) -> None:
    tree_path, graph_v1, mapping_v1, manifest_v1 = _write_processed_fixture(tmp_path)
    graph_path = graph_v1.with_name("clean-graph-v4-final.json")
    mapping_path = mapping_v1.with_name("entity-tree-mapping-v4-final.json")
    manifest_path = manifest_v1.with_name("clean-graph-v4-final.manifest.json")
    graph_v1.rename(graph_path)
    mapping_v1.rename(mapping_path)
    source_manifest = json.loads(manifest_v1.read_text(encoding="utf-8"))
    _write_json(
        manifest_path,
        {
            "schemaVersion": "4.1",
            "status": "PUBLISHED_CLEAN",
            "cleanTreeSha256": source_manifest["cleanTreeSha256"],
            "documentIds": source_manifest["documentIds"],
            "sourceGraphSha256": "a" * 64,
            "sourceMappingSha256": "b" * 64,
            "sourcePublicationManifestSha256": "c" * 64,
            "ownershipCandidatesSha256": "d" * 64,
            "ownershipReviewSha256": "e" * 64,
            "graphSha256": hashlib.sha256(graph_path.read_bytes()).hexdigest(),
            "mappingSha256": hashlib.sha256(mapping_path.read_bytes()).hexdigest(),
            "entityCount": 1,
            "relationCount": 0,
            "appliedOwnershipCount": 1,
            "appliedRelationIds": ["relation:mapped_to:fixture"],
        },
    )
    manifest_v1.unlink()

    report = build_processed_artifact_quality_report(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        manifest_path=manifest_path,
        output_path=tmp_path / "data/reports/processed-artifact-quality-v4.json",
        repository_root=tmp_path,
    )

    assert report.status == "PASS"


def test_processed_artifact_audit_accepts_selective_v4_1_paths(
    tmp_path: Path,
) -> None:
    tree_path, graph_v1, mapping_v1, manifest_v1 = _write_processed_fixture(tmp_path)
    graph_path = graph_v1.with_name("clean-graph-v4-1.json")
    mapping_path = mapping_v1.with_name("entity-tree-mapping-v4-1.json")
    manifest_path = manifest_v1.with_name("selective-isolate-cleanup-v4-1.manifest.json")
    graph_v1.rename(graph_path)
    mapping_v1.rename(mapping_path)
    source_manifest = json.loads(manifest_v1.read_text(encoding="utf-8"))
    _write_json(
        manifest_path,
        {
            "schemaVersion": "1.0",
            "status": "PUBLISHED_CLEAN",
            "cleanTreeSha256": source_manifest["cleanTreeSha256"],
            "documentIds": source_manifest["documentIds"],
            "sourceGraphSha256": "a" * 64,
            "sourceMappingSha256": "b" * 64,
            "sourceRedirectsSha256": "c" * 64,
            "relationCandidatesSha256": "d" * 64,
            "relationReviewSha256": "e" * 64,
            "cleanupPlanSha256": "f" * 64,
            "graphSha256": hashlib.sha256(graph_path.read_bytes()).hexdigest(),
            "mappingSha256": hashlib.sha256(mapping_path.read_bytes()).hexdigest(),
            "redirectsSha256": "1" * 64,
            "sourceFullIsolateCount": 1,
            "outputFullIsolateCount": 1,
            "keptRetrievalOnlyCount": 1,
            "mergedEntityCount": 0,
            "retiredEntityCount": 0,
            "appliedRelationCount": 0,
            "entityCount": 1,
            "relationCount": 0,
            "keptEntityIds": ["entity:document:fixture"],
            "mergedEntityIds": [],
            "retiredEntityIds": [],
            "appliedRelationIds": [],
        },
    )
    manifest_v1.unlink()

    report = build_processed_artifact_quality_report(
        clean_tree_path=tree_path,
        graph_path=graph_path,
        mapping_path=mapping_path,
        manifest_path=manifest_path,
        output_path=tmp_path / "data/reports/processed-artifact-quality-v4-1.json",
        repository_root=tmp_path,
    )

    assert report.status == "PASS"


def test_processed_artifact_audit_fails_on_manifest_count_mismatch(
    tmp_path: Path,
) -> None:
    paths = _write_processed_fixture(tmp_path)
    manifest = json.loads(paths[3].read_text(encoding="utf-8"))
    manifest["approvedEntityCount"] = 2
    _write_json(paths[3], manifest)

    report = build_processed_artifact_quality_report(
        clean_tree_path=paths[0],
        graph_path=paths[1],
        mapping_path=paths[2],
        manifest_path=paths[3],
        output_path=tmp_path / "data/reports/quality.json",
        repository_root=tmp_path,
    )

    assert report.status == "FAIL"
    assert report.integrity.count_mismatch_fields == ("approvedEntityCount",)
    assert report.integrity.is_consistent is False
