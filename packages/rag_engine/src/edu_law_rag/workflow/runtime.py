from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import yaml
from qdrant_client import QdrantClient

from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.query_factory import (
    QueryProviders,
    build_query_providers,
    runtime_deep_thinking,
)
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.content import ContentStrategy, load_content_units
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.cross_encoder import CrossEncoderClient, CrossEncoderReranker
from edu_law_rag.retrieval.embedding_cache import CachedDocumentEmbedding
from edu_law_rag.retrieval.evidence_reranking import EvidenceReranker, RerankMode
from edu_law_rag.retrieval.family_hybrid import (
    FamilyHybridRetriever,
    FamilyHybridSettings,
    HybridProfile,
)
from edu_law_rag.retrieval.hierarchical_rag.article_selection import ArticleSelector
from edu_law_rag.retrieval.hierarchical_rag.attribute_selection import AttributeSelector
from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import (
    BookIndexAblation,
    BookIndexFusion,
    BookIndexOperators,
    HierarchicalRAGProfile,
)
from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    MODEL_ID,
    MODEL_REVISION,
    HierarchicalRAGConfig,
    load_bundle,
)
from edu_law_rag.retrieval.hierarchical_rag.concept_linking import ConceptLinker
from edu_law_rag.retrieval.hierarchical_rag.concept_selection import ConceptSelector
from edu_law_rag.retrieval.hierarchical_rag.encoder import load_encoder
from edu_law_rag.retrieval.hierarchical_rag.evidence_set_selection import EvidenceSetSelector
from edu_law_rag.retrieval.hierarchical_rag.graph_anchors import (
    TEXT_SEEDS,
    ConceptIndex,
    GraphAnchorOperators,
    defines,
)
from edu_law_rag.retrieval.hierarchical_rag.graph_walk import (
    HUB_LIMIT,
    VERSION_LIMIT,
    WalkContext,
    walk,
)
from edu_law_rag.retrieval.hierarchical_rag.heading_index import HeadingIndex
from edu_law_rag.retrieval.hierarchical_rag.operators import (
    HierarchicalRAGRankingProfile,
    PaperStyleRetriever,
    RankingSettings,
    ranking_bundle_path,
)
from edu_law_rag.retrieval.hierarchical_rag.planner import BookIndexPlanner, QueryPlanner
from edu_law_rag.retrieval.hierarchical_rag.relations import relate
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.retrieval.hierarchical_rag.selection import HierarchyOrder, SelectionPolicy
from edu_law_rag.retrieval.hierarchical_rag.structure import (
    MAX_ARTICLE_BYTES,
    HierarchicalRAGStructureProfile,
    StructureContext,
)
from edu_law_rag.retrieval.hierarchical_rag.vectors import EmbeddingStore, stable_id
from edu_law_rag.retrieval.hybrid import HybridRetriever
from edu_law_rag.retrieval.requirement_support import RequirementPlanner, SupportSelector
from edu_law_rag.retrieval.rule_graph.concept_aliases import load_aliases
from edu_law_rag.retrieval.rule_graph.concept_cards import load_cards
from edu_law_rag.retrieval.rule_graph.concept_equivalence import (
    load_equivalence,
    without_aliases,
)
from edu_law_rag.retrieval.rule_graph.graph_v3 import GraphIndex
from edu_law_rag.retrieval.rule_graph.graph_v3_release import GraphV3Release, load_release
from edu_law_rag.retrieval.rule_graph.gt_link_repair import (
    apply_repairs,
    heading_links,
    load_repairs,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.retrieval.span_support import SpanRequirementPlanner, SpanSupportSelector
from edu_law_rag.retrieval.standard.embeddings import DenseEncoder, SentenceTransformerDenseEncoder
from edu_law_rag.retrieval.standard.index import IndexManifest, create_sparse_encoder, sha256_file
from edu_law_rag.retrieval.standard.validation import validate_payloads, validate_standard_index
from edu_law_rag.workflow.answer_augmentation import (
    AnswerAugmentation,
    HierarchicalRAGAnswerProfile,
    IclGate,
    PlanSolveGate,
    RelationMapGate,
)
from edu_law_rag.workflow.answer_consistency import ConsistencySelector, SelfConsistencyProfile
from edu_law_rag.workflow.answer_coverage import QuestionPartsProfile, ScanCoverageProfile
from edu_law_rag.workflow.answer_led import AnswerWorkflowProfile, validate_answer_workflow_profile
from edu_law_rag.workflow.answer_prompt_4b import AnswerPromptProfile
from edu_law_rag.workflow.article_merge import ArticleMergeSettings, EvidenceUnitProfile
from edu_law_rag.workflow.clarification import ClarificationProfile
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import EvidencePreparer, ReasoningMode
from edu_law_rag.workflow.grounded import (
    AnswerLanguageProfile,
    FormulaNotationProfile,
    GroundedAnswerProfile,
    NotRegulatedProfile,
)
from edu_law_rag.workflow.plan_axes import PlanProfile
from edu_law_rag.workflow.question_bound import validate_profile
from edu_law_rag.workflow.retrieval_query import RetrievalQueryProfile
from edu_law_rag.workflow.route_escalation import RouteEscalationProfile
from edu_law_rag.workflow.router_evidence import ArticleLinks
from edu_law_rag.workflow.routing import (
    CONTEXT_PROFILES,
    TAXONOMY_PROFILES,
    THINKING_PROFILES,
    RouterProfile,
)
from edu_law_rag.workflow.scope_extraction import (
    ScopeExtractionProfile,
    ScopeExtractor,
)
from edu_law_rag.workflow.scope_guard import ScopeGuardProfile
from edu_law_rag.workflow.source_reference_models import validate_reference_profile
from edu_law_rag.workflow.source_selection import SourceSelector
from edu_law_rag.workflow.version_plan import (
    VersionAblation,
    VersionPairsProfile,
    VersionScopeProfile,
    bind_subquery,
)

HIERARCHICAL_RAG_CONFIG = Path("configs/retrieval/hierarchical-rag-v1.yaml")
# 26/10: the Standard index rebuilt on clean-tree-v1-2 (user: use the corrected Tree).
HYBRID_CONFIG = Path("configs/retrieval/standard-v1-4.yaml")
# F64: concept vectors of the HierarchicalRAG concept index, built locally (not in Git).
CONCEPT_EMBEDDING_CACHE = Path("data/model_cache/concept-embeddings")

# ADR-0113 (user, 23/10/2026; superseded for the served app by ADR-0119 on 07/11): router V4 +
# HierarchicalRAG Plan-and-Solve + thinking DEEP + graph pool + Article merge. Kept under its own
# name for
# the T163 harness, whose receipts were measured on it. Experiment harnesses call
# build_workflow_runtime directly and keep the legacy factory defaults.
ADR_0113_PROFILE_ENVIRONMENT: Mapping[str, str] = {
    "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V4.value,
    "ADAPTIVE_CLARIFICATION_PROFILE": ClarificationProfile.APPLICABILITY_V1.value,
    "ADAPTIVE_HYBRID_PROFILE": HybridProfile.FAMILY_V1.value,
    "ADAPTIVE_EVIDENCE_UNIT_PROFILE": EvidenceUnitProfile.ARTICLE_MERGE_V1.value,
    "ADAPTIVE_HIERARCHICAL_RAG_RANKING_PROFILE": HierarchicalRAGRankingProfile.GRAPH_PRIOR_V1.value,
    "ADAPTIVE_ANSWER_PROFILE": GroundedAnswerProfile.COMPACT_V2.value,
    "ADAPTIVE_HIERARCHICAL_RAG_ANSWER_PROFILE": HierarchicalRAGAnswerProfile.PLAN_SOLVE_V1.value,
    "EMPIRIOLABS_DEEP_THINKING": "1",
}

# ADR-0119 (user, 07/11/2026): the configuration every T164-R number up to 09/11 was measured on
# (r3 data releases, router V7, text-free Hierarchical GRAPH_NATIVE_V1 with Qwen's evidence set, a
# 24 KB answer context without the Graph v3 block, every grounded answer DEEP) plus
# self-consistency on the Hierarchical branch only. Kept under its own name for the arms and
# harnesses measured on router V7; the eval harness asserts it equals its r3 + DEEP_24KB arm.
_R3 = "data/indexes/{}-curated-r3-20261030"
# ADR-0129 (user 16/11/2026): the frozen Graph v3 for every dev/test run from 16/11 — r3 plus the
# 51 user-curated edges (VNU_node_relations.md, report_quan_he.md), one immutable release.
GRAPH_V3_FROZEN = "data/indexes/legal-rule-graph-v3-curated-r4b-20261116"
# ADR-0132 (user 18/11/2026): the served Graph v3 — r4b plus the F46.5–F46.8 curated edges
# (1.750 edges). r4b stays the reproducible release of the runs measured before 18/11.
GRAPH_V3_SERVED = "data/indexes/legal-rule-graph-v3-curated-r4e-20261118"
RESEARCH_PROFILE_V7_ENVIRONMENT: Mapping[str, str] = {
    "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V7.value,
    "ADAPTIVE_CLARIFICATION_PROFILE": ClarificationProfile.APPLICABILITY_V1.value,
    "ADAPTIVE_HYBRID_PROFILE": HybridProfile.FAMILY_V1.value,
    "ADAPTIVE_EVIDENCE_UNIT_PROFILE": EvidenceUnitProfile.ARTICLE_MERGE_V1.value,
    "ADAPTIVE_HIERARCHICAL_RAG_RANKING_PROFILE": HierarchicalRAGRankingProfile.GRAPH_PRIOR_V1.value,
    "ADAPTIVE_ANSWER_PROFILE": GroundedAnswerProfile.COMPACT_V2.value,
    "ADAPTIVE_HIERARCHICAL_RAG_ANSWER_PROFILE": HierarchicalRAGAnswerProfile.LEGACY.value,
    "ADAPTIVE_HIERARCHICAL_RAG_PROFILE": HierarchicalRAGProfile.GRAPH_NATIVE_V1.value,
    "ADAPTIVE_RULE_GRAPH_BUNDLE": _R3.format("legal-rule-graph-v1"),
    "ADAPTIVE_GRAPH_V3_RELEASE": _R3.format("legal-rule-graph-v3"),
    "ADAPTIVE_GT_LINK_REPAIR": _R3.format("gt-link-repair-v3"),
    "ADAPTIVE_CONCEPT_ALIASES": _R3.format("concept-aliases-v2"),
    "ADAPTIVE_CONCEPT_EQUIVALENCE": _R3.format("concept-equivalence-v3"),
    "ADAPTIVE_CONCEPT_ALIAS_SCOPE": "CANDIDATES",
    "ADAPTIVE_CONCEPT_SELECTION": "QWEN_V1",
    "ADAPTIVE_ARTICLE_SELECTION": "QWEN_V1",
    "ADAPTIVE_RULE_FACETS": "QWEN_V1",
    "ADAPTIVE_EVIDENCE_SET": "QWEN_V2",
    "ADAPTIVE_HIERARCHY_ORDER": "RELEVANCE_V1",
    "ADAPTIVE_GRAPH_NATIVE_PACK": "ANCHORED_V1",
    "ADAPTIVE_GRAPH_WALK": "ANCHORS_COMPACT_V2",
    "ADAPTIVE_GRAPH_DEFINES": "V1",
    "ADAPTIVE_ANSWER_CONTEXT_BYTES": "24000",
    "ADAPTIVE_RELATION_MAP": "OFF",
    "ADAPTIVE_PLAN_SOLVE_GATE": "OFF",
    "ADAPTIVE_ICL_GATE": "OFF",
    "ADAPTIVE_SELF_CONSISTENCY": SelfConsistencyProfile.USC_K3_V1.value,
    "ADAPTIVE_SELF_CONSISTENCY_ROUTES": "HIERARCHICAL_RAG",
    "ADAPTIVE_REASONING_MODE": "DEEP",
    # T164-F (user 08/11): never ask back; the router scope guard; abstain when unregulated.
    "ADAPTIVE_CLARIFICATION_RESPONSE": "OFF",
    # F65 (user 07/12): CORPUS_V1 + refusal before routing (another institution, an admission
    # year after the current year or before 2010).
    "ADAPTIVE_SCOPE_GUARD": ScopeGuardProfile.CORPUS_V2.value,
    "ADAPTIVE_NOT_REGULATED": NotRegulatedProfile.ABSTAIN_V1.value,
    "EMPIRIOLABS_DEEP_THINKING": "1",
}
# ADR-0120 (user, 09/11/2026): the final research configuration, the served app's default and the
# profile of arm FULL_V10_1: the ADR-0119 configuration with router V10.1 reading the retrieval.
RESEARCH_PROFILE_ENVIRONMENT: Mapping[str, str] = {
    **RESEARCH_PROFILE_V7_ENVIRONMENT,
    # ADR-0132 (user 18/11): V11_BINARY and V13_TOC asked together (two concurrent calls);
    # Hierarchical when either sends the question there. V10_1A (ADR-0123) is one variable away.
    "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V14_ENSEMBLE.value,
    # F28.3b (user 14/11): regex and Qwen (planner, FULL_V1) always both decide the scope.
    "ADAPTIVE_SCOPE_EXTRACTION": ScopeExtractionProfile.QWEN_ALWAYS_V2.value,
    # ADR-0132 (user 18/11): Graph v3 r4e (ADR-0129 r4b before); the V7 profile keeps r3.
    "ADAPTIVE_GRAPH_V3_RELEASE": GRAPH_V3_SERVED,
    # ADR-0130 (user 16/11): configuration E — the three 0-call retrieval fixes of ADR-0127 on
    # every branch. The measured steps not promoted (calculator, conditional fallback, condition
    # check) left the code; they live on tag dev-history-20261116.
    "ADAPTIVE_RETRIEVAL_QUERY": "APPLICABILITY_STRIPPED_V1",  # F38.1
    "ADAPTIVE_HIER_TEXT_SEEDS": "HYBRID_SEEDS_V1",  # F38.2
    # F38.3 = ADR-0125 B4; ADR-0131 (user 17/11): the Hierarchical branch only. "V1" = every branch.
    "ADAPTIVE_STRUCTURAL_PACKING": "HIERARCHICAL_V1",
    # ADR-0132 (user 18/11): a 6 KB answer context on every branch (ADR-0119: 24 KB).
    "ADAPTIVE_ANSWER_CONTEXT_BYTES": "6000",
    # ADR-0132 (user 18/11; F46.2, F46.3, not measured live before promotion): the APPLY walk
    # follows LEADS_TO/PARAMETER_OF both ways; B4 never trims a unit the graph walk added.
    "ADAPTIVE_GRAPH_CHAIN_DIRECTION": "BOTH_V1",
    "ADAPTIVE_STRUCTURAL_PACKING_GRAPH": "KEEP_V1",
    # ADR-0132 (user 18/11, evening): self-consistency K3 back on the Hierarchical branch, as in
    # ADR-0119; it was OFF in freeze-20261118 (F45.12 replay: K3 off −0,010 [−0,063; +0,040]).
    "ADAPTIVE_SELF_CONSISTENCY": "USC_K3_V1",
    # F68 (user 09/12, not measured on test-v2): formulas copied in the sources' LaTeX notation.
    "ADAPTIVE_FORMULA_NOTATION": FormulaNotationProfile.LATEX_V1.value,
    # F70 (user 10/12, not measured on test-v2): answers stay in Vietnamese, whatever the
    # question asks.
    "ADAPTIVE_ANSWER_LANGUAGE": AnswerLanguageProfile.VIETNAMESE_V1.value,
}
# The flags ADR-0130 adds; the V7 profile does not set them (all OFF), so its arms are unchanged.
CONFIGURATION_E_KEYS = frozenset({
    "ADAPTIVE_RETRIEVAL_QUERY", "ADAPTIVE_HIER_TEXT_SEEDS", "ADAPTIVE_STRUCTURAL_PACKING"})
# The flags ADR-0132 adds (F46.2, F46.3); the V7 profile does not set them (both OFF).
ADR_0132_KEYS = frozenset({"ADAPTIVE_GRAPH_CHAIN_DIRECTION", "ADAPTIVE_STRUCTURAL_PACKING_GRAPH"})
# The flag F68 adds to the served app (user 09/12); the V7 profile does not set it (OFF).
F68_KEYS = frozenset({"ADAPTIVE_FORMULA_NOTATION"})
# The flag F70 adds to the served app (user 10/12); the V7 profile does not set it (OFF).
F70_KEYS = frozenset({"ADAPTIVE_ANSWER_LANGUAGE"})
# The served app's default (ADR-0119, ADR-0120, ADR-0122, ADR-0123); the name is kept.
BEST_PROFILE_ENVIRONMENT = RESEARCH_PROFILE_ENVIRONMENT

def _scope_extractor(profile: ScopeExtractionProfile, providers: Any) -> ScopeExtractor | None:
    """ADR-0122: the scope extraction step on the planner role (no thinking); OFF keeps regex."""
    if profile is ScopeExtractionProfile.QWEN_ALWAYS_V2:
        return ScopeExtractor(AsyncChatAdapter(providers.planner))
    return None


# T164-F: ``ADAPTIVE_REASONING_MODE`` — AUTO lets each question choose FAST/DEEP; DEEP answers
# every grounded question in thinking mode, as the research harness forced it.
REASONING_MODES: Mapping[str, ReasoningMode | None] = {
    "AUTO": None, "DEEP": ReasoningMode.DEEP,
}


def profile_overrides(environment: Mapping[str, str]) -> tuple[str, ...]:
    """Keys the environment sets to a value other than the research profile's, so the served
    app can say it is not running the measured configuration (names only, never values)."""
    return tuple(sorted(key for key, value in RESEARCH_PROFILE_ENVIRONMENT.items()
                        if key in environment and environment[key] != value))


# T164-F (user 07/11): ``ADAPTIVE_SELF_CONSISTENCY_ROUTES`` → branches with self-consistency.
CONSISTENCY_ROUTES: Mapping[str, tuple[Route, ...] | None] = {
    "ALL": None,
    "HIERARCHICAL_RAG": (Route.HIERARCHICAL_RAG,),
    "HYBRID_RAG": (Route.HYBRID_RAG,),
}


def reject_renamed_settings(environment: Mapping[str, str]) -> None:
    """F55 (20/11/2026): the ``*BOOKRAG*`` settings were renamed ``*HIERARCHICAL_RAG*``. An old key
    would otherwise be ignored silently and the branch would run with its default instead."""
    stale = sorted(key for key in environment if "BOOKRAG" in key.upper())
    if stale:
        raise ProviderSettingsError(
            "Renamed settings: " + ", ".join(stale) + " (BOOKRAG is now HIERARCHICAL_RAG)")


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
    hierarchical_rag: HierarchicalRAGRetriever | None = None
    article_hybrid: HybridRetriever | None = None
    hybrid_profile: HybridProfile = HybridProfile.ARTICLE_LEGACY

    def close(self) -> None:
        self.resources.close()


def load_hierarchical_rag_config(root: Path) -> HierarchicalRAGConfig:
    return HierarchicalRAGConfig.model_validate(
        yaml.safe_load((root / HIERARCHICAL_RAG_CONFIG).read_text(encoding="utf-8"))
    )


def hierarchical_rag_sources(root: Path) -> SourceResolver:
    config = load_hierarchical_rag_config(root)
    load_bundle(root, config)
    return SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )


