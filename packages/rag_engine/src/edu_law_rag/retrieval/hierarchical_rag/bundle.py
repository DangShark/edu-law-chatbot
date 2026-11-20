from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import Field

from edu_law_rag.retrieval.contracts import ContractModel

DOCUMENT_IDS = frozenset({"vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"})
MODEL_ID = "AITeamVN/Vietnamese_Embedding"
MODEL_REVISION = "dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
ENTITY_TYPES = {"DOCUMENT", "PROVISION", "LEGAL_CONCEPT", "APPLICABILITY_SCOPE"}
SEMANTIC_TYPES = {
    "REGULATES",
    "DEFINED_IN",
    "REFERS_TO",
    "APPLIES_TO",
    "SUPERSEDES",
    "EXCEPTION_TO",
    "CORRESPONDS_TO",
}
# ADR-0100: the same provision/concept across two different regulation versions.
CROSS_DOCUMENT_RELATIONS = {"CORRESPONDS_TO"}
ENDPOINT_TYPES = {
    "REGULATES": {("PROVISION", "LEGAL_CONCEPT")},
    "DEFINED_IN": {("LEGAL_CONCEPT", "PROVISION")},
    "APPLIES_TO": {("PROVISION", "APPLICABILITY_SCOPE")},
    "REFERS_TO": {("PROVISION", "PROVISION"), ("PROVISION", "DOCUMENT")},
    "EXCEPTION_TO": {("PROVISION", "PROVISION")},
    "SUPERSEDES": {("DOCUMENT", "DOCUMENT")},
    "CORRESPONDS_TO": {
        ("PROVISION", "PROVISION"),
        ("LEGAL_CONCEPT", "LEGAL_CONCEPT"),
        ("APPLICABILITY_SCOPE", "APPLICABILITY_SCOPE"),
    },
}


