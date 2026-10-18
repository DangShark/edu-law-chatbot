from types import SimpleNamespace

import numpy as np
import pytest
from edu_law_eval.bookrag_native import (
    NativeBookRAG,
    QueryVectorStore,
    QwenPlannerClient,
    query_texts,
)
from edu_law_eval.t140_retrieval_compare import build_table


class _Provider:
    def __init__(self) -> None:
        self.seen: list[object] = []

    def complete_json(self, messages: object) -> str:
        self.seen.append(messages)
        return '{"category":"SINGLE_HOP","subqueries":["q"],"entities":[]}'


def test_planner_client_keeps_native_messages_and_counts_calls() -> None:
    provider = _Provider()
    client = QwenPlannerClient(provider)
    text = client.complete([{"role": "system", "content": "s"},
                            {"role": "user", "content": "u"}], max_tokens=900)
    assert text.startswith("{") and client.calls == 1
    sent = provider.seen[0]
    assert [(m.role, m.content) for m in sent] == [("system", "s"), ("user", "u")]  # type: ignore[attr-defined]


class _Store:
    manifest = {"modelKey": "aiteamvn"}

    def __init__(self) -> None:
        self.data = {"queries": {"CACHED": np.ones(2, np.float32)}}

    def vector(self, collection: str, item_id: str) -> np.ndarray:
        return self.data[collection][item_id]


def test_query_store_encodes_only_missing_queries_once() -> None:
    encoded: list[str] = []

    def encode(text: str) -> np.ndarray:
        encoded.append(text)
        return np.array([0.6, 0.8], np.float32)

    store = QueryVectorStore(_Store(), encode, lambda t: "CACHED" if t == "old" else t.upper())
    store.ensure_queries(["old", "new", "new"])
    assert encoded == ["new"] and store.encoded == 1 and store.cached_hits == 1
    assert store.vector("queries", "NEW").tolist() == pytest.approx([0.6, 0.8])
    assert store.vector("queries", "CACHED").tolist() == [1.0, 1.0]
    assert "queryVectorsAddedBy" in store.manifest


def test_query_texts_match_native_subquery_and_entity_queries() -> None:
    plan = {"subqueries": ["Hỏi?", "phụ"], "entities": ["A", "B"]}
    assert query_texts("Hỏi?", plan) == ["Hỏi?", "phụ", "Hỏi? A B", "phụ A B"]
    assert query_texts("Hỏi?", {"subqueries": [], "entities": []}) == ["Hỏi?", "Hỏi?"]


def _record(doc: str = "vnu_qd_3626_2022", page: int = 3) -> dict[str, object]:
    return {"document_id": doc, "hierarchy_path": ["Điều 1"],
            "provenance": {"canonical_page_start": page, "canonical_page_end": page}}


def test_node_and_family_views_keep_native_order_and_grouping() -> None:
    records = {"a": _record(page=2), "a1": _record(page=3), "b1": _record(page=5), "b": _record()}
    retriever = SimpleNamespace(records=records, family_index=SimpleNamespace(
        family_for_node={"a1": "a", "b1": "b"}))
    native = NativeBookRAG(retriever, None, None)  # type: ignore[arg-type]
    result = {"context": [{"nodeId": "a1", "text": "x"}, {"nodeId": "b1", "text": "y"},
                          {"nodeId": "a", "text": "z"}]}
    assert [u.node_id for u in native.node_units(result)] == ["a1", "b1", "a"]
    families = native.family_units(result)
    assert [(u.node_id, u.covered_node_ids, u.text) for u in families] == [
        ("a", ("a1", "a"), "x\nz"), ("b", ("b1",), "y")]
    assert (families[0].page_start, families[0].page_end) == (2, 3)


def _row(case_id: str, recall: float, status: str = "READY") -> dict[str, object]:
    return {"caseId": case_id, "status": status,
            "score": {"recallAt5": recall, "mrrAt5": recall, "finalContextRecall": recall}}


def test_table_uses_same_ids_and_counts_missing_as_zero() -> None:
    rows = {"ADAPTIVE_T140": {"x": _row("x", 1.0), "y": _row("y", 1.0)},
            "BOOKRAG_NATIVE": {"x": _row("x", 1.0)},
            "B2_HYBRID": {"x": _row("x", 0.0), "y": _row("y", 1.0)}}
    table = build_table(rows, ["x", "y"])
    assert table["summary"]["BOOKRAG_NATIVE"]["recallAt5"] == pytest.approx(0.5)
    assert table["summary"]["BOOKRAG_NATIVE"]["notRun"] == 1
    assert table["pairedVsAdaptive"]["ADAPTIVE_T140-B2_HYBRID"]["recallAt5"]["wins"] == 1
    assert "ADAPTIVE_T140-B3_GRAPH" not in table["pairedVsAdaptive"]


def test_selection_units_attach_ancestor_context_to_the_next_selected_family() -> None:
    records = {"art": _record(page=2), "art:c1": _record(page=3), "art2": _record(page=4),
               "art2:c2": _record(page=5)}
    families = {"art:c1": SimpleNamespace(member_node_ids=("art:c1",)),
                "art2:c2": SimpleNamespace(member_node_ids=("art2:c2",))}
    retriever = SimpleNamespace(records=records, family_index=SimpleNamespace(families=families))
    native = NativeBookRAG(retriever, None, None)  # type: ignore[arg-type]
    result = {"selectionTrace": {"selectedFamilies": ["art:c1"], "partialFamilies": ["art2:c2"]},
              "context": [{"nodeId": "art", "text": "Điều 1"},
                          {"nodeId": "art:c1", "text": "1."},
                          {"nodeId": "art2", "text": "Điều 2"},
                          {"nodeId": "art2:c2", "text": "2."}]}
    units = native.selection_units(result)
    assert [(u.node_id, u.covered_node_ids, u.text) for u in units] == [
        ("art:c1", ("art", "art:c1"), "Điều 1\n1."), ("art2:c2", ("art2", "art2:c2"), "Điều 2\n2.")]
    assert (units[0].page_start, units[0].page_end) == (2, 3)
