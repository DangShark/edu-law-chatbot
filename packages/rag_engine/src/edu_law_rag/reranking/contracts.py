"""Versioned classifier contract; scores are relevance logits, not legal confidence."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

MODEL = "AITeamVN/Vietnamese_Reranker"
REVISION = "f536976248403314225d7fdfdbc87f0e9516a54e"
POLICY = "TOKEN_WINDOWS_MAX_V1"
PAIR_TOKENS = 2304
QUERY_TOKENS = 256
PASSAGE_TOKENS = 2048
OVERLAP = 256
MAX_BODY_BYTES = 524288


class RerankServiceError(Exception):
    """Sanitized operational error with no credentials or document body."""


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, populate_by_name=True, alias_generator=to_camel
    )


class ScoreDocument(Model):
    id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=100000)


class ScoreRequest(Model):
    query: str = Field(min_length=1, max_length=10000)
    documents: tuple[ScoreDocument, ...] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_input(self) -> "ScoreRequest":
        if len({d.id for d in self.documents}) != len(self.documents):
            raise ValueError("duplicate document IDs")
        if sum(len(d.text.encode()) for d in self.documents) > 262144:
            raise ValueError("request text exceeds byte limit")
        return self


class WindowScore(Model):
    start: int = Field(ge=0, strict=True)
    end: int = Field(ge=1, strict=True)
    score: float = Field(allow_inf_nan=False)


class DocumentScore(Model):
    id: str
    score: float = Field(allow_inf_nan=False)
    passage_tokens: int = Field(ge=1, strict=True)
    windows: tuple[WindowScore, ...] = Field(min_length=1, max_length=256)


class ScoreResponse(Model):
    model: str
    revision: str
    policy: str
    precision: Literal["float32"]
    query_tokens: int = Field(ge=1, le=QUERY_TOKENS, strict=True)
    scores: tuple[DocumentScore, ...] = Field(min_length=1, max_length=128)
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)
    input_tokens: int = Field(ge=1, strict=True)
    peak_vram_bytes: int = Field(default=0, ge=0, strict=True)


def validate_scores(request: ScoreRequest, response: ScoreResponse) -> None:
    if (response.model, response.revision, response.policy) != (MODEL, REVISION, POLICY):
        raise RerankServiceError("RERANK_MODEL_IDENTITY_MISMATCH")
    if [s.id for s in response.scores] != [d.id for d in request.documents]:
        raise RerankServiceError("RERANK_SCORE_IDS_MISMATCH")
    for item in response.scores:
        covered = 0
        for index, window in enumerate(item.windows):
            if (
                window.start > covered
                or window.end <= window.start
                or window.end > item.passage_tokens
                or window.end - window.start > PASSAGE_TOKENS
                or (index == 0 and window.start != 0)
                or (index > 0 and window.end <= covered)
            ):
                raise RerankServiceError("RERANK_WINDOW_COVERAGE_INVALID")
            covered = window.end
        if covered != item.passage_tokens or item.score != max(w.score for w in item.windows):
            raise RerankServiceError("RERANK_WINDOW_AGGREGATE_INVALID")
