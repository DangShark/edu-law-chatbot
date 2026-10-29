"""T163F GT-Link repair of provisions no rule card annotates (ADR-0115), 0 LLM."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from bookindex_fixture import NEW, OLD, build_index, build_linker, nid
from edu_law_rag.retrieval.rule_graph import gt_link_repair as gr
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller

BARE = nid(NEW, "article_10", "clause_2")


def test_gaps_are_unannotated_provisions_and_candidates_come_from_the_article() -> None:
    index = build_index()
    gaps = gr.gaps(index)
    assert BARE in gaps and nid(NEW, "article_12") in gaps
    assert nid(NEW, "article_10", "clause_1") not in gaps
    assert gr.candidates(BARE, index, build_linker(index)) == ["cumulative_gpa"]


def test_an_article_is_linked_to_the_concepts_its_heading_names() -> None:
    index = build_index()
    links = gr.heading_links(index, build_linker(index))
    # "Điều 11. Học lại" names the two-syllable concept; "Điều 10. Điều kiện tốt nghiệp" none.
    assert links[nid(NEW, "article_11")] == ("retake",)
    assert nid(NEW, "article_10") not in links
    gr.apply_repairs(index, links)
    assert nid(NEW, "article_11") in index.concept_nodes["retake"]


def unit_for(node: str) -> gr.RepairUnit:
    return gr.RepairUnit("u", (node,))


def test_parse_keeps_offered_concepts_with_verbatim_quotes() -> None:
    index = build_index()
    parse = gr.parse_repair(unit_for(BARE), index, build_linker(index))
    good = {"provisions": [{"id": "P1", "concepts": [
        {"concept": "C1", "quote": "Trường hợp chưa đạt"}]}]}
    assert parse(json.dumps(good, ensure_ascii=False)) == {
        BARE: [{"conceptId": "cumulative_gpa", "quote": "Trường hợp chưa đạt"}]}
    for bad in ("x", json.dumps({"provisions": [{"id": "P1", "concepts": [
                    {"concept": "C9", "quote": "Trường hợp"}]}]}),
                json.dumps({"provisions": [{"id": "P1", "concepts": [
                    {"concept": "C1", "quote": "không có trong đó"}]}]}, ensure_ascii=False),
                json.dumps({"provisions": []})):
        with pytest.raises(OutputRejected):
            parse(bad)


def test_extract_publish_load_and_apply(tmp_path: Path) -> None:
    index = build_index()
    linker = build_linker(index)
    units = [gr.RepairUnit("u", (BARE,))]

    class Client:
        model = "deepseek-flash"

        def complete_json(self, messages: object) -> str:
            return json.dumps({"provisions": [{"id": "P1", "concepts": [
                {"concept": "C1", "quote": "chưa đạt"}]}]}, ensure_ascii=False)

    sink = tmp_path / "gt-link-raw.jsonl"
    caller = RuleGraphCaller(Client(), CallLedger(tmp_path / "ledger"))
    gr.extract_repairs(caller, units, index, linker, sink, cap=3, progress=lambda _: None)
    release = tmp_path / "gt-link-repair-test"
    manifest = gr.publish(sink, index, release, {})
    assert manifest["provisionsLinked"] == 1 and manifest["links"] == 1
    repairs = gr.load_repairs(release, index)
    assert repairs == {BARE: ("cumulative_gpa",)}
    gr.apply_repairs(index, repairs)
    assert BARE in index.concept_nodes["cumulative_gpa"] and BARE not in gr.gaps(index)
    assert nid(OLD, "article_10", "clause_1") in index.concept_nodes["cumulative_gpa"]
    (release / gr.LINKS).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="differ"):
        gr.load_repairs(release, build_index())
