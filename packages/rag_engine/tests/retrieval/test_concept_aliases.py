"""T163F B: concept aliases built by a model for the text-free branch (ADR-0115), 0 LLM."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from bookindex_fixture import build_graph
from edu_law_rag.retrieval.rule_graph import concept_aliases as ca
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller

GRAPH = build_graph()


def test_units_cover_only_concepts_a_rule_is_about() -> None:
    assert [c.concept_id for c in ca.anchorable(GRAPH)] == ["cumulative_gpa", "grade_f", "retake"]
    units = ca.alias_units(GRAPH)
    assert [u.concepts for u in units] == [("cumulative_gpa", "grade_f", "retake")]
    payload = json.loads(ca.alias_messages(units[0], GRAPH)[1].content)
    assert [row["id"] for row in payload["concepts"]] == ["K1", "K2", "K3"]
    assert payload["concepts"][0]["aliases"] == ["GPA tích lũy"]
    assert payload["concepts"][0]["rules"] == ["x"]  # the rule statement, never a question


def answer(**aliases: list[str]) -> str:
    return json.dumps({"concepts": [{"id": k, "aliases": v} for k, v in aliases.items()]},
                      ensure_ascii=False)


def test_parse_maps_codes_back_and_rejects_bad_output() -> None:
    parse = ca.parse_aliases(ca.alias_units(GRAPH)[0])
    found = parse(answer(K1=[" điểm  tích lũy ", "điểm tích lũy"], K2=[], K3=["thi lại môn"]))
    assert found == {"cumulative_gpa": ["điểm tích lũy"], "grade_f": [], "retake": ["thi lại môn"]}
    for bad in ("not json", answer(K1=[]), answer(K1=[], K2=[], K9=[]),
                answer(K1=["a", "b", "c", "d", "e", "f"], K2=[], K3=[])):
        with pytest.raises(OutputRejected):
            parse(bad)


def test_only_new_multi_syllable_names_of_one_concept_survive() -> None:
    kept, dropped = ca.accepted({
        "cumulative_gpa": ["GPA tích lũy", "điểm tích lũy", "điểm", "điểm 2,00"],
        "retake": ["thi lại môn", "môn trượt", "trượt"], "grade_f": ["môn trượt"],
    }, GRAPH.vocabulary.concepts)
    assert kept == {"cumulative_gpa": ["điểm tích lũy"], "retake": ["thi lại môn"]}
    # "điểm" is another concept's label, so it falls to existingName before the syllable rule.
    assert dropped == {"existingName": 2, "oneSyllable": 1, "sharedByConcepts": 2, "digits": 1}


def test_extract_publish_and_load_round_trip(tmp_path: Path) -> None:
    class Client:
        model = "deepseek-flash"

        def complete_json(self, messages: object) -> str:
            return answer(K1=["điểm tích lũy"], K2=[], K3=["thi lại môn"])

    sink = tmp_path / "aliases-raw.jsonl"
    caller = RuleGraphCaller(Client(), CallLedger(tmp_path / "ledger"))
    ca.extract_aliases(caller, ca.alias_units(GRAPH), GRAPH, sink, cap=5, progress=lambda _: None)
    ca.extract_aliases(caller, ca.alias_units(GRAPH), GRAPH, sink, cap=5, progress=lambda _: None)
    assert len(sink.read_text("utf-8").splitlines()) == 1  # resumed, no second call
    release = tmp_path / "concept-aliases-test"
    manifest = ca.publish(sink, GRAPH, release, {"aliasCalls": caller.calls})
    assert manifest["aliases"] == 2 and manifest["failedUnits"] == []
    aliases = ca.load_aliases(release, GRAPH)
    assert aliases == {"cumulative_gpa": ("điểm tích lũy",), "retake": ("thi lại môn",)}
    with pytest.raises(ValueError, match="immutable"):
        ca.publish(sink, GRAPH, release, {})
    retake = next(c for c in ca.with_aliases(GRAPH.vocabulary.concepts, aliases)
                  if c.concept_id == "retake")
    assert retake.aliases == ("thi lại môn",)
    (release / ca.ALIASES).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="differ"):
        ca.load_aliases(release, GRAPH)


def test_audit_sample_is_seeded_bounded_and_precision_waits_for_every_mark() -> None:
    aliases = {"cumulative_gpa": ("điểm tích lũy", "điểm tích lũy toàn khóa"),
               "retake": ("thi lại môn",)}
    sample = ca.audit_sample(aliases, GRAPH)
    assert sorted(sample) == sorted(["cumulative_gpa|điểm tích lũy", "retake|thi lại môn",
                                     "cumulative_gpa|điểm tích lũy toàn khóa"])
    assert sample == ca.audit_sample(dict(reversed(list(aliases.items()))), GRAPH)
    assert ca.audit_sample(aliases, GRAPH, seed=1) != sample or len(sample) < 2
    sheet = ca.audit_sheet(sample, GRAPH)
    assert "`thi lại môn` ← học lại (PROCESS)" in sheet and "quy tắc: x" in sheet
    review = {key: True for key in sample}
    assert ca.precision(sample, {**review, sample[0]: None}) is None
    assert ca.precision(sample, {**review, sample[0]: False}) == round(2 / 3, 4)
