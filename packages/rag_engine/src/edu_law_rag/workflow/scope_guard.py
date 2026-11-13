"""T164-F P1 (user 08/11/2026): a deterministic check on the router's out-of-scope decision.

The router V7 judged exam organisation, exam discipline and dual-programme questions out of the
corpus; a keyword guard then sent a question about another university's regulation to retrieval.
Two pure checks correct an OUT_OF_SCOPE decision only:

- ``mentions_domain``: the question names the corpus or uses a phrase from its own Chapter/Article
  titles (three VNU training regulations) — an in-scope topic, so it goes to retrieval, not a
  refusal;
- ``names_other_institution``: the question names a university other than VNU or one of its
  member units — out of scope even when it asks about a "quy chế đào tạo".

The phrases come from the titles of the regulations, never from benchmark questions.
"""

from __future__ import annotations

import re
import unicodedata
from enum import StrEnum


class ScopeGuardProfile(StrEnum):
    OFF = "OFF"
    CORPUS_V1 = "CORPUS_V1"


# Phrases of the Chapter/Article titles of 3079/2010, 5115/2014 and 3626/2022 (lower case).
# Single generic words ("học", "sinh viên", "ngành", "đăng ký") are left out on purpose: they
# also appear in everyday out-of-scope questions (a dormitory, a bus card, choosing a major).
DOMAIN_TERMS: tuple[str, ...] = (
    "học phần", "môn học", "tín chỉ", "chương trình đào tạo", "chuẩn đầu ra",
    "hai chương trình", "chương trình thứ hai", "bằng kép", "văn bằng thứ hai",
    "chuyển ngành", "chuyển trường", "tuyển sinh", "nhập học", "học kỳ", "khóa học",
    "đăng ký học", "rút bớt", "học lại", "cải thiện điểm", "kiểm tra", "thi kết thúc",
    "kỳ thi", "phòng thi", "coi thi", "chấm thi", "dự thi", "thi hộ", "thi lại", "thi bù",
    "điểm trung bình", "điểm học phần", "điểm thành phần", "điểm đánh giá", "điểm thưởng",
    "học lực", "học vụ", "cảnh báo kết quả", "buộc thôi học", "nghỉ học tạm thời",
    "bảo lưu", "tốt nghiệp", "khóa luận", "đồ án", "cố vấn học tập", "giáo viên chủ nhiệm",
    "nghiên cứu khoa học", "giáo dục quốc phòng", "giáo dục thể chất", "kỷ luật",
    "công nhận kết quả", "chuyển đổi tín chỉ", "kinh phí đào tạo", "đơn vị đào tạo",
    "quy chế đào tạo", "khiếu nại", "quyền lợi", "nghĩa vụ của sinh viên", "học phí",
    "lịch thi", "giờ thi", "bài thi", "đề thi", "chính quy", "vừa làm vừa học", "lớp học",
    "được miễn", "tạm hoãn", "giảng viên", "điều khoản thi hành", "tổ chức thực hiện",
)
# The corpus itself named: "Quy chế 2010/2014/2022" or its decision numbers.
_CORPUS_NAMED = re.compile(
    r"quy chế(?: đào tạo)?(?: đại học)?(?: năm)? (?:2010|2014|2022)\b"
    r"|\b(?:3079|5115|3626)(?:/qđ)?")
# Marks of VNU itself anywhere in the question, and the exact names of its member universities
# and schools ("Đại học Kinh tế" is a member; "Đại học Kinh tế Quốc dân" is not).
_VNU_MARKS = re.compile(r"đhqg|đại học quốc gia|\bvnu\b")
_VNU_MEMBERS = frozenset({
    "khoa học tự nhiên", "khoa học xã hội và nhân văn", "ngoại ngữ", "công nghệ", "kinh tế",
    "giáo dục", "việt nhật", "việt - nhật", "y dược", "luật", "quốc tế",
    "khoa học liên ngành và nghệ thuật", "quản trị và kinh doanh",
})
# A named institution: "Đại học/ĐH/Học viện/Cao đẳng" followed by a capitalised word.
_INSTITUTION = re.compile(
    r"(?:Đại học|đại học|ĐH|Học viện|học viện|Cao đẳng|cao đẳng)\s+(?=[A-ZĐÀ-Ỹ])")
_NAME_WORD = re.compile(r"\s+[A-ZĐÀ-Ỹ]")


def _normal(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def mentions_domain(question: str) -> bool:
    text = _normal(question).casefold()
    return bool(_CORPUS_NAMED.search(text)) or any(term in text for term in DOMAIN_TERMS)


def names_other_institution(question: str) -> bool:
    """True when the question names an institution and nothing in it marks VNU or a member."""
    text = _normal(question)
    if _VNU_MARKS.search(text.casefold()):
        return False
    return any(not _is_member(text[match.end():]) for match in _INSTITUTION.finditer(text))


def _is_member(rest: str) -> bool:
    """``rest`` starts with a member's exact name not followed by a further capitalised word
    ("Kinh tế Quốc dân" is a longer, non-member name)."""
    folded = rest.casefold()
    for member in _VNU_MEMBERS:
        if folded.startswith(member) and not _NAME_WORD.match(rest[len(member):]):
            return True
    return False


def out_of_scope_kept(question: str, *, regulatory_lookup: bool) -> bool:
    """Whether a router OUT_OF_SCOPE decision stands under CORPUS_V1: another institution keeps
    it; an in-domain phrase or a regulation lookup sends the question to retrieval instead."""
    if names_other_institution(question):
        return True
    return not (regulatory_lookup or mentions_domain(question))


__all__ = ["DOMAIN_TERMS", "ScopeGuardProfile", "mentions_domain", "names_other_institution",
           "out_of_scope_kept"]
