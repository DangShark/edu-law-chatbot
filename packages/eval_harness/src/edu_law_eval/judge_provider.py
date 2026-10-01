"""Pinned official DeepSeek configuration for the evaluation judge."""

from __future__ import annotations

from collections.abc import Mapping

from edu_law_rag.providers.chat import DeepSeekChatSettings
from pydantic import Field

from edu_law_eval.answer_judge import JUDGE_PROMPT_SHA256
from edu_law_eval.contracts import EvaluationModel

JUDGE_MODEL = "deepseek-flash"
JUDGE_MAX_TOKENS = 2048


class JudgeConfigManifest(EvaluationModel):
    provider: str = "DEEPSEEK_API"
    model: str
    model_revision: str | None = None
    temperature: float = Field(ge=0, le=0)
    top_p: float = 1.0
    max_tokens: int = Field(ge=256)
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def make_deepseek_judge_settings(environment: Mapping[str, str]) -> DeepSeekChatSettings:
    """Build settings without reading .env or changing query-time model settings."""

    settings = DeepSeekChatSettings.from_mapping(
        {**environment, "DEEPSEEK_MODEL": JUDGE_MODEL},
        max_tokens=JUDGE_MAX_TOKENS,
    )
    return settings.model_copy(update={"temperature": 0.0})


def judge_config_manifest(settings: DeepSeekChatSettings) -> JudgeConfigManifest:
    """Expose reproducibility metadata, never the API key or base URL."""

    if settings.model != JUDGE_MODEL or settings.temperature != 0:
        raise ValueError("judge settings must use pinned model and temperature zero")
    return JudgeConfigManifest(
        model=settings.model,
        temperature=settings.temperature,
        max_tokens=settings.max_tokens,
        prompt_sha256=JUDGE_PROMPT_SHA256,
    )


__all__ = [
    "JUDGE_MODEL",
    "JudgeConfigManifest",
    "judge_config_manifest",
    "make_deepseek_judge_settings",
]
