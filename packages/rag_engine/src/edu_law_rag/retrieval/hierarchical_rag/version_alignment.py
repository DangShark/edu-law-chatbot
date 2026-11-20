"""Cross-version ``CORRESPONDS_TO`` links for Graph v2 (ADR-0100, INDEX-034).

Deterministic rules only *propose* candidates: an article pair is the mutual best
match of title similarity and the mean family vector of each article; clause
pairs are mutual best family-vector matches inside a proposed article pair; a
concept pair shares the same normalized name. Nothing enters the graph without
an explicit source-review decision, and the published release is a new immutable
bundle whose Tree, citation, mapping and vectors are byte-identical to its parent.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    HierarchicalRAGConfig,
    load_bundle,
    read_json,
    sha256,
)
from edu_law_rag.retrieval.hierarchical_rag.data_audit import audit_records
from edu_law_rag.retrieval.hierarchical_rag.data_review import publish_review_release
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.vectors import EmbeddingStore

CANDIDATE_SCHEMA = "edu-law-graph-v2-alignment-candidates/1.0"
REVIEW_SCHEMA = "edu-law-graph-v2-alignment-review/1.0"
RELATION = "CORRESPONDS_TO"
REVIEWER = "PRIMARY_ASSISTANT_USER_DELEGATED"
# Chronological order of the locked corpus; an edge points from the older version.
DOCUMENT_ORDER = ("vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022")
# Fixed before any review or measurement (ADR-0100); review decides, not thresholds.
ARTICLE_MIN_SCORE = 0.60
CLAUSE_MIN_COSINE = 0.80
CONCEPT_TYPES = ("LEGAL_CONCEPT", "APPLICABILITY_SCOPE")
LEGAL_NODE_TYPES = {"ARTICLE", "CLAUSE", "POINT"}
VERDICTS = {"ACCEPT", "REJECT"}


@dataclass(frozen=True)
class AlignmentCandidate:
    candidate_id: str
    kind: str  # ARTICLE | CLAUSE | CONCEPT
    left: str  # tree node ID (provisions) or entity ID (concepts), older document
    right: str
    left_document: str
    right_document: str
    score: float
    runner_up: float
    basis: str


def candidate_id(kind: str, left: str, right: str) -> str:
    digest = hashlib.sha256(f"{kind}\n{left}\n{right}".encode()).hexdigest()
    return f"align:{digest[:24]}"


def normalize_label(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def article_title(source_text: str) -> str:
    first = source_text.split("\n", 1)[0]
    return normalize_label(re.sub(r"^\s*Điều\s+\d+[a-zđ]?\s*\.\s*", "", first))


def _ordered(left_doc: str, right_doc: str) -> bool:
    return DOCUMENT_ORDER.index(left_doc) < DOCUMENT_ORDER.index(right_doc)


def _document_pairs(documents: Sequence[str]) -> list[tuple[str, str]]:
    present = [d for d in DOCUMENT_ORDER if d in documents]
    return [(a, b) for i, a in enumerate(present) for b in present[i + 1:]]


def _mutual_best(
    scores: np.ndarray[Any, Any], minimum: float,
) -> list[tuple[int, int, float, float]]:
    """Pairs (i, j) that are each other's unique best, at or above ``minimum``."""
    pairs: list[tuple[int, int, float, float]] = []
    if scores.size == 0:
        return pairs
    for i in range(scores.shape[0]):
        j = int(np.argmax(scores[i]))
        if int(np.argmax(scores[:, j])) != i or scores[i, j] < minimum:
            continue
        row = np.sort(scores[i])
        runner_up = float(row[-2]) if row.size > 1 else 0.0
        pairs.append((i, j, float(scores[i, j]), runner_up))
    return pairs


