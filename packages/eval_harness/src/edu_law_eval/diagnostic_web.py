"""One real loopback API/SSE/browser slot, replacing a CLI workflow, never retrying it."""

from __future__ import annotations

import asyncio
import json
import os
import socket
from collections.abc import Mapping
from pathlib import Path
from threading import Lock, Thread
from typing import Any

import uvicorn
from edu_law_api.app import create_app
from edu_law_rag.workflow.contracts import (
    QuestionContext,
    WorkflowResponse,
    WorkflowResponseAdapter,
)

from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_eval.diagnostic_protocol import RunCase


class SingleSmokeSlot:
    def __init__(self, suite: CommonWorkflowSuite, question: str,
                 *, run_case: RunCase = run_common_case):
        self.suite, self.question, self.run_case = suite, question, run_case
        self.record: dict[str, Any] | None = None
        self.used = False
        self.lock = Lock()

    async def answer(self, question: str, context: QuestionContext,
                     *, request_id: str) -> WorkflowResponse:
        with self.lock:
            if self.used or question != self.question or context != QuestionContext():
                raise ValueError("Only the exact frozen smoke slot is authorized")
            self.used = True
        self.record = await self.run_case(
            self.suite, method="ADAPTIVE", question=question,
            context=context, request_id=request_id,
        )
        return WorkflowResponseAdapter.validate_python(self.record["postVerifier"]["response"])


class _Runtime:
    def __init__(self, slot: SingleSmokeSlot):
        self.workflow = slot
        self.sources = slot.suite.bridge.sources

    def close(self) -> None:
        # The enclosing comparison owns providers/model/native resources.
        pass


async def run_web_smoke(
    suite: CommonWorkflowSuite, case: Mapping[str, Any], output: Path,
) -> dict[str, Any]:
    root = Path.cwd().resolve()
    if not output.resolve().is_relative_to(root / "tmp"):
        raise ValueError("Invalid browser artifact directory")
    slot = SingleSmokeSlot(suite, str(case["question"]))
    runtime = _Runtime(slot)
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    api_port = listener.getsockname()[1]
    listener.listen(128)
    server = uvicorn.Server(uvicorn.Config(
        create_app(runtime_factory=lambda: runtime), host="127.0.0.1",
        port=api_port, log_level="warning",
    ))
    thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            if not thread.is_alive():
                raise RuntimeError("Loopback API startup failed")
            await asyncio.sleep(.1)
        if not server.started:
            raise RuntimeError("Loopback API startup deadline")
        # Do not pass provider credentials to Next or Chromium child processes.
        environment = {key: value for key, value in os.environ.items() if key.upper() in {
            "PATH", "SYSTEMROOT", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
            "APPDATA", "PATHEXT", "PROGRAMFILES", "PROGRAMFILES(X86)", "WINDIR",
        }}
        environment.update({
            "V5_LIVE_SMOKE": "1", "EDU_LAW_API_PORT": str(api_port),
            "V5_SMOKE_QUESTION": str(case["question"]), "V5_SMOKE_OUTPUT": str(output.resolve()),
            "NEXT_TELEMETRY_DISABLED": "1",
        })
        log = output / "browser-process.log"
        with log.open("x", encoding="utf8") as stream:
            process = await asyncio.create_subprocess_exec(
                "node", str(root / "apps/web/node_modules/@playwright/test/cli.js"),
                "test", "--config=playwright.live.config.ts",
                cwd=root / "apps/web", env=environment, stdout=stream,
                stderr=asyncio.subprocess.STDOUT,
            )
            await process.wait()
        receipt_path = output / "browser-receipt.json"
        receipt = (json.loads(receipt_path.read_text(encoding="utf8"))
                   if receipt_path.is_file() else {})
        if slot.record is None:
            raise RuntimeError("Browser did not complete the frozen workflow slot")
        record = slot.record
        record["webReceipt"] = receipt | {"exitCode": process.returncode, "realApi": True}
        if process.returncode != 0 or receipt.get("postCount") != 1 or not receipt.get("done"):
            record["webTechnicalIssues"] = ["WEB_API_SSE_FAILURE"]
        if receipt.get("canonicalSource") is None:
            record.setdefault("webTechnicalIssues", []).append("CANONICAL_SOURCE_NOT_EXERCISED")
        return record
    finally:
        server.should_exit = True
        await asyncio.to_thread(thread.join, 10)
        listener.close()