def build_workflow_runtime(
    root: Path, environment: Mapping[str, str], *, providers: QueryProviders | None = None,
    hierarchical_rag_config: HierarchicalRAGConfig | None = None,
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
    hierarchical_rag_ranking: RankingSettings | None = None,
    hierarchical_rag_answer_profile: HierarchicalRAGAnswerProfile | str | None = None,
    rule_graph: RuleGraph | None = None,
    hierarchical_rag_structure_profile: HierarchicalRAGStructureProfile | str | None = None,
    hierarchical_rag_profile: HierarchicalRAGProfile | str | None = None,
    bookindex_ablation: BookIndexAblation | str = BookIndexAblation.FULL,
    bookindex_legacy_planner: bool = False,
    # T157 E0: the paper's Skyline lost top-5 ranking on dev; text-first is the default.
    bookindex_fusion: BookIndexFusion | str = BookIndexFusion.TEXT_FIRST_POOL,
    version_scope: VersionScopeProfile | str | None = None,
    version_pairs: VersionPairsProfile | str | None = None,
    plan_profile: PlanProfile | str | None = None,
    version_ablation: VersionAblation | str = VersionAblation.NONE,
    evidence_preparer: EvidencePreparer | None = None,
) -> WorkflowRuntime:
    """Borrow supplied providers for serial comparisons; otherwise own their lifecycle.

    The BookIndex ablation and legacy-planner options exist for the offline E0 replay of
    ADR-0109 only (paper-style ablations; the recorded v1 planner instead of planner v3).
    ``version_ablation`` is the ADR-0111 E3 evaluation-only ablation; it has no environment
    variable, so a deployment cannot switch it on.
    """
    reject_renamed_settings(environment)
    try:
        selected_version_scope = VersionScopeProfile(
            version_scope or environment.get("ADAPTIVE_HIERARCHICAL_RAG_VERSION_SCOPE",
                                             VersionScopeProfile.QUESTION))
        selected_ablation = VersionAblation(version_ablation)
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHICAL_RAG_VERSION_SCOPE") from None
    try:
        selected_pairs = VersionPairsProfile(
            version_pairs
            or environment.get("ADAPTIVE_HIERARCHICAL_RAG_EDIFF", VersionPairsProfile.OFF)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHICAL_RAG_EDIFF") from None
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
    # T164 Q3 (user 26/10): where router V7/V8 sends L2_LIGHT_REASONING; both are measured.
    l2_route = environment.get("ADAPTIVE_ROUTER_L2_ROUTE", Route.HYBRID_RAG.value)
    if l2_route not in (Route.HYBRID_RAG.value, Route.HIERARCHICAL_RAG.value):
        raise ProviderSettingsError("Invalid ADAPTIVE_ROUTER_L2_ROUTE")
    if l2_route != Route.HYBRID_RAG.value and selected_router not in TAXONOMY_PROFILES:
        raise ProviderSettingsError("ADAPTIVE_ROUTER_L2_ROUTE needs ADAPTIVE_ROUTER_PROFILE=V7/V8")
    try:
        selected_order = HierarchyOrder(
            hierarchy_order
            or environment.get("ADAPTIVE_HIERARCHY_ORDER", HierarchyOrder.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHY_ORDER") from None
    try:
        selected_ranking = HierarchicalRAGRankingProfile(
            environment.get(
                "ADAPTIVE_HIERARCHICAL_RAG_RANKING_PROFILE",
                HierarchicalRAGRankingProfile.SKYLINE_LEGACY,
            )
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHICAL_RAG_RANKING_PROFILE") from None
    try:
        selected_hierarchical_rag_answer = HierarchicalRAGAnswerProfile(
            hierarchical_rag_answer_profile or environment.get(
                "ADAPTIVE_HIERARCHICAL_RAG_ANSWER_PROFILE", HierarchicalRAGAnswerProfile.LEGACY)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHICAL_RAG_ANSWER_PROFILE") from None
    try:
        selected_structure = HierarchicalRAGStructureProfile(
            hierarchical_rag_structure_profile or environment.get(
                "ADAPTIVE_HIERARCHICAL_RAG_STRUCTURE_PROFILE", HierarchicalRAGStructureProfile.OFF)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHICAL_RAG_STRUCTURE_PROFILE") from None
    try:
        selected_hierarchical_rag = HierarchicalRAGProfile(
            hierarchical_rag_profile
            or environment.get("ADAPTIVE_HIERARCHICAL_RAG_PROFILE", HierarchicalRAGProfile.PAPER_V1)
        )
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_HIERARCHICAL_RAG_PROFILE") from None
    bookindex = selected_hierarchical_rag in (
        HierarchicalRAGProfile.BOOKINDEX_V3,
        HierarchicalRAGProfile.GRAPH_V3_WALK,
        HierarchicalRAGProfile.GRAPH_NATIVE_V1,
    )
    alias_release = environment.get("ADAPTIVE_CONCEPT_ALIASES")
    if alias_release and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1:
        raise ProviderSettingsError("ADAPTIVE_CONCEPT_ALIASES needs GRAPH_NATIVE_V1")
    card_release = environment.get("ADAPTIVE_CONCEPT_CARDS")
    if card_release and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1:
        raise ProviderSettingsError("ADAPTIVE_CONCEPT_CARDS needs GRAPH_NATIVE_V1")
    if card_release and alias_release:
        raise ProviderSettingsError(
            "ADAPTIVE_CONCEPT_CARDS carries its verified aliases; unset ADAPTIVE_CONCEPT_ALIASES")
    alias_scope = environment.get("ADAPTIVE_CONCEPT_ALIAS_SCOPE", "LINK")
    if alias_scope not in ("LINK", "CANDIDATES"):
        raise ProviderSettingsError("Invalid ADAPTIVE_CONCEPT_ALIAS_SCOPE")
    if alias_scope != "LINK" and not (alias_release or card_release):
        raise ProviderSettingsError("ADAPTIVE_CONCEPT_ALIAS_SCOPE needs ADAPTIVE_CONCEPT_ALIASES")
    repair_release = environment.get("ADAPTIVE_GT_LINK_REPAIR")
    equivalence_release = environment.get("ADAPTIVE_CONCEPT_EQUIVALENCE")  # T164 P1
    if (
        equivalence_release
        and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
    ):
        raise ProviderSettingsError("ADAPTIVE_CONCEPT_EQUIVALENCE needs GRAPH_NATIVE_V1")
    if repair_release and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1:
        raise ProviderSettingsError("ADAPTIVE_GT_LINK_REPAIR needs GRAPH_NATIVE_V1")
    selection = environment.get("ADAPTIVE_CONCEPT_SELECTION", "OFF")
    if selection not in ("OFF", "QWEN_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_CONCEPT_SELECTION")
    if (
        selection != "OFF"
        and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
    ):
        raise ProviderSettingsError("ADAPTIVE_CONCEPT_SELECTION needs GRAPH_NATIVE_V1")
    native_pack = environment.get("ADAPTIVE_GRAPH_NATIVE_PACK", "V1")
    if native_pack not in ("V1", "SUPPORT_TAIL_V1", "ANCHORED_V1", "ANCHORED_TITLES_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_GRAPH_NATIVE_PACK")
    if (
        native_pack != "V1"
        and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
    ):
        raise ProviderSettingsError("ADAPTIVE_GRAPH_NATIVE_PACK needs GRAPH_NATIVE_V1")
    # T164 P3 (ADR-0116): REVERSE_V1 follows REFERS_TO both ways; ANCHORS_V1 also walks from
    # every unit of a chosen Article or section; ANCHORS_COMPACT_V1 adds P5 (long walked
    # Articles as heading + lead); ANCHORS_COMPACT_V2 compacts every walked Article with Clauses.
    graph_defines = environment.get("ADAPTIVE_GRAPH_DEFINES", "OFF")  # T164 P2
    if graph_defines not in ("OFF", "V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_GRAPH_DEFINES")
    if graph_defines != "OFF" and native_pack not in ("ANCHORED_V1", "ANCHORED_TITLES_V1"):
        raise ProviderSettingsError("ADAPTIVE_GRAPH_DEFINES needs an ANCHORED native pack")
    rule_facets = environment.get("ADAPTIVE_RULE_FACETS", "OFF")  # T164 P4
    if rule_facets not in ("OFF", "QWEN_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_RULE_FACETS")
    if rule_facets != "OFF" and native_pack not in ("ANCHORED_V1", "ANCHORED_TITLES_V1"):
        raise ProviderSettingsError("ADAPTIVE_RULE_FACETS needs an ANCHORED native pack")
    evidence_set = environment.get("ADAPTIVE_EVIDENCE_SET", "OFF")  # T164-R B
    if evidence_set not in ("OFF", "QWEN_V1", "QWEN_V2"):
        raise ProviderSettingsError("Invalid ADAPTIVE_EVIDENCE_SET")
    if (
        evidence_set != "OFF"
        and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
    ):
        raise ProviderSettingsError("ADAPTIVE_EVIDENCE_SET needs GRAPH_NATIVE_V1")
    try:  # T164-R P1 (both branches)
        question_parts = QuestionPartsProfile(environment.get("ADAPTIVE_QUESTION_PARTS", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_QUESTION_PARTS") from None
    try:  # T164-R P2 (Hierarchical structure scans)
        scan_coverage = ScanCoverageProfile(environment.get("ADAPTIVE_SCAN_COVERAGE", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_SCAN_COVERAGE") from None
    answer_bytes = environment.get("ADAPTIVE_ANSWER_CONTEXT_BYTES")  # T164-R NN1, unset = pack
    if answer_bytes is not None and not (answer_bytes.isdigit()
                                         and 4000 <= int(answer_bytes) <= 36000):
        raise ProviderSettingsError("ADAPTIVE_ANSWER_CONTEXT_BYTES must be 4000–36000")
    answer_context_bytes = int(answer_bytes) if answer_bytes is not None else None
    try:  # T164-R, both branches
        answer_prompt = AnswerPromptProfile(environment.get("ADAPTIVE_ANSWER_PROMPT", "DEFAULT"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_ANSWER_PROMPT") from None
    try:  # T164-R self-consistency
        consistency = SelfConsistencyProfile(environment.get("ADAPTIVE_SELF_CONSISTENCY", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_SELF_CONSISTENCY") from None
    # T164-F (user 07/11): the branches self-consistency applies to; ALL keeps the pilot arm.
    routes_key = environment.get("ADAPTIVE_SELF_CONSISTENCY_ROUTES", "ALL")
    if routes_key not in CONSISTENCY_ROUTES:
        raise ProviderSettingsError("Invalid ADAPTIVE_SELF_CONSISTENCY_ROUTES")
    consistency_routes = CONSISTENCY_ROUTES[routes_key]
    reasoning_key = environment.get("ADAPTIVE_REASONING_MODE", "AUTO")
    if reasoning_key not in REASONING_MODES:
        raise ProviderSettingsError("Invalid ADAPTIVE_REASONING_MODE")
    default_reasoning_mode = REASONING_MODES[reasoning_key]
    clarification_flag = environment.get("ADAPTIVE_CLARIFICATION_RESPONSE", "ON")
    if clarification_flag not in ("ON", "OFF"):
        raise ProviderSettingsError("Invalid ADAPTIVE_CLARIFICATION_RESPONSE")
    try:  # T164-F P1
        scope_guard = ScopeGuardProfile(environment.get("ADAPTIVE_SCOPE_GUARD", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_SCOPE_GUARD") from None
    try:  # F21.3
        route_escalation = RouteEscalationProfile(
            environment.get("ADAPTIVE_ROUTE_ESCALATION", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_ROUTE_ESCALATION") from None
    try:  # T164-F P2
        not_regulated = NotRegulatedProfile(environment.get("ADAPTIVE_NOT_REGULATED", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_NOT_REGULATED") from None
    try:  # F68
        formula_notation = FormulaNotationProfile(
            environment.get("ADAPTIVE_FORMULA_NOTATION", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_FORMULA_NOTATION") from None
    try:  # F70
        answer_language = AnswerLanguageProfile(environment.get("ADAPTIVE_ANSWER_LANGUAGE", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_ANSWER_LANGUAGE") from None
    try:  # F28.2
        scope_extraction = ScopeExtractionProfile(
            environment.get("ADAPTIVE_SCOPE_EXTRACTION", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_SCOPE_EXTRACTION") from None
    # ADR-0125 B4 (ADR-0130 serves it): structural packing of the first Articles' neighbours.
    structural_packing = environment.get("ADAPTIVE_STRUCTURAL_PACKING", "OFF")
    if structural_packing not in ("OFF", "V1", "HIERARCHICAL_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_STRUCTURAL_PACKING")
    # F38.2 (ADR-0130 serves it): Hybrid's first families seed the GRAPH_NATIVE_V1 plan.
    hier_text_seeds = environment.get("ADAPTIVE_HIER_TEXT_SEEDS", "OFF")
    if hier_text_seeds not in ("OFF", "HYBRID_SEEDS_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_HIER_TEXT_SEEDS")
    try:  # F38.1 (ADR-0130 serves it)
        retrieval_query = RetrievalQueryProfile(environment.get("ADAPTIVE_RETRIEVAL_QUERY", "OFF"))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_RETRIEVAL_QUERY") from None
    graph_walk = environment.get("ADAPTIVE_GRAPH_WALK", "V1")
    if graph_walk not in ("V1", "REVERSE_V1", "ANCHORS_V1", "ANCHORS_COMPACT_V1",
                          "ANCHORS_COMPACT_V2"):
        raise ProviderSettingsError("Invalid ADAPTIVE_GRAPH_WALK")
    if (
        graph_walk != "V1"
        and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
    ):
        raise ProviderSettingsError("ADAPTIVE_GRAPH_WALK needs GRAPH_NATIVE_V1")
    # F46.2 (experimental, OFF in the research profile): BOTH_V1 also walks LEADS_TO and
    # PARAMETER_OF against NEEDS, since the A5 ANCHOR may sit on either end of the edge.
    graph_chain_direction = environment.get("ADAPTIVE_GRAPH_CHAIN_DIRECTION", "OFF")
    if graph_chain_direction not in ("OFF", "BOTH_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_GRAPH_CHAIN_DIRECTION")
    if (graph_chain_direction != "OFF"
            and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1):
        raise ProviderSettingsError("ADAPTIVE_GRAPH_CHAIN_DIRECTION needs GRAPH_NATIVE_V1")
    # F46.3 (experimental, OFF in the research profile): KEEP_V1 never trims a unit the graph
    # walk added to make room for B4 neighbours (dev test-135/140 lost their A5 TARGET so).
    packing_graph = environment.get("ADAPTIVE_STRUCTURAL_PACKING_GRAPH", "OFF")
    if packing_graph not in ("OFF", "KEEP_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_STRUCTURAL_PACKING_GRAPH")
    if packing_graph != "OFF" and structural_packing == "OFF":
        raise ProviderSettingsError(
            "ADAPTIVE_STRUCTURAL_PACKING_GRAPH needs ADAPTIVE_STRUCTURAL_PACKING")
    article_selection = environment.get("ADAPTIVE_ARTICLE_SELECTION", "OFF")
    if article_selection not in ("OFF", "QWEN_V1", "QWEN_DEEP_V1"):
        raise ProviderSettingsError("Invalid ADAPTIVE_ARTICLE_SELECTION")
    if (
        article_selection != "OFF"
        and selected_hierarchical_rag is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
    ):
        raise ProviderSettingsError("ADAPTIVE_ARTICLE_SELECTION needs GRAPH_NATIVE_V1")
    graph_v3: GraphV3Release | None = None
    if selected_hierarchical_rag in (
        HierarchicalRAGProfile.GRAPH_V3_WALK,
        HierarchicalRAGProfile.GRAPH_NATIVE_V1,
    ):
        if (BookIndexAblation(bookindex_ablation) is not BookIndexAblation.FULL
                or BookIndexFusion(bookindex_fusion) is not BookIndexFusion.TEXT_FIRST_POOL
                or bookindex_legacy_planner):
            raise ValueError(
                f"{selected_hierarchical_rag} fixes its anchors; E0 options are BOOKINDEX_V3 only")
        graph_v3 = load_graph_v3_release(root, environment.get("ADAPTIVE_GRAPH_V3_RELEASE"))
    if selected_plan is not PlanProfile.PLANNER_V1 and (bookindex or environment.get(
            "HIERARCHICAL_RAG_SUPPORT_MODE", "DISABLED") != "DISABLED"):
        # ADR-0111 E4 hints replace the default query planner only.
        raise ProviderSettingsError(
            "ADAPTIVE_PLAN_PROFILE needs the default HierarchicalRAG planner "
            "(PAPER_V1, no support mode)"
        )
    if bookindex and selected_structure is HierarchicalRAGStructureProfile.STRUCTURED_V1:
        raise ProviderSettingsError(
            f"{selected_hierarchical_rag} already runs the relation operators; "
            "disable STRUCTURED_V1"
        )
    if bookindex and any(environment.get(key, "DISABLED") != "DISABLED" for key in (
            "HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE", "HIERARCHICAL_RAG_SUPPORT_MODE")):
        raise ProviderSettingsError(
            f"{selected_hierarchical_rag} cannot combine with HierarchicalRAG rerank/support modes")
    rule_graph_tree: str | None = None
    try:
        selected_gate = PlanSolveGate(environment.get("ADAPTIVE_PLAN_SOLVE_GATE",
                                                      PlanSolveGate.OFF))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_PLAN_SOLVE_GATE") from None
    try:
        selected_icl = IclGate(environment.get("ADAPTIVE_ICL_GATE", IclGate.OFF))  # T164 Q4
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_ICL_GATE") from None
    try:  # T164 Q5
        selected_relation_map = RelationMapGate(environment.get("ADAPTIVE_RELATION_MAP",
                                                                RelationMapGate.OFF))
    except ValueError:
        raise ProviderSettingsError("Invalid ADAPTIVE_RELATION_MAP") from None
    if selected_gate is not PlanSolveGate.OFF and selected_router not in TAXONOMY_PROFILES:
        raise ProviderSettingsError("ADAPTIVE_PLAN_SOLVE_GATE needs ADAPTIVE_ROUTER_PROFILE=V7/V8")
    if graph_v3 is None and (
        AnswerAugmentation.for_profile(selected_hierarchical_rag_answer).graph_v3
        or selected_relation_map is not RelationMapGate.OFF
    ):
        graph_v3 = load_graph_v3_release(root, environment.get("ADAPTIVE_GRAPH_V3_RELEASE"))
    if rule_graph is None and (
        selected_hierarchical_rag_answer in (HierarchicalRAGAnswerProfile.RULE_GRAPH_V1,
                                    HierarchicalRAGAnswerProfile.RULE_CHECK_V1,
                                    HierarchicalRAGAnswerProfile.MAP_REDUCE_V1)
        or selected_structure is HierarchicalRAGStructureProfile.STRUCTURED_V1
        or bookindex
        or selected_pairs is VersionPairsProfile.EDIFF_PAIRS_V1
        or selected_relation_map is not RelationMapGate.OFF
    ):
        release = environment.get("ADAPTIVE_RULE_GRAPH_BUNDLE")
        rule_graph = load_rule_graph_release(root, release)
        rule_graph_tree = str(json.loads(
            (root / str(release) / "manifest.json").read_text("utf-8"))["treeSha256"])
    if (
        hierarchical_rag_ranking is None
        and selected_ranking is HierarchicalRAGRankingProfile.GRAPH_PRIOR_V1
    ):
        hierarchical_rag_ranking = RankingSettings.load(root)
        if hierarchical_rag_config is None:
            # ADR-0102: the selected ranking was measured on its own Graph v2 bundle.
            hierarchical_rag_config = load_hierarchical_rag_config(root).model_copy(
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
        environment.get("HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE", "DISABLED") != "DISABLED",
        environment.get("HIERARCHICAL_RAG_SUPPORT_MODE", "DISABLED") != "DISABLED",
        environment.get("HIERARCHICAL_RAG_SELECTION_POLICY", "FUSED") != "FUSED",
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
        selection_policy = SelectionPolicy(
            environment.get("HIERARCHICAL_RAG_SELECTION_POLICY", "FUSED")
        )
    except ValueError:
        raise ProviderSettingsError("Invalid HIERARCHICAL_RAG_SELECTION_POLICY") from None
    try:
        mode = RerankMode(environment.get("HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE", "DISABLED"))
    except ValueError:
        raise ProviderSettingsError("Invalid HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE") from None
    cross_mode = environment.get("RETRIEVAL_RERANKER", "DISABLED")
    if cross_mode not in ("DISABLED", "VIETNAMESE_REMOTE"):
        raise ProviderSettingsError("Invalid RETRIEVAL_RERANKER")
    if cross_mode != "DISABLED" and mode is not RerankMode.DISABLED:
        raise ProviderSettingsError("RERANK modes T98 and classifier cannot both be enabled")
    if selection_policy is not SelectionPolicy.FUSED and (
        cross_mode != "DISABLED" or mode is not RerankMode.DISABLED
    ):
        raise ProviderSettingsError("Facet selection cannot be combined with RERANK modes")
    support_mode = environment.get("HIERARCHICAL_RAG_SUPPORT_MODE", "DISABLED")
    if support_mode not in ("DISABLED", "REQUIREMENT_SUPPORT", "SPAN_SUPPORT"):
        raise ProviderSettingsError("Invalid HIERARCHICAL_RAG_SUPPORT_MODE")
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
            hierarchical_rag_config=hierarchical_rag_config,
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
            router_l2_route=Route(l2_route),
            grounded_answer_profile=selected_answer,
            evidence_unit_profile=selected_units,
            hierarchical_rag_ranking=hierarchical_rag_ranking,
            hierarchical_rag_answer_profile=selected_hierarchical_rag_answer,
            rule_graph=rule_graph,
            hierarchical_rag_structure_profile=selected_structure,
            hierarchical_rag_profile=selected_hierarchical_rag,
            bookindex_ablation=BookIndexAblation(bookindex_ablation),
            bookindex_legacy_planner=bookindex_legacy_planner,
            bookindex_fusion=BookIndexFusion(bookindex_fusion),
            rule_graph_tree_sha256=rule_graph_tree,
            graph_v3=graph_v3,
            concept_aliases=(release_path(root, alias_release, "ADAPTIVE_CONCEPT_ALIASES")
                             if alias_release else None),
            concept_selection=selection == "QWEN_V1",
            alias_link=alias_scope == "LINK",
            concept_cards=(release_path(root, card_release, "ADAPTIVE_CONCEPT_CARDS")
                           if card_release else None),
            article_selection=article_selection,
            support_tail=native_pack == "SUPPORT_TAIL_V1",
            graph_walk=graph_walk,
            graph_chain_both=graph_chain_direction == "BOTH_V1",
            graph_defines=graph_defines == "V1",
            rule_facets=rule_facets == "QWEN_V1",
            concept_equivalence=(release_path(root, equivalence_release,
                                              "ADAPTIVE_CONCEPT_EQUIVALENCE")
                                 if equivalence_release else None),
            anchored=native_pack in ("ANCHORED_V1", "ANCHORED_TITLES_V1"),
            titles=native_pack == "ANCHORED_TITLES_V1",
            gt_link_repair=(release_path(root, repair_release, "ADAPTIVE_GT_LINK_REPAIR")
                            if repair_release else None),
            plan_solve_gate=selected_gate,
            icl_gate=selected_icl,
            relation_map_gate=selected_relation_map,
            evidence_set=evidence_set,
            question_parts=question_parts,
            scan_coverage=scan_coverage,
            answer_context_bytes=answer_context_bytes,
            answer_prompt=answer_prompt,
            consistency=consistency,
            consistency_routes=consistency_routes,
            default_reasoning_mode=default_reasoning_mode,
            clarification_response=clarification_flag == "ON",
            scope_guard=scope_guard,
            route_escalation=route_escalation,
            not_regulated=not_regulated,
            formula_notation=formula_notation,
            answer_language=answer_language,
            scope_extraction=scope_extraction,
            structural_packing=structural_packing != "OFF",
            # ADR-0131: HIERARCHICAL_V1 packs the Hierarchical branch only; V1 packs every branch.
            structural_packing_routes=(frozenset({Route.HIERARCHICAL_RAG})
                                       if structural_packing == "HIERARCHICAL_V1" else None),
            structural_packing_keeps_graph=packing_graph == "KEEP_V1",
            retrieval_query=retrieval_query,
            hier_text_seeds=hier_text_seeds == "HYBRID_SEEDS_V1",
            version_scope=selected_version_scope,
            version_pairs=selected_pairs,
            plan_profile=selected_plan,
            version_ablation=selected_ablation,
            evidence_preparer=evidence_preparer,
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


def release_path(root: Path, release: str, variable: str) -> Path:
    """A release directory inside data/indexes, or a configuration error before any I/O."""
    path = (root / release).resolve()
    if not path.is_relative_to((root / "data/indexes").resolve()) or not path.is_dir():
        raise ProviderSettingsError(f"{variable} must be a release in data/indexes")
    return path


def load_graph_v3_release(root: Path, release: str | None) -> GraphV3Release:
    """ADR-0114 GRAPH_V3_WALK reads one published Graph v3 release under data/indexes."""
    if not release:
        raise ProviderSettingsError("GRAPH_V3_WALK requires ADAPTIVE_GRAPH_V3_RELEASE")
    path = (root / release).resolve()
    if not path.is_relative_to((root / "data/indexes").resolve()) or not path.is_dir():
        raise ProviderSettingsError("ADAPTIVE_GRAPH_V3_RELEASE must be a release in data/indexes")
    try:
        return load_release(path)
    except (OSError, ValueError, KeyError) as exc:
        raise ProviderSettingsError(f"Graph v3 release is invalid: {exc}") from exc


def _router_provider(router_profile: RouterProfile, providers: Any) -> AsyncChatAdapter | None:
    """ADR-0120: V10.1 was designed on the thinking client; V10 stays as measured. F29: the
    V10.2 variants derive from V10.1 and must run on the same client to be compared with it."""
    return AsyncChatAdapter(providers.deep) if router_profile in THINKING_PROFILES else None


def _router_links(router_profile: RouterProfile, rule_graph: RuleGraph | None,
                  graph_v3: GraphV3Release | None) -> ArticleLinks | None:
    """F21.9: router V10/V10.1 reads the Articles it needs against the verified graph releases."""
    if router_profile not in CONTEXT_PROFILES:
        return None
    if rule_graph is None or graph_v3 is None:
        raise ProviderSettingsError(
            "Router V10/V10.1 needs the Legal Rule Graph and Graph v3 releases")
    references = (edge for edges in rule_graph.references_by_node.values() for edge in edges)
    return ArticleLinks.from_graph(graph_v3.edges, references)


def _build_runtime(
    root: Path,
    providers: QueryProviders,
    resources: ExitStack,
    *,
    hierarchical_rag_config: HierarchicalRAGConfig | None = None,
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
    router_l2_route: Route = Route.HYBRID_RAG,
    grounded_answer_profile: GroundedAnswerProfile = GroundedAnswerProfile.LEGACY,
    evidence_unit_profile: EvidenceUnitProfile = EvidenceUnitProfile.LEGACY,
    hierarchical_rag_ranking: RankingSettings | None = None,
    hierarchical_rag_answer_profile: HierarchicalRAGAnswerProfile = (
        HierarchicalRAGAnswerProfile.LEGACY
    ),
    rule_graph: RuleGraph | None = None,
    hierarchical_rag_structure_profile: HierarchicalRAGStructureProfile = (
        HierarchicalRAGStructureProfile.OFF
    ),
    hierarchical_rag_profile: HierarchicalRAGProfile = HierarchicalRAGProfile.PAPER_V1,
    bookindex_ablation: BookIndexAblation = BookIndexAblation.FULL,
    bookindex_legacy_planner: bool = False,
    bookindex_fusion: BookIndexFusion = BookIndexFusion.TEXT_FIRST_POOL,
    rule_graph_tree_sha256: str | None = None,
    graph_v3: GraphV3Release | None = None,
    concept_aliases: Path | None = None,
    concept_selection: bool = False,
    alias_link: bool = True,
    concept_cards: Path | None = None,
    article_selection: str = "OFF",
    support_tail: bool = False,
    graph_walk: str = "V1",
    graph_chain_both: bool = False,
    graph_defines: bool = False,
    rule_facets: bool = False,
    concept_equivalence: Path | None = None,
    anchored: bool = False,
    titles: bool = False,
    gt_link_repair: Path | None = None,
    plan_solve_gate: PlanSolveGate = PlanSolveGate.OFF,
    icl_gate: IclGate = IclGate.OFF,
    relation_map_gate: RelationMapGate = RelationMapGate.OFF,
    evidence_set: str = "OFF",
    question_parts: QuestionPartsProfile = QuestionPartsProfile.OFF,
    scan_coverage: ScanCoverageProfile = ScanCoverageProfile.OFF,
    answer_context_bytes: int | None = None,
    answer_prompt: AnswerPromptProfile = AnswerPromptProfile.DEFAULT,
    consistency: SelfConsistencyProfile = SelfConsistencyProfile.OFF,
    consistency_routes: tuple[Route, ...] | None = None,
    default_reasoning_mode: ReasoningMode | None = None,
    clarification_response: bool = True,
    scope_guard: ScopeGuardProfile = ScopeGuardProfile.OFF,
    route_escalation: RouteEscalationProfile = RouteEscalationProfile.OFF,
    not_regulated: NotRegulatedProfile = NotRegulatedProfile.OFF,
    formula_notation: FormulaNotationProfile = FormulaNotationProfile.OFF,
    answer_language: AnswerLanguageProfile = AnswerLanguageProfile.OFF,
    scope_extraction: ScopeExtractionProfile = ScopeExtractionProfile.OFF,
    structural_packing: bool = False,
    structural_packing_routes: frozenset[Route] | None = None,
    structural_packing_keeps_graph: bool = False,
    retrieval_query: RetrievalQueryProfile = RetrievalQueryProfile.OFF,
    hier_text_seeds: bool = False,
    version_scope: VersionScopeProfile = VersionScopeProfile.QUESTION,
    version_pairs: VersionPairsProfile = VersionPairsProfile.OFF,
    plan_profile: PlanProfile = PlanProfile.PLANNER_V1,
    version_ablation: VersionAblation = VersionAblation.NONE,
    evidence_preparer: EvidencePreparer | None = None,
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
    config = (
        hierarchical_rag_config
        if hierarchical_rag_config is not None
        else load_hierarchical_rag_config(root)
    )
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
        raise ValueError("Hybrid and HierarchicalRAG must share the pinned embedding/tree contract")
    sources = SourceResolver(
        clean_tree_path=root / config.bundle_path / "citation-tree.json",
        repository_root=root,
        aggregate_articles=True,
    )
    with ExitStack() as retrieval_resources:
        encoder = load_encoder(root, config.model_cache_path)
        encoder_lock = asyncio.Lock()
        # F52: only the ARTICLE_LEGACY Hybrid reads the local Qdrant collection. FAMILY_V1 (served,
        # ADR-0098) ranks the bundle's family vectors, so it does not open Qdrant, whose local mode
        # allows one process at a time. The file-level index contract above is still checked.
        hybrid: HybridRetriever | None = None
        if hybrid_profile is HybridProfile.ARTICLE_LEGACY:
            client = QdrantClient(path=str(root / hybrid_config.index_path))
            retrieval_resources.callback(client.close)
            manifest = IndexManifest.model_validate_json(
                (root / hybrid_config.manifest_path).read_text(encoding="utf-8")
            )
            if (client.count(hybrid_config.collection_name, exact=True).count
                    != manifest.point_count):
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
            hierarchy_order=hierarchy_order, ranking=hierarchical_rag_ranking,
            document_filter=version_ablation is not VersionAblation.NO_DOC_FILTER,
            subquery_scope=(bind_subquery
                            if version_scope is VersionScopeProfile.SUBQUERY_V1
                            else None),
        )
        retriever = HierarchicalRAGRetriever(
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
        if hierarchical_rag_profile is HierarchicalRAGProfile.BOOKINDEX_V3:
            retriever = _bookindex_retriever(
                root, config, providers, operators, sources, encoder_lock, hierarchy_order,
                rule_graph, rule_graph_tree_sha256, bookindex_ablation, bookindex_legacy_planner,
                bookindex_fusion,
            )
        elif hierarchical_rag_profile is HierarchicalRAGProfile.GRAPH_NATIVE_V1:
            if graph_v3 is None:
                raise ValueError("GRAPH_NATIVE_V1 needs a published Graph v3 release")
            # ADR-0115: no regulation-text retrieval in this branch.
            retriever = _bookindex_retriever(
                root, config, providers, operators, sources, encoder_lock, hierarchy_order,
                rule_graph, rule_graph_tree_sha256, BookIndexAblation.FULL, False,
                BookIndexFusion.TEXT_FIRST_POOL, graph_v3=graph_v3, native=True,
                concept_aliases=concept_aliases, concept_selection=concept_selection,
                alias_link=alias_link, concept_cards=concept_cards,
                article_selection=article_selection,
                support_tail=support_tail, anchored=anchored, titles=titles,
                gt_link_repair=gt_link_repair, graph_walk=graph_walk,
                graph_chain_both=graph_chain_both,
                graph_defines=graph_defines, concept_equivalence=concept_equivalence,
                rule_facets=rule_facets,
            )
        elif hierarchical_rag_profile is HierarchicalRAGProfile.GRAPH_V3_WALK:
            if graph_v3 is None:
                raise ValueError("GRAPH_V3_WALK needs a published Graph v3 release")
            # ADR-0114 C: anchors are text + GT-Link + Tree sections; the graph is walked, not
            # used as a ranking signal (PPR lost in T157).
            retriever = _bookindex_retriever(
                root, config, providers, operators, sources, encoder_lock, hierarchy_order,
                rule_graph, rule_graph_tree_sha256, BookIndexAblation.NO_GRAPH, False,
                BookIndexFusion.TEXT_FIRST_POOL, graph_v3=graph_v3,
            )
        selected_hybrid: HybridRetriever | FamilyHybridRetriever | None = hybrid
        if hybrid_profile is HybridProfile.FAMILY_V1:
            settings = FamilyHybridSettings.load(root)
            selected_hybrid = FamilyHybridRetriever(
                operators, sources, dense_weight=settings.dense_rrf_weight,
                lexical_weight=settings.lexical_rrf_weight,
                candidate_limit=settings.candidate_limit, rank_constant=settings.rank_constant,
                lock=encoder_lock,
            )
        if hier_text_seeds:
            # F38.2 (amends ADR-0115): the branch still reads no text ranking of its own; the
            # Hybrid branch's first families are seeds, the graph and Tree decide the rest.
            if (hierarchical_rag_profile is not HierarchicalRAGProfile.GRAPH_NATIVE_V1
                    or not isinstance(retriever, HierarchicalRAGRetriever)):
                raise ProviderSettingsError("ADAPTIVE_HIER_TEXT_SEEDS needs GRAPH_NATIVE_V1")
            settings = FamilyHybridSettings.load(root)
            seeder = (selected_hybrid if isinstance(selected_hybrid, FamilyHybridRetriever)
                      else FamilyHybridRetriever(
                          operators, sources, dense_weight=settings.dense_rrf_weight,
                          lexical_weight=settings.lexical_rrf_weight,
                          candidate_limit=settings.candidate_limit,
                          rank_constant=settings.rank_constant, lock=encoder_lock))
            retriever.text_seeder = partial(seeder.seed_families, limit=TEXT_SEEDS)
        if selected_hybrid is None:  # every HybridProfile builds one retriever above
            raise ProviderSettingsError(f"No Hybrid retriever for {hybrid_profile.value}")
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
                    AsyncChatAdapter(providers.planner),
                    server_owned_selection=True,
                    scan_batch_size=8,
                    preserve_fitting_nominations=True,
                    backfill_nominations=True,
                )
                if development_source_review
                else None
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
            router_l2_route=router_l2_route,
            article_links=_router_links(router_profile, rule_graph, graph_v3),
            router_provider=_router_provider(router_profile, providers),
            answer_profile=grounded_answer_profile,
            article_merge_bytes=merge.max_article_bytes if merge else None,
            article_merge_head=merge.head_units if merge else None,
            hierarchical_rag_answer_profile=hierarchical_rag_answer_profile,
            rule_graph=rule_graph,
            hierarchical_rag_structure=(
                StructureContext(
                    TreeIndex.from_citation_tree(root / config.bundle_path / "citation-tree.json"),
                    sources,
                    rule_graph,
                )
                if hierarchical_rag_structure_profile
                is HierarchicalRAGStructureProfile.STRUCTURED_V1
                else None
            ),
            version_ablation=version_ablation,
            # Controlled evaluation only (``EvidencePreparer``): a given context replaces
            # retrieval; no environment variable sets it, so a deployment cannot.
            evidence_preparer=evidence_preparer,
            plan_profile=plan_profile,
            graph_v3=_graph_v3_index(root, config, graph_v3) if graph_v3 is not None else None,
            plan_solve_gate=plan_solve_gate,
            icl_gate=icl_gate,
            relation_map_gate=relation_map_gate,
            evidence_set_selector=(
                EvidenceSetSelector(
                    AsyncChatAdapter(providers.planner), skip_scans=evidence_set == "QWEN_V2"
                )
                if evidence_set != "OFF"
                else None
            ),
            question_parts=question_parts,
            scan_coverage=scan_coverage,
            answer_context_bytes=answer_context_bytes,
            answer_prompt=answer_prompt,
            consistency_selector=(
                ConsistencySelector(AsyncChatAdapter(providers.planner))
                if consistency is not SelfConsistencyProfile.OFF
                else None
            ),
            consistency_routes=consistency_routes,
            default_reasoning_mode=default_reasoning_mode,
            clarification_response=clarification_response,
            scope_guard=scope_guard,
            route_escalation=route_escalation,
            not_regulated=not_regulated,
            formula_notation=formula_notation,
            answer_language=answer_language,
            # F28.2: the planner role answers without thinking, like the other extractors.
            scope_extractor=_scope_extractor(scope_extraction, providers),
            # ADR-0125 B4: neighbours come from the clean Tree resolver.
            structural_packing=sources if structural_packing else None,
            structural_packing_routes=structural_packing_routes,
            structural_packing_keeps_graph=structural_packing_keeps_graph,
            retrieval_query=retrieval_query,
            version_pairs=(
                _version_pairs(root, config, sources, rule_graph, rule_graph_tree_sha256)
                if version_pairs is VersionPairsProfile.EDIFF_PAIRS_V1
                else None
            ),
        )
        resources.callback(retrieval_resources.pop_all().close)
        return WorkflowRuntime(
            workflow=workflow,
            sources=sources,
            resources=resources.pop_all(),
            dense_encoder=encoder,
            hierarchical_rag=retriever,
            article_hybrid=hybrid,
            hybrid_profile=hybrid_profile,
        )


def _graph_v3_index(
    root: Path, config: HierarchicalRAGConfig, release: GraphV3Release
) -> GraphIndex:
    tree = TreeIndex.from_citation_tree(root / config.bundle_path / "citation-tree.json")
    if tree.source_sha256 != release.tree_sha256:
        raise ValueError("Graph v3 release was built on a different Tree")
    return GraphIndex(tree, release.edges)


def _version_pairs(
    root: Path,
    config: HierarchicalRAGConfig,
    sources: SourceResolver,
    rule_graph: RuleGraph | None,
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
    config: HierarchicalRAGConfig,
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
    *,
    graph_v3: GraphV3Release | None = None,
    native: bool = False,
    concept_aliases: Path | None = None,
    concept_selection: bool = False,
    alias_link: bool = True,
    concept_cards: Path | None = None,
    article_selection: str = "OFF",
    support_tail: bool = False,
    anchored: bool = False,
    titles: bool = False,
    gt_link_repair: Path | None = None,
    graph_walk: str = "V1",
    graph_defines: bool = False,
    concept_equivalence: Path | None = None,
    rule_facets: bool = False,
    graph_chain_both: bool = False,
) -> HierarchicalRAGRetriever:
    """ADR-0109 HierarchicalRAG branch: BookIndex v3 operators, planner v3 on DEEP, LRG relations.

    With ``graph_v3`` (ADR-0114 GRAPH_V3_WALK) the relation step walks Graph v3 edges instead.
    """
    if rule_graph is None:
        raise ValueError("BOOKINDEX_V3 needs a verified Legal Rule Graph release")
    tree = TreeIndex.from_citation_tree(root / config.bundle_path / "citation-tree.json")
    if rule_graph_tree_sha256 is not None and tree.source_sha256 != rule_graph_tree_sha256:
        raise ValueError("Legal Rule Graph release was built on a different Tree")
    if graph_v3 is not None and tree.source_sha256 != graph_v3.tree_sha256:
        raise ValueError("Graph v3 release was built on a different Tree")
    index = BookIndex(tree, rule_graph)
    if gt_link_repair is not None:
        # ADR-0115: repaired provisions join GT-Link before any operator reads it.
        apply_repairs(index, load_repairs(gt_link_repair, index))
    equivalence = (load_equivalence(concept_equivalence, rule_graph)
                   if native and concept_equivalence is not None else None)
    # T164 P1: aliases the equivalence review flagged as naming another notion stop linking.
    linker = ConceptLinker(without_aliases(rule_graph.vocabulary.concepts,
                                           equivalence.alias_removals)
                           if equivalence is not None else rule_graph.vocabulary.concepts)
    headings = heading_links(index, linker) if native and anchored else {}
    if headings:
        # T163F A2: an Article is linked to the concepts its own heading names.
        apply_repairs(index, headings)
    structure = StructureContext(tree, sources, rule_graph)

    def relations(question: str, plan: Mapping[str, Any], evidence: tuple[Evidence, ...],
                  documents: Sequence[str]) -> tuple[tuple[Evidence, ...], dict[str, str]]:
        if walked is not None:
            return walk(question, plan, evidence, walked, documents)
        return relate(question, plan, evidence, structure, documents)

    walked = WalkContext(GraphIndex(tree, graph_v3.edges), sources) if graph_v3 else None
    if native:
        if walked is None:
            raise ValueError("GRAPH_NATIVE_V1 needs a published Graph v3 release")
        # ADR-0115 P3 + P6: walk by need, skip hubs, close versions over every anchor.
        walked = WalkContext(walked.graph, sources, directed=True, hub_limit=HUB_LIMIT,
                             version_window=64, version_limit=VERSION_LIMIT,
                             support_tail=support_tail,
                             from_anchors=graph_walk.startswith("ANCHORS"),
                             reverse_references=graph_walk != "V1",
                             reverse_chain=graph_chain_both,
                             compact_articles=graph_walk.startswith("ANCHORS_COMPACT"),
                             compact_min_bytes=(0 if graph_walk == "ANCHORS_COMPACT_V2"
                                                else MAX_ARTICLE_BYTES))
    planner = (QueryPlanner(AsyncChatAdapter(providers.planner)) if legacy_planner
               else BookIndexPlanner(AsyncChatAdapter(providers.deep), index, linker,
                                     section_types=frozenset({"R5_STRUCTURE_AGGREGATE"})
                                     if native else frozenset()))
    bookindex: BookIndexOperators = BookIndexOperators(operators, index, linker,
                                                       ablation=ablation, fusion=fusion)
    selector: ConceptSelector | None = None
    # T163F 1a: QWEN_V1 on the planner role (no thinking); QWEN_DEEP_V1 on the DEEP role that
    # planner v3 already uses (thinking allowed).
    article_role = {"QWEN_V1": providers.planner, "QWEN_DEEP_V1": providers.deep}.get(
        article_selection)
    articles = (ArticleSelector(AsyncChatAdapter(article_role), index,
                                main_concepts=anchored, headings=headings)
                if native and article_role is not None else None)
    if native:
        store = operators.embeddings
        if store.encoder is None:
            raise ValueError("GRAPH_NATIVE_V1 needs the online encoder for concept linking")
        encoder = store.encoder

        def query_vector(text: str) -> Any:
            store.encode_queries([text])
            return store.vector("queries", stable_id(text))

        aliases = load_aliases(concept_aliases, rule_graph) if concept_aliases else None
        definitions = None
        if concept_cards is not None:
            # T163F 1d: definitions join the representation; the cards' verified aliases
            # replace the v1 alias release.
            definitions, aliases = load_cards(concept_cards, rule_graph)
        # F64: the concept texts are the same at every start; encode them once (~4 min on CPU).
        embed_concepts = (
            CachedDocumentEmbedding(encoder.embed_documents, encoder.cache_identity,
                                    root / CONCEPT_EMBEDDING_CACHE)
            if isinstance(encoder, SentenceTransformerDenseEncoder) else encoder.embed_documents)
        concepts = ConceptIndex(index, linker, embed_concepts, query_vector, aliases,
                                equivalents=equivalence.equivalents if equivalence else None,
                                alias_removals=equivalence.alias_removals if equivalence else None,
                                alias_link=alias_link, definitions=definitions)
        concepts.spoken_zero = rule_facets  # T164 P4: "điểm 0" links "điểm không"
        native_operators = GraphAnchorOperators(operators, index, linker, concepts)
        native_operators.anchored = anchored  # T163F A1
        if graph_defines:  # T164 P2: DEFINES relation from the Legal Rule Graph rules
            native_operators.definitions = defines(index)
        if titles:  # T163F C: dense over Tree headings, never provision text
            native_operators.headings = HeadingIndex(index, encoder.embed_documents,
                                                     query_vector)
        bookindex = native_operators
        if concept_selection:
            selector = ConceptSelector(AsyncChatAdapter(providers.planner), concepts)
    return HierarchicalRAGRetriever(
        operators,
        planner,
        config.context_bytes,
        lock=lock,
        sources=sources,
        hierarchy_order=hierarchy_order,
        relations=relations,
        bookindex=bookindex,
        concept_selector=selector,
        article_selector=articles,
        attribute_selector=(AttributeSelector(AsyncChatAdapter(providers.planner))
                            if native and rule_facets else None),
    )


__all__ = [
    "HIERARCHICAL_RAG_CONFIG",
    "WorkflowRuntime",
    "build_workflow_runtime",
    "hierarchical_rag_sources",
    "load_hierarchical_rag_config",
]
