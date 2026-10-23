"""Compile, audit-gate, publish and load Legal Rule Graph v2 (ADR-0112, schema 2.0).

A v2 release copies every file of its v1 parent byte for byte and adds three layers:
``concept-relations.json`` (L2), ``rule-links.json`` (L3) and ``version-edges.json`` (L4).
``collect`` re-validates every extracted record against the Tree (failures are counted, not
fixed), drops NARROWER cycles and assembles L4 (SPLIT marks, derived Points, ADDED/REMOVED).
``publish`` refuses unless the recorded audit meets the G0(c) precision of 0.90 per layer;
records the audit found wrong leave the release.
"""

from __future__ import annotations

import hashlib
import json
import random
import shutil
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph import ontology, versioning
from edu_law_rag.retrieval.rule_graph.chains import validate_rule_link
from edu_law_rag.retrieval.rule_graph.contracts_v2 import (
    SCHEMA_VERSION_V2,
    ConceptRelation,
    RuleLink,
    VersionEdge,
)
from edu_law_rag.retrieval.rule_graph.release import RuleGraph, load_rule_graph
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

RELATIONS_RAW = Path("ontology/relations-raw.jsonl")
VERSIONS_RAW = Path("versioning/versions-raw.jsonl")
CHAINS_RAW = Path("chains/links-raw.jsonl")
NEW_FILES = ("concept-relations.json", "rule-links.json", "version-edges.json", "audit-v2.json")
AUDIT_SEED = 20261023
# Per layer and label: model-labelled records only (derived records follow code rules).
AUDIT_PLAN = {"l4": {"REWORDED": 15, "AMENDED": 20, "UNCERTAIN": 5},
              "l3": {"TRIGGERS": 15, "REQUIRES": 5, "EXCEPTION_OF": 5, "DEFINES": 5},
              "l2": {"SYNONYM": 10, "NARROWER": 10, "RELATED_PROCESS": 10}}
THRESHOLD = 0.90


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text("utf-8").splitlines() if x]


