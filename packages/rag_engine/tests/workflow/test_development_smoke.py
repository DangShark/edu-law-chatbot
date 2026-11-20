import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

import httpx
import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.workflow.development_smoke import InferenceBudget, bounded_providers


def test_counter_blocks_before_41_even_concurrent(tmp_path: Path) -> None:
    budget = InferenceBudget(tmp_path / "run")

    def attempt(_: int) -> bool:
        try:
            budget.reserve("decision", "schema", "input")
        except ProviderRequestError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=8) as workers:
        assert sum(workers.map(attempt, range(55))) == 40
    assert budget.attempt_count == 40
    assert len((tmp_path / "run/attempts.jsonl").read_text().splitlines()) == 40


def test_existing_directory_cannot_reset_budget(tmp_path: Path) -> None:
    InferenceBudget(tmp_path / "run")
    with pytest.raises(FileExistsError):
        InferenceBudget(tmp_path / "run")


@pytest.mark.parametrize("status", [200, 503])
def test_all_roles_share_guard_and_never_log_key_or_messages(tmp_path: Path, status: int) -> None:
    key = "fake-only-credential"
    calls = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            status,
            json={
                "choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": "stop"}],
                "model": "qwen3-5-4b",
            },
        )

    settings = EmpirioLabsChatSettings.from_mapping({"EMPIRIOLABS_API_KEY": key})
    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        original = EmpirioLabsChatClient(settings, http)
        providers = QueryProviders(*([original] * 6), resources=ExitStack())
        budget = InferenceBudget(tmp_path / "run")
        wrapped = bounded_providers(providers, budget)
        messages = [ChatMessage(role="user", content="private-question")]
        if status == 503:
            with pytest.raises(ProviderRequestError):
                wrapped.decision.complete_json(messages)
            with pytest.raises(ProviderRequestError):
                wrapped.deep.complete_json(messages)
            assert len(calls) == budget.attempt_count == 1
        else:
            roles = [
                wrapped.decision,
                wrapped.planner,
                wrapped.fast,
                wrapped.deep,
                wrapped.rerank,
                wrapped.support,
            ]
            for index in range(40):
                assert json.loads(roles[index % 6].complete_json(messages)) == {"ok": True}
            with pytest.raises(ProviderRequestError):
                wrapped.fast.complete_json(messages)
            assert len(calls) == budget.attempt_count == 40
        receipt = (tmp_path / "run/attempts.jsonl").read_text()
        assert key not in receipt and "private-question" not in receipt
        assert "https://" not in receipt


def test_runtime_rejects_scope_and_features_before_provider(tmp_path: Path, monkeypatch) -> None:
    from edu_law_rag.workflow.development_smoke_runtime import build_smoke_runtime

    def forbidden(*args, **kwargs):
        pytest.fail("provider created before preflight")

    monkeypatch.setattr(
        "edu_law_rag.workflow.development_smoke_runtime.build_query_providers", forbidden
    )
    with pytest.raises(ValueError):
        build_smoke_runtime(tmp_path, {}, tmp_path / "outside")
    with pytest.raises(ValueError):
        build_smoke_runtime(
            tmp_path, {"WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE"}, tmp_path / "tmp/run"
        )
    with pytest.raises(ValueError):
        build_smoke_runtime(
            tmp_path,
            {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "HIERARCHICAL_RAG_SUPPORT_MODE": "ENABLED"},
            tmp_path / "tmp/run",
        )


def test_private_run_saved_without_exposing_snapshot_in_response(tmp_path: Path) -> None:
    import asyncio

    from edu_law_rag.workflow.contracts import ErrorResponse, QuestionContext
    from edu_law_rag.workflow.development_smoke_runtime import AuditedWorkflow
    from edu_law_rag.workflow.engine import WorkflowRun

    response = ErrorResponse(request_id="id", code="PROVIDER_TIMEOUT", message="Safe failure")

    class Workflow:
        async def run(self, question, context, *, request_id):
            return WorkflowRun(response=response)

    workflow = AuditedWorkflow(Workflow(), tmp_path)
    assert (
        asyncio.run(workflow.answer("private test", QuestionContext(), request_id="id")) is response
    )
    records = list(tmp_path.glob("workflow-*.json"))
    assert len(records) == 1
    saved = json.loads(records[0].read_text(encoding="utf-8"))
    assert saved["question"] == "private test"
    assert saved["run"]["response"]["type"] == "ERROR"
    assert "context_snapshots" not in response.model_dump(mode="json")
