from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from edu_law_data.normalization import normalize_legal_node_text
from edu_law_data.schemas import (
    CleanDocument,
    DocumentPartType,
    ExtractionMethod,
    LegalNode,
    NodeType,
    ReviewStatus,
    SourceFragment,
    SourceProvenance,
)

_PAGE_MARKER_RE = re.compile(
    r"^<!-- PAGE: (?P<page>\d+); METHOD: (?P<method>[A-Z_]+)"
    r"(?:; SUPPORT_PAGE: (?P<support_page>\d+))? -->$"
)
_CHAPTER_RE = re.compile(r"^Chương\s+([IVXLCDM]+|\d+)\b", re.IGNORECASE)
_SECTION_RE = re.compile(r"^Mục\s+(\d+[A-Za-zĐđ]?)\b", re.IGNORECASE)
_ARTICLE_RE = re.compile(r"^Điều\s+(\d+[A-Za-zĐđ]?)\s*[.:]\s*", re.IGNORECASE)
_CLAUSE_RE = re.compile(r"^(\d+)\s*[.)]\s+", re.IGNORECASE)
_POINT_RE = re.compile(r"^([a-zđ])\s*[.)]\s+", re.IGNORECASE)
_TREE_SCOPE_RE = re.compile(r"^<!-- TREE_SCOPE: (ARTICLE|CLAUSE) -->$")


class PageSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    canonical_page: int = Field(ge=1)
    extraction_method: ExtractionMethod
    support_page: int | None = Field(default=None, ge=1)


@dataclass(frozen=True)
class _SourceLine:
    index: int
    page: int
    raw: str
    display: str


@dataclass
class _Draft:
    node_id: str
    node_type: NodeType
    label: str
    parent_node_id: str
    order: int
    hierarchy_path: tuple[str, ...]
    document_part_type: DocumentPartType | None = None
    lines: list[str] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)
    fragments: list[SourceFragment] = field(default_factory=list)

    def append(self, text: str, page: int, source_order: int) -> None:
        self.lines.append(text)
        self.fragments.append(
            SourceFragment(source_order=source_order, text=text, canonical_page=page)
        )
        if text.strip():
            self.pages.append(page)


def _display_text(raw: str) -> str:
    text = re.sub(r"^#{1,6}\s+", "", raw.strip())
    while len(text) >= 4 and (
        (text.startswith("**") and text.endswith("**"))
        or (text.startswith("__") and text.endswith("__"))
    ):
        text = text[2:-2].strip()
    return text


def _slug(value: str) -> str:
    value = value.casefold().replace("đ", "dd")
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_value).strip("_")
    if not slug:
        raise ValueError(f"cannot create stable ID segment from {value!r}")
    return slug


def _parse_front_matter(markdown: str) -> tuple[dict[str, Any], list[str]]:
    lines = markdown.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        raise ValueError("document Markdown requires YAML front matter")
    try:
        closing_index = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("unterminated YAML front matter") from exc
    payload = yaml.safe_load("\n".join(lines[1:closing_index]))
    if not isinstance(payload, dict):
        raise ValueError("YAML front matter must be an object")
    return payload, lines[closing_index + 1 :]


def _source_lines(body_lines: list[str], page_sources: dict[int, PageSource]) -> list[_SourceLine]:
    result: list[_SourceLine] = []
    seen_pages: list[int] = []
    current_page: int | None = None
    for index, raw in enumerate(body_lines):
        marker = _PAGE_MARKER_RE.fullmatch(raw.strip())
        if marker:
            current_page = int(marker.group("page"))
            seen_pages.append(current_page)
            expected = page_sources.get(current_page)
            if expected is None:
                raise ValueError(f"page {current_page} is absent from page source manifest")
            if marker.group("method") != expected.extraction_method.value:
                raise ValueError(f"page {current_page} extraction method mismatch")
            marker_support = marker.group("support_page")
            if (int(marker_support) if marker_support else None) != expected.support_page:
                raise ValueError(f"page {current_page} support mapping mismatch")
            continue
        if raw.strip().startswith("<!-- SOURCE_TEXT_SHA256:"):
            continue
        if current_page is None:
            if raw.strip():
                raise ValueError("content appears before the first page marker")
            continue
        result.append(
            _SourceLine(
                index=index,
                page=current_page,
                raw=raw.rstrip(),
                display=_display_text(raw),
            )
        )
    if seen_pages != sorted(page_sources):
        raise ValueError("page markers must cover the page source manifest exactly once")
    return result


