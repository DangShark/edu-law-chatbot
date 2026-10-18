import importlib.util
from pathlib import Path

import pytest


@pytest.mark.parametrize("confirmation,output", [(None, None), ("0", "tmp/run"), ("1", "")])
def test_missing_opt_in_or_output_stops_before_loading_credentials(
    monkeypatch: pytest.MonkeyPatch, confirmation: str | None, output: str | None
) -> None:
    entrypoint = Path(__file__).resolve().parents[3] / "apps/api/development_smoke.py"
    spec = importlib.util.spec_from_file_location("smoke_entrypoint", entrypoint)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, value in (
        ("EDU_LAW_CONFIRM_T109B_MAX_40", confirmation),
        ("EDU_LAW_T109B_OUTPUT", output),
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)

    def forbidden(*args, **kwargs):
        pytest.fail("credential/runtime access without complete live opt-in")

    monkeypatch.setattr(module, "load_dotenv", forbidden)
    monkeypatch.setattr(module, "build_smoke_runtime", forbidden)
    with pytest.raises(ValueError):
        module._runtime()
