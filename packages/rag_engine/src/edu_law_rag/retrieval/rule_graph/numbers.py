"""Numbers written in a Vietnamese legal quote, for checking extracted values.

The checker is deliberately permissive about *which* number a quote contains (any
digit form, decimal comma, fraction or spelled number up to 999) and strict about
*whether* it contains it: an extracted value that matches none of them is rejected.
"""

from __future__ import annotations

import re
import unicodedata

_TOLERANCE = 1e-6
_DIGIT_TOKEN = re.compile(r"\d+(?:[.,]\d+)*(?:\s*/\s*\d+)?")
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
# "không" is left out: in legal text it is the negation of "không dưới", not zero.
_UNITS = {"một": 1, "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6,
          "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9}
# Forms used only after "mươi"/"mười": hai mươi mốt, hai mươi tư, mười lăm.
_TAIL_UNITS = {**_UNITS, "mốt": 1, "tư": 4, "lăm": 5}
_NUMBER_WORDS = {*_TAIL_UNITS, "mười", "mươi", "chục", "trăm", "linh", "lẻ"}
_MAX_RUN = 7


def _digit_values(token: str) -> set[float]:
    if "/" in token:
        numerator, denominator = (int(part) for part in token.replace(" ", "").split("/"))
        values = {float(numerator), float(denominator)}
        if denominator:
            values.add(numerator / denominator)
        return values
    values = set()
    if "," in token and token.count(",") == 1 and "." not in token:
        values.add(float(token.replace(",", ".")))  # Vietnamese decimal comma: 2,00
    if "." in token and token.count(".") == 1 and "," not in token:
        values.add(float(token))  # decimal point
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
        values.add(float(token.replace(".", "")))  # thousands separator: 1.000
    if token.isdigit():
        values.add(float(token))
    return values


def spelled_value(tokens: list[str]) -> int | None:
    """Value of one spelled number (``hai mươi bốn`` → 24), ``None`` if not a number."""
    n, i, value = len(tokens), 0, 0
    if i + 1 < n and tokens[i] in _UNITS and tokens[i + 1] == "trăm":
        value, i = _UNITS[tokens[i]] * 100, i + 2
    if i < n and tokens[i] in ("linh", "lẻ"):
        if i + 1 < n and tokens[i + 1] in _UNITS:
            value, i = value + _UNITS[tokens[i + 1]], i + 2
        else:
            return None
    elif i < n and tokens[i] == "mười":
        value, i = value + 10, i + 1
        if i < n and tokens[i] in _TAIL_UNITS:
            value, i = value + _TAIL_UNITS[tokens[i]], i + 1
    elif i + 1 < n and tokens[i] in _UNITS and tokens[i + 1] in ("mươi", "chục"):
        value, i = value + _UNITS[tokens[i]] * 10, i + 2
        if i < n and tokens[i] in _TAIL_UNITS:
            value, i = value + _TAIL_UNITS[tokens[i]], i + 1
    elif i < n and tokens[i] in _UNITS:
        value, i = value + _UNITS[tokens[i]], i + 1
    return value if i == n and n > 0 else None


def numbers_in(text: str) -> set[float]:
    """Every number the quote can be read as containing."""
    normalized = unicodedata.normalize("NFC", text)
    values: set[float] = set()
    for token in _DIGIT_TOKEN.findall(normalized):
        values |= _digit_values(token)
    words = [w.casefold() for w in _WORD.findall(normalized)]
    for start in range(len(words)):
        for end in range(start + 1, min(len(words), start + _MAX_RUN) + 1):
            if words[end - 1] not in _NUMBER_WORDS:
                break
            spelled = spelled_value(words[start:end])
            if spelled is not None:
                values.add(float(spelled))
    return values


def contains_value(text: str, value: float) -> bool:
    return any(abs(found - value) <= _TOLERANCE for found in numbers_in(text))
