"""ADR-0125 B4: append the structural neighbours of the leading Articles at the END of the context.

On capability-v1 (dev) 58 of 126 missing gold units were another Khoản of an Article already in
the context, 9 the Article's own lead and 3 an Article the context refers to. Putting whole
Articles first pushed the gold of correct answers deeper (105/168), and wrong answers already had
their gold deeper than right ones, so the ranked units keep their place: neighbours go after
them, and the ranked tail is trimmed to keep the byte budget. No model call.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata

TOP_ARTICLES = 3
HEAD_KEPT = 5  # ranked units never trimmed to make room
_CLAUSE = re.compile(r":clause_\d+$")
_ARTICLE = re.compile(r"^(?P<prefix>.+:attached_regulation):article_\d+$")
# "Điều N" of this regulation; not an Article of the issuing decision or of another legal act.
_REFERENCE = re.compile(
    r"\bĐiều\s+(\d+)\b(?!\s+(?:của|tại)\s+(?:Quyết định|Luật|Nghị định|Thông tư))")


class PackingSources(Protocol):
    def resolve(self, node_id: str) -> CitationMetadata: ...

    def resolve_own(self, node_id: str) -> CitationMetadata: ...

    def resolve_group(self, root_node_id: str, node_ids: tuple[str, ...]) -> CitationMetadata: ...

    def article_for(self, node_id: str) -> str | None: ...


@dataclass(frozen=True)
class PackingResult:
    evidence: tuple[Evidence, ...]
    added: tuple[str, ...] = ()
    trimmed: tuple[str, ...] = ()


def _size(item: Evidence) -> int:
    return len(item.text.encode("utf-8"))


def _unit(meta: CitationMetadata, node_id: str, covered: tuple[str, ...]) -> Evidence:
    return Evidence(node_id=node_id, document_id=meta.document_id, text=meta.excerpt,
                    covered_node_ids=covered, hierarchy_path=meta.hierarchy_path,
                    page_start=meta.canonical_page_start, page_end=meta.canonical_page_end,
                    retrieval_methods=(RetrievalMethod.TREE,), score=0.0)


@dataclass(frozen=True)
class ArticleGap:
    """A part of an Article the context does not hold: its own lead, or one Khoản with its Điểm."""

    node_id: str
    members: tuple[str, ...]
    is_lead: bool


def coverage_test(evidence: Sequence[Evidence]) -> Callable[[str], bool]:
    """Whether a Tree node is inside the context (the node or an ancestor of it is covered)."""
    covered: set[str] = set()
    for item in evidence:
        covered.update(item.covered_node_ids or (item.node_id,))

    def is_covered(node_id: str) -> bool:
        return node_id in covered or any(node_id.startswith(f"{c}:") for c in covered)

    return is_covered


def article_gaps(article: str, is_covered: Callable[[str], bool],
                 sources: PackingSources) -> tuple[ArticleGap, ...]:
    """The lead (when the context holds clause units only) and each uncovered Khoản of
    ``article``, in Tree order. Shared by B4 and router V12 (ADR-0131), so both see one view."""
    nodes = sources.resolve(article).covered_node_ids or (article,)
    gaps: list[ArticleGap] = []
    if not is_covered(article):
        gaps.append(ArticleGap(article, (article,), True))
    for clause in (n for n in nodes if _CLAUSE.search(n)):
        members = tuple(n for n in nodes if n == clause or n.startswith(f"{clause}:"))
        if not any(is_covered(member) for member in members):
            gaps.append(ArticleGap(clause, members, False))
    return tuple(gaps)


def structural_neighbours(evidence: Sequence[Evidence], sources: PackingSources,
                          top_articles: int = TOP_ARTICLES,
                          ) -> tuple[tuple[Evidence, ...], tuple[Evidence, ...]]:
    """``(local, referenced)``: units of the first ``top_articles`` Articles not yet in the
    context (the Article's own lead, each uncovered Khoản with its Điểm), and the Articles of the
    same regulation that their units name ("Điều N"), whole."""
    is_covered = coverage_test(evidence)

    leading: list[str] = []
    for item in evidence:
        article = sources.article_for(item.node_id)
        if article is not None and article not in leading:
            leading.append(article)
    leading = leading[:top_articles]
    added: list[Evidence] = []
    for article in leading:
        for gap in article_gaps(article, is_covered, sources):
            if gap.is_lead:  # clause-level units only: the lead is not in context
                own = sources.resolve_own(article)
                if own.excerpt.strip():
                    added.append(_unit(own, article, (article,)))
            else:
                added.append(_unit(sources.resolve_group(gap.node_id, gap.members),
                                   gap.node_id, gap.members))
    referenced: list[str] = []
    for item in evidence:
        article = sources.article_for(item.node_id)
        match = _ARTICLE.match(article or "")
        if article not in leading or match is None:
            continue
        for number in _REFERENCE.findall(item.text):
            target = f"{match.group('prefix')}:article_{number}"
            if target != article and target not in referenced:
                referenced.append(target)
    whole: list[Evidence] = []
    for target in referenced:
        try:
            meta = sources.resolve(target)
        except KeyError:
            continue
        if not is_covered(target) and target not in leading:
            whole.append(_unit(meta, target, meta.covered_node_ids or (target,)))
    return tuple(added), tuple(whole)


def pack_with_neighbours(evidence: Sequence[Evidence], sources: PackingSources, budget: int,
                         top_articles: int = TOP_ARTICLES,
                         kept: Callable[[Evidence], bool] | None = None) -> PackingResult:
    """Ranked units first, then the local neighbours (the ranked tail beyond ``HEAD_KEPT`` is
    trimmed to make room for them), then referenced Articles only in the room left — on dev they
    gained as many cases as trimming for them lost. All within ``budget`` bytes.

    F46.3: a ranked unit ``kept`` accepts is never trimmed for a neighbour; the trim takes the
    last unit it does not protect, and neighbours fit only into the room that leaves."""
    if budget < 1:
        raise ValueError("Context budget must be positive")
    ranked = list(evidence)
    local, referenced = structural_neighbours(evidence, sources, top_articles)
    neighbours = list(local)
    if not neighbours and not referenced:
        return PackingResult(tuple(ranked))
    trimmed: list[str] = []
    while sum(map(_size, ranked)) + sum(map(_size, neighbours)) > budget:
        index = next((i for i in range(len(ranked) - 1, HEAD_KEPT - 1, -1)
                      if kept is None or not kept(ranked[i])), None)
        if index is None:
            break
        trimmed.append(ranked.pop(index).node_id)
    used = sum(map(_size, ranked))
    appended: list[Evidence] = []
    for item in (*neighbours, *referenced):
        if used + _size(item) <= budget:
            appended.append(item)
            used += _size(item)
    return PackingResult((*ranked, *appended), tuple(item.node_id for item in appended),
                         tuple(trimmed))


def walked_units(origins: object) -> Callable[[Evidence], bool]:
    """F46.3: whether a unit holds a node the Graph v3 walk added (``bookIndexRelations``
    labels ``GRAPH_V3:<relation>:<hop>``), by its own id or a node it covers (an Article merge)."""
    walked = (frozenset(node for node, label in origins.items()
                        if str(label).startswith("GRAPH_V3:"))
              if isinstance(origins, dict) else frozenset())

    def is_walked(item: Evidence) -> bool:
        return item.node_id in walked or any(n in walked for n in item.covered_node_ids)

    return is_walked


__all__ = ["HEAD_KEPT", "TOP_ARTICLES", "ArticleGap", "PackingResult", "PackingSources",
           "article_gaps", "coverage_test", "pack_with_neighbours", "structural_neighbours",
           "walked_units"]
