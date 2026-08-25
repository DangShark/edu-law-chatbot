import base64

import pymupdf
from edu_law_data.routing import PageKind, build_page_mapping, classify_page

ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_classifies_text_and_full_page_image_without_using_filename_heuristics() -> None:
    document = pymupdf.open()
    text_page = document.new_page(width=595, height=842)
    text_page.insert_textbox(
        pymupdf.Rect(72, 72, 520, 300),
        "Điều 1. Phạm vi điều chỉnh " * 12,
        fontsize=12,
    )
    image_page = document.new_page(width=595, height=842)
    image_page.insert_image(image_page.rect, stream=ONE_PIXEL_PNG)

    assert classify_page(document[0]).kind is PageKind.TEXT
    assert classify_page(document[1]).kind is PageKind.SCAN


def test_classifies_mixed_and_failed_pages_with_an_explicit_reason() -> None:
    document = pymupdf.open()
    mixed_page = document.new_page(width=595, height=842)
    mixed_page.insert_image(mixed_page.rect, stream=ONE_PIXEL_PNG)
    mixed_page.insert_textbox(
        pymupdf.Rect(72, 72, 520, 300),
        "Nội dung có cả ảnh và lớp chữ " * 12,
        fontsize=12,
    )
    document.new_page(width=595, height=842)

    mixed = classify_page(document[0])
    failed = classify_page(document[1])

    assert mixed.kind is PageKind.MIXED
    assert mixed.reason
    assert failed.kind is PageKind.FAILED
    assert failed.reason


def test_support_page_mapping_is_explicit_and_one_based() -> None:
    mapping = build_page_mapping(canonical_pages=53, support_pages=52, offset=1)

    assert mapping[2] == 1
    assert mapping[27] == 26
    assert mapping[53] == 52
    assert 1 not in mapping
