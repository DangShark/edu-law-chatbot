from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import rules as r
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller
from edu_law_rag.retrieval.rule_graph.contracts import Concept, ConceptVocabulary
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.rule_graph.validation import validate_rule

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
VOCABULARY = ConceptVocabulary(concepts=(
    Concept(concept_id="cumulative_gpa", label="điểm trung bình chung tích lũy",
            category="METRIC"),
    Concept(concept_id="student", label="sinh viên", category="ACTOR", stop=True),
))
NEEDLE = "không dưới 2,00"


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


@pytest.fixture(scope="module")
def unit(tree: TreeIndex) -> r.FamilyUnit:
    units = r.family_units(tree, VOCABULARY)
    return next(u for u in units if any(NEEDLE in tree.text(n) for _, n in u.labels))


def item(unit: r.FamilyUnit, tree: TreeIndex, **override: object) -> dict[str, object]:
    label, node_id = next((lab, n) for lab, n in unit.labels if NEEDLE in tree.text(n))
    base: dict[str, object] = {
        "node": label, "ruleType": "THRESHOLD", "statement": NEEDLE, "about": [],
        "thresholds": [{"quantity": "cumulative_gpa", "comparator": "GTE", "value": 2.0,
                        "valueMax": None, "unit": "POINT_4", "quote": NEEDLE}],
    }
    return {**base, **override}


def test_units_cover_nonempty_families_with_present_concepts(tree: TreeIndex,
                                                             unit: r.FamilyUnit) -> None:
    units = r.family_units(tree, VOCABULARY)
    assert 700 <= len(units) <= len(tree.families)
    assert "student" in unit.concept_ids or "cumulative_gpa" in unit.concept_ids
    prompt = r.rule_messages(unit, tree, VOCABULARY)[1].content
    assert "[N1]" in prompt and "<doan>" in prompt


def test_verbatim_rule_becomes_a_valid_card_with_computed_offsets(tree: TreeIndex,
                                                                  unit: r.FamilyUnit) -> None:
    parse = r.parse_rules(unit, tree, VOCABULARY)
    kept = parse(json.dumps({"rules": [item(unit, tree)]}))
    assert len(kept) == 1
    caller_provenance = r.Provenance(model="deepseek-flash", prompt_sha256="a" * 64,
                                     response_sha256="b" * 64, ledger_id="rules:000001")
    card = r.cards(kept, unit, tree, caller_provenance)[0]
    assert card.statement.text == NEEDLE
    assert tree.text(card.statement.node_id)[card.statement.start:card.statement.end] == NEEDLE
    assert validate_rule(card, tree, VOCABULARY) == []


def test_paraphrased_or_wrong_value_rules_are_rejected(tree: TreeIndex,
                                                       unit: r.FamilyUnit) -> None:
    parse = r.parse_rules(unit, tree, VOCABULARY)
    paraphrase = item(unit, tree, statement="GPA phải từ 2 trở lên")
    wrong_value = item(unit, tree, thresholds=[{
        "quantity": "cumulative_gpa", "comparator": "GTE", "value": 2.5, "valueMax": None,
        "unit": "POINT_4", "quote": NEEDLE}])
    with pytest.raises(OutputRejected):
        parse(json.dumps({"rules": [paraphrase, wrong_value]}))
    kept = parse(json.dumps({"rules": [item(unit, tree)] * 3 + [paraphrase]}))
    assert len(kept) == 3


def test_extract_rules_writes_cards_with_real_provenance(tmp_path: Path, tree: TreeIndex,
                                                         unit: r.FamilyUnit) -> None:
    class Client:
        model = "deepseek-flash"

        def complete_json(self, messages: object) -> str:
            return json.dumps({"rules": [item(unit, tree)]})

    sink = tmp_path / "rules.jsonl"
    r.extract_rules(RuleGraphCaller(Client(), CallLedger(tmp_path)), [unit], tree, VOCABULARY,
                    sink, progress=lambda _: None)
    row = json.loads(sink.read_text("utf-8"))
    assert row["status"] == "OK"
    assert row["rules"][0]["provenance"]["ledgerId"] == f"{r.STAGE}:000001"


