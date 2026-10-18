"""Pinned L4 serving profile; never silently change model or precision."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

MODEL: Literal["Qwen/Qwen3.5-4B"] = "Qwen/Qwen3.5-4B"
REVISION: Literal["851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"] = (
    "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
)
NATIVE_CONTEXT = 262144
EOS_TOKEN_IDS = (248044, 248046)  # Pinned model EOS and tokenizer <|im_end|>.
MAX_BYTES = 2_000_000


class HostSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    token: SecretStr
    quantization: Literal["fp8_per_tensor"] = "fp8_per_tensor"
    # Full-native preflight + generation exceeded 140s; use bounded Modal result lookups.
    deadline_seconds: float = Field(default=300, gt=0, le=300)
    dedup_ttl_seconds: float = Field(default=120, gt=0, le=600)
    dedup_capacity: int = Field(default=32, ge=1, le=32)

    @model_validator(mode="after")
    def check_secret(self) -> Self:
        if not self.token.get_secret_value().strip():
            raise ValueError("Host bearer token is required")
        return self


def build_vllm_command(settings: HostSettings) -> list[str]:
    """See vLLM 0.30 online quantization / official Qwen3.5 recipe."""
    return [
        "vllm",
        "serve",
        MODEL,
        "--revision",
        REVISION,
        "--tokenizer-revision",
        REVISION,
        "--served-model-name",
        MODEL,
        "--host",
        "127.0.0.1",
        "--port",
        "8001",
        "--quantization",
        settings.quantization,
        "--dtype",
        "bfloat16",
        "--kv-cache-dtype",
        "auto",
        "--max-model-len",
        str(NATIVE_CONTEXT),
        "--max-num-seqs",
        "1",
        "--max-num-batched-tokens",
        "4096",
        "--gpu-memory-utilization",
        "0.90",
        "--enable-chunked-prefill",
        "--no-enable-prefix-caching",
        "--enforce-eager",
        "--language-model-only",
        "--reasoning-parser",
        "qwen3",
        "--generation-config",
        "vllm",
        "--structured-outputs-config",
        '{"backend":"xgrammar","disable_any_whitespace":true}',
        "--default-chat-template-kwargs",
        '{"enable_thinking":false}',
        "--no-enable-log-requests",
        "--disable-uvicorn-access-log",
    ]
