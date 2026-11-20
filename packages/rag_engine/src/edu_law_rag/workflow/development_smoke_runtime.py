"""Real runtime with private audit artifacts and one bounded inference budget."""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from pydantic import TypeAdapter

from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.contracts import QuestionContext, WorkflowResponse
from edu_law_rag.workflow.development_smoke import InferenceBudget, bounded_providers
from edu_law_rag.workflow.engine import AdaptiveWorkflow, WorkflowRun
from edu_law_rag.workflow.runtime import build_workflow_runtime


class AuditedWorkflow:
    def __init__(self, workflow: AdaptiveWorkflow, directory: Path) -> None:
        self._workflow = workflow
        self._directory = directory

    async def answer(
        self, question: str, context: QuestionContext, *, request_id: str
    ) -> WorkflowResponse:
        run = await self._workflow.run(question, context, request_id=request_id)
        # Private diagnostic only: never add drafts/context to HTTP or SSE.
        with (self._directory / f"workflow-{uuid4().hex}.json").open(
            "x", encoding="utf-8"
        ) as stream:
            json.dump(
                {
                    "question": question,
                    "context": context.model_dump(mode="json"),
                    "run": TypeAdapter(WorkflowRun).dump_python(run, mode="json"),
                },
                stream,
                ensure_ascii=False,
                indent=2,
            )
        return run.response


@dataclass
class DevelopmentSmokeRuntime:
    workflow: AuditedWorkflow
    sources: SourceResolver
    resources: ExitStack

    def close(self) -> None:
        self.resources.close()


def build_smoke_runtime(
    root: Path, environment: Mapping[str, str], directory: Path,
    *, development_source_review: bool = False,
) -> DevelopmentSmokeRuntime:
    """Single process, no reload; caller owns explicit live approval boundary."""
    if not directory.resolve().is_relative_to((root / "tmp").resolve()):
        raise ValueError("Development smoke artifacts must be under repository tmp")
    if environment.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS":
        raise ValueError("Development smoke only supports EmpirioLabs")
    for field in (
        "HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE",
        "RETRIEVAL_RERANKER",
        "HIERARCHICAL_RAG_SUPPORT_MODE",
    ):
        if environment.get(field, "DISABLED") != "DISABLED":
            raise ValueError("Development smoke requires auxiliary experiments disabled")
    if environment.get("EDU_LAW_MODAL_ENABLED", "0") != "0":
        raise ValueError("Development smoke cannot enable Modal")
    budget = InferenceBudget(directory)
    with ExitStack() as resources:
        original = resources.enter_context(build_query_providers(environment))
        providers = bounded_providers(original, budget)
        roles = ("decision", "fast", "deep", "planner", "rerank", "support")
        with (directory / "configuration.json").open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    "protocol": "t109b-operational-smoke-v1",
                    "maxInferenceAttempts": 40,
                    "provider": "EMPIRIOLABS",
                    "temperature": 0,
                    "thinking": False,
                    "webSearch": False,
                    "legalAccuracyMeasured": False,
                    "developmentSourceReview": development_source_review,
                    "estimatedCost": None,
                    "costStatus": "UNKNOWN_NO_PINNED_PRICE",
                    "roles": {
                        role: {
                            "model": getattr(providers, role).model,
                            "maxTokens": getattr(providers, role).settings.max_tokens,
                            "timeoutSeconds": getattr(providers, role).settings.timeout_seconds,
                        }
                        for role in roles
                    },
                },
                stream,
                indent=2,
            )
        runtime = (
            build_workflow_runtime(
                root, environment, providers=providers, development_source_review=True,
            ) if development_source_review
            else build_workflow_runtime(root, environment, providers=providers)
        )
        resources.callback(runtime.close)
        return DevelopmentSmokeRuntime(
            AuditedWorkflow(runtime.workflow, directory), runtime.sources, resources.pop_all()
        )