def test_rejection_names_the_field_and_the_unknown_concepts(tree: TreeIndex,
                                                            unit: r.FamilyUnit) -> None:
    parse = r.parse_rules(unit, tree, VOCABULARY)
    from_context = item(unit, tree, subject={"concepts": [], "quote": "không có trong node này"})
    with pytest.raises(OutputRejected, match=r"subject\.quote không phải chuỗi nguyên văn"):
        parse(json.dumps({"rules": [from_context]}))
    with pytest.raises(OutputRejected, match=r"unknown conceptIds \['mission'\]"):
        parse(json.dumps({"rules": [item(unit, tree, about=["mission"])]}))


def test_article_lead_in_is_quotable_but_never_a_rules_node(tree: TreeIndex) -> None:
    units = r.family_units(tree, VOCABULARY)
    unit = next(u for u in units if u.context_id and len(tree.text(u.context_id).strip()) > 30)
    assert unit.context_id is not None
    subject = tree.text(unit.context_id).strip()  # the whole lead-in occurs only there
    label, node_id = unit.labels[0]
    statement = tree.text(node_id).strip()[:40].strip()
    base = {"node": label, "ruleType": "OBLIGATION", "statement": statement,
            "subject": {"concepts": [], "quote": subject}}
    kept = r.parse_rules(unit, tree, VOCABULARY)(json.dumps({"rules": [base]}))
    card = r.cards(kept, unit, tree, r.Provenance(
        model="deepseek-flash", prompt_sha256="a" * 64, response_sha256="b" * 64,
        ledger_id="rules:1"))[0]
    assert card.subject is not None and card.subject.quote.node_id == unit.context_id
    assert validate_rule(card, tree, VOCABULARY) == []
    lead_in_rule = {**base, "node": "N0"}  # belongs to the Article's own family call
    assert r.parse_rules(unit, tree, VOCABULARY)(json.dumps({"rules": [lead_in_rule]})) == []
    with pytest.raises(OutputRejected, match="node phải là một trong"):
        r.parse_rules(unit, tree, VOCABULARY)(json.dumps({"rules": [{**base, "node": "N99"}]}))
    assert "[N0]" in r.rule_messages(unit, tree, VOCABULARY)[1].content


@pytest.mark.parametrize(("node_id", "copied"), [
    ("node:vnu_qd_3079_2010:attached_regulation:article_57:clause_2",
     "các đơn vị đào tạo có thể ban hành các quy định chi tiết"),
    ("node:vnu_qd_3079_2010:attached_regulation:article_46:clause_2:point_a",
     "9,0 – 10 tương ứng với A+"),
])
def test_locate_bridges_page_breaks_and_table_bars_but_keeps_source_bytes(
        tree: TreeIndex, node_id: str, copied: str) -> None:
    found = r.locate(copied, [node_id], tree)
    assert found is not None and found.text != copied
    assert tree.text(node_id)[found.start:found.end] == found.text
    altered = "X" + copied.split(maxsplit=1)[1]  # a changed word never matches
    assert r.locate(altered, [node_id], tree) is None


def test_seed_carries_only_families_that_pass_current_validation(
        tmp_path: Path, tree: TreeIndex, unit: r.FamilyUnit) -> None:
    good = r.cards(r.parse_rules(unit, tree, VOCABULARY)(json.dumps({"rules": [item(unit, tree)]})),
                   unit, tree, r.Provenance(model="deepseek-flash", prompt_sha256="a" * 64,
                                            response_sha256="b" * 64, ledger_id="rules:1"))
    bad = good[0].model_dump(mode="json", by_alias=True)
    bad["thresholds"][0]["unit"] = "POINT_10"  # scale not stated, quantity is a GPA
    previous = tmp_path / "v1.jsonl"
    previous.write_text("\n".join(json.dumps(row) for row in (
        {"familyId": unit.family_id, "status": "OK",
         "rules": [good[0].model_dump(mode="json", by_alias=True)]},
        {"familyId": "other", "status": "OK", "rules": [bad]},
        {"familyId": "failed", "status": "FAILED", "rules": []})), encoding="utf-8")
    counts = r.seed_from_previous(previous, tmp_path / "v2.jsonl", tree, VOCABULARY)
    rows = [json.loads(x) for x in (tmp_path / "v2.jsonl").read_text("utf-8").splitlines()]
    assert [row["familyId"] for row in rows] == [unit.family_id]
    assert rows[0]["carriedFrom"] == "v1.jsonl" and counts["carried"] == 1
    with pytest.raises(ValueError, match="new sink"):
        r.seed_from_previous(previous, tmp_path / "v2.jsonl", tree, VOCABULARY)
