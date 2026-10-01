import hashlib
import json
from pathlib import Path

from edu_law_rag.graph.models import RelationType, load_entity_graph
from edu_law_rag.graph.publication.builder import TreeMappingArtifact
from edu_law_rag.graph.publication.selective_cleanup import publish_selective_isolate_cleanup

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_publish_selective_cleanup_covers_all_seven_full_isolates(
    tmp_path: Path,
) -> None:
    graph_path = REPO_ROOT / "output/archives/legacy-processed/clean-graph-v4-final.json"
    mapping_path = REPO_ROOT / "output/archives/legacy-processed/entity-tree-mapping-v4-final.json"
    redirects_path = REPO_ROOT / "data/graph_extraction/entity-redirects-v4.json"
    candidates_path = (
        REPO_ROOT / "data/graph_extraction/relation-selective-cleanup-candidates-v4-1.json"
    )
    review_path = REPO_ROOT / "data/graph_extraction/graph-selective-cleanup-review-final-v4-1.json"
    plan_path = tmp_path / "cleanup-plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "sourceGraphSha256": _sha256(graph_path),
                "sourceMappingSha256": _sha256(mapping_path),
                "sourceRedirectsSha256": _sha256(redirects_path),
                "relationCandidatesSha256": _sha256(candidates_path),
                "relationReviewSha256": _sha256(review_path),
                "decisions": [
                    {
                        "entityId": "entity:legal_concept:28077bacce68c9136e51ea2d",
                        "action": "KEEP_RETRIEVAL_ONLY",
                        "reason": (
                            "Khái niệm phạm vi hợp lệ nhưng không có quan hệ ngữ nghĩa trực tiếp."
                        ),
                    },
                    {
                        "entityId": "entity:legal_concept:2d618cd5f37bde980b2817a7",
                        "action": "MERGE",
                        "targetEntityId": "entity:legal_concept:1dfd0850beef5b9ecb54acd8",
                        "reason": "Biến thể đồng nghĩa của Đào tạo chính quy.",
                    },
                    {
                        "entityId": "entity:legal_concept:b319bfd4c360be3dfc12cb13",
                        "action": "KEEP_RETRIEVAL_ONLY",
                        "reason": "Reviewer bác DEFINED_IN vì Điều 7 chỉ liệt kê hình thức.",
                    },
                    {
                        "entityId": "entity:legal_concept:b7fb93f9a7497803d74dd4a4",
                        "action": "RETIRE_NOISE",
                        "reason": "Cụm mô tả dài, không phải khái niệm pháp lý độc lập.",
                    },
                    {
                        "entityId": "entity:legal_concept:bf2b8c967d6f1f6719753f73",
                        "action": "RETIRE_NOISE",
                        "reason": (
                            "Cụm cấu tạo trong điều kiện tuyển sinh, không phải thực thể độc lập."
                        ),
                    },
                    {
                        "entityId": "entity:legal_concept:e0333e67542280716473c845",
                        "action": "ADD_APPROVED_RELATION",
                        "relationId": "relation:regulates:1e5298d1d2c285888c6d1c8f",
                        "reason": "Ngưỡng tín chỉ không đạt được quy định trực tiếp tại Điều 44.",
                    },
                    {
                        "entityId": "entity:legal_concept:f246f697fd3f92d404b9779c",
                        "action": "KEEP_RETRIEVAL_ONLY",
                        "reason": (
                            "Chuẩn ngoài corpus cần cho retrieval nhưng không được "
                            "tạo cạnh ngoại vi."
                        ),
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    graph_output = tmp_path / "clean-graph-v4-1.json"
    mapping_output = tmp_path / "entity-tree-mapping-v4-1.json"
    redirects_output = tmp_path / "entity-redirects-v4-1.json"
    manifest_output = tmp_path / "selective-cleanup-v4-1.manifest.json"

    manifest = publish_selective_isolate_cleanup(
        source_graph_path=graph_path,
        source_mapping_path=mapping_path,
        source_redirects_path=redirects_path,
        relation_candidates_path=candidates_path,
        relation_review_path=review_path,
        cleanup_plan_path=plan_path,
        graph_output_path=graph_output,
        mapping_output_path=mapping_output,
        redirects_output_path=redirects_output,
        manifest_output_path=manifest_output,
        repository_root=REPO_ROOT,
    )

    graph = load_entity_graph(graph_output)
    mapping = TreeMappingArtifact.model_validate_json(mapping_output.read_text(encoding="utf-8"))
    degrees = {entity.entity_id: 0 for entity in graph.entities}
    for relation in graph.relations:
        degrees[relation.source_entity_id] += 1
        degrees[relation.target_entity_id] += 1
    full_isolates = {entity_id for entity_id, degree in degrees.items() if degree == 0}

    assert manifest.source_full_isolate_count == 7
    assert manifest.output_full_isolate_count == 3
    assert manifest.merged_entity_count == 1
    assert manifest.retired_entity_count == 2
    assert manifest.applied_relation_count == 1
    assert full_isolates == {
        "entity:legal_concept:28077bacce68c9136e51ea2d",
        "entity:legal_concept:b319bfd4c360be3dfc12cb13",
        "entity:legal_concept:f246f697fd3f92d404b9779c",
    }
    assert len(graph.entities) == 1664
    assert len(graph.relations) == 2577
    assert mapping.entity_mapping_count == len(graph.entities)
    assert mapping.relation_mapping_count == len(graph.relations)
    assert any(
        relation.relation_id == "relation:regulates:1e5298d1d2c285888c6d1c8f"
        and relation.relation_type is RelationType.REGULATES
        for relation in graph.relations
    )
