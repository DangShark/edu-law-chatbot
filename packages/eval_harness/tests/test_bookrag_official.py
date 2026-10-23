import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from edu_law_eval import bookrag_official_index as official_index
from edu_law_eval.bookrag_official_runtime import (
    BudgetStop,
    CachedEmbedder,
    CallGate,
    EntityVDB,
    OfficialBookRAG,
    OfficialLLM,
    load_official,
    ordered_node_ids,
)
from edu_law_eval.t158_official_bookrag import quote_score, scope_diagnostics
from pydantic import BaseModel

CHECKOUT = Path("D:/BookRAG")
DOC = "vnu_qd_test"


def _node(node_id: str, node_type: str, parent: str | None, order: int,
          text: str) -> dict[str, Any]:
    path = node_id.split(":")[1:]
    return {"nodeId": node_id, "nodeType": node_type, "parentNodeId": parent, "order": order,
            "normalizedText": text, "hierarchyPath": path,
            "provenance": {"canonicalPageStart": 3}}


def citation_tree() -> dict[str, Any]:
    root = f"node:{DOC}"
    part, chapter = f"{root}:reg", f"{root}:reg:chapter_1"
    a1, a2 = f"{chapter}:article_1", f"{chapter}:article_2"
    return {"documents": [{"documentId": DOC, "nodes": [
        _node(root, "DOCUMENT", None, 0, "Quy chế thử"),
        _node(part, "DOCUMENT_PART", root, 1, "Quy chế đính kèm"),
        _node(chapter, "CHAPTER", part, 1, "Chương I"),
        _node(a2, "ARTICLE", chapter, 2, "Điều 2. Học phí"),
        _node(a1, "ARTICLE", chapter, 1, "Điều 1. Phạm vi"),
        _node(f"{a1}:clause_1", "CLAUSE", a1, 1, "1. Quy chế áp dụng cho sinh viên."),
        _node(f"{a2}:clause_1", "CLAUSE", a2, 1, "1. Học phí thu theo tín chỉ."),
        _node(f"{a2}:clause_2", "CLAUSE", a2, 2, "2. Miễn học phí cho sinh viên khó khăn."),
    ]}]}


def graph_payload() -> tuple[dict[str, Any], dict[str, Any]]:
    a2 = f"node:{DOC}:reg:chapter_1:article_2"
    nodes = [
        {"id": "e1", "name": "Học phí", "entity_type": "legal_concept", "description": "x"},
        {"id": "e2", "name": "học  phí", "entity_type": "LEGAL_CONCEPT", "description": "y"},
        {"id": "e3", "name": "sinh viên", "entity_type": "LEGAL_CONCEPT", "description": ""},
    ]
    edges = [{"source": "e1", "target": "e3", "relation_name": "APPLIES_TO"},
             {"source": "e2", "target": "e3", "relation_name": "APPLIES_TO"},
             {"source": "e1", "target": "e2", "relation_name": "SAME"}]
    mapping = {"graphToTree": {"e1": [f"{a2}:clause_1"], "e2": [f"{a2}:clause_2"],
                               "e3": [f"node:{DOC}:reg:chapter_1:article_1:clause_1",
                                      f"{a2}:clause_2"]}}
    return {"nodes": nodes, "edges": edges}, mapping


def test_tree_is_reading_order_with_synthetic_root_and_article_depth() -> None:
    tree = official_index.build_tree(citation_tree())
    assert [n.index_id for n in tree] == list(range(len(tree)))
    assert tree[0].node_id is None and tree[0].node_type == "root"
    labels = [n.content for n in tree[1:]]
    assert labels.index("Điều 1. Phạm vi") < labels.index("Điều 2. Học phí")
    parent = {n.index_id: n.parent_id for n in tree}
    article = next(n for n in tree if n.content == "Điều 2. Học phí")
    depth, i = 0, article.index_id
    while parent[i] is not None:
        i, depth = parent[i], depth + 1  # type: ignore[assignment]
    assert depth == official_index.ARTICLE_SELECT_DEPTH
    assert {n.node_type for n in tree if n.content.startswith("1.")} == {"text"}
    assert article.node_type == "title" and article.page_idx == 2


