"""BOOKRAG_V5_EXPERIMENT: loss-audited relation remap and UNREVIEWED graph/mapping.

This is not a clean publisher. No model proposal or deterministic check grants
semantic approval; final review/ownership/isolate/REGULATES gates still apply.
"""

from __future__ import annotations

import hashlib
from typing import Literal

from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset

from edu_law_rag.graph.entities.gradient_contracts import (
    RawExtractionArtifact,
    RawRelationMention,
    validate_raw_input,
)
from edu_law_rag.graph.entities.gradient_state import GradientState
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    GraphEntity,
    GraphRelation,
    RelationType,
    SupportingEvidence,
    is_traversable_relation,
)
from edu_law_rag.graph.publication.builder import (
    EntityTreeMapping,
    RelationTreeMapping,
    TreeMappingArtifact,
)
from edu_law_rag.retrieval.contracts import ContractModel


class RelationLineage(ContractModel):
    raw_relation_id: str
    canonical_relation_id: str | None
    disposition: Literal["REMAPPED", "SELF_LOOP_AFTER_ER"]


class GradientCandidateBundle(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    review_status: Literal["UNREVIEWED"] = "UNREVIEWED"
    raw_input_sha256: str
    er_state_sha256: str
    graph: EntityGraph
    mapping: TreeMappingArtifact
    relation_lineage: tuple[RelationLineage, ...]
    pending_isolate_entity_ids: tuple[str, ...]


def _evidence_key(evidence: tuple[SupportingEvidence, ...]) -> set[tuple[str, str]]:
    return {(e.node_id, e.quote) for e in evidence}


def build_gradient_candidate(
    *,
    tree_bytes: bytes,
    raw_bytes: bytes,
    state: GradientState,
) -> GradientCandidateBundle:
    manifest = validate_raw_input(tree_bytes=tree_bytes, raw_bytes=raw_bytes)
    raw = RawExtractionArtifact.model_validate_json(raw_bytes)
    state = GradientState.model_validate(state.model_dump())
    if state.completed_context_ids != tuple(u.context_id for u in raw.units):
        raise ValueError("ER context coverage/order mismatch")
    raw_mentions = {e.mention_id: e for u in raw.units for e in u.entities}
    if set(raw_mentions) != set(state.mention_redirects):
        raise ValueError("ER mention coverage mismatch")
    tree = PublishedCleanTreeDataset.model_validate_json(tree_bytes)
    node_documents = {n.node_id: n.document_id for d in tree.documents for n in d.nodes}
    for entity in state.entities:
        original_mentions = tuple(raw_mentions[m] for m in entity.mention_ids)
        expected_evidence = {
            pair for mention in original_mentions for pair in _evidence_key(mention.evidence)
        }
        if _evidence_key(entity.evidence) != expected_evidence:
            raise ValueError("ER evidence union differs from raw provenance")
        if any(mention.entity_type is not entity.entity_type for mention in original_mentions):
            raise ValueError("ER changed entity type")
        if {node_documents[n] for n, _ in expected_evidence} != {entity.document_id}:
            raise ValueError("ER changed document ownership")
        if entity.descriptions != tuple(mention.description for mention in original_mentions):
            raise ValueError("ER must retain original description lineage")
        if entity.confidence != min(mention.confidence for mention in original_mentions):
            raise ValueError("ER confidence must preserve conservative minimum")
    grouped: dict[tuple[RelationType, str, str], list[RawRelationMention]] = {}
    lineage: list[RelationLineage] = []
    for unit in raw.units:
        for relation in unit.relations:
            source = state.mention_redirects[relation.source_mention_id]
            target = state.mention_redirects[relation.target_mention_id]
            if source == target:
                lineage.append(
                    RelationLineage(
                        raw_relation_id=relation.relation_id,
                        canonical_relation_id=None,
                        disposition="SELF_LOOP_AFTER_ER",
                    )
                )
                continue
            grouped.setdefault((relation.relation_type, source, target), []).append(relation)
    relations = []
    for (kind, source, target), original_relations in grouped.items():
        key = f"{kind.value}\0{source}\0{target}"
        identity = "relation:v5:" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
        evidence = {
            (item.node_id, item.quote): item
            for relation in original_relations
            for item in relation.evidence
        }
        relations.append(
            GraphRelation(
                relation_id=identity,
                relation_type=kind,
                source_entity_id=source,
                target_entity_id=target,
                evidence=tuple(evidence.values()),
                confidence=min(relation.confidence for relation in original_relations),
                model_name=raw.model_name,
                prompt_version=raw.prompt_version,
            )
        )
        lineage.extend(
            RelationLineage(
                raw_relation_id=r.relation_id,
                canonical_relation_id=identity,
                disposition="REMAPPED",
            )
            for r in original_relations
        )
    connected = {
        endpoint
        for r in relations
        if is_traversable_relation(r.relation_type)
        for endpoint in (r.source_entity_id, r.target_entity_id)
    }
    entities = tuple(
        GraphEntity(
            entity_id=e.entity_id,
            entity_type=e.entity_type,
            canonical_name=e.canonical_name,
            aliases=e.aliases,
            evidence=e.evidence,
            confidence=e.confidence,
            model_name=raw.model_name,
            prompt_version=raw.prompt_version + "+gradient-er-v5",
            participation_status=(
                EntityParticipationStatus.SEMANTIC_CONNECTED
                if e.entity_id in connected
                else EntityParticipationStatus.RETRIEVAL_ONLY
            ),
        )
        for e in state.entities
    )
    graph = EntityGraph(
        schema_version="5.0",
        clean_tree_sha256=manifest.clean_tree_sha256,
        entities=entities,
        relations=tuple(relations),
    )
    mapping = TreeMappingArtifact(
        schema_version="5.0",
        clean_tree_sha256=manifest.clean_tree_sha256,
        entity_mapping_count=len(entities),
        relation_mapping_count=len(relations),
        entity_mappings=tuple(
            EntityTreeMapping(
                entity_id=e.entity_id,
                supporting_node_ids=tuple(dict.fromkeys(i.node_id for i in e.evidence)),
            )
            for e in entities
        ),
        relation_mappings=tuple(
            RelationTreeMapping(
                relation_id=r.relation_id,
                supporting_node_ids=tuple(dict.fromkeys(i.node_id for i in r.evidence)),
            )
            for r in relations
        ),
    )
    return GradientCandidateBundle(
        raw_input_sha256=manifest.raw_input_sha256,
        er_state_sha256=hashlib.sha256(
            state.model_dump_json(by_alias=True).encode("utf-8")
        ).hexdigest(),
        graph=graph,
        mapping=mapping,
        relation_lineage=tuple(sorted(lineage, key=lambda r: r.raw_relation_id)),
        pending_isolate_entity_ids=tuple(
            e.entity_id for e in entities if e.entity_id not in connected
        ),
    )
