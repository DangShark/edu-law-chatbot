from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from time import perf_counter
from typing import Any, Literal, TypedDict, cast

from edu_law_rag.providers.chat import (
    ProviderContextLimitError,
    ProviderRequestError,
    ProviderResponseError,
)
from edu_law_rag.providers.diagnostics import ProviderFailureCode, provider_failure_code
from edu_law_rag.providers.telemetry import (
    WorkflowTelemetry,
    capture_workflow_telemetry,
    measure_stage,
    progress,
)
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, PlannerHint, RetrievalRequest, Retriever
from edu_law_rag.retrieval.cross_encoder import CrossEncoderReranker
from edu_law_rag.retrieval.hierarchical_rag.evidence_set_selection import EvidenceSetSelector
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.retrieval.hierarchical_rag.structure import (
    StructureContext,
    align_versions,
    apply_structure,
)
from edu_law_rag.retrieval.rule_graph.graph_v3 import GraphIndex
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.workflow import rule_check
from edu_law_rag.workflow import scope_guard as scope_checks
from edu_law_rag.workflow.answer_augmentation import (
    PLAN_SOLVE_TYPES,
    AnswerAugmentation,
    HierarchicalRAGAnswerProfile,
    IclGate,
    PlanSolveGate,
    RelationMapGate,
    build_evidence_map,
    build_graph_v3_map,
    build_relation_map,
)
from edu_law_rag.workflow.answer_consistency import ConsistencySelector, orderings
from edu_law_rag.workflow.answer_coverage import (
    SCAN_ISSUE,
    QuestionPartsProfile,
    ScanCoverageProfile,
    coordinated_parts,
    missing_scan_articles,
    scan_articles,
    scan_feedback,
)
from edu_law_rag.workflow.answer_format import render_grounded_answer, render_grounded_sections
from edu_law_rag.workflow.answer_led import AnswerWorkflowProfile, validate_answer_workflow_profile
from edu_law_rag.workflow.answer_led_execution import AnswerLedAudit, AnswerLedExecution
from edu_law_rag.workflow.answer_prompt_4b import AnswerPromptProfile
from edu_law_rag.workflow.answer_requirements import FrozenRequirements, RequirementPlanner
from edu_law_rag.workflow.arithmetic import calculation_format_only
from edu_law_rag.workflow.article_merge import (
    ArticleSources,
    cap_context_bytes,
    merge_short_articles,
)
from edu_law_rag.workflow.clarification import (
    ClarificationAgent,
    ClarificationDecision,
    ClarificationProfile,
)
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    ClarificationResponse,
    ErrorResponse,
    OutputAttemptTrace,
    ProviderCallTrace,
    QuestionContext,
    ReasoningType,
    RetrievalStrategy,
    Route,
    RouteDecision,
    RouteReason,
    ScopeExtractionTrace,
    VerificationStatus,
    WorkflowFailureTrace,
    WorkflowResponse,
    WorkflowTrace,
)
from edu_law_rag.workflow.diagnostics import (
    ClarificationReview,
    ContextSnapshot,
    PrivateClarificationReview,
    SourceReferenceClarificationReview,
)
from edu_law_rag.workflow.evidence_selection import (
    EvidencePreparer,
    EvidenceSelection,
    ReasoningMode,
    choose_reasoning_mode,
)
from edu_law_rag.workflow.general import GeneralAgent
from edu_law_rag.workflow.grounded import (
    AnswerLanguageProfile,
    FormulaNotationProfile,
    GroundedAnswerProfile,
    GroundedDraft,
    GroundedGenerator,
    NotRegulatedProfile,
    QuestionPart,
    SourceLookup,
    declares_insufficient,
    insufficient_reason,
)
from edu_law_rag.workflow.hybrid_context import select_hybrid_context
from edu_law_rag.workflow.literal_context import literal_conversion_context
from edu_law_rag.workflow.map_reduce import MapFinding, MapStep, findings_payload, plan_map_tasks
from edu_law_rag.workflow.plan_axes import (
    PlanProfile,
    derived_category,
    direct_plan,
    planner_needed,
)
from edu_law_rag.workflow.progress_log import (
    consistency_line,
    escalation_line,
    outcome_line,
    question_line,
    refusal_line,
    request_tag,
    retrieval_lines,
    route_line,
    verification_line,
)
from edu_law_rag.workflow.question_bound import validate_profile
from edu_law_rag.workflow.question_scope import (
    QuestionAnalysis,
    ScopeExtraction,
    admission_years,
    analyze_question,
    extract_question_facets,
)
from edu_law_rag.workflow.retrieval_query import (
    RetrievalQueryProfile,
    retrieval_search_text,
    strip_subqueries,
)
from edu_law_rag.workflow.route_escalation import (
    ESCALATED,
    KEPT_HYBRID,
    RouteEscalationProfile,
    answer_needs_hierarchy,
)
from edu_law_rag.workflow.router_evidence import (
    ROUTER_CONTEXT_ARTICLES,
    ROUTER_CONTEXT_BYTES,
    ArticleLinks,
    RouterArticle,
    article_digest,
)
from edu_law_rag.workflow.router_toc import OutlineEntry, OutlineSources, regulation_outline
from edu_law_rag.workflow.routing import (
    CONTEXT_PROFILES,
    EVIDENCE_PROFILES,
    TAXONOMY_PROFILES,
    TOC_PROFILES,
    RouterProfile,
    RoutingAgent,
)
from edu_law_rag.workflow.rule_context import build_rule_context
from edu_law_rag.workflow.scope_extraction import ScopeExtractor
from edu_law_rag.workflow.scope_guard import ScopeGuardProfile
from edu_law_rag.workflow.source_reference_models import validate_reference_profile
from edu_law_rag.workflow.source_references import SourceReferenceReceipt
from edu_law_rag.workflow.source_selection import SourceSelector
from edu_law_rag.workflow.structural_packing import (
    PackingSources,
    pack_with_neighbours,
    walked_units,
)
from edu_law_rag.workflow.verification import CitationVerifier, VerificationResult
from edu_law_rag.workflow.version_plan import (
    VersionAblation,
    VersionMode,
    resolve_version_plan,
    retrieval_documents,
)

_RETRIEVAL_CANDIDATE_LIMIT = 100
_MAX_REPAIR_ATTEMPTS = 2


@dataclass(frozen=True)
class VerificationAudit:
    """Internal verifier record; never serialized into a public API response."""

    context: QuestionContext
    candidate_evidence_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    initial_evidence: tuple[Evidence, ...]
    final_evidence: tuple[Evidence, ...]
    initial_draft: GroundedDraft
    first_result: VerificationResult
    repair_eligible: bool
    repaired_draft: GroundedDraft | None = None
    final_result: VerificationResult | None = None


@dataclass(frozen=True)
class WorkflowRun:
    response: WorkflowResponse
    audit: VerificationAudit | AnswerLedAudit | None = None
    context_snapshots: tuple[ContextSnapshot, ...] = ()
    clarification_reviews: tuple[PrivateClarificationReview, ...] = ()


@dataclass(frozen=True)
class RetrievalRun:
    """Selected generator context, before generation or verification."""

    status: Literal["READY", "ABSTENTION", "CLARIFICATION", "GENERAL_ANSWER", "ERROR"]
    trace: WorkflowTrace
    evidence: tuple[Evidence, ...] = ()
    candidate_ids: tuple[str, ...] = ()
    missing_document_ids: tuple[str, ...] = ()
    error_code: str | None = None
    diagnostics: dict[str, Any] = field(default_factory=dict)



def weak_anchor(diagnostics: Mapping[str, Any]) -> bool:
    """ADR-0115: GRAPH_NATIVE_V1 reports a question without a specific graph anchor."""
    book = diagnostics.get("bookIndex")
    return bool(isinstance(book, Mapping) and (book.get("anchor") or {}).get("weak"))


class _ScopeKwargs(TypedDict, total=False):
    scope: ScopeExtraction


class _RouterInput(TypedDict, total=False):
    evidence: tuple[RouterArticle, ...]
    outline: tuple[OutlineEntry, ...]  # ADR-0131 router V13_TOC


def _scoped(scope: ScopeExtraction | None) -> _ScopeKwargs:
    """F28.2: ``scope=`` only when an extraction exists, so the OFF path makes the same calls
    as before (collaborators and test doubles with the older signature keep working)."""
    return _ScopeKwargs() if scope is None else _ScopeKwargs(scope=scope)


def _scope_trace(scope: ScopeExtraction | None) -> ScopeExtractionTrace | None:
    if scope is None:
        return None
    return ScopeExtractionTrace(
        status=scope.status.value, cues=scope.cues, named_document_ids=scope.named_documents,
        admission_years=scope.admission_years, rejected_count=scope.rejected,
        rejections=scope.rejections,
        fallback_cause=scope.fallback_cause,
    )


_PLAN_KEYS = ("category", "intent", "subqueries", "entities", "text_seeds")


def _with_retrieval_plan(trace: WorkflowTrace, diagnostics: Any) -> WorkflowTrace:
    """ADR-0131 (F45.2): copy the validated Hierarchical plan into the trace; no behaviour."""
    plan = diagnostics.get("validatedPlan") if isinstance(diagnostics, dict) else None
    if not isinstance(plan, dict):
        return trace
    return trace.model_copy(update={"retrieval_plan": {
        key: plan[key] for key in _PLAN_KEYS if key in plan}})


