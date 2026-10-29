"""Correct extraction errors in a published clean Tree against the canonical scan.

A correction names one node, an exact span of its ``sourceText`` (occurring exactly once and
inside one source fragment), its replacement, the canonical page that shows the true text and
the reason. The span is replaced in that fragment and in ``sourceText``; ``normalizedText`` is
re-derived with the shared normalizer and ``sourceTextSha256`` is recomputed. Node identity,
order, hierarchy and every other node stay byte-equal, and the result is validated as a Tree.
The input Tree is never modified: the corrected dataset is a new versioned file.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import Field

from edu_law_data.normalization import normalize_legal_node_text
from edu_law_data.schemas import CleanDocument, LegalNode, SchemaModel
from edu_law_data.tree import validate_tree
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset


class SourceCorrection(SchemaModel):
    node_id: str
    find: str = Field(min_length=1)
    replace: str
    canonical_page: int = Field(ge=1)
    reason: str = Field(min_length=1)


class SourceCorrectionSet(SchemaModel):
    schema_version: str = Field(pattern=r"^clean-tree-source-corrections/1\.0$")
    base_tree_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    note: str = ""
    corrections: tuple[SourceCorrection, ...] = Field(min_length=1)


def _correct_node(node: LegalNode, correction: SourceCorrection) -> LegalNode:
    if node.source_text.count(correction.find) != 1:
        raise ValueError(f"{node.node_id}: the span must occur exactly once in sourceText")
    provenance = node.provenance
    if not provenance.canonical_page_start <= correction.canonical_page <= (
            provenance.canonical_page_end):
        raise ValueError(f"{node.node_id}: page {correction.canonical_page} is outside the node")
    holders = [i for i, fragment in enumerate(node.source_fragments)
               if correction.find in fragment.text]
    if node.source_fragments and len(holders) != 1:
        raise ValueError(f"{node.node_id}: the span must sit inside exactly one fragment")
    fragments = tuple(
        fragment.model_copy(update={"text": fragment.text.replace(
            correction.find, correction.replace)}) if i in holders else fragment
        for i, fragment in enumerate(node.source_fragments))
    source = node.source_text.replace(correction.find, correction.replace)
    return node.model_copy(update={
        "source_text": source,
        "normalized_text": normalize_legal_node_text(source),
        "source_fragments": fragments,
        "provenance": provenance.model_copy(update={
            "source_text_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest()}),
    })


def apply_source_corrections(
    published: PublishedCleanTreeDataset, corrections: Sequence[SourceCorrection],
) -> tuple[PublishedCleanTreeDataset, list[dict[str, Any]]]:
    """The corrected dataset (validated) and one change record per correction."""
    pending = {item.node_id: item for item in corrections}
    if len(pending) != len(corrections):
        raise ValueError("at most one correction per node")
    report: list[dict[str, Any]] = []
    documents: list[CleanDocument] = []
    for document in published.documents:
        nodes = []
        for node in document.nodes:
            correction = pending.pop(node.node_id, None)
            if correction is None:
                nodes.append(node)
                continue
            fixed = _correct_node(node, correction)
            report.append({
                "nodeId": node.node_id, "find": correction.find,
                "replace": correction.replace, "canonicalPage": correction.canonical_page,
                "reason": correction.reason,
                "sourceTextSha256": {"before": node.provenance.source_text_sha256,
                                     "after": fixed.provenance.source_text_sha256},
            })
            nodes.append(fixed)
        corrected = document.model_copy(update={"nodes": tuple(nodes)})
        validate_tree(corrected)
        documents.append(corrected)
    if pending:
        raise ValueError(f"corrections name unknown nodes: {sorted(pending)}")
    return published.model_copy(update={"documents": tuple(documents)}), report


def _dump(value: Any) -> bytes:
    """The layout of the published clean Trees (2-space indent, field order kept)."""
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_corrected_tree(*, repo_root: Path, tree_path: Path, corrections_path: Path,
                         output_path: Path, report_path: Path) -> dict[str, Any]:
    """Write the corrected Tree and its report as new files; the input Tree is untouched.

    Paths are relative to ``repo_root`` and recorded that way in the report."""
    tree, corrections_file = repo_root / tree_path, repo_root / corrections_path
    output, report_file = repo_root / output_path, repo_root / report_path
    if output.exists() or report_file.exists():
        raise ValueError("corrected Tree outputs exist; write a new version")
    raw = tree.read_bytes()
    base_sha256 = hashlib.sha256(raw).hexdigest()
    corrections = SourceCorrectionSet.model_validate_json(corrections_file.read_bytes())
    if corrections.base_tree_sha256 != base_sha256:
        raise ValueError("corrections were written for another Tree")
    published = PublishedCleanTreeDataset.model_validate_json(raw)
    if _dump(published.model_dump(mode="json", by_alias=True)) != raw:
        raise ValueError("the input Tree does not round-trip; refusing to rewrite it")
    corrected, changes = apply_source_corrections(published, corrections.corrections)
    data = _dump(corrected.model_dump(mode="json", by_alias=True))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    report = {
        "schemaVersion": "clean-tree-source-correction-report/1.0",
        "baseTree": {"path": tree_path.as_posix(), "sha256": base_sha256},
        "corrections": {"path": corrections_path.as_posix(),
                        "sha256": hashlib.sha256(corrections_file.read_bytes()).hexdigest()},
        "output": {"path": output_path.as_posix(), "sha256": hashlib.sha256(data).hexdigest()},
        "changedNodes": changes,
    }
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_bytes(_dump(report))
    return report


__all__ = ["SourceCorrection", "SourceCorrectionSet", "apply_source_corrections",
           "write_corrected_tree"]
