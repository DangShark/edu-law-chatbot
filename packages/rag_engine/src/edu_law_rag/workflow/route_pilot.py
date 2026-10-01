from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from pydantic import Field

from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteReason
from edu_law_rag.workflow.routing import RoutingAgent


class _DevelopmentRouteCase(ContractModel):
    case_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    expected_route: Route | None
    split: str
    review_status: str


class RoutePilotCase(ContractModel):
    case_id: str
    expected_route: Route
    predicted_route: Route
    confidence: float
    reason: RouteReason
    normalized_context: QuestionContext
    correct: bool


class RoutePilotReport(ContractModel):
    dataset_sha256: str
    model: str
    case_count: int
    skipped_count: int
    correct_count: int
    confusion: dict[str, dict[str, int]]
    cases: tuple[RoutePilotCase, ...]


def _load_cases(
    data: bytes, manifest: Mapping[str, object]
) -> tuple[str, tuple[_DevelopmentRouteCase, ...]]:
    digest = hashlib.sha256(data).hexdigest()
    if manifest.get("dataSha256") != digest:
        raise ValueError("development dataset hash does not match manifest")
    if manifest.get("split") != "DEVELOPMENT" or manifest.get("reviewStatus") != "REVIEWED":
        raise ValueError("route pilot requires a reviewed development dataset")
    lines = data.decode("utf-8").splitlines()
    if not 1 <= len(lines) <= 100 or manifest.get("caseCount") != len(lines):
        raise ValueError("route pilot dataset count is invalid")
    cases: list[_DevelopmentRouteCase] = []
    seen: set[str] = set()
    for line in lines:
        raw = json.loads(line)
        if not isinstance(raw, dict):
            raise ValueError("development case must be a JSON object")
        case = _DevelopmentRouteCase.model_validate(
            {
                key: raw.get(key)
                for key in ("caseId", "question", "expectedRoute", "split", "reviewStatus")
            }
        )
        if case.split != "DEVELOPMENT" or case.review_status != "REVIEWED":
            raise ValueError("route pilot cases must be reviewed development cases")
        if case.case_id in seen:
            raise ValueError("route pilot case IDs must be unique")
        seen.add(case.case_id)
        cases.append(case)
    return digest, tuple(cases)


async def run_route_pilot(
    data: bytes,
    manifest: Mapping[str, object],
    provider: AsyncJsonChatProvider,
    *,
    max_calls: int = 18,
) -> RoutePilotReport:
    """Evaluate route only; expected labels never enter the model prompt."""
    digest, cases = _load_cases(data, manifest)
    if max_calls < 1 or sum(case.expected_route is not None for case in cases) > max_calls:
        raise ValueError("route pilot exceeds the configured call ceiling")
    router = RoutingAgent(provider)
    predictions: list[RoutePilotCase] = []
    confusion = {expected.value: {predicted.value: 0 for predicted in Route} for expected in Route}
    for case in cases:
        if case.expected_route is None:
            continue
        decision = await router.route(case.question, QuestionContext())
        confusion[case.expected_route.value][decision.route.value] += 1
        predictions.append(
            RoutePilotCase(
                case_id=case.case_id,
                expected_route=case.expected_route,
                predicted_route=decision.route,
                confidence=decision.confidence,
                reason=decision.reason,
                normalized_context=decision.normalized_context,
                correct=decision.route is case.expected_route,
            )
        )
    return RoutePilotReport(
        dataset_sha256=digest,
        model=provider.model,
        case_count=len(predictions),
        skipped_count=len(cases) - len(predictions),
        correct_count=sum(case.correct for case in predictions),
        confusion=confusion,
        cases=tuple(predictions),
    )


__all__ = ["RoutePilotCase", "RoutePilotReport", "run_route_pilot"]
