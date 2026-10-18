"""Immutable, request-bound source references. No legal decisions are inferred."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field

from edu_law_rag.providers.diagnostics import ConstraintPath, OutputConstraintError
from edu_law_rag.retrieval.contracts import ContractModel, Evidence
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.source_catalog import guard_frame_catalog
from edu_law_rag.workflow.source_reference_models import (
    SOURCE_QUOTE_BYTE_CAP,
    CompiledSourceBoundClarificationDecision,
    ReferenceClarificationDecision,
    ServerQuote,
)

if TYPE_CHECKING:
    from edu_law_rag.workflow.grounded import SourceLookup


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


class SourceReferenceEntry(ContractModel):
    source_ref: str
    evidence_id: str
    node_id: str
    document_id: str
    hierarchy_path: tuple[str, ...]
    quote: ServerQuote


class SourceReferenceReceipt(ContractModel):
    profile: Literal["SOURCE_REFERENCE_V1"] = "SOURCE_REFERENCE_V1"
    catalog_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    question_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    entries: tuple[SourceReferenceEntry, ...]


@dataclass(frozen=True)
class _FrozenSources:
    metadata: Mapping[str, CitationMetadata]

    def resolve(self, node_id: str) -> CitationMetadata:
        return self.metadata[node_id]


@dataclass(frozen=True)
class SourceReferenceCatalog:
    catalog_id: str
    entries: tuple[SourceReferenceEntry, ...]
    question_sha256: str
    evidence: tuple[Evidence, ...]
    _snapshot: _FrozenSources
    _sources: SourceLookup

    def validate_sources(self) -> None:
        for node, metadata in self._snapshot.metadata.items():
            try:
                current = self._sources.resolve(node)
            except KeyError:
                raise OutputConstraintError("SOURCE_CANONICAL_NODE") from None
            if current != metadata:
                raise OutputConstraintError("SOURCE_CANONICAL_QUOTE")

    def payload(self) -> dict[str, object]:
        return {"catalogId": self.catalog_id,
                "sourceCatalog": [entry.model_dump(mode="json", by_alias=True)
                                  for entry in self.entries]}

    def receipt(self) -> SourceReferenceReceipt:
        return SourceReferenceReceipt(catalog_id=self.catalog_id,
                                      question_sha256=self.question_sha256, entries=self.entries)

    def wire_schema(self) -> dict[str, Any]:
        schema = ReferenceClarificationDecision.model_json_schema(by_alias=True)
        schema["properties"]["catalogId"]["enum"] = [self.catalog_id]
        references = [entry.source_ref for entry in self.entries]
        for name in ("ReferenceRequirement", "ReferenceSource"):
            schema["$defs"][name]["properties"]["sourceRef"]["enum"] = references
        return schema

    def materialize(
        self, wire: ReferenceClarificationDecision,
    ) -> CompiledSourceBoundClarificationDecision:
        self.validate_sources()
        if wire.catalog_id != self.catalog_id:
            raise OutputConstraintError("SOURCE_EVIDENCE")
        entries = {entry.source_ref: entry for entry in self.entries}

        def source(reference: str, path: ConstraintPath) -> dict[str, str]:
            if reference not in entries:
                raise OutputConstraintError("SOURCE_EVIDENCE", field_path=path)
            entry = entries[reference]
            return {"evidenceId": entry.evidence_id, "nodeId": entry.node_id,
                    "quote": entry.quote}

        payload = wire.model_dump(mode="json", by_alias=True, exclude={"catalog_id"})
        payload["requirements"] = [
            {"slot": item.slot.value, "reason": item.reason,
             **source(item.source_ref, "requirements")} for item in wire.requirements
        ]
        if wire.release is not None:
            payload["release"] = wire.release.model_dump(mode="json", by_alias=True) | {
                "evidenceRefs": [source(item.source_ref, "release.evidenceRefs")
                                 for item in wire.release.evidence_refs],
            }
        result = CompiledSourceBoundClarificationDecision.model_validate(payload)
        result.validate_evidence(self.evidence, sources=self._snapshot)
        return result


def build_source_reference_catalog(
    *, question: str, context: QuestionContext, pending: ClarificationDecision,
    evidence: tuple[Evidence, ...], sources: SourceLookup,
) -> SourceReferenceCatalog:
    if not evidence or sum(len(item.text.encode("utf-8")) for item in evidence) > 36000:
        raise OutputConstraintError("SOURCE_QUOTE")
    nodes = dict.fromkeys(node for item in evidence
                          for node in (item.node_id, *item.covered_node_ids))
    for item in evidence:
        address = re.fullmatch(r"(node:[^:]+:[^:]+:article_\d+)(?::.*)?", item.node_id)
        if address:
            nodes[address[1]] = None
    metadata: dict[str, CitationMetadata] = {}
    for node in nodes:
        try:
            metadata[node] = sources.resolve(node).model_copy(deep=True)
        except KeyError:
            continue
    snapshot = _FrozenSources(MappingProxyType(metadata))
    entries: list[SourceReferenceEntry] = []
    for candidate in guard_frame_catalog(evidence, snapshot):
        if len(str(candidate["quote"]).encode("utf-8")) > SOURCE_QUOTE_BYTE_CAP:
            raise OutputConstraintError("SOURCE_QUOTE")
        entries.append(SourceReferenceEntry.model_validate(
            candidate | {"sourceRef": f"S{len(entries) + 1}"},
        ))
    if not entries:
        raise OutputConstraintError("SOURCE_QUOTE")
    catalog_id = _digest({
        "question": question, "context": context.model_dump(mode="json", by_alias=True),
        "pending": pending.model_dump(mode="json", by_alias=True),
        "evidence": [item.model_dump(mode="json", by_alias=True) for item in evidence],
        "sources": {node: value.model_dump(mode="json", by_alias=True)
                    for node, value in metadata.items()},
        "entries": [entry.model_dump(mode="json", by_alias=True) for entry in entries],
    })
    return SourceReferenceCatalog(catalog_id, tuple(entries),
        hashlib.sha256(question.encode("utf-8")).hexdigest(), evidence, snapshot, sources)
