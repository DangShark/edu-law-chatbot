from __future__ import annotations

from enum import StrEnum

import pymupdf
from pydantic import BaseModel, ConfigDict, Field


class PageKind(StrEnum):
    TEXT = "TEXT"
    SCAN = "SCAN"
    MIXED = "MIXED"
    FAILED = "FAILED"


class PageClassification(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: PageKind
    text_characters: int = Field(ge=0)
    dominant_image_ratio: float = Field(ge=0, le=1)
    reason: str


def _dominant_image_ratio(page: pymupdf.Page) -> float:
    page_area = max(page.rect.width * page.rect.height, 1.0)
    ratios: list[float] = []
    for image in page.get_image_info():
        bbox = pymupdf.Rect(image["bbox"])  # type: ignore[no-untyped-call]
        clipped = bbox & page.rect
        ratios.append(max(clipped.width * clipped.height, 0.0) / page_area)
    return min(max(ratios, default=0.0), 1.0)


def classify_page(
    page: pymupdf.Page,
    *,
    minimum_text_characters: int = 100,
    dominant_image_threshold: float = 0.65,
) -> PageClassification:
    text = page.get_text("text")  # type: ignore[no-untyped-call]
    text_characters = len("".join(text.split()))
    image_ratio = _dominant_image_ratio(page)

    if image_ratio >= dominant_image_threshold and text_characters < minimum_text_characters:
        return PageClassification(
            kind=PageKind.SCAN,
            text_characters=text_characters,
            dominant_image_ratio=image_ratio,
            reason="dominant page image with insufficient text layer",
        )
    if image_ratio >= dominant_image_threshold and text_characters >= minimum_text_characters:
        return PageClassification(
            kind=PageKind.MIXED,
            text_characters=text_characters,
            dominant_image_ratio=image_ratio,
            reason="dominant page image and substantial text layer",
        )
    if text_characters >= minimum_text_characters:
        return PageClassification(
            kind=PageKind.TEXT,
            text_characters=text_characters,
            dominant_image_ratio=image_ratio,
            reason="substantial extractable text layer",
        )
    return PageClassification(
        kind=PageKind.FAILED,
        text_characters=text_characters,
        dominant_image_ratio=image_ratio,
        reason="insufficient text and no dominant page image",
    )


def build_page_mapping(*, canonical_pages: int, support_pages: int, offset: int) -> dict[int, int]:
    if canonical_pages < 1 or support_pages < 1:
        raise ValueError("page counts must be positive")
    if offset < 0:
        raise ValueError("page offset must be non-negative")
    if support_pages + offset > canonical_pages:
        raise ValueError("support page mapping exceeds canonical document")
    return {support_page + offset: support_page for support_page in range(1, support_pages + 1)}
