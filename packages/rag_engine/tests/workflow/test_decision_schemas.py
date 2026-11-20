"""Bound role output contracts and auditable router fallback classifications."""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner
from edu_law_rag.workflow.clarification import ClarificationAgent
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteReason
from edu_law_rag.workflow.routing import RoutingAgent


class SchemaProvider(FakeJsonChatProvider):
    def __init__(self, responses: Sequence[str | Exception]) -> None:
        super().__init__(model="schema-test", responses=responses)
        self.schemas: list[dict[str, Any] | None] = []

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.schemas.append(current_output_schema())
        return await super().complete_json(messages)


def _route_payload(**changes: Any) -> str:
    return json.dumps(
        {"route": "HYBRID_RAG", "confidence": 0.9, "reason": "DIRECT_PROVISION", **changes}
    )


def _assert_role_schema(
    schema: dict[str, Any] | None, *, properties: set[str], required: set[str]
) -> dict[str, Any]:
    assert schema is not None, "The role schema must be active during provider.complete_json"
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == properties
    assert required <= set(schema["required"])
    return schema


def test_router_supplies_only_its_three_decision_fields_to_provider() -> None:
    provider = SchemaProvider((_route_payload(),))

    result = asyncio.run(RoutingAgent(provider).route("Tra cứu thang điểm.", QuestionContext()))

    assert result.route is Route.HYBRID_RAG
    assert len(provider.schemas) == 1
    _assert_role_schema(
        provider.schemas[0],
        properties={"route", "confidence", "reason"},
        required={"route", "confidence", "reason"},
    )
    assert current_output_schema() is None


def test_planner_supplies_its_complete_schema_on_initial_and_repair_calls() -> None:
    provider = SchemaProvider(
        ("not-json", '{"category":"SINGLE_HOP","subqueries":["query"],"entities":[]}')
    )

    result = asyncio.run(QueryPlanner(provider).plan("Tra cứu thang điểm."))

    assert result.category == "SINGLE_HOP"
    assert len(provider.schemas) == 2
    for schema in provider.schemas:
        _assert_role_schema(
            schema,
            properties={"category", "subqueries", "entities"},
            required={"category", "subqueries", "entities"},
        )
    assert current_output_schema() is None


def test_personal_applicability_clarification_supplies_decision_schema() -> None:
    provider = SchemaProvider(
        ('{"required":false,"missingSlots":[],"question":null,"normalizedContext":{}}',)
    )

    result = asyncio.run(
        ClarificationAgent(provider).evaluate(
            "Tôi có đủ điều kiện chuyển chương trình không?", QuestionContext()
        )
    )

    assert result.required is False
    assert len(provider.schemas) == 1, "Personal applicability must exercise the LLM gate"
    _assert_role_schema(
        provider.schemas[0],
        properties={"required", "missingSlots", "question", "normalizedContext"},
        required={"required", "missingSlots"},
    )
    assert current_output_schema() is None


@pytest.mark.parametrize(
    "response, cause",
    (
        ("{broken-json", "INVALID_JSON"),
        ('{"route":"HYBRID_RAG","confidence":0.9}', "INVALID_SCHEMA"),
        (_route_payload(route="INVENTED_ROUTE"), "INVALID_SCHEMA"),
        (_route_payload(confidence=0.4), "LOW_CONFIDENCE"),
        (_route_payload(reason="OUTSIDE_DOMAIN"), "ROUTE_REASON_CONFLICT"),
        (
            _route_payload(route="GENERAL_LLM", reason="OUTSIDE_DOMAIN"),
            "ROUTE_REASON_CONFLICT",
        ),
        (
            ProviderResponseError(
                "Malformed JSON envelope", code=ProviderResponseCode.INVALID_JSON
            ),
            "INVALID_JSON",
        ),
    ),
)
def test_router_records_specific_fallback_cause(response: str | Exception, cause: str) -> None:
    provider = SchemaProvider((response,))

    result = asyncio.run(RoutingAgent(provider).route("Tra cứu thang điểm.", QuestionContext()))

    assert result.route is Route.HIERARCHICAL_RAG
    assert result.reason is RouteReason.LOW_CONFIDENCE_FALLBACK
    assert result.fallback_cause == cause
    assert result.model_dump(mode="json", by_alias=True)["fallbackCause"] == cause
    assert current_output_schema() is None


def test_valid_route_has_no_fallback_cause() -> None:
    provider = SchemaProvider((_route_payload(),))

    result = asyncio.run(RoutingAgent(provider).route("Tra cứu thang điểm.", QuestionContext()))

    assert result.fallback_cause is None
