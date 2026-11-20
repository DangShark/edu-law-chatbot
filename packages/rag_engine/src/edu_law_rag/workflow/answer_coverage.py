"""Deterministic answer coverage checks (T164-R P1/P2, experimental, OFF by default).

52 of the 65 wrong answers of the 137 gold-Hierarchical v2.3 cases had every gold node in the
context (T164-R, both branches): the answer step, not retrieval, dropped content. Two failure
shapes are checked here without an LLM reviewer (T109/T116 showed reviewer checklists pass
wrong answers):

- P1 ``QuestionPartsProfile.COORDINATED_V1`` (both branches): a question joining two asks with
  "và" in one sentence ("… tính vào tích lũy không, và điểm có tính vào GPA không?") was one
  question part, so the draft had one section and the second ask could vanish. Such asks become
  separate parts for the answer step only; retrieval keeps its facets.
- P2 ``ScanCoverageProfile.TREE_V1`` (Hierarchical only): a structure scan ("Chương X gồm
  những điều nào, mỗi điều quy định gì?") packs every Article of the scanned Chapter, yet the
  answer listed some of them. Every packed Article under a planned Chapter (by its Tree path)
  must be named by the answer; a missing one goes to repair. Planned single Articles
  are not required: the planner also picks Articles a correct answer does not need (bench-329).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.hierarchical_rag.graph_walk import scans
from edu_law_rag.workflow.grounded import GroundedDraft
from edu_law_rag.workflow.question_scope import extract_question_facets


class QuestionPartsProfile(StrEnum):
    OFF = "OFF"
    COORDINATED_V1 = "COORDINATED_V1"


class ScanCoverageProfile(StrEnum):
    OFF = "OFF"
    TREE_V1 = "TREE_V1"


MAX_PARTS = 4  # QuestionPart ids are Q1..Q4
SCAN_ISSUE = "SCAN_ARTICLE_MISSING"
_ASK_WORD = re.compile(r"\b(?:gì|nào|bao nhiêu|mấy|thế nào|ra sao|đâu|bao lâu|ai)\b", re.I)
_ASK_END = re.compile(r"\b(?:không|chưa)\W*$", re.I)  # "… có được tính không"
_JOIN = re.compile(r",?\s+và\s+", re.I)
_MIN_WORDS = 4
_CHAPTER = re.compile(r":chapter_([ivxlc]+)$")
_ARTICLE = re.compile(r":article_(\d+)(?::|$)")


def _asks(segment: str) -> bool:
    return bool(_ASK_WORD.search(segment) or _ASK_END.search(segment))


def _split_coordinated(part: str) -> list[str]:
    """Split the last sentence of ``part`` at each "và" whose both sides ask something."""
    sentences = re.split(r"(?<=[.!?])\s+", part.strip())
    last = sentences[-1]
    pieces, start = [], 0
    for join in _JOIN.finditer(last):
        left, right = last[start:join.start()], last[join.end():]
        if (_asks(left) and _asks(right) and len(left.split()) >= _MIN_WORDS
                and len(right.split()) >= _MIN_WORDS):
            pieces.append(left.strip(" ,"))
            start = join.end()
    if not pieces:
        return [part]
    pieces.append(last[start:].strip())
    return pieces


def coordinated_parts(question: str) -> tuple[str, ...]:
    """Answer-step question parts: the retrieval facets with coordinated asks split, or the
    facets unchanged when nothing splits or the parts would exceed ``MAX_PARTS``."""
    facets = extract_question_facets(question)
    parts = [piece for part in (facets or (question,)) for piece in _split_coordinated(part)]
    if len(parts) < 2 or len(parts) > MAX_PARTS or len(parts) == len(facets):
        return facets
    return tuple(parts)


@dataclass(frozen=True)
class ScanArticle:
    document_id: str
    article: int
    evidence_labels: tuple[str, ...]


def _chapter_label(section: str) -> str | None:
    match = _CHAPTER.search(section)
    return f"Chương {match.group(1).upper()}" if match else None


def scan_articles(plan: Mapping[str, Any], evidence: Sequence[Evidence]) -> tuple[ScanArticle, ...]:
    """Packed Articles under the Chapters a structure scan planned, in pack order: every unit
    whose Tree path names that Chapter of the same document."""
    if not scans(plan):
        return ()
    articles: dict[tuple[str, int], list[str]] = {}
    for section in plan.get("sections") or ():
        document = section.split(":")[1] if section.count(":") >= 2 else ""
        chapter = _chapter_label(section)
        if chapter is None:
            continue
        for index, item in enumerate(evidence, 1):
            number = _ARTICLE.search(item.node_id)
            if item.document_id == document and number and chapter in item.hierarchy_path:
                articles.setdefault((document, int(number.group(1))), []).append(f"E{index}")
    return tuple(ScanArticle(document, article, tuple(dict.fromkeys(labels)))
                 for (document, article), labels in articles.items())


def missing_scan_articles(draft: GroundedDraft,
                          required: Sequence[ScanArticle]) -> tuple[ScanArticle, ...]:
    """Required Articles the answer never names as "Điều N". A citation alone does not count:
    a listing that cites Điều 12–15 without naming them still omits them (bench-338)."""
    text = "\n".join((draft.answer, *(claim.text for claim in draft.claims)))
    return tuple(item for item in required
                 if not re.search(rf"\bĐiều\s+{item.article}\b", text, re.I))


def scan_feedback(missing: Sequence[ScanArticle]) -> str:
    names = ", ".join(f"Điều {item.article} ({'/'.join(item.evidence_labels)})" for item in missing)
    return (f"Câu hỏi liệt kê theo cấu trúc; câu trả lời còn thiếu {names} có trong evidence. "
            "Nêu đủ từng Điều trong phạm vi được hỏi và nội dung chính của mỗi Điều, "
            "có trích dẫn.")[:900]


__all__ = [
    "MAX_PARTS",
    "SCAN_ISSUE",
    "QuestionPartsProfile",
    "ScanArticle",
    "ScanCoverageProfile",
    "coordinated_parts",
    "missing_scan_articles",
    "scan_articles",
    "scan_feedback",
]
