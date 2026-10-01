"""BOOKRAG_V5_EXPERIMENT: final hash-bound publication gate for Graph v5."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.canonicalization import (
    CanonicalEntitySet,
    EntityRedirectMap,
)
from edu_law_rag.graph.entities.gradient_journal import json_bytes, write_immutable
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
)
from edu_law_rag.graph.publication.builder import (
    EXPECTED_DOCUMENT_IDS,
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    GraphUnresolvedReport,
    TreeMappingArtifact,
    UnresolvedCandidate,
    validate_review_coverage,
)
from edu_law_rag.graph.publication.gradient_candidate import (
    GradientReviewedCandidateManifest,
)
from edu_law_rag.graph.publication.gradient_ownership import (
    GradientOwnershipBatchManifest,
    GradientOwnershipClosureManifest,
    GradientOwnershipExtractionReport,
    GradientOwnershipRunManifest,
)
from edu_law_rag.graph.publication.isolate_repair import (
    IsolateRepairPublicationManifest,
)
from edu_law_rag.graph.publication.review_patch import apply_relation_rejections
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.graph.review.isolate_audit import (
    IsolateAuditDisposition,
    IsolateAuditFinalSet,
    IsolateAuditManifest,
)
from edu_law_rag.graph.review.precision import (
    RegulatesPrecisionJudgmentSet,
    RegulatesPrecisionReport,
    RegulatesPrecisionSample,
)
from edu_law_rag.retrieval.contracts import ContractModel


class GradientV5PublicationManifest(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["PUBLISHED_CLEAN"] = "PUBLISHED_CLEAN"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewed_candidate_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    regulates_precision_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_closure_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    isolate_repair_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    final_isolate_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    redirects_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entities_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    unresolved_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_ids: tuple[str, ...] = Field(min_length=3, max_length=3)
    entity_candidate_count: int = Field(ge=1)
    relation_candidate_count: int = Field(ge=1)
    approved_entity_count: int = Field(ge=1)
    approved_relation_count: int = Field(ge=1)
    rejected_entity_count: int = Field(ge=0)
    rejected_relation_count: int = Field(ge=0)
    unresolved_count: int = Field(ge=0)
    semantic_connected_entity_count: int = Field(ge=0)
    retrieval_only_entity_count: int = Field(ge=0)
    provision_count: int = Field(ge=1)
    ownership_count: int = Field(ge=1)
    added_ownership_count: int = Field(ge=0)
    isolate_decision_count: int = Field(ge=0)
    applied_isolate_repair_count: int = Field(ge=0)
    regulates_precision_sample_count: int = Field(ge=1)
    regulates_precision: float = Field(ge=0.95, le=1)
    precision_rejected_relation_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.document_ids != EXPECTED_DOCUMENT_IDS:
            raise ValueError("Graph v5 publication must contain the locked corpus")
        if self.approved_entity_count + self.rejected_entity_count != (
            self.entity_candidate_count
        ):
            raise ValueError("Graph v5 entity dispositions do not cover candidates")
        if self.semantic_connected_entity_count + self.retrieval_only_entity_count != (
            self.approved_entity_count
        ):
            raise ValueError("Graph v5 participation counts do not cover entities")
        if self.ownership_count != self.provision_count:
            raise ValueError("Graph v5 publication requires exact provision ownership")
        if self.unresolved_count != self.rejected_entity_count + self.rejected_relation_count:
            raise ValueError("Graph v5 unresolved count differs from rejected candidates")
        if self.precision_rejected_relation_ids != tuple(
            sorted(set(self.precision_rejected_relation_ids))
        ):
            raise ValueError("Graph v5 precision-rejected relation IDs must be unique and sorted")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _inside(path: Path, root: Path, *, message: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(message) from exc
    return resolved


def _source_paths(
    *, repository_root: Path, ownership_closure_manifest_path: Path
) -> dict[str, Path]:
    root = repository_root.resolve()
    closure = _inside(
        ownership_closure_manifest_path,
        root,
        message="Graph v5 ownership closure must be inside the repository",
    )
    runs_root = (root / "data/graph_extraction/bookrag-v5/er-runs").resolve()
    ownership_run = closure.parent
    ownership_root = ownership_run.parent
    review = ownership_root.parent
    candidate_run = review.parent
    if (
        closure.name != "ownership-closure.manifest.json"
        or ownership_root.name != "ownership"
        or review.name != "review"
        or candidate_run.parent != runs_root
    ):
        raise ValueError("Graph v5 publication requires a direct ownership closure run")
    isolate = ownership_run / "isolate"
    return {
        "tree": root / "data/processed/clean-tree-v1-1.json",
        "candidate_manifest": candidate_run / "candidate-manifest.json",
        "candidate_graph": candidate_run / "graph-v5-candidate.json",
        "candidate_mapping": candidate_run / "entity-tree-mapping-v5-candidate.json",
        "entity_candidates": review / "entity-candidates.json",
        "relation_candidates": review / "relation-candidates.json",
        "base_final_review": review / "final-review.json",
        "reviewed_manifest": review / "reviewed-candidate.manifest.json",
        "reviewed_graph": review / "reviewed-graph-v5.json",
        "reviewed_mapping": review / "reviewed-mapping-v5.json",
        "reviewed_redirects": review / "entity-redirects-v5.json",
        "reviewed_canonical": review / "canonical-entities-v5-reviewed.json",
        "reviewed_unresolved": review / "review-unresolved-v5.json",
        "projected_relations": review / "relation-candidates-v5-reviewed-entities.json",
        "projected_review": review / "relation-review-v5-projection.json",
        "precision_sample": review / "regulates-precision-sample-v5.json",
        "precision_judgments": review / "regulates-precision-judgments-v5.json",
        "ownership_batch_manifest": ownership_root / "batch-manifest.json",
        "ownership_contexts": ownership_root / "contexts.jsonl",
        "ownership_config": ownership_run / "config.json",
        "ownership_extraction": ownership_run / "extraction-report.json",
        "ownership_run_manifest": ownership_run / "run-manifest.json",
        "ownership_candidates": ownership_run / "relation-candidates.json",
        "ownership_review": ownership_run / "final-review.json",
        "ownership_closure": closure,
        "ownership_graph": ownership_run / "ownership-closed-graph-v5.json",
        "ownership_mapping": ownership_run / "ownership-closed-mapping-v5.json",
        "isolate_manifest": isolate / "audit-manifest.json",
        "isolate_final_review": isolate / "final-review.json",
        "isolate_repair_manifest": isolate / "isolate-repair-v5.manifest.json",
        "final_graph": isolate / "isolate-closed-graph-v5.json",
        "final_mapping": isolate / "isolate-closed-mapping-v5.json",
    }


def _load_tree(path: Path) -> tuple[dict[str, dict[str, object]], tuple[str, ...]]:
    payload = json.loads(path.read_bytes())
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("Graph v5 publication requires the published clean Tree")
    nodes: dict[str, dict[str, object]] = {}
    document_ids: list[str] = []
    for document in payload.get("documents", []):
        document_id = document.get("documentId")
        if not isinstance(document_id, str):
            raise ValueError("clean Tree document is missing documentId")
        document_ids.append(document_id)
        for node in document.get("nodes", []):
            node_id = node.get("nodeId")
            if not isinstance(node_id, str) or node_id in nodes:
                raise ValueError("clean Tree node IDs must be present and unique")
            nodes[node_id] = node
    locked = tuple(sorted(document_ids))
    if locked != EXPECTED_DOCUMENT_IDS:
        raise ValueError("Graph v5 publication requires the locked corpus")
    return nodes, locked


def _evidence_nodes(
    item: GraphEntity | GraphRelation, nodes: dict[str, dict[str, object]]
) -> tuple[str, ...]:
    result: set[str] = set()
    for evidence in item.evidence:
        node = nodes.get(evidence.node_id)
        text = None if node is None else node.get("normalizedText")
        if not isinstance(text, str) or evidence.quote not in text:
            raise ValueError("Graph v5 evidence is not verbatim in the clean Tree")
        result.add(evidence.node_id)
    return tuple(sorted(result))


def _mapping_matches_evidence(
    mapped_node_ids: tuple[str, ...], evidence_node_ids: tuple[str, ...]
) -> bool:
    return (
        len(mapped_node_ids) == len(evidence_node_ids)
        and set(mapped_node_ids) == set(evidence_node_ids)
    )


def _entity_document(
    entity: GraphEntity, nodes: dict[str, dict[str, object]]
) -> str:
    document_ids = {
        str(nodes[node_id].get("documentId"))
        for node_id in _evidence_nodes(entity, nodes)
    }
    if len(document_ids) != 1 or "None" in document_ids:
        raise ValueError("Graph v5 entity evidence must belong to one logical document")
    return next(iter(document_ids))


def _validate_final_graph(
    *, graph: EntityGraph, mapping: TreeMappingArtifact, nodes: dict[str, dict[str, object]]
) -> tuple[int, int, int]:
    if graph.schema_version != "5.0" or mapping.schema_version != "5.0":
        raise ValueError("Graph v5 final artifacts must use schema 5.0")
    entities = {entity.entity_id: entity for entity in graph.entities}
    entity_mappings = {item.entity_id: item for item in mapping.entity_mappings}
    relation_mappings = {item.relation_id: item for item in mapping.relation_mappings}
    if (
        len(entity_mappings) != mapping.entity_mapping_count
        or set(entity_mappings) != set(entities)
        or len(relation_mappings) != mapping.relation_mapping_count
        or set(relation_mappings) != {item.relation_id for item in graph.relations}
    ):
        raise ValueError("Graph v5 mapping must exactly cover every graph object")
    if any(entity.review_status is not ReviewStatus.APPROVED for entity in graph.entities):
        raise ValueError("Graph v5 final entities must all be approved")
    for entity in graph.entities:
        if not _mapping_matches_evidence(
            entity_mappings[entity.entity_id].supporting_node_ids,
            _evidence_nodes(entity, nodes),
        ):
            raise ValueError("Graph v5 entity mapping differs from evidence")

    expected_document_nodes = {
        node_id for node_id, node in nodes.items() if node.get("nodeType") == "DOCUMENT"
    }
    document_node_counts: Counter[str] = Counter()
    for entity in graph.entities:
        if entity.entity_type is not EntityType.DOCUMENT:
            continue
        evidence_nodes = _evidence_nodes(entity, nodes)
        if len(evidence_nodes) != 1:
            raise ValueError("Graph v5 requires exactly one document entity per Tree document")
        document_node_counts[evidence_nodes[0]] += 1
    if set(document_node_counts) != expected_document_nodes or any(
        count != 1 for count in document_node_counts.values()
    ):
        raise ValueError("Graph v5 requires exactly one document entity per Tree document")

    expected_provision_nodes = {
        node_id
        for node_id, node in nodes.items()
        if node.get("nodeType") in {"ARTICLE", "CLAUSE", "POINT"}
    }
    provision_node_counts: Counter[str] = Counter()
    for entity in graph.entities:
        if entity.entity_type is not EntityType.PROVISION:
            continue
        evidence_nodes = _evidence_nodes(entity, nodes)
        if len(evidence_nodes) != 1:
            raise ValueError("Graph v5 requires exactly one provision per legal Tree node")
        provision_node_counts[evidence_nodes[0]] += 1
    if set(provision_node_counts) != expected_provision_nodes or any(
        count != 1 for count in provision_node_counts.values()
    ):
        raise ValueError("Graph v5 requires exactly one provision per legal Tree node")

    identities: set[tuple[RelationType, str, str]] = set()
    ownership: Counter[str] = Counter()
    for relation in graph.relations:
        if relation.review_status is not ReviewStatus.APPROVED:
            raise ValueError("Graph v5 final relations must all be approved")
        if relation.source_entity_id == relation.target_entity_id:
            raise ValueError("Graph v5 final relation cannot be a self-loop")
        source = entities[relation.source_entity_id]
        target = entities[relation.target_entity_id]
        if (source.entity_type, target.entity_type) != relation_endpoint_types(
            relation.relation_type
        ):
            raise ValueError("Graph v5 final relation violates endpoint types")
        identity = (
            relation.relation_type,
            relation.source_entity_id,
            relation.target_entity_id,
        )
        if identity in identities:
            raise ValueError("Graph v5 final graph contains a duplicate relation identity")
        identities.add(identity)
        if not _mapping_matches_evidence(
            relation_mappings[relation.relation_id].supporting_node_ids,
            _evidence_nodes(relation, nodes),
        ):
            raise ValueError("Graph v5 relation mapping differs from evidence")
        if relation.relation_type is RelationType.MAPPED_TO:
            if _entity_document(source, nodes) != _entity_document(target, nodes):
                raise ValueError("Graph v5 ownership cannot cross logical documents")
            ownership[source.entity_id] += 1

    provision_ids = {
        entity.entity_id
        for entity in graph.entities
        if entity.entity_type is EntityType.PROVISION
    }
    if set(ownership) != provision_ids or any(count != 1 for count in ownership.values()):
        raise ValueError("Graph v5 publication requires one ownership per provision")
    semantic_ids = {
        entity_id
        for relation in graph.relations
        if is_traversable_relation(relation.relation_type)
        for entity_id in (relation.source_entity_id, relation.target_entity_id)
    }
    for entity in graph.entities:
        expected = (
            EntityParticipationStatus.SEMANTIC_CONNECTED
            if entity.entity_id in semantic_ids
            else EntityParticipationStatus.RETRIEVAL_ONLY
        )
        if entity.participation_status is not expected:
            raise ValueError("Graph v5 participation status differs from semantic topology")
    return len(provision_ids), len(ownership), len(semantic_ids)


def _validate_precision(
    *,
    precision_path: Path,
    reviewed: GradientReviewedCandidateManifest,
    projected_relations_path: Path,
    projected_review_path: Path,
    sample_path: Path,
    judgments_path: Path,
) -> RegulatesPrecisionReport:
    candidates = RelationCandidateSet.model_validate_json(projected_relations_path.read_bytes())
    review = GraphReviewManifest.model_validate_json(projected_review_path.read_bytes())
    sample = RegulatesPrecisionSample.model_validate_json(sample_path.read_bytes())
    judgments = RegulatesPrecisionJudgmentSet.model_validate_json(judgments_path.read_bytes())
    report = RegulatesPrecisionReport.model_validate_json(precision_path.read_bytes())
    if (
        reviewed.projected_relation_candidates_sha256 != _sha256(projected_relations_path)
        or reviewed.projected_relation_review_sha256 != _sha256(projected_review_path)
        or sample.clean_tree_sha256 != reviewed.clean_tree_sha256
        or sample.relation_candidates_sha256 != _sha256(projected_relations_path)
        or sample.review_manifest_sha256 != _sha256(projected_review_path)
        or sample.requested_sample_size != 60
        or report.sample_sha256 != _sha256(sample_path)
        or report.judgments_sha256 != _sha256(judgments_path)
        or judgments.sample_sha256 != report.sample_sha256
        or judgments.reviewer != report.reviewer
        or judgments.judgments != report.judgments
        or report.relation_candidates_sha256 != _sha256(projected_relations_path)
        or report.review_manifest_sha256 != _sha256(projected_review_path)
        or not report.passed
    ):
        raise ValueError("Graph v5 publication requires a passing hash-bound precision review")
    relations = {
        candidate.relation.relation_id: candidate.relation
        for candidate in candidates.candidates
    }
    validate_review_coverage(
        review,
        entity_candidate_ids=set(),
        relation_candidate_ids=set(relations),
    )
    approved_regulates = {
        decision.candidate_id
        for decision in review.decisions
        if decision.candidate_kind is CandidateKind.RELATION
        and decision.decision is DecisionStatus.APPROVED
        and relations[decision.candidate_id].relation_type is RelationType.REGULATES
    }
    if not approved_regulates:
        raise ValueError("Graph v5 publication requires approved REGULATES relations")
    sample_ids = {item.candidate_id for item in sample.items}
    judgment_ids = {item.candidate_id for item in report.judgments}
    expected_sample_count = min(60, len(approved_regulates))
    if (
        sample.approved_population_count != len(approved_regulates)
        or sample.sample_count != expected_sample_count
        or report.sample_count != expected_sample_count
        or sample_ids != judgment_ids
    ):
        raise ValueError("Graph v5 REGULATES review must use the full stratified sample")
    if not sample_ids.issubset(approved_regulates):
        raise ValueError("Graph v5 precision judgments contain a non-REGULATES relation")
    for item in sample.items:
        relation = relations[item.candidate_id]
        if (
            item.source_entity_id != relation.source_entity_id
            or item.target_entity_id != relation.target_entity_id
            or item.confidence != relation.confidence
            or item.evidence != relation.evidence
        ):
            raise ValueError("Graph v5 precision sample differs from its relation candidate")
    return report


def _apply_precision_corrections(
    *,
    graph_path: Path,
    mapping_path: Path,
    graph: EntityGraph,
    mapping: TreeMappingArtifact,
    unresolved: GraphUnresolvedReport,
    precision: RegulatesPrecisionReport,
) -> tuple[EntityGraph, TreeMappingArtifact, GraphUnresolvedReport, tuple[str, ...]]:
    rejected_ids = tuple(
        sorted(judgment.candidate_id for judgment in precision.judgments if not judgment.is_correct)
    )
    if not rejected_ids:
        return graph, mapping, unresolved, ()
    relations = {relation.relation_id: relation for relation in graph.relations}
    if any(
        relation_id not in relations
        or relations[relation_id].relation_type is not RelationType.REGULATES
        for relation_id in rejected_ids
    ):
        raise ValueError("precision false positive is not a published REGULATES relation")
    if graph != load_entity_graph(graph_path) or mapping != TreeMappingArtifact.model_validate_json(
        mapping_path.read_bytes()
    ):
        raise ValueError("precision correction sources differ from the final graph")
    corrected_graph, corrected_mapping = apply_relation_rejections(
        graph_path=graph_path,
        mapping_path=mapping_path,
        expected_graph_sha256=_sha256(graph_path),
        expected_mapping_sha256=_sha256(mapping_path),
        rejected_relation_ids=rejected_ids,
    )
    already_unresolved = {item.candidate_id for item in unresolved.items}
    if already_unresolved.intersection(rejected_ids):
        raise ValueError("precision correction duplicates an unresolved relation")
    judgment_by_id = {item.candidate_id: item for item in precision.judgments}
    items = tuple(
        sorted(
            (
                *unresolved.items,
                *(
                    UnresolvedCandidate(
                        candidate_kind=CandidateKind.RELATION,
                        candidate_id=relation_id,
                        reason_code="REGULATES_PRECISION_FALSE_POSITIVE",
                        reason=judgment_by_id[relation_id].reason,
                    )
                    for relation_id in rejected_ids
                ),
            ),
            key=lambda item: (item.candidate_kind.value, item.candidate_id),
        )
    )
    corrected_unresolved = GraphUnresolvedReport(
        schema_version=unresolved.schema_version,
        clean_tree_sha256=unresolved.clean_tree_sha256,
        unresolved_count=len(items),
        items=items,
    )
    return corrected_graph, corrected_mapping, corrected_unresolved, rejected_ids


def publish_gradient_v5(
    *,
    repository_root: Path,
    ownership_closure_manifest_path: Path,
    precision_review_path: Path,
    confirmed: bool,
) -> GradientV5PublicationManifest:
    """Publish immutable v5 artifacts only after every independent gate passes."""

    if not confirmed:
        raise ValueError("Graph v5 publication requires explicit confirmation")
    root = repository_root.resolve()
    paths = _source_paths(
        repository_root=root,
        ownership_closure_manifest_path=ownership_closure_manifest_path,
    )
    precision_path = _inside(
        precision_review_path,
        root / "data/reports",
        message="Graph v5 precision report must be under data/reports",
    )
    if any(not path.is_file() for path in (*paths.values(), precision_path)):
        raise ValueError("Graph v5 publication is missing a required source artifact")

    nodes, document_ids = _load_tree(paths["tree"])
    tree_hash = _sha256(paths["tree"])
    reviewed = GradientReviewedCandidateManifest.model_validate_json(
        paths["reviewed_manifest"].read_bytes()
    )
    ownership_run = GradientOwnershipRunManifest.model_validate_json(
        paths["ownership_run_manifest"].read_bytes()
    )
    ownership_batch = GradientOwnershipBatchManifest.model_validate_json(
        paths["ownership_batch_manifest"].read_bytes()
    )
    ownership_extraction = GradientOwnershipExtractionReport.model_validate_json(
        paths["ownership_extraction"].read_bytes()
    )
    ownership_candidates = RelationCandidateSet.model_validate_json(
        paths["ownership_candidates"].read_bytes()
    )
    ownership_review = GraphReviewManifest.model_validate_json(
        paths["ownership_review"].read_bytes()
    )
    closure = GradientOwnershipClosureManifest.model_validate_json(
        paths["ownership_closure"].read_bytes()
    )
    isolate_manifest = IsolateAuditManifest.model_validate_json(
        paths["isolate_manifest"].read_bytes()
    )
    isolate_final = IsolateAuditFinalSet.model_validate_json(
        paths["isolate_final_review"].read_bytes()
    )
    isolate_repair = IsolateRepairPublicationManifest.model_validate_json(
        paths["isolate_repair_manifest"].read_bytes()
    )

    reviewed_hashes = {
        "candidate_manifest_sha256": paths["candidate_manifest"],
        "source_graph_sha256": paths["candidate_graph"],
        "source_mapping_sha256": paths["candidate_mapping"],
        "entity_candidates_sha256": paths["entity_candidates"],
        "relation_candidates_sha256": paths["relation_candidates"],
        "final_review_sha256": paths["base_final_review"],
        "graph_sha256": paths["reviewed_graph"],
        "mapping_sha256": paths["reviewed_mapping"],
        "redirects_sha256": paths["reviewed_redirects"],
        "canonical_entities_sha256": paths["reviewed_canonical"],
        "unresolved_sha256": paths["reviewed_unresolved"],
    }
    if reviewed.clean_tree_sha256 != tree_hash or any(
        getattr(reviewed, field) != _sha256(path)
        for field, path in reviewed_hashes.items()
    ):
        raise ValueError("Graph v5 reviewed-candidate provenance is inconsistent")
    if (
        paths["ownership_run_manifest"].parent.name
        != ownership_run.config_sha256[:16]
        or ownership_batch.clean_tree_sha256 != tree_hash
        or ownership_batch.reviewed_candidate_manifest_sha256
        != _sha256(paths["reviewed_manifest"])
        or ownership_batch.reviewed_graph_sha256 != reviewed.graph_sha256
        or ownership_batch.canonical_entities_sha256
        != reviewed.canonical_entities_sha256
        or ownership_batch.context_batch_sha256 != _sha256(paths["ownership_contexts"])
        or ownership_batch.ownership_gap_entity_ids != reviewed.ownership_gap_entity_ids
        or ownership_run.batch_manifest_sha256
        != _sha256(paths["ownership_batch_manifest"])
        or ownership_run.config_sha256 != _sha256(paths["ownership_config"])
        or ownership_run.extraction_report_sha256
        != _sha256(paths["ownership_extraction"])
        or ownership_run.relation_candidates_sha256
        != _sha256(paths["ownership_candidates"])
        or ownership_run.context_count != ownership_batch.context_count
        or ownership_run.relation_candidate_count != ownership_candidates.candidate_count
        or ownership_extraction.batch_manifest_sha256
        != ownership_run.batch_manifest_sha256
        or ownership_extraction.config_sha256 != ownership_run.config_sha256
        or ownership_extraction.successful_context_count != ownership_run.context_count
        or ownership_candidates.clean_tree_sha256 != tree_hash
        or ownership_candidates.canonical_entity_set_sha256
        != reviewed.canonical_entities_sha256
        or ownership_candidates.extraction_report_sha256
        != ownership_run.extraction_report_sha256
        or ownership_review.canonical_entity_set_sha256
        != reviewed.canonical_entities_sha256
        or ownership_review.relation_candidates_sha256
        != ownership_run.relation_candidates_sha256
        or closure.reviewed_candidate_manifest_sha256
        != _sha256(paths["reviewed_manifest"])
        or closure.ownership_run_manifest_sha256
        != _sha256(paths["ownership_run_manifest"])
        or closure.ownership_candidates_sha256 != _sha256(paths["ownership_candidates"])
        or closure.ownership_review_sha256 != _sha256(paths["ownership_review"])
        or closure.source_graph_sha256 != reviewed.graph_sha256
        or closure.source_mapping_sha256 != reviewed.mapping_sha256
        or closure.graph_sha256 != _sha256(paths["ownership_graph"])
        or closure.mapping_sha256 != _sha256(paths["ownership_mapping"])
    ):
        raise ValueError("Graph v5 ownership provenance is inconsistent")
    ownership_relation_ids = {
        candidate.relation.relation_id
        for candidate in ownership_candidates.candidates
    }
    validate_review_coverage(
        ownership_review,
        entity_candidate_ids=set(),
        relation_candidate_ids=ownership_relation_ids,
    )
    if any(
        decision.decision is not DecisionStatus.APPROVED
        for decision in ownership_review.decisions
    ):
        raise ValueError("Graph v5 ownership repair requires final approval for every gap")
    if (
        isolate_manifest.clean_tree_sha256 != tree_hash
        or isolate_manifest.graph_sha256 != closure.graph_sha256
        or isolate_manifest.mapping_sha256 != closure.mapping_sha256
        or isolate_final.graph_sha256 != isolate_manifest.graph_sha256
        or isolate_final.mapping_sha256 != isolate_manifest.mapping_sha256
        or isolate_final.manifest_sha256 != _sha256(paths["isolate_manifest"])
        or isolate_final.unclassified_isolate_count != 0
        or isolate_final.decision_count != isolate_manifest.case_count
        or any(
            decision.disposition is IsolateAuditDisposition.MISSING_ENTITY_ENDPOINT
            for decision in isolate_final.decisions
        )
        or isolate_repair.schema_version != "5.0"
        or isolate_repair.source_graph_sha256 != closure.graph_sha256
        or isolate_repair.source_mapping_sha256 != closure.mapping_sha256
        or isolate_repair.isolate_audit_sha256 != _sha256(paths["isolate_final_review"])
        or isolate_repair.graph_sha256 != _sha256(paths["final_graph"])
        or isolate_repair.mapping_sha256 != _sha256(paths["final_mapping"])
    ):
        raise ValueError("Graph v5 isolate provenance or disposition gate is inconsistent")

    precision = _validate_precision(
        precision_path=precision_path,
        reviewed=reviewed,
        projected_relations_path=paths["projected_relations"],
        projected_review_path=paths["projected_review"],
        sample_path=paths["precision_sample"],
        judgments_path=paths["precision_judgments"],
    )
    graph = load_entity_graph(paths["final_graph"])
    mapping = TreeMappingArtifact.model_validate_json(paths["final_mapping"].read_bytes())
    redirects = EntityRedirectMap.model_validate_json(paths["reviewed_redirects"].read_bytes())
    canonical = CanonicalEntitySet.model_validate_json(paths["reviewed_canonical"].read_bytes())
    unresolved = GraphUnresolvedReport.model_validate_json(
        paths["reviewed_unresolved"].read_bytes()
    )
    if (
        graph.clean_tree_sha256 != tree_hash
        or mapping.clean_tree_sha256 != tree_hash
        or canonical.schema_version != "5.0"
        or redirects.schema_version != "5.0"
        or unresolved.schema_version != "5.0"
        or canonical.clean_tree_sha256 != tree_hash
        or unresolved.clean_tree_sha256 != tree_hash
        or canonical.source_graph_sha256 != reviewed.source_graph_sha256
        or canonical.final_review_sha256 != reviewed.final_review_sha256
        or redirects.source_graph_sha256 != reviewed.source_graph_sha256
        or redirects.final_review_sha256 != reviewed.final_review_sha256
        or unresolved.unresolved_count != reviewed.unresolved_count
    ):
        raise ValueError("Graph v5 final catalog provenance is inconsistent")
    canonical_by_id = {entity.entity_id: entity for entity in canonical.entities}
    graph_by_id = {entity.entity_id: entity for entity in graph.entities}
    if set(canonical_by_id) != set(graph_by_id):
        raise ValueError("Graph v5 final graph differs from the reviewed entity catalog")
    for entity_id, entity in graph_by_id.items():
        expected = canonical_by_id[entity_id].model_copy(
            update={"participation_status": entity.participation_status}
        )
        if entity != expected:
            raise ValueError("Graph v5 final publication changed reviewed entity semantics")

    provision_count, ownership_count, semantic_count = _validate_final_graph(
        graph=graph,
        mapping=mapping,
        nodes=nodes,
    )
    reviewed_graph = load_entity_graph(paths["reviewed_graph"])
    reviewed_relation_ids = {relation.relation_id for relation in reviewed_graph.relations}
    final_relation_ids = {relation.relation_id for relation in graph.relations}
    if (
        not reviewed_relation_ids.issubset(final_relation_ids)
        or closure.entity_count != len(graph.entities)
        or isolate_repair.entity_count != len(graph.entities)
        or closure.relation_count
        != reviewed.approved_relation_count + closure.added_ownership_count
        or isolate_repair.relation_count
        != closure.relation_count + isolate_repair.applied_repair_count
        or isolate_repair.relation_count != len(graph.relations)
        or closure.provision_count != provision_count
        or closure.ownership_count != ownership_count
    ):
        raise ValueError("Graph v5 final counts do not match reviewed repair stages")

    graph, mapping, unresolved, precision_rejected_ids = _apply_precision_corrections(
        graph_path=paths["final_graph"],
        mapping_path=paths["final_mapping"],
        graph=graph,
        mapping=mapping,
        unresolved=unresolved,
        precision=precision,
    )
    if precision_rejected_ids:
        corrected_relation_ids = {relation.relation_id for relation in graph.relations}
        if corrected_relation_ids != final_relation_ids.difference(precision_rejected_ids):
            raise ValueError("Graph v5 precision correction changed unexpected relations")
        provision_count, ownership_count, semantic_count = _validate_final_graph(
            graph=graph,
            mapping=mapping,
            nodes=nodes,
        )

    final_canonical = canonical.model_copy(update={"entities": graph.entities})
    output_bytes = {
        "clean-graph-v5.json": (
            json_bytes(graph.model_dump(mode="json", by_alias=True))
            if precision_rejected_ids
            else paths["final_graph"].read_bytes()
        ),
        "entity-tree-mapping-v5.json": (
            json_bytes(mapping.model_dump(mode="json", by_alias=True))
            if precision_rejected_ids
            else paths["final_mapping"].read_bytes()
        ),
        "entity-redirects-v5.json": paths["reviewed_redirects"].read_bytes(),
        "canonical-entities-v5.json": json_bytes(
            final_canonical.model_dump(mode="json", by_alias=True)
        ),
        "graph-unresolved-v5.json": (
            json_bytes(unresolved.model_dump(mode="json", by_alias=True))
            if precision_rejected_ids
            else paths["reviewed_unresolved"].read_bytes()
        ),
    }
    output_hashes = {
        name: hashlib.sha256(content).hexdigest()
        for name, content in output_bytes.items()
    }
    publication = GradientV5PublicationManifest(
        clean_tree_sha256=tree_hash,
        candidate_manifest_sha256=_sha256(paths["candidate_manifest"]),
        reviewed_candidate_manifest_sha256=_sha256(paths["reviewed_manifest"]),
        regulates_precision_review_sha256=_sha256(precision_path),
        ownership_closure_manifest_sha256=_sha256(paths["ownership_closure"]),
        isolate_repair_manifest_sha256=_sha256(paths["isolate_repair_manifest"]),
        final_isolate_review_sha256=_sha256(paths["isolate_final_review"]),
        source_graph_sha256=_sha256(paths["final_graph"]),
        source_mapping_sha256=_sha256(paths["final_mapping"]),
        graph_sha256=output_hashes["clean-graph-v5.json"],
        mapping_sha256=output_hashes["entity-tree-mapping-v5.json"],
        redirects_sha256=output_hashes["entity-redirects-v5.json"],
        canonical_entities_sha256=output_hashes["canonical-entities-v5.json"],
        unresolved_report_sha256=output_hashes["graph-unresolved-v5.json"],
        document_ids=document_ids,
        entity_candidate_count=reviewed.entity_candidate_count,
        relation_candidate_count=reviewed.relation_candidate_count,
        approved_entity_count=len(graph.entities),
        approved_relation_count=len(graph.relations),
        rejected_entity_count=reviewed.rejected_entity_count,
        rejected_relation_count=reviewed.rejected_relation_count + len(precision_rejected_ids),
        unresolved_count=unresolved.unresolved_count,
        semantic_connected_entity_count=semantic_count,
        retrieval_only_entity_count=len(graph.entities) - semantic_count,
        provision_count=provision_count,
        ownership_count=ownership_count,
        added_ownership_count=closure.added_ownership_count,
        isolate_decision_count=isolate_final.decision_count,
        applied_isolate_repair_count=isolate_repair.applied_repair_count,
        regulates_precision_sample_count=precision.sample_count,
        regulates_precision=precision.precision,
        precision_rejected_relation_ids=precision_rejected_ids,
    )
    output_bytes["graph-build-v5.manifest.json"] = json_bytes(
        publication.model_dump(mode="json", by_alias=True)
    )
    processed = root / "data/processed"
    for name, content in output_bytes.items():
        output_path = processed / name
        if output_path.exists() and output_path.read_bytes() != content:
            raise FileExistsError("refusing to overwrite different Graph v5 publication bytes")
    for name, content in output_bytes.items():
        write_immutable(processed / name, content)
    return publication


__all__ = ["GradientV5PublicationManifest", "publish_gradient_v5"]
