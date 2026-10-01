"""Conservatively narrow article evidence to an exact, complete clause heading."""

from __future__ import annotations

import re

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.grounded import SourceLookup

_COMPOUND_QUESTION = re.compile(r"so sánh|đối chiếu|khác nhau|\bvà\b|\bhoặc\b", re.IGNORECASE)
_DOCUMENT_SCOPE_TOKENS = frozenset(
    {
        "theo",
        "quy",
        "chế",
        "đào",
        "tạo",
        "năm",
        "văn",
        "bản",
        "quyết",
        "định",
        "số",
        "đhqghn",
    }
)


def _normalized(text: str) -> str:
    return " ".join(text.casefold().split())


def _question_phrases(question: str) -> tuple[str, ...]:
    words = re.findall(r"\w+", question.casefold())
    phrases = {
        " ".join(words[index : index + size])
        for size in (3, 2)
        for index in range(len(words) - size + 1)
        if any(
            token not in _DOCUMENT_SCOPE_TOKENS and not re.fullmatch(r"(?:19|20)\d{2}", token)
            for token in words[index : index + size]
        )
    }
    return tuple(sorted(phrases, key=lambda value: (-len(value.split()), -len(value), value)))


def focus_heading_clause_evidence(
    question: str,
    evidence: tuple[Evidence, ...],
    sources: SourceLookup,
    *,
    required_document_ids: tuple[str, ...],
) -> tuple[Evidence, ...]:
    """Use narrow Tree clauses only when one exact heading matches in every document.

    Ambiguous, compound, or incomplete matches retain the original article evidence.
    """
    if (
        not required_document_ids
        or len(question) > 160
        or _COMPOUND_QUESTION.search(question)
        or not set(required_document_ids).issubset(item.document_id for item in evidence)
    ):
        return evidence

    top_score_by_document = {
        document_id: max(
            item.score for item in evidence if item.document_id == document_id
        )
        for document_id in required_document_ids
    }
    focus_candidates = tuple(
        item
        for item in evidence
        if item.document_id in top_score_by_document
        and item.score == top_score_by_document[item.document_id]
    )
    clauses: list[tuple[Evidence, str, str, tuple[str, ...], int, int]] = []
    for item in focus_candidates:
        for child_id in item.covered_node_ids:
            if not (
                child_id.startswith(f"{item.node_id}:clause_")
                and child_id.count(":") == item.node_id.count(":") + 1
            ):
                continue
            if any(node_id.startswith(f"{child_id}:") for node_id in item.covered_node_ids):
                continue
            try:
                source = sources.resolve(child_id)
            except KeyError:
                return evidence
            if (
                source.document_id != item.document_id
                or source.canonical_page_start < item.page_start
                or source.canonical_page_end > item.page_end
                or _normalized(source.excerpt) not in _normalized(item.text)
            ):
                return evidence
            clauses.append(
                (
                    item,
                    child_id,
                    _normalized(source.excerpt)[:100],
                    source.hierarchy_path,
                    source.canonical_page_start,
                    source.canonical_page_end,
                )
            )

    for phrase in _question_phrases(question):
        matches: dict[str, list[Evidence]] = {
            document_id: [] for document_id in required_document_ids
        }
        for item, child_id, heading, hierarchy, page_start, page_end in clauses:
            if item.document_id not in matches or not re.search(
                rf"\b{re.escape(phrase)}\b", heading
            ):
                continue
            source = sources.resolve(child_id)
            matches[item.document_id].append(
                item.model_copy(
                    update={
                        "node_id": child_id,
                        "text": source.excerpt,
                        "covered_node_ids": (child_id,),
                        "hierarchy_path": hierarchy,
                        "page_start": page_start,
                        "page_end": page_end,
                    }
                )
            )
        if all(len(matches[document_id]) == 1 for document_id in required_document_ids):
            return tuple(matches[document_id][0] for document_id in required_document_ids)
    return evidence


__all__ = ["focus_heading_clause_evidence"]
