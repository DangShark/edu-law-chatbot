"""BOOKRAG_V5_EXPERIMENT: pre-ER boundary, not a canonical publisher (ADR-0023)."""

from __future__ import annotations

import hashlib
from typing import Literal

from edu_law_data.schemas import LOCKED_CANONICAL_PATHS, LegalNode, NodeType
from edu_law_data.tree import validate_tree
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset
from pydantic import Field

from edu_law_rag.graph.models import (
    EntityType,
    RelationType,
    SupportingEvidence,
    relation_endpoint_types,
)
from edu_law_rag.retrieval.contracts import ContractModel

SHA256_PATTERN = r"^[0-9a-f]{64}$"


class RawEntityMention(ContractModel):
    mention_id: str = Field(min_length=1, max_length=512)
    entity_type: EntityType
    name: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1, max_length=10_000)
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)


class RawRelationMention(ContractModel):
    relation_id: str = Field(min_length=1, max_length=512)
    relation_type: RelationType
    source_mention_id: str = Field(min_length=1, max_length=512)
    target_mention_id: str = Field(min_length=1, max_length=512)
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    evidence: tuple[SupportingEvidence, ...] = Field(min_length=1)


class RawSourceUnit(ContractModel):
    context_id: str = Field(min_length=1, max_length=512)
    source_node_id: str = Field(min_length=1, max_length=512)
    response_sha256: str = Field(pattern=SHA256_PATTERN)
    entity_disposition: Literal["EXTRACTED", "NO_ENTITY_REQUIRED"]
    relation_disposition: Literal["EXTRACTED", "NO_RELATION_REQUIRED"]
    reason: str = Field(min_length=1, max_length=2_000)
    entities: tuple[RawEntityMention, ...] = ()
    relations: tuple[RawRelationMention, ...] = ()


class RawExtractionArtifact(ContractModel):
    schema_version: Literal["5.0"]
    stage: Literal["RAW_EXTRACTION"]
    review_status: Literal["UNREVIEWED"] = "UNREVIEWED"
    clean_tree_sha256: str = Field(pattern=SHA256_PATTERN)
    config_sha256: str = Field(pattern=SHA256_PATTERN)
    model_name: Literal["DeepSeek-V4-Flash", "deepseek-flash"]
    prompt_version: str = Field(min_length=1, max_length=200)
    units: tuple[RawSourceUnit, ...] = Field(min_length=1)


class RawInputManifest(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["VALIDATED_RAW_INPUT"] = "VALIDATED_RAW_INPUT"
    review_status: Literal["UNREVIEWED"] = "UNREVIEWED"
    clean_tree_sha256: str = Field(pattern=SHA256_PATTERN)
    raw_input_sha256: str = Field(pattern=SHA256_PATTERN)
    config_sha256: str = Field(pattern=SHA256_PATTERN)
    document_ids: tuple[str, ...]
    ordered_source_node_ids: tuple[str, ...]
    source_unit_count: int = Field(ge=1)
    entity_mention_count: int = Field(ge=0)
    relation_mention_count: int = Field(ge=0)


def _validate_evidence(evidence: tuple[SupportingEvidence, ...], node: LegalNode) -> None:
    identities = [(item.node_id, item.quote) for item in evidence]
    if len(identities) != len(set(identities)):
        raise ValueError("duplicate evidence")
    for item in evidence:
        if item.node_id != node.node_id:
            raise ValueError("evidence must reference its exact origin node")
        if not item.quote.strip() or item.quote not in node.normalized_text:
            raise ValueError("evidence quote must occur verbatim in origin node")


def validate_raw_input(*, tree_bytes: bytes, raw_bytes: bytes) -> RawInputManifest:
    """Validate complete raw coverage and provenance; never grant semantic approval.

    Hashes bind caller-supplied bytes. Response/config hashes record provenance;
    the extraction runner must also verify their referenced files before ER.
    """
    tree = PublishedCleanTreeDataset.model_validate_json(tree_bytes)
    raw = RawExtractionArtifact.model_validate_json(raw_bytes)
    tree_hash = hashlib.sha256(tree_bytes).hexdigest()
    if raw.clean_tree_sha256 != tree_hash:
        raise ValueError("raw input tree hash mismatch")
    document_ids = tuple(document.document_id for document in tree.documents)
    if len(document_ids) != 3 or set(document_ids) != set(LOCKED_CANONICAL_PATHS):
        raise ValueError("raw input requires the three locked documents")
    for document in tree.documents:
        validate_tree(document)
    nodes = {node.node_id: node for doc in tree.documents for node in doc.nodes}
    expected = tuple(nodes)
    if tuple(unit.source_node_id for unit in raw.units) != expected:
        raise ValueError("raw source coverage/order differs from the clean tree")
    context_ids = [unit.context_id for unit in raw.units]
    if len(context_ids) != len(set(context_ids)):
        raise ValueError("duplicate context ID")

    entities: dict[str, tuple[RawEntityMention, LegalNode]] = {}
    for unit in raw.units:
        node = nodes[unit.source_node_id]
        if bool(unit.entities) != (unit.entity_disposition == "EXTRACTED"):
            raise ValueError("entity disposition must match unit entities")
        if bool(unit.relations) != (unit.relation_disposition == "EXTRACTED"):
            raise ValueError("relation disposition must match unit relations")
        for entity in unit.entities:
            if entity.mention_id in entities:
                raise ValueError("duplicate mention ID")
            _validate_evidence(entity.evidence, node)
            if (
                entity.entity_type is EntityType.DOCUMENT
                and node.node_type is not NodeType.DOCUMENT
            ):
                raise ValueError("DOCUMENT mention must originate at document root")
            if entity.entity_type is EntityType.PROVISION and node.node_type not in {
                NodeType.ARTICLE,
                NodeType.CLAUSE,
                NodeType.POINT,
            }:
                raise ValueError("PROVISION mention must originate at a legal provision node")
            entities[entity.mention_id] = (entity, node)

    relation_ids: set[str] = set()
    for unit in raw.units:
        node = nodes[unit.source_node_id]
        for relation in unit.relations:
            if relation.relation_id in relation_ids:
                raise ValueError("duplicate relation ID")
            relation_ids.add(relation.relation_id)
            _validate_evidence(relation.evidence, node)
            if (
                relation.source_mention_id not in entities
                or relation.target_mention_id not in entities
            ):
                raise ValueError("relation endpoint must reference a raw mention")
            source, source_node = entities[relation.source_mention_id]
            target, target_node = entities[relation.target_mention_id]
            if relation.source_mention_id == relation.target_mention_id:
                raise ValueError("relation endpoint cannot self-reference")
            if (source.entity_type, target.entity_type) != relation_endpoint_types(
                relation.relation_type
            ):
                raise ValueError("relation endpoint type mismatch")
            if source_node.document_id != node.document_id:
                raise ValueError("relation origin must belong to source endpoint document")
            if (
                relation.relation_type is not RelationType.SUPERSEDES
                and source_node.document_id != target_node.document_id
            ):
                raise ValueError("relation cannot cross document boundary")
    return RawInputManifest(
        clean_tree_sha256=tree_hash,
        raw_input_sha256=hashlib.sha256(raw_bytes).hexdigest(),
        config_sha256=raw.config_sha256,
        document_ids=document_ids,
        ordered_source_node_ids=expected,
        source_unit_count=len(raw.units),
        entity_mention_count=len(entities),
        relation_mention_count=len(relation_ids),
    )