def article_candidates(
    articles: Mapping[str, Mapping[str, str]],
    vectors: Mapping[str, np.ndarray[Any, Any]],
    *,
    minimum: float = ARTICLE_MIN_SCORE,
) -> list[AlignmentCandidate]:
    """``articles`` maps node ID → {document, part, title}; vectors are L2-normalized."""
    output = []
    documents = sorted({a["document"] for a in articles.values()})
    for left_doc, right_doc in _document_pairs(documents):
        parts = sorted({a["part"] for a in articles.values()})
        for part in parts:
            left = sorted(k for k, a in articles.items()
                          if a["document"] == left_doc and a["part"] == part)
            right = sorted(k for k, a in articles.items()
                           if a["document"] == right_doc and a["part"] == part)
            if not left or not right:
                continue
            scores = np.array([[
                0.5 * difflib.SequenceMatcher(
                    None, articles[a]["title"], articles[b]["title"]).ratio()
                + 0.5 * float(vectors[a] @ vectors[b])
                for b in right] for a in left])
            for i, j, score, runner_up in _mutual_best(scores, minimum):
                output.append(AlignmentCandidate(
                    candidate_id("ARTICLE", left[i], right[j]), "ARTICLE", left[i], right[j],
                    left_doc, right_doc, round(score, 6), round(runner_up, 6),
                    "0.5 title similarity + 0.5 cosine(mean family vector); mutual best",
                ))
    return output


def clause_candidates(
    article_pairs: Sequence[AlignmentCandidate],
    clauses_by_article: Mapping[str, Sequence[str]],
    vectors: Mapping[str, np.ndarray[Any, Any]],
    *,
    minimum: float = CLAUSE_MIN_COSINE,
) -> list[AlignmentCandidate]:
    output = []
    for pair in article_pairs:
        left = sorted(clauses_by_article.get(pair.left, ()))
        right = sorted(clauses_by_article.get(pair.right, ()))
        if not left or not right:
            continue
        scores = np.array([[float(vectors[a] @ vectors[b]) for b in right] for a in left])
        for i, j, score, runner_up in _mutual_best(scores, minimum):
            output.append(AlignmentCandidate(
                candidate_id("CLAUSE", left[i], right[j]), "CLAUSE", left[i], right[j],
                pair.left_document, pair.right_document, round(score, 6), round(runner_up, 6),
                f"cosine(clause family vector) mutual best within {pair.candidate_id}",
            ))
    return output


