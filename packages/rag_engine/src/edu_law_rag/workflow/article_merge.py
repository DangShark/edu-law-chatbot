"""Whole-article presentation of short articles (ADR-0099 ``ARTICLE_MERGE_V1``).

When a selected unit belongs to an article whose full text is short, the article
is presented once, at the rank of its best unit, covering all its clauses and
points; later sibling units of that article are dropped. Longer articles keep
their clause-level units. This mirrors the native HybridRAG chunker, which keeps
short articles whole. Ranking is unchanged; only the presentation unit grows.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Protocol

import yaml
from pydantic import Field

from edu_law_rag.retrieval.contracts import ContractModel, Evidence
from edu_law_rag.retrieval.sources import CitationMetadata

ARTICLE_MERGE_CONFIG = Path("configs/retrieval/article-merge-v1.yaml")


class EvidenceUnitProfile(StrEnum):
    LEGACY = "LEGACY"
    ARTICLE_MERGE_V1 = "ARTICLE_MERGE_V1"


class ArticleMergeSettings(ContractModel):
    max_article_bytes: int = Field(ge=1, le=36000)
    head_units: int | None = Field(default=None, ge=1)
    selection_receipt: str = Field(min_length=1)

    @classmethod
    def load(cls, root: Path) -> ArticleMergeSettings:
        return cls.model_validate(
            yaml.safe_load((root / ARTICLE_MERGE_CONFIG).read_text(encoding="utf-8"))
        )


class ArticleSources(Protocol):
    def resolve(self, node_id: str) -> CitationMetadata: ...

    def article_for(self, node_id: str) -> str | None: ...


def merge_short_articles(
    evidence: Sequence[Evidence], sources: ArticleSources, max_article_bytes: int,
    head_units: int | None = None,
) -> tuple[Evidence, ...]:
    """Merge within the first ``head_units`` presented units; the tail keeps its
    clause units (minus those already shown inside a merged article) so the fixed
    context budget still covers as many distinct provisions as before."""
    if max_article_bytes < 1 or (head_units is not None and head_units < 1):
        raise ValueError("Merge threshold and head window must be positive")
    merged: set[str] = set()
    output: list[Evidence] = []
    for item in evidence:
        article_id = sources.article_for(item.node_id)
        if article_id is not None and article_id in merged:
            continue  # Already presented inside its whole article.
        if article_id is None or (head_units is not None and len(output) >= head_units):
            output.append(item)
            continue
        article = sources.resolve(article_id)
        if len(article.excerpt.encode("utf-8")) > max_article_bytes:
            output.append(item)
            continue
        if article.document_id != item.document_id:
            raise ValueError("Article unit crosses the evidence document")
        merged.add(article_id)
        output.append(item.model_copy(update={
            "node_id": article_id,
            "text": article.excerpt,
            "covered_node_ids": article.covered_node_ids or (article_id,),
            "hierarchy_path": article.hierarchy_path,
            "page_start": article.canonical_page_start,
            "page_end": article.canonical_page_end,
        }))
    return tuple(output)


def cap_context_bytes(evidence: Sequence[Evidence], budget: int) -> tuple[Evidence, ...]:
    """Keep order; skip units that no longer fit the byte budget after merging."""
    if budget < 1:
        raise ValueError("Context budget must be positive")
    selected: list[Evidence] = []
    used = 0
    for item in evidence:
        size = len(item.text.encode("utf-8"))
        if used + size > budget:
            continue
        used += size
        selected.append(item)
    return tuple(selected)


__all__ = [
    "ARTICLE_MERGE_CONFIG",
    "ArticleMergeSettings",
    "ArticleSources",
    "EvidenceUnitProfile",
    "cap_context_bytes",
    "merge_short_articles",
]
