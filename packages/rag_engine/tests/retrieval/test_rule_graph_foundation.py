from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRequestError,
    ProviderSettingsError,
    ProviderTimeoutError,
)
from edu_law_rag.retrieval.rule_graph.calls import (
    BuildStop,
    CallLedger,
    OutputRejected,
    RuleGraphCaller,
    StopPolicy,
)
from edu_law_rag.retrieval.rule_graph.contracts import (
    Concept,
    ConceptVocabulary,
    Provenance,
    Quote,
    ReferenceEdge,
    RuleCard,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.numbers import contains_value, numbers_in, spelled_value
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.rule_graph.validation import (
    validate_alignment,
    validate_alignment_set,
    validate_reference,
    validate_rule,
)
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"
PROVENANCE = Provenance(model="deepseek-flash", prompt_sha256="0" * 64,
                        response_sha256="1" * 64, ledger_id="test:000001")
MESSAGES = [ChatMessage(role="user", content="trích xuất")]


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


def vocabulary() -> ConceptVocabulary:
    return ConceptVocabulary(concepts=(
        Concept(concept_id="cumulative_gpa", label="điểm trung bình chung tích lũy",
                aliases=("GPA tích lũy",), category="METRIC"),
        Concept(concept_id="student", label="sinh viên", category="ACTOR", stop=True),
    ))


def quote_of(tree: TreeIndex, node_id: str, needle: str) -> Quote:
    start = tree.text(node_id).index(needle)
    return Quote(node_id=node_id, text=needle, start=start, end=start + len(needle))


def threshold_node(tree: TreeIndex) -> tuple[str, str, str]:
    """A family member whose text states "không dưới <số>"."""
    for family in tree.families.values():
        for node_id in family.member_ids:
            text = tree.text(node_id)
            if "không dưới 2,00" in text:
                return family.family_id, node_id, "không dưới 2,00"
    raise AssertionError("expected a 'không dưới 2,00' provision in the Tree")


def rule(tree: TreeIndex, value: float = 2.0, *, quote: Quote | None = None,
         about: tuple[str, ...] = ("cumulative_gpa",)) -> RuleCard:
    family_id, node_id, needle = threshold_node(tree)
    quote = quote or quote_of(tree, node_id, needle)
    return RuleCard.model_validate({
        "ruleId": "rule:test:r1",
        "provision": {"nodeId": node_id, "documentId": tree.nodes[node_id].document_id},
        "familyNodeId": family_id, "ruleType": "THRESHOLD", "statement": quote, "about": about,
        "thresholds": [{"quantity": "cumulative_gpa", "comparator": "GTE", "value": value,
                        "unit": "POINT_4", "quote": quote}],
        "provenance": PROVENANCE,
    })


def test_families_are_the_retrieval_extraction_units(tree: TreeIndex) -> None:
    assert len(tree.families) == 726
    assert {tree.nodes[f].node_type for f in tree.families} == {"ARTICLE", "CLAUSE"}


@pytest.mark.parametrize(("text", "value"), [
    ("không dưới 2,00", 2.0), ("tối đa hai mươi bốn tín chỉ", 24), ("mười lăm ngày", 15),
    ("2/3 số tín chỉ", 2 / 3), ("chiếm 60%", 60), ("một trăm linh năm", 105),
    ("hai mươi mốt", 21), ("1.000 đồng", 1000),
])
def test_vietnamese_numbers_are_read(text: str, value: float) -> None:
    assert contains_value(text, value)


def test_negation_is_not_zero_and_absent_values_fail() -> None:
    assert 0.0 not in numbers_in("không dưới hai")
    assert not contains_value("không dưới 2,00", 2.5)
    assert spelled_value(["mươi"]) is None


def test_valid_rule_passes_and_exact_quote_is_required(tree: TreeIndex) -> None:
    assert validate_rule(rule(tree), tree, vocabulary()) == []
    good = rule(tree).statement
    shifted = Quote(node_id=good.node_id, text=good.text, start=good.start + 1, end=good.end + 1)
    assert any("does not match" in e for e in validate_rule(rule(tree, quote=shifted), tree,
                                                            vocabulary()))


def test_rule_value_absent_from_quote_and_unknown_concept_are_rejected(tree: TreeIndex) -> None:
    errors = validate_rule(rule(tree, 2.5), tree, vocabulary())
    assert any("2.5 does not appear" in e for e in errors)
    errors = validate_rule(rule(tree, about=("made_up",)), tree, vocabulary())
    assert any("unknown conceptIds" in e for e in errors)


def test_quote_from_another_family_is_rejected(tree: TreeIndex) -> None:
    family_id, _, _ = threshold_node(tree)
    other = next(f for f in tree.families.values()
                 if f.family_id != family_id and tree.text(f.member_ids[0]).strip())
    text = tree.text(other.member_ids[0]).strip().split()[0]
    foreign = quote_of(tree, other.member_ids[0], text)
    card = rule(tree).model_copy(update={"statement": foreign})
    assert any("outside the allowed" in e for e in validate_rule(card, tree, vocabulary()))


def test_contract_shapes_are_enforced() -> None:
    with pytest.raises(ValidationError):
        Quote(node_id="n", text="abc", start=0, end=4)
    with pytest.raises(ValidationError):
        ConceptVocabulary(concepts=(
            Concept(concept_id="a", label="học kỳ", category="TIME_PERIOD"),
            Concept(concept_id="b", label="kỳ học", aliases=("Học  kỳ",), category="TIME_PERIOD"),
        ))
    with pytest.raises(ValidationError):
        VersionAlignment.model_validate({
            "alignmentId": "a", "level": "CLAUSE", "changeType": "MODIFIED",
            "older": {"nodeId": "x", "documentId": "vnu_qd_3626_2022"},
            "newer": {"nodeId": "y", "documentId": "vnu_qd_5115_2014"},
            "changes": [], "candidateSource": "t", "provenance": PROVENANCE,
        })


def test_reference_and_alignment_endpoints_must_resolve(tree: TreeIndex) -> None:
    _, node_id, needle = threshold_node(tree)
    document = tree.nodes[node_id].document_id
    edge = ReferenceEdge.model_validate({
        "edgeId": "ref:1", "relation": "REFERS_TO",
        "source": {"nodeId": node_id, "documentId": document},
        "target": {"nodeId": "node:missing", "documentId": document},
        "quote": quote_of(tree, node_id, needle), "resolution": "EXPLICIT_SAME_DOCUMENT",
        "provenance": PROVENANCE,
    })
    assert any("not in the Tree" in e for e in validate_reference(edge, tree))
    clause = tree.nodes[node_id]
    level = clause.node_type
    older = next(n for n in tree.nodes.values()
                 if n.node_type == level and n.document_id == "vnu_qd_3079_2010")
    newer = next(n for n in tree.nodes.values()
                 if n.node_type == level and n.document_id == "vnu_qd_3626_2022")
    aligned = VersionAlignment.model_validate({
        "alignmentId": "a1", "level": level, "changeType": "UNCHANGED",
        "older": {"nodeId": older.node_id, "documentId": older.document_id},
        "newer": {"nodeId": newer.node_id, "documentId": newer.document_id},
        "candidateSource": "test", "provenance": PROVENANCE,
    })
    assert validate_alignment(aligned, tree) == []
    other = aligned.model_copy(update={"alignment_id": "a2", "older": aligned.older.model_copy(
        update={"node_id": next(n.node_id for n in tree.nodes.values() if n.node_type == level
                                and n.document_id == "vnu_qd_3079_2010"
                                and n.node_id != older.node_id)})})
    assert validate_alignment_set([aligned, other])


class ScriptedClient:
    model = "deepseek-flash"

    def __init__(self, script: list[object]) -> None:
        self.script = list(script)
        self.seen: list[list[ChatMessage]] = []

    def complete_json(self, messages: list[ChatMessage]) -> str:
        self.seen.append(list(messages))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return str(item)


def parse_ok(content: str) -> dict[str, object]:
    payload = json.loads(content)
    if payload.get("ok") is not True:
        raise OutputRejected("thiếu ok")
    return payload


def test_transport_retries_then_success_records_every_attempt(tmp_path: Path) -> None:
    client = ScriptedClient([ProviderTimeoutError("t"), '{"ok": true}'])
    caller = RuleGraphCaller(client, CallLedger(tmp_path))
    result = caller.call("rules", "u1", MESSAGES, parse_ok)
    assert result is not None and result[1].ledger_id == "rules:000002"
    statuses = [e["status"] for e in CallLedger(tmp_path).entries()]
    assert statuses == ["TRANSPORT_ERROR", "OK"]


def test_invalid_output_is_retried_once_with_our_reason_then_dropped(tmp_path: Path) -> None:
    client = ScriptedClient(['{"ok": false}', '{"ok": false}'])
    assert RuleGraphCaller(client, CallLedger(tmp_path)).call("rules", "u", MESSAGES,
                                                              parse_ok) is None
    assert "thiếu ok" in client.seen[1][-1].content
    assert len(client.seen) == 2


def test_three_consecutive_transport_errors_stop_and_survive_restart(tmp_path: Path) -> None:
    errors = [ProviderRequestError("x", status_code=503) for _ in range(3)]
    caller = RuleGraphCaller(ScriptedClient(errors), CallLedger(tmp_path))
    with pytest.raises(BuildStop, match="3 consecutive"):
        caller.call("rules", "u", MESSAGES, parse_ok)
    with pytest.raises(BuildStop, match="consecutive"):
        RuleGraphCaller(ScriptedClient([]), CallLedger(tmp_path))


def test_failure_rate_window_stops(tmp_path: Path) -> None:
    policy = StopPolicy(output_retries=0)
    script: list[object] = []
    for _ in range(6):
        script += ['{"ok": true}'] * 3 + ['{"ok": false}']
    caller = RuleGraphCaller(ScriptedClient(script), CallLedger(tmp_path), policy)
    with pytest.raises(BuildStop, match="6 failed units"):
        for index in range(len(script)):
            caller.call("rules", f"u{index}", MESSAGES, parse_ok)


@pytest.mark.parametrize("error", [ProviderSettingsError("cfg"),
                                   ProviderRequestError("auth", status_code=401),
                                   ProviderRequestError("balance", status_code=402)])
def test_configuration_and_auth_errors_stop_immediately(tmp_path: Path, error: Exception) -> None:
    caller = RuleGraphCaller(ScriptedClient([error]), CallLedger(tmp_path))
    with pytest.raises(BuildStop):
        caller.call("rules", "u", MESSAGES, parse_ok)
    with pytest.raises(BuildStop, match="fatal"):
        RuleGraphCaller(ScriptedClient([]), CallLedger(tmp_path))


def test_recorded_resume_reopens_the_window_without_resetting_totals(tmp_path: Path) -> None:
    errors = [ProviderRequestError("x", status_code=503) for _ in range(3)]
    caller = RuleGraphCaller(ScriptedClient(errors), CallLedger(tmp_path))
    with pytest.raises(BuildStop):
        caller.call("rules", "u", MESSAGES, parse_ok)
    with pytest.raises(ValueError, match="note"):
        CallLedger(tmp_path).record_resume("ok")
    CallLedger(tmp_path).record_resume("provider outage confirmed over; no code change needed")
    resumed = RuleGraphCaller(ScriptedClient(['{"ok": true}']), CallLedger(tmp_path))
    assert resumed.calls == 3
    result = resumed.call("rules", "u", MESSAGES, parse_ok)
    assert result is not None and result[1].ledger_id == "rules:000004"


def test_rejections_repaired_by_the_retry_do_not_stop_the_build(tmp_path: Path) -> None:
    script: list[object] = []
    for _ in range(12):
        script += ['{"ok": false}', '{"ok": true}']  # rejected once, repaired on retry
    caller = RuleGraphCaller(ScriptedClient(script), CallLedger(tmp_path))
    for index in range(12):
        assert caller.call("rules", f"u{index}", MESSAGES, parse_ok) is not None
    resumed = RuleGraphCaller(ScriptedClient([]), CallLedger(tmp_path))  # rebuilt, no stop
    assert resumed.calls == 24
