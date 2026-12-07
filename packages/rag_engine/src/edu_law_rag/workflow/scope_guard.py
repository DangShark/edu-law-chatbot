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
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum


class ScopeGuardProfile(StrEnum):
    OFF = "OFF"
    CORPUS_V1 = "CORPUS_V1"
    # F65 (user 07/12/2026): CORPUS_V1 plus a check before routing, on every question: another
    # institution (also written in lower case or abbreviated) and an admission year the three
    # regulations cannot govern (after the current year, or before 2010) are refused at once.
    CORPUS_V2 = "CORPUS_V2"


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


# --- F65: the check before routing (CORPUS_V2) ---------------------------------------------

# The first regulation of the corpus (3079/2010) governs cohorts admitted from 2010.
FIRST_ADMISSION_YEAR = 2010
_VIETNAM = timezone(timedelta(hours=7))  # Vietnam keeps UTC+7 all year

# Another VNU: the national university in Ho Chi Minh City also writes "ĐHQG".
_OTHER_NATIONAL_UNIVERSITY = re.compile(
    r"đhqg\s*[-–]?\s*(?:tp\.?\s*)?(?:hcm|hồ chí minh)|đại học quốc gia\s+(?:thành phố\s+|tp\.?\s*)?"
    r"(?:hcm|hồ chí minh)|vnu\s*[-–]?\s*hcm")
# Names of universities outside VNU that students write in lower case, from general knowledge of
# Vietnamese higher education (not from any benchmark question). Longer names come first, so
# "kinh tế quốc dân" wins over the member "kinh tế" and "luật hà nội" over "luật".
_OTHER_NAMES: tuple[str, ...] = tuple(sorted({
    "bách khoa", "kinh tế quốc dân", "ngoại thương", "sư phạm", "xây dựng", "thủy lợi",
    "thuỷ lợi", "giao thông vận tải", "thương mại", "mỏ - địa chất", "mỏ địa chất",
    "nông nghiệp", "nông lâm", "lâm nghiệp", "y hà nội", "y tế công cộng", "dược hà nội",
    "luật hà nội", "luật tp", "luật thành phố", "mở hà nội", "công đoàn", "thăng long",
    "đại nam", "phenikaa", "fpt", "rmit", "văn lang", "tôn đức thắng", "hutech",
    "cần thơ", "đà nẵng", "huế", "vinh", "thái nguyên", "quy nhơn", "tây nguyên",
    "bưu chính viễn thông", "tài chính", "ngân hàng", "kiến trúc",
    "mỹ thuật", "sân khấu", "văn hóa", "thể dục thể thao", "điện lực", "hàng hải",
    "công nghiệp", "kinh tế quốc", "kinh tế tp", "kinh tế thành phố", "y dược tp",
    "y dược thành phố", "y dược cần thơ", "y dược huế", "y dược thái bình", "hà nội",
    "quốc tế hồng bàng", "nguyễn tất thành", "hoa sen", "duy tân",
}, key=lambda name: (-len(name), name)))
_LOWER_INSTITUTION = re.compile(
    r"(?<![^\W\d_])(?:đại học|đh|học viện|cao đẳng)\s+("
    + "|".join(re.escape(n) for n in _OTHER_NAMES)
    + r")(?![^\W\d_])")
# Abbreviations of universities outside VNU, written in capitals.
_OTHER_ABBREVIATIONS = re.compile(
    r"\b(?:HUST|NEU|FTU|PTIT|HCMUT|HCMUS|UEH|ĐHBK|BKHN|ĐHKTQD|ĐHNT|ĐHSP)\b")


class ScopeRefusal(StrEnum):
    OTHER_INSTITUTION = "OTHER_INSTITUTION"
    FUTURE_ADMISSION = "FUTURE_ADMISSION"
    EARLY_ADMISSION = "EARLY_ADMISSION"


@dataclass(frozen=True)
class Precheck:
    """Why a question is refused before routing, and the fixed text shown to the student."""

    reason: ScopeRefusal
    detail: str
    message: str


def vietnam_year() -> int:
    """The current calendar year in Vietnam (UTC+7)."""
    return datetime.now(_VIETNAM).year


