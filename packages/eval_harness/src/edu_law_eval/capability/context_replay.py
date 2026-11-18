"""Answer again from the context an earlier run read (controlled evaluation, F45.12).

A run's ``records.jsonl`` keeps the final answer context of each case: the units' text and
source node in the order the answer LLM read them. ``SavedContext`` hands that context back as
the workflow's ``EvidencePreparer``, so a second run skips retrieval and re-runs only what
follows it (answer context, generation, verification, repair, self-consistency). Two runs that
replay the same saved context differ only in what follows retrieval.

The router of a forced arm still runs for the scope guard; it reads the saved context instead
of a fresh Hybrid pack. Every saved unit must resolve in the clean Tree, or the replay stops.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import RouteDecision
from edu_law_rag.workflow.evidence_selection import EvidenceSelection, ReasoningMode
from edu_law_rag.workflow.source_witness import find_quote_span

from edu_law_eval.capability.dataset import Benchmark
from edu_law_eval.capability.run_contract import UnitKind, load_run


class ContextReplayError(ValueError):
    """The saved run cannot be replayed as recorded."""


class TreeSources(Protocol):
    def resolve(self, node_id: str) -> CitationMetadata: ...

    def resolve_group(self, root_node_id: str, node_ids: tuple[str, ...]) -> CitationMetadata: ...

    def subtree(self, node_id: str) -> tuple[str, ...]: ...


class SavedContext:
    """``EvidencePreparer`` that returns a recorded case's final context for its question."""

    def __init__(self, contexts: Mapping[str, tuple[Evidence, ...]]) -> None:
        self._contexts = dict(contexts)

    @classmethod
    def from_run(cls, run_dir: Path, benchmark: Benchmark,
                 sources: TreeSources) -> SavedContext:
        run = load_run(run_dir, benchmark)
        questions = {case.case_id: case.question for case in benchmark.cases}
        contexts: dict[str, tuple[Evidence, ...]] = {}
        for record in run.records:
            units = [u for u in record.context_units if u.kind is UnitKind.SOURCE]
            if any(u.source_id is None for u in units):
                raise ContextReplayError(f"{record.case_id}: a SOURCE unit has no source node")
            contexts[questions[record.case_id]] = tuple(
                evidence_unit(u.source_id or "", u.text, sources, rank)
                for rank, u in enumerate(units))
        return cls(contexts)

    async def prepare(self, request: RetrievalRequest, route: RouteDecision,
                      facets: tuple[str, ...]) -> tuple[EvidenceSelection, tuple[str, ...]]:
        try:
            evidence = self._contexts[request.question]
        except KeyError:
            raise ContextReplayError("no saved context for this question") from None
        present = {item.document_id for item in evidence}
        selection = EvidenceSelection(
            evidence=evidence, reasoning_mode=ReasoningMode.DEEP,
            candidate_count=len(evidence), selected_count=len(evidence),
            missing_document_ids=tuple(d for d in request.document_ids if d not in present),
            diagnostics={"contextReplay": True})
        return selection, tuple(item.node_id for item in evidence)


def evidence_unit(node_id: str, text: str, sources: TreeSources, rank: int) -> Evidence:
    """One saved unit as Evidence: its recorded text, the nodes of its subtree whose text the
    unit shows, their pages as one group (as retrieval builds a unit), and a score that keeps
    the recorded order.

    A saved unit often holds only part of its subtree (one Khoản with its Điểm, a clipped
    Article). Only the visible nodes are covered, by the citation check's own matching rule,
    so the answer is never offered a node whose text it cannot read."""
    try:
        meta = sources.resolve(node_id)
    except KeyError:
        raise ContextReplayError(f"saved unit {node_id} is not in the Tree") from None
    covered = tuple(n for n in sources.subtree(node_id)
                    if n == node_id or _visible(text, sources.resolve(n))) or (node_id,)
    group = sources.resolve_group(node_id, covered)
    return Evidence(node_id=node_id, document_id=meta.document_id, text=text,
                    covered_node_ids=covered,
                    hierarchy_path=meta.hierarchy_path, page_start=group.canonical_page_start,
                    page_end=group.canonical_page_end,
                    retrieval_methods=(RetrievalMethod.TREE,), score=float(-rank))


def _visible(text: str, meta: CitationMetadata) -> bool:
    if find_quote_span(text, meta.excerpt) is not None:
        return True
    fragments = [f for f in meta.source_fragments if f.strip()]
    return bool(fragments) and all(find_quote_span(text, f) is not None for f in fragments)


__all__ = ["ContextReplayError", "SavedContext", "evidence_unit"]
