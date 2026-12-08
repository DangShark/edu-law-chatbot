import importlib.util
import logging
from pathlib import Path

import pytest


def test_served_app_uses_the_research_profile_unless_environment_overrides(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """ADR-0119 (user 07/11), ADR-0120 (user 09/11): the app runs the measured research
    configuration, router V10.1, and names every overridden key at start-up."""
    entrypoint = Path(__file__).resolve().parents[3] / "apps/api/main.py"
    spec = importlib.util.spec_from_file_location("api_entrypoint", entrypoint)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    received = []
    monkeypatch.setattr(module, "load_dotenv", lambda **kwargs: None)
    # F66: the console handler is process-wide; test_progress_log covers it.
    monkeypatch.setattr(module, "enable_console", lambda: None)
    monkeypatch.setattr(module, "build_workflow_runtime",
                        lambda root, environment: received.append(dict(environment)))
    for key in module.profile_overrides.__globals__["RESEARCH_PROFILE_ENVIRONMENT"]:
        monkeypatch.delenv(key, raising=False)
    with caplog.at_level(logging.WARNING):
        module._runtime()
    assert not caplog.records
    monkeypatch.setenv("ADAPTIVE_ROUTER_PROFILE", "LEGACY")
    with caplog.at_level(logging.WARNING):
        module._runtime()
    assert received[0]["ADAPTIVE_ROUTER_PROFILE"] == "V14_ENSEMBLE"  # ADR-0132
    assert received[0]["ADAPTIVE_HIERARCHICAL_RAG_PROFILE"] == "GRAPH_NATIVE_V1"
    assert received[0]["ADAPTIVE_SELF_CONSISTENCY_ROUTES"] == "HIERARCHICAL_RAG"
    assert received[0]["ADAPTIVE_REASONING_MODE"] == "DEEP"
    assert received[1]["ADAPTIVE_ROUTER_PROFILE"] == "LEGACY"
    assert "ADAPTIVE_ROUTER_PROFILE" in caplog.text and "LEGACY" not in caplog.text
