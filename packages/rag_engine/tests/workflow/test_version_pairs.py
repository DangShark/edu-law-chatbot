"""ADR-0111 EDIFF_PAIRS_V1: version counterparts and versionDiff rows for COMPARE questions only."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.retriever import (
    HierarchicalRAGRetriever,
    PreparedRetrieval,
)
from edu_law_rag.retrieval.hierarchical_rag.structure import StructureContext
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.answer_augmentation import (
    AnswerAugmentation,
    HierarchicalRAGAnswerProfile,
)
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "retrieval"))
from bookindex_fixture import NEW, OLD, build_graph, build_tree, nid  # noqa: E402

OLD_GPA, NEW_GPA = nid(OLD, "article_10", "clause_1"), nid(NEW, "article_10", "clause_1")
COMPARE = "So sánh điều kiện tốt nghiệp giữa quy chế 2014 và 2022."


class Sources:
    def __init__(self, tree: TreeIndex) -> None:
        self.tree = tree

    def resolve(self, node_id: str) -> CitationMetadata:
        node = self.tree.nodes[node_id]
        return CitationMetadata(node_id=node_id, document_id=node.document_id,
                                document_number="n", document_title="t", hierarchy_path=node.path,
                                excerpt=node.text, canonical_path="p", canonical_page_start=1,
                                canonical_page_end=1, covered_node_ids=(node_id,))

    def article_for(self, node_id: str) -> str | None:
        return None


def ev(node_id: str) -> Evidence:
    return Evidence(node_id=node_id, covered_node_ids=(node_id,), document_id=node_id.split(":")[1],
                    text="t", hierarchy_path=(node_id,), page_start=1, page_end=1, score=1.0,
                    retrieval_methods=(RetrievalMethod.DENSE,))


class FixedHierarchicalRAG(HierarchicalRAGRetriever):
    def __init__(self, evidence: tuple[Evidence, ...]) -> None:  # no planner/index needed
        self.evidence = evidence

    async def retrieve_prepared(self, request: RetrievalRequest) -> PreparedRetrieval:
        return PreparedRetrieval(self.evidence, tuple(e.node_id for e in self.evidence), 0,
                                 "MULTI_HOP", {})


def _workflow(pairs: bool, evidence: tuple[Evidence, ...],
              profile: HierarchicalRAGAnswerProfile = HierarchicalRAGAnswerProfile.PLAN_SOLVE_V1
              ) -> AdaptiveWorkflow:
    tree = build_tree()
    context = StructureContext(tree, Sources(tree), build_graph()) if pairs else None
    return AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[]),
                            retriever=FixedHierarchicalRAG(evidence), sources=Sources(tree),
                            hierarchical_rag_answer_profile=profile, version_pairs=context)


def _ids(workflow: AdaptiveWorkflow, question: str) -> list[str]:
    run = asyncio.run(workflow.retrieve(question, QuestionContext(), request_id="r",
                                        hierarchical_rag_only=True))
    return [item.node_id for item in run.evidence]


def test_off_by_default_keeps_the_retrieved_evidence() -> None:
    assert _ids(_workflow(False, (ev(NEW_GPA),)), COMPARE) == [NEW_GPA]


def test_compare_question_gets_the_missing_regulation_counterpart() -> None:
    assert _ids(_workflow(True, (ev(NEW_GPA),)), COMPARE) == [NEW_GPA, OLD_GPA]


@pytest.mark.parametrize("question", [
    "Theo quy chế 2022, điều kiện tốt nghiệp là gì?",  # APPLY
    "Điều kiện tốt nghiệp là gì?",  # UNRESOLVED: all three regulations, not a comparison
])
def test_non_comparison_questions_are_not_paired(question: str) -> None:
    assert _ids(_workflow(True, (ev(NEW_GPA),)), question) == [NEW_GPA]


def test_augmentation_sends_only_version_pairs_for_compare() -> None:
    workflow = _workflow(True, ())
    evidence = (ev(OLD_GPA), ev(NEW_GPA))
    options = workflow._augmentation_options(Route.HIERARCHICAL_RAG, evidence, COMPARE,
                                             compare_documents=(OLD, NEW))
    assert options["augmentation"] == AnswerAugmentation(plan_solve=True, rule_graph=True)
    assert options["rule_context"] == {"versionDiff": [
        {"older": "E1 (2014)", "newer": "E2 (2022)", "change": "UNCHANGED"}]}
    plain = workflow._augmentation_options(Route.HIERARCHICAL_RAG, evidence, COMPARE)
    assert plain == {"augmentation": AnswerAugmentation(plan_solve=True)}
    assert workflow._augmentation_options(Route.HYBRID_RAG, evidence, COMPARE,
                                          compare_documents=(OLD, NEW)) == {}


def test_pairs_need_a_rule_graph() -> None:
    tree = build_tree()
    with pytest.raises(ValueError, match="Legal Rule Graph"):
        AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[]),
                         retriever=FixedHierarchicalRAG(()), sources=Sources(tree),
                         version_pairs=StructureContext(tree, Sources(tree)))
