"""Offline completeness witnesses owned by the candidate answer, not reference."""

from __future__ import annotations

import json
from typing import Any, Literal

from edu_law_rag.retrieval.contracts import ContractModel
from pydantic import ConfigDict, Field


class ChecklistClaim(ContractModel):
    claim_id: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=2000)


class AnswerWitness(ContractModel):
    model_config = ConfigDict(str_strip_whitespace=False)
    claim_id: str = Field(min_length=1)
    status: Literal["PRESENT", "ABSENT", "CONTRADICTED"]
    start: int | None = Field(ge=0, strict=True)
    end: int | None = Field(ge=0, strict=True)
    text: str


class WitnessJudgment(ContractModel):
    citation_score: int = Field(ge=0, le=1, strict=True)
    reasoning_score: int = Field(ge=0, le=1, strict=True)
    conclusion_score: int = Field(ge=0, le=1, strict=True)
    citation_reason: str = Field(min_length=1, max_length=500)
    reasoning_reason: str = Field(min_length=1, max_length=500)
    conclusion_reason: str = Field(min_length=1, max_length=500)
    error_type: str | None = Field(max_length=160)
    required_claims: tuple[AnswerWitness, ...] = Field(min_length=1, max_length=32)


def validate_witness_judgment(
    result: WitnessJudgment,
    *,
    answer: str,
    checklist: tuple[ChecklistClaim, ...],
) -> WitnessJudgment:
    ids = [claim.claim_id for claim in checklist]
    actual = [claim.claim_id for claim in result.required_claims]
    if not ids or len(ids) != len(set(ids)) or len(actual) != len(ids) or set(actual) != set(ids):
        raise ValueError("Witness checklist IDs must be an exact bijection")
    for witness in result.required_claims:
        if witness.status == "ABSENT":
            if witness.start is not None or witness.end is not None or witness.text:
                raise ValueError("An absent claim has no answer witness")
        elif (
            witness.start is None
            or witness.end is None
            or not 0 <= witness.start < witness.end <= len(answer)
            or not witness.text.strip()
            or answer[witness.start : witness.end] != witness.text
        ):
            raise ValueError("Witness does not belong to the exact candidate answer")
        if witness.status != "PRESENT" and result.conclusion_score != 0:
            raise ValueError("A missing or contradicted requirement cannot have Conclusion1")
    if (
        all((result.citation_score, result.reasoning_score, result.conclusion_score))
        and result.error_type is not None
    ):
        raise ValueError("All-pass cannot declare a residual scoring defect")
    return result


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in witness judgment")
        result[key] = value
    return result


def parse_witness_json(
    raw: str,
    *,
    answer: str,
    checklist: tuple[ChecklistClaim, ...],
) -> WitnessJudgment:
    payload = json.loads(raw, object_pairs_hook=_unique_object)
    return validate_witness_judgment(
        WitnessJudgment.model_validate(payload), answer=answer, checklist=checklist
    )


def answer_span_catalog(answer: str) -> list[dict[str, Any]]:
    """Expose exact character offsets so a judge need not count Vietnamese text.

    Cover every character; windows are presentation units, not semantic claims.
    """
    spans = []
    offset = 0
    for line in answer.splitlines(keepends=True):
        for local in range(0, len(line), 500):
            text = line[local : local + 500]
            spans.append({"start": offset + local, "end": offset + local + len(text), "text": text})
        offset += len(line)
    return spans
