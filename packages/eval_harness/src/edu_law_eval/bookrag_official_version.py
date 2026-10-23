"""T159 E2: version-aware rungs on top of the official BookRAG code (ADR-0111 §6).

Each rung adds exactly one component and keeps the official algorithm unchanged:

- ``LABELED``: every tree node's content starts with its regulation label and location, so
  evidence and section titles name their regulation (the official node carries none).
- ``VMASK``: + the version mask ``M_V(e | V_s)``. While a subquery is retrieved, entity → tree
  links, the section candidates of Select_by_Section and the global structural filter only see
  nodes of ``V_s`` (``edu_law_rag.workflow.version_plan``); the subtree, its KG subgraph and so
  PPR/rerank/Skyline follow from the masked sections.
- ``EDIFF``: + ``E_diff`` pairing. For a COMPARE question, after a subquery is retrieved, the
  ``CORRESPONDS_TO`` counterpart of each retrieved node in another regulation of ``V_q`` is
  appended (labeled with its change type), at most ``EDIFF_LIMIT`` per subquery.

The checkout is never modified: the mask wraps methods on this arm's own instances only, and the
per-case state is thread-local because the harness runs cases on several threads.
"""

from __future__ import annotations

import json
import threading
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import IntEnum
from pathlib import Path
from typing import Any

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.version_plan import (
    VersionMode,
    VersionPlan,
    bind_subquery,
    resolve_version_plan,
)

from edu_law_eval.bookrag_official_index import OfficialIndexData, TreeNodeData
from edu_law_eval.bookrag_official_runtime import OfficialBookRAG

EDIFF_LIMIT = 5


class Rung(IntEnum):
    """Cumulative: a higher rung includes every lower one."""

    LABELED = 1
    VMASK = 2
    EDIFF = 3


def version_label(node: TreeNodeData) -> str:
    """``[Quy chế 2014 – 5115/QĐ-ĐHQGHN] Chương I › Điều 2 › Khoản 1`` for a regulation node."""
    if node.document_id is None:
        return ""
    year = node.document_id.rsplit("_", 1)[-1]
    number, *location = node.hierarchy_path or (node.document_id,)
    label = f"[Quy chế {year} – {number}]"
    return f"{label} {' › '.join(location)}" if location else label


def labeled_index(index: OfficialIndexData) -> OfficialIndexData:
    nodes = tuple(
        node if node.document_id is None
        else replace(node, content=f"{version_label(node)}\n{node.content}")
        for node in index.nodes
    )
    return replace(index, nodes=nodes)


@dataclass(frozen=True)
class Counterpart:
    node_id: str
    change_type: str


def load_alignments(release: Path) -> dict[str, tuple[Counterpart, ...]]:
    """Symmetric ``CORRESPONDS_TO`` lookup from a Legal Rule Graph release ``graph.json``."""
    graph = json.loads((release / "graph.json").read_text("utf-8"))
    links: dict[str, list[Counterpart]] = defaultdict(list)
    for edge in graph["edges"]:
        if edge["relation"] != "CORRESPONDS_TO":
            continue
        change = str(edge["changeType"])
        links[str(edge["source"])].append(Counterpart(str(edge["target"]), change))
        links[str(edge["target"])].append(Counterpart(str(edge["source"]), change))
    return {key: tuple(value) for key, value in links.items()}


def counterparts(node_id: str, *, parent_of: Mapping[str, str | None],
                 document_of: Mapping[str, str | None],
                 alignments: Mapping[str, Sequence[Counterpart]],
                 documents: Sequence[str]) -> tuple[Counterpart, ...]:
    """Counterparts of the most specific aligned node on ``node_id``'s ancestry, restricted to
    regulations of ``documents`` other than the node's own."""
    own = document_of.get(node_id)
    current: str | None = node_id
    while current is not None and current not in alignments:
        current = parent_of.get(current)
    if current is None:
        return ()
    return tuple(item for item in alignments[current]
                 if document_of.get(item.node_id) in documents
                 and document_of.get(item.node_id) != own)


