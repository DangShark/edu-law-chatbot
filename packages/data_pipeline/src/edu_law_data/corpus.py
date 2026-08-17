from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pymupdf
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

EXPECTED_DOCUMENT_IDS = {
    "vnu_qd_3079_2010",
    "vnu_qd_5115_2014",
    "vnu_qd_3626_2022",
}


class RawProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_page_range(self) -> RawProvenance:
        has_start = self.page_start is not None
        has_end = self.page_end is not None
        if has_start != has_end:
            raise ValueError("raw provenance page_start and page_end must be provided together")
        if (
            self.page_start is not None
            and self.page_end is not None
            and self.page_start > self.page_end
        ):
            raise ValueError("raw provenance page_start must not exceed page_end")
        return self


class ValidationAnchor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    support_page: int = Field(ge=1)
    canonical_page: int = Field(ge=1)
    contains: str = Field(min_length=1)


class ExtractionSupport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    expected_pages: int = Field(ge=1)
    canonical_page_offset: int = Field(ge=0)
    validation_anchors: tuple[ValidationAnchor, ...] = ()


class DocumentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str = Field(pattern=r"^[a-z0-9_]+$")
    document_number: str = Field(min_length=1)
    title: str = Field(min_length=1)
    canonical_path: str
    raw_provenance: RawProvenance
    expected_pages: int = Field(ge=1)
    issued_date: date
    strip_page_numbers: bool = False
    repeated_header_patterns: tuple[str, ...] = ()
    extraction_support: ExtractionSupport | None = None

    @model_validator(mode="after")
    def validate_patterns_and_ranges(self) -> DocumentSpec:
        for pattern in self.repeated_header_patterns:
            re.compile(pattern)
        provenance = self.raw_provenance
        if provenance.page_start is not None and provenance.page_end is not None:
            page_count = provenance.page_end - provenance.page_start + 1
            if page_count != self.expected_pages:
                raise ValueError("derived page range must equal expected_pages")
        return self


class CorpusConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = "1.0"
    documents: tuple[DocumentSpec, ...]

    @model_validator(mode="after")
    def validate_locked_scope(self) -> CorpusConfig:
        document_ids = {document.document_id for document in self.documents}
        if document_ids != EXPECTED_DOCUMENT_IDS or len(self.documents) != 3:
            raise ValueError("corpus must contain exactly the locked document IDs")
        canonical_paths = [document.canonical_path for document in self.documents]
        if len(canonical_paths) != len(set(canonical_paths)):
            raise ValueError("canonical paths must be unique")
        return self

    def by_id(self, document_id: str) -> DocumentSpec:
        for document in self.documents:
            if document.document_id == document_id:
                return document
        raise KeyError(document_id)


def _resolve_inside_repo(repo_root: Path, relative_path: str) -> Path:
    root = repo_root.resolve()
    resolved = (root / relative_path).resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError(f"path escapes repository root: {relative_path}")
    return resolved


def _verify_pdf(path: Path, expected_pages: int, label: str) -> None:
    if not path.is_file():
        raise ValueError(f"{label} does not exist: {path}")
    try:
        with pymupdf.open(path) as document:  # type: ignore[no-untyped-call]
            actual_pages = document.page_count
    except (pymupdf.FileDataError, RuntimeError) as exc:
        raise ValueError(f"{label} is not a readable PDF: {path}") from exc
    if actual_pages != expected_pages:
        raise ValueError(
            f"{label} page count mismatch: expected {expected_pages}, got {actual_pages}"
        )


def load_corpus_config(
    config_path: Path,
    repo_root: Path,
    *,
    verify_files: bool = True,
) -> CorpusConfig:
    payload = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config = CorpusConfig.model_validate(payload)
    if not verify_files:
        return config

    for document in config.documents:
        canonical_path = _resolve_inside_repo(repo_root, document.canonical_path)
        _verify_pdf(canonical_path, document.expected_pages, "canonical PDF")
        # A raw source may be stored outside a lightweight working copy. Its
        # declared provenance is retained and availability is reported by the
        # inventory instead of silently dropping or inventing the source.
        _resolve_inside_repo(repo_root, document.raw_provenance.path)
        support = document.extraction_support
        if support is not None:
            support_path = _resolve_inside_repo(repo_root, support.path)
            _verify_pdf(support_path, support.expected_pages, "extraction support PDF")
    return config


def resolve_repo_path(repo_root: Path, relative_path: str) -> Path:
    """Resolve a trusted configuration path without allowing repository escape."""

    return _resolve_inside_repo(repo_root, relative_path)
