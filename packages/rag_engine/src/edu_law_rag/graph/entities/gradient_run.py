"""BOOKRAG_V5_EXPERIMENT: resumable raw-extraction orchestration, not publication."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Literal

from edu_law_data.schemas import LOCKED_CANONICAL_PATHS, LegalNode
from edu_law_data.tree import validate_tree
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset

from edu_law_rag.graph.entities.gradient_contracts import (
    RawExtractionArtifact,
    RawSourceUnit,
    validate_raw_input,
)
from edu_law_rag.graph.entities.gradient_extraction import (
    ANCHOR_TYPES,
    PROMPT_VERSION,
    anchor_id,
    anchor_type,
    extraction_messages,
    parse_extraction_response,
    repair_catalog_extraction_messages,
    repair_extraction_messages,
)
from edu_law_rag.graph.entities.gradient_journal import (
    CallJournal,
    ExhaustedModelAttempts,
    json_bytes,
    write_immutable,
)
from edu_law_rag.providers.chat import JsonChatProvider


def experiment_directory(repository_root: Path) -> Path:
    root = repository_root.resolve()
    directory = root / "data/graph_extraction/bookrag-v5"
    if directory.resolve() != directory:
        raise ValueError("v5 output must stay at its fixed, non-symlink location")
    return directory


def run_raw_extraction(
    repository_root: Path,
    provider: JsonChatProvider,
    *,
    workers: int = 4,
    limit: int | None = None,
    progress: Callable[[str], None] | None = None,
    retry_failed: bool = False,
) -> dict[str, object]:
    if not 1 <= workers <= 8 or (limit is not None and limit < 1):
        raise ValueError("invalid extraction worker/smoke limit")
    model_name: Literal["DeepSeek-V4-Flash", "deepseek-flash"]
    if provider.model == "deepseek-flash":
        model_name = "deepseek-flash"
    elif provider.model == "DeepSeek-V4-Flash":
        model_name = "DeepSeek-V4-Flash"
    else:
        raise ValueError("v5 extraction requires the locked DeepSeek Flash model")
    root = repository_root.resolve()
    directory = experiment_directory(root)
    extraction_directory = directory / PROMPT_VERSION
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    if tree_path.resolve() != tree_path:
        raise ValueError("v5 input tree path must not be redirected")
    tree_bytes = tree_path.read_bytes()
    tree = PublishedCleanTreeDataset.model_validate_json(tree_bytes)
    if len(tree.documents) != 3 or {d.document_id for d in tree.documents} != set(
        LOCKED_CANONICAL_PATHS
    ):
        raise ValueError("v5 requires exactly the three locked documents")
    for document in tree.documents:
        validate_tree(document)
    nodes = tuple(n for doc in tree.documents for n in doc.nodes)
    tree_hash = hashlib.sha256(tree_bytes).hexdigest()
    config = json_bytes(
        {
            "experiment": "BOOKRAG_V5_EXPERIMENT",
            "stage": "RAW_EXTRACTION",
            "promptVersion": PROMPT_VERSION,
            "cleanTreeSha256": tree_hash,
            "model": model_name,
            "maxTokens": 8192,
            "temperature": 0,
            "timeoutSeconds": 180,
            "retryAttempts": 3,
            "maxApiCalls": 10000,
            "sourceUnits": "ALL_NODES_IN_TREE_ORDER",
            "seedCanonical": False,
        }
    )
    config_hash = hashlib.sha256(config).hexdigest()
    write_immutable(extraction_directory / "extraction-config.json", config)
    # Materialize the fixed directories before starting any worker threads.
    for subdirectory in ("extraction-calls", "raw-units"):
        (extraction_directory / subdirectory).mkdir(parents=True, exist_ok=True)
    journal = CallJournal(
        extraction_directory / "extraction-calls", provider, config_sha256=config_hash
    )
    effective_config_hash = config_hash
    repair_journal: CallJournal | None = None
    repair_v2_journal: CallJournal | None = None
    if retry_failed:
        repair_config = json_bytes(
            {
                "baseConfigSha256": config_hash,
                "repairPromptVersion": "REPAIR_EXACT_SOURCE_V1",
                "retryAttempts": 3,
                "maxApiCalls": 10000,
                "trigger": "EXHAUSTED_BASE_ATTEMPTS_ONLY",
            }
        )
        effective_config_hash = hashlib.sha256(repair_config).hexdigest()
        write_immutable(extraction_directory / "repair-config.json", repair_config)
        repair_journal = CallJournal(
            extraction_directory / "repair-calls", provider, config_sha256=effective_config_hash
        )
        repair_v2_config = json_bytes(
            {
                "parentConfigSha256": effective_config_hash,
                "repairPromptVersion": "REPAIR_CATALOG_ID_V2",
                "retryAttempts": 3,
                "maxApiCalls": 10000,
                "trigger": "EXHAUSTED_REPAIR_V1_ATTEMPTS_ONLY",
            }
        )
        effective_config_hash = hashlib.sha256(repair_v2_config).hexdigest()
        write_immutable(extraction_directory / "repair-v2-config.json", repair_v2_config)
        repair_v2_journal = CallJournal(
            extraction_directory / "repair-v2-calls",
            provider,
            config_sha256=effective_config_hash,
        )
    anchors = {
        anchor_id(n.node_id): (anchor_type(n), n.document_id)
        for n in nodes
        if n.node_type in ANCHOR_TYPES
    }

    def extract(node: LegalNode) -> RawSourceUnit:
        messages = extraction_messages(node, nodes)

        def validate(response: str) -> RawSourceUnit:
            return parse_extraction_response(node, response, anchors)

        try:
            result = journal.complete(messages, validate)
        except ExhaustedModelAttempts:
            if repair_journal is None:
                raise
            try:
                result = repair_journal.complete(repair_extraction_messages(node, nodes), validate)
            except ExhaustedModelAttempts:
                if repair_v2_journal is None:
                    raise
                result = repair_v2_journal.complete(
                    repair_catalog_extraction_messages(node, nodes), validate
                )
        key = hashlib.sha256(node.node_id.encode("utf-8")).hexdigest()
        write_immutable(
            extraction_directory / "raw-units" / f"{key}.json",
            (result.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8"),
        )
        return result

    selected_nodes = nodes[:limit] if limit else nodes
    results: dict[str, RawSourceUnit] = {}
    failures: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        pending = {executor.submit(extract, node): node.node_id for node in selected_nodes}
        for future in as_completed(pending):
            node_id = pending[future]
            try:
                results[node_id] = future.result()
            except (ValueError, RuntimeError, OSError) as exc:
                failures[node_id] = type(exc).__name__
            if progress:
                progress(
                    f"raw {len(results) + len(failures)}/{len(selected_nodes)} "
                    f"ok={len(results)} failed={len(failures)} api_calls={journal.calls}"
                )
    report: dict[str, object] = {
        "status": "FAILED" if failures else "SMOKE_ONLY",
        "sourceUnitCount": len(results),
        "targetUnitCount": len(nodes),
        "failures": failures,
        "cleanTreeSha256": tree_hash,
        "entityMentionCount": sum(len(u.entities) for u in results.values()),
        "relationMentionCount": sum(len(u.relations) for u in results.values()),
    }
    if not failures and len(results) == len(nodes):
        raw = RawExtractionArtifact(
            schema_version="5.0",
            stage="RAW_EXTRACTION",
            clean_tree_sha256=tree_hash,
            config_sha256=effective_config_hash,
            model_name=model_name,
            prompt_version=PROMPT_VERSION,
            units=tuple(results[n.node_id] for n in nodes),
        )
        raw_bytes = (raw.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8")
        manifest = validate_raw_input(tree_bytes=tree_bytes, raw_bytes=raw_bytes)
        write_immutable(directory / "raw-extraction.json", raw_bytes)
        write_immutable(
            directory / "raw-input-manifest.json",
            (manifest.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8"),
        )
        report["status"] = manifest.status
        report["rawInputSha256"] = manifest.raw_input_sha256
    report_bytes = json_bytes(report)
    report_hash = hashlib.sha256(report_bytes).hexdigest()
    write_immutable(directory / "run-reports" / f"{report_hash}.json", report_bytes)
    return report
