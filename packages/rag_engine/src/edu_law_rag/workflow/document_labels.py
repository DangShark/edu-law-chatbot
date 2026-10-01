"""Trusted display labels for the three locked regulation documents."""

from __future__ import annotations

_DOCUMENT_YEARS = {
    "vnu_qd_3079_2010": 2010,
    "vnu_qd_5115_2014": 2014,
    "vnu_qd_3626_2022": 2022,
}


def document_display_name(document_id: str, document_number: str) -> str:
    """Return a readable label without guessing metadata for unknown documents."""
    year = _DOCUMENT_YEARS.get(document_id)
    if year is None:
        return document_number
    if str(year) in document_number:
        return f"Quy chế {document_number}"
    return f"Quy chế {document_number} ({year})"


def document_year(document_id: str) -> int | None:
    return _DOCUMENT_YEARS.get(document_id)


__all__ = ["document_display_name", "document_year"]
