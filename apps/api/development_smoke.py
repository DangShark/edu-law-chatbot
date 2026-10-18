"""Opt-in loopback-only single-process T109B wiring; not the normal entrypoint."""

import os
from pathlib import Path

from dotenv import load_dotenv
from edu_law_api.app import create_app
from edu_law_rag.workflow.development_smoke_runtime import build_smoke_runtime

ROOT = Path(__file__).resolve().parents[2]


def _runtime():
    if os.environ.get("EDU_LAW_CONFIRM_T109B_MAX_40") != "1":
        raise ValueError("Explicit live approval for max40 calls is required")
    directory = os.environ.get("EDU_LAW_T109B_OUTPUT", "")
    if not directory:
        raise ValueError("A new development smoke output directory is required")
    load_dotenv(ROOT / ".env", override=False)
    return build_smoke_runtime(ROOT, os.environ, ROOT / directory)


app = create_app(runtime_factory=_runtime)
