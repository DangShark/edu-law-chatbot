"""Only loopback transport to the pinned vLLM process, with bounded envelopes."""

import asyncio
import json
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI

from .app import create_app
from .contracts import CompletionRequest, HostFailure
from .settings import EOS_TOKEN_IDS, MAX_BYTES, HostSettings, build_vllm_command


class VllmBackend:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def is_ready(self) -> bool:
        try:
            response = await self.client.get("/health", timeout=3)
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def _post(
        self, path: str, payload: dict[str, Any], request_id: str = ""
    ) -> dict[str, Any]:
        try:
            async with self.client.stream(
                "POST", path, json=payload, headers={"X-Request-ID": request_id}
            ) as response:
                if response.status_code != 200:
                    # Context is checked before generate; engine errors stay service errors.
                    raise HostFailure(503, "ENGINE_UNAVAILABLE")
                raw = bytearray()
                async for chunk in response.aiter_bytes():
                    raw.extend(chunk)
                    # /tokenize includes token IDs: 262K six-digit IDs can exceed 2 MB.
                    limit = 4_000_000 if path == "/tokenize" else MAX_BYTES
                    if len(raw) > limit:
                        raise HostFailure(502, "RESPONSE_TOO_LARGE")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError("Invalid engine envelope")
            return result
        except httpx.TimeoutException:
            raise HostFailure(504, "DEADLINE_EXCEEDED") from None
        except httpx.HTTPError:
            raise HostFailure(503, "ENGINE_UNAVAILABLE") from None
        except ValueError:
            raise HostFailure(502, "INVALID_ENGINE_RESPONSE") from None

    async def token_count(self, request: CompletionRequest) -> int:
        # Same engine/tokenizer/template/kwargs as generation; never approximate by bytes.
        result = await self._post(
            "/tokenize",
            {
                "model": request.model,
                "messages": [message.model_dump() for message in request.messages],
                "add_generation_prompt": True,
                "chat_template_kwargs": request.chat_template_kwargs.model_dump(),
                "return_token_strs": False,
            },
        )
        count = result.get("count")
        if type(count) is not int or count < 1:
            raise HostFailure(502, "INVALID_TOKEN_COUNT")
        return count

    async def complete(self, request: CompletionRequest, request_id: str) -> dict[str, Any]:
        payload = request.model_dump(exclude={"model_revision"}, by_alias=True, exclude_none=True)
        # The pinned model and chat tokenizer have different EOS IDs. Stop on both,
        # letting the engine remove only terminal stop tokens; never edit JSON text.
        payload.update(stop_token_ids=list(EOS_TOKEN_IDS), ignore_eos=False)
        return await self._post("/v1/chat/completions", payload, request_id)


def create_vllm_app(settings: HostSettings) -> FastAPI:
    client = httpx.AsyncClient(
        base_url="http://127.0.0.1:8001",
        timeout=settings.deadline_seconds,
        follow_redirects=False,
        trust_env=False,
    )
    backend = VllmBackend(client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        process = subprocess.Popen(build_vllm_command(settings))
        try:
            async with asyncio.timeout(1200):
                while not await backend.is_ready():
                    if process.poll() is not None:
                        raise HostFailure(503, "ENGINE_STARTUP_FAILED")
                    await asyncio.sleep(0.5)
            yield
        finally:
            await client.aclose()
            process.terminate()
            try:
                await asyncio.to_thread(process.wait, timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                await asyncio.to_thread(process.wait)

    return create_app(settings, backend, lifespan=lifespan)
