from __future__ import annotations

import hashlib
import importlib
import json
import threading
from time import perf_counter
from typing import Any

from edu_law_rag.providers.remote import QWEN_MODEL, QWEN_REVISION
from edu_law_rag.serving.contracts import (
    CompletionRequest,
    GenerationOutput,
    HostFailure,
    check_context_budget,
)


def final_json_content(text: str, *, thinking: bool) -> str:
    if thinking:
        # The pinned chat template opens <think>; generation must close it before final content.
        if text.count("</think>") != 1:
            raise HostFailure("INCOMPLETE_THINKING", 503)
        text = text.partition("</think>")[2]
    value = text.strip()
    try:
        if not isinstance(json.loads(value), dict):
            raise ValueError("Not a JSON object")
    except ValueError:
        raise HostFailure("INVALID_FINAL_JSON", 503) from None
    return value


class DecodeDeadline:
    def __init__(self, seconds: float) -> None:
        self.deadline = perf_counter() + seconds
        self.expired = False

    def __call__(self, input_ids: Any, scores: Any, **kwargs: Any) -> bool:
        self.expired = perf_counter() >= self.deadline
        return self.expired


class QwenBackend:
    """One resident checkpoint; text input only, no tools, no silent CPU/quant fallback."""

    def __init__(self, *, context_tokens: int = 32768, decode_seconds: float = 180) -> None:
        if not 8192 <= context_tokens <= 262144 or not 1 <= decode_seconds <= 600:
            raise ValueError("Invalid host context/decode budget")
        torch = importlib.import_module("torch")
        transformers = importlib.import_module("transformers")
        if not torch.cuda.is_available() or "L4" not in torch.cuda.get_device_name(0):
            raise ValueError("This pilot requires a CUDA L4 GPU; no automatic fallback")
        if not torch.cuda.is_bf16_supported():
            raise ValueError("L4 BF16 preflight failed; choose a verified profile explicitly")
        self.torch = torch
        self.transformers = transformers
        self.context_tokens = context_tokens
        self.decode_seconds = decode_seconds
        self.lock = threading.Lock()
        self.ready = False
        self.tokenizer = transformers.AutoTokenizer.from_pretrained(
            QWEN_MODEL,
            revision=QWEN_REVISION,
            trust_remote_code=False,
        )
        self.model = transformers.Qwen3_5ForConditionalGeneration.from_pretrained(
            QWEN_MODEL,
            revision=QWEN_REVISION,
            dtype=torch.bfloat16,
            device_map={"": 0},
            trust_remote_code=False,
        ).eval()
        self.ready = True

    def capabilities(self) -> dict[str, object]:
        free, total = self.torch.cuda.mem_get_info(0)
        return {
            "status": "READY" if self.ready else "NOT_READY",
            "model": QWEN_MODEL,
            "revision": QWEN_REVISION,
            "tokenizer_revision": QWEN_REVISION,
            "chat_template_sha256": hashlib.sha256(
                str(self.tokenizer.chat_template).encode("utf-8")
            ).hexdigest(),
            "engine": "transformers",
            "engine_version": self.transformers.__version__,
            "torch_version": self.torch.__version__,
            "gpu": self.torch.cuda.get_device_name(0),
            "vram_total_bytes": total,
            "vram_free_bytes": free,
            "dtype": "bfloat16",
            "context_tokens": self.context_tokens,
            "max_output_tokens": 32768,
            "thinking_supported": True,
            "concurrency": 1,
        }

    def complete(self, request: CompletionRequest) -> GenerationOutput:
        if not self.ready:
            raise HostFailure("NOT_READY", 503)
        if not self.lock.acquire(timeout=15):
            raise HostFailure("BUSY", 429)
        try:
            if not self.ready:
                raise HostFailure("NOT_READY", 503)
            tokens = self.tokenizer.apply_chat_template(
                [message.model_dump() for message in request.messages],
                tokenize=True,
                add_generation_prompt=True,
                return_tensors="pt",
                return_dict=False,
                enable_thinking=request.chat_template_kwargs.enable_thinking,
            )
            count = tokens.shape[-1]
            check_context_budget(count, request.max_tokens, self.context_tokens)
            deadline = DecodeDeadline(self.decode_seconds)
            with self.torch.inference_mode():
                outputs = self.model.generate(
                    input_ids=tokens.to("cuda:0"),
                    do_sample=False,
                    num_beams=1,
                    max_new_tokens=request.max_tokens,
                    stopping_criteria=self.transformers.StoppingCriteriaList([deadline]),
                    pad_token_id=self.tokenizer.pad_token_id,
                )
            generated = outputs[0, count:]
            if deadline.expired:
                raise HostFailure("DECODE_TIMEOUT", 504)
            eos = self.model.generation_config.eos_token_id
            eos_ids = eos if isinstance(eos, list) else [eos]
            if generated.numel() == 0 or generated[-1].item() not in eos_ids:
                return GenerationOutput("", count, generated.numel(), "length")
            # Preserve the thinking delimiter (a special token) until final-content parsing.
            text = self.tokenizer.decode(generated[:-1], skip_special_tokens=False)
            content = final_json_content(
                text, thinking=request.chat_template_kwargs.enable_thinking
            )
            return GenerationOutput(content, count, generated.numel())
        except HostFailure:
            raise
        except self.torch.cuda.OutOfMemoryError:
            self.ready = False  # Restart explicitly; do not mutate context/precision or retry.
            raise HostFailure("OOM", 503) from None
        except RuntimeError:
            self.ready = False
            raise HostFailure("ENGINE_FAILURE", 503) from None
        finally:
            self.lock.release()
