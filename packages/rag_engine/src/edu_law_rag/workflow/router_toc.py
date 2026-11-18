"""ADR-0131 router V13_TOC (F45.10): the table of contents a router reads beside the Hybrid pack.

Most questions the Hybrid pack cannot answer need an Article the pack does not hold at all; a router
that reads only the pack cannot know that Article exists. The outline lists every Article of the
asked regulations — its title and the first words of each Khoản — so the router can name the
Articles an answer needs and the code can check them against the pack. Built from the clean Tree
only; no model call. The text stays data, the ids are all the router can name.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from edu_law_rag.retrieval.sources import CitationMetadata

HEAD_CHARS = 30
TITLE_CHARS = 80
_CLAUSE = re.compile(r":clause_\d+$")
_ARTICLE_NUMBER = re.compile(r":article_(\d+)$")
_YEAR = re.compile(r"_(\d{4})$")


class OutlineSources(Protocol):
    def articles(self, document_id: str) -> tuple[str, ...]: ...

    def resolve(self, node_id: str) -> CitationMetadata: ...

    def resolve_own(self, node_id: str) -> CitationMetadata: ...


@dataclass(frozen=True)
class OutlineEntry:
    id: str  # what the router may name, e.g. "2022/Điều 17"
    article: str  # the Article node id; the router never sees it
    line: str

    def payload(self) -> dict[str, Any]:
        return {"id": self.id, "text": self.line}


def _cut(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[:limit].rsplit(" ", 1)[0]


def regulation_outline(sources: OutlineSources, document_ids: Sequence[str], *,
                       head_chars: int = HEAD_CHARS,
                       title_chars: int = TITLE_CHARS) -> tuple[OutlineEntry, ...]:
    """One line per Article of each regulation, in Tree order: title — head of each Khoản."""
    entries: list[OutlineEntry] = []
    for document_id in document_ids:
        year = _YEAR.search(document_id)
        for article in sources.articles(document_id):
            number = _ARTICLE_NUMBER.search(article)
            if number is None:
                continue
            title = _cut(sources.resolve_own(article).excerpt.split("\n")[0], title_chars)
            heads = [_cut(sources.resolve_own(node).excerpt, head_chars)
                     for node in sources.resolve(article).covered_node_ids if _CLAUSE.search(node)]
            line = title + (" — " + " | ".join(heads) if heads else "")
            entries.append(OutlineEntry(
                id=f"{year.group(1) if year else document_id}/Điều {number.group(1)}",
                article=article, line=line))
    return tuple(entries)


__all__ = ["HEAD_CHARS", "OutlineEntry", "OutlineSources", "regulation_outline"]
