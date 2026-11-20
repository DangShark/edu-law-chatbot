"""Hash-bound exhaustive review queue; never produce semantic verdicts automatically."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.bundle import ENDPOINT_TYPES

REVIEWER = "PRIMARY_ASSISTANT_USER_DELEGATED"


def record_hash(record: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()


def build_review_queue(graph: dict[str, Any]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for kind, key in (("nodes", "id"), ("edges", "key")):
        rows = []
        seen = set()
        for index, record in enumerate(graph[kind]):
            identity = record[key]
            if identity in seen:
                raise ValueError("Duplicate graph record identity")
            seen.add(identity)
            rows.append(
                {
                    "index": index,
                    "id": identity,
                    "recordHash": record_hash(record),
                    "record": deepcopy(record),
                }
            )
        output[kind] = rows
    output["graphHash"] = record_hash(graph)
    return output


def validate_coverage(queue: dict[str, Any], decisions: list[dict[str, Any]]) -> None:
    expected = {
        (kind, row["id"]): row["recordHash"] for kind in ("nodes", "edges") for row in queue[kind]
    }
    seen = set()
    for decision in decisions:
        key = decision["kind"], decision["id"]
        if key in seen or key not in expected or expected[key] != decision["recordHash"]:
            raise ValueError("Duplicate, unknown or stale graph review decision")
        if decision["verdict"] not in {"KEEP", "REJECT", "REPAIR", "UNRESOLVED"} or (
            not decision["reason"].strip()
        ):
            raise ValueError("Every reviewed record requires verdict and reason")
        seen.add(key)
    if seen != set(expected):
        raise ValueError("Full graph review has missing decisions")


def build_source_packets(
    graph: dict[str, Any],
    records: dict[str, dict[str, Any]],
    graph_to_tree: dict[str, list[str]],
) -> list[dict[str, Any]]:
    """Group full source and unabridged bindings for a person to review, not approve."""
    packets: dict[str, dict[str, Any]] = {
        key: {"source": deepcopy(record), "nodes": [], "edges": []}
        for key, record in records.items()
    }
    for kind, identity in (("nodes", "id"), ("edges", "key")):
        for index, record in enumerate(graph[kind]):
            if kind == "edges" and record.get("layer") != "semantic":
                continue
            sources = {e["node_id"] for e in record.get("evidence", [])}
            if kind == "nodes":
                sources.update(graph_to_tree.get(record[identity], []))
            for source in sorted(sources):
                if source not in packets:
                    raise ValueError("Graph review references missing source")
                packets[source][kind].append({"index": index, "record": deepcopy(record)})
    return list(packets.values())


def compile_primary_review(
    graph: dict[str, Any],
    records: dict[str, Any],
    graph_to_tree: dict[str, list[str]],
    notes: dict[str, Any],
    source_graph_sha256: str,
) -> dict[str, Any]:
    """Materialize already-authored primary decisions; never infer semantic approval.

    The notes explicitly authorize KEEP for the completely read source packet set.
    This gate must not be used to substitute sampling or automatic quote matching
    for the primary review recorded in those notes.
    """
    if (
        notes.get("reviewStatus") != "COMPLETE_PRIMARY_SOURCE_REVIEW"
        or notes.get("defaultDisposition") != "KEEP_AFTER_PRIMARY_SOURCE_REVIEW"
        or notes.get("readPacketRanges") != [[0, len(records) - 1]]
        or notes.get("sourceGraphSha256", "").upper() != source_graph_sha256.upper()
    ):
        raise ValueError("Primary review is incomplete or source hash is stale")
    queue = build_review_queue(graph)
    decisions = []
    retired = {int(i) for i in notes.get("nodeRejections", {})}
    groups = {
        "headingEdgeRejections": notes.get("headingEdgeReason", ""),
        "catalogEdgeRejections": notes.get("catalogEdgeReason", ""),
    }
    rejects = dict(notes.get("edgeRejections", {}))
    for group, reason in groups.items():
        for index in notes.get(group, []):
            rejects.setdefault(str(index), reason)
    for field, size in (
        ("nodeRepairs", len(graph["nodes"])),
        ("nodeRejections", len(graph["nodes"])),
        ("edgeDefinitionRetypes", len(graph["edges"])),
    ):
        if any(not 0 <= int(i) < size for i in notes.get(field, {})):
            raise ValueError("Review notes contain unknown record index")
    if any(not 0 <= int(i) < len(graph["edges"]) for i in rejects):
        raise ValueError("Review notes contain unknown edge index")
    for field in ("scopeMoveCohortToCondition", "scopeProgramToSubject"):
        if any(not 0 <= int(i) < len(graph["nodes"]) for i in notes.get(field, [])):
            raise ValueError("Review notes contain unknown scope index")
    for kind in ("nodes", "edges"):
        for row in queue[kind]:
            index, record = row["index"], row["record"]
            key = str(index)
            sources = {v["node_id"] for v in record.get("evidence", [])}
            if kind == "nodes":
                sources.update(graph_to_tree.get(record["id"], []))
            if not sources <= records.keys():
                raise ValueError("Review evidence references missing source")
            verdict = "KEEP"
            patch: dict[str, Any] = {}
            reason = (
                "Source identity, hierarchy, label/type and contextual meaning personally reviewed"
                if kind == "nodes"
                else "Ownership identity verified separately from legal entailment"
                if record.get("layer") != "semantic"
                else f"{record['relation_name']} direction/endpoints/predicate supported "
                "by personally reviewed source/context"
            )
            if record.get("review_status") in {"REJECTED", "UNRESOLVED"}:
                verdict = "REJECT" if record["review_status"] == "REJECTED" else "UNRESOLVED"
                reason = "Preserve prior source-bound disposition; do not resurrect retired data"
            if kind == "nodes":
                if index in retired:
                    verdict, reason = "REJECT", notes["nodeRejections"][key]
                if key in notes.get("nodeRepairs", {}):
                    if index in retired or record["entity_type"] in {"DOCUMENT", "PROVISION"}:
                        raise ValueError("Conflicting or unsafe node repair")
                    repair = notes["nodeRepairs"][key]
                    name = repair["name"]
                    patch.update(name=name, description=name, aliases=[name])
                    verdict, reason = "REPAIR", repair["reason"]
                if index in notes.get("scopeMoveCohortToCondition", []):
                    scope = deepcopy(record["scope"])
                    scope["condition"].extend(scope["cohort"])
                    scope["cohort"] = []
                    if scope["scope_kind"] == "COHORT":
                        scope["scope_kind"] = "CONDITION"
                    patch["scope"] = scope
                if index in notes.get("scopeProgramToSubject", []):
                    scope = deepcopy(record["scope"])
                    scope.update(scope_kind="SUBJECT", program=[])
                    patch["scope"] = scope
                if "scope" in patch:
                    verdict = "REPAIR"
                    reason += "; " + notes["scopeRepairReason"]
            else:
                if key in rejects:
                    verdict, reason = "REJECT", rejects[key]
                if key in notes.get("edgeDefinitionRetypes", {}):
                    if key in rejects or record["relation_name"] != "REGULATES":
                        raise ValueError("Conflicting definition retype")
                    verdict = "REPAIR"
                    reason = notes["edgeDefinitionRetypes"][key]
                    patch.update(
                        source=record["target"],
                        target=record["source"],
                        src_entity_name=record["target"],
                        tgt_entity_name=record["source"],
                        relation_name="DEFINED_IN",
                    )
            pages: set[int] = set()
            for source in sources:
                provenance = records[source]["provenance"]
                pages.update(
                    range(provenance["canonical_page_start"], provenance["canonical_page_end"] + 1)
                )
            decisions.append(
                {
                    "kind": kind,
                    "id": row["id"],
                    "index": index,
                    "recordHash": row["recordHash"],
                    "verdict": verdict,
                    "reason": reason,
                    "reviewer": REVIEWER,
                    "sourceNodeIds": sorted(sources),
                    "sourceRecordHashes": {k: record_hash(records[k]) for k in sorted(sources)},
                    "canonicalPages": sorted(pages),
                    "patch": patch,
                }
            )
    # Applying is also a contract validation; no semantic decisions are made here.
    apply_primary_review(graph, decisions)
    return {
        "schemaVersion": "edu-law-primary-full-review/1.0",
        "task": "T128",
        "reviewer": REVIEWER,
        "sourceGraphSha256": source_graph_sha256.upper(),
        "graphHash": queue["graphHash"],
        "notesHash": record_hash(notes),
        "decisions": decisions,
    }


def apply_primary_review(
    graph: dict[str, Any],
    decisions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Apply complete hash-bound decisions with narrowly allowlisted mutations."""
    validate_coverage(build_review_queue(graph), decisions)
    result = deepcopy(graph)
    by_id = {
        kind: {r["id" if kind == "nodes" else "key"]: r for r in result[kind]}
        for kind in ("nodes", "edges")
    }
    for decision in decisions:
        kind, verdict = decision["kind"], decision["verdict"]
        record = by_id[kind][decision["id"]]
        patch = decision.get("patch", {})
        allowed = (
            {"name", "aliases", "description", "scope"}
            if kind == "nodes"
            else {"source", "target", "src_entity_name", "tgt_entity_name", "relation_name"}
        )
        if (
            decision.get("reviewer") != REVIEWER
            or not set(patch) <= allowed
            or (bool(patch) != (verdict == "REPAIR"))
            or (kind == "nodes" and patch and record["entity_type"] in {"DOCUMENT", "PROVISION"})
            or (
                record.get("review_status") in {"REJECTED", "UNRESOLVED"}
                and verdict not in {"REJECT", "UNRESOLVED"}
            )
        ):
            raise ValueError("Unreviewed, unsafe or conflicting review patch")
        if "name" in patch and (
            not isinstance(patch["name"], str)
            or not patch["name"].strip()
            or patch.get("aliases") != [patch["name"]]
            or patch.get("description") != patch["name"]
        ):
            raise ValueError("Label patch must synchronize name, aliases and description")
        record.update(deepcopy(patch))
        record["review_status"] = {
            "REJECT": "REJECTED",
            "UNRESOLVED": "UNRESOLVED",
        }.get(verdict, "USER_DELEGATED_AI_REVIEWED")
        record["full_review_record"] = {
            "task": "T128",
            "verdict": verdict,
            "originalRecordHash": decision["recordHash"],
        }
    nodes = by_id["nodes"]
    seen = set()
    for edge in result["edges"]:
        if edge.get("layer") != "semantic" or edge["review_status"] in {"REJECTED", "UNRESOLVED"}:
            continue
        if any(e not in nodes for e in (edge["source"], edge["target"])):
            raise ValueError("Review patch refers to unknown endpoint")
        if any(
            nodes[e]["review_status"] in {"REJECTED", "UNRESOLVED"}
            for e in (edge["source"], edge["target"])
        ):
            raise ValueError("Active semantic edge has retired endpoint")
        types = nodes[edge["source"]]["entity_type"], nodes[edge["target"]]["entity_type"]
        if types not in ENDPOINT_TYPES.get(edge["relation_name"], set()):
            raise ValueError("Review patch has invalid predicate direction/types")
        signature = edge["source"], edge["target"], edge["relation_name"]
        # Original graph may preserve parallel edges with different evidence.
        binding = signature, record_hash({"evidence": edge.get("evidence", [])})
        if binding in seen:
            raise ValueError("Review patch creates duplicate semantic binding")
        seen.add(binding)
    return result
