from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.rule_graph import references as ref
from edu_law_rag.retrieval.rule_graph.calls import CallLedger, OutputRejected, RuleGraphCaller
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

ROOT = Path(__file__).resolve().parents[4]
TREE = ROOT / "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json"


@pytest.fixture(scope="module")
def tree() -> TreeIndex:
    return TreeIndex.from_citation_tree(TREE)


@pytest.fixture(scope="module")
def found(tree: TreeIndex) -> list[ref.Mention]:
    return ref.mentions(tree)


def sentence_with(tree: TreeIndex, mention: ref.Mention) -> str:
    text = tree.text(mention.source)
    start = text.index(mention.text)
    left = max(text.rfind(".", 0, start), text.rfind(";", 0, start)) + 1
    right_candidates = [i for i in (text.find(".", start), text.find(";", start)) if i >= 0]
    right = min(right_candidates) if right_candidates else len(text)
    return text[left:right].strip()


def test_mentions_resolve_inside_the_same_regulation_and_skip_self(tree: TreeIndex,
                                                                  found: list[ref.Mention]) -> None:
    assert 40 <= len(found) <= 120
    for mention in found:
        assert mention.target != mention.source
        assert tree.nodes[mention.target].document_id == tree.nodes[mention.source].document_id
    pairs = [(m.source, m.target) for m in found]
    assert len(pairs) == len(set(pairs))
    this_article = [m for m in found if "này" in m.text]
    assert this_article and all(tree.nodes[m.target].node_type == "CLAUSE" for m in this_article)


def test_external_acts_are_not_mentions() -> None:
    assert ref.EXTERNAL.match(" Luật Giáo dục đại học")
    assert not ref.EXTERNAL.match(" của Quy chế này")


def test_classification_builds_edges_and_flips_exception_direction(
        tree: TreeIndex, found: list[ref.Mention]) -> None:
    mention = found[0]
    quote = sentence_with(tree, mention)
    parse = ref.parse_references([mention], tree)
    rows = parse(json.dumps({"items": [{"id": "C1", "relation": "TARGET_IS_EXCEPTION",
                                        "quote": quote}]}))
    edge = ref._edge(rows[0], mention, tree, ref.PENDING)
    assert edge is not None and edge.relation == "EXCEPTION_TO"
    assert (edge.source.node_id, edge.target.node_id) == (mention.target, mention.source)
    assert parse(json.dumps({"items": [{"id": "C1", "relation": "NONE", "quote": ""}]}))


@pytest.mark.parametrize("payload", [
    {"items": []},
    {"items": [{"id": "C1", "relation": "MAYBE", "quote": "x"}]},
    {"items": [{"id": "C1", "relation": "REFERS_TO", "quote": "không có trong nguồn"}]},
])
def test_bad_classifications_are_rejected(tree: TreeIndex, found: list[ref.Mention],
                                          payload: dict[str, object]) -> None:
    with pytest.raises(OutputRejected):
        ref.parse_references([found[0]], tree)(json.dumps(payload))


def test_extract_groups_mentions_by_source(tmp_path: Path, tree: TreeIndex,
                                           found: list[ref.Mention]) -> None:
    mention = found[0]
    quote = sentence_with(tree, mention)

    class Client:
        model = "deepseek-flash"

        def complete_json(self, messages: object) -> str:
            return json.dumps({"items": [{"id": "C1", "relation": "REFERS_TO", "quote": quote}]})

    sink = tmp_path / "references.jsonl"
    ref.extract_references(RuleGraphCaller(Client(), CallLedger(tmp_path)), [mention], tree,
                           sink, progress=lambda _: None)
    row = json.loads(sink.read_text("utf-8"))
    assert row["edges"][0]["relation"] == "REFERS_TO"
    assert row["edges"][0]["provenance"]["ledgerId"] == "references:000001"
