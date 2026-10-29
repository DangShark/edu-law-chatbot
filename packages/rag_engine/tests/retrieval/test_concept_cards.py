"""T163F 1d: concept cards (definitions + alias verification) for the text-free branch, 0 LLM."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from bookindex_fixture import build_graph
from edu_law_rag.retrieval.rule_graph import concept_cards as cc
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller

GRAPH = build_graph()
PROPOSED = {"cumulative_gpa": ("điểm tích lũy", "điểm học kỳ"), "retake": ("thi lại môn",)}


def card(code: str, definition: str, *aliases: tuple[str, bool]) -> dict[str, object]:
    return {"id": code, "definition": definition,
            "aliases": [{"id": a, "keep": keep, "reason": "r"} for a, keep in aliases]}


def answer(*cards: dict[str, object]) -> str:
    return json.dumps({"concepts": list(cards)}, ensure_ascii=False)


GOOD = answer(card("K1", "Điểm trung bình của mọi học phần đã tích lũy.", ("A1", True),
                   ("A2", False)),
              card("K2", "Mức điểm không đạt của một học phần."),
              card("K3", "Việc học lại một học phần chưa đạt.", ("A3", True)))


def test_messages_offer_every_released_alias_with_a_code_and_the_rules() -> None:
    unit = cc.card_units(GRAPH)[0]
    payload = json.loads(cc.card_messages(unit, GRAPH, PROPOSED)[1].content)["concepts"]
    assert [row["id"] for row in payload] == ["K1", "K2", "K3"]
    assert payload[0]["aliases"] == [{"id": "A1", "alias": "điểm tích lũy"},
                                     {"id": "A2", "alias": "điểm học kỳ"}]
    assert payload[0]["rules"] == ["x"] and payload[0]["names"] == ["GPA tích lũy"]


def test_parse_needs_a_definition_and_a_decision_on_every_alias() -> None:
    parse = cc.parse_cards(cc.card_units(GRAPH)[0], PROPOSED)
    found = parse(GOOD)
    assert found["cumulative_gpa"]["aliases"]["điểm học kỳ"]["keep"] is False
    assert found["grade_f"] == {"definition": "Mức điểm không đạt của một học phần.",
                                "aliases": {}}
    short = answer(card("K1", "ngắn", ("A1", True), ("A2", True)), card("K2", "x" * 20),
                   card("K3", "y" * 20, ("A3", True)))
    missing = answer(card("K1", "z" * 20, ("A1", True)), card("K2", "x" * 20),
                     card("K3", "y" * 20, ("A3", True)))
    for bad in ("not json", short, missing, answer(card("K1", "z" * 20))):
        with pytest.raises(OutputRejected):
            parse(bad)


def test_extract_publish_and_load_keep_only_verified_aliases(tmp_path: Path) -> None:
    class Client:
        model = "deepseek-flash"

        def complete_json(self, messages: object) -> str:
            return GOOD

    sink = tmp_path / "cards-raw.jsonl"
    caller = RuleGraphCaller(Client(), CallLedger(tmp_path / "ledger"))
    cc.extract_cards(caller, cc.card_units(GRAPH), GRAPH, PROPOSED, sink, cap=5,
                     progress=lambda _: None)
    release = tmp_path / "concept-cards-test"
    manifest = cc.publish(sink, GRAPH, release, {})
    assert (manifest["concepts"], manifest["aliasesJudged"], manifest["aliasesKept"]) == (3, 3, 2)
    definitions, aliases = cc.load_cards(release, GRAPH)
    assert aliases == {"cumulative_gpa": ("điểm tích lũy",), "retake": ("thi lại môn",)}
    assert definitions["retake"] == "Việc học lại một học phần chưa đạt."
    (release / cc.CARDS).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="differ"):
        cc.load_cards(release, GRAPH)
