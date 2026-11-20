"""Paper's Extract operator for BookIndex v3 (ADR-0109): link query text to LRG concepts.

Labels and aliases of non-``STOP`` concepts are matched on word boundaries after NFC/casefold
normalization. Overlapping matches keep the longest term, so "điểm" inside "điểm trung bình
chung tích lũy" does not add a second, vaguer concept. The result is deterministic and never
depends on evaluation data.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from edu_law_rag.retrieval.rule_graph.contracts import Concept, normalize_term

MIN_TERM_CHARACTERS = 3


@dataclass(frozen=True)
class ConceptLink:
    concept_id: str
    term: str
    source: str  # QUESTION or ENTITY


class ConceptLinker:
    def __init__(self, concepts: Iterable[Concept]) -> None:
        terms: dict[str, str] = {}
        for concept in sorted(concepts, key=lambda item: item.concept_id):
            if concept.stop:
                continue
            for term in (concept.label, *concept.aliases):
                key = normalize_term(term)
                if len(key) >= MIN_TERM_CHARACTERS:
                    terms.setdefault(key, concept.concept_id)
        # Longest terms first so the regex alternation also prefers them.
        ordered = sorted(terms, key=lambda key: (-len(key), key))
        self._concept_of = terms
        self._pattern = (
            re.compile(r"(?<!\w)(" + "|".join(re.escape(key) for key in ordered) + r")(?!\w)")
            if ordered else None
        )

    def _spans(self, text: str) -> list[tuple[int, int, str]]:
        if self._pattern is None:
            return []
        normalized = normalize_term(text)
        found: list[tuple[int, int, str]] = []
        # Overlapping scan: a shorter term may start inside a longer one.
        for start in range(len(normalized)):
            match = self._pattern.match(normalized, start)
            if match is not None:
                found.append((match.start(), match.end(), match.group(1)))
        accepted: list[tuple[int, int, str]] = []
        for start, end, term in sorted(found, key=lambda item: (-(item[1] - item[0]), item[0])):
            if all(end <= left or start >= right for left, right, _ in accepted):
                accepted.append((start, end, term))
        return sorted(accepted)

    def link(self, question: str, entities: Sequence[str] = ()) -> tuple[ConceptLink, ...]:
        """Concepts in first-mention order: the question first, then planner entities."""
        links: list[ConceptLink] = []
        seen: set[str] = set()
        for source, texts in (("QUESTION", (question,)), ("ENTITY", tuple(entities))):
            for text in texts:
                for _, _, term in self._spans(text):
                    concept_id = self._concept_of[term]
                    if concept_id not in seen:
                        seen.add(concept_id)
                        links.append(ConceptLink(concept_id, term, source))
        return tuple(links)
