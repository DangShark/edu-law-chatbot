"""T153C wiring: router V5 and the STRUCTURED_V1 HierarchicalRAG evidence step (ADR-0107)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag import structure as st
from edu_law_rag.retrieval.hierarchical_rag.retriever import (
    HierarchicalRAGRetriever,
    PreparedRetrieval,
)
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex, TreeNode
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route, RouteReason
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.routing import RouterProfile, RoutingAgent
from test_grounded import FakeSources

NEW = "vnu_qd_3626_2022"


def nid(*parts: str) -> str:
    return ":".join(("node", NEW, "attached_regulation", *parts))


def build_tree() -> TreeIndex:
    rows = [(("chapter_viii",), "CHAPTER", None, "Chương VIII **CÔNG NHẬN TỐT NGHIỆP**"),
            (("article_41",), "ARTICLE", None, "Điều 41. Xử lý học vụ"),
            (("article_41", "clause_2"), "CLAUSE", nid("article_41"), "2. Buộc thôi học"),
            (("article_43",), "ARTICLE", nid("chapter_viii"), "Điều 43. Điều kiện tốt nghiệp"),
            (("article_44",), "ARTICLE", nid("chapter_viii"), "Điều 44. Quyền hạn cấp bằng")]
    nodes = {nid(*parts): TreeNode(nid(*parts), NEW, kind, parent, order, (NEW, *parts), text)
             for order, (parts, kind, parent, text) in enumerate(rows)}
    return TreeIndex(nodes, "0" * 64)


class Sources:
    def __init__(self, tree: TreeIndex) -> None:
        self.tree = tree

    def resolve(self, node_id: str) -> CitationMetadata:
        node = self.tree.nodes[node_id]
        return CitationMetadata(node_id=node_id, document_id=NEW, document_number="n",
                                document_title="t", hierarchy_path=node.path, excerpt=node.text,
                                canonical_path="p", canonical_page_start=1, canonical_page_end=1,
                                covered_node_ids=tuple(self.tree.subtree(node_id)))

    def article_for(self, node_id: str) -> str | None:
        return node_id if self.tree.nodes[node_id].node_type == "ARTICLE" else None


def ev(node_id: str) -> Evidence:
    return Evidence(node_id=node_id, covered_node_ids=(node_id,), document_id=NEW, text="t",
                    hierarchy_path=(NEW,), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


HYBRID = json.dumps({"route": "HYBRID_RAG", "confidence": 0.9, "reason": "DIRECT_PROVISION"})
STRUCTURE_QUESTION = "Ở Quy chế 2022, chương công nhận tốt nghiệp gồm những điều nào?"


def route(profile: RouterProfile, question: str) -> Any:
    provider = FakeJsonChatProvider(model="fake", responses=(HYBRID,))
    return asyncio.run(RoutingAgent(provider, profile=profile).route(question, QuestionContext()))


def test_v5_sends_structure_and_enumeration_questions_to_hierarchical_rag_only() -> None:
    decision = route(RouterProfile.V5, STRUCTURE_QUESTION)
    assert decision.route is Route.HIERARCHICAL_RAG
    assert decision.reason is RouteReason.STRUCTURAL_CONTEXT
    listed = route(RouterProfile.V5, "Theo Quy chế 2022, những trường hợp nào bị điểm F?")
    assert listed.route is Route.HIERARCHICAL_RAG
    assert route(RouterProfile.V5, "Học kỳ phụ kéo dài bao lâu?").route is Route.HYBRID_RAG
    assert route(RouterProfile.V4, STRUCTURE_QUESTION).route is Route.HYBRID_RAG


class StubHierarchicalRAG(HierarchicalRAGRetriever):
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:
        self._stub = evidence

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        return PreparedRetrieval(self._stub, tuple(e.node_id for e in self._stub), 0,
                                 "SINGLE_HOP", {})


def hierarchical_rag_evidence(structure: st.StructureContext | None) -> list[str]:
    hits = (ev(nid("article_41", "clause_2")),)
    workflow = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="fake", responses=()),
                                retriever=StubHierarchicalRAG(hits), sources=FakeSources(),
                                hierarchical_rag_structure=structure)
    result = asyncio.run(workflow.retrieve(STRUCTURE_QUESTION, QuestionContext(),
                                           request_id="t153c", hierarchical_rag_only=True))
    return [e.node_id for e in result.evidence]


def test_engine_applies_structure_on_the_hierarchical_rag_path_only_when_configured() -> None:
    tree = build_tree()
    context = st.StructureContext(tree, Sources(tree))
    assert hierarchical_rag_evidence(None) == [nid("article_41", "clause_2")]
    assert hierarchical_rag_evidence(context)[:2] == [nid("article_43"), nid("article_44")]


def test_runtime_rejects_an_unknown_structure_profile(tmp_path: Any) -> None:
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    with pytest.raises(ProviderSettingsError, match="STRUCTURE_PROFILE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_HIERARCHICAL_RAG_STRUCTURE_PROFILE": "NOPE"})
    assert (
        st.HierarchicalRAGStructureProfile("STRUCTURED_V1")
        is st.HierarchicalRAGStructureProfile.STRUCTURED_V1
    )
