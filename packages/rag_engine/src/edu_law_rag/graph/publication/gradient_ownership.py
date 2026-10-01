"""BOOKRAG_V5_EXPERIMENT: prepare LLM ownership-repair contexts for reviewed v5."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.canonicalization import CanonicalEntitySet
from edu_law_rag.graph.entities.contracts import ExtractionNode
from edu_law_rag.graph.entities.gradient_journal import CallJournal, json_bytes, write_immutable
from edu_law_rag.graph.entities.gradient_repair_journal import RepairingCallJournal
from edu_law_rag.graph.models import (
    V2_RELATION_TYPES,
    EntityGraph,
    EntityType,
    RelationType,
    ReviewStatus,
)
from edu_law_rag.graph.publication.builder import (
    CandidateKind,
    DecisionStatus,
    GraphReviewManifest,
    RelationTreeMapping,
    TreeMappingArtifact,
    validate_review_coverage,
)
from edu_law_rag.graph.publication.gradient_candidate import (
    GradientReviewedCandidateManifest,
)
from edu_law_rag.graph.relations.candidates import (
    ConsolidatedRelationCandidate,
    RelationCandidateSet,
)
from edu_law_rag.graph.relations.extraction import (
    RELATION_EXTRACTION_PROMPT_VERSION_V3,
    RelationEntityRef,
    RelationExtractionContext,
    RelationExtractionResult,
    RelationExtractor,
)
from edu_law_rag.providers.chat import ChatMessage, JsonChatProvider
from edu_law_rag.retrieval.contracts import ContractModel


class GradientOwnershipBatchManifest(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["OWNERSHIP_REPAIR_REQUIRED"] = "OWNERSHIP_REPAIR_REQUIRED"
    clean_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewed_candidate_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewed_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_entities_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_version: Literal["relation-extraction-v10-coverage-deepseek-json"] = (
        "relation-extraction-v10-coverage-deepseek-json"
    )
    context_batch_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context_count: int = Field(ge=1)
    ownership_gap_entity_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_coverage(self) -> Self:
        if self.context_count != len(self.ownership_gap_entity_ids):
            raise ValueError("ownership context count must cover every gap")
        if self.ownership_gap_entity_ids != tuple(sorted(set(self.ownership_gap_entity_ids))):
            raise ValueError("ownership gap IDs must be unique and sorted")
        return self


class GradientOwnershipExtractionReport(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["COMPLETED"] = "COMPLETED"
    batch_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_name: Literal["DeepSeek-V4-Flash", "deepseek-flash"] = "deepseek-flash"
    prompt_version: Literal["relation-extraction-v10-coverage-deepseek-json"] = (
        "relation-extraction-v10-coverage-deepseek-json"
    )
    target_context_ids: tuple[str, ...] = Field(min_length=1)
    successful_context_count: int = Field(ge=1)
    results: tuple[RelationExtractionResult, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_results(self) -> Self:
        if self.successful_context_count != len(self.results):
            raise ValueError("ownership successful count differs from results")
        result_ids = tuple(result.context_id for result in self.results)
        if result_ids != self.target_context_ids:
            raise ValueError("ownership results must exactly cover ordered contexts")
        return self


class GradientOwnershipRunManifest(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["OWNERSHIP_CANDIDATE_READY_FOR_REVIEW"] = (
        "OWNERSHIP_CANDIDATE_READY_FOR_REVIEW"
    )
    review_status: Literal["UNREVIEWED"] = "UNREVIEWED"
    batch_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    extraction_report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context_count: int = Field(ge=1)
    relation_candidate_count: int = Field(ge=1)


class GradientOwnershipReviewSources(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    canonical_entities_path: Path
    canonical_entities_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    relation_candidates_path: Path
    relation_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_run_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class GradientOwnershipClosureManifest(ContractModel):
    schema_version: Literal["5.0"] = "5.0"
    status: Literal["OWNERSHIP_CLOSED_REVIEWED_CANDIDATE"] = (
        "OWNERSHIP_CLOSED_REVIEWED_CANDIDATE"
    )
    reviewed_candidate_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_run_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ownership_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mapping_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entity_count: int = Field(ge=1)
    relation_count: int = Field(ge=1)
    provision_count: int = Field(ge=1)
    ownership_count: int = Field(ge=1)
    added_ownership_count: int = Field(ge=1)
    added_relation_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_closure(self) -> Self:
        if self.ownership_count != self.provision_count:
            raise ValueError("closed v5 ownership must cover every provision")
        if self.added_ownership_count != len(self.added_relation_ids):
            raise ValueError("added v5 ownership count differs from relation IDs")
        if self.added_relation_ids != tuple(sorted(set(self.added_relation_ids))):
            raise ValueError("added v5 ownership relation IDs must be unique and sorted")
        return self


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_tree(path: Path) -> tuple[dict[str, dict[str, object]], dict[str, str]]:
    payload = json.loads(path.read_bytes())
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("ownership repair requires a published clean Tree")
    nodes: dict[str, dict[str, object]] = {}
    numbers: dict[str, str] = {}
    for document in payload.get("documents", []):
        document_id = document.get("documentId")
        number = document.get("documentNumber")
        if not isinstance(document_id, str) or not isinstance(number, str):
            raise ValueError("ownership repair Tree document metadata is incomplete")
        numbers[document_id] = number
        for node in document.get("nodes", []):
            node_id = node.get("nodeId")
            if not isinstance(node_id, str) or node_id in nodes:
                raise ValueError("ownership repair Tree node IDs must be unique")
            nodes[node_id] = node
    return nodes, numbers


def _entity_document(
    entity_id: str, graph: EntityGraph, nodes: dict[str, dict[str, object]]
) -> str:
    entity = next(item for item in graph.entities if item.entity_id == entity_id)
    documents = {
        str(nodes[evidence.node_id].get("documentId")) for evidence in entity.evidence
    }
    if len(documents) != 1 or "None" in documents:
        raise ValueError("ownership repair entity must belong to one logical document")
    return next(iter(documents))


def _extraction_node(raw: dict[str, object]) -> ExtractionNode:
    provenance = raw.get("provenance")
    if not isinstance(provenance, dict):
        raise ValueError("ownership source node is missing canonical page provenance")
    page_start = provenance.get("canonicalPageStart")
    page_end = provenance.get("canonicalPageEnd")
    if not isinstance(page_start, int) or not isinstance(page_end, int):
        raise ValueError("ownership source node has invalid canonical page provenance")
    hierarchy = raw.get("hierarchyPath")
    text = raw.get("normalizedText")
    node_id = raw.get("nodeId")
    node_type = raw.get("nodeType")
    if (
        not isinstance(hierarchy, list)
        or not all(isinstance(item, str) for item in hierarchy)
        or not isinstance(text, str)
        or not isinstance(node_id, str)
        or not isinstance(node_type, str)
    ):
        raise ValueError("ownership source node is malformed")
    return ExtractionNode(
        node_id=node_id,
        node_type=node_type,
        hierarchy_path=tuple(hierarchy),
        normalized_text=text,
        page_start=page_start,
        page_end=page_end,
    )


def prepare_gradient_ownership_batch(
    *, repository_root: Path, candidate_manifest_path: Path
) -> GradientOwnershipBatchManifest:
    root = repository_root.resolve()
    candidate_manifest = candidate_manifest_path.resolve()
    runs = (root / "data/graph_extraction/bookrag-v5/er-runs").resolve()
    if (
        candidate_manifest.name != "candidate-manifest.json"
        or candidate_manifest.parent.parent != runs
    ):
        raise ValueError("ownership repair requires a direct v5 candidate run")
    review_directory = candidate_manifest.parent / "review"
    reviewed_manifest_path = review_directory / "reviewed-candidate.manifest.json"
    graph_path = review_directory / "reviewed-graph-v5.json"
    canonical_path = review_directory / "canonical-entities-v5-reviewed.json"
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    if any(
        not path.is_file()
        for path in (reviewed_manifest_path, graph_path, canonical_path, tree_path)
    ):
        raise ValueError("ownership repair is missing reviewed v5 inputs")
    reviewed = GradientReviewedCandidateManifest.model_validate_json(
        reviewed_manifest_path.read_bytes()
    )
    graph = EntityGraph.model_validate_json(graph_path.read_bytes())
    canonical = CanonicalEntitySet.model_validate_json(canonical_path.read_bytes())
    if (
        reviewed.clean_tree_sha256 != _sha256(tree_path)
        or reviewed.graph_sha256 != _sha256(graph_path)
        or reviewed.canonical_entities_sha256 != _sha256(canonical_path)
        or graph.clean_tree_sha256 != reviewed.clean_tree_sha256
        or canonical.clean_tree_sha256 != reviewed.clean_tree_sha256
        or {entity.entity_id for entity in graph.entities}
        != {entity.entity_id for entity in canonical.entities}
    ):
        raise ValueError("ownership repair reviewed provenance is inconsistent")
    if not reviewed.ownership_gap_entity_ids:
        raise ValueError("reviewed v5 candidate has no ownership gaps")

    nodes, document_numbers = _load_tree(tree_path)
    entities = {entity.entity_id: entity for entity in graph.entities}
    document_entities: dict[str, str] = {}
    for entity in graph.entities:
        if entity.entity_type is EntityType.DOCUMENT:
            document_id = _entity_document(entity.entity_id, graph, nodes)
            if document_id in document_entities:
                raise ValueError("ownership repair has duplicate DOCUMENT entities")
            document_entities[document_id] = entity.entity_id
    contexts: list[RelationExtractionContext] = []
    for entity_id in reviewed.ownership_gap_entity_ids:
        provision = entities.get(entity_id)
        if provision is None or provision.entity_type is not EntityType.PROVISION:
            raise ValueError("ownership gap must reference an active PROVISION")
        document_id = _entity_document(entity_id, graph, nodes)
        document_entity_id = document_entities.get(document_id)
        if document_entity_id is None:
            raise ValueError("ownership gap has no DOCUMENT entity for its logical source")
        document_entity = entities[document_entity_id]
        evidence_node_ids = tuple(sorted({item.node_id for item in provision.evidence}))
        if any(node_id not in nodes for node_id in evidence_node_ids):
            raise ValueError("ownership gap evidence references an unknown Tree node")
        identity = hashlib.sha256(
            f"{reviewed.graph_sha256}\0{entity_id}".encode()
        ).hexdigest()[:16]
        local_entities = tuple(
            sorted((document_entity, provision), key=lambda item: item.entity_id)
        )
        local_ids = tuple(entity.entity_id for entity in local_entities)
        contexts.append(
            RelationExtractionContext(
                context_id=f"gradient-ownership:{identity}",
                document_id=document_id,
                document_number=document_numbers[document_id],
                document_entity_id=document_entity_id,
                allowed_relation_types=V2_RELATION_TYPES,
                local_entity_ids=local_ids,
                audit_entity_ids=(entity_id,),
                entities=tuple(
                    RelationEntityRef(
                        entity_id=entity.entity_id,
                        entity_type=entity.entity_type,
                        canonical_name=entity.canonical_name,
                        aliases=entity.aliases,
                    )
                    for entity in local_entities
                ),
                nodes=tuple(_extraction_node(nodes[node_id]) for node_id in evidence_node_ids),
            )
        )
    contexts.sort(key=lambda item: item.context_id)
    batch_bytes = (
        "\n".join(context.model_dump_json(by_alias=True) for context in contexts) + "\n"
    ).encode("utf-8")
    output_directory = review_directory / "ownership"
    write_immutable(output_directory / "contexts.jsonl", batch_bytes)
    manifest = GradientOwnershipBatchManifest(
        clean_tree_sha256=reviewed.clean_tree_sha256,
        reviewed_candidate_manifest_sha256=_sha256(reviewed_manifest_path),
        reviewed_graph_sha256=reviewed.graph_sha256,
        canonical_entities_sha256=reviewed.canonical_entities_sha256,
        context_batch_sha256=hashlib.sha256(batch_bytes).hexdigest(),
        context_count=len(contexts),
        ownership_gap_entity_ids=reviewed.ownership_gap_entity_ids,
    )
    write_immutable(
        output_directory / "batch-manifest.json",
        json_bytes(manifest.model_dump(mode="json", by_alias=True)),
    )
    return manifest


def _ownership_json_object(raw: str, context: RelationExtractionContext) -> str:
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("ownership response must be a JSON object")
    relations = value.get("relations")
    if not isinstance(relations, list) or len(relations) != 1:
        raise ValueError("ownership response must contain exactly one MAPPED_TO")
    relation = relations[0]
    if (
        not isinstance(relation, dict)
        or relation.get("relationType") != RelationType.MAPPED_TO.value
        or relation.get("sourceEntityId") != context.audit_entity_ids[0]
        or relation.get("targetEntityId") != context.document_entity_id
    ):
        raise ValueError("ownership response must use the reviewed provision and source document")
    return raw


class _JournaledProvider:
    def __init__(
        self,
        journal: CallJournal | RepairingCallJournal,
        *,
        model: str,
    ) -> None:
        self._journal = journal
        self.model = model

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        context = RelationExtractionContext.model_validate_json(messages[1].content)
        if len(context.audit_entity_ids) != 1:
            raise ValueError("ownership journal requires one audited provision")
        return self._journal.complete(
            tuple(messages),
            lambda raw: _ownership_json_object(raw, context),
        )


def _load_ownership_contexts(path: Path) -> tuple[RelationExtractionContext, ...]:
    contexts = tuple(
        RelationExtractionContext.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    if tuple(context.context_id for context in contexts) != tuple(
        sorted(context.context_id for context in contexts)
    ):
        raise ValueError("ownership contexts must be sorted")
    return contexts


def run_gradient_ownership_extraction(
    *,
    repository_root: Path,
    candidate_manifest_path: Path,
    provider: JsonChatProvider,
    workers: int = 4,
    retry_failed: bool = False,
) -> GradientOwnershipRunManifest:
    if not 1 <= workers <= 8:
        raise ValueError("ownership workers must be between one and eight")
    if provider.model not in {"deepseek-flash", "DeepSeek-V4-Flash"}:
        raise ValueError("ownership extraction requires the locked DeepSeek Flash model")
    batch = prepare_gradient_ownership_batch(
        repository_root=repository_root,
        candidate_manifest_path=candidate_manifest_path,
    )
    review_directory = candidate_manifest_path.resolve().parent / "review"
    ownership_directory = review_directory / "ownership"
    batch_manifest_path = ownership_directory / "batch-manifest.json"
    context_path = ownership_directory / "contexts.jsonl"
    canonical_path = review_directory / "canonical-entities-v5-reviewed.json"
    if batch.context_batch_sha256 != _sha256(context_path):
        raise ValueError("ownership context batch hash mismatch")
    config_bytes = json_bytes(
        {
            "experiment": "BOOKRAG_V5_EXPERIMENT",
            "stage": "OWNERSHIP_REPAIR_EXTRACTION",
            "batchManifestSha256": _sha256(batch_manifest_path),
            "canonicalEntitiesSha256": _sha256(canonical_path),
            "model": provider.model,
            "promptVersion": RELATION_EXTRACTION_PROMPT_VERSION_V3,
            "attempts": 3,
            "repairEnabled": retry_failed,
        }
    )
    config_hash = hashlib.sha256(config_bytes).hexdigest()
    run_directory = ownership_directory / config_hash[:16]
    write_immutable(run_directory / "config.json", config_bytes)
    base_journal = CallJournal(
        run_directory / "c",
        provider,
        config_sha256=config_hash,
    )
    base_journal.directory.mkdir(parents=True, exist_ok=True)
    journal: CallJournal | RepairingCallJournal = base_journal
    if retry_failed:
        repair_config = json_bytes(
            {
                "parentConfigSha256": config_hash,
                "repairPromptVersion": "REPAIR_JSON_ONLY_V1",
                "attempts": 3,
            }
        )
        repair_hash = hashlib.sha256(repair_config).hexdigest()
        write_immutable(run_directory / "repair-config.json", repair_config)
        repair_journal = CallJournal(
            run_directory / "r",
            provider,
            config_sha256=repair_hash,
        )
        repair_journal.directory.mkdir(parents=True, exist_ok=True)
        journal = RepairingCallJournal(
            base=base_journal,
            repair=repair_journal,
        )
    extractor = RelationExtractor(
        _JournaledProvider(journal, model=provider.model),
        prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3,
    )
    contexts = _load_ownership_contexts(context_path)
    results_by_id: dict[str, RelationExtractionResult] = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(extractor.extract, context): context for context in contexts}
        for future in as_completed(futures):
            context = futures[future]
            result = future.result()
            if result.context_id != context.context_id:
                raise ValueError("ownership extraction returned the wrong context identity")
            if (
                len(result.relations) != 1
                or result.relations[0].relation_type is not RelationType.MAPPED_TO
                or result.relations[0].source_entity_id != context.audit_entity_ids[0]
                or result.relations[0].target_entity_id != context.document_entity_id
                or result.relations[0].review_status is not ReviewStatus.UNREVIEWED
            ):
                raise ValueError("ownership extraction must propose exactly one grounded MAPPED_TO")
            results_by_id[context.context_id] = result
    target_ids = tuple(context.context_id for context in contexts)
    ordered_results = tuple(results_by_id[context_id] for context_id in target_ids)
    report = GradientOwnershipExtractionReport(
        batch_manifest_sha256=_sha256(batch_manifest_path),
        config_sha256=config_hash,
        target_context_ids=target_ids,
        successful_context_count=len(ordered_results),
        results=ordered_results,
    )
    report_bytes = json_bytes(report.model_dump(mode="json", by_alias=True))
    report_path = run_directory / "extraction-report.json"
    write_immutable(report_path, report_bytes)
    report_hash = hashlib.sha256(report_bytes).hexdigest()
    relations = tuple(result.relations[0] for result in ordered_results)
    candidates = RelationCandidateSet(
        schema_version="2.0",
        clean_tree_sha256=batch.clean_tree_sha256,
        canonical_entity_set_sha256=batch.canonical_entities_sha256,
        extraction_report_sha256=report_hash,
        model_name=provider.model,
        prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3,
        source_context_count=len(contexts),
        raw_candidate_count=len(relations),
        candidate_count=len(relations),
        candidates=tuple(
            sorted(
                (
                    ConsolidatedRelationCandidate(
                        relation=relation,
                        source_context_ids=(result.context_id,),
                    )
                    for result, relation in zip(ordered_results, relations, strict=True)
                ),
                key=lambda item: item.relation.relation_id,
            )
        ),
    )
    candidate_bytes = json_bytes(candidates.model_dump(mode="json", by_alias=True))
    candidate_path = run_directory / "relation-candidates.json"
    write_immutable(candidate_path, candidate_bytes)
    candidate_hash = hashlib.sha256(candidate_bytes).hexdigest()
    manifest = GradientOwnershipRunManifest(
        batch_manifest_sha256=_sha256(batch_manifest_path),
        config_sha256=config_hash,
        extraction_report_sha256=report_hash,
        relation_candidates_sha256=candidate_hash,
        context_count=len(contexts),
        relation_candidate_count=len(relations),
    )
    write_immutable(
        run_directory / "run-manifest.json",
        json_bytes(manifest.model_dump(mode="json", by_alias=True)),
    )
    return manifest


def prepare_gradient_ownership_review_sources(
    *,
    repository_root: Path,
    candidate_manifest_path: Path,
    ownership_run_manifest_path: Path,
) -> GradientOwnershipReviewSources:
    repository = repository_root.resolve()
    candidate = candidate_manifest_path.resolve()
    run_manifest_path = ownership_run_manifest_path.resolve()
    runs = (repository / "data/graph_extraction/bookrag-v5/er-runs").resolve()
    ownership_directory = candidate.parent / "review/ownership"
    if (
        candidate.name != "candidate-manifest.json"
        or candidate.parent.parent != runs
        or run_manifest_path.name != "run-manifest.json"
        or run_manifest_path.parent.parent != ownership_directory
    ):
        raise ValueError("ownership review sources must belong to the selected v5 candidate")
    run_manifest = GradientOwnershipRunManifest.model_validate_json(
        run_manifest_path.read_bytes()
    )
    if run_manifest_path.parent.name != run_manifest.config_sha256[:16]:
        raise ValueError("ownership run directory differs from its config hash")
    config_path = run_manifest_path.parent / "config.json"
    report_path = run_manifest_path.parent / "extraction-report.json"
    relation_path = run_manifest_path.parent / "relation-candidates.json"
    canonical_path = candidate.parent / "review/canonical-entities-v5-reviewed.json"
    source_paths = (config_path, report_path, relation_path, canonical_path)
    if any(not path.is_file() for path in source_paths):
        raise ValueError("ownership review is missing a run source artifact")
    relation_set = RelationCandidateSet.model_validate_json(relation_path.read_bytes())
    if (
        run_manifest.config_sha256 != _sha256(config_path)
        or run_manifest.extraction_report_sha256 != _sha256(report_path)
        or run_manifest.relation_candidates_sha256 != _sha256(relation_path)
        or relation_set.canonical_entity_set_sha256 != _sha256(canonical_path)
        or relation_set.candidate_count != run_manifest.relation_candidate_count
    ):
        raise ValueError("ownership review run provenance is inconsistent")
    return GradientOwnershipReviewSources(
        canonical_entities_path=canonical_path,
        canonical_entities_sha256=_sha256(canonical_path),
        relation_candidates_path=relation_path,
        relation_candidates_sha256=_sha256(relation_path),
        ownership_run_manifest_sha256=_sha256(run_manifest_path),
    )


def apply_gradient_ownership_repairs(
    *,
    repository_root: Path,
    candidate_manifest_path: Path,
    ownership_run_manifest_path: Path,
) -> GradientOwnershipClosureManifest:
    sources = prepare_gradient_ownership_review_sources(
        repository_root=repository_root,
        candidate_manifest_path=candidate_manifest_path,
        ownership_run_manifest_path=ownership_run_manifest_path,
    )
    run_directory = ownership_run_manifest_path.resolve().parent
    review_directory = candidate_manifest_path.resolve().parent / "review"
    reviewed_manifest_path = review_directory / "reviewed-candidate.manifest.json"
    graph_path = review_directory / "reviewed-graph-v5.json"
    mapping_path = review_directory / "reviewed-mapping-v5.json"
    final_review_path = run_directory / "final-review.json"
    tree_path = repository_root.resolve() / "data/processed/clean-tree-v1-1.json"
    if any(
        not path.is_file()
        for path in (
            reviewed_manifest_path,
            graph_path,
            mapping_path,
            final_review_path,
            tree_path,
        )
    ):
        raise ValueError("ownership closure is missing a reviewed source artifact")
    reviewed = GradientReviewedCandidateManifest.model_validate_json(
        reviewed_manifest_path.read_bytes()
    )
    graph = EntityGraph.model_validate_json(graph_path.read_bytes())
    mapping = TreeMappingArtifact.model_validate_json(mapping_path.read_bytes())
    candidates = RelationCandidateSet.model_validate_json(
        sources.relation_candidates_path.read_bytes()
    )
    review = GraphReviewManifest.model_validate_json(final_review_path.read_bytes())
    if (
        reviewed.graph_sha256 != _sha256(graph_path)
        or reviewed.mapping_sha256 != _sha256(mapping_path)
        or reviewed.canonical_entities_sha256 != sources.canonical_entities_sha256
        or graph.clean_tree_sha256 != _sha256(tree_path)
        or mapping.clean_tree_sha256 != graph.clean_tree_sha256
        or review.schema_version != "2.0"
        or review.canonical_entity_set_sha256 != sources.canonical_entities_sha256
        or review.relation_candidates_sha256 != sources.relation_candidates_sha256
    ):
        raise ValueError("ownership closure provenance is inconsistent")
    candidate_relations = {
        candidate.relation.relation_id: candidate.relation
        for candidate in candidates.candidates
    }
    validate_review_coverage(
        review,
        entity_candidate_ids=set(),
        relation_candidate_ids=set(candidate_relations),
    )
    decisions = {
        decision.candidate_id: decision
        for decision in review.decisions
        if decision.candidate_kind is CandidateKind.RELATION
    }
    if any(
        decisions[relation_id].decision is not DecisionStatus.APPROVED
        for relation_id in candidate_relations
    ):
        raise ValueError("every ownership repair candidate requires final approval")

    nodes, _ = _load_tree(tree_path)
    entities = {entity.entity_id: entity for entity in graph.entities}
    existing_relation_ids = {relation.relation_id for relation in graph.relations}
    ownership_counts: dict[str, int] = {}
    for relation in graph.relations:
        if relation.relation_type is RelationType.MAPPED_TO:
            ownership_counts[relation.source_entity_id] = (
                ownership_counts.get(relation.source_entity_id, 0) + 1
            )
    additions = []
    addition_mappings = []
    for relation_id, relation in sorted(candidate_relations.items()):
        source = entities.get(relation.source_entity_id)
        target = entities.get(relation.target_entity_id)
        if (
            relation_id in existing_relation_ids
            or relation.relation_type is not RelationType.MAPPED_TO
            or source is None
            or target is None
            or source.entity_type is not EntityType.PROVISION
            or target.entity_type is not EntityType.DOCUMENT
            or source.entity_id in ownership_counts
        ):
            raise ValueError("ownership repair candidate violates graph endpoints")
        if _entity_document(source.entity_id, graph, nodes) != _entity_document(
            target.entity_id, graph, nodes
        ):
            raise ValueError("ownership repair candidate crosses logical documents")
        evidence_nodes = tuple(sorted({item.node_id for item in relation.evidence}))
        source_evidence_nodes = {item.node_id for item in source.evidence}
        if not evidence_nodes or not set(evidence_nodes).issubset(source_evidence_nodes):
            raise ValueError("ownership repair evidence must come from the provision")
        for evidence in relation.evidence:
            text = nodes[evidence.node_id].get("normalizedText")
            if not isinstance(text, str) or evidence.quote not in text:
                raise ValueError("ownership repair evidence is not verbatim in clean Tree")
        additions.append(relation.model_copy(update={"review_status": ReviewStatus.APPROVED}))
        addition_mappings.append(
            RelationTreeMapping(
                relation_id=relation_id,
                supporting_node_ids=evidence_nodes,
            )
        )
        ownership_counts[source.entity_id] = 1

    provision_ids = {
        entity.entity_id for entity in graph.entities if entity.entity_type is EntityType.PROVISION
    }
    if set(ownership_counts) != provision_ids or any(
        count != 1 for count in ownership_counts.values()
    ):
        raise ValueError("ownership repair did not close every active provision")
    repaired_graph = graph.model_copy(
        update={
            "relations": tuple(
                sorted((*graph.relations, *additions), key=lambda item: item.relation_id)
            )
        }
    )
    repaired_mapping = mapping.model_copy(
        update={
            "relation_mapping_count": len(mapping.relation_mappings)
            + len(addition_mappings),
            "relation_mappings": tuple(
                sorted(
                    (*mapping.relation_mappings, *addition_mappings),
                    key=lambda item: item.relation_id,
                )
            ),
        }
    )
    graph_output_path = run_directory / "ownership-closed-graph-v5.json"
    mapping_output_path = run_directory / "ownership-closed-mapping-v5.json"
    graph_bytes = json_bytes(repaired_graph.model_dump(mode="json", by_alias=True))
    mapping_bytes = json_bytes(repaired_mapping.model_dump(mode="json", by_alias=True))
    write_immutable(graph_output_path, graph_bytes)
    write_immutable(mapping_output_path, mapping_bytes)
    manifest = GradientOwnershipClosureManifest(
        reviewed_candidate_manifest_sha256=_sha256(reviewed_manifest_path),
        ownership_run_manifest_sha256=_sha256(ownership_run_manifest_path),
        ownership_candidates_sha256=sources.relation_candidates_sha256,
        ownership_review_sha256=_sha256(final_review_path),
        source_graph_sha256=_sha256(graph_path),
        source_mapping_sha256=_sha256(mapping_path),
        graph_sha256=hashlib.sha256(graph_bytes).hexdigest(),
        mapping_sha256=hashlib.sha256(mapping_bytes).hexdigest(),
        entity_count=len(repaired_graph.entities),
        relation_count=len(repaired_graph.relations),
        provision_count=len(provision_ids),
        ownership_count=len(ownership_counts),
        added_ownership_count=len(additions),
        added_relation_ids=tuple(relation.relation_id for relation in additions),
    )
    write_immutable(
        run_directory / "ownership-closure.manifest.json",
        json_bytes(manifest.model_dump(mode="json", by_alias=True)),
    )
    return manifest


__all__ = [
    "GradientOwnershipBatchManifest",
    "GradientOwnershipClosureManifest",
    "GradientOwnershipExtractionReport",
    "GradientOwnershipRunManifest",
    "GradientOwnershipReviewSources",
    "prepare_gradient_ownership_batch",
    "prepare_gradient_ownership_review_sources",
    "apply_gradient_ownership_repairs",
    "run_gradient_ownership_extraction",
]
