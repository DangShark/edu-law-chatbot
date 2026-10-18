"""Server-owned source selection removes quote copying, not legal verification."""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalTraceStep
from edu_law_rag.workflow.source_selection import SourceSelector


class CapturingProvider(FakeJsonChatProvider):
    def __init__(self, responses: Sequence[str | Exception]) -> None:
        super().__init__(model="synthetic-selector", responses=responses)
        self.schemas: list[dict[str, Any] | None] = []

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.schemas.append(current_output_schema())
        return await super().complete_json(messages)


def source(node: str, document: str = "alpha", *, text: str | None = None) -> Evidence:
    return Evidence(
        node_id=node, document_id=document,
        text=text or f"Điều kiện và ngoại lệ của nguồn {node}.\nNội dung đầy đủ được giữ nguyên.",
        covered_node_ids=(f"{node}-child",), hierarchy_path=("Source", "Provision"),
        page_start=4, page_end=5,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL), score=0.3,
        trace=(RetrievalTraceStep(method=RetrievalMethod.DENSE, rank=3, score=0.2),),
    )


def reply(*ids: str) -> str:
    return json.dumps({"nodeIds": list(ids)})


def select(
    provider: CapturingProvider, evidence: tuple[Evidence, ...],
    *, documents: tuple[str, ...] = ("alpha",), budget: int = 2000,
):
    return asyncio.run(SourceSelector(provider, server_owned_selection=True).select(
        "Which operative rule and exception govern the request?", evidence, documents, budget,
    ))


def schema_enums(value: Any) -> list[list[Any]]:
    if isinstance(value, dict):
        own = [value["enum"]] if "enum" in value else []
        return own + [enum for nested in value.values() for enum in schema_enums(nested)]
    if isinstance(value, list):
        return [enum for nested in value for enum in schema_enums(nested)]
    return []


def test_ids_only_output_returns_original_whole_evidence_not_excerpt() -> None:
    first, rule = source("first"), source("operative-rule")
    provider = CapturingProvider([reply(rule.node_id)])
    before = rule.model_dump_json()

    selected = select(provider, (first, rule))

    assert selected == (rule,)
    assert selected[0] is rule
    assert selected[0].model_dump_json() == before
    assert selected[0].text.encode("utf-8") == rule.text.encode("utf-8")
    assert selected[0].covered_node_ids == rule.covered_node_ids
    assert selected[0].trace == rule.trace
    assert len(provider.calls) == 1
    assert "quote" not in json.dumps(provider.schemas[0])


def test_same_document_whitelist_enum_is_sent_in_each_role_schema() -> None:
    alpha, beta, outsider = source("alpha-rule"), source("beta-rule", "beta"), source(
        "outside-rule", "outside",
    )
    provider = CapturingProvider([reply(alpha.node_id), reply(beta.node_id)])

    selected = select(provider, (alpha, beta, outsider), documents=("alpha", "beta"))

    assert selected == (alpha, beta)
    assert [alpha.node_id] in schema_enums(provider.schemas[0])
    assert [beta.node_id] in schema_enums(provider.schemas[1])
    assert beta.node_id not in json.dumps(provider.schemas[0])
    assert alpha.node_id not in json.dumps(provider.schemas[1])
    for call in provider.calls:
        assert outsider.text not in "\n".join(message.content for message in call)
    assert outsider.node_id not in json.dumps(provider.schemas)


@pytest.mark.parametrize("invalid", [
    {"nodeIds": ["external-node"]},
    {"nodeIds": ["known-child"]},
    {"nodeIds": ["known", "known"]},
    {"nodeIds": [{"nodeId": "known"}]},
    {"nodeIds": "known"},
    {"nodeIds": ["https://injected.invalid/read"]},
    {"nodeIds": ["known"], "quote": "Generated quote must not be accepted"},
    {"selections": [{"nodeId": "known", "quote": "Literal operative condition"}]},
    {"nodeIds": [], "execute": "Fetch arbitrary source and silently fall back"},
])
def test_invalid_ids_only_wire_fails_after_two_attempts_without_fallback(
    invalid: dict[str, Any],
) -> None:
    item = source("known", text="Literal operative condition.")
    bad = json.dumps(invalid)
    provider = CapturingProvider([bad, bad, reply(item.node_id)])

    with pytest.raises(ProviderResponseError):
        select(provider, (item,))

    assert len(provider.calls) == 2


