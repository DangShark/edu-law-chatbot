"""Citations parsed from what the user saw, with one parser for every system.

Handles the two Vietnamese orders: "Quy chế 2014, Điều 20, khoản 1, điểm a" (Điều first)
and "điểm a khoản 1 Điều 20 của Quy chế 2014" (điểm first), number lists ("khoản 1, 2 và 3"),
and naming the regulation by year or by decision number (3079/5115/3626). A citation without
a regulation takes the last regulation named before it; if none was named and the case uses
one regulation, it takes that one; otherwise it stays unresolved and may match any regulation
of the case.

User decision 14/11/2026 (F31.3): a provision named only to say it does not apply ("Điều 45 về
xếp loại học lực không áp dụng ở đây", "không áp dụng Điều 45") is marked ``negated``. The scorer
does not hold it to the "in the retrieved context" check, but it must still exist in the tree.
The phrases are fixed here, written from the wording, not tuned on any benchmark answer.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from edu_law_eval.capability.dataset import GoldCase
from edu_law_eval.capability.legal_location import (
    DOCUMENT_BY_NUMBER,
    DOCUMENT_BY_YEAR,
    LegalLocation,
    location_of_node,
)

_LIST = r"(?:\s*(?:,|và|hoặc)\s*{item})*"
_NUM = r"\d{1,3}"
_LETTER = r"[a-zđ](?![\w])"
_TOKEN = re.compile(
    r"(?P<reg>quy\s+chế[^\n.;,|]{0,40}?(?P<year>2010|2014|2022)"
    r"|(?:văn\s+)?bản\s+(?:năm\s+)?(?P<short>2010|2014|2022)"  # "bản 2022"
    r"|\|[ \t]*(?P<cell>2010|2014|2022)[ \t]*(?=\|))"  # a table cell holding only the year
    r"|(?P<qd>(?P<number>3079|5115|3626)\s*/\s*q[đd])"
    rf"|(?P<art>điều\s+(?P<arts>{_NUM}{_LIST.format(item=_NUM)}))(?![\d/])"
    rf"|(?P<cl>khoản\s+(?P<cls>{_NUM}{_LIST.format(item=_NUM)}))(?![\d/])"
    rf"|(?P<pt>điểm\s+(?P<pts>{_LETTER}{_LIST.format(item=_LETTER)}))",
    re.IGNORECASE,
)
# Separators allowed inside one citation chain; a line break or ";" always ends the chain.
# F61.7 (user 03/12/2026): Markdown emphasis markers (* and _) are separators too, so
# "**Điều 29, Khoản 2** của Quy chế 3079" stays one citation of 3079.
_JOINER = re.compile(
    r"^[ \t,:()\[\]\-–—*_]*(?:(?:của|thuộc|tại|theo|trong|và)[ \t,:()\[\]\-–—*_]*)*$",
    re.IGNORECASE)
_SPLIT = re.compile(r"\s*(?:,|và|hoặc)\s*", re.IGNORECASE)
# F31.3: the provision itself is declared not applicable, within the same clause.
_NOT_APPLICABLE = r"không\s+(?:được\s+)?(?:áp\s+dụng|thuộc\s+phạm\s+vi|liên\s+quan)"
_NEGATED_AFTER = re.compile(rf"^[^.,;:\n]{{0,60}}?{_NOT_APPLICABLE}", re.IGNORECASE)
_NEGATED_BEFORE = re.compile(rf"{_NOT_APPLICABLE}[^.,;:\n]{{0,30}}$", re.IGNORECASE)


@dataclass(frozen=True)
class _Token:
    kind: str
    values: tuple[str, ...]
    start: int
    end: int


def _tokens(text: str) -> list[_Token]:
    tokens = []
    for match in _TOKEN.finditer(text):
        if match["reg"]:
            year = match["year"] or match["short"] or match["cell"]
            tokens.append(_Token("doc", (DOCUMENT_BY_YEAR[int(year)],), *match.span()))
        elif match["qd"]:
            tokens.append(_Token("doc", (DOCUMENT_BY_NUMBER[match["number"]],), *match.span()))
        else:
            kind = "art" if match["art"] else "cl" if match["cl"] else "pt"
            raw = match["arts"] or match["cls"] or match["pts"]
            values = tuple(v.lower() for v in _SPLIT.split(raw.strip()) if v)
            tokens.append(_Token(kind, values, *match.span()))
    return tokens


def _chains(text: str, tokens: list[_Token]) -> list[list[_Token]]:
    chains: list[list[_Token]] = []
    for token in tokens:
        if chains and _JOINER.match(text[chains[-1][-1].end:token.start]):
            chains[-1].append(token)
        else:
            chains.append([token])
    return chains


def _segments(chain: list[_Token]) -> list[tuple[list[str], list[_Token]]]:
    """Split a chain at regulation names.

    "Quy chế 2010, Điều 29; Quy chế 2014, Điều 21": a name opens the citations after it.
    "Điều 29 Quy chế 2010, Điều 21 Quy chế 2014": a name closes the citations before it.
    """
    segments: list[tuple[list[str], list[_Token]]] = []
    if chain[0].kind == "doc":
        for token in chain:
            if token.kind == "doc":
                segments.append(([token.values[0]], []))
            else:
                segments[-1][1].append(token)
        return segments
    current: list[_Token] = []
    for token in chain:
        if token.kind == "doc":
            if current:
                segments.append(([token.values[0]], current))
                current = []
            elif segments:
                segments[-1][0].append(token.values[0])
        else:
            current.append(token)
    if current:
        segments.append(([], current))
    return segments


def _most_specific(
    triples: list[tuple[int, int | None, str | None]],
) -> list[tuple[int, int | None, str | None]]:
    """Drop a triple when the same chain also names something inside it."""
    def inside(child: tuple[int, int | None, str | None],
               parent: tuple[int, int | None, str | None]) -> bool:
        return child != parent and child[0] == parent[0] and (
            (parent[1] is None and (child[1] is not None or child[2] is not None))
            or (parent[1] == child[1] and parent[2] is None and child[2] is not None))
    unique = list(dict.fromkeys(triples))
    return [t for t in unique if not any(inside(other, t) for other in unique)]


def _bind(chain: list[_Token]) -> list[tuple[int, int | None, str | None]]:
    """(Điều, khoản, điểm) triples of one chain, most specific only."""
    return _most_specific(_bind_all(chain))


def _bind_all(chain: list[_Token]) -> list[tuple[int, int | None, str | None]]:
    body = [t for t in chain if t.kind != "doc"]
    if not any(t.kind == "art" for t in body):
        return []
    result: list[tuple[int, int | None, str | None]] = []
    if body[0].kind == "art":  # Điều first: later khoản/điểm refine the last Điều
        articles: list[int] = []
        clauses: list[int | None] = [None]
        for index, token in enumerate(body):
            rest = body[index:]
            if token.kind == "pt" and len(rest) > 1 and rest[1].kind == "cl" and any(
                    t.kind == "art" for t in rest):
                # "Điều 22 khoản 2 và điểm b khoản 2 Điều 16": the rest is điểm-first.
                return result + _bind_point_first(rest)
            if token.kind == "art":
                articles, clauses = [int(v) for v in token.values], [None]
                result.extend((a, None, None) for a in articles)
            elif token.kind == "cl":
                clauses = [int(v) for v in token.values]
                result.extend((a, c, None) for a in articles for c in clauses)
            else:
                result.extend((a, c, p) for a in articles for c in clauses for p in token.values)
        return result
    return _bind_point_first(body)


def _bind_point_first(body: list[_Token]) -> list[tuple[int, int | None, str | None]]:
    result: list[tuple[int, int | None, str | None]] = []
    points: tuple[str, ...] = ()
    clause_values: list[int] = []
    for token in body:  # điểm first: everything binds to the next Điều
        if token.kind == "pt":
            points = token.values
        elif token.kind == "cl":
            clause_values = [int(v) for v in token.values]
        else:
            for article in (int(v) for v in token.values):
                if clause_values and points:
                    result.extend((article, c, p) for c in clause_values for p in points)
                elif clause_values:
                    result.extend((article, c, None) for c in clause_values)
                elif points:
                    result.extend((article, None, p) for p in points)
                else:
                    result.append((article, None, None))
            points, clause_values = (), []
    return result


def _negated(text: str, chain: list[_Token], tokens: list[_Token]) -> bool:
    """The chain is followed or preceded, in the same clause, by "không (được) áp dụng",
    "không thuộc phạm vi" or "không liên quan", with no other citation in between."""
    later = [t.start for t in tokens if t.start >= chain[-1].end]
    after = text[chain[-1].end:later[0] if later else len(text)]
    earlier = [t.end for t in tokens if t.end <= chain[0].start]
    before = text[earlier[-1] if earlier else 0:chain[0].start]
    return bool(_NEGATED_AFTER.match(after) or _NEGATED_BEFORE.search(before))


@dataclass(frozen=True)
class ParsedCitation:
    location: LegalLocation | None  # None document_id when unresolved
    article: int
    clause: int | None
    point: str | None
    negated: bool = False  # F31.3: named only to say it does not apply

    def candidates(self, case_documents: Iterable[str]) -> list[LegalLocation]:
        if self.location is not None:
            return [self.location]
        return [LegalLocation(d, self.article, self.clause, self.point) for d in case_documents]


def parse_citations(text: str, case_documents: tuple[str, ...]) -> tuple[ParsedCitation, ...]:
    tokens = _tokens(text)
    found: dict[tuple[str | None, int, int | None, str | None], ParsedCitation] = {}
    last_document: str | None = None
    for chain in _chains(text, tokens):
        negated = _negated(text, chain, tokens)
        for documents, segment in _segments(chain):
            if documents:
                document: str | None = documents[-1]
                last_document = document
            elif last_document is not None:
                document = last_document
            elif len(case_documents) == 1:
                document = case_documents[0]
            else:
                document = None
            for article, clause, point in _bind(segment):
                location = (LegalLocation(document, article, clause, point)
                            if document is not None else None)
                key = (document, article, clause, point)
                if key not in found or (found[key].negated and not negated):
                    # Cited for real anywhere in the answer: it is a citation.
                    found[key] = ParsedCitation(location, article, clause, point, negated)
    return tuple(found.values())


def case_documents(gold: GoldCase) -> tuple[str, ...]:
    """Regulations a case uses: its evidence, or for T9/A0 its nearest provisions."""
    nodes = [e.nodeId for e in gold.evidence_items]
    if gold.insufficient:
        nodes += list(gold.nearest_node_ids)
    return tuple(sorted({location_of_node(n).document_id for n in nodes}))
