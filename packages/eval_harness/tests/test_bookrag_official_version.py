import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from edu_law_eval import bookrag_official_index as official_index
from edu_law_eval.bookrag_official_runtime import (
    CachedEmbedder,
    CallGate,
    OfficialLLM,
    load_official,
    ordered_node_ids,
)
from edu_law_eval.bookrag_official_version import (
    Counterpart,
    Rung,
    VersionAwareOfficialBookRAG,
    counterparts,
    labeled_index,
    load_alignments,
    version_label,
)

CHECKOUT = Path("D:/BookRAG")
Q2014, Q2022 = "vnu_qd_5115_2014", "vnu_qd_3626_2022"
NUMBER = {Q2014: "5115/QĐ-ĐHQGHN", Q2022: "3626/QĐ-ĐHQGHN"}
FEE_TEXT = {Q2014: "1. Học phí thu theo tín chỉ.", Q2022: "1. Học phí thu theo năm học."}


def _node(document: str, suffix: str, node_type: str, parent: str | None, order: int,
          text: str) -> dict[str, Any]:
    node_id = f"node:{document}{suffix}"
    path = [NUMBER[document], *[part for part in suffix.split(":") if part]]
    return {"nodeId": node_id, "nodeType": node_type, "parentNodeId": parent, "order": order,
            "normalizedText": text, "hierarchyPath": path,
            "provenance": {"canonicalPageStart": 2}}


def fee(document: str) -> str:
    return f"node:{document}:reg:chapter_1:article_2:clause_1"


def citation_tree() -> dict[str, Any]:
    documents = []
    for document in (Q2014, Q2022):
        root = f"node:{document}"
        documents.append({"documentId": document, "nodes": [
            _node(document, "", "DOCUMENT", None, 0, "Quy chế đào tạo"),
            _node(document, ":reg", "DOCUMENT_PART", root, 1, "Quy chế đính kèm"),
            _node(document, ":reg:chapter_1", "CHAPTER", f"{root}:reg", 1, "Chương I"),
            _node(document, ":reg:chapter_1:article_1", "ARTICLE", f"{root}:reg:chapter_1", 1,
                  "Điều 1. Phạm vi"),
            _node(document, ":reg:chapter_1:article_1:clause_1", "CLAUSE",
                  f"{root}:reg:chapter_1:article_1", 1, "1. Quy chế áp dụng cho sinh viên."),
            _node(document, ":reg:chapter_1:article_2", "ARTICLE", f"{root}:reg:chapter_1", 2,
                  "Điều 2. Học phí"),
            _node(document, ":reg:chapter_1:article_2:clause_1", "CLAUSE",
                  f"{root}:reg:chapter_1:article_2", 1, FEE_TEXT[document]),
        ]})
    return {"documents": documents}


def index(documents: tuple[str, ...] = (Q2014, Q2022)) -> official_index.OfficialIndexData:
    tree = official_index.build_tree(citation_tree())
    graph = {"nodes": [{"id": "e1", "name": "học phí", "entity_type": "LEGAL_CONCEPT",
                        "description": ""}], "edges": []}
    mapping = {"graphToTree": {"e1": [fee(document) for document in documents]}}
    return official_index.graph_v2_index(tree, graph, mapping, name="g")


ALIGNMENTS = {fee(Q2014): (Counterpart(fee(Q2022), "MODIFIED"),),
              fee(Q2022): (Counterpart(fee(Q2014), "MODIFIED"),)}


def test_version_label_names_regulation_and_location() -> None:
    node = next(n for n in index().nodes if n.node_id == fee(Q2014))
    assert version_label(node) == (
        "[Quy chế 2014 – 5115/QĐ-ĐHQGHN] reg › chapter_1 › article_2 › clause_1")
    labeled = labeled_index(index())
    assert labeled.nodes[0].content == index().nodes[0].content  # synthetic root unchanged
    documents = [n.content for n in labeled.nodes if n.content.endswith("Quy chế đào tạo")]
    assert documents[0].startswith("[Quy chế 2014") and documents[1].startswith("[Quy chế 2022")


def test_load_alignments_is_symmetric(tmp_path: Path) -> None:
    (tmp_path / "graph.json").write_text(json.dumps({"edges": [
        {"source": fee(Q2014), "target": fee(Q2022), "relation": "CORRESPONDS_TO",
         "changeType": "MODIFIED"},
        {"source": "x", "target": "y", "relation": "ABOUT"}]}), "utf-8")
    assert load_alignments(tmp_path) == ALIGNMENTS


