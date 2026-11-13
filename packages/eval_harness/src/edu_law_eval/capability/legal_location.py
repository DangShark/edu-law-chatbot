"""Legal locations (regulation, Điều, khoản, điểm) shared by gold and parsed citations."""

from __future__ import annotations

import re
from dataclasses import dataclass

DOCUMENT_BY_YEAR: dict[int, str] = {
    2010: "vnu_qd_3079_2010",
    2014: "vnu_qd_5115_2014",
    2022: "vnu_qd_3626_2022",
}
DOCUMENT_BY_NUMBER: dict[str, str] = {
    "3079": "vnu_qd_3079_2010",
    "5115": "vnu_qd_5115_2014",
    "3626": "vnu_qd_3626_2022",
}
_NODE = re.compile(
    r"^node:(?P<doc>vnu_qd_\d+_\d{4}):attached_regulation"
    r"(?::article_(?P<article>\d+))?(?::clause_(?P<clause>\d+))?(?::point_(?P<point>[a-zđ]+))?$"
)


@dataclass(frozen=True, order=True)
class LegalLocation:
    """A location in one regulation; ``None`` at a level means "not specified"."""

    document_id: str
    article: int | None = None
    clause: int | None = None
    point: str | None = None



def location_of_node(node_id: str) -> LegalLocation:
    match = _NODE.match(node_id)
    if match is None or match["article"] is None:
        raise ValueError(f"not a regulation Article/khoản/điểm node: {node_id}")
    return LegalLocation(
        document_id=match["doc"],
        article=int(match["article"]),
        clause=int(match["clause"]) if match["clause"] else None,
        point=_NODE_POINT.get(match["point"], match["point"]) if match["point"] else None,
    )


# Tree node IDs spell điểm "đ" as "dd".
_NODE_POINT = {"dd": "đ"}

