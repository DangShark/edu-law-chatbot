"""Literal source witnesses: whitespace tolerance is not semantic entailment."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from edu_law_rag.providers.diagnostics import ConstraintPath, OutputConstraintError
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.sources import CitationMetadata

if TYPE_CHECKING:
    from edu_law_rag.workflow.grounded import SourceLookup


@dataclass(frozen=True)
class QuoteSpan:
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class SourceWitness:
    evidence_id: str
    node_id: str
    document_id: str
    presented: QuoteSpan
    canonical: QuoteSpan | None


def _literal_pattern(quote: str) -> re.Pattern[str]:
    return re.compile(r"\s+".join(re.escape(part) for part in quote.split()))


def find_quote_span(text: str, quote: str) -> QuoteSpan | None:
    """Match only whitespace variants, materializing original text and offsets."""
    if not quote.strip():
        return None
    match = _literal_pattern(quote).search(text)
    return QuoteSpan(match.start(), match.end(), match.group()) if match else None


def evidence_index(
    evidence_id: str, count: int, *, field_path: ConstraintPath = "$",
) -> int:
    """Bound untrusted ASCII labels before converting even a single integer."""
    if (
        count < 1 or not re.fullmatch(r"E[1-9][0-9]*", evidence_id)
        or len(evidence_id) - 1 > len(str(count))
    ):
        raise OutputConstraintError("SOURCE_EVIDENCE", field_path=field_path)
    index = int(evidence_id[1:]) - 1
    if index >= count:
        raise OutputConstraintError("SOURCE_EVIDENCE", field_path=field_path)
    return index


def _primary_body_visible(shown: Evidence, meta: CitationMetadata, sources: SourceLookup) -> bool:
    """Displayed spans must trace to selected canonical text, not just IDs.

    This is a necessary provenance check, not a claim that assembly preserves
    legal meaning. Literal quote witnesses still require a contiguous own span.
    """
    canonical = [meta.excerpt, *meta.source_fragments]
    for node in shown.covered_node_ids:
        if node == shown.node_id:
            continue
        try:
            member = sources.resolve(node)
        except KeyError:
            continue
        if (member.node_id == node and member.document_id == shown.document_id
                and shown.page_start <= member.canonical_page_start
                <= member.canonical_page_end <= shown.page_end):
            canonical.extend((member.excerpt, *member.source_fragments))
    # Match the existing canonical-heading presentation, without authorizing
    # any of the ancestor's unselected body or fetching a sibling.
    address = re.fullmatch(r"(node:[^:]+:[^:]+:article_(\d+))(?::.*)?", shown.node_id)
    if address and address[1] != shown.node_id:
        try:
            article = sources.resolve(address[1])
        except KeyError:
            article = None
        if (article is not None and article.node_id == address[1]
                and article.document_id == shown.document_id and article.source_fragments
                and shown.page_start <= article.canonical_page_start <= shown.page_end):
            heading = article.source_fragments[0]
            if re.match(rf"^Điều\s+{address[2]}\.", heading):
                canonical.append(heading)
    canonical = list(dict.fromkeys(text for text in canonical if text.strip()))

    def traced(text: str) -> bool:
        return not text.strip() or any(find_quote_span(source, text) for source in canonical)

    if traced(shown.text):
        return True
    spans = sorted(
        (match.start(), match.end()) for source in canonical
        for match in _literal_pattern(source).finditer(shown.text)
    )
    cursor = 0
    for start, end in spans:
        if start > cursor and not traced(shown.text[cursor:start]):
            return False
        cursor = max(cursor, end)
    return bool(spans) and traced(shown.text[cursor:])


def resolve_source_frame(
    shown: Evidence, node_id: str, sources: SourceLookup,
    *, field_path: ConstraintPath = "$",
) -> tuple[CitationMetadata, str]:
    """Canonical address plus the selected claim frame, never hidden body text.

    Primary family/clipped/heading frames remain the actual selected text. A
    secondary frame is advertised only when its entire canonical text or every
    canonical fragment is visible within this same evidence item.
    """
    if node_id not in (shown.node_id, *shown.covered_node_ids):
        raise OutputConstraintError("SOURCE_NODE", field_path=field_path)
    try:
        meta = sources.resolve(node_id)
    except KeyError:
        raise OutputConstraintError("SOURCE_CANONICAL_NODE", field_path=field_path) from None
    if meta.node_id != node_id:
        raise OutputConstraintError("SOURCE_NODE", field_path=field_path)
    if meta.document_id != shown.document_id:
        raise OutputConstraintError("SOURCE_DOCUMENT", field_path=field_path)
    canonical_contains = (
        meta.canonical_page_start <= shown.page_start <= shown.page_end
        <= meta.canonical_page_end
    )
    presented_contains = (
        shown.page_start <= meta.canonical_page_start <= meta.canonical_page_end
        <= shown.page_end
    )
    primary = node_id == shown.node_id
    if not (presented_contains or primary and canonical_contains):
        raise OutputConstraintError("SOURCE_PAGE", field_path=field_path)
    if primary and not _primary_body_visible(shown, meta, sources):
        raise OutputConstraintError("SOURCE_CANONICAL_QUOTE", field_path=field_path)
    if not primary and find_quote_span(shown.text, meta.excerpt) is None:
        fragments = tuple(text for text in meta.source_fragments if text.strip())
        if not fragments or not all(find_quote_span(shown.text, text) for text in fragments):
            raise OutputConstraintError("SOURCE_CANONICAL_QUOTE", field_path=field_path)
    return meta, shown.text if primary else meta.excerpt


def bind_source_quote(
    evidence_id: str, node_id: str, quote: str, evidence: tuple[Evidence, ...],
    sources: SourceLookup | None, *, field_path: ConstraintPath = "requirements",
) -> SourceWitness:
    index = evidence_index(evidence_id, len(evidence), field_path=field_path)
    shown = evidence[index]
    if node_id not in (shown.node_id, *shown.covered_node_ids):
        raise OutputConstraintError("SOURCE_NODE", field_path=field_path)
    presented = find_quote_span(shown.text, quote)
    if presented is None:
        raise OutputConstraintError("SOURCE_QUOTE", field_path=field_path)
    canonical = None
    if sources is None:
        if node_id != shown.node_id:
            raise OutputConstraintError("SOURCE_RESOLVER_REQUIRED", field_path=field_path)
    else:
        meta, _ = resolve_source_frame(shown, node_id, sources, field_path=field_path)
        canonical = find_quote_span(meta.excerpt, quote)
        if canonical is None:
            raise OutputConstraintError("SOURCE_CANONICAL_QUOTE", field_path=field_path)
    return SourceWitness(evidence_id, node_id, shown.document_id, presented, canonical)
