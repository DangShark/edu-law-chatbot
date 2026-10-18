"""Metadata-only citation bridge; native retrieval text and units stay unchanged.

Structural mapping is not a legal review. Coverage uses the existing exact
visible-fragment protocol, never ID equality or fuzzy text similarity.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.grounded import SourceLookup

from edu_law_eval.baseline_inventory import DOCUMENT_IDS
from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation
from edu_law_eval.native_baselines import NativeHit
from edu_law_eval.retrieval_scoring import CoveredExcerpt, FinalContextUnit, visible_excerpts

METHODS = {
    "B1_DENSE": (RetrievalMethod.DENSE,),
    "B2_HYBRID": (RetrievalMethod.DENSE, RetrievalMethod.LEXICAL),
    "B3_GRAPH": (RetrievalMethod.GRAPH,),
}
_SEGMENTS = {"quyet_dinh": "decision_body", "quy_che": "attached_regulation"}
_NATIVE_TRACE_FIELDS = frozenset(
    {
        "dense_score",
        "dense_rank",
        "bm25_score",
        "bm25_rank",
        "rrf_score",
        "final_rank",
        "graph_entities",
        "graph_path",
    }
)


def _target(metadata: Mapping[str, Any]) -> str:
    document = metadata.get("document_id")
    segment = _SEGMENTS.get(metadata.get("segment", ""))
    article = re.fullmatch(r"Điều\s+(\d+)", str(metadata.get("article", "")))
    if document not in DOCUMENT_IDS or segment is None or article is None:
        raise ValueError("Invalid native canonical address")
    target = f"node:{document}:{segment}:article_{article[1]}"
    clause, point = metadata.get("clause"), metadata.get("point")
    if clause is not None:
        if not re.fullmatch(r"\d+", str(clause)):
            raise ValueError("Invalid native clause address")
        target += f":clause_{clause}"
    if point is not None:
        if not re.fullmatch(r"[a-zđ]", str(point)):
            raise ValueError("Invalid native point address")
        target += ":point_" + str(point).replace("đ", "dd")
    return target


class CanonicalChunkBridge:
    def __init__(
        self, *, chunks: Sequence[Mapping[str, Any]], node_ids: Sequence[str], sources: SourceLookup
    ) -> None:
        self.sources = sources
        self._chunks: dict[str, Mapping[str, Any]] = {}
        self._targets: dict[str, str] = {}
        self._excerpts: dict[str, tuple[CoveredExcerpt, ...]] = {}
        for record in chunks:
            identifier = record.get("id")
            metadata, text = record.get("metadata"), record.get("text")
            if (
                not isinstance(identifier, str)
                or not identifier
                or identifier in self._chunks
                or not isinstance(metadata, dict)
                or not isinstance(text, str)
                or not text.strip()
            ):
                raise ValueError("Invalid or duplicate native chunk")
            self._chunks[identifier] = dict(record, metadata=dict(metadata))
            target = _target(metadata)
            if target not in node_ids:
                continue
            root = sources.resolve(target)
            if root.document_id != metadata["document_id"]:
                raise ValueError("Canonical citation owner differs from native document")
            self._targets[identifier] = target
            # Native point chunks can contain a clause's introductory text.
            # Ancestors are candidates, never credited merely by ID/path: the
            # same full-excerpt/fragment visibility check still applies.
            scope = [target, *(node for node in node_ids if node.startswith(target + ":"))]
            scope.extend(
                node for node in node_ids
                if ":article_" in node and target.startswith(node + ":")
            )
            excerpts = []
            for node in scope:
                source = sources.resolve(node)
                if source.document_id != root.document_id:
                    raise ValueError("Canonical scope crosses documents")
                excerpts.append(
                    CoveredExcerpt(
                        node_id=node,
                        excerpt=source.excerpt,
                        source_fragments=source.source_fragments,
                    )
                )
            self._excerpts[identifier] = tuple(excerpts)

    def _validate(self, hit: NativeHit) -> str:
        record = self._chunks.get(hit.chunk_id)
        if (
            record is None
            or hit.text != record["text"]
            or any(
                key not in hit.metadata or hit.metadata[key] != value
                for key, value in record["metadata"].items()
            )
            or not (set(hit.metadata) - set(record["metadata"])) <= _NATIVE_TRACE_FIELDS
            or hit.source != record["metadata"].get("source")
        ):
            raise ValueError("Native hit differs from pinned chunk collection")
        if hit.chunk_id not in self._targets:
            raise ValueError("Native chunk has no canonical citation address")
        return self._targets[hit.chunk_id]

    def convert(self, hits: Sequence[NativeHit], *, method: str) -> tuple[Evidence, ...]:
        if method not in METHODS:
            raise ValueError("Unknown baseline method")
        evidence = []
        for hit in hits:
            target = self._validate(hit)
            source = self.sources.resolve(target)
            visible = visible_excerpts(hit.text, self._excerpts[hit.chunk_id])
            # Pages come from canonical nodes, not Markdown/support-PDF offsets.
            members = [source, *(self.sources.resolve(item.node_id) for item in visible)]
            item = Evidence(
                node_id=target,
                document_id=source.document_id,
                text=hit.text,
                hierarchy_path=source.hierarchy_path,
                page_start=min(member.canonical_page_start for member in members),
                page_end=max(member.canonical_page_end for member in members),
                covered_node_ids=tuple(item.node_id for item in visible if item.node_id != target),
                score=hit.score,
                retrieval_methods=METHODS[method],
            )
            # Pydantic strips outer whitespace by default; native text is immutable.
            evidence.append(item.model_copy(update={"text": hit.text}))
        return tuple(evidence)

    def metric_units(
        self, hits: Sequence[NativeHit], *, texts: Sequence[str] | None = None,
    ) -> tuple[FinalContextUnit, ...]:
        """Native chunk IDs identify ranking units; only visible canonical IDs get credit.

        Split parts must remain distinct in top-five metrics. All canonical
        excerpts are retained so the scorer can combine fragments within a doc.
        """
        if texts is not None:
            expected = tuple(
                CanonicalHeadingPresentation(self.sources).present(item).text
                for item in self.convert(hits, method="B1_DENSE")
            )
            if tuple(texts) != expected:
                raise ValueError("Metric text differs from canonical heading presentation")
        units = []
        for index, hit in enumerate(hits):
            self._validate(hit)
            text = texts[index] if texts is not None else hit.text
            excerpts = self._excerpts[hit.chunk_id]
            visible = visible_excerpts(text, excerpts)
            units.append(
                FinalContextUnit(
                    node_id=hit.chunk_id,
                    text=text,
                    self_visible=False,
                    document_id=hit.metadata["document_id"],
                    covered_excerpts=excerpts,
                    covered_node_ids=tuple(item.node_id for item in visible),
                )
            )
        return tuple(units)

    def audit(self) -> dict[str, Any]:
        unmapped = [identifier for identifier in self._chunks if identifier not in self._targets]
        entries = []
        for identifier, target in self._targets.items():
            record = self._chunks[identifier]
            visible = visible_excerpts(record["text"], self._excerpts[identifier])
            entries.append(
                {
                    "nativeChunkId": identifier,
                    "canonicalNodeId": target,
                    "visibleCanonicalNodeIds": [item.node_id for item in visible],
                    "wholeNodeVisible": any(item.node_id == target for item in visible),
                }
            )
        return {
            "schemaVersion": "native-canonical-bridge-v1",
            "legalReview": "NOT_PERFORMED",
            "chunkCount": len(self._chunks),
            "mappedChunkCount": len(entries),
            "unmappedChunkIds": unmapped,
            "entries": entries,
        }