def _latest(rows: Sequence[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        latest[row[key]] = row
    return list(latest.values())


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class StagingV2:
    relations: list[ConceptRelation]
    links: list[RuleLink]
    edges: list[VersionEdge]
    counts: dict[str, Any] = field(default_factory=dict)


def collect(build_dir: Path, tree: TreeIndex, family_ids: Sequence[str]) -> StagingV2:
    counts: Counter[str] = Counter()
    relation_rows = _latest(_jsonl(build_dir / RELATIONS_RAW), "batchId")
    counts["ontologyBatchesFailed"] = sum(r["status"] != "OK" for r in relation_rows)
    relations = [ConceptRelation.model_validate(raw) for row in relation_rows
                 for raw in row["relations"]]
    relations, dropped = ontology.drop_narrower_cycles(
        list({r.relation_id: r for r in relations}.values()))
    counts["narrowerCyclesDropped"] = len(dropped)
    version_rows = _latest(_jsonl(build_dir / VERSIONS_RAW), "unitId")
    edges, version_counts = versioning.assemble(tree, family_ids, version_rows)
    kept_edges = []
    for edge in edges:
        if versioning.validate_version_edge(edge, tree):
            counts["versionEdgesDropped"] += 1
        else:
            kept_edges.append(edge)
    chain_rows = _latest(_jsonl(build_dir / CHAINS_RAW), "unitId")
    counts["chainUnitsFailed"] = sum(r["status"] != "OK" for r in chain_rows)
    links: dict[str, RuleLink] = {}
    for row in chain_rows:
        for raw in row["links"]:
            link = RuleLink.model_validate(raw)
            if validate_rule_link(link, tree):
                counts["ruleLinksDropped"] += 1
            else:
                links.setdefault(link.link_id, link)
    return StagingV2(relations, list(links.values()), kept_edges,
                     {**dict(counts), **{f"version.{k}": v for k, v in version_counts.items()}})


def _items(staging: StagingV2) -> dict[str, dict[str, str]]:
    """Auditable id → label per layer (model-labelled records only)."""
    return {
        "l4": {e.edge_id: e.normative.value for e in staging.edges
               if not e.derived and e.normative is not None},
        "l3": {link.link_id: link.kind.value for link in staging.links},
        "l2": {r.relation_id: r.kind.value for r in staging.relations},
    }


def audit_sample(staging: StagingV2, seed: int = AUDIT_SEED) -> dict[str, list[str]]:
    rng = random.Random(seed)
    sample: dict[str, list[str]] = {}
    for layer, items in _items(staging).items():
        by_label: dict[str, list[str]] = defaultdict(list)
        for item_id, label in sorted(items.items()):
            by_label[label].append(item_id)
        chosen: list[str] = []
        for label, quota in AUDIT_PLAN[layer].items():
            pool = by_label.get(label, [])
            chosen += rng.sample(pool, min(quota, len(pool)))
        sample[layer] = sorted(chosen)
    return sample


def precision(sample: Mapping[str, list[str]],
              review: Mapping[str, Mapping[str, str]]) -> dict[str, float]:
    scores = {}
    for layer, ids in sample.items():
        verdicts = review.get(layer, {})
        missing = [i for i in ids if verdicts.get(i) not in ("OK", "WRONG")]
        if missing:
            raise ValueError(f"Audit review is missing {len(missing)} {layer} verdicts")
        scores[layer] = (sum(verdicts[i] == "OK" for i in ids) / len(ids)) if ids else 1.0
    return scores


def _dump(records: Sequence[Any]) -> str:
    payload = [r.model_dump(mode="json", by_alias=True) for r in records]
    return json.dumps(payload, ensure_ascii=False, indent=1) + "\n"


def publish(staging: StagingV2, sample: Mapping[str, list[str]],
            review: Mapping[str, Mapping[str, str]], parent: Path, destination: Path,
            provenance: Mapping[str, Any]) -> dict[str, Any]:
    if destination.exists():
        raise ValueError("Release directory exists; releases are immutable")
    scores = precision(sample, review)
    failing = {k: v for k, v in scores.items() if v < THRESHOLD}
    if failing:
        raise ValueError(f"Audit precision below the G0(c) threshold {THRESHOLD}: {failing}")
    wrong = {layer: {i for i, v in review.get(layer, {}).items() if v == "WRONG"}
             for layer in AUDIT_PLAN}
    parent_manifest = json.loads((parent / "manifest.json").read_text("utf-8"))
    destination.mkdir(parents=True)
    for name in parent_manifest["files"]:
        shutil.copyfile(parent / name, destination / name)
    relations = [r for r in staging.relations if r.relation_id not in wrong["l2"]]
    links = [link for link in staging.links if link.link_id not in wrong["l3"]]
    edges = [e for e in staging.edges if e.edge_id not in wrong["l4"]]
    (destination / "concept-relations.json").write_text(_dump(relations), encoding="utf-8")
    (destination / "rule-links.json").write_text(_dump(links), encoding="utf-8")
    (destination / "version-edges.json").write_text(_dump(edges), encoding="utf-8")
    audit = {"precision": scores, "threshold": THRESHOLD,
             "sampleSizes": {k: len(v) for k, v in sample.items()},
             "removedAsWrong": {k: sorted(v) for k, v in wrong.items()},
             "mechanical": staging.counts}
    (destination / "audit-v2.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    files = {name: _sha(destination / name) for name in (*parent_manifest["files"], *NEW_FILES)}
    manifest = {"schemaVersion": SCHEMA_VERSION_V2, "releaseId": destination.name,
                "parentReleaseId": parent_manifest["releaseId"],
                "parentManifestSha256": _sha(parent / "manifest.json"),
                "treeSha256": parent_manifest["treeSha256"], "files": files,
                "counts": {**parent_manifest["counts"], "conceptRelations": len(relations),
                           "ruleLinks": len(links), "versionEdges": len(edges)},
                **provenance}
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return manifest


@dataclass(frozen=True)
class RuleGraphV2:
    core: RuleGraph
    relations: tuple[ConceptRelation, ...]
    links: tuple[RuleLink, ...]
    version_edges: tuple[VersionEdge, ...]


def load_rule_graph_v2(path: Path) -> RuleGraphV2:
    """A verified v2 release: the v1 core plus the three layers (hashes checked by the core)."""
    core = load_rule_graph(path)
    def records(name: str) -> list[Any]:
        loaded = json.loads((path / name).read_text("utf-8"))
        return loaded if isinstance(loaded, list) else []
    return RuleGraphV2(
        core,
        tuple(ConceptRelation.model_validate(r) for r in records("concept-relations.json")),
        tuple(RuleLink.model_validate(r) for r in records("rule-links.json")),
        tuple(VersionEdge.model_validate(r) for r in records("version-edges.json")))


__all__ = ["AUDIT_PLAN", "CHAINS_RAW", "NEW_FILES", "RELATIONS_RAW", "THRESHOLD", "VERSIONS_RAW",
           "RuleGraphV2", "StagingV2", "audit_sample", "collect", "load_rule_graph_v2",
           "precision", "publish"]
