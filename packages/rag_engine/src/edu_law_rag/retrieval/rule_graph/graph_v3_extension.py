"""F38.4: a Graph v3 release that extends a published one with audited pair edges (ADR-0127).

The base release (r3) is read, never changed. Edges of the pair step that it does not already
hold are the extension. An audit sample (``graph_v3.audit_sample``: up to 15 model edges per
relation, its own seed) is reviewed by hand; publishing refuses below the model threshold of
``graph_v3_release.THRESHOLDS``, when the sample or the extension changed since the audit
was drawn, or when the destination exists. Edges reviewed false are left out.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.graph_v3 import (
    SCHEMA_VERSION,
    EdgeMethod,
    GraphEdge,
    audit_sample,
    precision,
)
from edu_law_rag.retrieval.rule_graph.graph_v3_release import (
    EDGES,
    MANIFEST,
    THRESHOLDS,
    GraphV3Release,
)

# Not AUDIT_SEED and not a T163 round seed, so the sample is not one an earlier fix saw.
EXTENSION_SEED = 20261115
SAMPLE = "sample.json"
REVIEW = "review-template.json"


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _lines(edges: Sequence[GraphEdge]) -> bytes:
    return "".join(json.dumps(e.model_dump(mode="json", by_alias=True), ensure_ascii=False) + "\n"
                   for e in edges).encode("utf-8")


def extension_edges(base: GraphV3Release, proposed: Sequence[GraphEdge]) -> list[GraphEdge]:
    """Proposed edges the base does not hold (same id, or same relation between the same two
    provisions in either direction), sorted by id."""
    held = {e.edge_id for e in base.edges}
    pairs = {(e.relation, frozenset((e.source, e.target))) for e in base.edges}
    found: dict[str, GraphEdge] = {}
    for edge in proposed:
        if edge.edge_id in held or (edge.relation, frozenset((edge.source, edge.target))) in pairs:
            continue
        found.setdefault(edge.edge_id, edge)
    return [found[i] for i in sorted(found)]


def draw_audit(extension: Sequence[GraphEdge], audit_dir: Path) -> dict[str, Any]:
    """Write the sample and an empty review template; returns the sample."""
    sample = {"model": audit_sample(extension, EXTENSION_SEED)["model"],
              "extensionSha256": _sha_bytes(_lines(extension))}
    audit_dir.mkdir(parents=True, exist_ok=True)
    (audit_dir / SAMPLE).write_text(json.dumps(sample, ensure_ascii=False, indent=1) + "\n",
                                    encoding="utf-8")
    template = audit_dir / REVIEW
    if not template.exists():
        template.write_text(json.dumps({"model": {i: None for i in sample["model"]}}, indent=1)
                            + "\n", encoding="utf-8")
    return sample


def publish_extension(base: GraphV3Release, base_dir: Path, extension: Sequence[GraphEdge],
                      audit_dir: Path | None, destination: Path, extra: dict[str, Any],
                      curated: Sequence[GraphEdge] = (),
                      removed: Mapping[str, str] | None = None) -> dict[str, Any]:
    """``extension``: model edges, kept only through the audit. ``curated``: CURATED edges a
    person reviewed one by one, added without sampling (those already held are skipped).
    ``removed``: base edge id → reason, for base edges a person found wrong (F46.6); each id
    must be in the base and carry a reason. The manifest lists them."""
    if destination.exists():
        raise ValueError(f"{destination} exists; releases are immutable")
    if any(e.method is not EdgeMethod.CURATED for e in curated):
        raise ValueError("curated edges must have method CURATED")
    removed = dict(removed or {})
    held_ids = {e.edge_id for e in base.edges}
    unknown = sorted(set(removed) - held_ids)
    if unknown:
        raise ValueError(f"removed edges are not in the base release: {unknown[:3]}")
    if any(not reason.strip() for reason in removed.values()):
        raise ValueError("every removed edge needs a reason")
    if any(e.edge_id in removed for e in (*curated, *extension)):
        raise ValueError("an edge cannot be removed and added in one release")
    if removed:
        base = GraphV3Release(base.release_id,
                              tuple(e for e in base.edges if e.edge_id not in removed),
                              base.manifest)
    measured: float | None = None
    false_ids: list[str] = []
    audit: dict[str, str] = {}
    sample: dict[str, Any] = {"extensionSha256": _sha_bytes(_lines(extension))}
    if extension:
        if audit_dir is None:
            raise ValueError("model edges need their audit")
        sample = json.loads((audit_dir / SAMPLE).read_text("utf-8"))
        if sample["extensionSha256"] != _sha_bytes(_lines(extension)) or sample["model"] != (
                audit_sample(extension, EXTENSION_SEED)["model"]):
            raise ValueError("The extension changed after its audit sample was drawn; redraw it")
        review = json.loads((audit_dir / REVIEW).read_text("utf-8"))
        measured = precision({"model": sample["model"]}, review)["model"]
        if measured is None or measured < THRESHOLDS["model"]:
            raise ValueError(f"Audit precision model={measured} is below {THRESHOLDS['model']}")
        false_ids = sorted(i for i, ok in review["model"].items() if ok is False)
        audit = {name: _sha_bytes((audit_dir / name).read_bytes()) for name in (SAMPLE, REVIEW)}
    kept = [e for e in extension if e.edge_id not in false_ids]
    held = GraphV3Release(base.release_id, (*base.edges, *kept), base.manifest)
    added_curated = extension_edges(held, curated)
    edges = sorted([*base.edges, *kept, *added_curated], key=lambda e: e.edge_id)
    destination.mkdir(parents=True)
    (destination / EDGES).write_bytes(_lines(edges))
    manifest = {
        "releaseId": destination.name, "schemaVersion": SCHEMA_VERSION,
        "edgesSha256": _sha_bytes((destination / EDGES).read_bytes()), "edges": len(edges),
        "byRelationMethod": dict(sorted(Counter(
            f"{e.relation.value}/{e.method.value}" for e in edges).items())),
        "baseRelease": {"releaseId": base.release_id,
                        "manifestSha256": _sha_bytes((base_dir / MANIFEST).read_bytes()),
                        "edges": len(base.edges) + len(removed)},
        "removed": [{"edgeId": i, "reason": removed[i]} for i in sorted(removed)],
        "extension": {"proposed": len(extension), "added": len(kept),
                      "extensionSha256": sample["extensionSha256"], "auditSeed": EXTENSION_SEED,
                      "auditPrecision": measured, "threshold": THRESHOLDS["model"],
                      "droppedAuditFalse": false_ids, "audit": audit},
        "curated": {"given": len(curated), "added": len(added_curated),
                    "curatedSha256": _sha_bytes(_lines(curated))},
        "staging": {"inputs": base.manifest["staging"]["inputs"]},
        **extra,
    }
    (destination / MANIFEST).write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return manifest


__all__ = ["EXTENSION_SEED", "draw_audit", "extension_edges", "publish_extension"]
