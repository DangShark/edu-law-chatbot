"""T153 STRUCTURED_V1: deterministic structure operators of the HierarchicalRAG branch
(ADR-0107)."""

from __future__ import annotations

from typing import Any

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.hierarchical_rag import structure as st
from edu_law_rag.retrieval.rule_graph.contracts import (
    Concept,
    ConceptVocabulary,
    ReferenceEdge,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex, TreeNode
from edu_law_rag.retrieval.sources import CitationMetadata

OLD, NEW = "vnu_qd_5115_2014", "vnu_qd_3626_2022"
PROVENANCE = {"model": "m", "promptSha256": "0" * 64, "responseSha256": "1" * 64,
              "ledgerId": "t:1"}


def nid(doc: str, *parts: str) -> str:
    return ":".join(("node", doc, "attached_regulation", *parts))


def build_tree() -> TreeIndex:
    nodes: dict[str, TreeNode] = {}

    def add(doc: str, parts: tuple[str, ...], kind: str, parent: str | None, order: int,
            text: str) -> str:
        node_id = nid(doc, *parts)
        nodes[node_id] = TreeNode(node_id, doc, kind, parent, order, (doc, *parts), text)
        return node_id

    for doc in (OLD, NEW):
        c1 = add(doc, ("chapter_vii",), "CHAPTER", None, 1, "Chương VII **ĐÁNH GIÁ KẾT QUẢ**")
        c2 = add(doc, ("chapter_viii",), "CHAPTER", None, 2, "Chương VIII **CÔNG NHẬN TỐT NGHIỆP**")
        a41 = add(doc, ("article_41",), "ARTICLE", c1, 3, "Điều 41. Xử lý học vụ")
        for k in (1, 2, 3):
            add(doc, ("article_41", f"clause_{k}"), "CLAUSE", a41, 3 + k, f"{k}. Khoản {k} xử lý")
        add(doc, ("article_42",), "ARTICLE", c1, 7, "Điều 42. Xếp loại học lực")
        a43 = add(doc, ("article_43",), "ARTICLE", c2, 8, "Điều 43. Điều kiện tốt nghiệp")
        add(doc, ("article_43", "clause_1"), "CLAUSE", a43, 9, "1. Điều kiện")
        add(doc, ("article_44",), "ARTICLE", c2, 10, "Điều 44. Quyền hạn cấp bằng")
    return TreeIndex(nodes, "0" * 64)


class Sources:
    def __init__(self, tree: TreeIndex, long_articles: set[str] = frozenset()) -> None:
        self.tree, self.long = tree, long_articles

    def resolve(self, node_id: str) -> CitationMetadata:
        node = self.tree.nodes[node_id]
        text = "x" * 4000 if node_id in self.long else node.text
        return CitationMetadata(node_id=node_id, document_id=node.document_id,
                                document_number="n", document_title="t", hierarchy_path=node.path,
                                excerpt=text, canonical_path="p", canonical_page_start=1,
                                canonical_page_end=1,
                                covered_node_ids=tuple(self.tree.subtree(node_id)))

    def article_for(self, node_id: str) -> str | None:
        current = self.tree.nodes.get(node_id)
        while current is not None and current.node_type != "ARTICLE":
            current = self.tree.nodes.get(current.parent_id or "")
        return current.node_id if current is not None else None


def ev(node_id: str, score: float = 1.0) -> Evidence:
    doc = node_id.split(":")[1]
    return Evidence(node_id=node_id, covered_node_ids=(node_id,), document_id=doc, text="t",
                    hierarchy_path=(doc,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=score)


def graph(references: list[dict[str, Any]] = (), alignments: list[dict[str, Any]] = ()
          ) -> RuleGraph:
    refs: dict[str, list[ReferenceEdge]] = {}
    for raw in references:
        edge = ReferenceEdge.model_validate(raw)
        for node in (edge.source.node_id, edge.target.node_id):
            refs.setdefault(node, []).append(edge)
    aligned: dict[str, list[VersionAlignment]] = {}
    for raw in alignments:
        item = VersionAlignment.model_validate(raw)
        for side in (item.older, item.newer):
            if side is not None:
                aligned.setdefault(side.node_id, []).append(item)
    vocabulary = ConceptVocabulary(
        concepts=(Concept(concept_id="c", label="c", category="METRIC"),))
    return RuleGraph("t", vocabulary, {},
                     {k: tuple(v) for k, v in refs.items()},
                     {k: tuple(v) for k, v in aligned.items()})


def test_intents_and_asked_documents_ignore_cohorts() -> None:
    assert st.wants_structure("Chương về tốt nghiệp gồm những điều nào?")
    assert not st.wants_structure("Điều kiện tốt nghiệp là gì?")
    assert st.wants_enumeration("Có những trường hợp nào bị điểm F?")
    assert st.asked_documents("Thay đổi qua các Quy chế 2010, 2014 và 2022?") == (
        "vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022")
    assert st.asked_documents("Em khóa 2014 theo quy chế áp dụng cho khóa em") == ()
    assert st.asked_documents("Theo QĐ 3626 thì sao?") == ("vnu_qd_3626_2022",)


def test_chapter_expand_lists_the_titled_chapter_in_order() -> None:
    tree = build_tree()
    context = st.StructureContext(tree, Sources(tree, {nid(NEW, "article_43")}))
    hits = (ev(nid(NEW, "article_41", "clause_2")), ev(nid(NEW, "article_41", "clause_3")))
    out = st.chapter_expand("Ở Quy chế 2022, chương công nhận tốt nghiệp gồm những điều nào?",
                            hits, context)
    # Long Điều 43 is represented by its first clause; the original hits follow.
    assert [e.node_id for e in out[:2]] == [nid(NEW, "article_43", "clause_1"),
                                            nid(NEW, "article_44")]
    assert out[0].retrieval_methods == (RetrievalMethod.TREE,) and len(out) == 4


def test_chapter_falls_back_to_the_majority_chapter_and_no_intent_is_identity() -> None:
    tree = build_tree()
    context = st.StructureContext(tree, Sources(tree))
    hits = (ev(nid(OLD, "article_41", "clause_1")), ev(nid(OLD, "article_42")))
    out = st.chapter_expand("Phần này gồm những điều nào?", hits, context)
    assert [e.node_id for e in out] == [nid(OLD, "article_41"), nid(OLD, "article_42")]
    assert st.chapter_expand("Điều kiện là gì?", hits, context) == hits


def test_references_and_versions_insert_after_their_source() -> None:
    tree = build_tree()
    src, dst = nid(NEW, "article_41", "clause_2"), nid(NEW, "article_42")
    quote = {"nodeId": src, "text": "2", "start": 0, "end": 1}
    reference = {"edgeId": "r1", "relation": "REFERS_TO",
                 "source": {"nodeId": src, "documentId": NEW},
                 "target": {"nodeId": dst, "documentId": NEW}, "quote": quote,
                 "resolution": "EXPLICIT_SAME_DOCUMENT", "provenance": PROVENANCE}
    older = nid(OLD, "article_43", "clause_1")
    alignment = {"alignmentId": "a1", "level": "CLAUSE",
                 "older": {"nodeId": older, "documentId": OLD},
                 "newer": {"nodeId": nid(NEW, "article_43", "clause_1"), "documentId": NEW},
                 "changeType": "UNCHANGED", "candidateSource": "t", "provenance": PROVENANCE}
    context = st.StructureContext(tree, Sources(tree), graph([reference], [alignment]))
    fillers = tuple(ev(nid(NEW, "article_41", f"clause_{k}")) for k in (1, 3))
    hits = (ev(src), ev(nid(NEW, "article_43", "clause_1")), ev(nid(NEW, "article_44")),
            *fillers, ev(nid(OLD, "article_44")))
    # A referenced provision follows the first window; it never displaces a retrieved unit.
    out = st.follow_references(hits, context)
    assert [e.node_id for e in out[:5]] == [e.node_id for e in hits[:5]]
    assert out[5].node_id == dst
    # 2014 has no unit in the first window: its counterpart fills the last window slot.
    versions = st.align_versions("So sánh Quy chế 2014 và 2022", hits, context)
    assert versions[4].node_id == older and versions[:4] == hits[:4]
    # With both asked regulations already in the window, nothing enters it.
    covered = (*hits[:4], ev(nid(OLD, "article_42")))
    assert st.align_versions("So sánh Quy chế 2014 và 2022", covered, context)[:5] == covered
    assert st.align_versions("Theo Quy chế 2022", hits, context) == hits


def test_diversity_keeps_one_unit_per_article_in_the_window() -> None:
    tree = build_tree()
    sources = Sources(tree)
    hits = tuple(ev(nid(NEW, "article_41", f"clause_{k}")) for k in (1, 2, 3)) + (
        ev(nid(NEW, "article_42")), ev(nid(NEW, "article_44")))
    out = st.diversify_articles("Những trường hợp nào bị xử lý?", hits, sources)
    assert [e.node_id for e in out[:3]] == [nid(NEW, "article_41", "clause_1"),
                                            nid(NEW, "article_42"), nid(NEW, "article_44")]
    assert len(out) == len(hits) and st.diversify_articles("Là gì?", hits, sources) == hits
