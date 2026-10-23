from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import yaml
from qdrant_client import QdrantClient

from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.query_factory import (
    QueryProviders,
    build_query_providers,
    runtime_deep_thinking,
)
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.bookrag.bookindex import BookIndex
from edu_law_rag.retrieval.bookrag.bookindex_operators import (
    BookIndexAblation,
    BookIndexFusion,
    BookIndexOperators,
    BookRAGProfile,
)
from edu_law_rag.retrieval.bookrag.bundle import (
    MODEL_ID,
    MODEL_REVISION,
    BookRAGConfig,
    load_bundle,
)
from edu_law_rag.retrieval.bookrag.concept_linking import ConceptLinker
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.bookrag.operators import (
    BookRAGRankingProfile,
    PaperStyleRetriever,
    RankingSettings,
    ranking_bundle_path,
)
from edu_law_rag.retrieval.bookrag.planner import BookIndexPlanner, QueryPlanner
from edu_law_rag.retrieval.bookrag.relations import relate
from edu_law_rag.retrieval.bookrag.retriever import BookRAGRetriever
from edu_law_rag.retrieval.bookrag.selection import HierarchyOrder, SelectionPolicy
from edu_law_rag.retrieval.bookrag.structure import BookRAGStructureProfile, StructureContext
from edu_law_rag.retrieval.bookrag.vectors import EmbeddingStore
from edu_law_rag.retrieval.content import ContentStrategy, load_content_units
from edu_law_rag.retrieval.cross_encoder import CrossEncoderClient, CrossEncoderReranker
from edu_law_rag.retrieval.evidence_reranking import EvidenceReranker, RerankMode
from edu_law_rag.retrieval.family_hybrid import (
    FamilyHybridRetriever,
    FamilyHybridSettings,
    HybridProfile,
)
from edu_law_rag.retrieval.hybrid import HybridRetriever
from edu_law_rag.retrieval.requirement_support import RequirementPlanner, SupportSelector
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.retrieval.span_support import SpanRequirementPlanner, SpanSupportSelector
from edu_law_rag.retrieval.standard.embeddings import DenseEncoder
from edu_law_rag.retrieval.standard.index import IndexManifest, create_sparse_encoder, sha256_file
from edu_law_rag.retrieval.standard.validation import validate_payloads, validate_standard_index
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.answer_led import AnswerWorkflowProfile, validate_answer_workflow_profile
from edu_law_rag.workflow.article_merge import ArticleMergeSettings, EvidenceUnitProfile
from edu_law_rag.workflow.clarification import ClarificationProfile
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import GroundedAnswerProfile
from edu_law_rag.workflow.plan_axes import PlanProfile
from edu_law_rag.workflow.question_bound import validate_profile
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.source_reference_models import validate_reference_profile
from edu_law_rag.workflow.source_selection import SourceSelector
from edu_law_rag.workflow.version_plan import (
    VersionAblation,
    VersionPairsProfile,
    VersionScopeProfile,
    bind_subquery,
)

BOOKRAG_CONFIG = Path("configs/retrieval/bookrag-v1.yaml")
HYBRID_CONFIG = Path("configs/retrieval/standard-v1-3.yaml")

# ADR-0113 (user, 23/10/2026): the best measured configuration — router V4 + BookRAG
# Plan-and-Solve + thinking DEEP + graph pool + Article merge (system-overview §6) — is the
# default of the served app. Experiment harnesses call build_workflow_runtime directly and keep
# the legacy factory defaults, so locked receipts stay reproducible.
BEST_PROFILE_ENVIRONMENT: Mapping[str, str] = {
    "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V4.value,
    "ADAPTIVE_CLARIFICATION_PROFILE": ClarificationProfile.APPLICABILITY_V1.value,
    "ADAPTIVE_HYBRID_PROFILE": HybridProfile.FAMILY_V1.value,
    "ADAPTIVE_EVIDENCE_UNIT_PROFILE": EvidenceUnitProfile.ARTICLE_MERGE_V1.value,
    "ADAPTIVE_BOOKRAG_RANKING_PROFILE": BookRAGRankingProfile.GRAPH_PRIOR_V1.value,
    "ADAPTIVE_ANSWER_PROFILE": GroundedAnswerProfile.COMPACT_V2.value,
    "ADAPTIVE_BOOKRAG_ANSWER_PROFILE": BookRAGAnswerProfile.PLAN_SOLVE_V1.value,
    "EMPIRIOLABS_DEEP_THINKING": "1",
}


