"""Thin Colab entrypoint. Bind loopback; external transport is configured separately."""

import os

from edu_law_rag.serving.app import create_inference_app
from edu_law_rag.serving.qwen import QwenBackend
from fastapi import FastAPI


def create_app() -> FastAPI:
    token = os.environ.get("COLAB_LLM_TOKEN", "")
    # Validate before importing/loading the GPU model or downloading weights.
    if len(token) < 32 or any(char.isspace() for char in token):
        raise ValueError("Configure COLAB_LLM_TOKEN with at least 32 non-whitespace characters")
    backend = QwenBackend(context_tokens=int(os.environ.get("COLAB_LLM_CONTEXT_TOKENS", "32768")))
    return create_inference_app(backend, token=token)
