"""BOOKRAG_V5_EXPERIMENT: verify stored extraction lineage before ER resumes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset

from edu_law_rag.graph.entities.gradient_contracts import RawExtractionArtifact, validate_raw_input
from edu_law_rag.graph.entities.gradient_extraction import (
    ANCHOR_TYPES,
    PROMPT_VERSION,
    anchor_id,
    anchor_type,
    parse_extraction_response,
)


def verify_raw_journal(repository_root: Path, *, tree_bytes: bytes, raw_bytes: bytes) -> int:
    validate_raw_input(tree_bytes=tree_bytes, raw_bytes=raw_bytes)
    raw = RawExtractionArtifact.model_validate_json(raw_bytes)
    tree = PublishedCleanTreeDataset.model_validate_json(tree_bytes)
    nodes = {n.node_id: n for d in tree.documents for n in d.nodes}
    anchors = {
        anchor_id(n.node_id): (anchor_type(n), n.document_id)
        for n in nodes.values()
        if n.node_type in ANCHOR_TYPES
    }
    directory = repository_root.resolve() / "data/graph_extraction/bookrag-v5" / PROMPT_VERSION
    if directory.resolve() != directory:
        raise ValueError("extraction journal directory must not be redirected")
    base_bytes = (directory / "extraction-config.json").read_bytes()
    base_hash = hashlib.sha256(base_bytes).hexdigest()
    accepted_configs = {base_hash}
    if raw.config_sha256 != base_hash:
        repair_path = directory / "repair-config.json"
        if not repair_path.is_file():
            raise ValueError("raw input config hash differs from stored configuration")
        repair_bytes = repair_path.read_bytes()
        repair_hash = hashlib.sha256(repair_bytes).hexdigest()
        if json.loads(repair_bytes).get("baseConfigSha256") != base_hash:
            raise ValueError("repair config is not bound to base configuration")
        accepted_configs.add(repair_hash)
        if raw.config_sha256 != repair_hash:
            repair_v2_path = directory / "repair-v2-config.json"
            if not repair_v2_path.is_file():
                raise ValueError("raw input config hash differs from stored configuration")
            repair_v2_bytes = repair_v2_path.read_bytes()
            repair_v2_hash = hashlib.sha256(repair_v2_bytes).hexdigest()
            if (
                raw.config_sha256 != repair_v2_hash
                or json.loads(repair_v2_bytes).get("parentConfigSha256") != repair_hash
            ):
                raise ValueError("raw input config hash differs from stored configuration")
            accepted_configs.add(repair_v2_hash)
    base = json.loads(base_bytes)
    if base.get("cleanTreeSha256") != raw.clean_tree_sha256 or base.get("model") != raw.model_name:
        raise ValueError("base config model/tree binding mismatch")
    responses: dict[tuple[str, str], str] = {}
    for name in ("extraction-calls", "repair-calls", "repair-v2-calls"):
        for path in (directory / name).glob("*.response.json"):
            if path.resolve() != path:
                raise ValueError("response file must not be redirected")
            record = json.loads(path.read_bytes())
            request_hash = path.name.removesuffix(".response.json")
            request_path = path.with_name(request_hash + ".request.json")
            if request_path.resolve() != request_path:
                raise ValueError("request file must not be redirected")
            request_bytes = request_path.read_bytes()
            if hashlib.sha256(request_bytes).hexdigest() != request_hash:
                raise ValueError("stored request hash mismatch")
            request = json.loads(request_bytes)
            if request["configSha256"] not in accepted_configs:
                continue
            response = record["response"]
            response_hash = hashlib.sha256(response.encode("utf-8")).hexdigest()
            if record["requestSha256"] != request_hash or record["responseSha256"] != response_hash:
                raise ValueError("stored response hash mismatch")
            source = json.loads(request["messages"][1]["content"])
            node_id = source["originNodeId"]
            if (
                node_id not in nodes
                or source["sourceText"] != nodes[node_id].normalized_text
                or request["model"] != raw.model_name
            ):
                raise ValueError("stored request source/model binding mismatch")
            responses[node_id, response_hash] = response
    for unit in raw.units:
        response = responses.get((unit.source_node_id, unit.response_sha256))
        if response is None:
            raise ValueError("raw source unit has no bound journal response")
        expected = parse_extraction_response(nodes[unit.source_node_id], response, anchors)
        if expected != unit:
            raise ValueError("raw source unit differs from parsed journal response")
    return len(raw.units)
