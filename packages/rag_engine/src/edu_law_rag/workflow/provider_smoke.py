"""Bounded operational checks of real agents; never a legal quality evaluation."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import asdict
from hashlib import sha256
from typing import Any

from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.telemetry import capture_workflow_telemetry, measure_stage
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import QuestionContext, RouteDecision
from edu_law_rag.workflow.grounded import GroundedDraft, GroundedGenerator, SourceLookup
from edu_law_rag.workflow.routing import RoutingAgent
from edu_law_rag.workflow.verification import CitationVerifier, VerificationResult

MAX_INFERENCE_ATTEMPTS = 10


class _SmokeCheckError(ValueError):
    """Static diagnostic code, not model-controlled text."""


def _digest(value: object) -> str:
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class _CountedProvider:
    def __init__(
        self,
        provider: AsyncJsonChatProvider,
        requests: list[dict[str, Any]],
    ) -> None:
        self._provider = provider
        self._requests = requests

    @property
    def model(self) -> str:
        return self._provider.model

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        if len(self._requests) >= MAX_INFERENCE_ATTEMPTS:
            raise _SmokeCheckError("INFERENCE_ATTEMPT_LIMIT")
        schema = current_output_schema()
        if not schema:
            raise _SmokeCheckError("OUTPUT_SCHEMA_NOT_EXERCISED")
        request: dict[str, Any] = {
            "schemaSha256": _digest(schema),
            "inputSha256": _digest([item.model_dump() for item in messages]),
            "responseSha256": None,
        }
        self._requests.append(request)
        content = await self._provider.complete_json(messages)
        request["responseSha256"] = sha256(content.encode()).hexdigest()
        return content


async def run_role_schema_smoke(
    *,
    decision: AsyncJsonChatProvider,
    planner: AsyncJsonChatProvider,
    generation: AsyncJsonChatProvider,
    sources: SourceLookup,
    evidence: tuple[Evidence, ...],
    question: str,
) -> dict[str, Any]:
    """Exercise production prompts/parsers with bounded correction and safe receipts.

    Caller supplies canonical evidence; no retrieval, judge, pricing estimate or
    quality claim. A verifier FAIL is a parsed verdict, not a broken schema.
    """
    if not evidence or not question.strip():
        raise ValueError("Role smoke requires evidence and a question")
    if len({decision.model, planner.model, generation.model}) != 1:
        raise ValueError("Role smoke providers must use the same model")
    requests: list[dict[str, Any]] = []
    decision = _CountedProvider(decision, requests)
    planner = _CountedProvider(planner, requests)
    generation = _CountedProvider(generation, requests)
    context = QuestionContext(document_id=evidence[0].document_id)
    generator = GroundedGenerator(generation, sources, max_response_attempts=1)
    draft: GroundedDraft | None = None

    async def generate() -> GroundedDraft:
        nonlocal draft
        draft = await generator.generate(question, context, evidence)
        return draft

    async def verify() -> VerificationResult:
        assert draft is not None
        return await CitationVerifier(generation, sources).verify(
            question,
            context,
            evidence,
            draft,
        )

    async def repair() -> GroundedDraft:
        assert draft is not None
        return await generator.generate(
            question,
            context,
            evidence,
            repair_feedback="Kiểm tra lại từng kết luận với căn cứ và trả đủ các ý hỏi.",
            previous_claims=draft.claims,
            previous_sections=draft.sections,
        )

    operations: tuple[tuple[str, Callable[[], Awaitable[object]]], ...] = (
        (
            "clarification",
            lambda: ClarificationAgent(decision).evaluate(
                "Tôi có được xét tốt nghiệp không?",
                QuestionContext(),
            ),
        ),
        ("router", lambda: RoutingAgent(decision).route(question, context)),
        ("planner", lambda: QueryPlanner(planner).plan(question)),
        ("generation", generate),
        ("verification", verify),
        ("repair", repair),
    )
    roles: list[dict[str, Any]] = []
    with capture_workflow_telemetry() as telemetry:
        for role, operation in operations:
            offset = len(requests)
            record: dict[str, Any] = {"role": role, "status": "PASS"}
            with measure_stage(role):
                try:
                    result = await operation()
                    if len(requests) == offset:
                        raise _SmokeCheckError("ROLE_NOT_EXERCISED")
                    if isinstance(result, RouteDecision) and result.fallback_cause is not None:
                        raise _SmokeCheckError("ROUTER_FALLBACK")
                    if isinstance(result, GroundedDraft) and not result.claims:
                        raise _SmokeCheckError("NO_ANSWER_FOR_VERIFIER_SMOKE")
                    if isinstance(result, VerificationResult):
                        if not result.deterministic_pass or result.semantic_pass is None:
                            raise _SmokeCheckError("VERIFIER_SCHEMA_NOT_EXERCISED")
                        record["verificationStatus"] = result.status.value
                except (ProviderRequestError, ProviderResponseError, _SmokeCheckError) as error:
                    record["status"] = "FAILED"
                    if isinstance(error, _SmokeCheckError):
                        record["errorCode"] = str(error)
                    else:
                        record["errorCode"] = provider_failure_code(error)
                        if isinstance(error, ProviderRequestError):
                            record["statusCode"] = error.status_code
                        else:
                            record["responseCode"] = error.code.value
            record["attemptCount"] = len(requests) - offset
            record["elapsedMs"] = telemetry.stage_timings_ms[role]
            roles.append(record)
            if record["status"] == "FAILED":
                break
    return {
        "status": "ROLE_SCHEMA_SMOKE_PASS"
        if len(roles) == len(operations) and all(row["status"] == "PASS" for row in roles)
        else "ROLE_SCHEMA_SMOKE_FAILED",
        "protocol": "workflow-role-schema-smoke-v1",
        "model": decision.model,
        "legalAccuracyMeasured": False,
        "retrievalMeasured": False,
        "estimatedCost": None,
        "costStatus": "UNKNOWN_NO_PINNED_PRICE",
        "maxInferenceAttempts": MAX_INFERENCE_ATTEMPTS,
        "attemptCount": len(requests),
        "roles": roles,
        "requests": requests,
        "providerCalls": [asdict(call) for call in telemetry.provider_calls],
        "totalElapsedMs": telemetry.stage_timings_ms["total"],
        "evidenceSha256": _digest([item.model_dump(mode="json") for item in evidence]),
    }