def test_graph_merges_on_official_identity_and_drops_self_loops() -> None:
    tree = official_index.build_tree(citation_tree())
    graph, mapping = graph_payload()
    data = official_index.graph_v2_index(tree, graph, mapping, name="g")
    fee = next(e for e in data.entities if e.entity_name == "học phí")
    assert fee.entity_type == "LEGAL_CONCEPT" and fee.members == ("e1", "e2")
    assert len(fee.source_ids) == 2 and len(data.entities) == 2
    assert [(e.relation_name) for e in data.edges] == ["APPLIES_TO"]
    assert fee.key == "Name: học phí\nType: LEGAL_CONCEPT"


def test_graph_rejects_mapping_outside_tree() -> None:
    tree = official_index.build_tree(citation_tree())
    graph, mapping = graph_payload()
    mapping["graphToTree"]["e1"] = ["node:unknown"]
    with pytest.raises(ValueError, match="outside the clean Tree"):
        official_index.graph_v2_index(tree, graph, mapping, name="g")


class _Client:
    def __init__(self, responses: list[str]) -> None:
        self.responses, self.sent = list(responses), []

    def complete_json(self, messages: Any) -> str:
        self.sent.append(("json", messages))
        return self.responses.pop(0)

    def complete_text(self, messages: Any) -> str:
        self.sent.append(("text", messages))
        return self.responses.pop(0)


class _Answer(BaseModel):
    value: int


