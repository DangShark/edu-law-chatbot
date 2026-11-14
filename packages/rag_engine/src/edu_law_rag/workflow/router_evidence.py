"""Router V9 (F21.2): the compact view of the Hybrid retrieval that the router reads.

Whether an answer needs a second provision is rarely visible in a short question, but it is often
visible in the provisions themselves. The router sees the best-ranked Articles, cut to a byte
budget; the text stays untrusted data and the ids are all it can name.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence

ROUTER_DIGEST_BYTES = 8000
ROUTER_ARTICLE_BYTES = 1000
# F21.9 router V10: whole Articles. 1000 bytes kept every gold passage readable on 63% of v2.3,
# the top 8 whole Articles on 94%; the top 8 are read from the answer's own 24 KB context.
ROUTER_CONTEXT_ARTICLES = 8
ROUTER_CONTEXT_BYTES = 24000
_SMALLEST_ARTICLE_BYTES = 200
_ARTICLE = re.compile(r"^(.*?:article_\d+)")
# What makes two Articles depend on each other; CORRESPONDS_TO only pairs versions of a rule.
_DEPENDENCY_RELATIONS = frozenset({"REFERS_TO", "EXCEPTION_TO", "REQUIRES", "PARAMETER_OF",
                                   "LEADS_TO"})


@dataclass(frozen=True)
class RouterArticle:
    id: str
    document_id: str
    location: str
    text: str
    node_key: str = ""  # the code's own handle on the Article; the LLM never sees it

    def payload(self) -> dict[str, Any]:
        return {"id": self.id, "document_id": self.document_id, "location": self.location,
                "text": self.text}


@dataclass(frozen=True)
class RouterHeading:
    """F29 router V10.2: an Article of the Hybrid candidate pool beyond the whole-text ones,
    shown by its heading only so the router can name it when the decisive rule is there."""

    id: str
    document_id: str
    location: str
    heading: str
    node_key: str = ""

    def payload(self) -> dict[str, Any]:
        return {"id": self.id, "document_id": self.document_id, "location": self.location,
                "heading": self.heading}


# F29: the pool Articles ranked 9–30 (after the 8 whole Articles), one heading each.
ROUTER_MORE_ARTICLES = 22
ROUTER_HEADING_CHARS = 120


def article_headings(
    pool: Sequence[str], shown: Iterable[str], heading_of: Any, *,
    limit: int = ROUTER_MORE_ARTICLES,
) -> tuple[RouterHeading, ...]:
    """The pool's Articles not already shown, best first, as headings ``B1``, ``B2``...

    ``heading_of(article_key)`` returns ``(document_id, location, heading)`` or ``None`` for an
    Article the source tree does not know; such Articles are skipped."""
    seen = set(shown)
    headings: list[RouterHeading] = []
    for key in pool:
        if len(headings) >= limit:
            break
        if key in seen:
            continue
        seen.add(key)
        resolved = heading_of(key)
        if resolved is None:
            continue
        document_id, location, heading = resolved
        headings.append(RouterHeading(id=f"B{len(headings) + 1}", document_id=document_id,
                                      location=location,
                                      heading=" ".join(heading.split())[:ROUTER_HEADING_CHARS],
                                      node_key=key))
    return tuple(headings)


class ArticleLinks:
    """Pairs of Articles a verified graph release joins, in either direction."""

    def __init__(self, pairs: Iterable[tuple[str, str]]) -> None:
        self._pairs = frozenset(frozenset((article_key(first), article_key(second)))
                                for first, second in pairs
                                if article_key(first) != article_key(second))

    @classmethod
    def from_graph(cls, graph_edges: Iterable[Any], references: Iterable[Any]) -> ArticleLinks:
        """Graph v3 dependency edges and the explicit references of the Legal Rule Graph."""
        pairs = [(edge.source, edge.target) for edge in graph_edges
                 if edge.relation.value in _DEPENDENCY_RELATIONS]
        pairs += [(edge.source.node_id, edge.target.node_id) for edge in references]
        return cls(pairs)

    def __len__(self) -> int:
        return len(self._pairs)

    def joined(self, keys: Sequence[str]) -> bool:
        return any(frozenset((first, second)) in self._pairs
                   for index, first in enumerate(keys) for second in keys[index + 1:])


def article_key(node_id: str) -> str:
    """The Article a node belongs to; a node outside any Article is its own key."""
    match = _ARTICLE.match(node_id)
    return match.group(1) if match else node_id


def article_location(hierarchy_path: Sequence[str]) -> str:
    """The path down to the Article, without the clause or point below it."""
    path = list(hierarchy_path)
    for index, part in enumerate(path):
        if part.startswith("Điều"):
            path = path[:index + 1]
            break
    return " > ".join(path)


def cut_utf8(text: str, limit: int) -> str:
    """At most ``limit`` UTF-8 bytes, never splitting a character."""
    return text.encode("utf-8")[:limit].decode("utf-8", errors="ignore").strip()


def article_digest(evidence: Sequence[Evidence], *, total_bytes: int = ROUTER_DIGEST_BYTES,
                   article_bytes: int = ROUTER_ARTICLE_BYTES,
                   max_articles: int | None = None) -> tuple[RouterArticle, ...]:
    """The units grouped by Article, the best-scoring Article first, within both byte budgets."""
    if total_bytes < 1 or article_bytes < 1:
        raise ValueError("Router digest budgets must be positive")
    groups: dict[str, list[Evidence]] = {}
    for item in sorted(evidence, key=lambda unit: -unit.score):
        groups.setdefault(article_key(item.node_id), []).append(item)
    digest: list[RouterArticle] = []
    used = 0
    for key, units in groups.items():
        if max_articles is not None and len(digest) >= max_articles:
            break
        if total_bytes - used < min(article_bytes, _SMALLEST_ARTICLE_BYTES):
            break  # a few leftover bytes of an Article tell the router nothing
        text = cut_utf8("\n".join(unit.text for unit in units),
                        min(article_bytes, total_bytes - used))
        digest.append(RouterArticle(id=f"A{len(digest) + 1}", document_id=units[0].document_id,
                                    location=article_location(units[0].hierarchy_path), text=text,
                                    node_key=key))
        used += len(text.encode("utf-8"))
    return tuple(digest)
