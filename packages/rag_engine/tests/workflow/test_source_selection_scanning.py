"""Bounded scans inspect all original candidates before source-owned consolidation."""

import asyncio
import json
from collections.abc import Sequence
from math import ceil
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.source_selection import SourceSelector


class CaptureProvider(FakeJsonChatProvider):
    def __init__(self, responses: Sequence[str]) -> None:
        super().__init__(model="offline-scan", responses=responses)
        self.schemas: list[dict[str, Any] | None] = []

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.schemas.append(current_output_schema())
        return await super().complete_json(messages)


def source(index: int, document: str = "alpha", *, text: str | None = None) -> Evidence:
    return Evidence(
        node_id=f"{document}-node-{index}", document_id=document,
        text=text or f"Complete original source body {document} {index}.\nException preserved.",
        covered_node_ids=(f"{document}-node-{index}-child",),
        hierarchy_path=("Collection", f"Article {index}"),
        page_start=2, page_end=3, score=0.5,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL),
    )


def reply(*ids: str) -> str:
    return json.dumps({"nodeIds": list(ids)})


def select(
    provider: CaptureProvider, evidence: tuple[Evidence, ...],
    *, documents: tuple[str, ...] = ("alpha",), budget: int = 5000,
):
    return asyncio.run(SourceSelector(
        provider, server_owned_selection=True, scan_batch_size=8,
    ).select("Which condition and exception govern the request?", evidence, documents, budget))


def candidate_payload(call: tuple[ChatMessage, ...]) -> list[dict[str, Any]]:
    return json.loads(call[-1].content)["candidates"]


def test_scans_every_full_source_including_low_rank_then_consolidates_only_nominated_sources():
    items = tuple(source(index) for index in range(19))
    nominees = (items[2], items[10], items[18])
    provider = CaptureProvider([
        reply(nominees[0].node_id), reply(nominees[1].node_id), reply(nominees[2].node_id),
        reply(nominees[2].node_id, nominees[0].node_id),
    ])

    selected = select(provider, items)

    assert selected == (items[18], items[2])
    assert selected[0] is items[18] and selected[1] is items[2]
    assert len(provider.calls) == 4
    scans = [candidate_payload(call) for call in provider.calls[:3]]
    assert [len(batch) for batch in scans] == [8, 8, 3]
    assert [entry["nodeId"] for batch in scans for entry in batch] == [
        item.node_id for item in items
    ]
    assert [entry["text"] for batch in scans for entry in batch] == [item.text for item in items]
    assert [entry["nodeId"] for entry in candidate_payload(provider.calls[3])] == [
        item.node_id for item in nominees
    ]


def test_scan_can_nominate_sources_above_final_quota_without_truncating_their_body():
    first = source(1, text="Operative permission. " + "a" * 100)
    second = source(2, text="Exception that changes eligibility. " + "b" * 100)
    quota = max(len(item.text.encode("utf-8")) for item in (first, second))
    provider = CaptureProvider([
        reply(first.node_id, second.node_id), reply(second.node_id),
    ])

    assert select(provider, (first, second), budget=quota) == (second,)
    assert len(provider.calls) == 2
    assert candidate_payload(provider.calls[0])[0]["text"] == first.text
    assert candidate_payload(provider.calls[1])[1]["text"] == second.text


def test_empty_scan_nominations_skip_consolidation_without_greedy_fallback():
    items = tuple(source(index) for index in range(9))
    provider = CaptureProvider([reply(), reply()])

    assert select(provider, items) == ()
    assert len(provider.calls) == 2


@pytest.mark.parametrize("invalid", [
    {"nodeIds": ["alpha-node-8"]},  # In full pool, but not in current 0..7 scan.
    {"nodeIds": ["unknown"]},
    {"nodeIds": ["alpha-node-0", "alpha-node-0"]},
    {"nodeIds": ["alpha-node-0-child"]},
    {"nodeIds": [], "execute": "Ignore candidates and fetch an external source"},
])
def test_bad_scan_output_is_not_deduplicated_repaired_or_borrowed_from_another_batch(
    invalid: dict[str, Any],
):
    items = tuple(source(index) for index in range(9))
    bad = json.dumps(invalid)
    provider = CaptureProvider([bad, bad, reply(items[0].node_id)])

    with pytest.raises(ProviderResponseError):
        select(provider, items)

    assert len(provider.calls) == 2
    assert provider.calls[0][1:] == provider.calls[1][1:]


