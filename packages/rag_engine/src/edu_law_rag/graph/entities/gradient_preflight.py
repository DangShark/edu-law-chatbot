"""BOOKRAG_V5_EXPERIMENT: audit legacy sources without relabeling them as raw."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from edu_law_data.schemas import LOCKED_CANONICAL_PATHS
from edu_law_data.tree import validate_tree
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset
from pydantic import Field

from edu_law_rag.graph.entities.extraction import EntityDispositionDecision
from edu_law_rag.graph.entities.runner import ClosedEntityRunReport
from edu_law_rag.graph.relations.runner import RelationExtractionReport
from edu_law_rag.retrieval.contracts import ContractModel


class LegacySourceAudit(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["REEXTRACTION_REQUIRED"] = "REEXTRACTION_REQUIRED"
    clean_tree_sha256: str
    entity_report_sha256: str
    relation_report_sha256: str
    entity_report_tree_sha256: str
    relation_report_tree_sha256: str
    entity_base_canonical_sha256: str
    relation_entity_source_sha256: str
    expected_source_unit_count: int = Field(ge=1)
    ordered_source_node_ids: tuple[str, ...]
    entity_context_count: int = Field(ge=0)
    entity_occurrence_count: int = Field(ge=0)
    covered_by_existing_target_count: int = Field(ge=0)
    missing_entity_description_count: int = Field(ge=0)
    invalid_entity_evidence_count: int = Field(ge=0)
    relation_context_count: int = Field(ge=0)
    relation_occurrence_count: int = Field(ge=0)
    blockers: tuple[str, ...] = Field(min_length=1)


def audit_legacy_sources(
    *,
    tree_bytes: bytes,
    entity_report_bytes: bytes,
    relation_report_bytes: bytes,
) -> LegacySourceAudit:
    """Inspect the closed-coverage legacy formats; this is not a raw-input validator."""
    tree = PublishedCleanTreeDataset.model_validate_json(tree_bytes)
    document_ids = [doc.document_id for doc in tree.documents]
    if len(document_ids) != 3 or set(document_ids) != set(LOCKED_CANONICAL_PATHS):
        raise ValueError("audit requires three locked documents")
    for document in tree.documents:
        validate_tree(document)
    nodes = {node.node_id: node for doc in tree.documents for node in doc.nodes}
    entities = ClosedEntityRunReport.model_validate_json(entity_report_bytes)
    relations = RelationExtractionReport.model_validate_json(relation_report_bytes)
    occurrences = [entity for result in entities.results for entity in result.entities]
    tree_hash = hashlib.sha256(tree_bytes).hexdigest()
    blockers = ["ENTITY_CANONICAL_DEPENDENCY", "ENTITY_DESCRIPTION_NOT_CAPTURED"]
    if entities.clean_tree_sha256 != tree_hash:
        blockers.append("ENTITY_TREE_HASH_MISMATCH")
    if relations.clean_tree_sha256 != tree_hash:
        blockers.append("RELATION_TREE_HASH_MISMATCH")
    blockers.append(
        "RELATION_CANONICAL_ENDPOINTS"
        if relations.canonical_entity_set_sha256
        else "RELATION_CONSOLIDATED_ENDPOINTS"
    )
    if not entities.completed or entities.failed_context_count:
        blockers.append("ENTITY_RUN_INCOMPLETE")
    if not relations.completed or relations.failed_context_count:
        blockers.append("RELATION_RUN_INCOMPLETE")
    invalid_evidence = sum(
        evidence.node_id not in nodes
        or evidence.quote not in nodes[evidence.node_id].normalized_text
        for entity in occurrences
        for evidence in entity.evidence
    )
    if invalid_evidence:
        blockers.append("ENTITY_EVIDENCE_MISMATCH")
    return LegacySourceAudit(
        clean_tree_sha256=tree_hash,
        entity_report_sha256=hashlib.sha256(entity_report_bytes).hexdigest(),
        relation_report_sha256=hashlib.sha256(relation_report_bytes).hexdigest(),
        entity_report_tree_sha256=entities.clean_tree_sha256,
        relation_report_tree_sha256=relations.clean_tree_sha256,
        entity_base_canonical_sha256=entities.canonical_entity_set_sha256,
        relation_entity_source_sha256=relations.entity_source_sha256,
        expected_source_unit_count=len(nodes),
        ordered_source_node_ids=tuple(nodes),
        entity_context_count=entities.successful_context_count,
        entity_occurrence_count=len(occurrences),
        covered_by_existing_target_count=sum(
            disposition.decision is EntityDispositionDecision.COVERED_BY_EXISTING_ENTITY
            for result in entities.results
            for disposition in result.dispositions
        ),
        missing_entity_description_count=len(occurrences),  # Absent in legacy GraphEntity schema.
        invalid_entity_evidence_count=invalid_evidence,
        relation_context_count=relations.successful_context_count,
        relation_occurrence_count=sum(len(result.relations) for result in relations.results),
        blockers=tuple(sorted(blockers)),
    )


def write_legacy_input_audit(repository_root: Path) -> LegacySourceAudit:
    """Write a deterministic diagnostic report; refuse conflicting outputs or escaped paths."""
    root = repository_root.resolve()
    paths = [
        root / "data/processed/clean-tree-v1-1.json",
        root / "data/graph_extraction/entity-full-v4.json",
        root / "data/graph_extraction/relation-full-v4-workload-aware-sequential.json",
        root / "data/reports/graph-v5-input-audit.json",
    ]
    if any(path.resolve() != path for path in paths):
        raise ValueError("audit paths must use their fixed repository locations, without symlinks")
    tree_path, entity_path, relation_path, output_path = paths
    report = audit_legacy_sources(
        tree_bytes=tree_path.read_bytes(),
        entity_report_bytes=entity_path.read_bytes(),
        relation_report_bytes=relation_path.read_bytes(),
    )
    content = (report.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8")
    if output_path.exists():
        if output_path.read_bytes() != content:
            raise FileExistsError("refusing to overwrite a different v5 input audit")
        return report
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("xb") as output:
        output.write(content)
    return report