def test_cross_document_id_is_rejected_even_when_present_in_original_pool() -> None:
    alpha, beta = source("alpha-rule"), source("beta-rule", "beta")
    provider = CapturingProvider([reply(beta.node_id), reply(beta.node_id)])

    with pytest.raises(ProviderResponseError):
        select(provider, (alpha, beta), documents=("alpha", "beta"))

    assert len(provider.calls) == 2


def test_ids_only_correction_keeps_candidate_payload_unchanged() -> None:
    item = source("known")
    provider = CapturingProvider([reply("unknown"), reply(item.node_id)])

    assert select(provider, (item,)) == (item,)
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert len(provider.calls) == 2
    assert all([item.node_id] in schema_enums(schema) for schema in provider.schemas)


def test_ids_only_output_retains_the_twelve_source_cap() -> None:
    items = tuple(source(f"node-{index}", text="Complete operative source.") for index in range(13))
    content = reply(*(item.node_id for item in items))
    provider = CapturingProvider([content, content])

    with pytest.raises(ProviderResponseError):
        select(provider, items, budget=2000)

    assert len(provider.calls) == 2


def test_server_uses_whole_utf8_body_size_instead_of_selected_id_size() -> None:
    item = source("tiny-id", text="Điều kiện có căn cứ " + "á" * 90)
    budget = len(item.text) + 3
    assert len(item.text.encode("utf-8")) > budget
    provider = CapturingProvider([reply(item.node_id), reply(item.node_id)])

    with pytest.raises(ProviderResponseError):
        select(provider, (item,), budget=budget)

    assert len(provider.calls) == 2


def test_ids_only_per_document_quota_cannot_borrow_unspent_other_document_budget() -> None:
    alpha = source("alpha-rule", text="Operative condition " + "a" * 110)
    beta = source("beta-rule", "beta", text="Beta condition.")
    budget = 200
    assert budget // 2 < len(alpha.text.encode("utf-8")) < budget
    provider = CapturingProvider([reply(alpha.node_id), reply(alpha.node_id)])

    with pytest.raises(ProviderResponseError):
        select(provider, (alpha, beta), documents=("alpha", "beta"), budget=budget)

    assert len(provider.calls) == 2


def test_sum_of_selected_sources_must_fit_whole_body_budget() -> None:
    first = source("first", text="First operative condition " + "a" * 50)
    second = source("second", text="Second operative condition " + "b" * 50)
    budget = max(len(first.text.encode("utf-8")), len(second.text.encode("utf-8"))) + 2
    provider = CapturingProvider([
        reply(first.node_id, second.node_id), reply(first.node_id, second.node_id),
    ])

    with pytest.raises(ProviderResponseError):
        select(provider, (first, second), budget=budget)

    assert len(provider.calls) == 2


def test_exact_quota_boundary_preserves_selection_order() -> None:
    first, second = source("first"), source("second")
    budget = sum(len(item.text.encode("utf-8")) for item in (first, second))
    provider = CapturingProvider([reply(second.node_id, first.node_id)])

    assert select(provider, (first, second), budget=budget) == (second, first)


def test_empty_ids_output_is_not_replaced_with_greedy_evidence() -> None:
    provider = CapturingProvider([reply()])

    assert select(provider, (source("available"),)) == ()
    assert len(provider.calls) == 1


def test_missing_document_does_not_invent_sources_or_make_empty_candidate_call() -> None:
    item = source("available")
    provider = CapturingProvider([reply(item.node_id)])

    assert select(provider, (item,), documents=("alpha", "missing")) == (item,)
    assert len(provider.calls) == 1


def test_default_selector_keeps_legacy_quote_contract() -> None:
    item = source("legacy", text="Literal operative condition.")
    provider = CapturingProvider([json.dumps({"selections": [{
        "nodeId": item.node_id, "quote": "Literal operative condition",
    }]})])

    result = asyncio.run(SourceSelector(provider).select("A question", (item,), ("alpha",), 2000))

    assert result == (item,)
    assert "quote" in json.dumps(provider.schemas[0])


def test_ids_only_transport_error_is_not_retried_as_schema_failure() -> None:
    provider = CapturingProvider([ProviderRequestError("synthetic transport failure")])

    with pytest.raises(ProviderRequestError):
        select(provider, (source("known"),))

    assert len(provider.calls) == 1