def test_gate_replays_journal_and_enforces_caps(tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    client = _Client(['{"value": 1}', "văn bản"])
    gate = CallGate(journal, client, cap=2, case_cap=5)
    llm = OfficialLLM(gate)
    gate.begin_case("c1")
    assert llm.get_json_completion("hỏi", _Answer) == _Answer(value=1)
    assert llm.get_completion("hỏi") == "văn bản"
    with pytest.raises(BudgetStop):
        llm.get_completion("câu khác")
    assert gate.end_case()["calls"] == 2
    # A new gate replays both requests from the journal without calling the client.
    replay = CallGate(journal, _Client([]), cap=0, case_cap=0)
    replay.begin_case("c1")
    assert OfficialLLM(replay).get_json_completion("hỏi", _Answer).value == 1
    assert replay.calls == 0 and replay.replays == 1
    kind, messages = client.sent[1]
    assert kind == "text" and [m.role for m in messages] == ["system", "user"]


def test_text_profile_routes_to_text_client_and_separates_journal(tmp_path: Path) -> None:
    journal = tmp_path / "j.jsonl"
    plain, thinking = _Client(['{"value": 1}', "không nghĩ"]), _Client(["có nghĩ"])
    gate = CallGate(journal, plain, cap=5, case_cap=5)
    gate.begin_case("c")
    OfficialLLM(gate).get_json_completion("hỏi", _Answer)
    assert OfficialLLM(gate).get_completion("hỏi") == "không nghĩ"
    think = CallGate(journal, _Client([]), cap=5, case_cap=5, text_client=thinking,
                     text_profile="text-think1024")
    think.begin_case("c")
    assert OfficialLLM(think).get_json_completion("hỏi", _Answer).value == 1  # JSON replays
    assert OfficialLLM(think).get_completion("hỏi") == "có nghĩ"  # text does not
    assert think.replays == 1 and think.calls == 1


def test_official_retry_loop_counts_each_attempt(tmp_path: Path) -> None:
    gate = CallGate(tmp_path / "j.jsonl", _Client(["không phải json", "{}", '{"value": 3}']),
                    cap=10, case_cap=10)
    gate.begin_case("c")
    assert OfficialLLM(gate).get_json_completion("hỏi", _Answer).value == 3
    assert gate.calls == 3


def test_case_cap_is_not_swallowed_by_official_handlers(tmp_path: Path) -> None:
    gate = CallGate(tmp_path / "j.jsonl", _Client(["a"]), cap=10, case_cap=1)
    gate.begin_case("c")
    OfficialLLM(gate).get_completion("q1")
    with pytest.raises(BudgetStop) as stop:
        try:
            OfficialLLM(gate).get_completion("q2")
        except Exception:  # noqa: BLE001 - what the official answer agent does
            pytest.fail("BudgetStop must escape `except Exception`")
    assert stop.value.reason == "CASE_CAP"


def _vectors(texts: Any) -> list[list[float]]:
    out = []
    for text in texts:
        vector = np.zeros(16, np.float32)
        for token in text.lower().split():
            vector[hash(token) % 16] += 1.0
        out.append((vector / (np.linalg.norm(vector) or 1.0)).tolist())
    return out


def test_vdb_returns_cosine_distance_sorted() -> None:
    tree = official_index.build_tree(citation_tree())
    graph, mapping = graph_payload()
    data = official_index.graph_v2_index(tree, graph, mapping, name="g")
    vdb = EntityVDB(data, CachedEmbedder(_vectors))
    hits = vdb.search("Name: học phí\nType: LEGAL_CONCEPT", top_k=2)
    assert hits[0]["metadata"]["entity_name"] == "học phí"
    assert hits[0]["distance"] == pytest.approx(0.0, abs=1e-6)
    assert hits[0]["distance"] <= hits[1]["distance"]


def test_quote_score_is_unit_granularity_neutral() -> None:
    case = {"evidence": [{"evidenceId": "ev-1", "documentId": "d", "quote": "thu theo  tín chỉ"},
                         {"evidenceId": "ev-2", "documentId": "d", "quote": "miễn học phí"}],
            "requiredClaims": [{"supportOptions": [{"allOfEvidenceIds": ["ev-1"]}]},
                               {"supportOptions": [{"allOfEvidenceIds": ["ev-2"]}]}]}
    split = [("d", "x"), ("d", "x"), ("d", "x"), ("d", "x"), ("d", "Học phí thu theo tín chỉ."),
             ("d", "Miễn học phí cho sinh viên.")]
    assert quote_score(case, split) == {"quoteRecallAt5": 0.5, "quoteContextRecall": 1.0}
    assert quote_score(case, [("other", "miễn học phí")])["quoteContextRecall"] == 0.0


class _Reranker:
    max_length = 4096

    def rerank(self, query: str, documents: list[str], instruction: Any = None,
               batch_size: int = 4) -> list[float]:
        words = set(query.lower().split())
        return [len(words & set(d.lower().split())) / 10 for d in documents]

    def clean_cache(self) -> None:
        return None

    def factory(self, **_: Any) -> "_Reranker":
        return self


def _official_client() -> _Client:
    entity = json.dumps({"entities": [{"entity_name": "học phí",
                                       "entity_type": "LEGAL_CONCEPT"}]})
    return _Client(['{"query_type": "simple"}', entity,
                    '{"supplementary_ids": [], "explanation": "Không cần thêm."}',
                    "Học phí thu theo tín chỉ."])


@pytest.mark.skipif(not (CHECKOUT / "Core/rag/gbc_rag.py").is_file(),
                    reason="official BookRAG checkout not available")
def test_official_gbcrag_runs_end_to_end_on_converted_index(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tiktoken = pytest.importorskip("tiktoken")
    encoder = SimpleNamespace(encode=lambda text, **_: text.split())
    monkeypatch.setattr(tiktoken, "get_encoding", lambda _name: encoder)  # no network
    tree = official_index.build_tree(citation_tree())
    graph, mapping = graph_payload()
    data = official_index.graph_v2_index(tree, graph, mapping, name="g")
    client = _official_client()
    gate = CallGate(tmp_path / "j.jsonl", client, cap=20, case_cap=20)
    with load_official(CHECKOUT) as modules:
        arm = OfficialBookRAG(modules, data, llm=OfficialLLM(gate),
                              embedder=CachedEmbedder(_vectors), reranker=_Reranker(),  # type: ignore[arg-type]
                              variant="standard", select_depth=official_index.ARTICLE_SELECT_DEPTH,
                              workdir=tmp_path / "index", topk=2)
        gate.begin_case("c")
        trace = arm.run_case("Học phí thu như thế nào?", answer=True)
        assert "LEGAL_CONCEPT" in modules.gbc_rag.QUESTION_ENTITY_TYPES
    assert trace["plan"]["query_type"] == "simple"
    assert trace["answer"] == "Học phí thu theo tín chỉ."
    step = trace["iterations"][0]
    a2 = f"node:{DOC}:reg:chapter_1:article_2"
    assert step["entityMap"] and step["retrievalSectionIds"]
    assert f"{a2}:clause_1" in ordered_node_ids(trace)
    assert [kind for kind, _ in client.sent] == ["json", "json", "json", "text"]
    case = {"evidence": [{"nodeId": f"{a2}:clause_1"}]}
    found = scope_diagnostics(case, trace, data)
    assert found["goldViaEntityLink"] == 1.0 and found["goldInScope"] == 1.0
    assert found["goldInContext"] == 1.0
