from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from edu_law_eval.contracts import EvaluationCase


class LeakageError(ValueError):
    """Raised when two evaluation/training splits contain overlapping questions."""


def normalize_question(question: str) -> str:
    normalized = unicodedata.normalize("NFC", question).casefold()
    return " ".join(re.findall(r"\w+", normalized, flags=re.UNICODE))


def _token_similarity(left: str, right: str) -> float:
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def validate_no_leakage(
    *splits: Sequence[EvaluationCase], near_duplicate_threshold: float = 0.85
) -> None:
    if not 0 < near_duplicate_threshold <= 1:
        raise ValueError("near_duplicate_threshold must be in (0, 1]")
    normalized = [
        (case, normalize_question(case.question)) for split in splits for case in split
    ]
    for position, (left, left_question) in enumerate(normalized):
        for right, right_question in normalized[position + 1 :]:
            if left.split is right.split:
                continue
            similarity = _token_similarity(left_question, right_question)
            if left_question == right_question or similarity >= near_duplicate_threshold:
                raise LeakageError(
                    f"question leakage between {left.case_id} and {right.case_id} "
                    f"(similarity={similarity:.3f})"
                )


__all__ = ["LeakageError", "normalize_question", "validate_no_leakage"]
