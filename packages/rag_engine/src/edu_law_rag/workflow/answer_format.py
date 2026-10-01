"""Render verified grounded claims with compact evidence labels."""

from __future__ import annotations

from edu_law_rag.workflow.contracts import Citation
from edu_law_rag.workflow.document_labels import document_display_name, document_year
from edu_law_rag.workflow.grounded import GroundedClaim, GroundedSection, GroundedSectionStatus


def _complete_document_mentions(text: str, citations: tuple[Citation, ...]) -> str:
    rendered = text
    for citation in citations:
        year = document_year(citation.document_id)
        if year is None or f"{citation.document_number} ({year})" in rendered:
            continue
        rendered = rendered.replace(
            f"Quy chế {citation.document_number}",
            document_display_name(citation.document_id, citation.document_number),
        )
    return rendered


def render_grounded_answer(
    claims: tuple[GroundedClaim, ...], citations: tuple[Citation, ...]
) -> str:
    """Preserve verified prose/order and add only compact labels used by the UI."""
    citation_by_reference = {
        (citation.evidence_id, citation.node_id): citation for citation in citations
    }
    paragraphs: list[str] = []

    for claim in claims:
        keys = dict.fromkeys((ref.evidence_id, ref.node_id) for ref in claim.references)
        referenced = tuple(citation_by_reference[key] for key in keys)
        evidence_ids = tuple(dict.fromkeys(item.evidence_id for item in referenced))
        suffix = " ".join(f"[{evidence_id}]" for evidence_id in evidence_ids)
        text = _complete_document_mentions(claim.text, referenced)
        paragraphs.append(f"{text} {suffix}")
    return "\n\n".join(paragraphs)


def render_grounded_sections(
    sections: tuple[GroundedSection, ...], citations: tuple[Citation, ...]
) -> str:
    """Render one or more verified question parts without duplicating source metadata."""
    multiple = len(sections) > 1
    rendered: list[str] = []
    for index, section in enumerate(sections, 1):
        if section.status is GroundedSectionStatus.INSUFFICIENT_EVIDENCE:
            text = f"Chưa đủ căn cứ: {section.missing_information}"
        else:
            text = render_grounded_answer(section.claims, citations)
        rendered.append(f"{index}. {text}" if multiple else text)
    return "\n\n".join(rendered)


__all__ = ["document_display_name", "render_grounded_answer", "render_grounded_sections"]
