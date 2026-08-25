from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from edu_law_data.inventory import CorpusInventory, InventoryEntry
from edu_law_data.schemas import CleanDocument, ExtractionMethod
from edu_law_data.segmentation import PageSource, parse_legal_markdown
from edu_law_data.tree import validate_tree


class CandidateModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
    )


class TreeCandidateDataset(CandidateModel):
    schema_version: str = "1.0"
    status: str = "UNREVIEWED_CANDIDATE"
    documents: tuple[CleanDocument, ...] = Field(min_length=1)


class DocumentValidationSummary(CandidateModel):
    document_id: str
    total_nodes: int = Field(ge=1)
    node_type_counts: dict[str, int]
    validation_status: str = "PASSED"


class TreeCandidateValidationReport(CandidateModel):
    schema_version: str = "1.0"
    candidate_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    total_documents: int = Field(ge=1)
    total_nodes: int = Field(ge=1)
    documents: tuple[DocumentValidationSummary, ...]
    llm_audit_status: str = "NOT_STARTED"
    publish_status: str = "BLOCKED_PENDING_T12_REVIEW"


def _write_json_atomic(path: Path, model: BaseModel) -> bytes:
    payload = (
        json.dumps(
            model.model_dump(mode="json", by_alias=True),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(f"{path.suffix}.tmp")
    temporary_path.write_bytes(payload)
    temporary_path.replace(path)
    return payload


def _entry_by_role(
    inventory: CorpusInventory, document_id: str, role: str
) -> InventoryEntry | None:
    matches = [
        entry
        for entry in inventory.by_document_id(document_id)
        if entry.role == role
    ]
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError(f"expected one {role} entry for {document_id}")
    return matches[0]


def _load_page_sources(path: Path) -> dict[str, dict[int, PageSource]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("extraction route manifest must be a list")
    result: dict[str, dict[int, PageSource]] = {}
    for record in payload:
        if not isinstance(record, dict):
            raise ValueError("extraction route record must be an object")
        document_id = str(record["document_id"])
        canonical_page = int(record["canonical_page"])
        try:
            method = ExtractionMethod(str(record["extraction_method"]))
        except ValueError as exc:
            raise ValueError(
                f"page {document_id}:{canonical_page} is not ready for Tree parsing"
            ) from exc
        source = PageSource(
            canonical_page=canonical_page,
            extraction_method=method,
            support_page=record.get("support_page"),
        )
        pages = result.setdefault(document_id, {})
        if canonical_page in pages:
            raise ValueError(f"duplicate route for {document_id}:{canonical_page}")
        pages[canonical_page] = source
    return result


def build_tree_candidates(
    *,
    interim_dir: Path,
    candidate_path: Path,
    report_path: Path,
) -> TreeCandidateDataset:
    """Build and validate deterministic candidates; never audit or publish them."""
    inventory_path = interim_dir / "manifests/main-data-inventory.json"
    route_path = interim_dir / "manifests/extraction-routes.json"
    inventory = CorpusInventory.model_validate_json(inventory_path.read_text(encoding="utf-8"))
    sources_by_document = _load_page_sources(route_path)

    canonical_entries = [
        entry for entry in inventory.entries if entry.role == "IN_SCOPE_CANONICAL"
    ]
    if len(canonical_entries) != 3:
        raise ValueError("Tree candidates require exactly three canonical documents")

    documents: list[CleanDocument] = []
    summaries: list[DocumentValidationSummary] = []
    for canonical in canonical_entries:
        document_id = canonical.logical_document_id
        support = _entry_by_role(inventory, document_id, "EXTRACTION_SUPPORT")
        markdown_path = interim_dir / "documents" / f"{document_id}.md"
        document = parse_legal_markdown(
            markdown_path.read_text(encoding="utf-8"),
            page_sources=sources_by_document.get(document_id, {}),
            support_path=support.relative_path if support is not None else None,
            support_sha256=support.sha256 if support is not None else None,
        )
        if document.canonical_sha256 != canonical.sha256:
            raise ValueError(f"canonical hash mismatch for {document_id}")
        validate_tree(document)
        documents.append(document)
        counts = Counter(node.node_type.value for node in document.nodes)
        summaries.append(
            DocumentValidationSummary(
                document_id=document_id,
                total_nodes=len(document.nodes),
                node_type_counts=dict(sorted(counts.items())),
            )
        )

    dataset = TreeCandidateDataset(documents=tuple(documents))
    candidate_bytes = _write_json_atomic(candidate_path, dataset)
    report = TreeCandidateValidationReport(
        candidate_sha256=hashlib.sha256(candidate_bytes).hexdigest(),
        total_documents=len(documents),
        total_nodes=sum(len(document.nodes) for document in documents),
        documents=tuple(summaries),
    )
    _write_json_atomic(report_path, report)
    return dataset


__all__ = [
    "DocumentValidationSummary",
    "TreeCandidateDataset",
    "TreeCandidateValidationReport",
    "build_tree_candidates",
]
