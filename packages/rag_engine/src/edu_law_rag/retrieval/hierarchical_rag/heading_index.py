"""Dense lookup over the Tree's Article headings (T163F C, user 25/10).

The text-free Hierarchical branch (ADR-0115) never searches the regulation text; Article
headings are Tree nodes ("Điều 29. Chuyển trường", under "Chương IV Tổ chức đào tạo"), the
table of contents a reader scans. Each Article is represented by its heading and its Chapter's
heading only — never its provisions — and embedded with the pinned serving encoder. The short
planner phrases (question, subqueries, entities) find their nearest Articles; those Articles
join Qwen's choice as anchors with reserved seats in the pool (:mod:`graph_anchors`), so one
Qwen choice that misses no longer decides alone (held-out: "Chuyển trường" chosen 0 of 4 times).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex

TOP_K = 2
MIN_SIMILARITY = 0.5
SHORT_PHRASE_WORDS = 16

Embed = Callable[[Sequence[str]], Sequence[Sequence[float]]]


class HeadingIndex:
    def __init__(self, index: BookIndex, embed: Embed, query_vector: Callable[[str], Any],
                 *, top_k: int = TOP_K, floor: float = MIN_SIMILARITY) -> None:
        self.index = index
        self.query_vector = query_vector
        self.top_k, self.floor = top_k, floor
        tree = index.tree
        self.articles = sorted(n for n, node in tree.nodes.items() if node.node_type == "ARTICLE")
        self.texts = {a: self.representation(a) for a in self.articles}
        matrix: Any = np.asarray(embed([self.texts[a] for a in self.articles]), dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        if matrix.ndim != 2 or not np.isfinite(matrix).all() or (norms <= 0).any():
            raise ValueError("Heading embeddings must be finite and non-zero")
        self.matrix = matrix / norms

    def representation(self, article: str) -> str:
        """"Chuyển trường. Chương IV Tổ chức đào tạo": the heading without its number, then
        its Chapter's heading (Tree structure only)."""
        tree = self.index.tree
        heading = tree.heading(article).split(".", 1)[-1].strip()
        chapter = self.index.ancestor(article, "CHAPTER")
        if chapter is None:
            return heading
        return f"{heading}. {' '.join(tree.heading(chapter).replace('*', ' ').split())}"

    def nearest(self, phrases: Sequence[str], documents: Sequence[str]) -> list[str]:
        """Articles of ``documents`` nearest to each short phrase, phrase by phrase."""
        wanted = set(documents)
        rows = [i for i, a in enumerate(self.articles)
                if not wanted or self.index.tree.nodes[a].document_id in wanted]
        found: list[str] = []
        for phrase in phrases:
            if not phrase.strip() or len(phrase.split()) > SHORT_PHRASE_WORDS:
                continue
            vector: Any = np.asarray(self.query_vector(phrase), dtype=np.float32)
            similarity = self.matrix[rows] @ (vector / np.linalg.norm(vector))
            # Per regulation: a comparison question needs the Article of every regulation.
            by_document: dict[str, list[tuple[float, str]]] = {}
            for row, score in zip(rows, similarity, strict=True):
                article = self.articles[row]
                by_document.setdefault(self.index.tree.nodes[article].document_id, []).append(
                    (float(score), article))
            for pairs in by_document.values():
                pairs.sort(key=lambda pair: (-pair[0], pair[1]))
                found += [a for score, a in pairs[:self.top_k] if score >= self.floor]
        return list(dict.fromkeys(found))
