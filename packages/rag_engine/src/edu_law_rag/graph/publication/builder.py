from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet, EntityRedirectMap
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityParticipationStatus,
    EntityType,
    GraphEntity,
    GraphRelation,
    RelationType,
    ReviewStatus,
    is_traversable_relation,
    load_entity_graph,
    relation_endpoint_types,
    write_entity_graph,
)
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.graph.relations.extraction import (
    RelationAuditDisposition,
    RelationDispositionDecision,
)
from edu_law_rag.graph.relations.runner import RelationExtractionReport
from edu_law_rag.retrieval.contracts import ContractModel

EXPECTED_DOCUMENT_IDS = (
    "vnu_qd_3079_2010",
    "vnu_qd_3626_2022",
    "vnu_qd_5115_2014",
)


class CandidateKind(StrEnum):
    ENTITY = "ENTITY"
    RELATION = "RELATION"


class DecisionStatus(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class CandidateDecision(ContractModel):
    candidate_kind: CandidateKind
    candidate_id: str = Field(min_length=1)
    decision: DecisionStatus
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)


class GraphReviewManifest(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assistant_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_overrides_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    assistant_model_names: tuple[str, ...] = Field(min_length=1)
    assistant_prompt_version: str = Field(min_length=1)
    review_method: Literal["LLM_ASSISTED_HUMAN_PROXY"] = "LLM_ASSISTED_HUMAN_PROXY"
    review_policy_version: str = Field(min_length=1)
    reviewer: str = Field(min_length=1)
    decisions: tuple[CandidateDecision, ...] = Field(min_length=1)

    @property
    def entity_source_sha256(self) -> str:
        value = self.canonical_entity_set_sha256 or self.entity_candidates_sha256
        if value is None:
            raise ValueError("review manifest requires one entity source hash")
        return value

    @model_validator(mode="after")
    def validate_decision_identity(self) -> Self:
        has_candidates = self.entity_candidates_sha256 is not None
        has_canonical = self.canonical_entity_set_sha256 is not None
        if has_candidates == has_canonical:
            raise ValueError("review manifest requires exactly one entity source hash")
        if self.schema_version == "1.0" and not has_candidates:
            raise ValueError("review manifest v1 requires entityCandidatesSha256")
        if self.schema_version == "2.0" and not has_canonical:
            raise ValueError("review manifest v2 requires canonicalEntitySetSha256")
        identities = [
            (decision.candidate_kind.value, decision.candidate_id) for decision in self.decisions
        ]
        if identities != sorted(identities) or len(identities) != len(set(identities)):
            raise ValueError("review decisions must have unique and sorted identities")
        return self


def validate_review_coverage(
    manifest: GraphReviewManifest,
    *,
    entity_candidate_ids: set[str],
    relation_candidate_ids: set[str],
) -> None:
    actual_entities = {
        decision.candidate_id
        for decision in manifest.decisions
        if decision.candidate_kind is CandidateKind.ENTITY
    }
    actual_relations = {
        decision.candidate_id
        for decision in manifest.decisions
        if decision.candidate_kind is CandidateKind.RELATION
    }
    if actual_entities != entity_candidate_ids or actual_relations != relation_candidate_ids:
        raise ValueError("review manifest must provide full candidate coverage")


class EntityTreeMapping(ContractModel):
    entity_id: str = Field(min_length=1)
    supporting_node_ids: tuple[str, ...] = Field(min_length=1)


class RelationTreeMapping(ContractModel):
    relation_id: str = Field(min_length=1)
    supporting_node_ids: tuple[str, ...] = Field(min_length=1)


class TreeMappingArtifact(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_mapping_count: int = Field(ge=0)
    relation_mapping_count: int = Field(ge=0)
    entity_mappings: tuple[EntityTreeMapping, ...] = ()
    relation_mappings: tuple[RelationTreeMapping, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.entity_mapping_count != len(self.entity_mappings):
            raise ValueError("entityMappingCount does not match entityMappings")
        if self.relation_mapping_count != len(self.relation_mappings):
            raise ValueError("relationMappingCount does not match relationMappings")
        return self


class UnresolvedCandidate(ContractModel):
    candidate_kind: CandidateKind
    candidate_id: str = Field(min_length=1)
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,79}$")
    reason: str = Field(min_length=1, max_length=1_000)


class GraphUnresolvedReport(ContractModel):
    schema_version: str = "1.0"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    unresolved_count: int = Field(ge=0)
    items: tuple[UnresolvedCandidate, ...] = ()

    @model_validator(mode="after")
    def validate_count(self) -> Self:
        if self.unresolved_count != len(self.items):
            raise ValueError("unresolvedCount does not match items")
        return self


class GraphBuildManifest(ContractModel):
    schema_version: str = "1.0"
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    identity_source_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    entity_candidates_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    canonical_entity_set_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    entity_redirects_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    regulates_precision_review_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_unresolved_report_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    repair_extraction_report_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    repair_disposition_report_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    unresolved_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    entity_candidate_count: int = Field(ge=0)
    relation_candidate_count: int = Field(ge=0)
    approved_entity_count: int = Field(ge=0)
    approved_relation_count: int = Field(ge=0)
    unresolved_count: int = Field(ge=0)
    semantic_connected_entity_count: int | None = Field(default=None, ge=0)
    retrieval_only_entity_count: int | None = Field(default=None, ge=0)
    merged_entity_count: int | None = Field(default=None, ge=0)
    rejected_entity_count: int | None = Field(default=None, ge=0)
    base_relation_count: int | None = Field(default=None, ge=0)
    added_relation_count: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_corpus(self) -> Self:
        if self.document_ids != EXPECTED_DOCUMENT_IDS:
            raise ValueError("graph manifest must contain the three locked documents")
        has_candidates = self.entity_candidates_sha256 is not None
        has_canonical = self.canonical_entity_set_sha256 is not None
        if has_candidates == has_canonical:
            raise ValueError("graph manifest requires exactly one entity source hash")
        if self.schema_version == "1.0":
            if (
                not has_candidates
                or self.source_graph_sha256 is not None
                or self.identity_source_manifest_sha256 is not None
                or self.entity_redirects_sha256 is not None
            ):
                raise ValueError("graph manifest v1 requires entity candidates only")
        elif self.schema_version == "2.0":
            if (
                not has_canonical
                or self.source_graph_sha256 is None
                or self.identity_source_manifest_sha256 is not None
                or self.entity_redirects_sha256 is None
                or self.regulates_precision_review_sha256 is None
                or self.semantic_connected_entity_count is None
                or self.retrieval_only_entity_count is None
                or self.merged_entity_count is None
                or self.rejected_entity_count is None
            ):
                raise ValueError("graph manifest v2 requires disposition provenance")
            if (
                self.semantic_connected_entity_count + self.retrieval_only_entity_count
                != self.approved_entity_count
            ):
                raise ValueError("graph v2 active participation counts do not match entities")
        elif self.schema_version == "3.0":
            if (
                not has_canonical
                or self.source_graph_sha256 is None
                or self.identity_source_manifest_sha256 is not None
                or self.source_mapping_sha256 is None
                or self.source_unresolved_report_sha256 is None
                or self.repair_extraction_report_sha256 is None
                or self.repair_disposition_report_sha256 is None
                or self.semantic_connected_entity_count is None
                or self.retrieval_only_entity_count is None
                or self.base_relation_count is None
                or self.added_relation_count is None
            ):
                raise ValueError("graph manifest v3 requires repair provenance")
            if self.entity_redirects_sha256 is not None:
                raise ValueError("graph manifest v3 must not repeat v2 redirect provenance")
            if (
                self.semantic_connected_entity_count + self.retrieval_only_entity_count
                != self.approved_entity_count
            ):
                raise ValueError("graph v3 participation counts do not match entities")
            if self.base_relation_count + self.added_relation_count != self.approved_relation_count:
                raise ValueError("graph v3 relation counts do not match published relations")
        elif self.schema_version == "4.0":
            if (
                not has_canonical
                or self.source_graph_sha256 is None
                or self.identity_source_manifest_sha256 is None
                or self.entity_redirects_sha256 is None
                or self.regulates_precision_review_sha256 is None
                or self.semantic_connected_entity_count is None
                or self.retrieval_only_entity_count is None
                or self.merged_entity_count is None
                or self.rejected_entity_count is None
            ):
                raise ValueError("graph manifest v4 requires identity disposition provenance")
            if (
                self.semantic_connected_entity_count + self.retrieval_only_entity_count
                != self.approved_entity_count
            ):
                raise ValueError("graph v4 active participation counts do not match entities")
        else:
            raise ValueError("graph manifest schema version is not supported")
        return self


class RelationRepairDispositionRecord(ContractModel):
    context_id: str = Field(min_length=1)
    disposition: RelationAuditDisposition
    proposed_relation_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_relation_presence(self) -> Self:
        has_relations = bool(self.proposed_relation_ids)
        if (
            self.disposition.decision is RelationDispositionDecision.PROPOSED_RELATION
        ) != has_relations:
            raise ValueError("repair disposition and proposed relation IDs disagree")
        if self.proposed_relation_ids != tuple(sorted(set(self.proposed_relation_ids))):
            raise ValueError("proposed repair relation IDs must be unique and sorted")
        return self


class RelationRepairDispositionReport(ContractModel):
    schema_version: str = "1.0"
    extraction_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_context_count: int = Field(ge=1)
    disposition_count: int = Field(ge=1)
    proposed_relation_count: int = Field(ge=0)
    no_valid_relation_count: int = Field(ge=0)
    entity_review_count: int = Field(ge=0)
    records: tuple[RelationRepairDispositionRecord, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_coverage(self) -> Self:
        if self.disposition_count != len(self.records):
            raise ValueError("repair dispositionCount does not match records")
        context_ids = [record.context_id for record in self.records]
        if context_ids != sorted(context_ids) or len(context_ids) != len(set(context_ids)):
            raise ValueError("repair disposition contexts must be unique and sorted")
        counts = {
            decision: sum(record.disposition.decision is decision for record in self.records)
            for decision in RelationDispositionDecision
        }
        if (
            self.proposed_relation_count != counts[RelationDispositionDecision.PROPOSED_RELATION]
            or self.no_valid_relation_count != counts[RelationDispositionDecision.NO_VALID_RELATION]
            or self.entity_review_count != counts[RelationDispositionDecision.ENTITY_REVIEW]
        ):
            raise ValueError("repair disposition decision counts do not match records")
        return self


class GraphBuildResult(ContractModel):
    graph: EntityGraph
    mapping: TreeMappingArtifact
    unresolved: GraphUnresolvedReport
    manifest: GraphBuildManifest
    repair_dispositions: RelationRepairDispositionReport | None = None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_contract(path: Path, value: ContractModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        value.model_dump_json(indent=2, by_alias=True, exclude_none=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _assert_artifact_paths(
    *, repository_root: Path, source_paths: tuple[Path, ...], output_paths: tuple[Path, ...]
) -> None:
    graph_source = (repository_root / "data/graph_extraction").resolve()
    processed = (repository_root / "data/processed").resolve()
    legacy_processed = (repository_root / "output/archives/legacy-processed").resolve()
    reports = (repository_root / "data/reports").resolve()
    temporary = (repository_root / "tmp").resolve()
    clean_tree = (repository_root / "output/archives/legacy-processed/clean-tree.json").resolve()
    if source_paths[0] != clean_tree:
        raise ValueError("graph build requires the published clean Tree path")
    if any(
        not (
            path.is_relative_to(graph_source)
            or path.is_relative_to(reports)
            or path.is_relative_to(temporary)
        )
        for path in source_paths[1:]
    ):
        raise ValueError("graph build inputs must use approved artifact directories")
    if any(
        not (
            path.is_relative_to(processed)
            or path.is_relative_to(legacy_processed)
            or path.is_relative_to(reports)
            or path.is_relative_to(temporary)
        )
        for path in output_paths
    ):
        raise ValueError("graph build outputs must use approved artifact directories")
    if len(set(output_paths)) != len(output_paths):
        raise ValueError("graph build output paths must be distinct")


def _load_tree(path: Path) -> tuple[dict[str, dict[str, Any]], tuple[str, ...]]:
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("graph build requires a PUBLISHED_CLEAN tree")
    documents = payload.get("documents")
    if not isinstance(documents, list):
        raise ValueError("clean Tree documents must be a list")
    document_ids = tuple(sorted(str(document.get("documentId")) for document in documents))
    if document_ids != EXPECTED_DOCUMENT_IDS:
        raise ValueError("clean Tree must contain the three locked documents")
    nodes: dict[str, dict[str, Any]] = {}
    for document in documents:
        for node in document.get("nodes", []):
            node_id = node.get("nodeId")
            if not isinstance(node_id, str) or node_id in nodes:
                raise ValueError("clean Tree node IDs must be present and unique")
            nodes[node_id] = node
    return nodes, document_ids


def _validate_evidence(
    candidate: GraphEntity | GraphRelation, nodes: dict[str, dict[str, Any]]
) -> tuple[str, ...]:
    node_ids: set[str] = set()
    for evidence in candidate.evidence:
        node = nodes.get(evidence.node_id)
        if node is None:
            raise ValueError("candidate evidence references an unknown tree node")
        normalized_text = node.get("normalizedText")
        if not isinstance(normalized_text, str) or evidence.quote not in normalized_text:
            raise ValueError("candidate evidence is not verbatim in the clean Tree")
        node_ids.add(evidence.node_id)
    return tuple(sorted(node_ids))


def _validate_relation_policy(
    relation: GraphRelation, entities_by_id: dict[str, GraphEntity]
) -> None:
    source = entities_by_id.get(relation.source_entity_id)
    target = entities_by_id.get(relation.target_entity_id)
    if source is None or target is None:
        raise ValueError("relation endpoint must reference an entity candidate")
    expected = relation_endpoint_types(relation.relation_type)
    if (source.entity_type, target.entity_type) != expected:
        raise ValueError("relation endpoints violate the locked ontology")
    if source.entity_id == target.entity_id:
        raise ValueError("reviewed graph cannot contain self-loop relations")


def _build_graph_from_canonical(
    *,
    clean_tree_path: Path,
    source_graph_path: Path,
    canonical_entity_set_path: Path,
    entity_redirects_path: Path,
    relation_candidates_path: Path,
    review_manifest_path: Path,
    precision_review_path: Path,
    graph_output_path: Path,
    mapping_output_path: Path,
    unresolved_output_path: Path,
    build_manifest_output_path: Path,
    repository_root: Path,
    graph_schema_version: Literal["2.0", "4.0"],
    expected_source_graph_path: Path,
    identity_source_manifest_sha256: str | None = None,
) -> GraphBuildResult:
    repository_root = repository_root.resolve()
    tree_path = clean_tree_path.resolve()
    source_graph_path = source_graph_path.resolve()
    canonical_path = canonical_entity_set_path.resolve()
    redirects_path = entity_redirects_path.resolve()
    relation_path = relation_candidates_path.resolve()
    review_path = review_manifest_path.resolve()
    precision_path = precision_review_path.resolve()
    outputs = tuple(
        path.resolve()
        for path in (
            graph_output_path,
            mapping_output_path,
            unresolved_output_path,
            build_manifest_output_path,
        )
    )
    _assert_artifact_paths(
        repository_root=repository_root,
        source_paths=(
            tree_path,
            canonical_path,
            redirects_path,
            relation_path,
            review_path,
            precision_path,
        ),
        output_paths=outputs,
    )
    if source_graph_path != expected_source_graph_path.resolve():
        raise ValueError("canonical graph build received an unexpected identity source")

    nodes, document_ids = _load_tree(tree_path)
    tree_hash = _sha256(tree_path)
    source_graph_hash = _sha256(source_graph_path)
    canonical_hash = _sha256(canonical_path)
    redirects_hash = _sha256(redirects_path)
    relation_hash = _sha256(relation_path)
    source_graph = load_entity_graph(source_graph_path)
    canonical = CanonicalEntitySet.model_validate_json(canonical_path.read_text(encoding="utf-8"))
    redirects = EntityRedirectMap.model_validate_json(redirects_path.read_text(encoding="utf-8"))
    relation_set = RelationCandidateSet.model_validate_json(
        relation_path.read_text(encoding="utf-8")
    )
    review = GraphReviewManifest.model_validate_json(review_path.read_text(encoding="utf-8"))
    from edu_law_rag.graph.review.precision import RegulatesPrecisionReport

    precision_review = RegulatesPrecisionReport.model_validate_json(
        precision_path.read_text(encoding="utf-8")
    )
    if (
        source_graph.clean_tree_sha256 != tree_hash
        or canonical.clean_tree_sha256 != tree_hash
        or relation_set.clean_tree_sha256 != tree_hash
        or review.clean_tree_sha256 != tree_hash
    ):
        raise ValueError("canonical graph inputs do not match the clean Tree")
    if (
        canonical.source_graph_sha256 != source_graph_hash
        or redirects.source_graph_sha256 != source_graph_hash
        or redirects.final_review_sha256 != canonical.final_review_sha256
    ):
        raise ValueError("canonical entity and redirect provenance is inconsistent")
    if (
        relation_set.schema_version != "2.0"
        or relation_set.canonical_entity_set_sha256 != canonical_hash
        or review.schema_version != "2.0"
        or review.canonical_entity_set_sha256 != canonical_hash
        or review.relation_candidates_sha256 != relation_hash
    ):
        raise ValueError("canonical graph relation review sources are inconsistent")
    if (
        not precision_review.passed
        or precision_review.relation_candidates_sha256 != relation_hash
        or precision_review.review_manifest_sha256 != _sha256(review_path)
    ):
        raise ValueError("canonical graph requires a passing hash-bound REGULATES precision review")

    entities_by_id = {entity.entity_id: entity for entity in canonical.entities}
    active_ids = set(entities_by_id)
    redirect_sources = {redirect.source_entity_id for redirect in redirects.redirects}
    rejected_ids = set(canonical.rejected_entity_ids)
    source_ids = {entity.entity_id for entity in source_graph.entities}
    if (
        active_ids & redirect_sources
        or active_ids & rejected_ids
        or redirect_sources & rejected_ids
    ):
        raise ValueError("canonical graph entity dispositions must be disjoint")
    if active_ids | redirect_sources | rejected_ids != source_ids:
        raise ValueError("canonical graph entity dispositions must cover the identity source")
    if any(
        redirect.target_entity_id not in active_ids or redirect.target_entity_id in redirect_sources
        for redirect in redirects.redirects
    ):
        raise ValueError("canonical graph redirects must terminate at active canonical entities")
    if any(entity.review_status is not ReviewStatus.APPROVED for entity in canonical.entities):
        raise ValueError("canonical graph entities must already be approved")

    relations_by_id = {
        candidate.relation.relation_id: candidate.relation for candidate in relation_set.candidates
    }
    validate_review_coverage(
        review,
        entity_candidate_ids=set(),
        relation_candidate_ids=set(relations_by_id),
    )
    decisions = {
        (decision.candidate_kind, decision.candidate_id): decision for decision in review.decisions
    }
    entity_mappings = tuple(
        EntityTreeMapping(
            entity_id=entity_id,
            supporting_node_ids=_validate_evidence(entity, nodes),
        )
        for entity_id, entity in sorted(entities_by_id.items())
    )
    approved_document_ids = {
        str(nodes[mapping.supporting_node_ids[0]]["documentId"])
        for mapping in entity_mappings
        if entities_by_id[mapping.entity_id].entity_type is EntityType.DOCUMENT
        and nodes[mapping.supporting_node_ids[0]].get("nodeType") == "DOCUMENT"
    }
    if tuple(sorted(approved_document_ids)) != EXPECTED_DOCUMENT_IDS:
        raise ValueError("all three canonical DOCUMENT entities must map to roots")

    unresolved: list[UnresolvedCandidate] = []
    approved_relations: list[GraphRelation] = []
    relation_mappings: list[RelationTreeMapping] = []
    for relation_id, relation in sorted(relations_by_id.items()):
        supporting_node_ids = _validate_evidence(relation, nodes)
        decision = decisions[(CandidateKind.RELATION, relation_id)]
        if decision.decision is DecisionStatus.REJECTED:
            unresolved.append(
                UnresolvedCandidate(
                    candidate_kind=CandidateKind.RELATION,
                    candidate_id=relation_id,
                    reason_code=decision.reason_code,
                    reason=decision.reason,
                )
            )
            continue
        _validate_relation_policy(relation, entities_by_id)
        approved_relations.append(
            relation.model_copy(update={"review_status": ReviewStatus.APPROVED})
        )
        relation_mappings.append(
            RelationTreeMapping(
                relation_id=relation_id,
                supporting_node_ids=supporting_node_ids,
            )
        )

    semantic_entity_ids = {
        entity_id
        for relation in approved_relations
        if is_traversable_relation(relation.relation_type)
        for entity_id in (relation.source_entity_id, relation.target_entity_id)
    }
    approved_entities = tuple(
        entity.model_copy(
            update={
                "participation_status": (
                    EntityParticipationStatus.SEMANTIC_CONNECTED
                    if entity_id in semantic_entity_ids
                    else EntityParticipationStatus.RETRIEVAL_ONLY
                )
            }
        )
        for entity_id, entity in sorted(entities_by_id.items())
    )
    graph = EntityGraph(
        schema_version=graph_schema_version,
        clean_tree_sha256=tree_hash,
        entities=approved_entities,
        relations=tuple(approved_relations),
    )
    mapping = TreeMappingArtifact(
        schema_version=graph_schema_version,
        clean_tree_sha256=tree_hash,
        entity_mapping_count=len(entity_mappings),
        relation_mapping_count=len(relation_mappings),
        entity_mappings=entity_mappings,
        relation_mappings=tuple(relation_mappings),
    )
    unresolved_report = GraphUnresolvedReport(
        schema_version=graph_schema_version,
        clean_tree_sha256=tree_hash,
        unresolved_count=len(unresolved),
        items=tuple(
            sorted(unresolved, key=lambda item: (item.candidate_kind.value, item.candidate_id))
        ),
    )
    graph_path, mapping_path, unresolved_path, manifest_path = outputs
    write_entity_graph(graph_path, graph)
    _write_contract(mapping_path, mapping)
    _write_contract(unresolved_path, unresolved_report)
    semantic_count = len(semantic_entity_ids)
    manifest = GraphBuildManifest(
        schema_version=graph_schema_version,
        clean_tree_sha256=tree_hash,
        source_graph_sha256=source_graph_hash,
        identity_source_manifest_sha256=identity_source_manifest_sha256,
        canonical_entity_set_sha256=canonical_hash,
        entity_redirects_sha256=redirects_hash,
        relation_candidates_sha256=relation_hash,
        review_manifest_sha256=_sha256(review_path),
        regulates_precision_review_sha256=_sha256(precision_path),
        graph_sha256=_sha256(graph_path),
        mapping_sha256=_sha256(mapping_path),
        unresolved_report_sha256=_sha256(unresolved_path),
        document_ids=document_ids,
        entity_candidate_count=len(source_ids),
        relation_candidate_count=len(relations_by_id),
        approved_entity_count=len(approved_entities),
        approved_relation_count=len(approved_relations),
        unresolved_count=len(unresolved),
        semantic_connected_entity_count=semantic_count,
        retrieval_only_entity_count=len(approved_entities) - semantic_count,
        merged_entity_count=len(redirect_sources),
        rejected_entity_count=len(rejected_ids),
    )
    _write_contract(manifest_path, manifest)
    return GraphBuildResult(
        graph=graph,
        mapping=mapping,
        unresolved=unresolved_report,
        manifest=manifest,
    )


def build_clean_graph(
    *,
    clean_tree_path: Path,
    identity_source_graph_path: Path,
    identity_source_manifest_path: Path,
    canonical_entity_set_path: Path,
    entity_redirects_path: Path,
    relation_candidates_path: Path,
    review_manifest_path: Path,
    precision_review_path: Path,
    graph_output_path: Path,
    mapping_output_path: Path,
    unresolved_output_path: Path,
    build_manifest_output_path: Path,
    repository_root: Path,
) -> GraphBuildResult:
    from edu_law_rag.graph.entities.catalog import EntityIdentitySourceManifestV4

    repository_root = repository_root.resolve()
    identity_source_graph_path = identity_source_graph_path.resolve()
    identity_source_manifest_path = identity_source_manifest_path.resolve()
    approved_source_root = (repository_root / "data/graph_extraction").resolve()
    if not identity_source_manifest_path.is_relative_to(approved_source_root):
        raise ValueError("graph v4 identity manifest must use graph_extraction")
    identity_source = load_entity_graph(identity_source_graph_path)
    identity_manifest = EntityIdentitySourceManifestV4.model_validate_json(
        identity_source_manifest_path.read_text(encoding="utf-8")
    )
    identity_source_hash = _sha256(identity_source_graph_path)
    if (
        identity_source.schema_version != "4.0"
        or identity_source.relations
        or identity_manifest.clean_tree_sha256 != identity_source.clean_tree_sha256
        or identity_manifest.output_graph_sha256 != identity_source_hash
        or identity_manifest.output_entity_count != len(identity_source.entities)
    ):
        raise ValueError("graph v4 identity source provenance is inconsistent")
    if identity_manifest.unresolved_disposition_count:
        raise ValueError("graph v4 cannot publish with unresolved dispositions")
    return _build_graph_from_canonical(
        clean_tree_path=clean_tree_path,
        source_graph_path=identity_source_graph_path,
        canonical_entity_set_path=canonical_entity_set_path,
        entity_redirects_path=entity_redirects_path,
        relation_candidates_path=relation_candidates_path,
        review_manifest_path=review_manifest_path,
        precision_review_path=precision_review_path,
        graph_output_path=graph_output_path,
        mapping_output_path=mapping_output_path,
        unresolved_output_path=unresolved_output_path,
        build_manifest_output_path=build_manifest_output_path,
        repository_root=repository_root,
        graph_schema_version="4.0",
        expected_source_graph_path=identity_source_graph_path,
        identity_source_manifest_sha256=_sha256(identity_source_manifest_path),
    )


def _build_repair_disposition_report(
    *,
    report: RelationExtractionReport,
    report_sha256: str,
    known_entity_ids: set[str],
) -> RelationRepairDispositionReport:
    records: list[RelationRepairDispositionRecord] = []
    for result in report.results:
        if len(result.dispositions) != 1:
            raise ValueError("graph repair requires exactly one disposition per context")
        disposition = result.dispositions[0]
        if disposition.entity_id not in known_entity_ids:
            raise ValueError("graph repair disposition references an unknown entity")
        relation_ids = tuple(
            sorted(
                relation.relation_id
                for relation in result.relations
                if disposition.entity_id in {relation.source_entity_id, relation.target_entity_id}
            )
        )
        records.append(
            RelationRepairDispositionRecord(
                context_id=result.context_id,
                disposition=disposition,
                proposed_relation_ids=relation_ids,
            )
        )
    ordered = tuple(sorted(records, key=lambda record: record.context_id))
    if {record.context_id for record in ordered} != set(report.target_context_ids):
        raise ValueError("graph repair dispositions must cover every target context")
    return RelationRepairDispositionReport(
        extraction_report_sha256=report_sha256,
        target_context_count=len(report.target_context_ids),
        disposition_count=len(ordered),
        proposed_relation_count=sum(
            record.disposition.decision is RelationDispositionDecision.PROPOSED_RELATION
            for record in ordered
        ),
        no_valid_relation_count=sum(
            record.disposition.decision is RelationDispositionDecision.NO_VALID_RELATION
            for record in ordered
        ),
        entity_review_count=sum(
            record.disposition.decision is RelationDispositionDecision.ENTITY_REVIEW
            for record in ordered
        ),
        records=ordered,
    )


def _validate_provision_ownership(
    *,
    entities_by_id: dict[str, GraphEntity],
    relations: tuple[GraphRelation, ...],
    nodes: dict[str, dict[str, Any]],
) -> None:
    mapped_by_provision: dict[str, list[GraphRelation]] = {}
    for relation in relations:
        if relation.relation_type is RelationType.MAPPED_TO:
            mapped_by_provision.setdefault(relation.source_entity_id, []).append(relation)
    for provision in (
        entity for entity in entities_by_id.values() if entity.entity_type is EntityType.PROVISION
    ):
        ownership = mapped_by_provision.get(provision.entity_id, [])
        if len(ownership) != 1:
            raise ValueError("clean graph requires exactly one MAPPED_TO per PROVISION")
        relation = ownership[0]
        document = entities_by_id[relation.target_entity_id]
        provision_documents = {
            str(nodes[evidence.node_id]["documentId"]) for evidence in provision.evidence
        }
        document_documents = {
            str(nodes[evidence.node_id]["documentId"]) for evidence in document.evidence
        }
        if len(provision_documents) != 1 or provision_documents != document_documents:
            raise ValueError("clean graph MAPPED_TO ownership must be document-consistent")


__all__ = [
    "CandidateDecision",
    "CandidateKind",
    "DecisionStatus",
    "EntityTreeMapping",
    "GraphBuildManifest",
    "GraphBuildResult",
    "GraphReviewManifest",
    "GraphUnresolvedReport",
    "RelationTreeMapping",
    "RelationRepairDispositionRecord",
    "RelationRepairDispositionReport",
    "TreeMappingArtifact",
    "UnresolvedCandidate",
    "build_clean_graph",
    "validate_review_coverage",
]
