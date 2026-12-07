import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from edu_law_rag.cli import main, workflow_commands
from edu_law_rag.providers.chat import ProviderRequestError


def command(output, *flags):
    return ["workflow-role-smoke", "--output", str(output), *flags]


@pytest.fixture
def receipt():
    # The CLI only accepts receipts under the repository tmp/, so remove each one afterwards.
    from pathlib import Path
    from uuid import uuid4

    output = Path("tmp/pytest-role-smoke") / f"test-role-{uuid4().hex}.json"
    yield output
    output.unlink(missing_ok=True)
    if output.parent.is_dir() and not any(output.parent.iterdir()):
        output.parent.rmdir()


def test_role_smoke_requires_separate_live_opt_in_before_credentials(monkeypatch, capsys):
    def forbidden(**kwargs):
        pytest.fail("Credentials accessed without live opt-in")

    monkeypatch.setattr(workflow_commands, "load_dotenv", forbidden)
    assert main(command("tmp/t109/test.json")) == 2
    assert "--confirm-max-10-live-calls" in capsys.readouterr().err


@pytest.mark.parametrize("output", ["data/main_data/receipt.json", "tmp/receipt.txt"])
def test_role_smoke_rejects_bad_output_before_credentials(output, monkeypatch):
    monkeypatch.setattr(workflow_commands, "load_dotenv", lambda **kwargs: pytest.fail("env read"))
    assert main(command(output, "--confirm-max-10-live-calls")) == 2


def test_role_smoke_rejects_existing_receipt_before_credentials(tmp_path, monkeypatch):
    output = tmp_path / "tmp" / "receipt.json"
    output.parent.mkdir()
    output.write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(workflow_commands, "load_dotenv", lambda **kwargs: pytest.fail("env read"))
    assert (
        main(command(output, "--repository-root", str(tmp_path), "--confirm-max-10-live-calls"))
        == 2
    )
    assert output.read_text(encoding="utf-8") == "preserve"


def test_role_smoke_is_empiriolabs_only_without_fallback(monkeypatch):
    monkeypatch.setattr(workflow_commands, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    monkeypatch.setattr(
        workflow_commands, "build_query_providers", lambda _: pytest.fail("factory")
    )
    assert main(command("tmp/t109/test.json", "--confirm-max-10-live-calls")) == 2


def setup_fake(monkeypatch, *, probe_error=False, status="ROLE_SCHEMA_SMOKE_PASS"):
    captured = []
    monkeypatch.setattr(workflow_commands, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setenv("WORKFLOW_LLM_PROVIDER", "EMPIRIOLABS")

    def probe():
        if probe_error:
            raise ProviderRequestError(
                "Bearer private-secret https://private.invalid", status_code=503
            )
        return True

    def client(budget):
        return SimpleNamespace(
            model="qwen3-5-4b",
            probe=probe,
            settings=SimpleNamespace(max_tokens=budget, timeout_seconds=240),
        )

    clients = SimpleNamespace(decision=client(1024), planner=client(1024), deep=client(16384))
    monkeypatch.setattr(workflow_commands, "build_query_providers", lambda _: nullcontext(clients))
    monkeypatch.setattr(workflow_commands, "AsyncChatAdapter", lambda item: item)

    async def runner(**kwargs):
        captured.append(kwargs)
        return {"status": status, "attemptCount": 6, "legalAccuracyMeasured": False}

    monkeypatch.setattr(workflow_commands, "run_role_schema_smoke", runner)
    return captured


@pytest.mark.local_artifacts("data/processed")  # the smoke reads the real clean Tree
@pytest.mark.parametrize(
    "status,exit_code",
    [
        ("ROLE_SCHEMA_SMOKE_PASS", 0),
        ("ROLE_SCHEMA_SMOKE_FAILED", 1),
    ],
)
def test_role_smoke_writes_new_safe_receipt_and_uses_real_source(
    status, exit_code, monkeypatch, receipt
):
    output = receipt
    captured = setup_fake(monkeypatch, status=status)
    assert main(command(output, "--confirm-max-10-live-calls")) == exit_code
    receipt = json.loads(output.read_text(encoding="utf-8"))
    assert receipt["status"] == status
    assert receipt["provider"] == "EMPIRIOLABS"
    assert receipt["temperature"] == 0
    assert receipt["thinking"] is False
    assert len(receipt["cleanTreeSha256"]) == 64
    assert "60%" in captured[0]["evidence"][0].text
    assert captured[0]["generation"].settings.max_tokens == 16384
    assert "private-secret" not in output.read_text(encoding="utf-8")


@pytest.mark.local_artifacts("data/processed")  # the smoke reads the real clean Tree
def test_probe_failure_has_sanitized_receipt_no_inference(monkeypatch, capsys, receipt):
    output = receipt
    captured = setup_fake(monkeypatch, probe_error=True)
    assert main(command(output, "--confirm-max-10-live-calls")) == 1
    receipt = json.loads(output.read_text(encoding="utf-8"))
    assert receipt["attemptCount"] == 0
    assert receipt["errorCode"] == "PROVIDER_REQUEST_ERROR"
    assert captured == []
    assert "private-secret" not in output.read_text(encoding="utf-8") + capsys.readouterr().err