def deployment_environment(environment: Mapping[str, str]) -> dict[str, str]:
    """Settings for the served app: anything set explicitly wins; unset keys take the best
    profile, so setting a variable back to ``LEGACY`` still restores the old behaviour."""
    return {**BEST_PROFILE_ENVIRONMENT, **environment}


@dataclass
class WorkflowRuntime:
    workflow: AdaptiveWorkflow
    sources: SourceResolver
    resources: ExitStack
    dense_encoder: DenseEncoder | None = None
    bookrag: BookRAGRetriever | None = None
    article_hybrid: HybridRetriever | None = None
    hybrid_profile: HybridProfile = HybridProfile.ARTICLE_LEGACY

    def close(self) -> None:
        self.resources.close()


def load_bookrag_config(root: Path) -> BookRAGConfig:
    return BookRAGConfig.model_validate(
        yaml.safe_load((root / BOOKRAG_CONFIG).read_text(encoding="utf-8"))
    )


def bookrag_sources(root: Path) -> SourceResolver:
    config = load_bookrag_config(root)
    load_bundle(root, config)
    return SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )


def build_workflow_runtime(
    root: Path, environment: Mapping[str, str], *, providers: QueryProviders | None = None,
    bookrag_config: BookRAGConfig | None = None,
    development_source_review: bool = False,
    development_source_first_review: bool = False,
    development_premise_review: bool = False,
    development_requirements_review: bool = False,
    server_owned_coverage: bool = True,
    source_bound_clarification_release: bool = True,
    sources_first_presentation: bool = False,
    question_bound_answerability: bool = False,
    source_reference_clarification: bool = False,
    typed_clarification: bool = False,
    answer_workflow_profile: AnswerWorkflowProfile | str = AnswerWorkflowProfile.LEGACY,
    clarification_profile: ClarificationProfile | str | None = None,
    hybrid_profile: HybridProfile | str | None = None,
    hierarchy_order: HierarchyOrder | str | None = None,
    router_profile: RouterProfile | str | None = None,
    grounded_answer_profile: GroundedAnswerProfile | str | None = None,
    evidence_unit_profile: EvidenceUnitProfile | str | None = None,
    bookrag_ranking: RankingSettings | None = None,
    bookrag_answer_profile: BookRAGAnswerProfile | str | None = None,
    rule_graph: RuleGraph | None = None,
    bookrag_structure_profile: BookRAGStructureProfile | str | None = None,
    bookrag_profile: BookRAGProfile | str | None = None,
    bookindex_ablation: BookIndexAblation | str = BookIndexAblation.FULL,
    bookindex_legacy_planner: bool = False,
    # T157 E0: the paper's Skyline lost top-5 ranking on dev; text-first is the default.
    bookindex_fusion: BookIndexFusion | str = BookIndexFusion.TEXT_FIRST_POOL,
    version_scope: VersionScopeProfile | str | None = None,
    version_pairs: VersionPairsProfile | str | None = None,
    plan_profile: PlanProfile | str | None = None,
    version_ablation: VersionAblation | str = VersionAblation.NONE,
) -> WorkflowRuntime:
    """Borrow supplied providers for serial comparisons; otherwise own their lifecycle.

    The BookIndex ablation and legacy-planner options exist for the offline E0 replay of
    ADR-0109 only (paper-style ablations; the recorded v1 planner instead of planner v3).
    ``version_ablation`` is the ADR-0111 E3 evaluation-only ablation; it has no environment
    variable, so a deployment cannot switch it on.
    """
    try:
        selected_version_scope = VersionScopeProfile(
            version_scope or environment.get("ADAPTIVE_BOOKRAG_VERSION_SCOPE",
                                             VersionScopeProfile.QUESTION))
        selected_ablation = VersionAblation(version_ablation)
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_BOOKRAG_VERSION_SCOPE") from None
    try:
        selected_pairs = VersionPairsProfile(
            version_pairs or environment.get("ADAPTIVE_BOOKRAG_EDIFF", VersionPairsProfile.OFF))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_BOOKRAG_EDIFF") from None
    try:
        selected_plan = PlanProfile(
            plan_profile or environment.get("ADAPTIVE_PLAN_PROFILE", PlanProfile.PLANNER_V1))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_PLAN_PROFILE") from None
    try:
        selected_units = EvidenceUnitProfile(
            evidence_unit_profile
            or environment.get("ADAPTIVE_EVIDENCE_UNIT_PROFILE", EvidenceUnitProfile.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_EVIDENCE_UNIT_PROFILE") from None
    try:
        selected_answer = GroundedAnswerProfile(
            grounded_answer_profile
            or environment.get("ADAPTIVE_ANSWER_PROFILE", GroundedAnswerProfile.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_ANSWER_PROFILE") from None
    try:
        selected_router = RouterProfile(
            router_profile or environment.get("ADAPTIVE_ROUTER_PROFILE", RouterProfile.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_ROUTER_PROFILE") from None
    try:
        selected_order = HierarchyOrder(
            hierarchy_order
            or environment.get("ADAPTIVE_HIERARCHY_ORDER", HierarchyOrder.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHY_ORDER") from None
    try:
        selected_ranking = BookRAGRankingProfile(
            environment.get(
                "ADAPTIVE_BOOKRAG_RANKING_PROFILE", BookRAGRankingProfile.SKYLINE_LEGACY
            )
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_BOOKRAG_RANKING_PROFILE") from None
    try:
        selected_bookrag_answer = BookRAGAnswerProfile(
            bookrag_answer_profile or environment.get(
                "ADAPTIVE_BOOKRAG_ANSWER_PROFILE", BookRAGAnswerProfile.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_BOOKRAG_ANSWER_PROFILE") from None
    try:
        selected_structure = BookRAGStructureProfile(
            bookrag_structure_profile or environment.get(
                "ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE", BookRAGStructureProfile.OFF)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE") from None
    try:
        selected_bookrag = BookRAGProfile(
            bookrag_profile or environment.get("ADAPTIVE_BOOKRAG_PROFILE", BookRAGProfile.PAPER_V1))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_BOOKRAG_PROFILE") from None
    bookindex = selected_bookrag is BookRAGProfile.BOOKINDEX_V3
    if selected_plan is not PlanProfile.PLANNER_V1 and (bookindex or environment.get(
            "BOOKRAG_SUPPORT_MODE", "DISABLED") != "DISABLED"):
        # ADR-0111 E4 hints replace the default query planner only.
        raise ProviderSettingsError(
            "ADAPTIVE_PLAN_PROFILE needs the default BookRAG planner (PAPER_V1, no support mode)")
    if bookindex and selected_structure is BookRAGStructureProfile.STRUCTURED_V1:
        raise ProviderSettingsError(
            "BOOKINDEX_V3 already runs the relation operators; disable STRUCTURED_V1")
    if bookindex and any(environment.get(key, "DISABLED") != "DISABLED" for key in (
            "BOOKRAG_EVIDENCE_RERANK_MODE", "BOOKRAG_SUPPORT_MODE")):
        raise ProviderSettingsError("BOOKINDEX_V3 cannot combine with BookRAG rerank/support modes")
    rule_graph_tree: str | None = None
    if rule_graph is None and (
        selected_bookrag_answer in (BookRAGAnswerProfile.RULE_GRAPH_V1,
                                    BookRAGAnswerProfile.RULE_CHECK_V1,
                                    BookRAGAnswerProfile.MAP_REDUCE_V1)
        or selected_structure is BookRAGStructureProfile.STRUCTURED_V1
        or bookindex
        or selected_pairs is VersionPairsProfile.EDIFF_PAIRS_V1
    ):
        release = environment.get("ADAPTIVE_RULE_GRAPH_BUNDLE")
        rule_graph = load_rule_graph_release(root, release)
        rule_graph_tree = str(json.loads(
            (root / str(release) / "manifest.json").read_text("utf-8"))["treeSha256"])
    if bookrag_ranking is None and selected_ranking is BookRAGRankingProfile.GRAPH_PRIOR_V1:
        bookrag_ranking = RankingSettings.load(root)
        if bookrag_config is None:
            # ADR-0102: the selected ranking was measured on its own Graph v2 bundle.
            bookrag_config = load_bookrag_config(root).model_copy(
                update={"bundle_path": ranking_bundle_path(root)})
    try:
        selected_hybrid = HybridProfile(
            hybrid_profile
            or environment.get("ADAPTIVE_HYBRID_PROFILE", HybridProfile.ARTICLE_LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HYBRID_PROFILE") from None
    try:
        selected_clarification = ClarificationProfile(
            clarification_profile
            or environment.get("ADAPTIVE_CLARIFICATION_PROFILE", ClarificationProfile.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_CLARIFICATION_PROFILE") from None
    validate_reference_profile(
        typed_clarification, source_reference_clarification, not source_bound_clarification_release,
    )
    selected_answer_profile = validate_answer_workflow_profile(
        answer_workflow_profile, development_source_review, development_source_first_review,
        development_premise_review, development_requirements_review, sources_first_presentation,
        question_bound_answerability, source_reference_clarification,
        environment.get("RETRIEVAL_RERANKER", "DISABLED") != "DISABLED",
        environment.get("BOOKRAG_EVIDENCE_RERANK_MODE", "DISABLED") != "DISABLED",
        environment.get("BOOKRAG_SUPPORT_MODE", "DISABLED") != "DISABLED",
        environment.get("BOOKRAG_SELECTION_POLICY", "FUSED") != "FUSED",
    )
    validate_reference_profile(
        source_reference_clarification, source_bound_clarification_release,
        question_bound_answerability, sources_first_presentation, development_source_review,
        development_source_first_review, development_premise_review,
        development_requirements_review,
    )
    validate_profile(
        question_bound_answerability, sources_first_presentation, development_source_review,
        development_source_first_review, development_premise_review,
        development_requirements_review,
    )
    if sources_first_presentation and (
        development_source_review or development_source_first_review
        or development_premise_review or development_requirements_review
    ):
        raise ValueError("Sources-first presentation cannot combine with research reviewers")
    if development_requirements_review and (
        development_source_review or development_source_first_review or development_premise_review
    ):
        raise ValueError("Frozen requirements cannot combine with earlier review profiles")
    if development_source_first_review and not development_source_review:
        raise ValueError("Source-first review requires the development source-review profile")
    if development_premise_review and (
        not development_source_review or development_source_first_review
    ):
        raise ValueError("Premise review requires source-review without source-first")
    try:
        selection_policy = SelectionPolicy(environment.get("BOOKRAG_SELECTION_POLICY", "FUSED"))
    except ValueError:
        raise ProviderSettingsError("Invalid BOOKRAG_SELECTION_POLICY") from None
    try:
        mode = RerankMode(environment.get("BOOKRAG_EVIDENCE_RERANK_MODE", "DISABLED"))
    except ValueError:
        raise ProviderSettingsError("Invalid BOOKRAG_EVIDENCE_RERANK_MODE") from None
    cross_mode = environment.get("RETRIEVAL_RERANKER", "DISABLED")
    if cross_mode not in ("DISABLED", "VIETNAMESE_REMOTE"):
        raise ProviderSettingsError("Invalid RETRIEVAL_RERANKER")
    if cross_mode != "DISABLED" and mode is not RerankMode.DISABLED:
        raise ProviderSettingsError("RERANK modes T98 and classifier cannot both be enabled")
    if selection_policy is not SelectionPolicy.FUSED and (
        cross_mode != "DISABLED" or mode is not RerankMode.DISABLED
    ):
        raise ProviderSettingsError("Facet selection cannot be combined with RERANK modes")
    support_mode = environment.get("BOOKRAG_SUPPORT_MODE", "DISABLED")
    if support_mode not in ("DISABLED", "REQUIREMENT_SUPPORT", "SPAN_SUPPORT"):
        raise ProviderSettingsError("Invalid BOOKRAG_SUPPORT_MODE")
    if support_mode != "DISABLED" and (
        cross_mode != "DISABLED"
        or mode is not RerankMode.DISABLED
        or selection_policy is not SelectionPolicy.FUSED
    ):
        raise ProviderSettingsError("Support mode cannot be combined with RERANK/facet selection")
    with ExitStack() as resources:
        cross_encoder = None
        if cross_mode == "VIETNAMESE_REMOTE":
            try:
                client = CrossEncoderClient(
                    environment.get("RERANKER_BASE_URL", ""), environment.get("RERANKER_TOKEN", "")
                )
            except ValueError:
                raise ProviderSettingsError(
                    "RERANKER_BASE_URL and RERANKER_TOKEN required"
                ) from None
            resources.callback(client.close)
            cross_encoder = CrossEncoderReranker(client)
        if providers is None:
            providers = resources.enter_context(build_query_providers(
                environment, development_deep_thinking=runtime_deep_thinking(environment)))
        return _build_runtime(
            root,
            providers,
            resources,
            bookrag_config=bookrag_config,
            rerank_mode=mode,
            cross_encoder=cross_encoder,
            selection_policy=selection_policy,
            requirement_support=support_mode != "DISABLED",
            span_support=support_mode == "SPAN_SUPPORT",
            development_source_review=development_source_review,
            development_source_first_review=development_source_first_review,
            development_premise_review=development_premise_review,
            development_requirements_review=development_requirements_review,
            server_owned_coverage=server_owned_coverage,
            source_bound_clarification_release=source_bound_clarification_release,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
            source_reference_clarification=source_reference_clarification,
            typed_clarification=typed_clarification,
            answer_workflow_profile=selected_answer_profile,
            clarification_profile=selected_clarification,
            hybrid_profile=selected_hybrid,
            hierarchy_order=selected_order,
            router_profile=selected_router,
            grounded_answer_profile=selected_answer,
            evidence_unit_profile=selected_units,
            bookrag_ranking=bookrag_ranking,
            bookrag_answer_profile=selected_bookrag_answer,
            rule_graph=rule_graph,
            bookrag_structure_profile=selected_structure,
            bookrag_profile=selected_bookrag,
            bookindex_ablation=BookIndexAblation(bookindex_ablation),
            bookindex_legacy_planner=bookindex_legacy_planner,
            bookindex_fusion=BookIndexFusion(bookindex_fusion),
            rule_graph_tree_sha256=rule_graph_tree,
            version_scope=selected_version_scope,
            version_pairs=selected_pairs,
            plan_profile=selected_plan,
            version_ablation=selected_ablation,
        )


def load_rule_graph_release(root: Path, bundle: str | None) -> RuleGraph:
    """ADR-0104: RULE_GRAPH_V1/RULE_CHECK_V1 read one verified release under data/indexes."""
    if not bundle:
        raise ProviderSettingsError(
            "Profile RULE_GRAPH_V1/RULE_CHECK_V1 requires ADAPTIVE_RULE_GRAPH_BUNDLE")
    path = (root / bundle).resolve()
    if not path.is_relative_to((root / "data/indexes").resolve()) or not path.is_dir():
        raise ProviderSettingsError("ADAPTIVE_RULE_GRAPH_BUNDLE must be a release in data/indexes")
    try:
        return load_rule_graph(path)
    except (OSError, ValueError) as exc:
        raise ProviderSettingsError(f"Legal Rule Graph release is invalid: {exc}") from exc


def _build_runtime(
    root: Path,
    providers: QueryProviders,
    resources: ExitStack,
    *,
    bookrag_config: BookRAGConfig | None = None,
    rerank_mode: RerankMode = RerankMode.DISABLED,
    cross_encoder: CrossEncoderReranker | None = None,
    selection_policy: SelectionPolicy = SelectionPolicy.FUSED,
    requirement_support: bool = False,
    span_support: bool = False,
    development_source_review: bool = False,
    development_source_first_review: bool = False,
    development_premise_review: bool = False,
    development_requirements_review: bool = False,
    server_owned_coverage: bool = True,
    source_bound_clarification_release: bool = True,
    sources_first_presentation: bool = False,
    question_bound_answerability: bool = False,
    source_reference_clarification: bool = False,
    typed_clarification: bool = False,
    answer_workflow_profile: AnswerWorkflowProfile = AnswerWorkflowProfile.LEGACY,
    clarification_profile: ClarificationProfile = ClarificationProfile.LEGACY,
    hybrid_profile: HybridProfile = HybridProfile.ARTICLE_LEGACY,
    hierarchy_order: HierarchyOrder = HierarchyOrder.LEGACY,
    router_profile: RouterProfile = RouterProfile.LEGACY,
    grounded_answer_profile: GroundedAnswerProfile = GroundedAnswerProfile.LEGACY,
    evidence_unit_profile: EvidenceUnitProfile = EvidenceUnitProfile.LEGACY,
    bookrag_ranking: RankingSettings | None = None,
    bookrag_answer_profile: BookRAGAnswerProfile = BookRAGAnswerProfile.LEGACY,
    rule_graph: RuleGraph | None = None,
    bookrag_structure_profile: BookRAGStructureProfile = BookRAGStructureProfile.OFF,
    bookrag_profile: BookRAGProfile = BookRAGProfile.PAPER_V1,
    bookindex_ablation: BookIndexAblation = BookIndexAblation.FULL,
    bookindex_legacy_planner: bool = False,
    bookindex_fusion: BookIndexFusion = BookIndexFusion.TEXT_FIRST_POOL,
    rule_graph_tree_sha256: str | None = None,
    version_scope: VersionScopeProfile = VersionScopeProfile.QUESTION,
    version_pairs: VersionPairsProfile = VersionPairsProfile.OFF,
    plan_profile: PlanProfile = PlanProfile.PLANNER_V1,
    version_ablation: VersionAblation = VersionAblation.NONE,
) -> WorkflowRuntime:
    validate_reference_profile(
        typed_clarification, source_reference_clarification, not source_bound_clarification_release,
    )
    validate_reference_profile(
        source_reference_clarification, source_bound_clarification_release,
        question_bound_answerability, sources_first_presentation, development_source_review,
        development_source_first_review, development_premise_review,
        development_requirements_review,
    )
    root = root.resolve()
    config = bookrag_config if bookrag_config is not None else load_bookrag_config(root)
    records, allowed, bundle = load_bundle(root, config)
    hybrid_config = validate_standard_index(root, root / HYBRID_CONFIG)
    if (
        hybrid_config.dense_model != MODEL_ID
        or hybrid_config.dense_model_revision != MODEL_REVISION
        or hybrid_config.dense_dimension != 1024
        or hybrid_config.dense_query_prefix
        or hybrid_config.dense_passage_prefix
        or hybrid_config.dense_max_sequence_length != 2048
        or sha256_file(root / hybrid_config.clean_tree_path)
        != sha256_file(root / config.bundle_path / "citation-tree.json")
    ):
        raise ValueError("Hybrid and BookRAG must share the pinned embedding/tree contract")
    sources = SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )
    with ExitStack() as retrieval_resources:
        encoder = load_encoder(root, config.model_cache_path)
        encoder_lock = asyncio.Lock()
        client = QdrantClient(path=str(root / hybrid_config.index_path))
        retrieval_resources.callback(client.close)
        manifest = IndexManifest.model_validate_json(
            (root / hybrid_config.manifest_path).read_text(encoding="utf-8")
        )
        if client.count(hybrid_config.collection_name, exact=True).count != manifest.point_count:
            raise ValueError("Hybrid index point count mismatch")
        validate_payloads(
            client,
            hybrid_config.collection_name,
            load_content_units(
                root / hybrid_config.clean_tree_path,
                ContentStrategy.ARTICLE_ONLY,
            ),
        )
        hybrid = HybridRetriever(
            client=client,
            collection_name=hybrid_config.collection_name,
            dense_encoder=encoder,
            sparse_encoder=create_sparse_encoder(hybrid_config, lambda path: root / path),
            candidate_limit=hybrid_config.candidate_limit,
            dense_weight=hybrid_config.dense_rrf_weight,
            lexical_weight=hybrid_config.lexical_rrf_weight,
            lock=encoder_lock,
        )
        store = EmbeddingStore(root / config.bundle_path / "vectors.npz", encoder)
        operators = PaperStyleRetriever(
            records, allowed, bundle, store, selection_policy=selection_policy,
            hierarchy_order=hierarchy_order, ranking=bookrag_ranking,
            document_filter=version_ablation is not VersionAblation.NO_DOC_FILTER,
            subquery_scope=(bind_subquery
                            if version_scope is VersionScopeProfile.SUBQUERY_V1
                            else None),
        )
        retriever = BookRAGRetriever(
            operators,
            (
                (SpanRequirementPlanner if span_support else RequirementPlanner)(
                    AsyncChatAdapter(providers.planner)
                )
                if requirement_support
                else QueryPlanner(AsyncChatAdapter(providers.planner))
            ),
            config.context_bytes,
            lock=encoder_lock,
            sources=sources,
            reranker=EvidenceReranker(AsyncChatAdapter(providers.rerank))
            if rerank_mode is not RerankMode.DISABLED
            else None,
            rerank_mode=rerank_mode,
            support_selector=(SpanSupportSelector if span_support else SupportSelector)(
                AsyncChatAdapter(providers.support)
            )
            if requirement_support
            else None,
            hierarchy_order=hierarchy_order,
        )
        if bookrag_profile is BookRAGProfile.BOOKINDEX_V3:
            retriever = _bookindex_retriever(
                root, config, providers, operators, sources, encoder_lock, hierarchy_order,
                rule_graph, rule_graph_tree_sha256, bookindex_ablation, bookindex_legacy_planner,
                bookindex_fusion,
            )
        selected_hybrid: HybridRetriever | FamilyHybridRetriever = hybrid
        if hybrid_profile is HybridProfile.FAMILY_V1:
            settings = FamilyHybridSettings.load(root)
            selected_hybrid = FamilyHybridRetriever(
                operators, sources, dense_weight=settings.dense_rrf_weight,
                lexical_weight=settings.lexical_rrf_weight,
                candidate_limit=settings.candidate_limit, rank_constant=settings.rank_constant,
                lock=encoder_lock,
            )
        merge = (ArticleMergeSettings.load(root)
                 if evidence_unit_profile is EvidenceUnitProfile.ARTICLE_MERGE_V1 else None)
        workflow = AdaptiveWorkflow(
            provider=AsyncChatAdapter(providers.decision),
            reasoning_provider=AsyncChatAdapter(providers.fast),
            deep_reasoning_provider=AsyncChatAdapter(providers.deep),
            retriever=retriever,
            hybrid_retriever=selected_hybrid,
            hybrid_context_bytes=config.context_bytes,
            sources=sources,
            cross_encoder=cross_encoder,
            source_selector=(
                SourceSelector(
                    AsyncChatAdapter(providers.planner), server_owned_selection=True,
                    scan_batch_size=8,
                    preserve_fitting_nominations=True,
                    backfill_nominations=True,
                )
                if development_source_review else None
            ),
            server_owned_document_coverage=server_owned_coverage or development_source_review,
            source_bound_clarification_release=source_bound_clarification_release,
            rule_bound_review=development_source_review,
            server_owned_rule_witnesses=development_source_review,
            isolated_rule_review=development_source_review,
            source_first_rule_review=development_source_first_review,
            premise_bound_rule_review=development_premise_review,
            frozen_requirement_review=development_requirements_review,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
            source_reference_clarification=source_reference_clarification,
            typed_clarification=typed_clarification,
            select_hierarchy_sources=development_source_review,
            answer_workflow_profile=answer_workflow_profile,
            clarification_profile=clarification_profile,
            router_profile=router_profile,
            answer_profile=grounded_answer_profile,
            article_merge_bytes=merge.max_article_bytes if merge else None,
            article_merge_head=merge.head_units if merge else None,
            bookrag_answer_profile=bookrag_answer_profile,
            rule_graph=rule_graph,
            bookrag_structure=(
                StructureContext(TreeIndex.from_citation_tree(
                    root / config.bundle_path / "citation-tree.json"), sources, rule_graph)
                if bookrag_structure_profile is BookRAGStructureProfile.STRUCTURED_V1 else None
            ),
            version_ablation=version_ablation,
            plan_profile=plan_profile,
            version_pairs=(
                _version_pairs(root, config, sources, rule_graph, rule_graph_tree_sha256)
                if version_pairs is VersionPairsProfile.EDIFF_PAIRS_V1 else None
            ),
        )
        resources.callback(retrieval_resources.pop_all().close)
        return WorkflowRuntime(workflow=workflow, sources=sources, resources=resources.pop_all(),
                               dense_encoder=encoder, bookrag=retriever, article_hybrid=hybrid,
                               hybrid_profile=hybrid_profile)


def _version_pairs(
    root: Path, config: BookRAGConfig, sources: SourceResolver, rule_graph: RuleGraph | None,
    rule_graph_tree_sha256: str | None,
) -> StructureContext:
    """ADR-0111 EDIFF_PAIRS_V1: the LRG alignments over the serving Tree."""
    if rule_graph is None:
        raise ValueError("EDIFF_PAIRS_V1 needs a verified Legal Rule Graph release")
    tree = TreeIndex.from_citation_tree(root / config.bundle_path / "citation-tree.json")
    if rule_graph_tree_sha256 is not None and tree.source_sha256 != rule_graph_tree_sha256:
        raise ValueError("Legal Rule Graph release was built on a different Tree")
    return StructureContext(tree, sources, rule_graph)


def _bookindex_retriever(
    root: Path,
    config: BookRAGConfig,
    providers: QueryProviders,
    operators: PaperStyleRetriever,
    sources: SourceResolver,
    lock: asyncio.Lock,
    hierarchy_order: HierarchyOrder,
    rule_graph: RuleGraph | None,
    rule_graph_tree_sha256: str | None,
    ablation: BookIndexAblation,
    legacy_planner: bool,
    fusion: BookIndexFusion,
) -> BookRAGRetriever:
    """ADR-0109 BookRAG branch: BookIndex v3 operators, planner v3 on DEEP, LRG relations."""
    if rule_graph is None:
        raise ValueError("BOOKINDEX_V3 needs a verified Legal Rule Graph release")
    tree = TreeIndex.from_citation_tree(root / config.bundle_path / "citation-tree.json")
    if rule_graph_tree_sha256 is not None and tree.source_sha256 != rule_graph_tree_sha256:
        raise ValueError("Legal Rule Graph release was built on a different Tree")
    index = BookIndex(tree, rule_graph)
    linker = ConceptLinker(rule_graph.vocabulary.concepts)
    structure = StructureContext(tree, sources, rule_graph)
    return BookRAGRetriever(
        operators,
        (QueryPlanner(AsyncChatAdapter(providers.planner)) if legacy_planner
         else BookIndexPlanner(AsyncChatAdapter(providers.deep), index, linker)),
        config.context_bytes,
        lock=lock,
        sources=sources,
        hierarchy_order=hierarchy_order,
        relations=lambda question, plan, evidence, documents: relate(
            question, plan, evidence, structure, documents),
        bookindex=BookIndexOperators(operators, index, linker, ablation=ablation,
                                     fusion=fusion),
    )


__all__ = [
    "BOOKRAG_CONFIG",
    "WorkflowRuntime",
    "build_workflow_runtime",
    "bookrag_sources",
    "load_bookrag_config",
]
