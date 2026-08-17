from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Literal

import pymupdf
from pydantic import BaseModel, ConfigDict, Field

from edu_law_data.corpus import DocumentSpec, load_corpus_config, resolve_repo_path
from edu_law_data.inventory import CorpusInventory, build_inventory
from edu_law_data.markdown import (
    ExtractionMethod,
    MarkdownPage,
    build_document_markdown,
    normalize_extracted_text,
    text_sha256,
    to_legal_markdown,
)
from edu_law_data.routing import PageClassification, build_page_mapping, classify_page
from edu_law_data.vlm import clean_vlm_markdown

DocumentStatus = Literal["complete", "partial"]


class VlmQueueItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    document_number: str
    canonical_page: int = Field(ge=1)
    canonical_path: str
    image_path: str


class PageRouteRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    canonical_page: int = Field(ge=1)
    classification: PageClassification
    extraction_method: str
    support_page: int | None = None
    source_text_sha256: str | None = None
    raw_text_path: str | None = None
    page_markdown_path: str
    image_path: str | None = None


class DocumentBuildReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    document_number: str
    status: DocumentStatus
    total_pages: int = Field(ge=1)
    method_counts: dict[str, int]
    pending_vlm_pages: tuple[int, ...]
    review_required_pages: tuple[int, ...]
    markdown_path: str


class PipelineReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = "1.0"
    corpus_config_path: str
    inventory_path: str
    route_manifest_path: str
    documents: tuple[DocumentBuildReport, ...]
    vlm_queue: tuple[VlmQueueItem, ...]

    def by_document_id(self, document_id: str) -> DocumentBuildReport:
        for document in self.documents:
            if document.document_id == document_id:
                return document
        raise KeyError(document_id)


