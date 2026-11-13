"""ASGI entrypoint; run with `uv run uvicorn apps.api.main:app --host 127.0.0.1`."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from edu_law_api.app import create_app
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
    # ADR-0119: the final research configuration unless .env/environment says otherwise; any
    # override is named (never its value) so a screenshot is not taken from another system.
    overridden = profile_overrides(os.environ)
    if overridden:
        LOGGER.warning("App is NOT on the research profile; overridden: %s",
                       ", ".join(overridden))
    return build_workflow_runtime(REPOSITORY_ROOT, deployment_environment(os.environ))


app = create_app(runtime_factory=_runtime)
