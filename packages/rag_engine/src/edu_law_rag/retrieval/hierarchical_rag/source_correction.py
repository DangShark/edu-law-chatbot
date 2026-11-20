"""Re-publish a HierarchicalRAG bundle on a corrected clean Tree (clean-tree source corrections,
26/10).

The bundle's ``citation-tree.json`` is replaced by the corrected Tree; the imported legal records
and the parser tree of every edited node take the corrected text (and source hash); graph
evidence quotes are rebased with :mod:`edu_law_rag.retrieval.tree_rebase`. Family vectors whose
serving input changed are re-embedded with the pinned encoder — the input is the family text with
ancestor lead-ins, as the stored vectors were built — and entity vectors only if an entity name or
alias changed. The result is a new release staged and validated by ``publish_review_release``.
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

from edu_law_rag.retrieval.hierarchical_rag.bundle import HierarchicalRAGConfig, read_json, sha256
from edu_law_rag.retrieval.hierarchical_rag.data_review import publish_review_release
from edu_law_rag.retrieval.hierarchical_rag.encoder import load_encoder
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.full_release import entity_vector_inputs
from edu_law_rag.retrieval.hierarchical_rag.vectors import stable_id
from edu_law_rag.retrieval.tree_rebase import TextEdit, rebase_json

DOCUMENTS = ("vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022")
LEGAL_TYPES = frozenset({"ARTICLE", "CLAUSE", "POINT"})


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _family_inputs(records: Mapping[str, Any]) -> dict[str, str]:
    """The family text the stored vectors embed: path, ancestor lead-ins, then members."""
    allowed = {key for key, r in records.items() if r["node_type"] in LEGAL_TYPES}
    index = EvidenceFamilyIndex(dict(records), allowed, include_ancestor_text=True)
    return {family_id: family.text for family_id, family in index.families.items()}


def _corrected_records(records: list[dict[str, Any]], edits: Mapping[str, TextEdit],
                       tree_nodes: Mapping[str, Mapping[str, Any]]) -> tuple[list[Any], int]:
    changed = 0
    out = []
    for record in records:
        edit = edits.get(record["node_id"])
        if edit is None:
            out.append(record)
            continue
        if record["normalized_text"] != edit.old or record["source_text"] != edit.old:
            raise ValueError(f"{edit.node_id}: bundle record differs from the base Tree")
        node = tree_nodes[edit.node_id]
        fixed = {**record, "source_text": node["sourceText"],
                 "normalized_text": node["normalizedText"],
                 "provenance": {**record["provenance"],
                                "source_text_sha256": node["provenance"]["sourceTextSha256"]}}
        if "source_fragments" in record:
            fixed["source_fragments"] = [
                {"source_order": f["sourceOrder"], "text": f["text"],
                 "canonical_page": f["canonicalPage"]} for f in node["sourceFragments"]]
        out.append(fixed)
        changed += 1
    return out, changed


def _replace_texts(value: Any, edits: Mapping[str, TextEdit]) -> tuple[Any, int]:
    """Parser-tree strings holding a whole edited node text take the corrected text."""
    if isinstance(value, list):
        items = [_replace_texts(item, edits) for item in value]
        return [item for item, _ in items], sum(count for _, count in items)
    if isinstance(value, dict):
        out, total = {}, 0
        for key, item in value.items():
            out[key], count = _replace_texts(item, edits)
            total += count
        return out, total
    if isinstance(value, str):
        count = 0
        for edit in edits.values():
            if edit.old in value:
                value, count = value.replace(edit.old, edit.new), count + 1
        return value, count
    return value, 0


def publish_corrected_bundle(root: Path, config: HierarchicalRAGConfig, destination: Path,
                             edits: Mapping[str, TextEdit], report: Mapping[str, Any],
                             report_path: Path) -> dict[str, Any]:
    """A new release of ``config.bundle_path`` on the corrected Tree; never activates it."""
    original = (root / config.bundle_path).resolve()
    manifest = read_json(original / "manifest.json")
    if sha256(original / "citation-tree.json").lower() != report["baseTree"]["sha256"]:
        raise ValueError("The bundle was not built on the corrected Tree's base")
    corrected_tree = (root / report["output"]["path"]).read_bytes()
    tree_nodes = {n["nodeId"]: n for d in json.loads(corrected_tree)["documents"]
                  for n in d["nodes"]}
    updates: dict[str, bytes] = {"citation-tree.json": corrected_tree}
    old_records: dict[str, Any] = {}
    new_records: dict[str, Any] = {}
    receipt: dict[str, Any] = {"records": 0, "parserTexts": 0, "graphQuotes": 0}
    for doc in DOCUMENTS:
        relative = f"source/trees/{doc}/legal-records.json"
        records = read_json(original / relative)
        fixed, changed = _corrected_records(records, edits, tree_nodes)
        old_records.update({r["node_id"]: r for r in records})
        new_records.update({r["node_id"]: r for r in fixed})
        if changed:
            updates[relative] = _json_bytes(fixed)
            receipt["records"] += changed
            tree_relative = f"source/trees/{doc}/tree.json"
            if tree_relative in manifest["files"]:
                parser_tree, count = _replace_texts(read_json(original / tree_relative), edits)
                if count:
                    updates[tree_relative] = _json_bytes(parser_tree)
                    receipt["parserTexts"] += count
    if receipt["records"] != len(edits):
        raise ValueError("Every edited node must be a record of the bundle")
    graph, moved = rebase_json(read_json(original / "source/graph.json"), edits)
    if moved:
        updates["source/graph.json"] = _json_bytes(graph)
        receipt["graphQuotes"] = moved
    with np.load(original / "vectors.npz", allow_pickle=False) as archive:
        arrays = {k: archive[k].copy() for k in archive.files}
    embedding = json.loads(str(arrays["manifest"].item()))
    old_inputs, new_inputs = _family_inputs(old_records), _family_inputs(new_records)
    families = sorted(k for k in new_inputs if new_inputs[k] != old_inputs.get(k))
    old_entities = entity_vector_inputs(read_json(original / "source/graph.json"))
    new_entities = entity_vector_inputs(graph)
    entities = sorted(k for k in new_entities if new_entities[k] != old_entities.get(k))
    changed_inputs = {"families": (families, new_inputs), "entities": (entities, new_entities)}
    if families or entities:
        encoder = load_encoder(root, config.model_cache_path)
        for collection, (ids, inputs) in changed_inputs.items():
            if not ids:
                continue
            values: np.ndarray[Any, Any] = np.asarray(
                encoder.embed_documents([inputs[k] for k in ids]), dtype=np.float32)
            positions = {str(k): i for i, k in enumerate(arrays[f"ids__{collection}"])}
            for identity, vector in zip(ids, values, strict=True):
                arrays[f"vectors__{collection}"][positions[identity]] = vector
        embedding["parentRequestHash"] = embedding.get("requestHash")
        embedding["requestHash"] = stable_id(json.dumps(
            {"families": families, "entities": entities, "report": report["output"]["sha256"]},
            sort_keys=True))
        arrays["manifest"] = np.asarray(json.dumps(embedding, ensure_ascii=False))
        stream = io.BytesIO()
        np.savez_compressed(stream, **arrays)
        updates["vectors.npz"] = stream.getvalue()
    receipt.update(families=families, entities=entities,
                   inputHashes={k: stable_id(new_inputs[k]) for k in families})
    manifest = {**manifest, "releaseId": destination.name, "embedding": embedding,
                "sourceCorrection": {
                    "parentRelease": manifest["releaseId"],
                    "report": {"path": report_path.as_posix(),
                               "sha256": hashlib.sha256((root / report_path).read_bytes())
                               .hexdigest()},
                    **receipt}}
    return publish_review_release(root, config, destination, manifest, updates)


__all__ = ["publish_corrected_bundle"]
