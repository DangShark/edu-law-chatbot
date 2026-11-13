"""Evidence recall in the context the answer LLM read, the same way for every system.

Systems cut the corpus into different units (clause families, Tree nodes, LightRAG chunks,
RAPTOR leaves and summaries), so IDs are not comparable. A gold evidence counts as found when
every fragment of its authored quote (verbatim from the clean Tree, checked at lock) appears
in the normalized text of the SOURCE units of the same regulation. Model-written DERIVED
units never count. Normalization keeps only letters and digits (NFC, casefold), so
whitespace, punctuation and Markdown differences between pipelines do not matter. Recall is
taken per case over the required evidence (F08/F10) and macro-averaged by the report.

Known limit: 7 gold quotes (6 cases) also occur verbatim elsewhere in the same regulation;
for them a match is not tied to the exact node.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from edu_law_eval.capability.dataset import GoldCase
from edu_law_eval.capability.legal_location import location_of_node
from edu_law_eval.capability.run_contract import ContextUnit, UnitKind

# (name, byte budget); None is the whole final context.
CUTOFFS: tuple[tuple[str, int | None], ...] = (("6KB", 6_000), ("12KB", 12_000), ("FINAL", None))
# Sentence ends split a quote; a numbered label such as "1." does not.
_FRAGMENT_BREAK = re.compile(r"\n+|…|\.\.\.|(?<=[.;:!?])(?<!\b\d\.)(?<!\d\d\.)\s+")


def normalize(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFC", text).casefold() if ch.isalnum())


def quote_fragments(quote: str) -> tuple[str, ...]:
    fragments = (normalize(part) for part in _FRAGMENT_BREAK.split(quote))
    return tuple(fragment for fragment in fragments if fragment)


def prefix(units: Sequence[ContextUnit], budget: int | None) -> Sequence[ContextUnit]:
    """Units in context order up to the budget; a unit that does not fit ends the prefix."""
    if budget is None:
        return units
    used, kept = 0, 0
    for unit in units:
        if used + unit.size > budget:
            break
        used += unit.size
        kept += 1
    return units[:kept]


def evidence_found(quote: str, normalized_context: str) -> bool:
    fragments = quote_fragments(quote)
    return bool(fragments) and all(fragment in normalized_context for fragment in fragments)


@dataclass(frozen=True)
class CutoffCoverage:
    required_total: int
    required_found: tuple[str, ...]
    acceptable_found: tuple[str, ...]

    @property
    def recall(self) -> float | None:
        if not self.required_total:
            return None
        return len(self.required_found) / self.required_total

    @property
    def all_found(self) -> bool | None:
        if not self.required_total:
            return None
        return len(self.required_found) == self.required_total


def source_text_by_document(units: Sequence[ContextUnit]) -> dict[str, str]:
    """Normalized SOURCE text per regulation, in context order."""
    texts: dict[str, list[str]] = {}
    for unit in units:
        if unit.kind is UnitKind.SOURCE:
            for document_id in unit.document_ids:
                texts.setdefault(document_id, []).append(normalize(unit.text))
    return {document_id: "".join(parts) for document_id, parts in texts.items()}


def coverage(gold: GoldCase, units: Sequence[ContextUnit]) -> dict[str, CutoffCoverage]:
    result = {}
    for name, budget in CUTOFFS:
        by_document = source_text_by_document(prefix(units, budget))

        def found(evidence_id: str, by_document: dict[str, str] = by_document) -> bool:
            item = gold.evidence(evidence_id)
            context = by_document.get(location_of_node(item.nodeId).document_id, "")
            return evidence_found(item.quote, context)

        result[name] = CutoffCoverage(
            required_total=len(gold.required_evidence_ids),
            required_found=tuple(i for i in gold.required_evidence_ids if found(i)),
            acceptable_found=tuple(i for i in gold.acceptable_evidence_ids if found(i)),
        )
    return result
