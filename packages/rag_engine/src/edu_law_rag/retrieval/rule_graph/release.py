"""Compile, audit-gate, publish and load a Legal Rule Graph release (T150F, schema §2, §8, §10).

``compile_staging`` re-validates every extracted record, applies degree-based ``stop``
(a concept used by more than ``STOP_RULE_SHARE`` of the rules) and draws a stratified
audit sample. ``publish`` refuses unless the recorded audit meets the ADR-0104
precision thresholds; records the audit found wrong leave the release. A release is a
new immutable directory under ``data/indexes`` whose files are bound by the manifest.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.contracts import (
    SCHEMA_VERSION,
    ConceptVocabulary,
    ReferenceEdge,
    ReviewStatus,
    RuleCard,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex
from edu_law_rag.retrieval.rule_graph.validation import (
    validate_alignment,
    validate_alignment_set,
    validate_reference,
    validate_rule,
)

STOP_RULE_SHARE = 0.08
# v2 extraction after the first audit failed its thresholds; v1 files stay as history.
RULES_RAW = Path("rules/rules-raw-v2.jsonl")
ALIGNMENTS_RAW = Path("alignment/alignments-raw-v2.jsonl")
REFERENCES_RAW = Path("references/references-raw.jsonl")
AUDIT_SEED = 20261018
AUDIT_RULES = 120
AUDIT_ALIGNMENTS = 80
THRESHOLDS = {"rules": 0.90, "alignments": 0.95, "references": 0.95}
FILES = ("concepts.json", "rules.jsonl", "references.json", "alignments.json", "graph.json",
         "audit.json")


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text("utf-8").splitlines() if x]


def _latest(rows: Iterable[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """Latest row per unit (a documented repair pass appends newer rows)."""
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        latest[row[key]] = row
    return list(latest.values())


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class Staging:
    vocabulary: ConceptVocabulary
    rules: list[RuleCard]
    references: list[ReferenceEdge]
    alignments: list[VersionAlignment]
    counts: dict[str, Any] = field(default_factory=dict)


def collect(build_dir: Path, vocabulary: ConceptVocabulary, tree: TreeIndex) -> Staging:
    """Every extracted record that passes validation again; failures are counted, not fixed."""
    counts: Counter[str] = Counter()
    rule_rows = _latest(_jsonl(build_dir / RULES_RAW), "familyId")
    counts["families"] = len(rule_rows)
    counts["familiesFailed"] = sum(r["status"] != "OK" for r in rule_rows)
    rules = []
    for row in rule_rows:
        for raw in row["rules"]:
            card = RuleCard.model_validate(raw)
            if validate_rule(card, tree, vocabulary):
                counts["rulesDropped"] += 1
            else:
                rules.append(card)
    ref_rows = _latest(_jsonl(build_dir / REFERENCES_RAW), "source")
    counts["referenceSourcesFailed"] = sum(r["status"] != "OK" for r in ref_rows)
    references: dict[str, ReferenceEdge] = {}
    for row in ref_rows:
        for raw in row["edges"]:
            edge = ReferenceEdge.model_validate(raw)
            if validate_reference(edge, tree):
                counts["referencesDropped"] += 1
            else:
                references.setdefault(edge.edge_id, edge)
    align_rows = _latest(_jsonl(build_dir / ALIGNMENTS_RAW), "unitId")
    counts["alignmentUnitsFailed"] = sum(r["status"] != "OK" for r in align_rows)
    counts["alignmentUnitsNoMatch"] = sum(r["status"] == "OK" and r["alignment"] is None
                                          for r in align_rows)
    alignments = []
    for row in align_rows:
        if row["alignment"] is None:
            continue
        alignment = VersionAlignment.model_validate(row["alignment"])
        if validate_alignment(alignment, tree):
            counts["alignmentsDropped"] += 1
        else:
            alignments.append(alignment)
    conflicts = validate_alignment_set(alignments)
    if conflicts:
        raise ValueError(f"Alignment set violates the 1-1 rule: {conflicts[:3]}")
    return Staging(vocabulary, rules, list(references.values()), alignments, dict(counts))


def apply_degree_stop(staging: Staging) -> list[str]:
    """Concepts used by more than ``STOP_RULE_SHARE`` of the rules become ``stop``."""
    degree: Counter[str] = Counter()
    for rule in staging.rules:
        degree.update(rule.concept_ids())
    limit = STOP_RULE_SHARE * max(1, len(staging.rules))
    hubs = sorted(c for c, n in degree.items() if n > limit)
    concepts = tuple(c.model_copy(update={"stop": True}) if c.concept_id in hubs else c
                     for c in staging.vocabulary.concepts)
    staging.vocabulary = ConceptVocabulary(concepts=concepts)
    staging.counts["degreeStopConcepts"] = hubs
    return hubs


def audit_sample(staging: Staging, seed: int = AUDIT_SEED) -> dict[str, list[str]]:
    """Stratified ids to audit: rules by (ruleType, document), alignments by changeType."""
    rng = random.Random(seed)

    def stratified(items: dict[str, str], total: int) -> list[str]:
        strata: dict[str, list[str]] = defaultdict(list)
        for item_id, stratum in sorted(items.items()):
            strata[stratum].append(item_id)
        for members in strata.values():
            rng.shuffle(members)
        chosen: list[str] = []
        while len(chosen) < min(total, len(items)):
            for stratum in sorted(strata):
                if strata[stratum] and len(chosen) < total:
                    chosen.append(strata[stratum].pop())
        return sorted(chosen)

    return {
        "rules": stratified({r.rule_id: f"{r.rule_type}|{r.provision.document_id}"
                             for r in staging.rules}, AUDIT_RULES),
        "alignments": stratified({a.alignment_id: a.change_type.value
                                  for a in staging.alignments}, AUDIT_ALIGNMENTS),
        "references": sorted(e.edge_id for e in staging.references),
    }


def precision(sample: Mapping[str, list[str]],
              review: Mapping[str, Mapping[str, str]]) -> dict[str, float]:
    """Share of sampled records the audit judged ``OK``; every sampled id must be judged."""
    result = {}
    for layer, ids in sample.items():
        verdicts = review.get(layer, {})
        missing = [i for i in ids if verdicts.get(i) not in ("OK", "WRONG")]
        if missing:
            raise ValueError(f"Audit of {layer} misses {len(missing)} sampled records")
        result[layer] = (sum(verdicts[i] == "OK" for i in ids) / len(ids)) if ids else 1.0
    return result


def compile_graph(staging: Staging) -> dict[str, Any]:
    """Traversal graph: CONCEPT/RULE/PROVISION nodes; no DOCUMENT nodes (schema §8)."""
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    for concept in staging.vocabulary.concepts:
        nodes[concept.concept_id] = {"id": concept.concept_id, "type": "CONCEPT",
                                     "stop": concept.stop}
    for rule in staging.rules:
        provision = rule.provision.node_id
        nodes.setdefault(provision, {"id": provision, "type": "PROVISION",
                                     "documentId": rule.provision.document_id})
        nodes[rule.rule_id] = {"id": rule.rule_id, "type": "RULE", "provision": provision}
        edges.append({"source": provision, "target": rule.rule_id, "relation": "HAS_RULE"})
        edges += [{"source": rule.rule_id, "target": c, "relation": "ABOUT"}
                  for c in sorted(rule.concept_ids())]
    for link in staging.references:
        for end in (link.source, link.target):
            nodes.setdefault(end.node_id, {"id": end.node_id, "type": "PROVISION",
                                           "documentId": end.document_id})
        edges.append({"source": link.source.node_id, "target": link.target.node_id,
                      "relation": link.relation.value})
    for alignment in staging.alignments:
        assert alignment.older is not None and alignment.newer is not None
        for end in (alignment.older, alignment.newer):
            nodes.setdefault(end.node_id, {"id": end.node_id, "type": "PROVISION",
                                           "documentId": end.document_id})
        edges.append({"source": alignment.older.node_id, "target": alignment.newer.node_id,
                      "relation": "CORRESPONDS_TO", "changeType": alignment.change_type.value})
    degree: Counter[str] = Counter()
    for edge in edges:
        degree.update((edge["source"], edge["target"]))
    top = degree.most_common(5)
    return {"schemaVersion": SCHEMA_VERSION, "nodes": list(nodes.values()), "edges": edges,
            "stats": {"nodes": Counter(n["type"] for n in nodes.values()),
                      "edges": Counter(e["relation"] for e in edges),
                      "maxDegree": top}}


def publish(staging: Staging, sample: Mapping[str, list[str]],
            review: Mapping[str, Mapping[str, str]], destination: Path, provenance: dict[str, Any],
            ) -> dict[str, Any]:
    if destination.exists():
        raise ValueError("Release directory exists; releases are immutable")
    scores = precision(sample, review)
    failing = {k: v for k, v in scores.items() if v < THRESHOLDS[k]}
    if failing:
        raise ValueError(f"Audit precision below ADR-0104 thresholds: {failing}")
    wrong = {layer: {i for i, v in review.get(layer, {}).items() if v == "WRONG"}
             for layer in THRESHOLDS}
    audited = {layer: {i for i, v in review.get(layer, {}).items() if v == "OK"}
               for layer in THRESHOLDS}
    rules = [r.model_copy(update={"review_status": ReviewStatus.AUDITED_OK})
             if r.rule_id in audited["rules"] else r
             for r in staging.rules if r.rule_id not in wrong["rules"]]
    staging = Staging(staging.vocabulary, rules,
                      [e for e in staging.references if e.edge_id not in wrong["references"]],
                      [a for a in staging.alignments if a.alignment_id not in wrong["alignments"]],
                      staging.counts)
    destination.mkdir(parents=True)
    (destination / "concepts.json").write_text(
        staging.vocabulary.model_dump_json(by_alias=True, indent=1) + "\n", encoding="utf-8")
    (destination / "rules.jsonl").write_text(
        "".join(r.model_dump_json(by_alias=True) + "\n" for r in staging.rules), encoding="utf-8")
    for name, records in (("references.json", staging.references),
                          ("alignments.json", staging.alignments)):
        payload = [r.model_dump(mode="json", by_alias=True) for r in records]
        (destination / name).write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")
    graph = compile_graph(staging)
    (destination / "graph.json").write_text(json.dumps(graph, ensure_ascii=False) + "\n",
                                            encoding="utf-8")
    audit = {"precision": scores, "thresholds": THRESHOLDS, "sampleSizes":
             {k: len(v) for k, v in sample.items()}, "removedAsWrong":
             {k: sorted(v) for k, v in wrong.items()}, "mechanical": staging.counts,
             "graph": graph["stats"]}
    (destination / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
    manifest = {"schemaVersion": SCHEMA_VERSION, "releaseId": destination.name,
                "files": {name: _sha(destination / name) for name in FILES},
                "counts": {"concepts": len(staging.vocabulary.concepts),
                           "rules": len(staging.rules), "references": len(staging.references),
                           "alignments": len(staging.alignments)},
                **provenance}
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return manifest


@dataclass(frozen=True)
class RuleGraph:
    """A verified release, indexed by Tree node for prompt building."""

    release_id: str
    vocabulary: ConceptVocabulary
    rules_by_node: Mapping[str, tuple[RuleCard, ...]]
    references_by_node: Mapping[str, tuple[ReferenceEdge, ...]]
    alignments_by_node: Mapping[str, tuple[VersionAlignment, ...]]


def load_rule_graph(path: Path) -> RuleGraph:
    manifest = json.loads((path / "manifest.json").read_text("utf-8"))
    # A 2.0 release (ADR-0112) carries the 1.0 core files unchanged; its layers load separately.
    if manifest.get("schemaVersion") not in (SCHEMA_VERSION, "legal-rule-graph/2.0"):
        raise ValueError("Unsupported Legal Rule Graph schema")
    for name, expected in manifest["files"].items():
        if _sha(path / name) != expected:
            raise ValueError(f"Legal Rule Graph file hash mismatch: {name}")
    vocabulary = ConceptVocabulary.model_validate_json((path / "concepts.json").read_text("utf-8"))
    rules: dict[str, list[RuleCard]] = defaultdict(list)
    for line in (path / "rules.jsonl").read_text("utf-8").splitlines():
        if line:
            card = RuleCard.model_validate_json(line)
            rules[card.provision.node_id].append(card)
    references: dict[str, list[ReferenceEdge]] = defaultdict(list)
    for raw in json.loads((path / "references.json").read_text("utf-8")):
        edge = ReferenceEdge.model_validate(raw)
        references[edge.source.node_id].append(edge)
        references[edge.target.node_id].append(edge)
    alignments: dict[str, list[VersionAlignment]] = defaultdict(list)
    for raw in json.loads((path / "alignments.json").read_text("utf-8")):
        alignment = VersionAlignment.model_validate(raw)
        for end in (alignment.older, alignment.newer):
            if end is not None:
                alignments[end.node_id].append(alignment)
    return RuleGraph(manifest["releaseId"], vocabulary,
                     {k: tuple(v) for k, v in rules.items()},
                     {k: tuple(v) for k, v in references.items()},
                     {k: tuple(v) for k, v in alignments.items()})
