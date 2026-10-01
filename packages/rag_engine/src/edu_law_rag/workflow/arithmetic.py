"""Bounded, exact arithmetic checks for visible grounded-answer calculations."""

from __future__ import annotations

import ast
import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.grounded import GroundedClaim

_CALCULATION_PREFIX = re.compile(r"^Phép tính:\s*", re.IGNORECASE)
_CALCULATION_LABEL = re.compile(r"\bPhép tính\s*:", re.IGNORECASE)
_EQUATION = re.compile(
    r"^(?P<expression>.+?)\s*(?P<relation>=|≈)\s*"
    r"(?P<result>-?\d+(?:[.,]\d+)?(?:/\d+)?)(?:\s+(?P<unit>[^\d=≈]+))?\.?$"
)
_CREDIT_REMAINDER = re.compile(r"còn\s+thiếu\s*(\d+(?:[.,]\d+)?)\s*tín\s*chỉ", re.I)
_GPA_CONCLUSION = re.compile(
    r"(?:\bGPA\b|điểm trung bình(?: chung)?(?: tích lũy)?)\s+"
    r"(?:(?:của\s+(?:bạn|tôi)|tính\s+được)\s+)?(?:là|=|:|đạt)\s*"
    r"(\d+(?:[.,]\d+)?)",
    re.I,
)
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)")
_YEAR_TOKEN = re.compile(r"[0-9]{4}")
_ARITHMETIC_INTENT = re.compile(
    r"\btính\b|\bcòn thiếu\b|\bgpa\b|\btỷ lệ\b|\btỉ lệ\b|phần trăm",
    re.IGNORECASE,
)
_ROUNDING_RULE = re.compile(
    r"(?:làm tròn|lấy đến)[^.\n]{0,40}?(?P<places>[0-4]|một|hai|ba|bốn)\s+"
    r"chữ số thập phân",
    re.IGNORECASE,
)
_HALF_UP_RULE = re.compile(r"half[- ]up|từ\s*5\s*trở\s*lên\s*làm\s*tròn\s*lên", re.I)
_PLACE_WORDS = {"một": 1, "hai": 2, "ba": 3, "bốn": 4}
_MAX_MAGNITUDE = 10**24


class _InvalidCalculation(ValueError):
    pass


def _normalized_number(value: str) -> Decimal:
    return Decimal(value.replace(",", "."))


def _source_numbers(question: str, evidence: tuple[Evidence, ...]) -> set[Decimal]:
    return {
        _normalized_number(match.group())
        for text in (question, *(item.text for item in evidence))
        for match in _NUMBER.finditer(text)
    }


def _evaluate(node: ast.AST, expression: str) -> tuple[Fraction, tuple[Decimal, ...]]:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        literal = ast.get_source_segment(expression, node)
        if literal is None or not re.fullmatch(r"\d+(?:\.\d+)?", literal):
            raise _InvalidCalculation("invalid numeric literal")
        value = Fraction(Decimal(literal))
        if abs(value.numerator) > _MAX_MAGNITUDE:
            raise _InvalidCalculation("numeric literal exceeds size limit")
        return value, (_normalized_number(literal),)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value, literals = _evaluate(node.operand, expression)
        return (-value if isinstance(node.op, ast.USub) else value), literals
    if isinstance(node, ast.BinOp):
        left, left_literals = _evaluate(node.left, expression)
        right, right_literals = _evaluate(node.right, expression)
        if isinstance(node.op, ast.Add):
            value = left + right
        elif isinstance(node.op, ast.Sub):
            value = left - right
        elif isinstance(node.op, ast.Mult):
            value = left * right
        elif isinstance(node.op, ast.Div) and right:
            value = left / right
        else:
            raise _InvalidCalculation("unsupported operation or division by zero")
        if abs(value.numerator) > _MAX_MAGNITUDE or value.denominator > _MAX_MAGNITUDE:
            raise _InvalidCalculation("calculation exceeds size limit")
        return value, (*left_literals, *right_literals)
    raise _InvalidCalculation("unsupported expression")


