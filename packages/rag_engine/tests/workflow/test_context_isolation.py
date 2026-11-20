import asyncio
import json
from contextlib import ExitStack

import httpx
import pytest
from edu_law_rag.providers.remote import QWEN_MODEL, RemoteChatClient, RemoteChatSettings
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.planner import QueryPlanner
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.engine import AdaptiveWorkflow

DOCUMENT = "vnu_qd_3626_2022"


class TurnSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id,
            document_id=DOCUMENT,
            document_number="3626/2022",
            document_title="Quy chế",
            hierarchy_path=("Điều 1",),
            excerpt=f"Điều kiện đăng ký học {node_id} có căn cứ.",
            canonical_path="data/main_data/canonical/test.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


class TurnRetriever:
    def __init__(self, planner: QueryPlanner | None, concurrent: bool) -> None:
        self.planner = planner
        self.concurrent = concurrent
        self.arrived = 0
        self.both_arrived = asyncio.Event()

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        if self.planner is not None:
            plan = await self.planner.plan(request.question)
            assert plan.subqueries == [request.question]
        if self.concurrent:
            self.arrived += 1
            if self.arrived == 2:
                self.both_arrived.set()
            # Both turns reach retrieval before either receives its evidence.
            await asyncio.wait_for(self.both_arrived.wait(), timeout=5)
        marker = "TURN_ALPHA" if "TURN_ALPHA" in request.question else "TURN_BETA"
        source = TurnSources().resolve(marker)
        selected = Evidence(
            node_id=marker,
            document_id=DOCUMENT,
            text=source.excerpt,
            hierarchy_path=source.hierarchy_path,
            page_start=1,
            page_end=1,
            score=1,
            retrieval_methods=(RetrievalMethod.DENSE,),
        )
        if self.planner is None:
            # Extra candidate is retained in the audit but exceeds the configured
            # evidence-byte budget. No role should receive the full candidate pool.
            excluded = selected.model_copy(
                update={
                    "node_id": f"{marker}_EXCLUDED",
                    "text": "UNSELECTED_CANDIDATE " * 2000,
                }
            )
            return selected, excluded
        return (selected,)


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize("concurrent", [False, True])
def test_reused_workflow_isolates_router_planner_generation_verifier_and_repair(
    route: Route,
    concurrent: bool,
) -> None:
    seen: list[tuple[str, str, httpx.Request, dict]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        messages = body["messages"]
        assert [message["role"] for message in messages] == ["system", "user"]
        user = messages[1]["content"]
        marker = "TURN_ALPHA" if "TURN_ALPHA" in user else "TURN_BETA"
        other = "TURN_BETA" if marker == "TURN_ALPHA" else "TURN_ALPHA"
        assert marker in user and other not in json.dumps(body, ensure_ascii=False)
        assert "UNSELECTED_CANDIDATE" not in user
        if not user.startswith("{"):
            role = "planner"
            result = {"category": "SINGLE_HOP", "subqueries": [user], "entities": []}
            data = {"question": user}
        else:
            data = json.loads(user)
            assert data["context"]["period"] == f"FACT_{marker}"
            if "evidence" not in data:
                role = "router"
                result = {"route": route.value, "confidence": 0.9, "reason": "DIRECT_PROVISION"}
            elif "claims" in data:
                role = "verifier"
                # Alpha needs exactly one repair; Beta passes immediately.
                supported = marker != "TURN_ALPHA" or "repaired" in data["claims"][0]["text"]
                result = {
                    "claims": [{"supported": supported}],
                    "complete": True,
                    "applicable": True,
                    "granular": True,
                }
            else:
                role = "repair" if data["repairFeedback"] else "generator"
                suffix = "repaired" if role == "repair" else "initial"
                result = {
                    "sections": [
                        {
                            "questionId": "Q1",
                            "status": "ANSWERED",
                            "claims": [
                                {
                                    "text": f"Điều kiện đăng ký học {marker} {suffix} có căn cứ.",
                                    "references": [{"evidenceId": "E1", "nodeId": marker}],
                                }
                            ],
                        }
                    ]
                }
        seen.append((marker, role, request, data))
        return httpx.Response(
            200,
            json={
                "model": QWEN_MODEL,
                "choices": [
                    {
                        "message": {"content": json.dumps(result, ensure_ascii=False)},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    async def run(decision, fast, deep):
        retriever = TurnRetriever(
            QueryPlanner(decision) if route is Route.HIERARCHICAL_RAG else None,
            concurrent,
        )
        workflow = AdaptiveWorkflow(
            provider=decision,
            reasoning_provider=fast,
            deep_reasoning_provider=deep,
            retriever=retriever,
            hybrid_retriever=retriever,
            sources=TurnSources(),
        )
        async def answer(marker):
            return await workflow.run(
                f"Theo quy chế 2022, điều kiện đăng ký học {marker} là gì?",
                QuestionContext(document_id=DOCUMENT, period=f"FACT_{marker}"),
                request_id=f"workflow-{marker}",
            )

        if concurrent:
            return await asyncio.gather(answer("TURN_ALPHA"), answer("TURN_BETA"))
        return [await answer("TURN_ALPHA"), await answer("TURN_BETA")]

    with ExitStack() as stack:
        adapters = []
        for reserve in (1024, 8192, 16384):
            settings = RemoteChatSettings.from_mapping(
                {
                    "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                    "REMOTE_LLM_TOKEN": "test-only",
                },
                max_tokens=reserve,
            )
            client = stack.enter_context(
                RemoteChatClient(
                    settings,
                    httpx.Client(transport=httpx.MockTransport(handle)),
                )
            )
            adapters.append(AsyncChatAdapter(client))
        results = asyncio.run(run(*adapters))

    for marker, result in zip(("TURN_ALPHA", "TURN_BETA"), results, strict=True):
        assert result.response.type == "ANSWER"
        assert result.audit is not None
        assert result.audit.context.period == f"FACT_{marker}"
        assert result.audit.evidence_ids == (marker,)
        expected_candidates = (
            (marker, f"{marker}_EXCLUDED") if route is Route.HYBRID_RAG else (marker,)
        )
        assert result.audit.candidate_evidence_ids == expected_candidates
        assert result.response.trace.repair_attempted == (marker == "TURN_ALPHA")
        calls = [call for call in seen if call[0] == marker]
        roles = [call[1] for call in calls]
        expected = ["router"] + (["planner"] if route is Route.HIERARCHICAL_RAG else [])
        expected += ["generator", "verifier"]
        if marker == "TURN_ALPHA":
            expected += ["repair", "verifier"]
        assert roles == expected
        assert result.response.trace.provider_call_count == len(calls)
        for _, role, request, data in calls:
            body = json.loads(request.content)
            reserve = 1024 if role in {"router", "planner"} else 8192
            if role == "repair" or (role == "verifier" and "repaired" in data["claims"][0]["text"]):
                reserve = 16384
            assert body["max_tokens"] == reserve
            if role in {"generator", "verifier", "repair"}:
                assert [
                    (item["evidenceId"], item["nodeId"], item["text"]) for item in data["evidence"]
                ] == [
                    ("E1", marker, result.audit.final_evidence[0].text),
                ]
            if role == "generator":
                assert data["previousSections"] is None and data["repairFeedback"] is None
            if role == "repair":
                assert 0 < len(data["repairFeedback"]) <= 500
                assert "initial" in data["previousSections"][0]["claims"][0]["text"]
            if role == "verifier":
                assert data["claims"] and data["citedSources"]
    ids = [request.headers["X-Request-ID"] for _, _, request, _ in seen]
    assert len(set(ids)) == len(ids)
    assert not any(value.startswith("workflow-") for value in ids)
