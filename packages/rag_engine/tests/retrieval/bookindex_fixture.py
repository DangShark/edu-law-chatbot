"""Small two-regulation Tree + Legal Rule Graph used by the BookIndex v3 tests (ADR-0109)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex
from edu_law_rag.retrieval.hierarchical_rag.concept_linking import ConceptLinker
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.rule_graph.contracts import (
    ConceptVocabulary,
    ReferenceEdge,
    RuleCard,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex, TreeNode

OLD, NEW = "vnu_qd_5115_2014", "vnu_qd_3626_2022"
PROVENANCE = {"model": "m", "promptSha256": "0" * 64, "responseSha256": "1" * 64,
              "ledgerId": "t:1"}
ROWS = (
    (("chapter_i",), "CHAPTER", None, "Chương I **TỐT NGHIỆP**"),
    (("article_10",), "ARTICLE", ("chapter_i",), "Điều 10. Điều kiện tốt nghiệp"),
    (("article_10", "clause_1"), "CLAUSE", ("article_10",),
     "1. Sinh viên có điểm trung bình chung tích lũy từ 2,00 được xét tốt nghiệp."),
    (("article_10", "clause_2"), "CLAUSE", ("article_10",),
     "2. Trường hợp chưa đạt thì thực hiện theo khoản 1 Điều 11."),
    (("chapter_ii",), "CHAPTER", None, "Chương II **HỌC TẬP**"),
    (("article_11",), "ARTICLE", ("chapter_ii",), "Điều 11. Học lại"),
    (("article_11", "clause_1"), "CLAUSE", ("article_11",),
     "1. Sinh viên phải học lại học phần bị điểm F."),
    (("article_12",), "ARTICLE", ("chapter_ii",), "Điều 12. Nghỉ học tạm thời"),
)


def nid(doc: str, *parts: str) -> str:
    return ":".join(("node", doc, "attached_regulation", *parts))


def build_tree() -> TreeIndex:
    nodes: dict[str, TreeNode] = {}
    for doc in (OLD, NEW):
        for order, (parts, kind, parent, text) in enumerate(ROWS):
            node_id = nid(doc, *parts)
            nodes[node_id] = TreeNode(node_id, doc, kind, nid(doc, *parent) if parent else None,
                                      order, (doc, *parts), text)
    return TreeIndex(nodes, "0" * 64)


def _quote(node: str, text: str) -> dict[str, Any]:
    return {"nodeId": node, "text": text, "start": 0, "end": len(text)}


def _rule(doc: str, parts: tuple[str, ...], about: list[str], n: int = 1) -> RuleCard:
    node = nid(doc, *parts)
    return RuleCard.model_validate({
        "ruleId": f"rule:{node}:r{n}", "provision": {"nodeId": node, "documentId": doc},
        "familyNodeId": node, "ruleType": "CONDITION", "statement": _quote(node, "x"),
        "about": about, "subject": {"conceptIds": ["student"], "quote": _quote(node, "Sinh viên")},
        "provenance": PROVENANCE})


def build_graph() -> RuleGraph:
    vocabulary = ConceptVocabulary.model_validate({"concepts": [
        {"conceptId": "cumulative_gpa", "label": "điểm trung bình chung tích lũy",
         "aliases": ["GPA tích lũy"], "category": "METRIC"},
        {"conceptId": "retake", "label": "học lại", "category": "PROCESS"},
        {"conceptId": "grade_f", "label": "điểm F", "category": "METRIC"},
        {"conceptId": "score", "label": "điểm", "category": "METRIC"},
        {"conceptId": "student", "label": "sinh viên", "category": "ACTOR", "stop": True},
    ]})
    rules: dict[str, list[RuleCard]] = {}
    for doc in (OLD, NEW):
        for card in (_rule(doc, ("article_10", "clause_1"), ["cumulative_gpa"]),
                     _rule(doc, ("article_11", "clause_1"), ["retake", "grade_f"])):
            rules.setdefault(card.provision.node_id, []).append(card)
    source, target = nid(NEW, "article_10", "clause_2"), nid(NEW, "article_11", "clause_1")
    reference = ReferenceEdge.model_validate({
        "edgeId": "ref1", "relation": "REFERS_TO",
        "source": {"nodeId": source, "documentId": NEW},
        "target": {"nodeId": target, "documentId": NEW}, "quote": _quote(source, "khoản 1"),
        "resolution": "EXPLICIT_SAME_DOCUMENT", "provenance": PROVENANCE})
    alignment = VersionAlignment.model_validate({
        "alignmentId": "al1", "level": "CLAUSE",
        "older": {"nodeId": nid(OLD, "article_10", "clause_1"), "documentId": OLD},
        "newer": {"nodeId": nid(NEW, "article_10", "clause_1"), "documentId": NEW},
        "changeType": "UNCHANGED", "candidateSource": "t", "provenance": PROVENANCE})
    references = {source: (reference,), target: (reference,)}
    alignments = {alignment.older.node_id: (alignment,), alignment.newer.node_id: (alignment,)}
    return RuleGraph("lrg-test", vocabulary, {k: tuple(v) for k, v in rules.items()},
                     references, alignments)


def build_index() -> BookIndex:
    return BookIndex(build_tree(), build_graph())


def build_base(tree: TreeIndex) -> PaperStyleRetriever:
    records: dict[str, Any] = {}
    for node in tree.nodes.values():
        records[node.node_id] = {
            "node_id": node.node_id, "document_id": node.document_id,
            "node_type": node.node_type, "parent_node_id": node.parent_id,
            "source_text": node.text, "hierarchy_path": list(node.path), "order": node.order,
            "provenance": {"canonical_page_start": 1, "canonical_page_end": 1},
        }
    allowed = {key for key, node in tree.nodes.items()
               if node.node_type in {"ARTICLE", "CLAUSE", "POINT"}}
    embeddings = SimpleNamespace(
        matrix=lambda collection, ids: np.ones((len(ids), 1)),
        vector=lambda collection, item: np.ones(1), manifest={"fixture": True},
        encode_queries=lambda texts: None)
    bundle = {"entities": {}, "mapping": {}, "edges": []}
    return PaperStyleRetriever(records, allowed, bundle, embeddings)


def build_linker(index: BookIndex) -> ConceptLinker:
    return ConceptLinker(index.graph.vocabulary.concepts)