def _parse_expression(expression: str) -> tuple[Fraction, tuple[Decimal, ...]]:
    normalized = re.sub(r"(?<=\d),(?=\d)", ".", expression)
    normalized = normalized.replace("×", "*").replace("÷", "/").replace("−", "-")
    if len(normalized) > 180:
        raise _InvalidCalculation("expression is too long")
    try:
        tree = ast.parse(normalized, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise _InvalidCalculation("invalid expression syntax") from exc
    if len(tuple(ast.walk(tree))) > 60:
        raise _InvalidCalculation("expression is too complex")
    return _evaluate(tree.body, normalized)


def _allowed_rounding_places(question: str, evidence: tuple[Evidence, ...]) -> set[int]:
    places: set[int] = set()
    for text in (question, *(item.text for item in evidence)):
        for match in _ROUNDING_RULE.finditer(text):
            token = match.group("places").casefold()
            places.add(int(token) if token.isdigit() else _PLACE_WORDS[token])
    return places


def _needs_visible_calculation(question: str) -> bool:
    if not _ARITHMETIC_INTENT.search(question):
        return False
    count = 0
    for match in _NUMBER.finditer(question):
        token = match.group()
        if _YEAR_TOKEN.fullmatch(token) and 2000 <= int(token) <= 2100:
            continue
        count += 1
        if count >= 2:
            return True
    return False


def calculation_issues(
    question: str, evidence: tuple[Evidence, ...], claims: tuple[GroundedClaim, ...]
) -> tuple[str, ...]:
    """Check arithmetic only; legal applicability and input types remain semantic checks."""
    issues: list[str] = []
    found = False

    for index, claim in enumerate(claims, 1):
        prefix = _CALCULATION_PREFIX.match(claim.text)
        if prefix is None:
            if _CALCULATION_LABEL.search(claim.text):
                found = True
                issues.append(f"CALCULATION_INVALID_{index}")
            continue
        found = True
        equation = _EQUATION.fullmatch(claim.text[prefix.end() :].strip())
        if equation is None:
            issues.append(f"CALCULATION_INVALID_{index}")
            continue
        cited_evidence = tuple(
            evidence[evidence_index]
            for reference in claim.references
            if (evidence_index := int(reference.evidence_id[1:]) - 1) < len(evidence)
        )
        available = _source_numbers(question, cited_evidence)
        rounding_places = _allowed_rounding_places(question, cited_evidence)
        try:
            value, literals = _parse_expression(equation.group("expression"))
        except _InvalidCalculation:
            issues.append(f"CALCULATION_INVALID_{index}")
            continue
        allow_percent_hundred = bool(
            re.search(
                r"%|tỷ lệ|tỉ lệ|phần trăm",
                "\n".join((question, *(item.text for item in cited_evidence))),
                re.IGNORECASE,
            )
        )
        if any(
            literal not in available and not (allow_percent_hundred and literal == Decimal(100))
            for literal in literals
        ):
            issues.append(f"CALCULATION_UNSOURCED_INPUT_{index}")
            continue
        result_text = equation.group("result").replace(",", ".")
        if "/" in result_text:
            if equation.group("relation") != "=":
                issues.append(f"CALCULATION_INVALID_{index}")
                continue
            numerator, denominator = result_text.split("/", maxsplit=1)
            if int(denominator) == 0:
                issues.append(f"CALCULATION_INVALID_{index}")
                continue
            reported_value = Fraction(int(numerator), int(denominator))
            reported_decimal = None
        else:
            reported_decimal = Decimal(result_text)
            reported_value = Fraction(reported_decimal)
        if equation.group("relation") == "=":
            if value != reported_value:
                issues.append(f"CALCULATION_MISMATCH_{index}")
                continue
        else:
            places = len(result_text.partition(".")[2])
            if places not in rounding_places:
                issues.append(f"CALCULATION_ROUNDING_UNSUPPORTED_{index}")
                continue
            source_text = "\n".join((question, *(item.text for item in cited_evidence)))
            if (abs(value) * 10**places) % 1 == Fraction(1, 2) and not _HALF_UP_RULE.search(
                source_text
            ):
                issues.append(f"CALCULATION_ROUNDING_TIE_UNSPECIFIED_{index}")
                continue
            with localcontext() as context:
                context.prec = 50
                exact = Decimal(value.numerator) / Decimal(value.denominator)
                expected = exact.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
            if reported_decimal != expected:
                issues.append(f"CALCULATION_MISMATCH_{index}")
                continue
        if reported_decimal is not None:
            unit = (equation.group("unit") or "").casefold()
            conclusion_pattern = None
            if "tín chỉ" in unit and "còn thiếu" in question.casefold():
                conclusion_pattern = _CREDIT_REMAINDER
            elif "gpa" in unit and "gpa" in question.casefold():
                conclusion_pattern = _GPA_CONCLUSION
            if conclusion_pattern is not None:
                conclusion_values = (
                    _normalized_number(match.group(1))
                    for other in claims
                    if _CALCULATION_PREFIX.match(other.text) is None
                    for match in conclusion_pattern.finditer(other.text)
                )
                if any(value != reported_decimal for value in conclusion_values):
                    issues.append(f"CALCULATION_CONCLUSION_MISMATCH_{index}")

    if (
        not found
        and _needs_visible_calculation(question)
        and not any(
            re.search(r"chưa đủ dữ liệu|không đủ thông tin|chưa thể tính", claim.text, re.I)
            for claim in claims
        )
    ):
        issues.append("CALCULATION_MISSING")
    return tuple(issues)


__all__ = ["calculation_issues"]
