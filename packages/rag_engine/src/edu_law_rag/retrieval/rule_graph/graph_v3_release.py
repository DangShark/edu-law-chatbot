"""Immutable Legal Rule Graph v3 releases (ADR-0114, T163B6).

A release is the audited staging of one round minus every edge the audit judged false.
Publishing refuses when either audited precision is below the approved threshold, when the
staging changed after its audit sample was drawn, or when the destination already exists.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.graph_v3 import (
    AUDIT_SEED,
    SCHEMA_VERSION,
    GraphEdge,
    audit_sample,
    precision,
)

THRESHOLDS = {"deterministic": 0.95, "model": 0.90}
EDGES = "edges.jsonl"
MANIFEST = "manifest.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_edges(path: Path) -> list[GraphEdge]:
    return [GraphEdge.model_validate(json.loads(line))
            for line in path.read_text("utf-8").splitlines() if line]


def publish(round_dir: Path, destination: Path, extra: Mapping[str, Any]) -> dict[str, Any]:
    """Write ``edges.jsonl`` + ``manifest.json`` for the audited round; returns the manifest."""
    if destination.exists():
        raise ValueError(f"{destination} exists; releases are immutable")
    staging = round_dir / "staging-edges.jsonl"
    counts = json.loads((round_dir / "staging-counts.json").read_text("utf-8"))
    if counts["stagingSha256"] != _sha(staging):
        raise ValueError("Staging changed after compile; recompile and re-audit")
    edges = _read_edges(staging)
    sample = json.loads((round_dir / "audit" / "sample.json").read_text("utf-8"))
    seed_round = int(counts["auditRound"])
    if sample["model"] != audit_sample(edges, round_seed(seed_round),
                                       earlier_audited(round_dir.parent, seed_round))["model"]:
        raise ValueError("Audit sample does not match the staging; recompile and re-audit")
    review = json.loads((round_dir / "audit" / "review-template.json").read_text("utf-8"))
    measured = precision(sample, review)
    for layer, threshold in THRESHOLDS.items():
        value = measured.get(layer)
        if value is None or value < threshold:
            raise ValueError(f"Audit precision {layer}={value} is below {threshold}")
    false_ids = sorted(i for layer in review.values() for i, ok in layer.items() if ok is False)
    kept = [e for e in sorted(edges, key=lambda e: e.edge_id) if e.edge_id not in false_ids]
    destination.mkdir(parents=True)
    (destination / EDGES).write_bytes("".join(
        json.dumps(e.model_dump(mode="json", by_alias=True), ensure_ascii=False) + "\n"
        for e in kept).encode("utf-8"))
    manifest = {
        "releaseId": destination.name, "schemaVersion": SCHEMA_VERSION,
        "edgesSha256": _sha(destination / EDGES), "edges": len(kept),
        "byRelationMethod": dict(sorted(Counter(
            f"{e.relation.value}/{e.method.value}" for e in kept).items())),
        "auditRound": seed_round, "auditPrecision": measured, "thresholds": THRESHOLDS,
        "droppedAuditFalse": false_ids,
        "staging": {"path": staging.as_posix(), "sha256": counts["stagingSha256"],
                    "inputs": counts["inputs"]},
        "audit": {name: _sha(round_dir / "audit" / name)
                  for name in ("sample.json", "review-template.json")},
        **extra,
    }
    (destination / MANIFEST).write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return manifest


def round_seed(round_number: int) -> int:
    """Audit seed of a round; round 1 used ``AUDIT_SEED``."""
    return AUDIT_SEED + round_number - 1


def earlier_audited(build: Path, round_number: int) -> frozenset[str]:
    """Model edge ids sampled by every audit round before ``round_number``."""
    earlier = [build / "audit" / "sample.json",
               *(build / f"round-{n}" / "audit" / "sample.json" for n in range(2, round_number))]
    return frozenset(i for path in earlier if path.exists()
                     for i in json.loads(path.read_text("utf-8"))["model"])


@dataclass(frozen=True)
class GraphV3Release:
    release_id: str
    edges: tuple[GraphEdge, ...]
    manifest: dict[str, Any]

    @property
    def tree_sha256(self) -> str:
        """The Tree the edges were built on (the staging input ``citation-tree.json``)."""
        trees = {sha for path, sha in self.manifest["staging"]["inputs"].items()
                 if path.endswith("/citation-tree.json")}
        if len(trees) != 1:
            raise ValueError("A Graph v3 release must name exactly one Tree")
        return str(trees.pop())


def load_release(path: Path) -> GraphV3Release:
    """Load a published release after checking the edge file against its manifest."""
    manifest = json.loads((path / MANIFEST).read_text("utf-8"))
    if manifest.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError("Unsupported Graph v3 release schema")
    if _sha(path / EDGES) != manifest["edgesSha256"]:
        raise ValueError("Graph v3 edges differ from the release manifest")
    return GraphV3Release(manifest["releaseId"], tuple(_read_edges(path / EDGES)), manifest)