class VersionAwareOfficialBookRAG(OfficialBookRAG):
    """An official ``GBCRAG`` arm with the ADR-0111 rungs applied at the adapter boundary."""

    def __init__(self, modules: Any, index: OfficialIndexData, *, rung: Rung,
                 alignments: Mapping[str, Sequence[Counterpart]] | None = None,
                 **kwargs: Any) -> None:
        if rung is Rung.EDIFF and alignments is None:
            raise ValueError("The EDIFF rung needs the CORRESPONDS_TO alignments")
        super().__init__(modules, labeled_index(index), **kwargs)
        self.rung = rung
        self.alignments = alignments or {}
        self._local = threading.local()
        by_index = {node.index_id: node for node in self.index.nodes}
        self._node_data = by_index
        self._document_of_index = {node.index_id: node.document_id for node in self.index.nodes}
        self._document_of = {node.node_id: node.document_id
                             for node in self.index.nodes if node.node_id is not None}
        self._parent_of = {node.node_id: by_index[node.parent_id].node_id
                           for node in self.index.nodes
                           if node.node_id is not None and node.parent_id is not None}
        if rung >= Rung.VMASK:
            self._install_mask()

    # Per-case state -------------------------------------------------------------------------

    def _plan(self) -> VersionPlan:
        plan: VersionPlan = self._local.plan
        return plan

    def run_case(self, question: str, *, answer: bool) -> dict[str, Any]:
        plan = resolve_version_plan(question, QuestionContext())
        self._local.plan = plan
        self._local.mask = plan.documents if self.rung >= Rung.VMASK else None
        self._local.added = {}
        try:
            trace = super().run_case(question, answer=answer)
        finally:
            self._local.mask = None
        trace["versionPlan"] = {"mode": plan.mode.value, "documents": list(plan.documents),
                                "rung": self.rung.name}
        return trace

    def _trace(self, context: Any, seconds: float) -> dict[str, Any]:
        trace = super()._trace(context, seconds)
        added: dict[int, list[str]] = getattr(self._local, "added", {})
        for step, item in zip(context.iterations, trace["iterations"], strict=True):
            item["ediffNodeIds"] = added.get(id(step), [])
            if self.rung >= Rung.VMASK:
                item["versionDocuments"] = list(
                    bind_subquery(step.sub_query, self._plan().documents))
        return trace

    # VMASK ----------------------------------------------------------------------------------

    def _allowed(self, index_id: int) -> bool:
        mask: tuple[str, ...] | None = getattr(self._local, "mask", None)
        return mask is None or self._document_of_index.get(index_id) in mask

    def _install_mask(self) -> None:
        rag, tree = self.rag, self.rag.gbc_index.TreeIndex
        nodes_at_depth: Callable[[int], list[Any]] = tree.get_nodes_at_depth
        get_nodes: Callable[..., list[Any]] = tree.get_nodes
        link_tree_node: Callable[[Any], list[dict[str, Any]]] = rag.link_tree_node
        retrieve: Callable[..., None] = rag._retrieve

        def masked_depth(depth: int) -> list[Any]:
            return [node for node in nodes_at_depth(depth) if self._allowed(node.index_id)]

        def masked_nodes(*args: Any, **kwargs: Any) -> list[Any]:
            return [node for node in get_nodes(*args, **kwargs) if self._allowed(node.index_id)]

        def masked_links(entities_map: Any) -> list[dict[str, Any]]:
            return [node for node in link_tree_node(entities_map)
                    if self._allowed(int(node["index_id"]))]

        def scoped_retrieve(query: str, iter_context: Any = None) -> None:
            outer = self._local.mask
            self._local.mask = bind_subquery(query, self._plan().documents)
            try:
                retrieve(query, iter_context)
            finally:
                self._local.mask = outer
            if self.rung is Rung.EDIFF and iter_context is not None:
                self._append_counterparts(iter_context)

        tree.get_nodes_at_depth = masked_depth
        tree.get_nodes = masked_nodes
        rag.link_tree_node = masked_links
        rag._retrieve = scoped_retrieve

    # EDIFF ----------------------------------------------------------------------------------

    def _append_counterparts(self, step: Any) -> None:
        plan = self._plan()
        if plan.mode is not VersionMode.COMPARE:
            return
        present = {int(node["index_id"]) for node in step.retrieval_nodes}
        index_of = self.index.index_of
        added: list[dict[str, Any]] = []
        for node in list(step.retrieval_nodes):
            source = self._node_data[int(node["index_id"])]
            if source.node_id is None:
                continue
            for item in counterparts(source.node_id, parent_of=self._parent_of,
                                     document_of=self._document_of, alignments=self.alignments,
                                     documents=plan.documents):
                target = index_of.get(item.node_id)
                if target is None or target in present or len(added) >= EDIFF_LIMIT:
                    continue
                present.add(target)
                data = self.rag.gbc_index.TreeIndex.get_nodes_data([target])[0]
                data["content"] = (f"[Đối chiếu phiên bản – {item.change_type} so với "
                                   f"{version_label(source)}]\n{data['content']}")
                added.append(data)
        if not added:
            return
        step.retrieval_nodes = [*step.retrieval_nodes, *added]
        step.iteration_text_nodes = [*step.iteration_text_nodes, *added]
        self._local.added[id(step)] = [self.node_of[int(item["index_id"])] for item in added]


__all__ = [
    "EDIFF_LIMIT",
    "Counterpart",
    "Rung",
    "VersionAwareOfficialBookRAG",
    "counterparts",
    "labeled_index",
    "load_alignments",
    "version_label",
]
