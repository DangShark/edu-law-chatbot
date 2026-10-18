from types import SimpleNamespace

import pytest
import torch
from edu_law_rag.reranking.classifier import VietnameseClassifier, validate_pair_template
from edu_law_rag.reranking.contracts import (
    RerankServiceError,
    ScoreDocument,
    ScoreRequest,
    validate_scores,
)


class Tokenizer:
    cls_token_id = 1
    sep_token_id = 2

    def encode(self, text, **kwargs):
        return [ord(c) for c in text]

    def __call__(self, left, right, **kwargs):
        return {
            "input_ids": [1, *self.encode(left), 2, 2, *self.encode(right), 2]
            if right
            else [1, *self.encode(left), 2]
        }

    def num_special_tokens_to_add(self, **kwargs):
        return 4

    def pad(self, pairs, **kwargs):
        width = max(len(p["input_ids"]) for p in pairs)
        return {
            "input_ids": torch.tensor(
                [p["input_ids"] + [0] * (width - len(p["input_ids"])) for p in pairs]
            )
        }


class Model:
    def __init__(self):
        self.batches = []

    def __call__(self, **batch):
        assert not torch.is_grad_enabled()
        self.batches.append(batch["input_ids"])
        return SimpleNamespace(logits=batch["input_ids"].max(dim=1).values[:, None])


def backend():
    result = VietnameseClassifier.__new__(VietnameseClassifier)
    result.tokenizer, result.model, result.device = Tokenizer(), Model(), "cpu"
    return result


def test_real_scoring_path_covers_tail_with_no_truncation_and_bounded_batches():
    scorer = backend()
    request = ScoreRequest(
        query="q" * 256, documents=(ScoreDocument(id="doc", text="a" * 4300 + "\u9999"),)
    )
    result = scorer.score(request)
    validate_scores(request, result)
    score = result.scores[0]
    assert score.score == ord("\u9999")
    assert score.windows[-1].end == 4301
    assert all(batch.shape[0] <= 2 and batch.shape[1] <= 2304 for batch in scorer.model.batches)
    assert result.input_tokens == sum((w.end - w.start) + 260 for w in score.windows)


def test_long_query_fails_before_inference():
    scorer = backend()
    request = ScoreRequest(query="q" * 257, documents=(ScoreDocument(id="d", text="abc"),))
    with pytest.raises(RerankServiceError, match="QUERY_TOKEN_LIMIT"):
        scorer.score(request)
    assert scorer.model.batches == []


def test_pair_template_check_handles_empty_pair_backend_semantics():
    validate_pair_template(Tokenizer())
    assert Tokenizer()("", "")["input_ids"] == [1, 2]


def test_wrong_special_token_template_is_rejected():
    tokenizer = Tokenizer()
    tokenizer.cls_token_id = 99
    with pytest.raises(RerankServiceError, match="PAIR_TEMPLATE"):
        validate_pair_template(tokenizer)
