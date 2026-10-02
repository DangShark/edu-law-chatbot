"""Query-time roles only. Offline extraction and judge keep their own DeepSeek clients."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from typing import Self

from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.remote import RemoteChatClient, RemoteChatSettings


@dataclass
class QueryProviders:
    decision: RemoteChatClient
    fast: RemoteChatClient
    deep: RemoteChatClient
    planner: RemoteChatClient
    resources: ExitStack

    def close(self) -> None:
        self.resources.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def build_query_providers(environment: Mapping[str, str]) -> QueryProviders:
    if environment.get("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE") != "QWEN_REMOTE":
        raise ProviderSettingsError("Query-time WORKFLOW_LLM_PROVIDER must be QWEN_REMOTE")
    flag = environment.get("REMOTE_LLM_DEEP_THINKING", "0")
    if flag not in ("0", "1"):
        raise ProviderSettingsError("REMOTE_LLM_DEEP_THINKING must be 0 or 1")
    defaults = (("DECISION", 1024), ("FAST", 8192), ("DEEP", 16384), ("PLANNER", 1024))
    try:
        budgets = [
            int(environment.get(f"REMOTE_LLM_{role}_MAX_TOKENS", str(default)))
            for role, default in defaults
        ]
    except ValueError:
        raise ProviderSettingsError("Remote LLM token budgets are invalid") from None
    # Validate every role before creating clients, loading artifacts or doing network I/O.
    settings = [
        RemoteChatSettings.from_mapping(
            environment,
            max_tokens=budget,
            enable_thinking=(role == "DEEP" and flag == "1"),
        )
        for (role, _), budget in zip(defaults, budgets, strict=True)
    ]
    with ExitStack() as resources:
        clients = [resources.enter_context(RemoteChatClient(setting)) for setting in settings]
        return QueryProviders(clients[0], clients[1], clients[2], clients[3], resources.pop_all())
