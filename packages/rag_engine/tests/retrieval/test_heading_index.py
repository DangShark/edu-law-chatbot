"""T163F C: dense lookup over Tree Article headings, never provision text (0 LLM)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from bookindex_fixture import NEW, OLD, build_index, nid
from edu_law_rag.retrieval.hierarchical_rag.heading_index import HeadingIndex

AXES = ("Điều kiện tốt nghiệp", "Học lại", "Nghỉ học tạm thời")


def embed(texts: Sequence[str]) -> list[list[float]]:
    return [[1.0 if axis in text else 0.0 for axis in AXES] + [0.1] for text in texts]


def heading_index() -> HeadingIndex:
    def query_vector(text: str) -> Any:
        return np.asarray(embed([text])[0])

    return HeadingIndex(build_index(), embed, query_vector, top_k=1, floor=0.5)


def test_an_article_is_represented_by_its_heading_and_chapter_only() -> None:
    index = heading_index()
    assert index.texts[nid(NEW, "article_11")] == "Học lại. Chương II HỌC TẬP"
    assert "Sinh viên" not in " ".join(index.texts.values())  # no provision text


def test_nearest_articles_are_found_per_asked_regulation() -> None:
    index = heading_index()
    assert index.nearest(["Học lại"], (NEW,)) == [nid(NEW, "article_11")]
    assert set(index.nearest(["Học lại"], (NEW, OLD))) == {
        nid(NEW, "article_11"), nid(OLD, "article_11")}
    assert index.nearest(["thời tiết"], (NEW,)) == []  # below the floor
    assert index.nearest(["Học lại " + "từ " * 20], (NEW,)) == []  # long phrases are skipped
