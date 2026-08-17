import unicodedata

from edu_law_data.markdown import (
    MarkdownPage,
    build_document_markdown,
    normalize_extracted_text,
    to_legal_markdown,
)


def test_normalization_is_conservative_idempotent_and_removes_only_configured_noise() -> None:
    decomposed = unicodedata.normalize("NFD", "QUỐC GIA")
    source = (
        "Phần I. HỆ THỐNG VĂN BẢN QUY PHẠM Ở ĐẠI HỌC QUỐC GIA HÀ NỘI\n"
        "49\n"
        f"{decomposed}\u00a0HÀ NỘI  \n\n\nĐiều 1. Phạm vi điều chỉnh\n"
    )

    normalized = normalize_extracted_text(
        source,
        printed_page_number=49,
        repeated_header_patterns=(
            r"^Phần I\. HỆ THỐNG VĂN BẢN QUY PHẠM Ở ĐẠI HỌC QUỐC GIA HÀ NỘI$",
        ),
    )

    assert normalized == "QUỐC GIA HÀ NỘI\n\nĐiều 1. Phạm vi điều chỉnh"
    assert normalize_extracted_text(normalized) == normalized


def test_legal_headings_are_added_without_rewriting_legal_words() -> None:
    text = "QUY CHẾ ĐÀO TẠO ĐẠI HỌC\nChương I\nNHỮNG QUY ĐỊNH CHUNG\nĐiều 1. Phạm vi"

    markdown = to_legal_markdown(text)

    assert "# QUY CHẾ ĐÀO TẠO ĐẠI HỌC" in markdown
    assert "## Chương I" in markdown
    assert "**NHỮNG QUY ĐỊNH CHUNG**" in markdown
    assert "#### Điều 1. Phạm vi" in markdown


def test_cross_reference_at_start_of_line_is_not_an_article_heading() -> None:
    text = "Điều 41 của Quy chế này được áp dụng.\nĐiều 42. Cách tính điểm"

    markdown = to_legal_markdown(text)

    assert markdown.splitlines() == [
        "Điều 41 của Quy chế này được áp dụng.",
        "#### Điều 42. Cách tính điểm",
    ]


def test_document_markdown_never_hides_pending_vlm_pages() -> None:
    markdown = build_document_markdown(
        document_id="vnu_qd_test",
        document_number="1/QĐ-TEST",
        title="Quy chế kiểm thử",
        canonical_path="data/main_data/canonical/test.pdf",
        canonical_sha256="a" * 64,
        total_pages=2,
        pages=[
            MarkdownPage(
                canonical_page=1,
                extraction_method="PDF_TEXT",
                markdown="### Điều 1. Nội dung",
                source_text_sha256="b" * 64,
            ),
            MarkdownPage(
                canonical_page=2,
                extraction_method="PENDING_VLM",
                markdown=None,
                source_text_sha256=None,
            ),
        ],
    )

    assert "status: partial" in markdown
    assert "pending_vlm_pages: [2]" in markdown
    assert "review_required_pages: []" in markdown
    assert "<!-- PAGE: 2; METHOD: PENDING_VLM -->" in markdown
    assert "[PENDING_VLM]" in markdown


def test_failed_vlm_page_is_explicitly_marked_for_review() -> None:
    markdown = build_document_markdown(
        document_id="vnu_qd_test",
        document_number="1/QĐ-TEST",
        title="Quy chế kiểm thử",
        canonical_path="data/main_data/canonical/test.pdf",
        canonical_sha256="a" * 64,
        total_pages=1,
        pages=[
            MarkdownPage(
                canonical_page=1,
                extraction_method="FAILED",
                markdown="[KHÔNG ĐỌC ĐƯỢC]",
                source_text_sha256="b" * 64,
            )
        ],
    )

    assert "status: partial" in markdown
    assert "pending_vlm_pages: []" in markdown
    assert "review_required_pages: [1]" in markdown
