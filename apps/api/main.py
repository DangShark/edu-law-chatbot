"""ASGI entrypoint; run with `uv run uvicorn apps.api.main:app --host 127.0.0.1`."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv
from edu_law_api.app import create_app
from edu_law_rag.providers.telemetry import progress, seconds
from edu_law_rag.workflow.progress_log import enable_console
from edu_law_rag.workflow.runtime import (
    WorkflowRuntime,
    build_workflow_runtime,
    deployment_environment,
    profile_overrides,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
LOGGER = logging.getLogger(__name__)


def _runtime() -> WorkflowRuntime:
    load_dotenv(dotenv_path=REPOSITORY_ROOT / ".env", override=False)
    # F66 (user 08/12): the live console — each processing step of every question on stderr.
    enable_console()
    # ADR-0119: the final research configuration unless .env/environment says otherwise; any
    # override is named (never its value) so a screenshot is not taken from another system.
    overridden = profile_overrides(os.environ)
    if overridden:
        LOGGER.warning("App is NOT on the research profile; overridden: %s",
                       ", ".join(overridden))
    progress("Nạp hệ thống: index Hybrid, đồ thị HierarchicalRAG, mô hình embedding...")
    started = perf_counter()
    runtime = build_workflow_runtime(REPOSITORY_ROOT, deployment_environment(os.environ))
    progress(f"Sẵn sàng sau {seconds((perf_counter() - started) * 1000)}, chờ câu hỏi")
    return runtime


app = create_app(runtime_factory=_runtime)
