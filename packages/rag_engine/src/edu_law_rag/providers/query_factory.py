"""Query-time roles only. Offline extraction and judge keep their own DeepSeek clients."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from typing import Self

from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.remote import RemoteChatClient, RemoteChatSettings

QueryChatClient = RemoteChatClient | EmpirioLabsChatClient

_ROLE_DEFAULTS = (
    ("DECISION", 1024),
    ("FAST", 8192),
    ("DEEP", 16384),
    ("PLANNER", 1024),
    ("RERANK", 2048),
    ("SUPPORT", 4096),
)


@dataclass
class QueryProviders:
    decision: QueryChatClient
    fast: QueryChatClient
    deep: QueryChatClient
    planner: QueryChatClient
    rerank: QueryChatClient
    support: QueryChatClient
    resources: ExitStack

    def close(self) -> None:
        self.resources.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def runtime_deep_thinking(environment: Mapping[str, str]) -> bool:
    """ADR-0105 (user, 19/10/2026): runtime-built EmpirioLabs providers think on DEEP by default.

    ``EMPIRIOLABS_DEEP_THINKING=0`` restores the non-thinking profile. Experiment harnesses build
    their providers with an explicit flag and are not affected.
    """
    if environment.get("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE") != "EMPIRIOLABS":
        return False
    flag = environment.get("EMPIRIOLABS_DEEP_THINKING", "1")
    if flag not in ("0", "1"):
        raise ProviderSettingsError("EMPIRIOLABS_DEEP_THINKING must be 0 or 1")
    return flag == "1"


def build_query_providers(
    environment: Mapping[str, str], *, development_deep_thinking: bool = False,
) -> QueryProviders:
    provider = environment.get("WORKFLOW_LLM_PROVIDER", "QWEN_REMOTE")
    if type(development_deep_thinking) is not bool or (
        development_deep_thinking and provider != "EMPIRIOLABS"
    ):
        raise ProviderSettingsError("Development DEEP thinking requires EmpirioLabs boolean opt-in")
    if provider == "EMPIRIOLABS":
        return _build_empiriolabs(environment, development_deep_thinking=development_deep_thinking)
    if provider != "QWEN_REMOTE":
        raise ProviderSettingsError(
            "Query-time WORKFLOW_LLM_PROVIDER must be EMPIRIOLABS or QWEN_REMOTE"
        )
    flag = environment.get("REMOTE_LLM_DEEP_THINKING", "0")
    if flag not in ("0", "1"):
        raise ProviderSettingsError("REMOTE_LLM_DEEP_THINKING must be 0 or 1")
    defaults = _ROLE_DEFAULTS
    try:
        timeout_seconds = float(environment.get("REMOTE_LLM_TIMEOUT_SECONDS", "240"))
        budgets = [
            int(environment.get(f"REMOTE_LLM_{role}_MAX_TOKENS", str(default)))
            for role, default in defaults
        ]
    except ValueError:
        raise ProviderSettingsError("Remote LLM token budgets or timeout are invalid") from None
    # Validate every role before creating clients, loading artifacts or doing network I/O.
    settings = [
        RemoteChatSettings.from_mapping(
            environment,
            max_tokens=budget,
            enable_thinking=(role == "DEEP" and flag == "1"),
            timeout_seconds=timeout_seconds,
        )
        for (role, _), budget in zip(defaults, budgets, strict=True)
    ]
    with ExitStack() as resources:
        clients = [resources.enter_context(RemoteChatClient(setting)) for setting in settings]
        return QueryProviders(
            clients[0],
            clients[1],
            clients[2],
            clients[3],
            clients[4],
            clients[5],
            resources.pop_all(),
        )


def _build_empiriolabs(
    environment: Mapping[str, str], *, development_deep_thinking: bool,
) -> QueryProviders:
    try:
        timeout = float(environment.get("EMPIRIOLABS_TIMEOUT_SECONDS", "240"))
        budgets = [
            int(environment.get(f"EMPIRIOLABS_{role}_MAX_TOKENS", str(default)))
            for role, default in _ROLE_DEFAULTS
        ]
    except ValueError:
        raise ProviderSettingsError("EmpirioLabs token budgets or timeout are invalid") from None
    settings = [
        EmpirioLabsChatSettings.from_mapping(
            environment, max_tokens=budget, timeout_seconds=timeout,
            enable_thinking=(role == "DEEP" and development_deep_thinking),
            thinking_budget=1024 if role == "DEEP" and development_deep_thinking else None,
        )
        for (role, _), budget in zip(_ROLE_DEFAULTS, budgets, strict=True)
    ]
    with ExitStack() as resources:
        clients = [resources.enter_context(EmpirioLabsChatClient(setting)) for setting in settings]
        return QueryProviders(
            clients[0],
            clients[1],
            clients[2],
            clients[3],
            clients[4],
            clients[5],
            resources.pop_all(),
        )
