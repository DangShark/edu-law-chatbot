"""Native retrievers through the unchanged shared answer/verification pipeline.

HYBRID_RAG here is the shared grounded presentation transport, not B3's
algorithm identity. Forced native methods never escalate to HierarchicalRAG. Raw native
context is a retrieval receipt, not an answer from the legacy baseline generator.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any

from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteDecision
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.evidence_selection import (
    EvidenceSelection,
    ReasoningMode,
    choose_reasoning_mode,
)
from edu_law_rag.workflow.hybrid_context import select_hybrid_context

from edu_law_eval.canonical_chunk_bridge import METHODS, CanonicalChunkBridge
from edu_law_eval.common_evidence_presentation import (
    PRESENTATION_POLICY,
    PRESENTATION_SHA256,
    CanonicalHeadingPresentation,
)
from edu_law_eval.native_baselines import NativeHit, NativeRetrievers
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import METRIC_PROTOCOL_VERSION

COMMON_WORKFLOW_PROFILE = {
    "schemaVersion": "native-common-workflow-v3",
    "answerContract": "SERVER_COVERAGE_SOURCE_BOUND_RELEASE_V3",
    "generationRole": "DEEP_NON_THINKING",
    "generationMaxTokens": 16384,
    "contextBytes": 36000,
    "nativeRetrievalTopK": 100,
    "nativeUnit": "UNCHANGED_CHUNK",
    "coverageProtocol": METRIC_PROTOCOL_VERSION,
    "nativeCanonicalTextExpansion": False,
    "nativeHierarchicalRagFallback": False,
    "evidencePresentation": PRESENTATION_POLICY,
    "presentationPolicySha256": PRESENTATION_SHA256,
    "headingOnlySourceExpansion": True,
    "headingIncludedInContextBudget": True,
}


class NativeContextPreparer:
    def __init__(
        self,
        native: NativeRetrievers,
        bridge: CanonicalChunkBridge,
        method: str,
        *,
        context_bytes: int = 36000,
    ) -> None:
        if method not in METHODS or context_bytes < 1:
            raise ValueError("Invalid native context configuration")
        self.native, self.bridge, self.method = native, bridge, method
        self.context_bytes = context_bytes
        self.raw_hits: tuple[NativeHit, ...] = ()
        self.selected_hits: tuple[NativeHit, ...] = ()

    async def prepare(
        self, request: RetrievalRequest, route: RouteDecision, facets: tuple[str, ...]
    ) -> tuple[EvidenceSelection, tuple[str, ...]]:
        self.raw_hits, self.selected_hits = (), ()
        self.raw_hits = await asyncio.to_thread(
            self.native.retrieve,
            self.method,
            request.question,
            top_k=request.top_k,
        )
        evidence = self.bridge.convert(self.raw_hits, method=self.method)
        allowed = set(request.document_ids)
        scoped = tuple(item for item in evidence if not allowed or item.document_id in allowed)
        selected = select_hybrid_context(scoped, request.document_ids, self.context_bytes)
        native_by_object = {
            id(item): hit for item, hit in zip(evidence, self.raw_hits, strict=True)
        }
        self.selected_hits = tuple(native_by_object[id(item)] for item in selected)
        candidate_ids = tuple(hit.chunk_id for hit in self.raw_hits)
        present = {item.document_id for item in selected}
        selection = EvidenceSelection(
            evidence=selected,
            reasoning_mode=choose_reasoning_mode(
                request.question,
                facets=facets,
                route_reason=route.reason,
            ),
            candidate_count=len(candidate_ids),
            selected_count=len(selected),
            missing_document_ids=tuple(doc for doc in request.document_ids if doc not in present),
            diagnostics={
                "methodIdentity": self.native.identities[self.method],
                "nativeCandidateIds": list(candidate_ids),
                "nativeSelectedIds": [hit.chunk_id for hit in self.selected_hits],
                "contextPolicy": "SCOPED_DOCUMENT_BALANCED_WHOLE_CHUNK_BYTES",
                "contextBytes": self.context_bytes,
            },
        )
        return selection, candidate_ids


class CommonWorkflowSuite:
    """Serial suite. All providers are injected; construction never calls a network."""

    methods = (*METHODS, "ADAPTIVE")

    def __init__(
        self,
        *,
        native: NativeRetrievers,
        bridge: CanonicalChunkBridge,
        adaptive: AdaptiveWorkflow,
        decision: AsyncJsonChatProvider,
        fast: AsyncJsonChatProvider,
        deep: AsyncJsonChatProvider,
        context_bytes: int = 36000,
    ) -> None:
        self.native, self.bridge, self.adaptive = native, bridge, adaptive
        self.presentation = CanonicalHeadingPresentation(
            bridge.sources, context_bytes=context_bytes,
        )
        self.preparers = {
            method: NativeContextPreparer(native, bridge, method, context_bytes=context_bytes)
            for method in METHODS
        }
        # The injected preparer handles retrieval; these workflows cannot call
        # native pipeline.ask(), legacy generators, or HierarchicalRAG fallback.
        self.workflows = {
            method: AdaptiveWorkflow(
                provider=decision,
                reasoning_provider=fast,
                deep_reasoning_provider=deep,
                retriever=_UnreachableRetriever(),
                sources=bridge.sources,
                evidence_preparer=preparer,
                hybrid_context_bytes=context_bytes,
                server_owned_document_coverage=adaptive.answer_contract_profile[0],
                source_bound_clarification_release=adaptive.source_bound_clarification_release,
                sources_first_presentation=adaptive.sources_first_presentation,
                question_bound_answerability=adaptive.question_bound_answerability,
                source_reference_clarification=adaptive.source_reference_clarification,
                typed_clarification=adaptive.typed_clarification,
                rule_bound_review=adaptive.answer_contract_profile[1],
                server_owned_rule_witnesses=adaptive.answer_contract_profile[2],
                isolated_rule_review=adaptive.isolated_rule_review,
                source_first_rule_review=adaptive.source_first_rule_review,
                premise_bound_rule_review=adaptive.premise_bound_rule_review,
                frozen_requirement_review=adaptive.frozen_requirement_review,
                answer_workflow_profile=adaptive.answer_workflow_profile,
            )
            for method, preparer in self.preparers.items()
        }


class _UnreachableRetriever:
    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        raise RuntimeError("Native context must use its explicit evidence preparer")


async def run_common_case(
    suite: CommonWorkflowSuite,
    *,
    method: str,
    question: str,
    context: QuestionContext,
    request_id: str,
    forced_retrieval_route: Route | None = None,
) -> dict[str, Any]:
    """Run without gold/reference/judge; save PRE and POST as distinct stages."""
    if method not in suite.methods:
        raise ValueError("Unknown comparison method")
    if forced_retrieval_route is not None and (
        method != "ADAPTIVE" or forced_retrieval_route is Route.GENERAL_LLM
    ):
        raise ValueError("Only Adaptive can receive a grounded branch intervention")
    if method == "ADAPTIVE":
        workflow, forced = suite.adaptive, forced_retrieval_route
    else:
        workflow, forced = suite.workflows[method], Route.HYBRID_RAG
        preparer = suite.preparers[method]
        preparer.raw_hits, preparer.selected_hits = (), ()
    raw_selected: tuple[Evidence, ...] = ()

    def present(evidence: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
        nonlocal raw_selected
        raw_selected = evidence
        return suite.presentation(evidence)

    run = await workflow.run(
        question,
        context,
        request_id=request_id,
        retrieval_route=forced,
        reasoning_mode=ReasoningMode.DEEP,
        evidence_presentation=present,
    )
    snapshots = run.context_snapshots
    final = snapshots[-1].evidence if snapshots else run.audit.final_evidence if run.audit else ()
    initial = (
        run.audit.initial_draft
        if run.audit
        else next(
            (item.input_draft for item in snapshots if item.stage == "verification"),
            None,
        )
    )
    if method == "ADAPTIVE":
        raw, units = [], visible_context(final, suite.bridge.sources)
        raw_units = visible_context(raw_selected, suite.bridge.sources)
        identity = "ADAPTIVE_ROUTER"
    else:
        preparer = suite.preparers[method]
        raw = [asdict(hit) for hit in preparer.raw_hits]
        raw_units = suite.bridge.metric_units(preparer.selected_hits)
        # Match whole presented units in order; split chunks keep their native IDs.
        shown = suite.presentation(raw_selected)
        if final and final != shown:
            raise ValueError("Final context differs from shared presentation")
        selected_hits = []
        cursor = 0
        for hit, item in zip(preparer.selected_hits, raw_selected, strict=True):
            if cursor < len(final) and suite.presentation.present(item) == final[cursor]:
                selected_hits.append(hit)
                cursor += 1
        if cursor != len(final):
            raise ValueError("Presented native context cannot be mapped to native parts")
        units = suite.bridge.metric_units(selected_hits, texts=[item.text for item in final])
        identity = suite.native.identities[method]
    return {
        "method": method,
        "methodIdentity": identity,
        "condition": "COMMON_WORKFLOW",
        "commonGenerationRole": "DEEP_NON_THINKING",
        "evidencePresentation": PRESENTATION_POLICY,
        "presentationReceipt": {
            "policySha256": PRESENTATION_SHA256,
            "contextByteCap": suite.presentation.context_bytes,
            "rawSelectedBytes": sum(len(item.text.encode("utf-8")) for item in raw_selected),
            "finalTextBytes": sum(len(item.text.encode("utf-8")) for item in final),
            "rawSelectedUnitCount": len(raw_selected),
            "finalUnitCount": len(final),
        },
        "rawSelectedContext": [
            item.model_dump(mode="json", by_alias=True) for item in raw_selected
        ],
        "rawMetricContext": [unit.model_dump(mode="json", by_alias=True) for unit in raw_units],
        "rawBaselineContext": raw,
        "rawBaselineContextCondition": "NATIVE_RETRIEVER_CONTEXT_NOT_LEGACY_ANSWER",
        "finalContext": [item.model_dump(mode="json", by_alias=True) for item in final],
        "metricContext": [unit.model_dump(mode="json", by_alias=True) for unit in units],
        "preVerifier": {
            "stage": "PRE_VERIFIER",
            "draft": initial.model_dump(mode="json", by_alias=True) if initial else None,
            "judgeStatus": "NOT_SCORED",
            "context": [
                item.model_dump(mode="json", by_alias=True)
                for item in (snapshots[0].evidence if snapshots else ())
            ],
        },
        "postVerifier": {
            "stage": "POST_VERIFIER",
            "response": run.response.model_dump(mode="json", by_alias=True),
            "judgeStatus": "NOT_SCORED",
        },
        "contextSnapshots": [item.model_dump(mode="json", by_alias=True) for item in snapshots],
        "verificationAudit": {
            "firstResult": run.audit.first_result.model_dump(mode="json", by_alias=True),
            "finalResult": run.audit.final_result.model_dump(mode="json", by_alias=True)
            if run.audit.final_result
            else None,
            "repairedDraft": run.audit.repaired_draft.model_dump(mode="json", by_alias=True)
            if run.audit.repaired_draft
            else None,
        }
        if run.audit
        else None,
    }