def _find_attached_regulation_start(lines: list[_SourceLine]) -> int:
    for position, line in enumerate(lines):
        marker = line.display.strip("* ").lstrip("(").casefold()
        if marker.startswith("ban hành kèm theo quyết định"):
            for candidate in range(position - 1, max(-1, position - 12), -1):
                title = lines[candidate].display.casefold()
                if "quy chế" in title and not title.startswith("điều "):
                    page = lines[candidate].page
                    start = candidate
                    while start > 0 and lines[start - 1].page == page:
                        start -= 1
                    return start
            raise ValueError("attached-regulation title not found before attachment marker")
    raise ValueError("attached-regulation marker not found")


def _find_toc_start(lines: list[_SourceLine]) -> int:
    for position, line in enumerate(lines):
        if line.display.strip("* ").casefold() == "mục lục":
            return position
    return len(lines)


def _scope_annotation_hashes(lines: list[_SourceLine]) -> tuple[str, ...]:
    hashes: list[str] = []
    for position, line in enumerate(lines):
        marker = _TREE_SCOPE_RE.fullmatch(line.raw.strip())
        if marker is None:
            continue
        following = next(
            (candidate for candidate in lines[position + 1 :] if candidate.display),
            None,
        )
        if following is None or _TREE_SCOPE_RE.fullmatch(following.raw.strip()):
            raise ValueError("TREE_SCOPE annotation has no following legal content")
        payload = f"{line.page}\n{marker.group(1)}\n{following.display}"
        hashes.append(hashlib.sha256(payload.encode("utf-8")).hexdigest())
    return tuple(hashes)


def _is_administrative_footer_start(display: str, *, legal_terminator_seen: bool) -> bool:
    marker = display.strip().strip("*_").strip().casefold().rstrip(":")
    if marker == "nơi nhận":
        return True
    return legal_terminator_seen and marker in {
        "giám đốc",
        "kt. giám đốc",
        "phó giám đốc",
        "[chữ ký]",
        "(đã ký)",
    }


def _node_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _provenance(
    *,
    source_text: str,
    pages: list[int],
    page_sources: dict[int, PageSource],
    canonical_path: str,
    canonical_sha256: str,
    support_path: str | None,
    support_sha256: str | None,
) -> SourceProvenance:
    if not pages:
        raise ValueError("node has no source page")
    page_start, page_end = min(pages), max(pages)
    methods = {page_sources[page].extraction_method for page in set(pages)}
    if len(methods) != 1:
        raise ValueError(f"node spans multiple extraction methods on pages {page_start}-{page_end}")
    method = methods.pop()
    if method is ExtractionMethod.SUPPORT_TEXT:
        support_pages = [page_sources[page].support_page for page in set(pages)]
        if (
            support_path is None
            or support_sha256 is None
            or any(page is None for page in support_pages)
        ):
            raise ValueError("SUPPORT_TEXT node requires complete support provenance")
        mapped_pages = [page for page in support_pages if page is not None]
        return SourceProvenance(
            canonical_path=canonical_path,
            canonical_sha256=canonical_sha256,
            canonical_page_start=page_start,
            canonical_page_end=page_end,
            source_text_sha256=_node_hash(source_text),
            extraction_method=method,
            support_path=support_path,
            support_sha256=support_sha256,
            support_page_start=min(mapped_pages),
            support_page_end=max(mapped_pages),
        )
    return SourceProvenance(
        canonical_path=canonical_path,
        canonical_sha256=canonical_sha256,
        canonical_page_start=page_start,
        canonical_page_end=page_end,
        source_text_sha256=_node_hash(source_text),
        extraction_method=method,
    )


