import hashlib

import pytest
from edu_law_data.schemas import ExtractionMethod, NodeType, ReviewStatus
from edu_law_data.segmentation import PageSource, parse_legal_markdown
from edu_law_data.tree import validate_tree

DOCUMENT_ID = "vnu_qd_3626_2022"
CANONICAL_PATH = (
    "data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf"
)
SUPPORT_PATH = (
    "data/main_data/extraction_support/3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf"
)


def _markdown() -> str:
    return f'''---
schema_version: "1.0"
document_id: "{DOCUMENT_ID}"
document_number: "3626/QĐ-ĐHQGHN"
title: "Quy chế đào tạo đại học tại Đại học Quốc gia Hà Nội"
canonical_path: "{CANONICAL_PATH}"
canonical_sha256: "{'a' * 64}"
total_pages: 3
status: complete
pending_vlm_pages: []
review_required_pages: []
---

<!-- PAGE: 1; METHOD: QWEN_VL -->
# QUYẾT ĐỊNH
Điều 1. Ban hành kèm theo Quyết định này Quy chế đào tạo đại học./.
**Nơi nhận:**
- Như Điều 1;
**GIÁM ĐỐC**
Nguyễn Văn A

<!-- PAGE: 2; METHOD: SUPPORT_TEXT; SUPPORT_PAGE: 1 -->
# QUY CHẾ ĐÀO TẠO ĐẠI HỌC
(Ban hành kèm theo Quyết định số 3626/QĐ-ĐHQGHN)
## Chương I
NHỮNG QUY ĐỊNH CHUNG
### Mục 1. Phạm vi
#### Điều 1. Phạm vi điều chỉnh
1. Quy chế này quy định về
đào tạo đại học.
a) Áp dụng cho người học;
b) Áp dụng cho đơn vị đào tạo.

<!-- PAGE: 3; METHOD: SUPPORT_TEXT; SUPPORT_PAGE: 2 -->
#### Điều 2. Giải thích từ ngữ
Nội dung giải thích./.
**GIÁM ĐỐC**
Nguyễn Văn A
# MỤC LỤC
Chương I ................................ 1
Điều 1. Phạm vi điều chỉnh ............. 1
'''


def _page_sources() -> dict[int, PageSource]:
    return {
        1: PageSource(canonical_page=1, extraction_method=ExtractionMethod.QWEN_VL),
        2: PageSource(
            canonical_page=2,
            extraction_method=ExtractionMethod.SUPPORT_TEXT,
            support_page=1,
        ),
        3: PageSource(
            canonical_page=3,
            extraction_method=ExtractionMethod.SUPPORT_TEXT,
            support_page=2,
        ),
    }


def test_parser_builds_stable_legal_hierarchy_with_page_provenance() -> None:
    first = parse_legal_markdown(
        _markdown(),
        page_sources=_page_sources(),
        support_path=SUPPORT_PATH,
        support_sha256="b" * 64,
    )
    second = parse_legal_markdown(
        _markdown(),
        page_sources=_page_sources(),
        support_path=SUPPORT_PATH,
        support_sha256="b" * 64,
    )

    validate_tree(first)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    by_id = {node.node_id: node for node in first.nodes}
    article = by_id[f"node:{DOCUMENT_ID}:attached_regulation:article_1"]
    clause = by_id[f"{article.node_id}:clause_1"]
    point_a = by_id[f"{clause.node_id}:point_a"]

    assert article.node_type is NodeType.ARTICLE
    assert article.parent_node_id.endswith(":chapter_i:section_1")
    assert clause.parent_node_id == article.node_id
    assert clause.normalized_text.endswith("đào tạo đại học.")
    assert point_a.parent_node_id == clause.node_id
    assert point_a.provenance.canonical_page_start == 2
    assert point_a.provenance.support_page_start == 1
    assert all(node.review_status is ReviewStatus.UNREVIEWED for node in first.nodes)


def test_parser_excludes_table_of_contents_duplicates() -> None:
    document = parse_legal_markdown(
        _markdown(),
        page_sources=_page_sources(),
        support_path=SUPPORT_PATH,
        support_sha256="b" * 64,
    )

    articles = [node for node in document.nodes if node.node_type is NodeType.ARTICLE]

    assert [node.label for node in articles] == ["Điều 1", "Điều 1", "Điều 2"]
    assert all("MỤC LỤC" not in node.source_text for node in document.nodes)


def test_parser_excludes_administrative_footer_from_legal_nodes() -> None:
    document = parse_legal_markdown(
        _markdown(),
        page_sources=_page_sources(),
        support_path=SUPPORT_PATH,
        support_sha256="b" * 64,
    )

    legal_text = "\n".join(
        node.source_text
        for node in document.nodes
        if node.node_type in {NodeType.ARTICLE, NodeType.CLAUSE, NodeType.POINT}
    )

    assert "Nơi nhận" not in legal_text
    assert "GIÁM ĐỐC" not in legal_text
    assert "Nguyễn Văn A" not in legal_text
    assert "Nội dung giải thích./." in legal_text


def test_parser_honors_reviewed_scope_override_for_unnumbered_paragraph() -> None:
    markdown = _markdown().replace(
        "b) Áp dụng cho đơn vị đào tạo.\n\n<!-- PAGE: 3",
        "b) Áp dụng cho đơn vị đào tạo.\n"
        "<!-- TREE_SCOPE: CLAUSE -->\n"
        "Quy định chung của khoản.\n\n<!-- PAGE: 3",
    )
    annotation_sha256 = hashlib.sha256(
        "2\nCLAUSE\nQuy định chung của khoản.".encode()
    ).hexdigest()
    markdown = markdown.replace(
        "review_required_pages: []",
        "review_required_pages: []\n"
        "reviewed_tree_scope_annotations_sha256:\n"
        f'  - "{annotation_sha256}"',
    )

    document = parse_legal_markdown(
        markdown,
        page_sources=_page_sources(),
        support_path=SUPPORT_PATH,
        support_sha256="b" * 64,
    )
    by_id = {node.node_id: node for node in document.nodes}
    clause = by_id[f"node:{DOCUMENT_ID}:attached_regulation:article_1:clause_1"]
    point_b = by_id[f"{clause.node_id}:point_b"]

    assert "Quy định chung của khoản." in clause.source_text
    assert "Quy định chung của khoản." not in point_b.source_text
    assert "TREE_SCOPE" not in clause.source_text
    tail = next(f for f in clause.source_fragments if "Quy định chung" in f.text)
    assert tail.source_order > max(f.source_order for f in point_b.source_fragments if f.text)
    for node in document.nodes:
        if node.source_fragments:
            assert "\n".join(f.text for f in node.source_fragments).strip() == node.source_text


def test_parser_rejects_unreviewed_scope_override() -> None:
    markdown = _markdown().replace(
        "b) Áp dụng cho đơn vị đào tạo.\n\n<!-- PAGE: 3",
        "b) Áp dụng cho đơn vị đào tạo.\n"
        "<!-- TREE_SCOPE: CLAUSE -->\n"
        "Quy định chung của khoản.\n\n<!-- PAGE: 3",
    )

    with pytest.raises(ValueError, match="TREE_SCOPE annotations are not fully reviewed"):
        parse_legal_markdown(
            markdown,
            page_sources=_page_sources(),
            support_path=SUPPORT_PATH,
            support_sha256="b" * 64,
        )
