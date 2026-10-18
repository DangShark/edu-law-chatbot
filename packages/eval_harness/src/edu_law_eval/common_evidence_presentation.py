"""Source-bound, heading-only post-retrieval presentation for all comparison methods."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.grounded import SourceLookup

PRESENTATION_POLICY = "canonical-article-heading-fragment-v1"
PRESENTATION_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


class CanonicalHeadingPresentation:
    """No gold/question inputs, body expansion, new units or index mutation.

    Applies to an already-selected context. Added headings count towards the
    byte cap; whole units that no longer fit are omitted without reordering.
    """

    def __init__(self, sources: SourceLookup, *, context_bytes: int = 36000) -> None:
        if context_bytes < 1:
            raise ValueError("Presentation byte budget must be positive")
        self.sources, self.context_bytes = sources, context_bytes

    def present(self, item: Evidence) -> Evidence:
        own = self.sources.resolve(item.node_id)
        if own.document_id != item.document_id:
            raise ValueError("Evidence document differs from canonical source")
        address = re.fullmatch(r"(node:[^:]+:[^:]+:article_(\d+))(?::.*)?", item.node_id)
        if address is None:
            return item
        article = self.sources.resolve(address[1])
        if article.document_id != item.document_id:
            raise ValueError("Heading document differs from evidence document")
        if not article.source_fragments:
            return item
        heading = article.source_fragments[0]
        if not re.match(rf"^Điều\s+{address[2]}\.", heading):
            raise ValueError("Canonical heading fragment has a different article address")
        text = (
            item.text
            if _normalized(heading) in _normalized(item.text)
            else heading + "\n" + item.text
        )
        return item.model_copy(
            update={
                "text": text,
                "page_start": min(item.page_start, article.canonical_page_start),
                "page_end": max(item.page_end, article.canonical_page_start),
            }
        )

    def __call__(self, evidence: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
        selected: list[Evidence] = []
        used = 0
        for item in evidence:
            shown = self.present(item)
            size = len(shown.text.encode("utf-8"))
            if used + size <= self.context_bytes:
                selected.append(shown)
                used += size
        return tuple(selected)