def test_counterparts_use_nearest_aligned_ancestor_inside_question_scope() -> None:
    data = index()
    by_index = {n.index_id: n for n in data.nodes}
    parent_of = {n.node_id: by_index[n.parent_id].node_id for n in data.nodes
                 if n.node_id and n.parent_id is not None}
    document_of = {n.node_id: n.document_id for n in data.nodes if n.node_id}
    article_alignments = {f"node:{Q2014}:reg:chapter_1:article_2": (
        Counterpart(f"node:{Q2022}:reg:chapter_1:article_2", "UNCHANGED"),)}
    found = counterparts(fee(Q2014), parent_of=parent_of, document_of=document_of,
                         alignments=article_alignments, documents=(Q2014, Q2022))
    assert found == (Counterpart(f"node:{Q2022}:reg:chapter_1:article_2", "UNCHANGED"),)
    assert counterparts(fee(Q2014), parent_of=parent_of, document_of=document_of,
                        alignments=ALIGNMENTS, documents=(Q2014,)) == ()


def test_ediff_rung_requires_alignments() -> None:
    with pytest.raises(ValueError, match="alignments"):
        VersionAwareOfficialBookRAG(None, index(), rung=Rung.EDIFF)


class _Client:
    def __init__(self, responses: list[str]) -> None:
        self.responses, self.sent = list(responses), []

    def complete_json(self, messages: Any) -> str:
        self.sent.append(("json", messages))
        return self.responses.pop(0)

    def complete_text(self, messages: Any) -> str:
        self.sent.append(("text", messages))
        return self.responses.pop(0)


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


def _vectors(texts: Any) -> list[list[float]]:
    out = []
    for text in texts:
        vector = np.zeros(16, np.float32)
        for token in text.lower().split():
            vector[hash(token) % 16] += 1.0
        out.append((vector / (np.linalg.norm(vector) or 1.0)).tolist())
    return out


def _responses() -> list[str]:
    entity = json.dumps({"entities": [{"entity_name": "học phí",
                                       "entity_type": "LEGAL_CONCEPT"}]})
    return ['{"query_type": "simple"}', entity,
            '{"supplementary_ids": [], "explanation": "Không cần thêm."}', "Trả lời."]


def _run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, data: official_index.OfficialIndexData,
         rung: Rung, question: str) -> tuple[dict[str, Any], _Client]:
    tiktoken = pytest.importorskip("tiktoken")
    encoder = SimpleNamespace(encode=lambda text, **_: text.split())
    monkeypatch.setattr(tiktoken, "get_encoding", lambda _name: encoder)  # no network
    client = _Client(_responses())
    gate = CallGate(tmp_path / f"{rung.name}.jsonl", client, cap=20, case_cap=20)
    with load_official(CHECKOUT) as modules:
        arm = VersionAwareOfficialBookRAG(
            modules, data, rung=rung, alignments=ALIGNMENTS, llm=OfficialLLM(gate),
            embedder=CachedEmbedder(_vectors), reranker=_Reranker(),
            variant="standard", select_depth=official_index.ARTICLE_SELECT_DEPTH,
            workdir=tmp_path / rung.name, topk=4)
        gate.begin_case("c")
        trace = arm.run_case(question, answer=True)
    return trace, client


needs_checkout = pytest.mark.skipif(not (CHECKOUT / "Core/rag/gbc_rag.py").is_file(),
                                    reason="official BookRAG checkout not available")


@needs_checkout
def test_mask_keeps_a_named_regulation_question_inside_its_regulation(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    question = "Theo quy chế 2014, học phí thu như thế nào?"
    labeled, _ = _run(tmp_path, monkeypatch, index(), Rung.LABELED, question)
    assert {node.split(":")[1] for node in ordered_node_ids(labeled)} == {Q2014, Q2022}
    masked, client = _run(tmp_path, monkeypatch, index(), Rung.VMASK, question)
    assert {node.split(":")[1] for node in ordered_node_ids(masked)} == {Q2014}
    assert fee(Q2014) in ordered_node_ids(masked)
    assert masked["versionPlan"] == {"mode": "APPLY", "documents": [Q2014], "rung": "VMASK"}
    assert masked["iterations"][0]["versionDocuments"] == [Q2014]
    section_prompt = client.sent[2][1][-1].content
    assert "Quy chế 2022" not in section_prompt and "[Quy chế 2014" in section_prompt


@needs_checkout
def test_ediff_appends_labeled_counterpart_for_compare_question(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    question = "So sánh học phí giữa quy chế 2014 và 2022."
    trace, client = _run(tmp_path, monkeypatch, index(documents=(Q2014,)), Rung.EDIFF, question)
    step = trace["iterations"][0]
    assert step["ediffNodeIds"] == [fee(Q2022)]
    assert ordered_node_ids(trace)[-1] == fee(Q2022)
    answer_prompt = client.sent[-1][1][-1].content
    assert "[Đối chiếu phiên bản – MODIFIED so với [Quy chế 2014" in answer_prompt
    assert "Học phí thu theo năm học." in answer_prompt
