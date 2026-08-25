import unicodedata

from edu_law_data.normalization import normalize_legal_node_text


def test_normalization_joins_only_soft_wrapped_prose_and_preserves_legal_markers() -> None:
    source = unicodedata.normalize(
        "NFD",
        "Điều 12. Học phần\n"
        "được tổ chức theo học kỳ.\n"
        "1. Người học đăng ký:\n"
        "a) Học phần bắt buộc;\n"
        "b) Học phần tự chọn.\n",
    )

    normalized = normalize_legal_node_text(source)

    assert normalized.splitlines() == [
        "Điều 12. Học phần được tổ chức theo học kỳ.",
        "1. Người học đăng ký:",
        "a) Học phần bắt buộc;",
        "b) Học phần tự chọn.",
    ]
    assert unicodedata.is_normalized("NFC", normalized)
    assert normalize_legal_node_text(normalized) == normalized


def test_normalization_preserves_markdown_tables_formulas_and_list_boundaries() -> None:
    source = (
        "Cách tính điểm như sau:\n\n"
        "$$\nGPA = \\frac{\\sum_i c_i g_i}{\\sum_i c_i}\n$$\n\n"
        "| Mức | Điểm |\n| --- | ---: |\n| A | 4,0 |\n\n"
        "- Không làm tròn sai quy định.\n"
    )

    normalized = normalize_legal_node_text(source)

    assert "$$\nGPA = \\frac{\\sum_i c_i g_i}{\\sum_i c_i}\n$$" in normalized
    assert "| Mức | Điểm |\n| --- | ---: |\n| A | 4,0 |" in normalized
    assert normalized.endswith("- Không làm tròn sai quy định.")
    assert normalize_legal_node_text(normalized) == normalized


def test_normalization_joins_wrapped_clause_and_bullet_content() -> None:
    source = (
        "1. Hệ thống quản lý bao gồm hai\n"
        "cấp tổ chức.\n"
        "- Chỉ đạo thống nhất theo\n"
        "cơ chế mở.\n"
        "- Quản lý nguồn lực chung.\n"
    )

    assert normalize_legal_node_text(source).splitlines() == [
        "1. Hệ thống quản lý bao gồm hai cấp tổ chức.",
        "- Chỉ đạo thống nhất theo cơ chế mở.",
        "- Quản lý nguồn lực chung.",
    ]


def test_inline_math_does_not_leave_normalizer_inside_a_formula_block() -> None:
    source = "$$x = 1$$\nNội dung bị ngắt\nmềm."

    assert normalize_legal_node_text(source) == "$$x = 1$$\nNội dung bị ngắt mềm."
