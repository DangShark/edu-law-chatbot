from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pymupdf
from pydantic import BaseModel, ConfigDict

from edu_law_data.corpus import CorpusConfig, RawProvenance, resolve_repo_path

RepresentationRole = Literal["IN_SCOPE_CANONICAL", "EXTRACTION_SUPPORT"]


class InventoryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    logical_document_id: str
    document_number: str
    role: RepresentationRole
    relative_path: str
    canonical_relative_path: str
    byte_size: int
    page_count: int
    sha256: str
    raw_provenance: RawProvenance
    raw_provenance_available: bool


class CorpusInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = "1.0"
    entries: tuple[InventoryEntry, ...]

    def by_document_id(self, document_id: str) -> list[InventoryEntry]:
        return [entry for entry in self.entries if entry.logical_document_id == document_id]


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def validate_data_allowlist(config: CorpusConfig, repo_root: Path) -> None:
    """Reject unconfigured files beside the locked canonical/support corpus."""
    allowed_paths = {
        resolve_repo_path(repo_root, document.canonical_path)
        for document in config.documents
    }
    allowed_paths.update(
        resolve_repo_path(repo_root, document.extraction_support.path)
        for document in config.documents
        if document.extraction_support is not None
    )
    locked_directories = {path.parent for path in allowed_paths}
    unexpected_paths = sorted(
        path
        for directory in locked_directories
        if directory.is_dir()
        for path in directory.rglob("*")
        if path.is_file() and path not in allowed_paths
    )
    if unexpected_paths:
        relative_paths = [
            path.relative_to(repo_root).as_posix() for path in unexpected_paths
        ]
        raise ValueError(
            "files outside the corpus allowlist: " + ", ".join(relative_paths)
        )


def _entry(
    *,
    config_path: str,
    canonical_path: str,
    role: RepresentationRole,
    document_id: str,
    document_number: str,
    raw_provenance: RawProvenance,
    repo_root: Path,
) -> InventoryEntry:
    absolute_path = resolve_repo_path(repo_root, config_path)
    with pymupdf.open(absolute_path) as pdf:
        page_count = pdf.page_count
    return InventoryEntry(
        logical_document_id=document_id,
        document_number=document_number,
        role=role,
        relative_path=config_path,
        canonical_relative_path=canonical_path,
        byte_size=absolute_path.stat().st_size,
        page_count=page_count,
        sha256=sha256_file(absolute_path),
        raw_provenance=raw_provenance,
        raw_provenance_available=resolve_repo_path(repo_root, raw_provenance.path).is_file(),
    )


def build_inventory(config: CorpusConfig, repo_root: Path) -> CorpusInventory:
    validate_data_allowlist(config, repo_root)
    entries: list[InventoryEntry] = []
    for document in config.documents:
        entries.append(
            _entry(
                config_path=document.canonical_path,
                canonical_path=document.canonical_path,
                role="IN_SCOPE_CANONICAL",
                document_id=document.document_id,
                document_number=document.document_number,
                raw_provenance=document.raw_provenance,
                repo_root=repo_root,
            )
        )
        support = document.extraction_support
        if support is not None:
            entries.append(
                _entry(
                    config_path=support.path,
                    canonical_path=document.canonical_path,
                    role="EXTRACTION_SUPPORT",
                    document_id=document.document_id,
                    document_number=document.document_number,
                    raw_provenance=document.raw_provenance,
                    repo_root=repo_root,
                )
            )
    return CorpusInventory(entries=tuple(entries))
