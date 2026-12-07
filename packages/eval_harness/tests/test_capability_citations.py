from capability_fixture import load_bank
from edu_law_eval.capability.citations import case_documents, parse_citations
from edu_law_eval.capability.legal_location import LegalLocation, location_of_node

D14, D22, D10 = "vnu_qd_5115_2014", "vnu_qd_3626_2022", "vnu_qd_3079_2010"


def locs(text, documents=(D14, D22)):
    return {c.location for c in parse_citations(text, documents)}


def test_article_first_order_keeps_most_specific():
    assert locs("Căn cứ: Quy chế 2014, Điều 20, khoản 1, điểm a.") == {
        LegalLocation(D14, 20, 1, "a")}
    assert locs("Quy chế 2014, Điều 20; Quy chế 2014, Điều 21, khoản 2") == {
        LegalLocation(D14, 20), LegalLocation(D14, 21, 2)}


def test_point_first_order_and_lists():
    assert locs("theo điểm a, b khoản 1 Điều 20 của Quy chế 2022") == {
        LegalLocation(D22, 20, 1, "a"), LegalLocation(D22, 20, 1, "b")}
    assert locs("khoản 1 và 3 Điều 21 Quy chế 2014") == {
        LegalLocation(D14, 21, 1), LegalLocation(D14, 21, 3)}


def test_decision_number_and_inherited_regulation():
    text = "Theo Quyết định 3079/QĐ-ĐHQGHN, Điều 29 khoản 2. Ngoài ra Điều 30 cũng quy định."
    assert locs(text, (D10, D14)) == {LegalLocation(D10, 29, 2), LegalLocation(D10, 30)}


def test_regulation_names_split_citations():
    assert locs("Quy chế 2010, Điều 29, khoản 2\nQuy chế 2014, Điều 21, khoản 2", (D10, D14)) == {
        LegalLocation(D10, 29, 2), LegalLocation(D14, 21, 2)}
    assert locs("Quy chế 2010, Điều 29, khoản 2, Quy chế 2014, Điều 21", (D10, D14)) == {
        LegalLocation(D10, 29, 2), LegalLocation(D14, 21)}
    assert locs("khoản 2 Điều 29 Quy chế 2010 và Điều 21 Quy chế 2014", (D10, D14)) == {
        LegalLocation(D10, 29, 2), LegalLocation(D14, 21)}
    assert locs("Quy chế 2022, Điều 5, khoản 2, điểm đ", (D22,)) == {
        LegalLocation(D22, 5, 2, "đ")}


def test_table_cells_and_short_names_name_the_regulation():
    table = "| 2010 | 4 tuần | Điều 28 khoản 2 |\n| 2014 | 2 tuần | Điều 20 khoản 2 |"
    assert locs(table, (D10, D14)) == {LegalLocation(D10, 28, 2), LegalLocation(D14, 20, 2)}
    assert locs("Khoản 2 Điều 7 bản 2022 cho phép", (D10, D22)) == {LegalLocation(D22, 7, 2)}
    # A cohort year is not a regulation name.
    assert parse_citations("Em khóa 2014, Điều 20 khoản 1", (D10, D22))[0].location is None


def test_semicolon_ends_a_citation_and_mixed_order_switches():
    assert locs("Điều 15 khoản 1 điểm d; Điều 22 khoản 2; điểm b khoản 2 Điều 16", (D14,)) == {
        LegalLocation(D14, 15, 1, "d"), LegalLocation(D14, 22, 2), LegalLocation(D14, 16, 2, "b")}
    assert locs("Điều 22 khoản 2 và điểm b khoản 2 Điều 16", (D14,)) == {
        LegalLocation(D14, 22, 2), LegalLocation(D14, 16, 2, "b")}


def test_unresolved_regulation_in_multi_regulation_case():
    cited = parse_citations("Điều 20 khoản 1", (D14, D22))
    assert {c.location for c in cited} == {None}
    assert {loc for c in cited for loc in c.candidates((D14, D22))} == {
        LegalLocation(D14, 20, 1), LegalLocation(D22, 20, 1)}


def test_single_regulation_case_defaults_to_it():
    assert locs("xem khoản 3 Điều 20", (D14,)) == {LegalLocation(D14, 20, 3)}


def test_words_that_are_not_citations():
    assert locs("Điểm trung bình 3,2; điều kiện tốt nghiệp; khoản tiền học phí.") == set()


def test_case_documents_use_nearest_provisions_only_in_t9(tmp_path):
    bench = load_bank(tmp_path).by_id()
    assert case_documents(bench["cap-006"]) == (D10, D22)
    assert case_documents(bench["cap-005"]) == (D14,)
    assert bench["cap-004"].nearest_node_ids  # T7 distractor parsed, not used for documents
    assert case_documents(bench["cap-004"]) == (D14,)


def test_node_ids_spell_point_dd():
    node = "node:vnu_qd_3626_2022:attached_regulation:article_5:clause_2:point_dd"
    assert location_of_node(node) == LegalLocation(D22, 5, 2, "đ")


def negated(text, documents=(D22,)):
    return {(c.article, c.clause): c.negated for c in parse_citations(text, documents)}


def test_a_provision_named_only_to_say_it_does_not_apply_is_negated():
    """F31.3 (user 14/11): such a mention is not held to the in-context check."""
    assert negated("Một tín chỉ bằng 15 giờ tín chỉ (Điều 4 khoản 2). Lưu ý Điều 45 về xếp loại "
                   "học lực không áp dụng ở đây.") == {(4, 2): False, (45, None): True}
    assert negated("Trường hợp này không áp dụng Điều 45.") == {(45, None): True}
    assert negated("Điều 45 không được áp dụng; Điều 44 khoản 1 quy định cảnh báo.") == {
        (45, None): True, (44, 1): False}
    assert negated("Điều 12 không thuộc phạm vi câu hỏi.") == {(12, None): True}


def test_a_negation_about_the_student_is_not_a_negated_citation():
    # The provision is the basis; "không thuộc diện" speaks about the student, after a comma.
    assert negated("Theo Điều 44, em không thuộc diện buộc thôi học.") == {(44, None): False}
    assert negated("Theo Điều 44, quy định này không áp dụng cho học kỳ phụ.") == {
        (44, None): False}
    # Cited for real once anywhere in the answer: it stays a citation.
    assert negated("Điều 45 quy định xếp loại. Ở trường hợp khác Điều 45 không áp dụng.") == {
        (45, None): False}


def test_markdown_emphasis_does_not_split_a_citation():
    # F61.7: "**Điều 29, Khoản 2** của Quy chế 3079" — the bold markers sit between the provision
    # and its regulation; the provision belongs to 3079, not to the regulation named earlier.
    text = ("Theo Quy chế 2014 thì khác. **Điều 29, Khoản 2** của Quy chế 3079/QĐ-ĐHQGHN (2010) "
            "quy định rõ.")
    assert locs(text, (D10, D14)) == {LegalLocation(D10, 29, 2)}
    assert locs("Quy chế 2022, __Điều 5__, *khoản 2*, điểm đ", (D22,)) == {
        LegalLocation(D22, 5, 2, "đ")}
    assert locs("**Quy chế 3626/QĐ-ĐHQGHN (2022) — Điều 46, Khoản 1**", (D14, D22)) == {
        LegalLocation(D22, 46, 1)}


def test_markdown_emphasis_still_ends_at_a_line_break():
    text = "**Quy chế 2010, Điều 29**\n**Điều 21** của Quy chế 2014"
    assert locs(text, (D10, D14)) == {LegalLocation(D10, 29), LegalLocation(D14, 21)}