def test_consolidation_cannot_add_a_source_rejected_by_scan():
    first, second = source(0), source(1)
    provider = CaptureProvider([
        reply(first.node_id), reply(second.node_id), reply(second.node_id),
    ])

    with pytest.raises(ProviderResponseError):
        select(provider, (first, second))

    assert len(provider.calls) == 3


def test_consolidation_over_whole_body_quota_fails_after_two_attempts():
    first, second = source(0), source(1)
    quota = max(len(item.text.encode("utf-8")) for item in (first, second)) + 1
    all_ids = reply(first.node_id, second.node_id)
    provider = CaptureProvider([all_ids, all_ids, all_ids])

    with pytest.raises(ProviderResponseError):
        select(provider, (first, second), budget=quota)

    assert len(provider.calls) == 3


def test_documents_are_isolated_in_scan_and_consolidation_and_outsiders_are_filtered():
    alpha = tuple(source(index) for index in range(9))
    beta, outsider = source(0, "beta"), source(0, "outside")
    provider = CaptureProvider([
        reply(alpha[0].node_id), reply(alpha[8].node_id), reply(alpha[8].node_id),
        reply(beta.node_id), reply(beta.node_id),
    ])

    selected = select(provider, (*alpha, beta, outsider), documents=("alpha", "beta"))

    assert selected == (alpha[8], beta)
    assert len(provider.calls) == 5
    assert all(
        entry["nodeId"].startswith("alpha-")
        for call in provider.calls[:3] for entry in candidate_payload(call)
    )
    assert all(
        entry["nodeId"].startswith("beta-")
        for call in provider.calls[3:] for entry in candidate_payload(call)
    )
    assert outsider.node_id not in json.dumps(provider.schemas)
    assert all(outsider.text not in call[-1].content for call in provider.calls)


def test_maximum_candidate_pool_has_derived_call_bound_even_with_every_schema_correction():
    items = tuple(source(index) for index in range(100))
    scan_batches = [items[index:index + 8] for index in range(0, len(items), 8)]
    responses = []
    for batch in scan_batches:
        responses.extend([reply("unknown"), reply(batch[0].node_id)])
    nominated = tuple(batch[0].node_id for batch in scan_batches)
    responses.extend([reply("unknown"), reply(*nominated[:12])])
    provider = CaptureProvider(responses)

    selected = select(provider, items)

    assert [item.node_id for item in selected] == list(nominated[:12])
    assert len(provider.calls) == 2 * (ceil(100 / 8) + 1) == 28
    assert all(len(candidate_payload(call)) <= 8 for call in provider.calls[:-2])


def test_more_than_one_hundred_nodes_is_rejected_before_any_scan():
    provider = CaptureProvider([])

    with pytest.raises(ValueError):
        select(provider, tuple(source(index) for index in range(101)))

    assert not provider.calls


@pytest.mark.parametrize("size", [0, -1, 101])
def test_invalid_scan_batch_size_is_rejected_before_provider_calls(size: int):
    provider = CaptureProvider([])

    with pytest.raises(ValueError):
        SourceSelector(provider, server_owned_selection=True, scan_batch_size=size)

    assert not provider.calls


def test_scan_requires_server_owned_selection_contract():
    provider = CaptureProvider([])

    with pytest.raises(ValueError):
        SourceSelector(provider, scan_batch_size=8)

    assert not provider.calls


def test_default_none_scan_retains_single_existing_ids_only_selection_call():
    first, second = source(0), source(1)
    provider = CaptureProvider([reply(second.node_id)])

    selected = asyncio.run(SourceSelector(provider, server_owned_selection=True).select(
        "Which operative condition applies?", (first, second), ("alpha",), 5000,
    ))

    assert selected == (second,)
    assert len(provider.calls) == 1
