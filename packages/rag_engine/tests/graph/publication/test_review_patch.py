import hashlib
import json
from pathlib import Path

import pytest
from edu_law_rag.graph.publication.review_patch import apply_relation_rejections

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").is_file())


def test_rejection_preserves_entities_and_synchronizes_mapping() -> None:
    graph = ROOT / "output/archives/legacy-processed/clean-graph-v4-1.json"
    mapping = ROOT / "output/archives/legacy-processed/entity-tree-mapping-v4-1.json"
    relation_id = "relation:isolate_repair:f69435a42ab8766956c341ef"
    patched, mapped = apply_relation_rejections(
        graph_path=graph,
        mapping_path=mapping,
        expected_graph_sha256=hashlib.sha256(graph.read_bytes()).hexdigest(),
        expected_mapping_sha256=hashlib.sha256(mapping.read_bytes()).hexdigest(),
        rejected_relation_ids=(relation_id,),
    )
    assert len(patched.relations) == 2576
    assert len(patched.entities) == 1664
    assert relation_id not in {r.relation_id for r in patched.relations}
    assert {r.relation_id for r in mapped.relation_mappings} == {
        r.relation_id for r in patched.relations
    }
    assert mapped.entity_mapping_count == 1664
    assert json.loads(graph.read_text(encoding="utf-8"))["relations"]


def test_rejection_fails_closed_on_stale_source() -> None:
    with pytest.raises(ValueError, match="hash"):
        apply_relation_rejections(
            graph_path=ROOT / "output/archives/legacy-processed/clean-graph-v4-1.json",
            mapping_path=ROOT / "output/archives/legacy-processed/entity-tree-mapping-v4-1.json",
            expected_graph_sha256="0" * 64,
            expected_mapping_sha256="0" * 64,
            rejected_relation_ids=("missing",),
        )
