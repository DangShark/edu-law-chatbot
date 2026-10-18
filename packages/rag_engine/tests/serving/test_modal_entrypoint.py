import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ENTRYPOINT = Path(__file__).resolve().parents[4] / "apps/modal_qwen/main.py"


@pytest.mark.parametrize("local", [False, True])
def test_entrypoint_handles_cloud_file_location_without_local_repo_access(
    monkeypatch: pytest.MonkeyPatch,
    local: bool,
) -> None:
    # This test exercises the explicitly enabled deployment contract without network.
    monkeypatch.setenv("EDU_LAW_MODAL_ENABLED", "1")
    local_directories = []
    resources = {}

    class Image:
        @staticmethod
        def from_registry(reference, **kwargs):
            resources["registry"] = reference
            return Image()

        def entrypoint(self, value):
            assert value == []
            return self

        def env(self, value):
            return self

        def add_local_dir(self, source, *, remote_path):
            assert local, "Cloud module import must not inspect local repo paths"
            local_directories.append((source, remote_path))
            return self

    def decorator(**kwargs):
        return lambda function: function

    class App:
        def __init__(self, name):
            assert name == "edu-law-qwen35-4b"

        def function(self, **kwargs):
            resources["function"] = kwargs
            return decorator()

    fake_modal = SimpleNamespace(
        App=App,
        Image=Image,
        is_local=lambda: local,
        Volume=SimpleNamespace(from_name=lambda *args, **kwargs: "cache"),
        Secret=SimpleNamespace(from_name=lambda name: name),
        concurrent=decorator,
        asgi_app=decorator,
    )
    monkeypatch.setitem(sys.modules, "modal", fake_modal)
    filename = str(ENTRYPOINT) if local else "/root/main.py"
    namespace = {"__file__": filename, "__name__": "modal_qwen_entrypoint"}
    exec(compile(ENTRYPOINT.read_text(encoding="utf-8"), filename, "exec"), namespace)

    assert callable(namespace["serve"])
    assert resources["function"]["gpu"] == "L4"
    assert resources["function"]["max_containers"] == 1
    assert resources["registry"].startswith("vllm/vllm-openai@sha256:")
    if local:
        assert local_directories == [
            (
                ENTRYPOINT.parents[2] / "packages/rag_engine/src/edu_law_rag/serving",
                "/opt/edu_law_rag/serving",
            )
        ]
    else:
        assert local_directories == []


@pytest.mark.parametrize("app_name", ["modal_qwen", "modal_reranker"])
@pytest.mark.parametrize("enabled", [None, "0", "true"])
def test_paused_deployment_fails_before_creating_cloud_resources(
    monkeypatch: pytest.MonkeyPatch, app_name: str, enabled: str | None
) -> None:
    if enabled is None:
        monkeypatch.delenv("EDU_LAW_MODAL_ENABLED", raising=False)
    else:
        monkeypatch.setenv("EDU_LAW_MODAL_ENABLED", enabled)
    monkeypatch.setitem(sys.modules, "modal", SimpleNamespace(is_local=lambda: True))
    entrypoint = ENTRYPOINT.parents[1] / app_name / "main.py"
    namespace = {"__file__": str(entrypoint), "__name__": "paused_entrypoint"}
    with pytest.raises(RuntimeError, match="Modal usage is paused"):
        exec(compile(entrypoint.read_text(encoding="utf-8"), str(entrypoint), "exec"), namespace)
