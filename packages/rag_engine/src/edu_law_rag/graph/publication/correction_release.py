"""Publish the bounded review correction, preserving historical artifacts byte-for-byte."""

import hashlib
import json
from pathlib import Path

from edu_law_data.candidates import build_tree_candidates
from edu_law_data.source_order import enrich_published_tree_order
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset

from edu_law_rag.graph.models import load_entity_graph
from edu_law_rag.graph.publication.review_patch import (
    ReviewPatchManifest,
    apply_relation_rejections,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, text: str) -> None:
    data = (text + "\n").encode("utf-8")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"refusing to overwrite different artifact: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def publish_review_correction(repository_root: Path) -> ReviewPatchManifest:
    """Reparse current Markdown, prove local-text equality, apply hash-bound rejections."""
    root = repository_root.resolve()
    processed = root / "data/processed"
    legacy = root / "output/archives/legacy-processed"
    old_tree = legacy / "clean-tree.json"
    old_graph = legacy / "clean-graph-v4-1.json"
    old_mapping = legacy / "entity-tree-mapping-v4-1.json"
    review_path = root / "data/graph_extraction/review-correction-v4-2.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if (
        review["reviewMethod"] != "ASSISTANT_SOURCE_REVIEW"
        or _sha(old_tree) != review["sourceTreeSha256"]
    ):
        raise ValueError("review method or source Tree hash mismatch")
    original = PublishedCleanTreeDataset.model_validate_json(old_tree.read_text(encoding="utf-8"))
    relations = {r.relation_id: r for r in load_entity_graph(old_graph).relations}
    for decision in review["decisions"]:
        relation = relations.get(decision["relationId"])
        if decision["action"] != "REJECT" or not decision["reason"] or relation is None:
            raise ValueError("invalid rejection decision")
        if not any(
            e.node_id == decision["nodeId"] and e.quote == decision["quote"]
            for e in relation.evidence
        ):
            raise ValueError("review evidence differs from source relation")
    graph, mapping = apply_relation_rejections(
        graph_path=old_graph,
        mapping_path=old_mapping,
        expected_graph_sha256=review["sourceGraphSha256"],
        expected_mapping_sha256=review["sourceMappingSha256"],
        rejected_relation_ids=tuple(d["relationId"] for d in review["decisions"]),
    )
    if graph.clean_tree_sha256 != _sha(old_tree):
        raise ValueError("graph uses a different source Tree")
    candidate = build_tree_candidates(
        interim_dir=root / "data/interim_markdown",
        candidate_path=root / "tmp/review-correction/candidate-tree.json",
        report_path=root / "tmp/review-correction/candidate-report.json",
    )
    enriched = enrich_published_tree_order(original, candidate)
    tree_path = processed / "clean-tree-v1-1.json"
    _write_new(tree_path, enriched.model_dump_json(by_alias=True, indent=2))
    graph = graph.model_copy(update={"clean_tree_sha256": _sha(tree_path)})
    mapping = mapping.model_copy(update={"clean_tree_sha256": _sha(tree_path)})
    graph_path = processed / "clean-graph-v4-2.json"
    mapping_path = processed / "entity-tree-mapping-v4-2.json"
    _write_new(graph_path, graph.model_dump_json(by_alias=True, indent=2))
    _write_new(mapping_path, mapping.model_dump_json(by_alias=True, indent=2))
    manifest = ReviewPatchManifest(
        clean_tree_sha256=_sha(tree_path),
        source_tree_sha256=_sha(old_tree),
        source_graph_sha256=_sha(old_graph),
        source_mapping_sha256=_sha(old_mapping),
        review_patch_sha256=_sha(review_path),
        graph_sha256=_sha(graph_path),
        mapping_sha256=_sha(mapping_path),
        document_ids=tuple(sorted(d.document_id for d in enriched.documents)),
        entity_count=len(graph.entities),
        relation_count=len(graph.relations),
        rejected_relation_ids=tuple(d["relationId"] for d in review["decisions"]),
    )
    _write_new(
        processed / "review-correction-v4-2.manifest.json",
        manifest.model_dump_json(by_alias=True, indent=2),
    )
    return manifest
