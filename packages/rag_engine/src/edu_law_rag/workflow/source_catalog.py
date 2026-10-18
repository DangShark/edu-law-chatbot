"""Visible source addresses and literal own-node spans, never extra knowledge."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from edu_law_rag.providers.diagnostics import OutputConstraintError
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.source_witness import bind_source_quote, resolve_source_frame

if TYPE_CHECKING:
    from edu_law_rag.workflow.grounded import SourceLookup

from edu_law_rag.retrieval.sources import CitationMetadata


@runtime_checkable
class _OwnSourceLookup(Protocol):
    def resolve_own(self, node_id: str) -> CitationMetadata: ...


def _matching_quotes(canonical: str, presented: str) -> tuple[str, ...]:
    own = list(re.finditer(r"\S+", canonical))
    matcher = SequenceMatcher(None, [token.group() for token in own], presented.split(),
                              autojunk=False)
    return tuple(
        canonical[own[block.a].start():own[block.a + block.size - 1].end()]
        for block in matcher.get_matching_blocks() if block.size
    )


def guard_frame_catalog(
    evidence: tuple[Evidence, ...], sources: SourceLookup,
) -> list[dict[str, object]]:
    """Reference candidates use legacy frames, not the intrinsic-only E profile.

    Independent canonical fragments retain repeated/reordered witnesses that a
    single greedy alignment can miss. Every proposed span still passes guards.
    This finite enumeration is not a proof of all possible quote coverage.
    """
    rows: list[dict[str, object]] = []
    for index, item in enumerate(evidence, 1):
        for node_id in dict.fromkeys((item.node_id, *item.covered_node_ids)):
            try:
                source, _ = resolve_source_frame(item, node_id, sources)
            except OutputConstraintError:
                continue
            candidates = dict.fromkeys((source.excerpt, *source.source_fragments,
                                        *_matching_quotes(source.excerpt, item.text)))
            for candidate in candidates:
                quote = candidate.strip()
                try:
                    bind_source_quote(f"E{index}", node_id, quote, evidence, sources)
                except OutputConstraintError:
                    continue
                rows.append({"evidenceId": f"E{index}", "nodeId": node_id,
                             "documentId": source.document_id,
                             "hierarchyPath": source.hierarchy_path, "quote": quote})
    return rows


def citable_sources(item: Evidence, sources: SourceLookup) -> list[dict[str, object]]:
    """Preserve the legacy generator's secondary address representation exactly."""
    targets: list[dict[str, object]] = []
    for node_id in item.covered_node_ids:
        if node_id == item.node_id:
            continue
        try:
            source, frame = resolve_source_frame(item, node_id, sources)
        except OutputConstraintError:
            continue
        targets.append({
            "nodeId": node_id, "hierarchyPath": source.hierarchy_path, "excerpt": frame,
        })
    return targets


def quote_catalog(
    evidence: tuple[Evidence, ...], sources: SourceLookup,
) -> list[dict[str, object]]:
    """Advertise contiguous whitespace-equivalent intersections passing real guards.

    Matching blocks only propose spans. The canonical source witness remains the
    authority; in particular a family heading cannot borrow a child's body.
    """
    rows: list[dict[str, object]] = []
    for index, item in enumerate(evidence, 1):
        for node_id in dict.fromkeys((item.node_id, *item.covered_node_ids)):
            try:
                source, _ = resolve_source_frame(item, node_id, sources)
            except OutputConstraintError:
                continue
            if isinstance(sources, _OwnSourceLookup):
                source = sources.resolve_own(node_id)
                if source.node_id != node_id or source.document_id != item.document_id:
                    continue
            for quote in _matching_quotes(source.excerpt, item.text):
                try:
                    bind_source_quote(f"E{index}", node_id, quote, evidence, sources)
                except OutputConstraintError:
                    continue
                rows.append({
                    "evidenceId": f"E{index}", "nodeId": node_id,
                    "documentId": source.document_id, "hierarchyPath": source.hierarchy_path,
                    "ownExcerpt": quote,
                })
    return rows
