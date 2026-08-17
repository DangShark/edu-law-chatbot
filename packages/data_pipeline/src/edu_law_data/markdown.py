from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExtractionMethod = Literal["PDF_TEXT", "SUPPORT_TEXT", "QWEN_VL", "PENDING_VLM", "FAILED"]


class MarkdownPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    canonical_page: int = Field(ge=1)
    extraction_method: ExtractionMethod
    markdown: str | None
    source_text_sha256: str | None
    support_page: int | None = Field(default=None, ge=1)


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_extracted_text(
    text: str,
    *,
    printed_page_number: int | None = None,
    repeated_header_patterns: Iterable[str] = (),
) -> str:
    normalized = unicodedata.normalize("NFC", text).replace("\u00a0", " ")
    header_regexes = tuple(re.compile(pattern) for pattern in repeated_header_patterns)
    output: list[str] = []
    previous_blank = False

    for raw_line in normalized.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if printed_page_number is not None and line == str(printed_page_number):
            continue
        if any(pattern.fullmatch(line) for pattern in header_regexes):
            continue
        if not line:
            if output and not previous_blank:
                output.append("")
            previous_blank = True
            continue
        output.append(line)
        previous_blank = False

    while output and not output[-1]:
        output.pop()
    return "\n".join(output)


_TITLE_RE = re.compile(r"^(?:QUY CHẾ|QUYẾT ĐỊNH)(?:\s|$)", re.IGNORECASE)
_CHAPTER_RE = re.compile(r"^Chương\s+(?:[IVXLCDM]+|\d+)\b", re.IGNORECASE)
_SECTION_RE = re.compile(r"^Mục\s+\d+\b", re.IGNORECASE)
_ARTICLE_RE = re.compile(r"^Điều\s+\d+[a-zA-ZĐđ]?\s*[.:]\s*", re.IGNORECASE)


def _is_uppercase_heading(line: str) -> bool:
    letters = [character for character in line if character.isalpha()]
    return (
        bool(letters)
        and all(not character.islower() for character in letters)
        and len(line) <= 180
    )


def to_legal_markdown(text: str) -> str:
    lines: list[str] = []
    previous_was_chapter = False
    for line in text.splitlines():
        if not line:
            lines.append("")
            previous_was_chapter = False
        elif _CHAPTER_RE.match(line):
            lines.append(f"## {line}")
            previous_was_chapter = True
        elif _SECTION_RE.match(line):
            lines.append(f"### {line}")
            previous_was_chapter = False
        elif _ARTICLE_RE.match(line):
            lines.append(f"#### {line}")
            previous_was_chapter = False
        elif _TITLE_RE.match(line) and _is_uppercase_heading(line):
            lines.append(f"# {line}")
            previous_was_chapter = False
        elif previous_was_chapter and _is_uppercase_heading(line):
            lines.append(f"**{line}**")
            previous_was_chapter = False
        else:
            lines.append(line)
            previous_was_chapter = False
    return "\n".join(lines).strip()


def _yaml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def build_document_markdown(
    *,
    document_id: str,
    document_number: str,
    title: str,
    canonical_path: str,
    canonical_sha256: str,
    total_pages: int,
    pages: Iterable[MarkdownPage],
) -> str:
    ordered_pages = sorted(pages, key=lambda page: page.canonical_page)
    expected_pages = list(range(1, total_pages + 1))
    actual_pages = [page.canonical_page for page in ordered_pages]
    if actual_pages != expected_pages:
        raise ValueError("Markdown pages must cover each canonical page exactly once")

    pending_pages = [
        page.canonical_page
        for page in ordered_pages
        if page.extraction_method == "PENDING_VLM" or page.markdown is None
    ]
    review_required_pages = [
        page.canonical_page for page in ordered_pages if page.extraction_method == "FAILED"
    ]
    status = "partial" if pending_pages or review_required_pages else "complete"
    front_matter = [
        "---",
        'schema_version: "1.0"',
        f"document_id: {_yaml_string(document_id)}",
        f"document_number: {_yaml_string(document_number)}",
        f"title: {_yaml_string(title)}",
        f"canonical_path: {_yaml_string(canonical_path)}",
        f"canonical_sha256: {_yaml_string(canonical_sha256)}",
        f"total_pages: {total_pages}",
        f"status: {status}",
        f"pending_vlm_pages: [{', '.join(str(page) for page in pending_pages)}]",
        "review_required_pages: "
        f"[{', '.join(str(page) for page in review_required_pages)}]",
        "---",
        "",
    ]

    body: list[str] = []
    for page in ordered_pages:
        metadata = f"<!-- PAGE: {page.canonical_page}; METHOD: {page.extraction_method}"
        if page.support_page is not None:
            metadata += f"; SUPPORT_PAGE: {page.support_page}"
        metadata += " -->"
        body.append(metadata)
        if page.source_text_sha256 is not None:
            body.append(f"<!-- SOURCE_TEXT_SHA256: {page.source_text_sha256} -->")
        if page.markdown is None:
            body.append(
                "> **[PENDING_VLM]** Trang này chưa được trích xuất; "
                "không dùng để lập index."
            )
        else:
            body.append(page.markdown.strip())
        body.append("")

    return "\n".join(front_matter + body).rstrip() + "\n"
