"""Only scan-nominated whole sources can consume unused global context bytes."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalTraceStep
from edu_law_rag.workflow.source_selection import SourceSelector


def source(node: str, text: str, document: str = "alpha") -> Evidence:
    return Evidence(
        node_id=node, document_id=document, text=text,
        covered_node_ids=(f"{node}-child",),
        hierarchy_path=("Synthetic collection", f"Article {node}"),
        page_start=3, page_end=5,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL), score=0.42,
        trace=(RetrievalTraceStep(method=RetrievalMethod.LEXICAL, rank=4, score=2.5),),
    )


def reply(*items: Evidence) -> str:
    return json.dumps({"nodeIds": [item.node_id for item in items]})


def select(
    provider: FakeJsonChatProvider, evidence: tuple[Evidence, ...],
    *, budget: int, documents: tuple[str, ...] = ("alpha",),
    backfill: bool = True,
) -> tuple[Evidence, ...]:
    return asyncio.run(SourceSelector(
        provider, server_owned_selection=True, scan_batch_size=8,
        preserve_fitting_nominations=True, backfill_nominations=backfill,
    ).select("Which operative condition and exception apply?", evidence, documents, budget))


def test_global_remainder_restores_nominee_dropped_by_per_document_consolidation() -> None:
    condition = source("condition", "a" * 60)
    exception = source("exception", "b" * 60)
    other_doc = source("other-doc", "c" * 20, "beta")
    provider = FakeJsonChatProvider(
        model="offline-backfill",
        responses=[reply(condition, exception), reply(condition), reply(other_doc)],
    )
    before = {item.node_id: item.model_dump_json() for item in (condition, exception, other_doc)}

    selected = select(
        provider, (condition, exception, other_doc), budget=200, documents=("alpha", "beta"),
    )

    assert selected == (condition, other_doc, exception)
    assert all(selected[index] is item for index, item in enumerate(
        (condition, other_doc, exception),
    ))
    assert all(item.model_dump_json() == before[item.node_id] for item in selected)
    assert len(provider.calls) == 3  # Two scans and one consolidation; no backfill call.


def test_single_document_uses_smaller_whole_nominees_without_replacing_selected() -> None:
    chosen = source("chosen", "a" * 60)
    too_large = source("too-large", "b" * 80)
    first_small = source("first-small", "c" * 20)
    second_small = source("second-small", "d" * 20)
    items = (chosen, too_large, first_small, second_small)
    provider = FakeJsonChatProvider(
        model="offline-backfill", responses=[reply(*items), reply(chosen)],
    )

    selected = select(provider, items, budget=100)

    assert selected == (chosen, first_small, second_small)
    assert sum(len(item.text.encode("utf-8")) for item in selected) == 100
    assert len(provider.calls) == 2


@pytest.mark.parametrize("budget, expected", [(25, ("small-first", "small-second")),
                                               (17, ("small-first",))])
def test_smallest_first_admission_and_equal_size_ties_use_nomination_order(
    budget: int, expected: tuple[str, ...],
) -> None:
    chosen = source("chosen", "a" * 10)
    medium = source("medium", "b" * 12)
    small_first = source("small-first", "c" * 7)
    small_second = source("small-second", "d" * 7)
    huge = source("huge", "e" * 50)
    items = (chosen, medium, small_first, small_second, huge)
    provider = FakeJsonChatProvider(
        model="offline-backfill", responses=[reply(*items), reply(chosen)],
    )

    selected = select(provider, items, budget=budget)

    assert tuple(item.node_id for item in selected) == ("chosen", *expected)
    assert selected[0] is chosen
    assert len(provider.calls) == 2


def test_admitted_sources_append_in_nomination_order_not_size_or_original_pool_order() -> None:
    first = source("first-selected", "a" * 3)
    second = source("second-selected", "b" * 3)
    larger = source("larger-nominee", "c" * 10)
    smaller = source("smaller-nominee", "d" * 5)
    huge = source("huge", "e" * 50)
    items = (first, smaller, second, larger, huge)
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(second, larger, first, smaller, huge), reply(second, first),
    ])

    selected = select(provider, items, budget=21)

    assert selected == (second, first, larger, smaller)
    assert len({(item.document_id, item.node_id) for item in selected}) == len(selected)
    assert len(provider.calls) == 2


def test_multibyte_source_cost_uses_utf8_bytes_not_character_length() -> None:
    chosen = source("chosen", "x" * 4)
    multibyte = source("multibyte", "ế" * 3)
    ascii_source = source("ascii", "a" * 6)
    assert len(multibyte.text) < len(ascii_source.text)
    assert len(multibyte.text.encode("utf-8")) > len(ascii_source.text.encode("utf-8"))
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(chosen, multibyte, ascii_source), reply(chosen),
    ])

    selected = select(provider, (chosen, multibyte, ascii_source), budget=10)

    assert selected == (chosen, ascii_source)
    assert sum(len(item.text.encode("utf-8")) for item in selected) == 10
    assert len(provider.calls) == 2


def test_later_scan_nominee_can_fill_remainder_without_rescanning_original_pool() -> None:
    chosen = source("chosen", "a" * 4)
    large_items = tuple(source(f"large-{index}", "b" * 20) for index in range(7))
    late_nominee = source("late-nominee", "c" * 6)
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(chosen, large_items[0]), reply(late_nominee), reply(chosen),
    ])

    selected = select(provider, (chosen, *large_items, late_nominee), budget=10)

    assert selected == (chosen, late_nominee)
    assert selected[1] is late_nominee
    assert len(provider.calls) == 3


def test_unrequested_and_un_nominated_sources_never_enter_backfill() -> None:
    chosen = source("chosen", "a" * 30)
    nominated_large = source("nominated-large", "b" * 40)
    unseen_small = source("unseen-small", "c")
    outsider = source("outside", "d", "outside")
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(chosen, nominated_large), reply(chosen),
    ])

    selected = select(provider, (chosen, nominated_large, unseen_small, outsider), budget=50)

    assert selected == (chosen,)
    assert len(provider.calls) == 2
    assert all(outsider.node_id not in call[-1].content for call in provider.calls)
    consolidation = json.loads(provider.calls[1][-1].content)
    assert unseen_small.node_id not in [item["nodeId"] for item in consolidation["candidates"]]


def test_missing_document_scope_stays_missing_even_with_global_remainder() -> None:
    first = source("first", "a" * 35)
    second = source("second", "b" * 35)
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(first, second), reply(first),
    ])

    selected = select(provider, (first, second), budget=100, documents=("alpha", "missing"))

    assert selected == (first, second)
    assert {item.document_id for item in selected} == {"alpha"}
    assert len(provider.calls) == 2


def test_empty_nominations_have_no_greedy_backfill_or_consolidation() -> None:
    item = source("unrelated", "An unrelated full source body.")
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[reply()])

    assert select(provider, (item,), budget=100) == ()
    assert len(provider.calls) == 1


def test_invalid_consolidation_quota_cannot_be_repaired_by_global_backfill() -> None:
    item = source("oversized", "a" * 75)
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(item), reply(item), reply(item),
    ])

    with pytest.raises(ProviderResponseError):
        select(provider, (item,), budget=100, documents=("alpha", "missing"))

    assert len(provider.calls) == 3


@pytest.mark.parametrize("server_owned, scan_size, preserve", [
    (True, None, True), (True, 8, False), (False, 8, True),
])
def test_backfill_requires_bounded_server_owned_scan_and_fitting_preservation(
    server_owned: bool, scan_size: int | None, preserve: bool,
) -> None:
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[])

    with pytest.raises(ValueError):
        SourceSelector(
            provider, backfill_nominations=True, server_owned_selection=server_owned,
            scan_batch_size=scan_size, preserve_fitting_nominations=preserve,
        )

    assert not provider.calls


def test_default_off_preserves_quota_selection_and_does_not_borrow_unused_bytes() -> None:
    first = source("first", "a" * 60)
    second = source("second", "b" * 60)
    beta = source("beta", "c" * 20, "beta")
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(first, second), reply(first), reply(beta),
    ])

    selected = asyncio.run(SourceSelector(
        provider, server_owned_selection=True, scan_batch_size=8,
        preserve_fitting_nominations=True,
    ).select("Which rule applies?", (first, second, beta), ("alpha", "beta"), 200))

    assert selected == (first, beta)
    assert len(provider.calls) == 3


def test_explicit_off_preserves_legacy_even_when_whole_nominee_would_fit_globally() -> None:
    first = source("first", "a" * 60)
    second = source("second", "b" * 60)
    beta = source("beta", "c" * 20, "beta")
    provider = FakeJsonChatProvider(model="offline-backfill", responses=[
        reply(first, second), reply(first), reply(beta),
    ])

    assert select(
        provider, (first, second, beta), budget=200,
        documents=("alpha", "beta"), backfill=False,
    ) == (first, beta)
    assert len(provider.calls) == 3
