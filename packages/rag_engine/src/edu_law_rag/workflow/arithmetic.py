"""Bounded, exact arithmetic checks for visible grounded-answer calculations."""

from __future__ import annotations

import ast
import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

from edu_law_rag.providers.diagnostics import OutputConstraintError
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.grounded import GroundedClaim
from edu_law_rag.workflow.source_witness import evidence_index

_CALCULATION_LABEL = re.compile(r"\bPhép tính\s*:", re.IGNORECASE)
_EQUATION = re.compile(
    r"^(?P<expression>[^=≈;\n]+?)\s*(?P<relation>=|≈)\s*"
    r"(?P<result>-?\d+(?:[.,]\d+)?(?:/\d+)?)[ \t]*"
    r"(?P<unit>%|tín[ \t]+chỉ|GPA|điểm(?:[ \t]+thưởng)?|"
    r"năm|tháng|ngày|giờ|phút|học[ \t]+kỳ)?[ \t]*"
    r"(?:\[E[1-9][0-9]*\][ \t]*)*(?=$|[.;](?!\d)|\r?\n)", re.IGNORECASE,
)
_CREDIT_REMAINDER = re.compile(r"còn\s+thiếu\s*(\d+(?:[.,]\d+)?)\s*tín\s*chỉ", re.I)
_GPA_CONCLUSION = re.compile(
    r"(?:\bGPA\b|điểm trung bình(?: chung)?(?: tích lũy)?)\s+"
    r"(?:(?:của\s+(?:bạn|tôi)|tính\s+được)\s+)?(?:là|=|:|đạt)\s*"
    r"(\d+(?:[.,]\d+)?)",
    re.I,
)
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)")
_COMPUTATION_REQUEST = re.compile(
    r"\btính\s+(?:(?:giúp|cho)\s+(?:tôi|mình|em)\s+)?"
    r"(?:gpa\b|điểm\s+trung\s+bình\b|t[ỷỉ]\s+lệ\b|tổng\b|hiệu\b|"
    r"số\b|thời\s+hạn\b|ngưỡng\b|\d)",
    re.IGNORECASE,
)
_COMPUTATION_LOOKUP_PREFIX = re.compile(
    r"(?:cách|công\s+thức|phương\s+pháp|quy\s+tắc|quy\s+trình|"
    r"có\s+cần|không(?:\s+cần)?|được|việc|"
    # T164-R: a passive "được" governs a coordinated "và tính …" ("được ghi bảng điểm và
    # tính GPA thế nào?" asks how it is treated, bench-267).
    r"được(?:\s+[^\s?.!;:,]+){1,4}\s+và)\s*$", re.IGNORECASE,
)
_REMAINDER_REQUEST = re.compile(
    r"\b(?:còn\s+thiếu|cần\s+học\s+thêm)\s+bao\s+nhiêu\b", re.IGNORECASE,
)
_RATIO_REQUEST = re.compile(
    r"\b(?:t[ỷỉ]\s+lệ\s+(?:là\s+)?bao\s+nhiêu|chiếm\s+bao\s+nhiêu\s+phần\s+trăm)\b",
    re.IGNORECASE,
)
_RATIO_OPERANDS = re.compile(
    r"(?<!\w)\d+(?:[.,]\d+)?\b[^?!;\n]{0,80}\b(?:trên|trong)\b"
    r"[^?!;\n]{0,40}(?<!\w)\d+(?:[.,]\d+)?\b", re.IGNORECASE,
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


def _cited_evidence(claim: GroundedClaim, evidence: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
    return tuple(
        evidence[evidence_index(reference.evidence_id, len(evidence))]
        for reference in claim.references
    )


def _has_new_numeric_conclusion(
    question: str, evidence: tuple[Evidence, ...], claims: tuple[GroundedClaim, ...]
) -> bool:
    for claim in claims:
        available = _source_numbers(question, _cited_evidence(claim, evidence))
        for pattern in (_CREDIT_REMAINDER, _GPA_CONCLUSION):
            if any(_normalized_number(match.group(1)) not in available
                   for match in pattern.finditer(claim.text)):
                return True
    return False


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
    """Require a worked step for explicit derivation, not numeric rule application.

    This deliberately does not infer arithmetic from GPA, operand count or a
    legal outcome question. Implicit dependencies remain semantic-verifier work.
    Each request is checked separately so a formula lookup cannot mask a later
    explicit calculation. Operands may come from cited evidence, not the question.
    """
    for match in _COMPUTATION_REQUEST.finditer(question):
        if not _COMPUTATION_LOOKUP_PREFIX.search(question[:match.start()]):
            return True
    return bool(_REMAINDER_REQUEST.search(question)) or bool(
        _RATIO_REQUEST.search(question) and _RATIO_OPERANDS.search(question)
    )


def calculation_issues(
    question: str, evidence: tuple[Evidence, ...], claims: tuple[GroundedClaim, ...],
    *, allow_inline: bool = False, computation_question: str | None = None,
) -> tuple[str, ...]:
    """Check arithmetic only; legal applicability and input types remain semantic checks."""
    try:
        for claim in claims:
            for reference in claim.references:
                evidence_index(reference.evidence_id, len(evidence))
    except OutputConstraintError:
        return ("UNKNOWN_EVIDENCE_LABEL",)
    issues: list[str] = []
    found = False

    for index, claim in enumerate(claims, 1):
        labels = tuple(_CALCULATION_LABEL.finditer(claim.text))
        if not labels:
            continue
        found = True
        if (
            len(labels) != 1
            or (not allow_inline and labels[0].start() != 0)
            or re.search(r"[=≈]", claim.text[:labels[0].start()])
        ):
            issues.append(f"CALCULATION_INVALID_{index}")
            continue
        calculation_text = claim.text[labels[0].end():].strip()
        equation = _EQUATION.match(calculation_text)
        # Only the bounded equation is checked. Never silently accept a second
        # equation in its prose suffix or executable/arithmetic result tails.
        if equation is None or re.search(r"[=≈]", calculation_text[equation.end():]):
            issues.append(f"CALCULATION_INVALID_{index}")
            continue
        cited_evidence = _cited_evidence(claim, evidence)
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
            reported_value = Fraction(Decimal(numerator)) / int(denominator)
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
            unit = " ".join((equation.group("unit") or "").casefold().split())
            conclusion_pattern = None
            if "tín chỉ" in unit and "còn thiếu" in question.casefold():
                conclusion_pattern = _CREDIT_REMAINDER
            elif "gpa" in unit and "gpa" in question.casefold():
                conclusion_pattern = _GPA_CONCLUSION
            if conclusion_pattern is not None:
                conclusion_values = (
                    _normalized_number(match.group(1))
                    for other in claims
                    for match in conclusion_pattern.finditer(other.text)
                )
                if any(value != reported_decimal for value in conclusion_values):
                    issues.append(f"CALCULATION_CONCLUSION_MISMATCH_{index}")

    if (
        not found
        and (
            _needs_visible_calculation(
                question if computation_question is None else computation_question
            )
            or _has_new_numeric_conclusion(question, evidence, claims)
        )
        and not any(
            re.search(r"chưa đủ dữ liệu|không đủ thông tin|chưa thể tính", claim.text, re.I)
            for claim in claims
        )
    ):
        issues.append("CALCULATION_MISSING")
    return tuple(issues)


__all__ = ["calculation_issues"]
