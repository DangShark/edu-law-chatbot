import importlib.util
from pathlib import Path

import pytest


def test_served_app_uses_the_best_profile_unless_environment_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entrypoint = Path(__file__).resolve().parents[3] / "apps/api/main.py"
    spec = importlib.util.spec_from_file_location("api_entrypoint", entrypoint)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    received = []
    monkeypatch.setattr(module, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setattr(module, "build_workflow_runtime",
                        lambda root, environment: received.append(dict(environment)))
    monkeypatch.delenv("ADAPTIVE_ROUTER_PROFILE", raising=False)
    module._runtime()
    monkeypatch.setenv("ADAPTIVE_ROUTER_PROFILE", "LEGACY")
    module._runtime()
    assert received[0]["ADAPTIVE_ROUTER_PROFILE"] == "V4"
    assert received[0]["ADAPTIVE_BOOKRAG_ANSWER_PROFILE"] == "PLAN_SOLVE_V1"
    assert received[1]["ADAPTIVE_ROUTER_PROFILE"] == "LEGACY"
