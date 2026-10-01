"""ASGI entrypoint; run with `uv run uvicorn apps.api.main:app --host 127.0.0.1`."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from edu_law_api.app import create_app
from edu_law_rag.workflow.runtime import WorkflowRuntime, build_workflow_runtime

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _runtime() -> WorkflowRuntime:
    load_dotenv(dotenv_path=REPOSITORY_ROOT / ".env", override=False)
    return build_workflow_runtime(REPOSITORY_ROOT, os.environ)


app = create_app(runtime_factory=_runtime)