def parse_legal_markdown(
    markdown: str,
    *,
    page_sources: dict[int, PageSource],
    support_path: str | None = None,
    support_sha256: str | None = None,
) -> CleanDocument:
    """Parse one complete Markdown document into an unreviewed legal Tree candidate."""
    metadata, body = _parse_front_matter(markdown)
    required = (
        "document_id",
        "document_number",
        "title",
        "canonical_path",
        "canonical_sha256",
        "total_pages",
        "status",
    )
    missing = [key for key in required if key not in metadata]
    if missing:
        raise ValueError(f"missing front-matter fields: {', '.join(missing)}")
    if metadata["status"] != "complete":
        raise ValueError("only complete Markdown documents can become Tree candidates")
    total_pages = int(metadata["total_pages"])
    if sorted(page_sources) != list(range(1, total_pages + 1)):
        raise ValueError("page source manifest must cover every canonical page")

    lines = _source_lines(body, page_sources)
    actual_scope_hashes = _scope_annotation_hashes(lines)
    configured_scope_hashes = metadata.get("reviewed_tree_scope_annotations_sha256", [])
    if not isinstance(configured_scope_hashes, list) or any(
        not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None
        for value in configured_scope_hashes
    ):
        raise ValueError("reviewed TREE_SCOPE annotation hashes must be SHA-256 values")
    if actual_scope_hashes != tuple(configured_scope_hashes):
        raise ValueError("TREE_SCOPE annotations are not fully reviewed")
    attached_start = _find_attached_regulation_start(lines)
    toc_start = _find_toc_start(lines)
    if toc_start <= attached_start:
        raise ValueError("table of contents appears before attached regulation")
    lines = lines[:toc_start]

    document_id = str(metadata["document_id"])
    document_number = str(metadata["document_number"])
    title = str(metadata["title"])
    canonical_path = str(metadata["canonical_path"])
    canonical_sha256 = str(metadata["canonical_sha256"])
    root_id = f"node:{document_id}"
    root_path = (document_number,)
    drafts: list[_Draft] = []
    active: dict[NodeType, _Draft] = {}
    sibling_counts: dict[tuple[str, NodeType], int] = {}
    stable_id_counts: dict[str, int] = {}

    def create_part(part_type: DocumentPartType, page: int) -> _Draft:
        suffix = part_type.value.casefold()
        label = (
            "Quyết định ban hành"
            if part_type is DocumentPartType.DECISION_BODY
            else "Quy chế đính kèm"
        )
        draft = _Draft(
            node_id=f"{root_id}:{suffix}",
            node_type=NodeType.DOCUMENT_PART,
            document_part_type=part_type,
            label=label,
            parent_node_id=root_id,
            order=1 if part_type is DocumentPartType.DECISION_BODY else 2,
            hierarchy_path=(*root_path, label),
            pages=[page],
        )
        drafts.append(draft)
        active.clear()
        active[NodeType.DOCUMENT_PART] = draft
        return draft

    def create_structural(
        node_type: NodeType,
        identifier: str,
        label_prefix: str,
        parent: _Draft,
        line: _SourceLine,
        *,
        id_parent: _Draft | None = None,
    ) -> _Draft:
        id_base = id_parent.node_id if id_parent is not None else parent.node_id
        stable_id_base = f"{id_base}:{node_type.value.casefold()}_{_slug(identifier)}"
        occurrence = stable_id_counts.get(stable_id_base, 0) + 1
        stable_id_counts[stable_id_base] = occurrence
        node_id = stable_id_base if occurrence == 1 else f"{stable_id_base}:occurrence_{occurrence}"
        key = (parent.node_id, node_type)
        order = sibling_counts.get(key, 0) + 1
        sibling_counts[key] = order
        label = f"{label_prefix} {identifier}"
        draft = _Draft(
            node_id=node_id,
            node_type=node_type,
            label=label,
            parent_node_id=parent.node_id,
            order=order,
            hierarchy_path=(*parent.hierarchy_path, label),
        )
        draft.append(line.display, line.page, line.index)
        drafts.append(draft)
        active[node_type] = draft
        return draft

    first_content = next((line for line in lines if line.display), None)
    if first_content is None:
        raise ValueError("document contains no body text")
    create_part(DocumentPartType.DECISION_BODY, first_content.page)
    legal_terminator_seen = False
    skipping_administrative_footer = False
    content_scope_override: _Draft | None = None

    for position, line in enumerate(lines):
        if position == attached_start:
            create_part(DocumentPartType.ATTACHED_REGULATION, line.page)
            legal_terminator_seen = False
            skipping_administrative_footer = False
            content_scope_override = None

        if skipping_administrative_footer:
            continue

        part = active[NodeType.DOCUMENT_PART]
        display = line.display
        if not display:
            deepest = content_scope_override or next(
                (active[kind] for kind in reversed(tuple(NodeType)) if kind in active), part
            )
            deepest.append("", line.page, line.index)
            continue

        scope_match = _TREE_SCOPE_RE.fullmatch(line.raw.strip())
        if scope_match:
            scope_type = NodeType(scope_match.group(1))
            if scope_type not in active:
                raise ValueError(f"TREE_SCOPE {scope_type.value} has no active structural node")
            content_scope_override = active[scope_type]
            continue

        if NodeType.ARTICLE in active and _is_administrative_footer_start(
            display, legal_terminator_seen=legal_terminator_seen
        ):
            skipping_administrative_footer = True
            continue

        if (
            position != attached_start
            and raw_is_repeated_title(line.raw, display)
            and any(
                kind in active
                for kind in (
                    NodeType.CHAPTER,
                    NodeType.SECTION,
                    NodeType.ARTICLE,
                    NodeType.CLAUSE,
                    NodeType.POINT,
                )
            )
        ):
            continue

        chapter_match = _CHAPTER_RE.match(display)
        section_match = _SECTION_RE.match(display)
        article_match = _ARTICLE_RE.match(display)
        clause_match = _CLAUSE_RE.match(display)
        point_match = _POINT_RE.match(display)

        if any((chapter_match, section_match, article_match, clause_match, point_match)):
            content_scope_override = None

        if chapter_match:
            for kind in (NodeType.SECTION, NodeType.ARTICLE, NodeType.CLAUSE, NodeType.POINT):
                active.pop(kind, None)
            create_structural(NodeType.CHAPTER, chapter_match.group(1), "Chương", part, line)
        elif section_match:
            for kind in (NodeType.ARTICLE, NodeType.CLAUSE, NodeType.POINT):
                active.pop(kind, None)
            parent = active.get(NodeType.CHAPTER, part)
            create_structural(
                NodeType.SECTION,
                section_match.group(1),
                "Mục",
                parent,
                line,
            )
        elif article_match:
            for kind in (NodeType.CLAUSE, NodeType.POINT):
                active.pop(kind, None)
            parent = active.get(
                NodeType.SECTION,
                active.get(NodeType.CHAPTER, part),
            )
            create_structural(
                NodeType.ARTICLE,
                article_match.group(1),
                "Điều",
                parent,
                line,
                id_parent=part,
            )
        elif clause_match and NodeType.ARTICLE in active:
            active.pop(NodeType.POINT, None)
            article = active[NodeType.ARTICLE]
            create_structural(
                NodeType.CLAUSE,
                clause_match.group(1),
                "Khoản",
                article,
                line,
            )
        elif point_match and NodeType.ARTICLE in active:
            parent = active.get(NodeType.CLAUSE, active[NodeType.ARTICLE])
            create_structural(
                NodeType.POINT,
                point_match.group(1).casefold(),
                "Điểm",
                parent,
                line,
            )
        else:
            deepest = content_scope_override or next(
                (active[kind] for kind in reversed(tuple(NodeType)) if kind in active), part
            )
            deepest.append(line.raw, line.page, line.index)

        if "./." in display:
            legal_terminator_seen = True

    root_source = title
    root_page = page_sources[1]
    root = LegalNode(
        node_id=root_id,
        document_id=document_id,
        node_type=NodeType.DOCUMENT,
        label=document_number,
        order=0,
        hierarchy_path=root_path,
        source_text=root_source,
        normalized_text=normalize_legal_node_text(root_source),
        provenance=_provenance(
            source_text=root_source,
            pages=[root_page.canonical_page],
            page_sources=page_sources,
            canonical_path=canonical_path,
            canonical_sha256=canonical_sha256,
            support_path=support_path,
            support_sha256=support_sha256,
        ),
        review_status=ReviewStatus.UNREVIEWED,
    )
    nodes: list[LegalNode] = [root]
    for draft in drafts:
        source_text = "\n".join(draft.lines).strip()
        if not source_text:
            source_text = draft.label
        nodes.append(
            LegalNode(
                node_id=draft.node_id,
                document_id=document_id,
                node_type=draft.node_type,
                document_part_type=draft.document_part_type,
                label=draft.label,
                parent_node_id=draft.parent_node_id,
                order=draft.order,
                hierarchy_path=draft.hierarchy_path,
                source_text=source_text,
                normalized_text=normalize_legal_node_text(source_text),
                source_fragments=tuple(draft.fragments) if "\n".join(draft.lines).strip() else (),
                provenance=_provenance(
                    source_text=source_text,
                    pages=draft.pages,
                    page_sources=page_sources,
                    canonical_path=canonical_path,
                    canonical_sha256=canonical_sha256,
                    support_path=support_path,
                    support_sha256=support_sha256,
                ),
                review_status=ReviewStatus.UNREVIEWED,
            )
        )
    seen_node_ids: set[str] = set()
    duplicate_ids: set[str] = set()
    for node in nodes:
        if node.node_id in seen_node_ids:
            duplicate_ids.add(node.node_id)
        seen_node_ids.add(node.node_id)
    if duplicate_ids:
        raise ValueError("duplicate parsed node IDs: " + ", ".join(sorted(duplicate_ids)))
    return CleanDocument(
        document_id=document_id,
        document_number=document_number,
        title=title,
        canonical_path=canonical_path,
        canonical_sha256=canonical_sha256,
        total_pages=total_pages,
        nodes=tuple(nodes),
    )


def raw_is_repeated_title(raw: str, display: str) -> bool:
    """Identify a running Markdown page title, not an ontology-bearing heading."""
    return raw.lstrip().startswith("# ") and display.casefold() == "quy chế đào tạo đại học"


__all__ = ["PageSource", "parse_legal_markdown"]
