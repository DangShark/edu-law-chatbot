"""Opt-in HTTP classifier scoring and stable reordering of intact evidence."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from time import monotonic
from typing import Any, Protocol

import httpx
from pydantic import ValidationError

from edu_law_rag.providers.modal_redirect import modal_result_url
from edu_law_rag.reranking.contracts import (
    MODEL,
    POLICY,
    REVISION,
    RerankServiceError,
    ScoreDocument,
    ScoreRequest,
    ScoreResponse,
    validate_scores,
)
from edu_law_rag.retrieval.contracts import Evidence


class PairScorer(Protocol):
    async def score(self, request: ScoreRequest) -> ScoreResponse: ...


class CrossEncoderClient:
    def __init__(self, base_url: str, token: str, *, client: httpx.AsyncClient | None = None):
        url = httpx.URL(base_url)
        if (
            url.scheme != "https"
            or not url.host
            or url.userinfo
            or url.query
            or url.fragment
            or not token
        ):
            raise ValueError("Reranker requires HTTPS base URL and token")
        self._url, self._token = base_url.rstrip("/"), token
        self._client: httpx.Client | httpx.AsyncClient = client or httpx.Client(
            timeout=600,
            follow_redirects=False,
        )
        self._owned = client is None

    async def aclose(self) -> None:
        self.close()

    def close(self) -> None:
        if self._owned and isinstance(self._client, httpx.Client):
            self._client.close()

    def health(self) -> dict[str, Any]:
        if not isinstance(self._client, httpx.Client):
            raise ValueError("Health probe requires owned sync client")
        response = self._sync_response("GET", "/health")
        if response.status_code != 200:
            raise RerankServiceError(f"RERANK_HEALTH_HTTP_{response.status_code}")
        body: dict[str, Any] = response.json()
        if (body.get("model"), body.get("revision"), body.get("policy")) != (
            MODEL,
            REVISION,
            POLICY,
        ):
            raise RerankServiceError("RERANK_HEALTH_IDENTITY_MISMATCH")
        return body

    async def score(self, request: ScoreRequest) -> ScoreResponse:
        try:
            response = await self._response(request.model_dump(mode="json", by_alias=True))
            if response.status_code != 200:
                raise RerankServiceError(f"RERANK_HTTP_{response.status_code}")
            result = ScoreResponse.model_validate(response.json())
            validate_scores(request, result)
            return result
        except httpx.HTTPError:
            raise RerankServiceError("RERANK_TRANSPORT_ERROR") from None
        except (ValidationError, ValueError):
            raise RerankServiceError("RERANK_INVALID_RESPONSE") from None

    def _result_url(self, endpoint: str, response: httpx.Response) -> str:
        try:
            return modal_result_url(endpoint, response.headers.get("Location", ""))
        except ValueError:
            raise RerankServiceError("RERANK_REDIRECT_REJECTED") from None

    def _sync_response(
        self, method: str, path: str, payload: dict[str, Any] | None = None
    ) -> httpx.Response:
        if not isinstance(self._client, httpx.Client):
            raise ValueError("Sync transport required")
        endpoint = url = self._url + path
        deadline = monotonic() + 600
        for lookup in range(5):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise RerankServiceError("RERANK_DEADLINE_EXCEEDED")
            response = self._client.request(
                method if lookup == 0 else "GET",
                url,
                json=payload if lookup == 0 else None,
                headers={"Authorization": "Bearer " + self._token},
                follow_redirects=False,
                timeout=remaining,
            )
            if response.status_code != 303:
                return response
            url = self._result_url(endpoint, response)
        raise RerankServiceError("RERANK_RESULT_LOOKUP_LIMIT")

    async def _response(self, payload: dict[str, Any]) -> httpx.Response:
        if isinstance(self._client, httpx.Client):
            return await asyncio.to_thread(self._sync_response, "POST", "/rerank", payload)
        endpoint = url = self._url + "/rerank"
        deadline = monotonic() + 600
        for lookup in range(5):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise RerankServiceError("RERANK_DEADLINE_EXCEEDED")
            response = await self._client.request(
                "POST" if lookup == 0 else "GET",
                url,
                json=payload if lookup == 0 else None,
                headers={"Authorization": "Bearer " + self._token},
                follow_redirects=False,
                timeout=remaining,
            )
            if response.status_code != 303:
                return response
            url = self._result_url(endpoint, response)
        raise RerankServiceError("RERANK_RESULT_LOOKUP_LIMIT")


@dataclass(frozen=True)
class CrossEncoderResult:
    evidence: tuple[Evidence, ...]
    diagnostics: dict[str, Any]


class CrossEncoderReranker:
    def __init__(self, scorer: PairScorer):
        self.scorer = scorer

    @staticmethod
    def request(question: str, evidence: tuple[Evidence, ...]) -> ScoreRequest:
        return ScoreRequest(
            query=question,
            documents=tuple(
                ScoreDocument(id=f"E{i:03}", text=item.text) for i, item in enumerate(evidence, 1)
            ),
        )

    @staticmethod
    def input_key(request: ScoreRequest) -> str:
        payload = {
            "model": MODEL,
            "revision": REVISION,
            "policy": POLICY,
            "request": request.model_dump(mode="json", by_alias=True),
        }
        return hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()

    async def rerank(self, question: str, evidence: tuple[Evidence, ...]) -> CrossEncoderResult:
        if len({e.node_id for e in evidence}) != len(evidence):
            raise ValueError("duplicate evidence IDs")
        diagnostics: dict[str, Any] = {
            "status": "SKIPPED",
            "model": MODEL,
            "revision": REVISION,
            "policy": POLICY,
            "inputEvidenceIds": [e.node_id for e in evidence],
        }
        if not evidence:
            return CrossEncoderResult(evidence, diagnostics)
        try:
            request = self.request(question, evidence)
            diagnostics["inputKey"] = self.input_key(request)
            response = await self.scorer.score(request)
            validate_scores(request, response)
            ranked = sorted(range(len(evidence)), key=lambda i: -response.scores[i].score)
            diagnostics.update(
                status="APPLIED", response=response.model_dump(mode="json", by_alias=True)
            )
            return CrossEncoderResult(tuple(evidence[i] for i in ranked), diagnostics)
        except (RerankServiceError, ValidationError):
            diagnostics.update(status="FALLBACK", errorCode="RERANK_SERVICE_OR_CONTRACT_ERROR")
            return CrossEncoderResult(evidence, diagnostics)
