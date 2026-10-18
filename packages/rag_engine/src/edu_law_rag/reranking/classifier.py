"""Pinned float32 XLM-R cross-encoder inference with complete passage windows."""

from __future__ import annotations

from collections.abc import Callable
from time import monotonic
from typing import Any, cast

from edu_law_rag.reranking.contracts import (
    MODEL,
    OVERLAP,
    PAIR_TOKENS,
    PASSAGE_TOKENS,
    POLICY,
    QUERY_TOKENS,
    REVISION,
    DocumentScore,
    RerankServiceError,
    ScoreRequest,
    ScoreResponse,
    WindowScore,
)
from edu_law_rag.reranking.windows import token_windows


def validate_pair_template(tokenizer: Any) -> None:
    cls, sep = tokenizer.cls_token_id, tokenizer.sep_token_id
    left = tokenizer.encode("a", add_special_tokens=False)
    right = tokenizer.encode("b", add_special_tokens=False)
    # Empty text_pair is treated as no pair by some tokenizer backends.
    if (
        not isinstance(cls, int)
        or not isinstance(sep, int)
        or tokenizer("a", "b", add_special_tokens=True)["input_ids"]
        != [cls, *left, sep, sep, *right, sep]
    ):
        raise RerankServiceError("RERANK_TOKENIZER_PAIR_TEMPLATE_INVALID")


class VietnameseClassifier:
    def __init__(self) -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if not torch.cuda.is_available():
            raise RerankServiceError("RERANK_CUDA_UNAVAILABLE")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        self.device = "cuda"
        tokenizer_loader = cast(Callable[..., Any], AutoTokenizer.from_pretrained)
        self.tokenizer: Any = tokenizer_loader(MODEL, revision=REVISION, token=False)
        validate_pair_template(self.tokenizer)
        self.model: Any = (
            AutoModelForSequenceClassification.from_pretrained(
                MODEL,
                revision=REVISION,
                token=False,
                torch_dtype=torch.float32,
                attn_implementation="eager",
            )
            .to("cuda")
            .eval()
        )
        if self.model.config.num_labels != 1:
            raise RerankServiceError("RERANK_CLASSIFIER_CONFIG_INVALID")

    def score(self, request: ScoreRequest) -> ScoreResponse:
        import torch

        started = monotonic()
        query = self.tokenizer.encode(request.query, add_special_tokens=False)
        if not 0 < len(query) <= QUERY_TOKENS:
            raise RerankServiceError("RERANK_QUERY_TOKEN_LIMIT")
        special = self.tokenizer.num_special_tokens_to_add(pair=True)
        width = min(PASSAGE_TOKENS, PAIR_TOKENS - len(query) - special)
        pairs: list[dict[str, Any]] = []
        spans: list[tuple[int, int, int]] = []
        lengths = []
        for index, document in enumerate(request.documents):
            tokens = self.tokenizer.encode(document.text, add_special_tokens=False)
            if not tokens:
                raise RerankServiceError("RERANK_EMPTY_TOKEN_PASSAGE")
            lengths.append(len(tokens))
            for start, end in token_windows(len(tokens), width=width, overlap=OVERLAP):
                # Pinned XLM-R template: <s> query </s></s> passage </s>.
                # Transformers v5 no longer exposes the old build_inputs method.
                cls, sep = self.tokenizer.cls_token_id, self.tokenizer.sep_token_id
                ids = [cls, *query, sep, sep, *tokens[start:end], sep]
                if len(ids) > PAIR_TOKENS:
                    raise RerankServiceError("RERANK_PAIR_TOKEN_LIMIT")
                pairs.append({"input_ids": ids, "attention_mask": [1] * len(ids)})
                spans.append((index, start, end))
                if len(pairs) > 256:
                    raise RerankServiceError("RERANK_WINDOW_COUNT_LIMIT")
        if self.device == "cuda":
            torch.cuda.reset_peak_memory_stats()
        values: list[float] = []
        with torch.inference_mode():
            for offset in range(0, len(pairs), 2):
                batch = self.tokenizer.pad(
                    pairs[offset : offset + 2], padding=True, return_tensors="pt"
                )
                batch = {key: value.to(self.device) for key, value in batch.items()}
                values.extend(self.model(**batch).logits.view(-1).float().cpu().tolist())
        scores = []
        for index, document in enumerate(request.documents):
            windows = tuple(
                WindowScore(start=start, end=end, score=value)
                for (owner, start, end), value in zip(spans, values, strict=True)
                if owner == index
            )
            scores.append(
                DocumentScore(
                    id=document.id,
                    score=max(w.score for w in windows),
                    passage_tokens=lengths[index],
                    windows=windows,
                )
            )
        return ScoreResponse(
            model=MODEL,
            revision=REVISION,
            policy=POLICY,
            precision="float32",
            query_tokens=len(query),
            scores=tuple(scores),
            elapsed_seconds=monotonic() - started,
            input_tokens=sum(len(p["input_ids"]) for p in pairs),
            peak_vram_bytes=torch.cuda.max_memory_allocated() if self.device == "cuda" else 0,
        )
