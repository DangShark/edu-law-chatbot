# Ported from the source-grounded HierarchicalRAG legal adapter; see README.md.
"""Deterministic query features used by legal evidence retrieval."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


@dataclass(frozen=True)
class QueryProfile:
    target_documents: tuple[str, ...]
    comparison: bool
    enumeration: bool
    threshold: bool
    exception: bool
    explicit_document_filter: bool = False
    content_query: str = ""

    @property
    def exhaustive_family(self) -> bool:
        return self.enumeration


COMPARISON_MARKERS = (
    "so sánh",
    "khác nhau",
    "thay đổi",
    "giữa các",
    "giữa 20",
    "qua các",
    "từ quy chế",
)
ENUMERATION_MARKERS = (
    "liệt kê",
    "tất cả",
    "đầy đủ",
    "bao gồm",
    "gồm những",
    "các nhóm",
    "những điểm",
    "những điều kiện",
    "các điều kiện",
    "các trường hợp",
    "các hành vi",
    "các thành phần",
)
THRESHOLD_MARKERS = (
    "ngưỡng",
    "mức điểm",
    "tối thiểu",
    "tối đa",
    "bao nhiêu tín chỉ",
    "điểm trung bình",
)
EXCEPTION_MARKERS = ("ngoại lệ", "không áp dụng", "trừ trường hợp", "trừ khi", "riêng đối với")


def _metadata_aliases(document_id: str) -> set[str]:
    return set(re.findall("(?<!\\d)\\d{4}(?!\\d)", document_id))


def profile_question(
    question: str, document_ids: set[str], *, resolve_document_aliases: bool = False
) -> QueryProfile:
    text = normalize(question)
    comparison = any(marker in text for marker in COMPARISON_MARKERS)
    enumeration = any(marker in text for marker in ENUMERATION_MARKERS)
    threshold = any(marker in text for marker in THRESHOLD_MARKERS)
    exception = any(marker in text for marker in EXCEPTION_MARKERS)
    if resolve_document_aliases:
        matched_aliases = {
            alias
            for document_id in document_ids
            for alias in _metadata_aliases(document_id)
            if re.search(f"(?<!\\d){re.escape(alias)}(?!\\d)", text)
        }
        explicit = sorted(
            document_id
            for document_id in document_ids
            if _metadata_aliases(document_id) & matched_aliases
        )
        if len(explicit) >= 2:
            comparison = True
        content_query = text
        for alias in sorted(matched_aliases, key=len, reverse=True):
            content_query = re.sub(f"(?<!\\d){re.escape(alias)}(?!\\d)", " ", content_query)
        if explicit:
            content_query = re.sub("\\b(?:quyết định|quy chế|qđ|đhqghn)\\b", " ", content_query)
        content_query = " ".join(content_query.split()) or text
    else:
        years = set(re.findall("(?<!\\d)(?:19|20)\\d{2}(?!\\d)", text))
        explicit = sorted(
            document_id
            for document_id in document_ids
            if any(year in document_id for year in years)
        )
        content_query = text
    targets = explicit or (sorted(document_ids) if comparison else [])
    return QueryProfile(
        target_documents=tuple(targets),
        comparison=comparison,
        enumeration=enumeration,
        threshold=threshold,
        exception=exception,
        explicit_document_filter=resolve_document_aliases and bool(explicit),
        content_query=content_query,
    )
