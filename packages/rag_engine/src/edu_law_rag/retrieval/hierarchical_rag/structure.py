"""STRUCTURED_V1: deterministic structure operators for the HierarchicalRAG branch (ADR-0107, T153).

They run after HierarchicalRAG retrieval and before article merging and the context budget. They
never call an LLM and never read gold data:

- ``chapter_expand`` puts the Articles of the asked Chapter first ("gồm những điều nào").
- ``follow_references`` adds the target of a Legal Rule Graph ``REFERS_TO``/``EXCEPTION_TO``
  edge right after its source.
- ``align_versions`` adds the ``CORRESPONDS_TO`` counterpart in another asked regulation.
- ``diversify_articles`` keeps at most one unit per Article in the first window for
  enumeration questions ("những trường hợp nào"); displaced units move to the tail.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.rule_graph.contracts import DOCUMENT_ORDER, normalize_term
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.sources import CitationMetadata


class HierarchicalRAGStructureProfile(StrEnum):
    """OFF keeps the measured HierarchicalRAG branch; STRUCTURED_V1 adds the ADR-0107 operators."""

    OFF = "OFF"
    STRUCTURED_V1 = "STRUCTURED_V1"


WINDOW = 5
MAX_ADDED = 3
MAX_ARTICLE_BYTES = 3000
MIN_TITLE_OVERLAP = 2
_STRUCTURE = re.compile(
    r"gồm (những|các) (điều|nội dung)|có (những|các) điều nào|những điều nào|gồm những gì", re.I)
_ENUMERATION = re.compile(
    r"(những|các) trường hợp nào|trong trường hợp nào|liệt kê|(những|các) việc nào", re.I)
_YEARS = {"2010": "vnu_qd_3079_2010", "3079": "vnu_qd_3079_2010",
          "2014": "vnu_qd_5115_2014", "5115": "vnu_qd_5115_2014",
          "2022": "vnu_qd_3626_2022", "3626": "vnu_qd_3626_2022"}
_COHORT = re.compile(r"(khóa|khoá|nhập học|vào trường)\s*(năm\s*)?(qh-?)?\s*\d{4}", re.I)
_REGULATION_WORD = re.compile(r"quy chế|\bqc\b", re.I)
_STOPWORDS = frozenset({
    "của", "và", "các", "những", "về", "trong", "theo", "cho", "với", "là", "có", "được",
    "này", "đó", "thì", "mà", "một", "hay", "hoặc", "từ", "đến", "quy", "chế", "chương",
    "điều", "gồm", "nào", "gì", "đại", "học", "quốc", "gia", "hà", "nội",
})


class Sources(Protocol):
    def resolve(self, node_id: str) -> CitationMetadata: ...

    def article_for(self, node_id: str) -> str | None: ...


@dataclass(frozen=True)
class StructureContext:
    tree: TreeIndex
    sources: Sources
    graph: RuleGraph | None = None


def wants_structure(question: str) -> bool:
    return bool(_STRUCTURE.search(question))


def wants_enumeration(question: str) -> bool:
    return bool(_ENUMERATION.search(question))


def asked_documents(question: str) -> tuple[str, ...]:
    """Regulations named in the question, in corpus order. Decision numbers always count;
    years count only when the question speaks of a regulation, never as a cohort."""
    text = _COHORT.sub(" ", question)
    tokens = set(re.findall(r"\b(3079|5115|3626)\b", text))
    if _REGULATION_WORD.search(text):
        tokens |= set(re.findall(r"\b(2010|2014|2022)\b", text))
    return tuple(d for d in DOCUMENT_ORDER if d in {_YEARS[t] for t in tokens})


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", normalize_term(text)) if w not in _STOPWORDS
            and not w.isdigit() and len(w) > 1}


def _unit(node_id: str, sources: Sources, score: float) -> Evidence:
    meta = sources.resolve(node_id)
    return Evidence(node_id=node_id, covered_node_ids=meta.covered_node_ids or (node_id,),
                    document_id=meta.document_id, text=meta.excerpt,
                    hierarchy_path=meta.hierarchy_path, page_start=meta.canonical_page_start,
                    page_end=meta.canonical_page_end, retrieval_methods=(RetrievalMethod.TREE,),
                    score=score)


def covered_nodes(evidence: Sequence[Evidence]) -> set[str]:
    return {node for item in evidence for node in (item.node_id, *item.covered_node_ids)}


def _chapter_of(tree: TreeIndex, node_id: str) -> str | None:
    current = tree.nodes.get(node_id)
    while current is not None and current.node_type != "CHAPTER":
        current = tree.nodes.get(current.parent_id or "")
    return current.node_id if current is not None else None


def select_chapter(question: str, evidence: Sequence[Evidence], tree: TreeIndex) -> str | None:
    """The Chapter whose title shares most content words with the question, within the
    documents of the first window; else the Chapter holding most first-window units."""
    documents = {item.document_id for item in evidence[:WINDOW]}
    asked = _words(question)
    best, best_overlap = None, 0
    for node in tree.nodes.values():
        if node.node_type != "CHAPTER" or node.document_id not in documents:
            continue
        overlap = len(asked & _words(re.sub(r"^\s*Chương\s+\S+", "", node.text)))
        if overlap > best_overlap:
            best, best_overlap = node.node_id, overlap
    if best is not None and best_overlap >= MIN_TITLE_OVERLAP:
        return best
    votes = Counter(c for item in evidence[:WINDOW] if (c := _chapter_of(tree, item.node_id)))
    return votes.most_common(1)[0][0] if votes else None


def chapter_expand(question: str, evidence: Sequence[Evidence],
                   context: StructureContext) -> tuple[Evidence, ...]:
    if not evidence or not wants_structure(question):
        return tuple(evidence)
    chapter = select_chapter(question, evidence, context.tree)
    if chapter is None:
        return tuple(evidence)
    return expand_chapter(chapter, evidence, context)


def expand_chapter(chapter: str, evidence: Sequence[Evidence],
                   context: StructureContext) -> tuple[Evidence, ...]:
    """The Articles of ``chapter`` first, in order: whole if short, else their first clause."""
    head: list[Evidence] = []
    top = max((item.score for item in evidence), default=1.0)
    for article in (c for c in context.tree.children.get(chapter, ())
                    if context.tree.nodes[c].node_type == "ARTICLE"):
        node = article
        if len(context.sources.resolve(article).excerpt.encode("utf-8")) > MAX_ARTICLE_BYTES:
            clauses = [c for c in context.tree.children.get(article, ())
                       if context.tree.nodes[c].node_type == "CLAUSE"]
            node = clauses[0] if clauses else article
        head.append(_unit(node, context.sources, top))
    shown = covered_nodes(head)
    return (*head, *(item for item in evidence if item.node_id not in shown))


def insert_units(evidence: Sequence[Evidence], position: int, nodes: Sequence[str],
                 sources: Sources) -> tuple[Evidence, ...]:
    if not nodes:
        return tuple(evidence)
    score = evidence[min(position, len(evidence)) - 1].score if evidence else 0.0
    added = [_unit(node, sources, score) for node in nodes]
    return (*evidence[:position], *added, *evidence[position:])


def follow_references(evidence: Sequence[Evidence],
                      context: StructureContext) -> tuple[Evidence, ...]:
    """Referenced provisions support the retrieved ones, so they follow the first window
    instead of displacing a directly retrieved unit."""
    if context.graph is None:
        return tuple(evidence)
    shown = covered_nodes(evidence)
    targets: list[str] = []
    for item in evidence[:WINDOW]:
        for node in (item.node_id, *item.covered_node_ids):
            for edge in context.graph.references_by_node.get(node, ()):
                target = edge.target.node_id
                if edge.source.node_id != node or target in shown or len(targets) >= MAX_ADDED:
                    continue
                targets.append(target)
                shown |= {target, *context.sources.resolve(target).covered_node_ids}
    return insert_units(evidence, WINDOW, targets, context.sources)


def align_versions(question: str, evidence: Sequence[Evidence],
                   context: StructureContext,
                   documents: Iterable[str] | None = None) -> tuple[Evidence, ...]:
    """Fill a gap only: an asked regulation with no unit in the first window gets the
    counterpart of a window unit in its last slot; other counterparts follow the window.

    ``documents`` overrides the regulations named in the question (BookIndex v3 passes the
    planner's COMPARE_VERSIONS scope)."""
    documents = set(asked_documents(question) if documents is None else documents)
    graph = context.graph
    if graph is None or len(documents) < 2:
        return tuple(evidence)

    def counterparts(item: Evidence) -> Iterator[tuple[str, str]]:
        for node in (item.node_id, *item.covered_node_ids):
            for alignment in graph.alignments_by_node.get(node, ()):
                for side in (alignment.older, alignment.newer):
                    if side is not None and side.node_id != node:
                        yield side.node_id, side.document_id

    return fill_versions(evidence, documents, counterparts, context.sources)


def fill_versions(evidence: Sequence[Evidence], documents: set[str],
                  counterparts: Callable[[Evidence], Iterable[tuple[str, str]]],
                  sources: Sources, *, window: int = WINDOW,
                  limit: int = MAX_ADDED, tail: bool = False) -> tuple[Evidence, ...]:
    """The version gap fill of :func:`align_versions` over any ``(node, document)`` source.

    ``window`` units are aligned (ADR-0115 closes versions over every anchor); ``limit`` caps
    the counterparts added. ``tail`` appends the counterparts that fill no gap after every
    retrieved unit instead of after the first window."""
    missing = documents - {item.document_id for item in evidence[:WINDOW]}
    shown = covered_nodes(evidence)
    gap: list[str] = []
    extra: list[str] = []
    for item in evidence[:window]:
        for node_id, document_id in counterparts(item):
            if (node_id in shown or document_id not in documents
                    or len(gap) + len(extra) >= limit):
                continue
            (gap if document_id in missing else extra).append(node_id)
            missing.discard(document_id)
            shown |= {node_id, *sources.resolve(node_id).covered_node_ids}
    expanded = insert_units(evidence, min(WINDOW - 1, len(evidence)), gap, sources)
    return insert_units(expanded, len(expanded) if tail else WINDOW, extra, sources)


def diversify_articles(question: str, evidence: Sequence[Evidence],
                       sources: Sources, enabled: bool | None = None) -> tuple[Evidence, ...]:
    """``enabled`` replaces the enumeration pattern when the planner decided the intent."""
    if not (wants_enumeration(question) if enabled is None else enabled):
        return tuple(evidence)
    head: list[Evidence] = []
    tail: list[Evidence] = []
    seen: set[str] = set()
    for item in evidence:
        article = sources.article_for(item.node_id) or item.node_id
        if len(head) < WINDOW and article not in seen:
            head.append(item)
            seen.add(article)
        else:
            tail.append(item)
    return (*head, *tail)


def apply_structure(question: str, evidence: Sequence[Evidence],
                    context: StructureContext) -> tuple[Evidence, ...]:
    """STRUCTURED_V1 in its fixed order: chapter, references, versions, diversity."""
    expanded = chapter_expand(question, evidence, context)
    expanded = follow_references(expanded, context)
    expanded = align_versions(question, expanded, context)
    return diversify_articles(question, expanded, context.sources)
