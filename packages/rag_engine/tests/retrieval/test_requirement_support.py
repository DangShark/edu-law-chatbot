import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.retrieval.requirement_support import (
    RequirementPlanner,
    SupportSelector,
    parse_requirement_plan,
    select_support,
)

QUESTION = "My cohort is 2023; only check the graduation condition."


def plan():
    return {
        "category": "SINGLE_HOP",
        "entities": [],
        "requirements": [
            {
                "query": "Graduation condition",
                "questionAnchor": "only check the graduation condition",
            }
        ],
    }


def evidence():
    return tuple(
        Evidence(
            node_id=f"n{i}",
            document_id="d",
            text=f"Complete source condition {i}.",
            hierarchy_path=("source",),
            page_start=1,
            page_end=1,
            covered_node_ids=(f"n{i}", f"point{i}"),
            retrieval_methods=(RetrievalMethod.TREE,),
            score=1,
        )
        for i in range(1, 8)
    )


def decision(ids=("E007", "E006")):
    return {
        "assessments": [
            {
                "requirementIndex": 0,
                "documentId": "d",
                "status": "SUPPORTED",
                "qualificationsChecked": True,
                "proofs": [
                    {"evidenceId": i, "quote": f"Complete source condition {int(i[1:])}."}
                    for i in ids
                ],
            }
        ]
    }


def test_question_grounded_requirement_plan_rejects_invented_anchor():
    parsed = parse_requirement_plan(json.dumps(plan()), QUESTION)
    assert parsed.requirements[0].query == "Graduation condition"
    assert parsed.subqueries == [r.query for r in parsed.requirements]
    assert "subqueries" not in plan()
    bad = plan()
    bad["requirements"][0]["questionAnchor"] = "invented question"
    with pytest.raises(ValueError, match="anchor"):
        parse_requirement_plan(json.dumps(bad), QUESTION)


def test_and_proof_group_moves_intact_in_original_order_without_dropping_context():
    original = evidence()
    result = select_support(
        original, parse_requirement_plan(json.dumps(plan()), QUESTION), ("d",), decision()
    )
    assert result.status == "APPLIED"
    assert [e.node_id for e in result.evidence[:2]] == ["n6", "n7"]
    assert {e.node_id: e.model_dump() for e in result.evidence} == {
        e.node_id: e.model_dump() for e in original
    }


@pytest.mark.parametrize("mutation", ["quote", "id", "doc", "duplicate", "missing", "checked"])
def test_invalid_or_incomplete_support_never_changes_order(mutation):
    value = decision()
    entry = value["assessments"][0]
    if mutation == "quote":
        entry["proofs"][0]["quote"] = "unseen fabricated condition"
    elif mutation == "id":
        entry["proofs"][0]["evidenceId"] = "unknown"
    elif mutation == "doc":
        entry["documentId"] = "other"
    elif mutation == "duplicate":
        entry["proofs"].append(entry["proofs"][0])
    elif mutation == "missing":
        entry.update(status="MISSING", proofs=[])
    else:
        entry["qualificationsChecked"] = False
    result = select_support(
        evidence(), parse_requirement_plan(json.dumps(plan()), QUESTION), ("d",), value
    )
    assert result.status != "APPLIED"
    assert result.evidence == evidence()


def test_union_over_five_and_missing_requested_document_keep_baseline():
    parsed = parse_requirement_plan(json.dumps(plan()), QUESTION)
    assert (
        select_support(
            evidence(), parsed, ("d",), decision(tuple(f"E{i:03}" for i in range(1, 7)))
        ).status
        == "OVER_FIVE"
    )
    assert (
        select_support(evidence(), parsed, ("d", "other"), decision()).status == "INVALID_SUPPORT"
    )


def test_calls_are_role_isolated_and_schema_failure_is_explicit_fallback():
    provider = FakeJsonChatProvider(
        model="fixture", responses=[json.dumps(plan()), json.dumps(decision())]
    )
    planner = RequirementPlanner(provider)
    parsed = asyncio.run(planner.plan(QUESTION))
    result = asyncio.run(SupportSelector(provider).select(QUESTION, parsed, evidence(), ("d",)))
    assert result.status == "APPLIED"
    assert len(provider.calls) == 2
    assert len(provider.calls[1]) == 2
    assert "assessments" in provider.calls[1][0].content
    bad = FakeJsonChatProvider(model="fixture", responses=["not JSON"])
    result = asyncio.run(SupportSelector(bad).select(QUESTION, parsed, evidence(), ("d",)))
    assert result.status == "INVALID_SUPPORT"
    assert result.evidence == evidence()


def test_production_book_branch_uses_requirements_and_records_support(monkeypatch):
    provider = FakeJsonChatProvider(
        model="fixture", responses=[json.dumps(plan()), json.dumps(decision())]
    )
    operators = SimpleNamespace(
        embeddings=SimpleNamespace(encode_queries=lambda _: None),
        retrieve=lambda *a, **k: {"rankedNodeIds": [e.node_id for e in evidence()]},
    )
    retriever = HierarchicalRAGRetriever(
        operators, RequirementPlanner(provider), support_selector=SupportSelector(provider)
    )
    monkeypatch.setattr(retriever, "evidence_for_result", lambda _: evidence())
    result = asyncio.run(
        retriever.retrieve_prepared(RetrievalRequest(question=QUESTION, document_ids=("d",)))
    )
    assert [e.node_id for e in result.evidence[:2]] == ["n6", "n7"]
    assert result.diagnostics["requirementSupport"]["status"] == "APPLIED"
    assert not result.diagnostics["requirementSupport"]["gapRetrievalExecuted"]
    assert result.diagnostics["validatedPlan"]["requirements"] == plan()["requirements"]