class HierarchicalRAGConfig(ContractModel):
    bundle_path: Path
    model_cache_path: Path = Path("data/model_cache/hierarchical-rag-aiteamvn-dea33aa1")
    max_sequence_length: int = Field(default=2048, ge=2048, le=2048)
    context_bytes: int = Field(default=36000, ge=1, le=36000)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().upper()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_bundle(
    root: Path, config: HierarchicalRAGConfig
) -> tuple[dict[str, Any], set[str], dict[str, Any]]:
    path = (root / config.bundle_path).resolve()
    if not path.is_relative_to((root / "data/indexes").resolve()):
        raise ValueError("HierarchicalRAG bundle must be within data/indexes")
    manifest = read_json(path / "manifest.json")
    if set(manifest["documentIds"]) != DOCUMENT_IDS:
        raise ValueError("HierarchicalRAG corpus differs from the locked three regulations")
    if not manifest.get("activationAuthorized"):
        raise ValueError("HierarchicalRAG bundle activation is not authorized")
    required = {
        "source/graph.json",
        "source/mapping.json",
        "source/crosswalk.json",
        "citation-tree.json",
        "vectors.npz",
    }
    required.update(f"source/trees/{doc}/legal-records.json" for doc in DOCUMENT_IDS)
    if not required <= set(manifest["files"]):
        raise ValueError("HierarchicalRAG manifest omits required serving artifacts")
    for relative, expected in manifest["files"].items():
        file = (path / relative).resolve()
        if not file.is_relative_to(path) or sha256(file) != expected:
            raise ValueError("HierarchicalRAG bundle hash mismatch")
    for relative, expected in manifest["canonicalFiles"].items():
        file = (root / relative).resolve()
        if (
            not file.is_relative_to((root / "data/main_data/canonical").resolve())
            or sha256(file) != expected
        ):
            raise ValueError("HierarchicalRAG canonical source hash mismatch")
    contract = manifest["embedding"]
    if (
        (contract["modelId"], contract["revision"], contract["maxLength"], contract["dimension"])
        != (MODEL_ID, MODEL_REVISION, config.max_sequence_length, 1024)
        or contract["queryPrefix"]
        or contract["passagePrefix"]
    ):
        raise ValueError("HierarchicalRAG embedding contract mismatch")
    records: dict[str, Any] = {}
    for doc in sorted(DOCUMENT_IDS):
        for record in read_json(path / f"source/trees/{doc}/legal-records.json"):
            if record["node_id"] in records or record["document_id"] != doc:
                raise ValueError("Duplicate/mis-scoped imported tree node")
            records[record["node_id"]] = record
    if set(manifest["canonicalFiles"]) != {
        r["provenance"]["canonical_path"] for r in records.values()
    }:
        raise ValueError("HierarchicalRAG canonical source manifest is incomplete")
    for record in records.values():
        provenance = record["provenance"]
        expected = manifest["canonicalFiles"][provenance["canonical_path"]]
        if provenance["canonical_sha256"].upper() != expected:
            raise ValueError("Imported tree canonical provenance hash mismatch")
        text_hash = hashlib.sha256(record["source_text"].encode("utf-8")).hexdigest()
        if text_hash.upper() != provenance["source_text_sha256"].upper():
            raise ValueError("Imported tree source text hash mismatch")
        parent = record["parent_node_id"]
        if parent and (
            parent not in records or records[parent]["document_id"] != record["document_id"]
        ):
            raise ValueError("Imported tree parent is missing or crosses a document")
        visited = {record["node_id"]}
        while parent:
            if parent in visited:
                raise ValueError("Imported tree contains a parent cycle")
            visited.add(parent)
            parent = records[parent]["parent_node_id"]
    allowed = {
        key for key, r in records.items() if r["node_type"] in {"ARTICLE", "CLAUSE", "POINT"}
    }
    graph = read_json(path / "source/graph.json")
    mapping_payload = read_json(path / "source/mapping.json")
    mappings = mapping_payload["graphToTree"]
    graph_ids = {node["id"] for node in graph["nodes"]}
    if len(graph_ids) != len(graph["nodes"]) or not set(mappings) <= graph_ids:
        raise ValueError("Duplicate graph nodes or unknown mapping entity")
    reverse = mapping_payload["treeToGraph"]
    forward_pairs = {(entity, node) for entity, nodes in mappings.items() for node in nodes}
    reverse_pairs = {(entity, node) for node, entities in reverse.items() for entity in entities}
    if forward_pairs != reverse_pairs:
        raise ValueError("Imported graph/tree mapping is not bidirectional")
    crosswalk = read_json(path / "source/crosswalk.json")
    if set(crosswalk) != set(records):
        raise ValueError("Imported native tree crosswalk is incomplete")
    if any(node not in records for nodes in mappings.values() for node in nodes):
        raise ValueError("Imported mapping refers to an unknown tree node")
    entities: dict[str, Any] = {}
    for node in graph["nodes"]:
        if node["id"] in entities:
            raise ValueError("Duplicate imported graph node")
        if node["entity_type"] not in ENTITY_TYPES:
            raise ValueError("Unknown imported HierarchicalRAG entity type")
        if node.get("review_status") in {"REJECTED", "UNRESOLVED"}:
            continue
        entities[node["id"]] = {
            "type": node["entity_type"],
            "name": " ".join([node["name"], *node.get("aliases", [])]),
            "label": node["name"],
            "document_id": node.get("document_id"),
        }
    mapping = {key: set(nodes) & allowed for key, nodes in mappings.items() if key in entities}
    keep = {key for key, node in entities.items() if mapping.get(key) or node["type"] == "DOCUMENT"}
    entities = {key: node for key, node in entities.items() if key in keep}
    edges = []
    for edge in graph["edges"]:
        if edge["layer"] != "semantic" or edge.get("review_status") in {"REJECTED", "UNRESOLVED"}:
            continue
        if edge["relation_name"] not in SEMANTIC_TYPES:
            raise ValueError("Unknown imported HierarchicalRAG relation type")
        if edge["source"] not in graph_ids or edge["target"] not in graph_ids:
            raise ValueError("Imported graph edge endpoint is missing")
        if edge["source"] not in keep or edge["target"] not in keep:
            continue
        types = (entities[edge["source"]]["type"], entities[edge["target"]]["type"])
        if types not in ENDPOINT_TYPES[edge["relation_name"]]:
            raise ValueError("Imported graph relation endpoint types are invalid")
        if edge["relation_name"] in CROSS_DOCUMENT_RELATIONS and (
            entities[edge["source"]]["document_id"] == entities[edge["target"]]["document_id"]
        ):
            raise ValueError("Cross-version relation must link two different documents")
        for item in edge["evidence"]:
            if item["node_id"] not in records:
                raise ValueError("Imported graph evidence refers to an unknown tree node")
            quote = item.get("quote", "")
            if quote and " ".join(quote.split()) not in " ".join(
                records[item["node_id"]]["source_text"].split()
            ):
                raise ValueError("Imported graph quote is absent from its source")
        evidence = {item["node_id"] for item in edge["evidence"]} & allowed
        if evidence:
            edges.append((edge["source"], edge["target"], edge["relation_name"], evidence))
    return records, allowed, {"entities": entities, "mapping": mapping, "edges": edges}
