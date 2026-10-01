from __future__ import annotations

from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

SCHEMA_VERSION: Literal["1.0"] = "1.0"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
CANONICAL_PATH_PREFIX = "data/main_data/canonical/"
SUPPORT_PATH_PREFIX = "data/main_data/extraction_support/"

LOCKED_CANONICAL_PATHS = {
    "vnu_qd_3079_2010": (
        "data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf"
    ),
    "vnu_qd_5115_2014": ("data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf"),
    "vnu_qd_3626_2022": ("data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf"),
}


class NodeType(StrEnum):
    DOCUMENT = "DOCUMENT"
    DOCUMENT_PART = "DOCUMENT_PART"
    CHAPTER = "CHAPTER"
    SECTION = "SECTION"
    ARTICLE = "ARTICLE"
    CLAUSE = "CLAUSE"
    POINT = "POINT"


class DocumentPartType(StrEnum):
    DECISION_BODY = "DECISION_BODY"
    ATTACHED_REGULATION = "ATTACHED_REGULATION"


class ExtractionMethod(StrEnum):
    PDF_TEXT = "PDF_TEXT"
    QWEN_VL = "QWEN_VL"
    SUPPORT_TEXT = "SUPPORT_TEXT"


class ReviewStatus(StrEnum):
    UNREVIEWED = "UNREVIEWED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    REVIEWED = "REVIEWED"


class SchemaModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
    )


class SourceProvenance(SchemaModel):
    canonical_path: str
    canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    canonical_page_start: int = Field(ge=1)
    canonical_page_end: int = Field(ge=1)
    source_text_sha256: str = Field(pattern=SHA256_PATTERN)
    extraction_method: ExtractionMethod
    support_path: str | None = None
    support_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    support_page_start: int | None = Field(default=None, ge=1)
    support_page_end: int | None = Field(default=None, ge=1)

    @field_validator("canonical_path")
    @classmethod
    def validate_canonical_path(cls, value: str) -> str:
        if not value.startswith(CANONICAL_PATH_PREFIX) or ".." in value.split("/"):
            raise ValueError(f"canonicalPath must be inside {CANONICAL_PATH_PREFIX}")
        return value

    @field_validator("support_path")
    @classmethod
    def validate_support_path(cls, value: str | None) -> str | None:
        if value is not None and (
            not value.startswith(SUPPORT_PATH_PREFIX) or ".." in value.split("/")
        ):
            raise ValueError(f"supportPath must be inside {SUPPORT_PATH_PREFIX}")
        return value

    @model_validator(mode="after")
    def validate_ranges_and_support_mapping(self) -> Self:
        if self.canonical_page_start > self.canonical_page_end:
            raise ValueError("canonicalPageStart must not exceed canonicalPageEnd")

        support_fields = (
            self.support_path,
            self.support_sha256,
            self.support_page_start,
            self.support_page_end,
        )
        if any(value is not None for value in support_fields) and not all(
            value is not None for value in support_fields
        ):
            raise ValueError("support provenance fields must be provided together")

        has_support = all(value is not None for value in support_fields)
        if self.extraction_method is ExtractionMethod.SUPPORT_TEXT and not has_support:
            raise ValueError("SUPPORT_TEXT requires complete support provenance")
        if self.extraction_method is not ExtractionMethod.SUPPORT_TEXT and has_support:
            raise ValueError("support provenance is only valid for SUPPORT_TEXT")

        if self.support_page_start is not None and self.support_page_end is not None:
            if self.support_page_start > self.support_page_end:
                raise ValueError("supportPageStart must not exceed supportPageEnd")
            canonical_span = self.canonical_page_end - self.canonical_page_start
            support_span = self.support_page_end - self.support_page_start
            if canonical_span != support_span:
                raise ValueError("support and canonical page ranges must have equal length")
        return self


class SourceFragment(SchemaModel):
    source_order: int = Field(ge=0)
    text: str
    canonical_page: int = Field(ge=1)


