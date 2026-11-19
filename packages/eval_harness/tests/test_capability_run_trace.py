"""ADR-0131 (F45.2): the per-case diagnosis row written beside records.jsonl."""

from __future__ import annotations

from types import SimpleNamespace

from edu_law_eval.capability.run_trace import trace_record
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalTraceStep
from edu_law_rag.workflow.contracts import Route, RouteDecision, RouteReason, WorkflowTrace

DOC = "vnu_qd_3626_2022"


def _evidence() -> Evidence:
    return Evidence(
        node_id=f"node:{DOC}:attached_regulation:article_5:clause_2", document_id=DOC,
        text="2. Quy định.", hierarchy_path=("x",), page_start=1, page_end=1,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL), score=1.0,
        trace=(RetrievalTraceStep(method=RetrievalMethod.DENSE, rank=3, score=0.5),
               RetrievalTraceStep(method=RetrievalMethod.LEXICAL, rank=1, score=7.0)))


def test_a_finished_run_gives_router_plan_units_and_tokens() -> None:
    decision = RouteDecision(route=Route.HIERARCHICAL_RAG, confidence=1,
                             reason=RouteReason.MULTI_PROVISION)
    trace = WorkflowTrace(route_decision=decision, initial_route=Route.HIERARCHICAL_RAG,
                          retrieval_plan={"category": "MULTI_HOP", "intent": "APPLY",
                                          "text_seeds": ["f1"]},
                          hierarchical_pack={"packBytes": 9, "units": []},
                          provider_call_count=7, provider_prompt_tokens=9000)
    run = SimpleNamespace(response=SimpleNamespace(route=Route.HIERARCHICAL_RAG, trace=trace))
    row = trace_record("test-001", run, (_evidence(),))

    assert row["route"] == "HIERARCHICAL_RAG"
    assert row["routeDecision"]["reason"] == "MULTI_PROVISION"
    assert row["retrievalPlan"] == {"category": "MULTI_HOP", "intent": "APPLY",
                                    "text_seeds": ["f1"]}
    assert row["units"] == [{"nodeId": _evidence().node_id, "documentId": DOC,
                             "bytes": len("2. Quy định.".encode()), "methods": ["DENSE", "LEXICAL"],
                             "denseRank": 3, "lexicalRank": 1}]
    assert row["hierarchicalPack"] == {"packBytes": 9, "units": []}
    assert (row["providerCalls"], row["promptTokens"]) == (7, 9000)


def test_a_failed_case_still_gets_a_row() -> None:
    assert trace_record("test-002", None) == {"caseId": "test-002", "trace": None}
