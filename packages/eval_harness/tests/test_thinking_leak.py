from edu_law_eval.thinking_leak import strip_leaked_thinking

LEAK = (
    ", Article 50: Academic classification (GPA ranges).\n"
    "    *   [E21] Decision 3626/2022, Chapter II.\n\n"
    "    *Draft:*\n    Không đủ căn cứ [E6].\n\n"
    "    Wait, I should check if [E6] is the only one. Yes.\n    Okay.\n    Ready.\n\n\n"
    "Dựa trên các evidence đã cung cấp, không đủ căn cứ [E6].\n\n"
    "Do đó, không đủ căn cứ trong evidence để trả lời câu hỏi."
)


def test_leaked_thinking_tail_is_removed_and_the_answer_kept():
    result = strip_leaked_thinking(LEAK)
    assert result.stripped
    assert result.text == ("Dựa trên các evidence đã cung cấp, không đủ căn cứ [E6].\n\n"
                           "Do đó, không đủ căn cứ trong evidence để trả lời câu hỏi.")
    assert result.removed_characters == len(LEAK) - len(result.text)


def test_clean_answers_are_never_cut():
    for text in (
        "Theo Điều 5 [E1], sinh viên được đăng ký tối đa 25 tín chỉ.",
        # Blank-line runs and lists inside a real answer: nothing is indented reasoning.
        "Kết luận:\n\n\n- Quy chế 2014 [E2]: 2 năm.\n- Quy chế 2022 [E3]: 3 năm.",
        # Indented Vietnamese list without an English reasoning cue.
        "Các điều kiện:\n    a) đủ tín chỉ [E1];\n    b) điểm trung bình đạt [E2].\n\n\n"
        "Vậy đủ điều kiện.",
        # English cue but not indented: an answer that quotes no reasoning block.
        "Wait list không có trong quy chế.\n\n\nKhông đủ căn cứ [E1].",
    ):
        result = strip_leaked_thinking(text)
        assert not result.stripped and result.text == text


def test_a_trace_with_nothing_after_it_is_kept_unchanged():
    text = "    Wait, I should check.\n    Okay.\n\n\n   "
    assert not strip_leaked_thinking(text).stripped