def _write_json(path: Path, model: BaseModel | list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(model, BaseModel):
        payload: object = model.model_dump(mode="json")
    else:
        payload = model
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _relative_to_output(path: Path, output_dir: Path) -> str:
    return path.relative_to(output_dir).as_posix()


def _printed_page_number(
    document: DocumentSpec,
    *,
    canonical_page: int,
    support_page: int | None,
) -> int | None:
    if not document.strip_page_numbers:
        return None
    if support_page is not None:
        return support_page
    if document.raw_provenance.page_start is not None:
        return document.raw_provenance.page_start + canonical_page - 1
    return canonical_page


def _validate_support(document: DocumentSpec, support_pdf: pymupdf.Document) -> dict[int, int]:
    support = document.extraction_support
    if support is None:
        return {}
    mapping = build_page_mapping(
        canonical_pages=document.expected_pages,
        support_pages=support.expected_pages,
        offset=support.canonical_page_offset,
    )
    for anchor in support.validation_anchors:
        if mapping.get(anchor.canonical_page) != anchor.support_page:
            raise ValueError(
                f"invalid configured page mapping anchor for {document.document_id}: "
                f"canonical {anchor.canonical_page}, support {anchor.support_page}"
            )
        text = normalize_extracted_text(
            support_pdf[anchor.support_page - 1].get_text("text")  # type: ignore[no-untyped-call]
        )
        if anchor.contains not in text:
            raise ValueError(
                f"support validation anchor not found for {document.document_id} "
                f"support page {anchor.support_page}: {anchor.contains!r}"
            )
    return mapping


def _render_page(page: pymupdf.Page, target: Path, dpi: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    pixmap = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    pixmap.save(target)  # type: ignore[no-untyped-call]


def _page_fragment(page: MarkdownPage) -> str:
    marker = f"<!-- PAGE: {page.canonical_page}; METHOD: {page.extraction_method}"
    if page.support_page is not None:
        marker += f"; SUPPORT_PAGE: {page.support_page}"
    marker += " -->"
    lines = [marker]
    if page.source_text_sha256 is not None:
        lines.append(f"<!-- SOURCE_TEXT_SHA256: {page.source_text_sha256} -->")
    if page.markdown is None:
        lines.append("> **[PENDING_VLM]** Trang này chưa được trích xuất; không dùng để lập index.")
    else:
        lines.append(page.markdown.strip())
    return "\n".join(lines).rstrip() + "\n"


def _extract_document(
    *,
    document: DocumentSpec,
    canonical_sha256: str,
    repo_root: Path,
    output_dir: Path,
    render_vlm_images: bool,
    render_dpi: int,
) -> tuple[DocumentBuildReport, list[PageRouteRecord], list[VlmQueueItem]]:
    canonical_path = resolve_repo_path(repo_root, document.canonical_path)
    support_spec = document.extraction_support
    support_path = (
        resolve_repo_path(repo_root, support_spec.path) if support_spec is not None else None
    )
    support_pdf = (
        pymupdf.open(support_path)  # type: ignore[no-untyped-call]
        if support_path is not None
        else None
    )
    canonical_pdf = pymupdf.open(canonical_path)  # type: ignore[no-untyped-call]

    try:
        support_mapping = _validate_support(document, support_pdf) if support_pdf else {}
        markdown_pages: list[MarkdownPage] = []
        route_records: list[PageRouteRecord] = []
        vlm_queue: list[VlmQueueItem] = []
        review_required_pages: list[int] = []

        for canonical_page in range(1, canonical_pdf.page_count + 1):
            page = canonical_pdf[canonical_page - 1]
            classification = classify_page(page)
            support_page = support_mapping.get(canonical_page)
            vlm_result_path = (
                output_dir / "vlm_results" / document.document_id / f"page_{canonical_page:03d}.md"
            )
            raw_text: str | None = None
            raw_text_path: Path | None = None
            image_path: Path | None = None
            method: ExtractionMethod

            if vlm_result_path.is_file():
                raw_text = clean_vlm_markdown(vlm_result_path.read_text(encoding="utf-8"))
                if not raw_text:
                    raise ValueError(f"empty VLM result: {vlm_result_path}")
                if "[KHÔNG ĐỌC ĐƯỢC]" in raw_text:
                    method = "FAILED"
                    review_required_pages.append(canonical_page)
                    image_path = (
                        output_dir
                        / "rendered"
                        / document.document_id
                        / f"page_{canonical_page:03d}.png"
                    )
                    vlm_queue.append(
                        VlmQueueItem(
                            document_id=document.document_id,
                            document_number=document.document_number,
                            canonical_page=canonical_page,
                            canonical_path=document.canonical_path,
                            image_path=_relative_to_output(image_path, output_dir),
                        )
                    )
                else:
                    method = "QWEN_VL"
                markdown_text = raw_text
            elif support_page is not None and support_pdf is not None:
                raw_text = support_pdf[support_page - 1].get_text(  # type: ignore[no-untyped-call]
                    "text"
                )
                method = "SUPPORT_TEXT"
                normalized = normalize_extracted_text(
                    raw_text,
                    printed_page_number=_printed_page_number(
                        document,
                        canonical_page=canonical_page,
                        support_page=support_page,
                    ),
                    repeated_header_patterns=document.repeated_header_patterns,
                )
                if not normalized:
                    raise ValueError(
                        f"support extraction returned empty text for {document.document_id} "
                        f"support page {support_page}"
                    )
                markdown_text = to_legal_markdown(normalized)
            elif classification.kind.value == "TEXT":
                raw_text = page.get_text("text")  # type: ignore[no-untyped-call]
                method = "PDF_TEXT"
                normalized = normalize_extracted_text(
                    raw_text,
                    printed_page_number=_printed_page_number(
                        document,
                        canonical_page=canonical_page,
                        support_page=None,
                    ),
                    repeated_header_patterns=document.repeated_header_patterns,
                )
                if not normalized:
                    raise ValueError(
                        f"text extraction returned empty text for {document.document_id} "
                        f"canonical page {canonical_page}"
                    )
                markdown_text = to_legal_markdown(normalized)
            else:
                method = "PENDING_VLM"
                markdown_text = None
                image_path = (
                    output_dir
                    / "rendered"
                    / document.document_id
                    / f"page_{canonical_page:03d}.png"
                )
                if render_vlm_images:
                    _render_page(page, image_path, render_dpi)
                vlm_queue.append(
                    VlmQueueItem(
                        document_id=document.document_id,
                        document_number=document.document_number,
                        canonical_page=canonical_page,
                        canonical_path=document.canonical_path,
                        image_path=_relative_to_output(image_path, output_dir),
                    )
                )

            source_hash = text_sha256(raw_text) if raw_text is not None else None
            if raw_text is not None:
                raw_text_path = (
                    output_dir
                    / "raw_text"
                    / document.document_id
                    / f"page_{canonical_page:03d}.txt"
                )
                raw_text_path.parent.mkdir(parents=True, exist_ok=True)
                raw_text_path.write_text(raw_text, encoding="utf-8")

            markdown_page = MarkdownPage(
                canonical_page=canonical_page,
                extraction_method=method,
                markdown=markdown_text,
                source_text_sha256=source_hash,
                support_page=support_page if method == "SUPPORT_TEXT" else None,
            )
            markdown_pages.append(markdown_page)
            page_path = (
                output_dir / "pages" / document.document_id / f"page_{canonical_page:03d}.md"
            )
            page_path.parent.mkdir(parents=True, exist_ok=True)
            page_path.write_text(_page_fragment(markdown_page), encoding="utf-8")
            route_records.append(
                PageRouteRecord(
                    document_id=document.document_id,
                    canonical_page=canonical_page,
                    classification=classification,
                    extraction_method=method,
                    support_page=support_page if method == "SUPPORT_TEXT" else None,
                    source_text_sha256=source_hash,
                    raw_text_path=(
                        _relative_to_output(raw_text_path, output_dir)
                        if raw_text_path is not None
                        else None
                    ),
                    page_markdown_path=_relative_to_output(page_path, output_dir),
                    image_path=(
                        _relative_to_output(image_path, output_dir)
                        if image_path is not None
                        else None
                    ),
                )
            )

        combined_markdown = build_document_markdown(
            document_id=document.document_id,
            document_number=document.document_number,
            title=document.title,
            canonical_path=document.canonical_path,
            canonical_sha256=canonical_sha256,
            total_pages=document.expected_pages,
            pages=markdown_pages,
        )
        document_path = output_dir / "documents" / f"{document.document_id}.md"
        document_path.parent.mkdir(parents=True, exist_ok=True)
        document_path.write_text(combined_markdown, encoding="utf-8")

        pending_pages = tuple(
            page.canonical_page
            for page in markdown_pages
            if page.extraction_method == "PENDING_VLM"
        )
        method_counts: dict[str, int] = {
            method_name: count
            for method_name, count in Counter(
                page.extraction_method for page in markdown_pages
            ).items()
        }
        return (
            DocumentBuildReport(
                document_id=document.document_id,
                document_number=document.document_number,
                status="partial" if pending_pages or review_required_pages else "complete",
                total_pages=document.expected_pages,
                method_counts=method_counts,
                pending_vlm_pages=pending_pages,
                review_required_pages=tuple(review_required_pages),
                markdown_path=_relative_to_output(document_path, output_dir),
            ),
            route_records,
            vlm_queue,
        )
    finally:
        canonical_pdf.close()  # type: ignore[no-untyped-call]
        if support_pdf is not None:
            support_pdf.close()  # type: ignore[no-untyped-call]


def _canonical_hash(inventory: CorpusInventory, document_id: str) -> str:
    matches = [
        entry
        for entry in inventory.by_document_id(document_id)
        if entry.role == "IN_SCOPE_CANONICAL"
    ]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one canonical inventory entry for {document_id}")
    return matches[0].sha256


def prepare_markdown(
    *,
    repo_root: Path,
    config_path: Path,
    output_dir: Path,
    render_vlm_images: bool = True,
    render_dpi: int = 300,
) -> PipelineReport:
    if render_dpi < 150 or render_dpi > 400:
        raise ValueError("render_dpi must be between 150 and 400")
    output_dir.mkdir(parents=True, exist_ok=True)
    config = load_corpus_config(config_path, repo_root)
    inventory = build_inventory(config, repo_root)

    inventory_path = output_dir / "manifests/main-data-inventory.json"
    _write_json(inventory_path, inventory)

    document_reports: list[DocumentBuildReport] = []
    route_records: list[PageRouteRecord] = []
    vlm_queue: list[VlmQueueItem] = []
    for document in config.documents:
        document_report, document_routes, document_queue = _extract_document(
            document=document,
            canonical_sha256=_canonical_hash(inventory, document.document_id),
            repo_root=repo_root,
            output_dir=output_dir,
            render_vlm_images=render_vlm_images,
            render_dpi=render_dpi,
        )
        document_reports.append(document_report)
        route_records.extend(document_routes)
        vlm_queue.extend(document_queue)

    route_path = output_dir / "manifests/extraction-routes.json"
    _write_json(route_path, [record.model_dump(mode="json") for record in route_records])
    queue_path = output_dir / "manifests/vlm-queue.json"
    _write_json(queue_path, [item.model_dump(mode="json") for item in vlm_queue])

    try:
        config_display = config_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        config_display = str(config_path.resolve())
    report = PipelineReport(
        corpus_config_path=config_display,
        inventory_path=_relative_to_output(inventory_path, output_dir),
        route_manifest_path=_relative_to_output(route_path, output_dir),
        documents=tuple(document_reports),
        vlm_queue=tuple(vlm_queue),
    )
    _write_json(output_dir / "reports/prepare-markdown.json", report)
    return report