class LegalNode(SchemaModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    node_id: str = Field(pattern=r"^node:[a-z0-9_]+(?::[a-z0-9_]+)*$")
    document_id: str = Field(pattern=r"^[a-z0-9_]+$")
    node_type: NodeType
    document_part_type: DocumentPartType | None = None
    label: str = Field(min_length=1)
    parent_node_id: str | None = Field(
        default=None,
        pattern=r"^node:[a-z0-9_]+(?::[a-z0-9_]+)*$",
    )
    order: int = Field(ge=0)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    source_text: str = Field(min_length=1)
    normalized_text: str = Field(min_length=1)
    provenance: SourceProvenance
    review_status: ReviewStatus
    source_fragments: tuple[SourceFragment, ...] = ()

    @field_validator("label", "source_text", "normalized_text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text fields must not be blank")
        return value

    @field_validator("hierarchy_path")
    @classmethod
    def reject_blank_hierarchy_segments(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not segment.strip() for segment in value):
            raise ValueError("hierarchyPath segments must not be blank")
        return value

    @model_validator(mode="after")
    def validate_identity_and_hierarchy_contract(self) -> Self:
        if self.source_fragments:
            orders = [fragment.source_order for fragment in self.source_fragments]
            if orders != sorted(set(orders)):
                raise ValueError("source fragments require unique sorted sourceOrder")
            if "\n".join(f.text for f in self.source_fragments).strip() != self.source_text:
                raise ValueError("source fragments must reproduce sourceText")
        if self.document_id not in LOCKED_CANONICAL_PATHS:
            raise ValueError("documentId is outside the locked corpus")

        root_node_id = f"node:{self.document_id}"
        if self.node_type is NodeType.DOCUMENT:
            if self.node_id != root_node_id:
                raise ValueError("DOCUMENT nodeId must equal the document root ID")
            if self.parent_node_id is not None:
                raise ValueError("DOCUMENT must not have parentNodeId")
            if self.order != 0:
                raise ValueError("DOCUMENT order must be zero")
        else:
            if not self.node_id.startswith(f"{root_node_id}:"):
                raise ValueError("nodeId must belong to documentId")
            if self.parent_node_id is None:
                raise ValueError("non-DOCUMENT node requires parentNodeId")
            if self.parent_node_id != root_node_id and not self.parent_node_id.startswith(
                f"{root_node_id}:"
            ):
                raise ValueError("parentNodeId must belong to documentId")

        if self.node_type is NodeType.DOCUMENT_PART:
            if self.document_part_type is None:
                raise ValueError("DOCUMENT_PART requires documentPartType")
        elif self.document_part_type is not None:
            raise ValueError("documentPartType is only valid for DOCUMENT_PART")

        if self.hierarchy_path[-1] != self.label:
            raise ValueError("last hierarchyPath segment must equal label")

        expected_path = LOCKED_CANONICAL_PATHS[self.document_id]
        if self.provenance.canonical_path != expected_path:
            raise ValueError("canonicalPath does not match the locked document")

        if self.provenance.extraction_method is ExtractionMethod.SUPPORT_TEXT:
            if self.document_id != "vnu_qd_3626_2022":
                raise ValueError("SUPPORT_TEXT is only valid for vnu_qd_3626_2022")
            support_page_start = self.provenance.support_page_start
            support_page_end = self.provenance.support_page_end
            if support_page_start is None or support_page_end is None:
                raise ValueError("SUPPORT_TEXT requires mapped support pages")
            if (
                self.provenance.canonical_page_start != support_page_start + 1
                or self.provenance.canonical_page_end != support_page_end + 1
            ):
                raise ValueError("3626 support pages must map to canonical page plus one")
        return self


class CleanDocument(SchemaModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    document_id: str = Field(pattern=r"^[a-z0-9_]+$")
    document_number: str = Field(min_length=1)
    title: str = Field(min_length=1)
    canonical_path: str
    canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    total_pages: int = Field(ge=1)
    nodes: tuple[LegalNode, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_locked_document_contract(self) -> Self:
        expected_path = LOCKED_CANONICAL_PATHS.get(self.document_id)
        if expected_path is None:
            raise ValueError("documentId is outside the locked corpus")
        if self.canonical_path != expected_path:
            raise ValueError("canonicalPath does not match the locked document")

        node_ids = [node.node_id for node in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("clean document contains duplicate nodeId")

        roots = [node for node in self.nodes if node.node_type is NodeType.DOCUMENT]
        if len(roots) != 1:
            raise ValueError("clean document must contain exactly one DOCUMENT root")

        for node in self.nodes:
            if node.document_id != self.document_id:
                raise ValueError("all nodes must belong to the clean document")
            if node.provenance.canonical_path != self.canonical_path:
                raise ValueError("node canonicalPath must match the clean document")
            if node.provenance.canonical_sha256 != self.canonical_sha256:
                raise ValueError("node canonicalSha256 must match the clean document")
            if node.provenance.canonical_page_end > self.total_pages:
                raise ValueError("node canonical page exceeds totalPages")
        return self


__all__ = [
    "CleanDocument",
    "DocumentPartType",
    "ExtractionMethod",
    "LegalNode",
    "NodeType",
    "ReviewStatus",
    "SourceProvenance",
]