def other_institution(question: str) -> str | None:
    """F65: the institution outside VNU the question names, else None. Unlike
    ``names_other_institution`` (CORPUS_V1, unchanged) it also finds lower-case names,
    abbreviations and the other national university, which also writes "ĐHQG"."""
    text = _normal(question)
    folded = text.casefold()
    found = _OTHER_NATIONAL_UNIVERSITY.search(folded)
    if found:
        return text[found.start():found.end()]
    if _VNU_MARKS.search(folded):
        # A VNU student asking about another school (a transfer) is asking about VNU's rules.
        return None
    found = _OTHER_ABBREVIATIONS.search(text)
    if found:
        return found.group(0)
    found = _LOWER_INSTITUTION.search(folded)
    if found:
        return text[found.start():found.end()]
    # A capitalised name after "Đại học/ĐH/Học viện/Cao đẳng". ``str.isupper`` is used, not a
    # letter range: the range À-Ỹ also holds lower-case Vietnamese letters (đ, ư, ơ...), which made
    # "bằng đại học để..." look like a name.
    for match in _INSTITUTION_WORD.finditer(text):
        rest = text[match.end():]
        if rest[:1].isupper() and not _is_vnu_member(rest):
            words = [word for word in rest.split()[:6]]
            name = [words[0]]
            name.extend(w for w in _leading_capitalised(words[1:]))
            return f"{match.group(0).strip()} {' '.join(name)}".strip(" ,.;:?!()")
    return None


_INSTITUTION_WORD = re.compile(
    r"(?<![^\W\d_])(?:Đại học|đại học|ĐH|Học viện|học viện|Cao đẳng|cao đẳng)\s+")


def _is_vnu_member(rest: str) -> bool:
    """``_is_member`` with ``str.isupper``: a member's exact name not followed by a further
    capitalised word ("Kinh tế Quốc dân" is another university, "Kinh tế đã..." is the member)."""
    folded = rest.casefold()
    for member in _VNU_MEMBERS:
        if folded.startswith(member):
            after = rest[len(member):].split()
            if not after or not after[0][:1].isupper():
                return True
    return False


def _leading_capitalised(words: Sequence[str]) -> list[str]:
    taken: list[str] = []
    for word in words:
        if not word[:1].isupper():
            break
        taken.append(word)
    return taken


def precheck(question: str, admission_years: Iterable[int], *,
             current_year: int) -> Precheck | None:
    """F65 (CORPUS_V2): refuse, before routing, a question the three VNU regulations cannot
    answer: another institution, or an admission year after ``current_year`` or before 2010."""
    institution = other_institution(question)
    if institution is not None:
        return Precheck(
            ScopeRefusal.OTHER_INSTITUTION, institution,
            "Xin lỗi, hệ thống chỉ hỗ trợ các quy chế đào tạo đại học của Đại học Quốc gia Hà Nội "
            f"(ĐHQGHN). Câu hỏi nhắc tới «{institution}», không thuộc ĐHQGHN, nên các Quy chế "
            "năm 2010, 2014 và 2022 của ĐHQGHN không áp dụng được. Bạn vui lòng tra cứu quy chế "
            "đào tạo của trường mình hoặc hỏi phòng đào tạo của trường.")
    years = sorted(set(admission_years))
    future = [year for year in years if year > current_year]
    if future:
        return Precheck(
            ScopeRefusal.FUTURE_ADMISSION, str(future[0]),
            f"Xin lỗi, năm nhập học {future[0]} chưa diễn ra (hiện là năm {current_year}). "
            "Hệ thống chỉ trả lời theo các quy chế ĐHQGHN đã ban hành cho những khóa đã nhập học. "
            "Bạn vui lòng kiểm tra lại năm nhập học trong câu hỏi.")
    early = [year for year in years if year < FIRST_ADMISSION_YEAR]
    if early:
        return Precheck(
            ScopeRefusal.EARLY_ADMISSION, str(early[0]),
            f"Xin lỗi, khóa nhập học năm {early[0]} học trước khi Quy chế năm 2010 có hiệu lực, "
            "nên các Quy chế năm 2010, 2014 và 2022 của ĐHQGHN không áp dụng cho khóa này. "
            "Bạn vui lòng hỏi phòng đào tạo về quy chế áp dụng cho khóa của mình.")
    return None


__all__ = ["DOMAIN_TERMS", "FIRST_ADMISSION_YEAR", "Precheck", "ScopeGuardProfile",
           "ScopeRefusal", "mentions_domain", "names_other_institution", "other_institution",
           "out_of_scope_kept", "precheck", "vietnam_year"]
