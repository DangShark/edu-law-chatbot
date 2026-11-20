"""T163F 1a: Qwen chooses Articles from the table of contents (ADR-0115), 0 LLM."""

from __future__ import annotations

import asyncio
import json

from bookindex_fixture import NEW, OLD, build_index, nid
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.hierarchical_rag.article_selection import ArticleSelector
from edu_law_rag.retrieval.hierarchical_rag.concept_selection import SelectionStatus


def test_the_offer_shows_titles_and_graph_concepts_grouped_by_regulation_and_chapter() -> None:
    codes, toc = ArticleSelector(FakeJsonChatProvider(model="q", responses=()),
                                 build_index()).offer((NEW,))
    assert codes == {"D1": nid(NEW, "article_10"), "D2": nid(NEW, "article_11"),
                     "D3": nid(NEW, "article_12")}
    assert [(g["regulation"], g["chapter"], [a["id"] for a in g["articles"]]) for g in toc] == [
        ("2022", "Chương I TỐT NGHIỆP", ["D1"]), ("2022", "Chương II HỌC TẬP", ["D2", "D3"])]
    assert toc[1]["articles"][0]["concepts"] == ["học lại", "điểm F"]
    assert toc[1]["articles"][1]["concepts"] == []  # no rule card annotates Article 12
    # Titles and concept names only: no Clause text reaches the prompt.
    assert "Sinh viên" not in json.dumps(toc, ensure_ascii=False)


class Recording(FakeJsonChatProvider):
    schemas: list[object]

    async def complete_json(self, messages):  # type: ignore[no-untyped-def]
        self.schemas.append(current_output_schema())
        return await super().complete_json(messages)


def test_the_choice_maps_codes_back_and_the_graph_closes_it_over_versions() -> None:
    provider = Recording(model="q", responses=(json.dumps({"articles": ["D5", "D1"]}),))
    provider.schemas = []
    selector = ArticleSelector(provider, build_index())
    chosen = asyncio.run(selector.select("Học lại?", {"subqueries": ["học lại"]}, (OLD, NEW)))
    # D5 = Article 11 of 2022, D1 = Article 10 of 2014; Article 10 clause 1 is aligned across
    # the two regulations, so the choice gains Article 10 of 2022 after Qwen's own picks.
    assert chosen == ([nid(NEW, "article_11"), nid(OLD, "article_10"), nid(NEW, "article_10")],
                      SelectionStatus.CHOSEN)
    assert provider.schemas[0]["properties"]["articles"]["maxItems"] == 8  # type: ignore[index]


def test_bad_output_falls_back_to_the_deterministic_link() -> None:
    bad = ArticleSelector(FakeJsonChatProvider(model="q", responses=(
        "x", json.dumps({"articles": ["D9"]}))), build_index())
    assert asyncio.run(bad.select("q", {}, (NEW, OLD))) == ([], SelectionStatus.FALLBACK)


def test_main_concepts_put_what_the_heading_names_first() -> None:
    index = build_index()
    article = nid(NEW, "article_11")
    rarest = ArticleSelector(FakeJsonChatProvider(model="q", responses=()), index)
    main = ArticleSelector(FakeJsonChatProvider(model="q", responses=()), index,
                           main_concepts=True, headings={article: ("grade_f",)})
    assert rarest._concepts[article] == ["học lại", "điểm F"]  # equal counts: by label
    assert main._concepts[article] == ["điểm F", "học lại"]
