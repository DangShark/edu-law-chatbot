"""ADR-0125 B4: append the structural neighbours of the leading Articles at the END of the context.

On capability-v1 (dev) 58 of 126 missing gold units were another Khoản of an Article already in
the context, 9 the Article's own lead and 3 an Article the context refers to. Putting whole
Articles first pushed the gold of correct answers deeper (105/168), and wrong answers already had
their gold deeper than right ones, so the ranked units keep their place: neighbours go after
them, and the ranked tail is trimmed to keep the byte budget. No model call.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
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


def structural_neighbours(evidence: Sequence[Evidence], sources: PackingSources,
                          top_articles: int = TOP_ARTICLES,
                          ) -> tuple[tuple[Evidence, ...], tuple[Evidence, ...]]:
    """``(local, referenced)``: units of the first ``top_articles`` Articles not yet in the
    context (the Article's own lead, each uncovered Khoản with its Điểm), and the Articles of the
    same regulation that their units name ("Điều N"), whole."""
    covered: set[str] = set()
    for item in evidence:
        covered.update(item.covered_node_ids or (item.node_id,))

    def is_covered(node_id: str) -> bool:
        return node_id in covered or any(node_id.startswith(f"{c}:") for c in covered)

    leading: list[str] = []
    for item in evidence:
        article = sources.article_for(item.node_id)
        if article is not None and article not in leading:
            leading.append(article)
    leading = leading[:top_articles]
    added: list[Evidence] = []
    for article in leading:
        nodes = sources.resolve(article).covered_node_ids or (article,)
        if not is_covered(article):  # clause-level units only: the lead is not in context
            own = sources.resolve_own(article)
            if own.excerpt.strip():
                added.append(_unit(own, article, (article,)))
        for clause in (n for n in nodes if _CLAUSE.search(n)):
            members = tuple(n for n in nodes if n == clause or n.startswith(f"{clause}:"))
            if any(is_covered(member) for member in members):
                continue
            added.append(_unit(sources.resolve_group(clause, members), clause, members))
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
                         top_articles: int = TOP_ARTICLES) -> PackingResult:
    """Ranked units first, then the local neighbours (the ranked tail beyond ``HEAD_KEPT`` is
    trimmed to make room for them), then referenced Articles only in the room left — on dev they
    gained as many cases as trimming for them lost. All within ``budget`` bytes."""
    if budget < 1:
        raise ValueError("Context budget must be positive")
    ranked = list(evidence)
    local, referenced = structural_neighbours(evidence, sources, top_articles)
    neighbours = list(local)
    if not neighbours and not referenced:
        return PackingResult(tuple(ranked))
    trimmed: list[str] = []
    while (sum(map(_size, ranked)) + sum(map(_size, neighbours)) > budget
           and len(ranked) > HEAD_KEPT):
        trimmed.append(ranked.pop().node_id)
    used = sum(map(_size, ranked))
    kept: list[Evidence] = []
    for item in (*neighbours, *referenced):
        if used + _size(item) <= budget:
            kept.append(item)
            used += _size(item)
    return PackingResult((*ranked, *kept), tuple(item.node_id for item in kept), tuple(trimmed))


__all__ = ["HEAD_KEPT", "TOP_ARTICLES", "PackingResult", "PackingSources",
           "pack_with_neighbours", "structural_neighbours"]