def concept_candidates(entities: Mapping[str, Mapping[str, Any]]) -> list[AlignmentCandidate]:
    """Same normalized name, same entity type, different documents (one per doc pair)."""
    groups: dict[tuple[str, str], dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for key, entity in entities.items():
        if entity["type"] in CONCEPT_TYPES and entity.get("document_id"):
            label = normalize_label(str(entity["label"]))
            groups[(entity["type"], label)][str(entity["document_id"])].append(key)
    output = []
    for (_, label), by_document in sorted(groups.items()):
        for left_doc, right_doc in _document_pairs(sorted(by_document)):
            left, right = by_document[left_doc], by_document[right_doc]
            if len(left) != 1 or len(right) != 1:
                continue  # Ambiguous within one document: never auto-propose.
            output.append(AlignmentCandidate(
                candidate_id("CONCEPT", left[0], right[0]), "CONCEPT", left[0], right[0],
                left_doc, right_doc, 1.0, 0.0, f"identical normalized name: {label}",
            ))
    return output


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")


def candidate_ledger(
    candidates: Sequence[AlignmentCandidate], parent: Mapping[str, str],
) -> dict[str, Any]:
    rows = [asdict(c) for c in sorted(candidates, key=lambda c: (c.kind, c.left, c.right))]
    if len({r["candidate_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate alignment candidate")
    return {
        "schemaVersion": CANDIDATE_SCHEMA,
        "parentReleaseId": parent["releaseId"],
        "parentManifestSha256": parent["manifestSha256"],
        "sourceGraphSha256": parent["sourceGraphSha256"],
        "thresholds": {"articleMinScore": ARTICLE_MIN_SCORE, "clauseMinCosine": CLAUSE_MIN_COSINE},
        "candidates": rows,
        "candidateSetSha256": hashlib.sha256(_canonical_bytes(rows)).hexdigest().upper(),
    }


def _article_of(records: Mapping[str, Any], node_id: str) -> str | None:
    while node_id in records and records[node_id]["node_type"] != "ARTICLE":
        node_id = records[node_id].get("parent_node_id")
    return node_id if node_id in records else None


def _part_of(records: Mapping[str, Any], node_id: str) -> str:
    path = records[node_id].get("hierarchy_path", [])
    return str(path[1]) if len(path) > 1 else ""


def build_candidates(root: Path, config: HierarchicalRAGConfig) -> dict[str, Any]:
    """Propose candidates from the configured parent bundle (0 LLM, read-only)."""
    bundle_dir = (root / config.bundle_path).resolve()
    records, allowed, bundle = load_bundle(root, config)
    families = EvidenceFamilyIndex(records, allowed, include_ancestor_text=True)
    store = EmbeddingStore(bundle_dir / "vectors.npz")
    family_ids = sorted(families.families)
    matrix = store.matrix("families", family_ids)
    family_vectors = {f: matrix[i] for i, f in enumerate(family_ids)}
    by_article: dict[str, list[str]] = defaultdict(list)
    for family_id in family_ids:
        article = _article_of(records, family_id)
        if article is not None:
            by_article[article].append(family_id)
    article_vectors = {}
    for article, members in by_article.items():
        mean = np.mean([family_vectors[f] for f in members], axis=0)
        article_vectors[article] = mean / np.linalg.norm(mean)
    articles = {
        node_id: {
            "document": str(records[node_id]["document_id"]),
            "part": _part_of(records, node_id),
            "title": article_title(str(records[node_id]["source_text"])),
        }
        for node_id in by_article
    }
    article_pairs = article_candidates(articles, article_vectors)
    clauses = {
        article: [f for f in members if records[f]["node_type"] == "CLAUSE"]
        for article, members in by_article.items()
    }
    raw_graph = read_json(bundle_dir / "source/graph.json")
    labels = {node["id"]: node["name"] for node in raw_graph["nodes"]}
    concept_view = {
        key: {**entity, "label": labels[key]} for key, entity in bundle["entities"].items()
    }
    manifest = read_json(bundle_dir / "manifest.json")
    return candidate_ledger(
        [*article_pairs, *clause_candidates(article_pairs, clauses, family_vectors),
         *concept_candidates(concept_view)],
        {
            "releaseId": manifest["releaseId"],
            "manifestSha256": sha256(bundle_dir / "manifest.json"),
            "sourceGraphSha256": sha256(bundle_dir / "source/graph.json"),
        },
    )


def compile_review(
    ledger: Mapping[str, Any], review: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Accepted pairs: every candidate has exactly one reviewed verdict; additions explicit."""
    if ledger.get("schemaVersion") != CANDIDATE_SCHEMA or review.get("schemaVersion") != (
        REVIEW_SCHEMA
    ):
        raise ValueError("Unknown alignment candidate or review schema")
    rows = list(ledger["candidates"])
    if hashlib.sha256(_canonical_bytes(rows)).hexdigest().upper() != ledger[
        "candidateSetSha256"
    ] or review.get("candidateSetSha256") != ledger["candidateSetSha256"]:
        raise ValueError("Alignment review is not bound to this candidate set")
    decisions = review.get("decisions", {})
    known = {row["candidate_id"] for row in rows}
    if set(decisions) != known:
        raise ValueError("Alignment review must decide every candidate exactly once")
    accepted = []
    for row in rows:
        decision = decisions[row["candidate_id"]]
        if decision.get("verdict") not in VERDICTS or not str(decision.get("reason", "")).strip():
            raise ValueError(f"Unreviewed alignment candidate: {row['candidate_id']}")
        if decision["verdict"] == "ACCEPT":
            accepted.append({**row, "decision": "ACCEPT", "reason": decision["reason"]})
    for addition in review.get("additions", []):
        kind, left, right = addition.get("kind"), addition.get("left"), addition.get("right")
        if kind not in {"ARTICLE", "CLAUSE", "CONCEPT"} or not str(
            addition.get("reason", "")
        ).strip() or not left or not right:
            raise ValueError("Alignment addition needs kind, endpoints and a reason")
        accepted.append({
            "candidate_id": candidate_id(kind, left, right), "kind": kind,
            "left": left, "right": right, "decision": "ADD", "reason": addition["reason"],
            "basis": "primary source review addition",
        })
    if len({a["candidate_id"] for a in accepted}) != len(accepted):
        raise ValueError("Duplicate accepted alignment")
    return accepted


def alignment_edges(
    accepted: Sequence[Mapping[str, Any]],
    records: Mapping[str, Any],
    graph: Mapping[str, Any],
    mapping: Mapping[str, Any],
    crosswalk: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Source-bound semantic edges; endpoints validated against the parent graph."""
    nodes = {node["id"]: node for node in graph["nodes"]}
    active = {
        k for k, n in nodes.items() if n.get("review_status") not in {"REJECTED", "UNRESOLVED"}
    }
    provision_of: dict[str, str] = {}
    for entity_id, tree_nodes in mapping["graphToTree"].items():
        if entity_id in active and nodes[entity_id]["entity_type"] == "PROVISION":
            for node_id in tree_nodes:
                if node_id in provision_of:
                    raise ValueError(f"Tree node owns two PROVISION entities: {node_id}")
                provision_of[node_id] = entity_id
    edges = []
    seen: set[tuple[str, str]] = set()
    for item in accepted:
        if item["kind"] == "CONCEPT":
            left, right = item["left"], item["right"]
            # The serving loader keeps an edge only with ARTICLE/CLAUSE/POINT evidence.
            evidence_nodes = [sorted(
                n for n in mapping["graphToTree"].get(e, ())
                if records.get(n, {}).get("node_type") in LEGAL_NODE_TYPES
            )[:1] for e in (left, right)]
            if not all(evidence_nodes):
                raise ValueError("Concept alignment endpoint has no Tree evidence")
            evidence = [nodes_[0] for nodes_ in evidence_nodes]
        else:
            if item["left"] not in records or item["right"] not in records:
                raise ValueError("Provision alignment refers to an unknown Tree node")
            left, right = provision_of.get(item["left"]), provision_of.get(item["right"])
            if left is None or right is None:
                raise ValueError("Provision alignment endpoint has no active PROVISION")
            evidence = [item["left"], item["right"]]
        if left not in active or right not in active:
            raise ValueError("Alignment endpoint is not an active graph entity")
        source, target = nodes[left], nodes[right]
        if source["entity_type"] != target["entity_type"]:
            raise ValueError("Alignment endpoints must have the same entity type")
        if source["document_id"] == target["document_id"]:
            raise ValueError("CORRESPONDS_TO must link two different documents")
        if not _ordered(source["document_id"], target["document_id"]):
            left, right, evidence = right, left, evidence[::-1]
        if (left, right) in seen:
            raise ValueError("Duplicate CORRESPONDS_TO edge")
        seen.add((left, right))
        key = "relation:align:" + hashlib.sha256(f"{left}\n{right}".encode()).hexdigest()[:24]
        edges.append({
            "src_entity_name": left, "tgt_entity_name": right, "relation_name": RELATION,
            "weight": 1.0, "description": item["kind"],
            "source_ids": sorted({crosswalk[n]["globalId"] for n in evidence}),
            "evidence": [{"node_id": n} for n in evidence],
            "layer": "semantic", "review_status": "USER_DELEGATED_AI_REVIEWED",
            "source": left, "target": right, "key": key,
            "alignment_record": {
                "task": "T143", "candidateId": item["candidate_id"], "kind": item["kind"],
                "decision": item["decision"], "reason": item["reason"],
            },
        })
    return edges


def publish_alignment_release(
    root: Path,
    config: HierarchicalRAGConfig,
    candidates_path: Path,
    review_path: Path,
    destination: Path,
) -> dict[str, Any]:
    """Publish a new immutable release with reviewed CORRESPONDS_TO edges; never activate."""
    root = root.resolve()
    original = (root / config.bundle_path).resolve()
    ledger, review = read_json(candidates_path), read_json(review_path)
    if (
        ledger["parentManifestSha256"] != sha256(original / "manifest.json")
        or ledger["sourceGraphSha256"] != sha256(original / "source/graph.json")
    ):
        raise ValueError("Alignment candidates were proposed from a different parent bundle")
    records, _, _ = load_bundle(root, config)
    graph = read_json(original / "source/graph.json")
    if any(edge.get("relation_name") == RELATION for edge in graph["edges"]):
        raise ValueError("Parent graph already contains CORRESPONDS_TO edges")
    mapping = read_json(original / "source/mapping.json")
    crosswalk = read_json(original / "source/crosswalk.json")
    accepted = compile_review(ledger, review)
    edges = alignment_edges(accepted, records, graph, mapping, crosswalk)
    graph = {**graph, "edges": [*graph["edges"], *edges]}
    graph["alignment_review"] = {
        "task": "T143", "reviewer": review.get("reviewer", REVIEWER),
        "candidates": "source/alignment-candidates.json",
        "review": "source/alignment-review.json", "humanLegalCertification": False,
    }
    if audit_records(records, graph, mapping, crosswalk):
        raise ValueError("Aligned graph fails source/mapping integrity audit")
    manifest = read_json(original / "manifest.json")
    manifest.update(
        releaseId=destination.name,
        parentReleaseId=manifest["releaseId"],
        parentManifestSha256=sha256(original / "manifest.json"),
        activationDecision="Not activated; ADR-0100 gate decides promotion",
    )
    kinds: dict[str, int] = defaultdict(int)
    for item in accepted:
        kinds[item["kind"]] += 1
    manifest["alignmentReview"] = {
        "task": "T143", "reviewer": review.get("reviewer", REVIEWER),
        "candidateSetSha256": ledger["candidateSetSha256"],
        "candidates": len(ledger["candidates"]),
        "accepted": sum(a["decision"] == "ACCEPT" for a in accepted),
        "added": sum(a["decision"] == "ADD" for a in accepted),
        "edgesByKind": dict(sorted(kinds.items())),
        "humanLegalCertification": False,
    }
    counts = manifest.setdefault("counts", {})
    counts["correspondenceEdges"] = len(edges)
    counts["activeSemanticEdges"] = sum(
        e["layer"] == "semantic" and e.get("review_status") not in {"REJECTED", "UNRESOLVED"}
        for e in graph["edges"]
    )

    def json_bytes(value: Any) -> bytes:
        return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    return publish_review_release(root, config, destination, manifest, {
        "source/graph.json": json_bytes(graph),
        "source/alignment-candidates.json": json_bytes(ledger),
        "source/alignment-review.json": json_bytes(review),
    })


__all__ = [
    "ARTICLE_MIN_SCORE",
    "CANDIDATE_SCHEMA",
    "CLAUSE_MIN_COSINE",
    "RELATION",
    "REVIEW_SCHEMA",
    "AlignmentCandidate",
    "alignment_edges",
    "article_candidates",
    "build_candidates",
    "candidate_ledger",
    "clause_candidates",
    "compile_review",
    "concept_candidates",
    "publish_alignment_release",
]