class AdaptiveWorkflow:
    def __init__(
        self,
        *,
        provider: AsyncJsonChatProvider,
        reasoning_provider: AsyncJsonChatProvider | None = None,
        deep_reasoning_provider: AsyncJsonChatProvider | None = None,
        retriever: Retriever,
        sources: SourceLookup,
        hybrid_retriever: Retriever | None = None,
        hybrid_context_bytes: int = 36000,
        cross_encoder: CrossEncoderReranker | None = None,
        evidence_preparer: EvidencePreparer | None = None,
        source_selector: SourceSelector | None = None,
        server_owned_document_coverage: bool = False,
        source_bound_clarification_release: bool = False,
        sources_first_presentation: bool = False,
        question_bound_answerability: bool = False,
        source_reference_clarification: bool = False,
        typed_clarification: bool = False,
        rule_bound_review: bool = False,
        server_owned_rule_witnesses: bool = False,
        isolated_rule_review: bool = False,
        source_first_rule_review: bool = False,
        premise_bound_rule_review: bool = False,
        frozen_requirement_review: bool = False,
        select_hierarchy_sources: bool = False,
        answer_workflow_profile: AnswerWorkflowProfile | str = AnswerWorkflowProfile.LEGACY,
        clarification_profile: ClarificationProfile | str = ClarificationProfile.LEGACY,
        router_profile: RouterProfile | str = RouterProfile.LEGACY,
        router_l2_route: Route = Route.HYBRID_RAG,
        scope_guard: ScopeGuardProfile | str = ScopeGuardProfile.OFF,
        route_escalation: RouteEscalationProfile | str = RouteEscalationProfile.OFF,
        article_links: ArticleLinks | None = None,
        router_provider: AsyncJsonChatProvider | None = None,
        answer_profile: GroundedAnswerProfile | str = GroundedAnswerProfile.LEGACY,
        article_merge_bytes: int | None = None,
        article_merge_head: int | None = None,
        hierarchical_rag_answer_profile: HierarchicalRAGAnswerProfile
        | str = HierarchicalRAGAnswerProfile.LEGACY,
        rule_graph: RuleGraph | None = None,
        hierarchical_rag_structure: StructureContext | None = None,
        version_ablation: VersionAblation | str = VersionAblation.NONE,
        version_pairs: StructureContext | None = None,
        plan_profile: PlanProfile | str = PlanProfile.PLANNER_V1,
        graph_v3: GraphIndex | None = None,
        plan_solve_gate: PlanSolveGate | str = PlanSolveGate.OFF,
        icl_gate: IclGate | str = IclGate.OFF,
        relation_map_gate: RelationMapGate | str = RelationMapGate.OFF,
        evidence_set_selector: EvidenceSetSelector | None = None,
        question_parts: QuestionPartsProfile | str = QuestionPartsProfile.OFF,
        scan_coverage: ScanCoverageProfile | str = ScanCoverageProfile.OFF,
        answer_context_bytes: int | None = None,
        answer_prompt: AnswerPromptProfile | str = AnswerPromptProfile.DEFAULT,
        consistency_selector: ConsistencySelector | None = None,
        consistency_routes: Sequence[Route] | None = None,
        default_reasoning_mode: ReasoningMode | None = None,
        clarification_response: bool = True,
        not_regulated: NotRegulatedProfile | str = NotRegulatedProfile.OFF,
        formula_notation: FormulaNotationProfile | str = FormulaNotationProfile.OFF,
        answer_language: AnswerLanguageProfile | str = AnswerLanguageProfile.OFF,
        scope_extractor: ScopeExtractor | None = None,
        structural_packing: PackingSources | None = None,
        structural_packing_routes: frozenset[Route] | None = None,
        structural_packing_keeps_graph: bool = False,
        retrieval_query: RetrievalQueryProfile | str = RetrievalQueryProfile.OFF,
    ) -> None:
        # F38.1 (OFF unless given): retrievers search without the applicability phrases the
        # scope analysis consumed; every other step keeps the question as written.
        self._retrieval_query = RetrievalQueryProfile(retrieval_query)
        # ADR-0125 B4 (OFF unless given; ADR-0130 serves it): structural neighbours of the first
        # Articles are appended on every branch inside the answer budget.
        self._structural_packing = structural_packing
        # ADR-0131: the branches B4 applies to (None = every branch, the ADR-0130 behaviour). The
        # served profile packs the Hierarchical branch only; Hybrid ranks structure-aware units
        # flat.
        self._structural_packing_routes = structural_packing_routes
        # F46.3 (OFF unless given): B4 never trims a unit the Graph v3 walk added.
        self._structural_packing_keeps_graph = structural_packing_keeps_graph
        # F28.2 (user 13/11, OFF unless given): one extraction call when the scope regexes leave
        # a cue unused; its result is shared by every scope analysis of the request.
        self._scope_extractor = scope_extractor
        # T164-F P2 (user 08/11): ABSTAIN_V1 — when every part of the draft is declared
        # unsupported the system abstains with the model's explanation, without a repair.
        self._not_regulated = NotRegulatedProfile(not_regulated)
        # F68 (user 09/12): LATEX_V1 asks every grounded draft for the sources' LaTeX formulas.
        self._formula_notation = FormulaNotationProfile(formula_notation)
        # F70 (user 10/12): VIETNAMESE_V1 keeps every grounded draft in Vietnamese.
        self._answer_language = AnswerLanguageProfile(answer_language)
        # T164-F (user 08/11): the served system never asks back; a question missing facts is
        # answered conditionally instead (the applicability analysis still runs).
        self._clarification_response = clarification_response
        # T164-F (user 07/11): the served app answers as the research harness measured it —
        # every grounded answer DEEP; None keeps the FAST/DEEP choice per question.
        self._default_reasoning_mode = default_reasoning_mode
        # T164-R (OFF unless given): three drafts in different context orders, one chosen.
        # T164-F (user 07/11): ``consistency_routes`` limits it to the branches that answer;
        # None keeps every branch (the 01/11 pilot arm DEEP_24KB_SC3).
        self._consistency_selector = consistency_selector
        self._consistency_routes = (frozenset(Route) if consistency_routes is None
                                    else frozenset(consistency_routes))
        self._answer_prompt = AnswerPromptProfile(answer_prompt)  # T164-R, both branches
        # T164-R NN1 (None = the retrieval pack as is): a smaller context for the answer step only;
        # retrieval, its pack and its order are unchanged.
        if answer_context_bytes is not None and answer_context_bytes < 1:
            raise ValueError("Answer context budget must be positive")
        self._answer_context_bytes = answer_context_bytes
        # T164-R B (OFF unless given): Qwen chooses the evidence set inside the Hierarchical pack.
        self._evidence_set_selector = evidence_set_selector
        # T164-R P1/P2 (OFF): answer-step question parts and structure-scan coverage.
        self._question_parts = QuestionPartsProfile(question_parts)
        self._scan_coverage = ScanCoverageProfile(scan_coverage)
        # ADR-0111 E4 (VER-005): who decides the HierarchicalRAG category (OFF = the planner).
        self._plan_profile = PlanProfile(plan_profile)
        self._answer_profile = GroundedAnswerProfile(answer_profile)
        # ADR-0111 E3: evaluation-only ablation of the retrieval regulation scope.
        self._version_ablation = VersionAblation(version_ablation)
        if version_pairs is not None and version_pairs.graph is None:
            raise ValueError("EDIFF_PAIRS_V1 needs a verified Legal Rule Graph release")
        # ADR-0111 EDIFF_PAIRS_V1 (OFF unless given): version pairs for comparison questions.
        self._version_pairs = version_pairs
        self._hierarchical_rag_answer = AnswerAugmentation.for_profile(
            hierarchical_rag_answer_profile
        )
        if self._hierarchical_rag_answer.needs_rule_graph and rule_graph is None:
            raise ValueError(
                "RULE_GRAPH_V1/RULE_CHECK_V1/MAP_REDUCE_V1 need a verified Legal Rule Graph "
                "release")
        self._rule_graph = rule_graph
        if self._hierarchical_rag_answer.graph_v3 and graph_v3 is None:
            raise ValueError("GRAPH_V3_MAP_V1/GRAPH_V3_MAP_PLAN_V1 need a Graph v3 release")
        # ADR-0114 D: the Graph v3 relation block of the Hierarchical branch.
        self._graph_v3 = graph_v3
        self._plan_solve_gate = PlanSolveGate(plan_solve_gate)
        self._icl_gate = IclGate(icl_gate)
        # T164 Q5: the Graph/Tree/Link relation block on both branches.
        self._relation_map_gate = RelationMapGate(relation_map_gate)
        if self._relation_map_gate is not RelationMapGate.OFF and (
                graph_v3 is None or rule_graph is None):
            raise ValueError("The relation map needs Graph v3 and Legal Rule Graph releases")
        if self._plan_solve_gate is not PlanSolveGate.OFF and RouterProfile(
                router_profile) not in TAXONOMY_PROFILES:
            raise ValueError("The Plan-and-Solve reasoning gate needs router V7/V8")
        self._hierarchical_rag_structure = hierarchical_rag_structure
        if article_merge_bytes is not None and article_merge_bytes < 1:
            raise ValueError("article_merge_bytes must be positive")
        # ADR-0099 ARTICLE_MERGE_V1: None keeps the T140 presentation units.
        self._article_merge_bytes = article_merge_bytes
        self._article_merge_head = article_merge_head
        compact = self._answer_profile is GroundedAnswerProfile.COMPACT_V2
        validate_reference_profile(
            typed_clarification, source_reference_clarification,
            not source_bound_clarification_release,
        )
        self.answer_workflow_profile = validate_answer_workflow_profile(
            answer_workflow_profile, source_selector, cross_encoder, sources_first_presentation,
            question_bound_answerability, source_reference_clarification, rule_bound_review,
            server_owned_rule_witnesses, isolated_rule_review, source_first_rule_review,
            premise_bound_rule_review, frozen_requirement_review, select_hierarchy_sources,
        )
        validate_reference_profile(
            source_reference_clarification, source_bound_clarification_release,
            question_bound_answerability, sources_first_presentation, rule_bound_review,
            server_owned_rule_witnesses, isolated_rule_review, source_first_rule_review,
            premise_bound_rule_review, frozen_requirement_review, select_hierarchy_sources,
        )
        self.source_reference_clarification = source_reference_clarification
        self.typed_clarification = typed_clarification
        validate_profile(
            question_bound_answerability, sources_first_presentation, rule_bound_review,
            server_owned_rule_witnesses, isolated_rule_review, source_first_rule_review,
            premise_bound_rule_review, frozen_requirement_review,
        )
        self.question_bound_answerability = question_bound_answerability
        if sources_first_presentation and (rule_bound_review or frozen_requirement_review):
            raise ValueError("Sources-first presentation cannot combine with research reviewers")
        self.sources_first_presentation = sources_first_presentation
        self.source_bound_clarification_release = source_bound_clarification_release
        self._clarification = ClarificationAgent(
            provider, source_bound_release=source_bound_clarification_release, sources=sources,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
            source_reference_clarification=source_reference_clarification,
            typed_clarification=typed_clarification,
            profile=clarification_profile,
        )
        # ADR-0120: the router may think while every other decision keeps its own client.
        self._routing = RoutingAgent(router_provider or provider, profile=router_profile,
                                     l2_route=router_l2_route, scope_guard=scope_guard,
                                     article_links=article_links)
        self._route_escalation = RouteEscalationProfile(route_escalation)
        # Owned here: a subclass may replace ``_routing`` with a router of its own signature.
        self._router_reads_evidence = RouterProfile(router_profile) in EVIDENCE_PROFILES
        self._router_reads_context = RouterProfile(router_profile) in CONTEXT_PROFILES
        # ADR-0131 router V13_TOC: the router also reads the asked regulations' outline.
        self._router_reads_toc = RouterProfile(router_profile) in TOC_PROFILES
        self._general = GeneralAgent()
        # F65: CORPUS_V2 refuses another institution or an impossible admission year at once.
        self._scope_precheck = ScopeGuardProfile(scope_guard) is ScopeGuardProfile.CORPUS_V2
        fast_provider = reasoning_provider or provider
        deep_provider = deep_reasoning_provider or fast_provider
        # ADR-0109: the HierarchicalRAG Synthesizer maps on the DEEP role (thinking allowed).
        self._map_step = (
            MapStep(deep_provider) if self._hierarchical_rag_answer.map_reduce else None
        )
        self._fast_answer_led = AnswerLedExecution(fast_provider, sources)
        self._deep_answer_led = AnswerLedExecution(deep_provider, sources)
        self._fast_grounded = GroundedGenerator(
            fast_provider, sources, server_owned_document_coverage=server_owned_document_coverage,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
            compact_sources=compact, prompt_profile=self._answer_prompt,
            not_regulated=self._not_regulated, formula_notation=self._formula_notation,
            answer_language=self._answer_language,
        )
        self._fast_verifier = CitationVerifier(
            fast_provider, sources, rule_bound_review=rule_bound_review,
            holistic_review=not compact,
            server_owned_rule_witnesses=server_owned_rule_witnesses,
            isolated_rule_review=isolated_rule_review,
            source_first_rule_review=source_first_rule_review,
            premise_bound_rule_review=premise_bound_rule_review,
            frozen_requirement_review=frozen_requirement_review,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
        )
        self._deep_grounded = GroundedGenerator(
            deep_provider, sources, server_owned_document_coverage=server_owned_document_coverage,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
            compact_sources=compact, prompt_profile=self._answer_prompt,
            not_regulated=self._not_regulated, formula_notation=self._formula_notation,
            answer_language=self._answer_language,
        )
        self._deep_verifier = CitationVerifier(
            deep_provider, sources, rule_bound_review=rule_bound_review,
            holistic_review=not compact,
            server_owned_rule_witnesses=server_owned_rule_witnesses,
            isolated_rule_review=isolated_rule_review,
            source_first_rule_review=source_first_rule_review,
            premise_bound_rule_review=premise_bound_rule_review,
            frozen_requirement_review=frozen_requirement_review,
            sources_first_presentation=sources_first_presentation,
            question_bound_answerability=question_bound_answerability,
        )
        self._sources = sources
        self._retriever = retriever
        self._hybrid_retriever = hybrid_retriever
        if self._router_reads_evidence and hybrid_retriever is None:
            raise ValueError("Router V9 reads the Hybrid retrieval: it needs a Hybrid retriever")
        if hybrid_context_bytes < 1:
            raise ValueError("Hybrid context budget must be positive")
        self._hybrid_context_bytes = hybrid_context_bytes
        self._cross_encoder = cross_encoder
        self._evidence_preparer = evidence_preparer
        self._source_selector = source_selector
        if select_hierarchy_sources and source_selector is None:
            raise ValueError("Hierarchy source focus requires a source selector")
        self._select_hierarchy_sources = select_hierarchy_sources
        self._isolated_rule_review = isolated_rule_review
        self._source_first_rule_review = source_first_rule_review
        self._premise_bound_rule_review = premise_bound_rule_review
        self._frozen_requirement_review = frozen_requirement_review
        self._requirement_planner = RequirementPlanner(fast_provider)
        self._answer_contract_profile = (
            server_owned_document_coverage, rule_bound_review, server_owned_rule_witnesses,
        )

    @property
    def answer_contract_profile(self) -> tuple[bool, bool, bool]:
        """Read-only shared answer policy, independent of retrieval strategy."""
        return self._answer_contract_profile

    @property
    def frozen_requirement_review(self) -> bool:
        return self._frozen_requirement_review

    @property
    def isolated_rule_review(self) -> bool:
        return self._isolated_rule_review

    @property
    def source_first_rule_review(self) -> bool:
        """Read-only local review policy, inherited by native common workflows."""
        return self._source_first_rule_review

    @property
    def premise_bound_rule_review(self) -> bool:
        """Read-only development local review policy; independent of native retrieval."""
        return self._premise_bound_rule_review

    async def answer(
        self, question: str, context: QuestionContext, *, request_id: str
    ) -> WorkflowResponse:
        return (await self.run(question, context, request_id=request_id)).response

    async def run(
        self,
        question: str,
        context: QuestionContext,
        *,
        request_id: str,
        retrieval_route: Route | None = None,
        reasoning_mode: ReasoningMode | None = None,
        evidence_presentation: Callable[[tuple[Evidence, ...]], tuple[Evidence, ...]] | None = None,
    ) -> WorkflowRun:
        if retrieval_route is Route.GENERAL_LLM:
            raise ValueError("A forced retrieval route must be grounded")
        snapshots: list[ContextSnapshot] = []
        clarification_reviews: list[ClarificationReview] = []
        tag = request_tag(request_id)
        with capture_workflow_telemetry(label=tag) as telemetry:
            progress(question_line(question))
            result = await self._run(
                question, context, request_id=request_id, retrieval_route=retrieval_route,
                snapshots=snapshots,
                reasoning_mode=(reasoning_mode if reasoning_mode is not None
                                else self._default_reasoning_mode),
                evidence_presentation=evidence_presentation,
                clarification_reviews=clarification_reviews,
            )
            assert isinstance(result, WorkflowRun)
            if retrieval_route is None:
                result = await self._answer_escalation(
                    question, context, result, snapshots, request_id=request_id,
                    reasoning_mode=(reasoning_mode if reasoning_mode is not None
                                    else self._default_reasoning_mode),
                    evidence_presentation=evidence_presentation)
        finished = self._attach_telemetry(
            replace(
                result, context_snapshots=tuple(snapshots),
                clarification_reviews=tuple(clarification_reviews),
            ), telemetry
        )
        progress(outcome_line(finished.response), label=tag)  # F66: after the total is known
        return finished

    async def _answer_escalation(
        self, question: str, context: QuestionContext, first: WorkflowRun,
        snapshots: list[ContextSnapshot], *, request_id: str,
        reasoning_mode: ReasoningMode | None,
        evidence_presentation: Callable[[tuple[Evidence, ...]], tuple[Evidence, ...]] | None,
    ) -> WorkflowRun:
        """F21.3: a Hybrid answer that spans Articles or calculates is answered again on the
        Hierarchical branch, without routing again. No Hierarchical answer keeps the Hybrid one."""
        response = first.response
        if (self._route_escalation is RouteEscalationProfile.OFF
                or not isinstance(response, AnswerResponse)
                or response.route is not Route.HYBRID_RAG
                or response.trace.initial_route is not Route.HYBRID_RAG
                or response.trace.route_decision is None
                or not answer_needs_hierarchy(response)):
            return first
        decided = response.trace.route_decision.model_copy(update={
            "route": Route.HIERARCHICAL_RAG,
            "retrieval_strategy": RetrievalStrategy.HIERARCHICAL_ONLY,
        })
        progress(escalation_line(Route.HYBRID_RAG, Route.HIERARCHICAL_RAG,
                                 "đáp án Hybrid cần nhiều Điều hoặc phép tính"))
        second_snapshots: list[ContextSnapshot] = []
        second = await self._run(
            question, context, request_id=request_id, retrieval_route=Route.HIERARCHICAL_RAG,
            decided_route=decided, snapshots=second_snapshots, reasoning_mode=reasoning_mode,
            evidence_presentation=evidence_presentation)
        assert isinstance(second, WorkflowRun)
        if not isinstance(second.response, AnswerResponse):
            progress("Giữ đáp án Hybrid: nhánh Hierarchical không trả lời được")
            kept = response.trace.model_copy(update={"retrieval_escalation_reason": KEPT_HYBRID})
            return replace(first, response=response.model_copy(update={"trace": kept}))
        snapshots.extend(second_snapshots)
        moved = second.response.trace.model_copy(update={
            "initial_route": Route.HYBRID_RAG, "retrieval_escalation_reason": ESCALATED,
            "route_decision": response.trace.route_decision,
        })
        return replace(second, response=second.response.model_copy(update={"trace": moved}))

    async def retrieve(
        self,
        question: str,
        context: QuestionContext,
        *,
        request_id: str,
        hierarchical_rag_only: bool = False,
        hybrid_only: bool = False,
        router_only: bool = False,
    ) -> RetrievalRun:
        """Evaluation boundary sharing production routing and selection policy.

        hierarchical_rag_only bypasses clarification/router for the forced hierarchy baseline.
        The normal chatbot run never enables this override.
        """
        if sum((hierarchical_rag_only, hybrid_only, router_only)) > 1:
            raise ValueError("Cannot force both retrieval branches")
        with capture_workflow_telemetry() as telemetry:
            result = await self._run(
                question,
                context,
                request_id=request_id,
                stop_after_retrieval=True,
                hierarchical_rag_only=hierarchical_rag_only,
                hybrid_only=hybrid_only,
                router_only=router_only,
            )
        if isinstance(result, WorkflowRun):
            response = result.response
            assert not isinstance(response, AnswerResponse)
            assert response.type in {"CLARIFICATION", "GENERAL_ANSWER", "ERROR", "ABSTENTION"}
            result = RetrievalRun(
                status=response.type,
                trace=response.trace,
                error_code=response.code if isinstance(response, ErrorResponse) else None,
            )
        return RetrievalRun(
            status=result.status,
            trace=self._telemetry_trace(result.trace, telemetry),
            evidence=result.evidence,
            candidate_ids=result.candidate_ids,
            missing_document_ids=result.missing_document_ids,
            error_code=result.error_code,
            diagnostics=result.diagnostics,
        )

    async def _run(
        self,
        question: str,
        context: QuestionContext,
        *,
        request_id: str,
        stop_after_retrieval: bool = False,
        hierarchical_rag_only: bool = False,
        hybrid_only: bool = False,
        router_only: bool = False,
        retrieval_route: Route | None = None,
        decided_route: RouteDecision | None = None,
        snapshots: list[ContextSnapshot] | None = None,
        clarification_reviews: list[ClarificationReview] | None = None,
        reasoning_mode: ReasoningMode | None = None,
        evidence_presentation: Callable[[tuple[Evidence, ...]], tuple[Evidence, ...]] | None = None,
    ) -> WorkflowRun | RetrievalRun:
        trace = WorkflowTrace()
        snapshots = snapshots if snapshots is not None else []
        clarification_reviews = clarification_reviews if clarification_reviews is not None else []
        stage = "analysis"
        audit: VerificationAudit | None = None
        pending: ClarificationDecision | None = None
        routed = False  # ADR-0111 E4 plan hints follow a real router decision only
        unified_plan: dict[str, list[str]] | None = None
        try:
            stage = "scope_extraction"
            scope = await self._scope(question)
            stage = "analysis"
            if self._scope_precheck:
                refused = scope_checks.precheck(
                    question, admission_years(question, context, scope),
                    current_year=scope_checks.vietnam_year())
                if refused is not None:
                    progress(refusal_line(refused.reason.value, refused.detail))
                    stage = "general"
                    decision = RouteDecision(
                        route=Route.GENERAL_LLM, confidence=1, reason=RouteReason.OUTSIDE_DOMAIN,
                        normalized_context=analyze_question(question, context, scope).context)
                    trace = WorkflowTrace(
                        normalized_context=decision.normalized_context, route_decision=decision,
                        initial_route=Route.GENERAL_LLM, scope_extraction=_scope_trace(scope))
                    return WorkflowRun(await self._general.answer(
                        question, request_id, trace, message=refused.message))
            if hierarchical_rag_only or hybrid_only:
                route = RouteDecision(
                    route=Route.HYBRID_RAG if hybrid_only else Route.HIERARCHICAL_RAG,
                    confidence=1,
                    reason=RouteReason.DIRECT_PROVISION,
                    retrieval_strategy=(
                        RetrievalStrategy.HYBRID_ONLY
                        if hybrid_only
                        else RetrievalStrategy.HIERARCHICAL_ONLY
                    ),
                    normalized_context=analyze_question(question, context, scope).context,
                )
            elif decided_route is not None:
                route = decided_route  # the second tier: V7 has already decided (F21.3)
            else:
                active_context = analyze_question(question, context, scope).context
                if not router_only:
                    stage = "clarification"
                    with measure_stage("clarification"):
                        pending = await self._clarification.evaluate(
                            question, context, **_scoped(scope))
                    active_context = pending.normalized_context
                stage = "routing"
                with measure_stage("routing"):
                    router_input = await self._router_input(
                        question, active_context, **_scoped(scope))
                    if self._plan_profile is PlanProfile.UNIFIED_V1:
                        route, unified_plan = await self._routing.route_with_plan(
                            question, active_context, **_scoped(scope), **router_input)
                    else:
                        route = await self._routing.route(
                            question, active_context, **_scoped(scope), **router_input)
                routed = retrieval_route is None
                if retrieval_route is not None and route.route is not Route.GENERAL_LLM:
                    # Change only the branch: preserve the same semantic reason,
                    # applicability context and reasoning policy across conditions.
                    route = route.model_copy(
                        update={
                            "route": retrieval_route,
                            "retrieval_strategy": (
                                RetrievalStrategy.HYBRID_ONLY
                                if retrieval_route is Route.HYBRID_RAG
                                else RetrievalStrategy.HIERARCHICAL_ONLY
                            ),
                        }
                    )
            trace = WorkflowTrace(
                normalized_context=route.normalized_context,
                route_decision=route,
                initial_route=route.route,
                scope_extraction=_scope_trace(scope),
            )
            if decided_route is None:  # the second tier logged its escalation already
                progress(route_line(route, forced=(hierarchical_rag_only or hybrid_only
                                                   or retrieval_route is not None)))
            if route.route is Route.GENERAL_LLM:
                stage = "general"
                return WorkflowRun(await self._general.answer(question, request_id, trace))
            active_context = route.normalized_context
            analysis = analyze_question(question, active_context, scope)
            version = resolve_version_plan(question, active_context, **_scoped(scope))
            # ADR-0111 EDIFF_PAIRS_V1 pairs versions only for a comparison, never for a question
            # whose regulation is merely unresolved (its scope is also all three regulations).
            compare_documents = version.documents if version.mode is VersionMode.COMPARE else ()
            request = RetrievalRequest(
                question=question,
                search_text=retrieval_search_text(self._retrieval_query, question, analysis),
                document_ids=retrieval_documents(analysis, self._version_ablation),
                cohort_code=active_context.cohort_code,
                admission_year=active_context.admission_year,
                top_k=_RETRIEVAL_CANDIDATE_LIMIT,
                planner_hint=(self._planner_hint(question, route.reason, version.mode,
                                                 unified_plan, analysis) if routed else None),
                reasoning_type=route.reasoning_type.value if route.reasoning_type else None,
            )
            facets = self._question_facets(question)
            # T164-R P1: coordinated asks become separate answer parts; retrieval keeps facets.
            answer_facets = (coordinated_parts(question)
                             if self._question_parts is QuestionPartsProfile.COORDINATED_V1
                             else facets)
            question_parts = tuple(
                QuestionPart(question_id=f"Q{index}", question=facet)
                for index, facet in enumerate(answer_facets or (question,), 1)
            )
            stage = "retrieval"
            prepare_options: dict[str, Any] = (
                {"force_mode": reasoning_mode} if reasoning_mode is not None else {})
            if self._version_pairs is not None and compare_documents:
                prepare_options["compare_documents"] = compare_documents
            deferred_focus = bool(
                pending is not None and pending.required and self._source_selector is not None
            )
            retrieval_started = perf_counter()
            with measure_stage("retrieval"):
                selection, candidate_ids = await self._prepare_evidence(
                    request, route, facets, defer_source_focus=deferred_focus, **prepare_options,
                )
            if (
                self._hybrid_retriever is not None
                and not hybrid_only
                and retrieval_route is None
                and route.route is Route.HYBRID_RAG
                and (not candidate_ids or not selection.evidence or selection.missing_document_ids)
            ):
                trace = trace.model_copy(
                    update={
                        "retrieval_escalation_reason": "HYBRID_EVIDENCE_OR_DOCUMENT_COVERAGE_GAP",
                    }
                )
                progress(escalation_line(Route.HYBRID_RAG, Route.HIERARCHICAL_RAG,
                                         "Hybrid thiếu bằng chứng hoặc thiếu quy chế"))
                route = route.model_copy(
                    update={
                        "route": Route.HIERARCHICAL_RAG,
                        "retrieval_strategy": RetrievalStrategy.HIERARCHICAL_ONLY,
                    }
                )
                stage = "retrieval_escalation"
                with measure_stage("retrieval_escalation"):
                    selection, hierarchy_ids = await self._prepare_evidence(
                        request, route, facets, defer_source_focus=deferred_focus,
                        **prepare_options,
                    )
                candidate_ids = tuple(dict.fromkeys((*candidate_ids, *hierarchy_ids)))
                trace = trace.model_copy(update={"route_decision": route})
            elif (
                self._hybrid_retriever is not None
                and not hierarchical_rag_only
                and retrieval_route is None
                and route.route is Route.HIERARCHICAL_RAG
                and weak_anchor(selection.diagnostics)
            ):
                # ADR-0115: the text-free Hierarchical branch found no specific graph anchor;
                # the Hybrid branch answers instead of a weakly anchored hierarchy.
                progress(escalation_line(Route.HIERARCHICAL_RAG, Route.HYBRID_RAG,
                                         "đồ thị không tìm được điểm neo cụ thể"))
                trace = trace.model_copy(
                    update={"retrieval_escalation_reason": "HIERARCHICAL_WEAK_ANCHOR"})
                route = route.model_copy(update={
                    "route": Route.HYBRID_RAG, "retrieval_strategy": RetrievalStrategy.HYBRID_ONLY,
                })
                stage = "retrieval_escalation"
                with measure_stage("retrieval_escalation"):
                    selection, hybrid_ids = await self._prepare_evidence(
                        request, route, facets, defer_source_focus=deferred_focus,
                        **prepare_options,
                    )
                candidate_ids = tuple(dict.fromkeys((*candidate_ids, *hybrid_ids)))
                trace = trace.model_copy(update={"route_decision": route})
            assert route.route is not Route.GENERAL_LLM
            if self._answer_context_bytes is not None:
                selection = self._answer_context(selection, route.route, request.document_ids)
            # Explicit evaluation-only boundary; default API behavior is unchanged.
            if evidence_presentation is not None:
                presented = evidence_presentation(selection.evidence)
                present_docs = {item.document_id for item in presented}
                selection = selection.model_copy(update={
                    "evidence": presented, "selected_count": len(presented),
                    "missing_document_ids": tuple(
                        doc for doc in request.document_ids if doc not in present_docs
                    ),
                })
            evidence = selection.evidence
            if self._cross_encoder is not None:
                stage = "cross_encoder_reranking"
                with measure_stage("cross_encoder_reranking"):
                    ranked = await self._cross_encoder.rerank(question, evidence)
                selection = selection.model_copy(update={
                    "evidence": ranked.evidence,
                    "diagnostics": {**selection.diagnostics,
                                    "crossEncoderReranking": ranked.diagnostics},
                })
                evidence = selection.evidence
            if (self._structural_packing is not None and self._answer_context_bytes is not None
                    and (self._structural_packing_routes is None
                         or route.route in self._structural_packing_routes)):
                packed = pack_with_neighbours(
                    evidence, self._structural_packing, self._answer_context_bytes,
                    kept=(walked_units(selection.diagnostics.get("bookIndexRelations"))
                          if self._structural_packing_keeps_graph
                          and isinstance(selection.diagnostics, dict) else None))
                trace = trace.model_copy(update={"structural_packing": {
                    "added": list(packed.added), "trimmed": list(packed.trimmed)}})
                if packed.added:
                    evidence = packed.evidence
                    selection = selection.model_copy(update={
                        "evidence": evidence, "selected_count": len(evidence)})
            trace = trace.model_copy(
                update={
                    "evidence_count": len(evidence),
                    "evidence_ids": tuple(item.node_id for item in evidence),
                    "candidate_evidence_count": len(candidate_ids),
                    "selected_evidence_count": len(evidence),
                    "reasoning_mode": selection.reasoning_mode.value,
                }
            )
            trace = _with_retrieval_plan(trace, selection.diagnostics)
            for line in retrieval_lines(route.route, request.document_ids, len(candidate_ids),
                                        evidence, (perf_counter() - retrieval_started) * 1000):
                progress(line)
            conditional_answer = False
            if (pending is not None and pending.required and evidence
                    and self.answer_workflow_profile is AnswerWorkflowProfile.LEGACY):
                stage = "clarification_grounding"
                review_class = (SourceReferenceClarificationReview
                                if self.source_reference_clarification else ClarificationReview)
                clarification_reviews.append(review_class(
                    pending=pending, context=active_context, evidence=evidence,
                ))
                clarification_options: dict[str, Any] = (
                    {"caller_context": context, "question_parts": question_parts,
                     "required_document_ids": (
                         analysis.document_ids if len(analysis.document_ids) > 1 else ()
                     )} if self.question_bound_answerability else {}
                )
                receipts: list[SourceReferenceReceipt] = []
                if self.source_reference_clarification:
                    clarification_options["reference_catalogs"] = receipts
                try:
                    with measure_stage("clarification_grounding"):
                        resolved = await self._clarification.resolve(
                            question, active_context, evidence, pending, **_scoped(scope),
                            **clarification_options,
                        )
                finally:
                    if receipts:
                        clarification_reviews[-1] = clarification_reviews[-1].model_copy(
                            update={"catalog_receipt": receipts[-1]},
                        )
                clarification_reviews[-1] = clarification_reviews[-1].model_copy(
                    update={"resolved": resolved},
                )
                selection.diagnostics["clarification"] = {
                    "pending": pending.model_dump(mode="json", by_alias=True),
                    "resolved": resolved.model_dump(mode="json", by_alias=True),
                    "profile": self._clarification.profile.value,
                    "failOpen": bool(getattr(resolved, "fail_open", False)),
                }
                conditional_answer = (
                    self.source_bound_clarification_release
                    or self._clarification.profile is ClarificationProfile.APPLICABILITY_V1
                ) and bool(getattr(resolved, "answerable_conditionally", False))
                if resolved.required and not self._clarification_response:
                    conditional_answer = True
                    trace = trace.model_copy(update={"missing_slots": resolved.missing_slots})
                elif resolved.required:
                    trace = trace.model_copy(
                        update={
                            "clarification_required": True,
                            "missing_slots": resolved.missing_slots,
                        }
                    )
                    if stop_after_retrieval:
                        return RetrievalRun(
                            status="CLARIFICATION",
                            trace=trace,
                            candidate_ids=candidate_ids,
                            diagnostics={
                                **selection.diagnostics,
                                "retrievedBeforeClarification": [
                                    item.model_dump(mode="json", by_alias=True) for item in evidence
                                ],
                            },
                        )
                    return WorkflowRun(
                        ClarificationResponse(
                            request_id=request_id,
                            question=resolved.question or "Vui lòng bổ sung thông tin.",
                            missing_slots=resolved.missing_slots,
                            trace=trace,
                        )
                    )
            if deferred_focus and (
                route.route is Route.HYBRID_RAG or self._select_hierarchy_sources
            ):
                stage = "source_focus"
                with measure_stage("source_focus"):
                    selection = await self._focus_selection(request, selection)
                evidence = selection.evidence
                trace = trace.model_copy(update={
                    "evidence_count": len(evidence),
                    "evidence_ids": tuple(item.node_id for item in evidence),
                    "selected_evidence_count": len(evidence),
                })
            if stop_after_retrieval:
                return RetrievalRun(
                    status=(
                        "READY"
                        if candidate_ids and evidence and not selection.missing_document_ids
                        else "ABSTENTION"
                    ),
                    trace=trace,
                    evidence=evidence,
                    candidate_ids=candidate_ids,
                    missing_document_ids=selection.missing_document_ids,
                    diagnostics=selection.diagnostics,
                )
            if not candidate_ids:
                return WorkflowRun(
                    AbstentionResponse(
                        request_id=request_id,
                        route=route.route,
                        reason="Không đủ bằng chứng trong ba quy chế đã khóa.",
                        trace=trace,
                    )
                )
            required_document_ids = analysis.document_ids if len(analysis.document_ids) > 1 else ()
            if selection.missing_document_ids or not evidence:
                return WorkflowRun(
                    AbstentionResponse(
                        request_id=request_id,
                        route=route.route,
                        reason="Không đủ bằng chứng phủ các quy chế cần đối chiếu.",
                        trace=trace,
                    )
                )
            if self.answer_workflow_profile is AnswerWorkflowProfile.ANSWER_LED_V1:
                execution = (self._fast_answer_led if selection.reasoning_mode is ReasoningMode.FAST
                             else self._deep_answer_led)
                response, answer_audit = await execution.run(
                    question, active_context, evidence, caller_context=context,
                    question_parts=question_parts, required_document_ids=required_document_ids,
                    candidate_ids=candidate_ids, request_id=request_id, route=route.route,
                    trace=trace, snapshots=snapshots,
                )
                return WorkflowRun(response, answer_audit)
            grounded = (
                self._fast_grounded
                if selection.reasoning_mode is ReasoningMode.FAST
                else self._deep_grounded
            )
            verifier = (
                self._fast_verifier
                if selection.reasoning_mode is ReasoningMode.FAST
                else self._deep_verifier
            )
            requirements: FrozenRequirements | None = None
            def capture(stage_name: Literal[
                "requirements", "generation", "verification",
                "repair_generation", "repair_verification"
            ], attempt: int = 1, input_draft: GroundedDraft | None = None,
                selected: tuple[Evidence, ...] = evidence) -> None:
                snapshots.append(ContextSnapshot.capture(
                    question=question, stage=stage_name, attempt=attempt, context=active_context,
                    evidence=selected, candidate_evidence_ids=candidate_ids,
                    question_parts=question_parts, required_document_ids=required_document_ids,
                    input_draft=input_draft,
                    requirements=requirements,
                    caller_context=context if (
                        self._frozen_requirement_review or self.question_bound_answerability
                    ) else None,
                ))

            if self._frozen_requirement_review:
                stage = "requirements"
                capture("requirements")
                with measure_stage("requirements"):
                    requirements = await self._requirement_planner.plan(
                        question, context,
                        tuple({"evidenceId": f"E{i}", "nodeId": item.node_id,
                               "documentId": item.document_id, "excerpt": item.text}
                              for i, item in enumerate(evidence, 1)),
                        question_parts=question_parts,
                    )
            map_findings: tuple[MapFinding, ...] = ()
            if self._map_step is not None and route.route is Route.HIERARCHICAL_RAG:
                tasks = plan_map_tasks(
                    question, selection.diagnostics.get("validatedPlan", {}), evidence,
                    selection.diagnostics.get("graphTrace", ()),
                )
                if tasks:
                    stage = "map"
                    with measure_stage("map"):
                        map_findings = await self._map_step.run(
                            question, active_context, tasks, evidence)
                    selection.diagnostics["mapReduce"] = findings_payload(map_findings)
            stage = "generation"
            capture("generation")
            generation_options: dict[str, Any] = (
                {"requirements": requirements} if requirements is not None else {}
            )
            verification_options: dict[str, Any] = (
                {"requirements": requirements, "caller_context": context}
                if requirements is not None else {}
            )
            if self.question_bound_answerability:
                generation_options["caller_context"] = context
                verification_options["caller_context"] = context
            if conditional_answer:
                generation_options["conditional_answer"] = True
                verification_options["conditional_answer"] = True
            with measure_stage("generation"):
                draft = await grounded.generate(
                    question,
                    active_context,
                    evidence,
                    question_parts=question_parts,
                    required_document_ids=required_document_ids,
                    **generation_options,
                    **self._augmentation_options(route.route, evidence, question, map_findings,
                                                 compare_documents=compare_documents,
                                                 reasoning_type=route.reasoning_type),
                )
            if (self._consistency_selector is not None
                    and route.route in self._consistency_routes
                    and selection.reasoning_mode is not ReasoningMode.FAST):
                stage = "consistency"
                with measure_stage("consistency"):
                    candidates = [(evidence, draft)]
                    for order in orderings(evidence, question)[1:]:
                        candidates.append((order, await grounded.generate(
                            question, active_context, order, question_parts=question_parts,
                            required_document_ids=required_document_ids, **generation_options,
                            # Map labels index the ranked pack; a reordered pack drops them.
                            **self._augmentation_options(
                                route.route, order, question, (),
                                compare_documents=compare_documents,
                                reasoning_type=route.reasoning_type),
                        )))
                    usable = [(order, candidate) for order, candidate in candidates
                              if candidate.claims and self._source_checks_pass(
                                  verifier, question, order, candidate, question_parts,
                                  required_document_ids)]
                    declined = [(order, candidate) for order, candidate in candidates
                                if declares_insufficient(candidate)]
                    progress(consistency_line(len(candidates), len(usable), len(evidence)))
                    if (self._not_regulated is NotRegulatedProfile.ABSTAIN_V1
                            and 2 * len(declined) > len(candidates)):
                        # T164-F P2: most drafts find the question unregulated — abstain.
                        evidence, draft = declined[0]
                    elif len(usable) > 1:
                        index, _ = await self._consistency_selector.choose(
                            question, [candidate for _, candidate in usable])
                        evidence, draft = usable[index]
                    elif usable:
                        evidence, draft = usable[0]
                trace = trace.model_copy(update={
                    "evidence_ids": tuple(item.node_id for item in evidence)})
            if (self._not_regulated is NotRegulatedProfile.ABSTAIN_V1
                    and declares_insufficient(draft)):
                # T164-F P2: the model found no applicable provision for any part; a repair would
                # only push it to answer from a near-miss provision.
                capture("verification", input_draft=draft, selected=evidence)
                return WorkflowRun(AbstentionResponse(
                    request_id=request_id, route=route.route,
                    reason=insufficient_reason(draft), trace=trace,
                ))
            stage = "verification"
            # The context the draft was written from: after self-consistency it is the chosen
            # order, not the ranked pack bound as capture's default.
            capture("verification", input_draft=draft, selected=evidence)
            with measure_stage("verification"):
                first = await verifier.verify(
                    question,
                    active_context,
                    evidence,
                    draft,
                    question_parts=question_parts,
                    required_document_ids=required_document_ids,
                    **verification_options,
                )
            first = self._rule_check_result(route.route, question, evidence, draft, first)
            scan_plan = selection.diagnostics.get("validatedPlan", {})
            first = self._scan_coverage_result(route.route, scan_plan, evidence, draft, first)
            progress(verification_line(first.status.value, first.issues))
            repair_eligible = not self._frozen_requirement_review and (
                first.status is VerificationStatus.FAIL or not draft.claims
            )
            trace = trace.model_copy(
                update={
                    "first_verification": first.status,
                    "first_issues": first.issues,
                    "repair_eligible": repair_eligible,
                }
            )
            audit = VerificationAudit(
                context=active_context,
                candidate_evidence_ids=candidate_ids,
                evidence_ids=tuple(item.node_id for item in evidence),
                initial_evidence=evidence,
                final_evidence=evidence,
                initial_draft=draft,
                first_result=first,
                repair_eligible=repair_eligible,
            )
            if first.status is VerificationStatus.PASS and draft.claims:
                trace = trace.model_copy(update={"cited_evidence_count": len(draft.citations)})
                return WorkflowRun(
                    self._answer_response(request_id, route.route, draft, trace), audit
                )
            current_draft = draft
            current_result = first
            if self._frozen_requirement_review:
                return WorkflowRun(AbstentionResponse(
                    request_id=request_id, route=route.route,
                    reason="Không đủ căn cứ đã xác minh để trả lời trong corpus.", trace=trace,
                ), audit)
            repair_evidence = evidence
            if selection.reasoning_mode is ReasoningMode.FAST:
                repair_evidence = self._repair_evidence(
                    question, evidence, analysis.document_ids, facets, route.reason
                )
                if repair_evidence:
                    trace = trace.model_copy(
                        update={
                            "evidence_count": len(repair_evidence),
                            "evidence_ids": tuple(item.node_id for item in repair_evidence),
                            "selected_evidence_count": len(repair_evidence),
                            "reasoning_mode": "FAST_TO_DEEP",
                        }
                    )
            for attempt in range(1, _MAX_REPAIR_ATTEMPTS + 1):
                trace = trace.model_copy(update={"repair_attempted": True})
                stage = "repair_generation"
                capture("repair_generation", attempt, current_draft, repair_evidence)
                with measure_stage("repair_generation"):
                    repaired = await self._deep_grounded.generate(
                        question,
                        active_context,
                        repair_evidence,
                        repair_feedback=(
                            self._repair_feedback(current_result.issues)
                            if current_result.status is VerificationStatus.FAIL
                            else self._answerability_repair_feedback()
                        ),
                        previous_sections=current_draft.sections,
                        review_feedback=current_result.review_feedback,
                        question_parts=question_parts,
                        required_document_ids=required_document_ids,
                        **generation_options,
                        **self._augmentation_options(
                            route.route, repair_evidence, question,
                            # Map labels index the mapped evidence; a changed pack drops them.
                            map_findings if repair_evidence is evidence else (),
                            compare_documents=compare_documents,
                            reasoning_type=route.reasoning_type,
                        ),
                    )
                stage = "repair_verification"
                capture("repair_verification", attempt, repaired, repair_evidence)
                with measure_stage("repair_verification"):
                    final = await self._deep_verifier.verify(
                        question,
                        active_context,
                        repair_evidence,
                        repaired,
                        question_parts=question_parts,
                        required_document_ids=required_document_ids,
                        **verification_options,
                    )
                final = self._scan_coverage_result(route.route, scan_plan, repair_evidence,
                                                   repaired, final)
                progress(verification_line(final.status.value, final.issues, attempt=attempt))
                trace = trace.model_copy(
                    update={
                        "repair_attempted": True,
                        "final_verification": final.status,
                        "final_issues": final.issues,
                    }
                )
                audit = VerificationAudit(
                    context=active_context,
                    candidate_evidence_ids=audit.candidate_evidence_ids,
                    evidence_ids=tuple(item.node_id for item in repair_evidence),
                    initial_evidence=audit.initial_evidence,
                    final_evidence=repair_evidence,
                    initial_draft=draft,
                    first_result=first,
                    repair_eligible=True,
                    repaired_draft=repaired,
                    final_result=final,
                )
                if final.status is VerificationStatus.PASS and repaired.claims:
                    trace = trace.model_copy(
                        update={"cited_evidence_count": len(repaired.citations)}
                    )
                    return WorkflowRun(
                        self._answer_response(request_id, route.route, repaired, trace), audit
                    )
                current_draft = repaired
                current_result = final
            if (self._answer_profile is GroundedAnswerProfile.COMPACT_V2
                    and draft.claims and first.deterministic_pass):
                # ADR-0098: a semantic veto alone does not discard a draft whose
                # citations passed every deterministic source check.
                trace = trace.model_copy(update={"cited_evidence_count": len(draft.citations)})
                return WorkflowRun(self._answer_response(
                    request_id, route.route, draft, trace, status=VerificationStatus.FAIL,
                ), audit)
            for shown, result in ((current_draft, current_result), (draft, first)):
                if shown.claims and calculation_format_only(result.issues):
                    trace = trace.model_copy(
                        update={"cited_evidence_count": len(shown.citations)})
                    return WorkflowRun(self._answer_response(
                        request_id, route.route, shown, trace, status=VerificationStatus.FAIL,
                    ), audit)
            return WorkflowRun(
                AbstentionResponse(
                    request_id=request_id,
                    route=route.route,
                    reason="Không đủ căn cứ đã xác minh để trả lời trong corpus.",
                    trace=trace,
                ),
                audit,
            )
        except (ProviderRequestError, ProviderResponseError) as exc:
            trace = trace.model_copy(update={"failures": (*trace.failures, WorkflowFailureTrace(
                stage=stage, error_code=self._provider_error_code(exc),
                response_code=exc.code.value if isinstance(exc, ProviderResponseError) else None,
                status_code=exc.status_code if isinstance(exc, ProviderRequestError) else None,
            ))})
            return WorkflowRun(
                ErrorResponse(
                    request_id=request_id,
                    code=self._provider_error_code(exc),
                    message=(
                        "Câu hỏi và bằng chứng cùng ngân sách trả lời vượt giới hạn context "
                        "của host LLM. Kiểm tra cấu hình context trên dịch vụ LLM remote."
                        if isinstance(exc, ProviderContextLimitError)
                        else "Dịch vụ trả lời tạm thời không khả dụng."
                    ),
                    trace=trace,
                ),
                audit,
            )

    @staticmethod
    def _attach_telemetry(run: WorkflowRun, telemetry: WorkflowTelemetry) -> WorkflowRun:
        trace = AdaptiveWorkflow._telemetry_trace(run.response.trace, telemetry)
        response = run.response.model_copy(update={"trace": trace})
        return replace(run, response=response)

    @staticmethod
    def _telemetry_trace(trace: WorkflowTrace, telemetry: WorkflowTelemetry) -> WorkflowTrace:
        calls = telemetry.provider_calls

        def complete_sum(values: list[int | None]) -> int | None:
            if not values or any(value is None for value in values):
                return None
            return sum(value for value in values if value is not None)

        def complete_max(values: list[int | None]) -> int | None:
            if not values or any(value is None for value in values):
                return None
            return max(value for value in values if value is not None)

        return trace.model_copy(
            update={
                "stage_timings_ms": dict(telemetry.stage_timings_ms),
                "provider_call_count": len(calls),
                "provider_prompt_tokens": complete_sum([call.prompt_tokens for call in calls]),
                "provider_completion_tokens": complete_sum(
                    [call.completion_tokens for call in calls]
                ),
                "provider_reasoning_tokens": complete_sum(
                    [call.reasoning_tokens for call in calls]
                ),
                "provider_total_tokens": complete_sum([call.total_tokens for call in calls]),
                "provider_max_prompt_tokens": complete_max([call.prompt_tokens for call in calls]),
                "provider_max_total_tokens": complete_max([call.total_tokens for call in calls]),
                "provider_calls": tuple(
                    ProviderCallTrace(
                        stage=call.stage,
                        elapsed_ms=call.elapsed_ms,
                        prompt_tokens=call.prompt_tokens,
                        completion_tokens=call.completion_tokens,
                        total_tokens=call.total_tokens,
                        finish_reason=call.finish_reason,
                    )
                    for call in calls
                ),
                "output_attempts": tuple(OutputAttemptTrace.model_validate(asdict(item))
                                         for item in telemetry.output_attempts),
            }
        )

    @staticmethod
    def _repair_feedback(issues: tuple[str, ...]) -> str:
        guidance = [", ".join(issues)]
        unsupported = [
            issue.rsplit("_", 1)[-1]
            for issue in issues
            if re.fullmatch(r"UNSUPPORTED_CLAIM_\d+", issue)
        ]
        if unsupported:
            guidance.append(
                "Nhận định "
                + ", ".join(unsupported)
                + " phải khớp nodeId được dẫn với đoạn trích citableSources; "
                "hãy thay citation không hỗ trợ hoặc sửa nội dung nhận định."
            )
        if "CLAIM_COUNT_MISMATCH" in issues:
            guidance.append("Trả đầy đủ danh sách nhận định, mỗi ý kèm mọi căn cứ cần thiết.")
        if "QUESTION_SECTION_MISMATCH" in issues or "SECTION_CLAIM_MISMATCH" in issues:
            guidance.append("Trả đúng một section cho từng questionId theo đúng thứ tự.")
        if "GRANULARITY" in issues:
            guidance.append("Dẫn điều khoản hoặc điểm hẹp nhất đủ hỗ trợ nhận định.")
        if "INCOMPLETE_EVIDENCE" in issues:
            guidance.append("Trả đủ các vế hỏi; bổ sung điều kiện/ngoại lệ có trong evidence.")
        uncovered = next(
            (
                issue.split(":", 1)[1]
                for issue in issues
                if issue.startswith("UNCOVERED_RELEVANT_EVIDENCE:")
            ),
            None,
        )
        if uncovered:
            guidance.append(f"Rà và phản ánh các evidence liên quan còn bị bỏ sót: {uncovered}.")
        if "INTERNAL_CONTRADICTION" in issues:
            guidance.append(
                "Đối chiếu mọi nhận định theo từng văn bản; bỏ hoặc sửa phần tổng hợp "
                "mâu thuẫn với phần chi tiết và evidence."
            )
        if "APPLICABILITY" in issues:
            guidance.append("Kiểm lại khóa, thời điểm, đối tượng; không trộn các quy chế.")
        if "CALCULATION_MISSING" in issues:
            # T164-R bench-284: a worked step under another label is not checked.
            guidance.append(
                "Thêm claim riêng có citation bắt đầu đúng bằng 'Phép tính: <biểu thức> = "
                "<kết quả> <đơn vị>.' từ đầu vào có nguồn."
            )
        if any(issue.startswith("CALCULATION_MISMATCH") for issue in issues):
            guidance.append("Tính lại từ đầu vào có nguồn; ghi Phép tính và kết quả chính xác.")
        if any(issue.startswith("CALCULATION_UNSOURCED_INPUT_") for issue in issues):
            # T164-R bench-299: the conversion table was cited by another claim only.
            guidance.append(
                "Claim Phép tính phải tự trích dẫn mọi evidence chứa số đầu vào của nó "
                "(ví dụ bảng quy đổi điểm), không chỉ claim khác."
            )
        if any(issue.startswith("CALCULATION_INVALID_") for issue in issues):
            guidance.append(
                "Tách phép tính thành text riêng bắt đầu bằng Phép tính: biểu thức = "
                "kết quả đơn vị; chỉ gồm + - * / và ngoặc, không % hay phép so sánh."
            )
        return " ".join(guidance)[:500]

    @staticmethod
    def _answerability_repair_feedback() -> str:
        return (
            "Rà lại toàn bộ evidence theo từng vế hỏi và từng văn bản. Nếu evidence "
            "đủ để suy ra câu trả lời thì phải tạo claim có citation; không được từ "
            "chối chỉ vì câu chữ nguồn khác câu hỏi. Chỉ giữ INSUFFICIENT_EVIDENCE "
            "khi sau khi rà lại vẫn thiếu căn cứ hoặc dữ kiện thiết yếu cụ thể."
        )

    def _planner_hint(
        self, question: str, reason: RouteReason, mode: VersionMode,
        unified_plan: Mapping[str, Sequence[str]] | None,
        analysis: QuestionAnalysis | None = None,
    ) -> PlannerHint | None:
        """ADR-0111 E4: the router's decision replaces the planner's category (VER-005).
        F38.1: with ``analysis`` the given subqueries are stripped like the search text."""
        if self._plan_profile is PlanProfile.PLANNER_V1:
            return None
        category = derived_category(reason, mode)

        def stripped(subqueries: Sequence[str]) -> tuple[str, ...]:
            if analysis is None:
                return tuple(subqueries)
            return strip_subqueries(self._retrieval_query, tuple(subqueries), analysis)

        if unified_plan is not None:
            return PlannerHint(category=category,
                               subqueries=stripped(unified_plan["subqueries"]),
                               entities=tuple(unified_plan["entities"]))
        if not planner_needed(reason, mode):
            plan = direct_plan(question)
            return PlannerHint(category=category,
                               subqueries=stripped(plan["subqueries"]))
        return PlannerHint(category=category)

    @staticmethod
    def _question_facets(question: str) -> tuple[str, ...]:
        return extract_question_facets(question)

    def _augmentation_options(
        self, route: Route, evidence: tuple[Evidence, ...], question: str = "",
        map_findings: tuple[MapFinding, ...] = (),
        *, compare_documents: tuple[str, ...] = (),
        reasoning_type: ReasoningType | None = None,
    ) -> dict[str, Any]:
        """ADR-0102: the branch profile augments only HierarchicalRAG-routed answers. ADR-0114 D:
        the
        Plan-and-Solve reasoning gate applies to both branches by router reasoning type."""
        options = self._branch_augmentation(route, evidence, question, map_findings,
                                            compare_documents=compare_documents)
        if (self._plan_solve_gate is PlanSolveGate.REASONING_R_V1
                and reasoning_type is not None and reasoning_type.value in PLAN_SOLVE_TYPES):
            current = options.get("augmentation", AnswerAugmentation())
            options["augmentation"] = replace(current, plan_solve=True)
        if self._icl_gate is IclGate.ALL_V1:
            current = options.get("augmentation", AnswerAugmentation())
            options["augmentation"] = replace(current, icl=True)
        if self._relation_map_gate is RelationMapGate.ALL_V1:
            assert self._graph_v3 is not None and self._rule_graph is not None
            current = options.get("augmentation", AnswerAugmentation())
            options["augmentation"] = replace(current, graph_context=True, graph_v3=True,
                                              relation_map=True)
            options["evidence_map"] = build_relation_map(evidence, self._graph_v3,
                                                         self._rule_graph)
        return options

    def _branch_augmentation(
        self, route: Route, evidence: tuple[Evidence, ...], question: str,
        map_findings: tuple[MapFinding, ...], *, compare_documents: tuple[str, ...],
    ) -> dict[str, Any]:
        if not self._hierarchical_rag_answer.enabled or route is not Route.HIERARCHICAL_RAG:
            return {}
        options: dict[str, Any] = {"augmentation": self._hierarchical_rag_answer}
        if (self._version_pairs is not None and compare_documents
                and not self._hierarchical_rag_answer.rule_graph):
            # ADR-0111 EDIFF_PAIRS_V1: only the version pairs of the rule-graph block.
            assert self._version_pairs.graph is not None
            pairs = build_rule_context(evidence, self._version_pairs.graph).get("versionDiff")
            if pairs:
                options["augmentation"] = replace(self._hierarchical_rag_answer, rule_graph=True)
                options["rule_context"] = {"versionDiff": pairs}
        if self._hierarchical_rag_answer.graph_v3:
            assert self._graph_v3 is not None
            options["evidence_map"] = build_graph_v3_map(evidence, self._graph_v3)
        elif self._hierarchical_rag_answer.graph_context and isinstance(
            self._retriever, HierarchicalRAGRetriever
        ):
            operators = self._retriever.operators
            options["evidence_map"] = build_evidence_map(
                evidence, operators.records, operators.bundle)
        if self._hierarchical_rag_answer.rule_graph and self._rule_graph is not None:
            options["rule_context"] = build_rule_context(evidence, self._rule_graph)
        if self._hierarchical_rag_answer.rule_check and self._rule_graph is not None:
            options["rule_checks"] = [c.describe() for c in rule_check.evaluate(
                question, evidence, self._rule_graph)]
        if self._hierarchical_rag_answer.map_reduce and map_findings:
            options["map_findings"] = findings_payload(map_findings)
        return options

    def _rule_check_result(
        self, route: Route, question: str, evidence: tuple[Evidence, ...],
        draft: GroundedDraft, result: VerificationResult,
    ) -> VerificationResult:
        """T150K: a draft contradicting a deterministic threshold check goes to repair."""
        if (not self._hierarchical_rag_answer.rule_check or self._rule_graph is None
                or route is not Route.HIERARCHICAL_RAG):
            return result
        found = rule_check.contradictions(
            draft, rule_check.evaluate(question, evidence, self._rule_graph))
        if not found:
            return result
        return result.model_copy(update={
            "status": VerificationStatus.FAIL,
            "issues": (*result.issues, "RULE_CHECK_CONTRADICTION"),
            "review_feedback": (*result.review_feedback, *(f[:900] for f in found))[:80],
        })

    @staticmethod
    def _source_checks_pass(
        verifier: CitationVerifier, question: str, evidence: tuple[Evidence, ...],
        draft: GroundedDraft, question_parts: tuple[QuestionPart, ...],
        required_document_ids: tuple[str, ...],
    ) -> bool:
        """A self-consistency candidate passes the deterministic source checks; a
        calculation-format issue alone does not drop it (it no longer blocks an answer)."""
        issues = tuple(verifier.deterministic_issues(
            question, evidence, draft, question_parts=question_parts,
            required_document_ids=required_document_ids))
        return not issues or calculation_format_only(issues)

    def _answer_context(self, selection: EvidenceSelection, route: Route,
                        document_ids: tuple[str, ...]) -> EvidenceSelection:
        """T164-R NN1: the first units of the ranked pack that fit the answer budget. The answer
        prompt was ~30 thousand tokens at 36 KB for a 4B model. Hybrid keeps its per-document
        balance (``select_hybrid_context``); the Hierarchical pack keeps its order."""
        assert self._answer_context_bytes is not None
        evidence = (select_hybrid_context(selection.evidence, document_ids,
                                          self._answer_context_bytes)
                    if route is Route.HYBRID_RAG
                    else cap_context_bytes(selection.evidence, self._answer_context_bytes))
        present = {item.document_id for item in evidence}
        return selection.model_copy(update={
            "evidence": evidence, "selected_count": len(evidence),
            "missing_document_ids": tuple(doc for doc in document_ids if doc not in present),
        })

    def _scan_coverage_result(
        self, route: Route, plan: Mapping[str, Any], evidence: tuple[Evidence, ...],
        draft: GroundedDraft, result: VerificationResult,
    ) -> VerificationResult:
        """T164-R P2: a structure-scan answer that leaves out a packed Article of the scanned
        Chapter goes to repair, naming the Articles and their evidence labels. The
        deterministic source checks are untouched, so a still-incomplete repair cannot turn a
        cited answer into an abstention."""
        if (self._scan_coverage is ScanCoverageProfile.OFF or route is not Route.HIERARCHICAL_RAG
                or not draft.claims):
            return result
        missing = missing_scan_articles(draft, scan_articles(plan, evidence))
        if not missing:
            return result
        return result.model_copy(update={
            "status": VerificationStatus.FAIL,
            "issues": (*result.issues, SCAN_ISSUE),
            "review_feedback": (*result.review_feedback, scan_feedback(missing))[:80],
        })

    async def route_decision(self, question: str, context: QuestionContext) -> RouteDecision:
        """Evaluation boundary: the production router alone, without clarification or retrieval
        on the chosen branch. The normal chatbot run never calls this."""
        scope = await self._scope(question)
        active_context = analyze_question(question, context, scope).context
        router_input = await self._router_input(question, active_context, **_scoped(scope))
        return await self._routing.route(question, active_context, **_scoped(scope),
                                         **router_input)

    async def _scope(self, question: str) -> ScopeExtraction | None:
        """F28.2: the request's one scope extraction; None keeps the regex-only scope."""
        if self._scope_extractor is None:
            return None
        with measure_stage("scope_extraction"):
            return await self._scope_extractor.extract(question)

    async def _router_input(
        self, question: str, context: QuestionContext, scope: ScopeExtraction | None = None,
    ) -> _RouterInput:
        """Router V9 reads what the Hybrid branch would answer from; other routers read nothing."""
        if not self._router_reads_evidence:
            return _RouterInput()
        evidence = await self.router_articles(question, context, **_scoped(scope))
        if not self._router_reads_toc:
            return _RouterInput(evidence=evidence)
        documents = analyze_question(question, context, scope).document_ids
        return _RouterInput(evidence=evidence, outline=regulation_outline(
            cast(OutlineSources, self._sources), documents))

    async def router_articles(
        self, question: str, context: QuestionContext, scope: ScopeExtraction | None = None,
    ) -> tuple[RouterArticle, ...]:
        """What a retrieval-reading router is shown. No LLM call: Hybrid retrieval is local."""
        analysis = analyze_question(question, context, scope)
        request = RetrievalRequest(
            question=question,
            search_text=retrieval_search_text(self._retrieval_query, question, analysis),
            document_ids=retrieval_documents(analysis, self._version_ablation),
            cohort_code=analysis.context.cohort_code,
            admission_year=analysis.context.admission_year,
            top_k=_RETRIEVAL_CANDIDATE_LIMIT,
        )
        hybrid = RouteDecision(route=Route.HYBRID_RAG, confidence=1,
                               reason=RouteReason.DIRECT_PROVISION,
                               retrieval_strategy=RetrievalStrategy.HYBRID_ONLY,
                               normalized_context=analysis.context)
        selection, _ = await self._prepare_evidence(
            request, hybrid, self._question_facets(question), force_mode=ReasoningMode.DEEP)
        if not self._router_reads_context:
            return article_digest(selection.evidence)
        if self._answer_context_bytes is not None:
            # F21.9: the same units the Hybrid branch would answer from.
            selection = self._answer_context(selection, Route.HYBRID_RAG, request.document_ids)
        return article_digest(selection.evidence, total_bytes=ROUTER_CONTEXT_BYTES,
                              article_bytes=ROUTER_CONTEXT_BYTES,
                              max_articles=ROUTER_CONTEXT_ARTICLES)

    async def _prepare_evidence(
        self, request: RetrievalRequest, route: RouteDecision, facets: tuple[str, ...],
        *, force_mode: ReasoningMode | None = None,
        defer_source_focus: bool = False,
        compare_documents: tuple[str, ...] = (),
    ) -> tuple[EvidenceSelection, tuple[str, ...]]:
        if self._evidence_preparer is not None:
            selection, candidates = await self._evidence_preparer.prepare(request, route, facets)
            if force_mode is not None:
                selection = selection.model_copy(update={"reasoning_mode": force_mode})
            return selection, candidates
        mode = force_mode or choose_reasoning_mode(
            request.question, facets=facets, route_reason=route.reason,
        )
        retriever = self._retriever
        diagnostics: dict[str, Any] = {}
        if route.route is Route.HYBRID_RAG:
            if self._hybrid_retriever is None:
                raise ValueError("Hybrid route requires a configured Hybrid retriever")
            retriever = self._hybrid_retriever
        if isinstance(retriever, HierarchicalRAGRetriever):
            prepared = await retriever.retrieve_prepared(request)
            evidence, candidate_ids = prepared.evidence, prepared.candidate_ids
            if self._hierarchical_rag_structure is not None:
                # ADR-0107 STRUCTURED_V1; units outside the asked scope are filtered below.
                evidence = apply_structure(
                    request.question, evidence, self._hierarchical_rag_structure
                )
            if self._version_pairs is not None and compare_documents:
                # ADR-0111 EDIFF_PAIRS_V1: CORRESPONDS_TO counterparts in the compared
                # regulations; the shared operator fills only a missing regulation inside the
                # first window and appends every other counterpart after it (T153B).
                evidence = align_versions(request.question, evidence, self._version_pairs,
                                          compare_documents)
            diagnostics = {
                key: prepared.diagnostics[key]
                for key in (
                    "validatedPlan",
                    "rankedFamilyIds",
                    "selectionTrace",
                    "groupCompleteness",
                    "graphTrace",
                    "selectedGroupTextBytes",
                    "selectedGroupIds",
                    "evidenceReranking",
                    "requirementSupport",
                    "bookIndex",
                    "bookIndexRelations",
                )
                if key in prepared.diagnostics
            }
            if force_mode is None and prepared.plan_category != "SINGLE_HOP":
                mode = ReasoningMode.DEEP
        else:
            evidence = await retriever.retrieve(request)
            candidate_ids = tuple(item.node_id for item in evidence)
        allowed = set(request.document_ids)
        evidence = tuple(item for item in evidence if not allowed or item.document_id in allowed)
        if (self._article_merge_bytes is None and route.route is not Route.HYBRID_RAG
                and getattr(retriever, "relations", None) is not None):
            # ADR-0109 relation units are appended; keep the HierarchicalRAG pack inside its budget.
            evidence = cap_context_bytes(evidence, self._hybrid_context_bytes)
        if self._article_merge_bytes is not None:
            evidence = merge_short_articles(
                evidence, cast(ArticleSources, self._sources), self._article_merge_bytes,
                self._article_merge_head,
            )
            if route.route is not Route.HYBRID_RAG:
                # Hybrid re-packs below; the HierarchicalRAG pack must stay within its budget.
                evidence = cap_context_bytes(evidence, self._hybrid_context_bytes)
        if route.route is not Route.HYBRID_RAG and self._evidence_set_selector is not None:
            # T164-R B: a permutation of the final pack, so what the LLM is sent never changes.
            evidence, chosen = await self._evidence_set_selector.select(
                request.question, evidence, diagnostics.get("validatedPlan", {}))
            diagnostics = {**diagnostics, "evidenceSetSelection": chosen}
        focused = not defer_source_focus and self._source_selector is not None and (
            route.route is Route.HYBRID_RAG or self._select_hierarchy_sources
        )
        if focused:
            initial = EvidenceSelection(
                evidence=evidence, reasoning_mode=mode, candidate_count=len(candidate_ids),
                selected_count=len(evidence), diagnostics=diagnostics,
            )
            focused_selection = await self._focus_selection(request, initial)
            evidence = focused_selection.evidence
            diagnostics = focused_selection.diagnostics
        if route.route is Route.HYBRID_RAG and not defer_source_focus:
            if not focused and mode is ReasoningMode.FAST and not facets:
                evidence = literal_conversion_context(
                    request.question,
                    evidence,
                    request.document_ids,
                )
            evidence = select_hybrid_context(
                evidence, request.document_ids, self._hybrid_context_bytes
            )
        present = {item.document_id for item in evidence}
        missing = tuple(doc for doc in request.document_ids if doc not in present)
        selection = EvidenceSelection(
            evidence=evidence,
            reasoning_mode=mode,
            candidate_count=len(candidate_ids),
            selected_count=len(evidence),
            missing_document_ids=missing,
            diagnostics=diagnostics,
        )
        return selection, candidate_ids

    async def _focus_selection(
        self, request: RetrievalRequest, selection: EvidenceSelection,
    ) -> EvidenceSelection:
        assert self._source_selector is not None
        evidence = await self._source_selector.select(
            request.question, selection.evidence, request.document_ids, self._hybrid_context_bytes,
        )
        present = {item.document_id for item in evidence}
        return selection.model_copy(update={
            "evidence": evidence, "selected_count": len(evidence),
            "missing_document_ids": tuple(
                doc for doc in request.document_ids if doc not in present
            ),
            "diagnostics": {**selection.diagnostics, "sourceSelection": {
                "policy": "source-owned-whole-provisions-v2",
                "selectedNodeIds": [item.node_id for item in evidence],
                "selectedTextBytes": sum(len(e.text.encode("utf-8")) for e in evidence),
            }},
        })

    def _repair_evidence(
        self,
        question: str,
        evidence: tuple[Evidence, ...],
        document_ids: tuple[str, ...],
        facets: tuple[str, ...],
        reason: RouteReason,
    ) -> tuple[Evidence, ...]:
        # Both branches already selected visible context; repair must not silently change it.
        return evidence

    @staticmethod
    def _answer_response(
        request_id: str, route: Route, draft: GroundedDraft, trace: WorkflowTrace,
        *, status: VerificationStatus = VerificationStatus.PASS,
    ) -> AnswerResponse:
        if route is Route.GENERAL_LLM:
            raise ValueError("general route cannot produce a grounded answer")
        return AnswerResponse(
            request_id=request_id,
            route=route,
            answer=(
                render_grounded_sections(draft.sections, draft.citations)
                if draft.sections
                else render_grounded_answer(draft.claims, draft.citations)
            ),
            citations=draft.citations,
            trace=trace.model_copy(update={"final_verification": status}),
        )

    @staticmethod
    def _provider_error_code(
        exc: ProviderRequestError | ProviderResponseError,
    ) -> ProviderFailureCode:
        return provider_failure_code(exc)


__all__ = ["AdaptiveWorkflow", "RetrievalRun", "VerificationAudit", "WorkflowRun"]
