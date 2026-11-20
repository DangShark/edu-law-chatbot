"""T164 P4 (ADR-0116): enumerations by a rule property, 0 LLM."""

from __future__ import annotations

import asyncio
import json

import pytest
from bookindex_fixture import NEW, OLD, nid
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.hierarchical_rag.attribute_selection import AttributeSelector
from edu_law_rag.retrieval.hierarchical_rag.concept_selection import SelectionStatus
from edu_law_rag.retrieval.hierarchical_rag.graph_anchors import spoken_numerals
from edu_law_rag.retrieval.hierarchical_rag.rule_facets import HOLDS, RuleFacet
from edu_law_rag.retrieval.rule_graph.contracts import RuleException
from test_graph_anchors import operators

PLAN = {"subqueries": ["ai quyết định trường hợp đặc biệt"]}


def select(*responses: str) -> tuple[list[str], bool, SelectionStatus]:
    selector = AttributeSelector(FakeJsonChatProvider(model="qwen", responses=responses))
    return asyncio.run(selector.select("Ai quyết định các trường hợp đặc biệt?", PLAN))


def test_the_selector_returns_offered_facets_and_the_topic_scope() -> None:
    chosen = json.dumps({"facets": ["AUTHORITY", "EXCEPTION"], "topicOnly": False})
    assert select(chosen) == (["AUTHORITY", "EXCEPTION"], False, SelectionStatus.CHOSEN)
    assert select(json.dumps({"facets": [], "topicOnly": True}))[0] == []


def test_an_invalid_output_leaves_the_facets_empty() -> None:
    bad = json.dumps({"facets": ["WHO"], "topicOnly": True})
    assert select(bad, bad, bad) == ([], True, SelectionStatus.FALLBACK)


def test_facet_families_list_rules_holding_the_property_in_scope() -> None:
    ops, base = operators()
    allowed = {f for f in base.family_index.families if NEW in f}
    rules = {node: cards for node, cards in ops.index.graph.rules_by_node.items()}
    holder = nid(NEW, "article_11", "clause_1")
    card = rules[holder][0]
    with_authority = card.model_copy(update={"authority": card.subject})
    ops.index.graph.rules_by_node[holder] = (with_authority,)  # type: ignore[index]
    assert HOLDS[RuleFacet.AUTHORITY](with_authority)
    ops._facets, ops._facet_topic_only = [RuleFacet.AUTHORITY], False
    assert ops.facet_families({}, {}, allowed) == [holder]
    assert nid(OLD, "article_11", "clause_1") not in ops.facet_families({}, {}, allowed)
    ops._facet_topic_only = True
    # A topic keeping fewer than MIN_LISTING families is too narrow to enumerate: dropped.
    assert ops.facet_families({"cumulative_gpa": 1.0}, {}, allowed) == [holder]
    assert ops.facet_families({"retake": 1.0}, {}, allowed) == [holder]


def test_a_zero_mark_is_read_as_the_regulation_word() -> None:
    assert spoken_numerals("bị điểm 0 hoặc điểm F") == "bị điểm không hoặc điểm F"
    assert spoken_numerals("điểm 0,5 và 10 tín chỉ, mức 2,0") == "điểm 0,5 và 10 tín chỉ, mức 2,0"


def test_chosen_generic_concepts_leave_no_topic_and_both_facets_rank_first() -> None:
    ops, base = operators()
    allowed = {f for f in base.family_index.families if NEW in f}
    rules = ops.index.graph.rules_by_node
    one, both = nid(NEW, "article_10", "clause_1"), nid(NEW, "article_11", "clause_1")
    card = rules[one][0]
    rules[one] = (card.model_copy(update={"authority": card.subject}),)  # type: ignore[index]
    card = rules[both][0]
    rules[both] = (card.model_copy(update={  # type: ignore[index]
        "authority": card.subject, "exceptions": (RuleException(quote=card.statement),)}),)
    ops._facets = [RuleFacet.AUTHORITY, RuleFacet.EXCEPTION]
    ops._facet_topic_only, ops._chosen = True, ["score"]  # chosen, but nothing specific
    assert ops.facet_families({"retake": 1.0}, {}, allowed) == [both, one]


def test_a_wide_enough_topic_keeps_only_rules_about_it(monkeypatch: pytest.MonkeyPatch) -> None:
    from edu_law_rag.retrieval.hierarchical_rag import graph_anchors as ga

    ops, base = operators()
    allowed = {f for f in base.family_index.families if NEW in f}
    rules = ops.index.graph.rules_by_node
    for node in (nid(NEW, "article_10", "clause_1"), nid(NEW, "article_11", "clause_1")):
        card = rules[node][0]
        rules[node] = (card.model_copy(update={"authority": card.subject}),)  # type: ignore[index]
    ops._facets, ops._facet_topic_only = [RuleFacet.AUTHORITY], True
    monkeypatch.setattr(ga, "MIN_LISTING", 1)
    assert ops.facet_families({"retake": 1.0}, {}, allowed) == [nid(NEW, "article_11", "clause_1")]
    monkeypatch.setattr(ga, "MIN_LISTING", 2)
    assert len(ops.facet_families({"retake": 1.0}, {}, allowed)) == 2
