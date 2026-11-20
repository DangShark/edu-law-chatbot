"""ADR-0101: HierarchicalRAG graph-prior fusion, query weights and cross-version correspondence."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from edu_law_rag.retrieval.hierarchical_rag.operators import (
    HierarchicalRAGRankingProfile,
    PaperStyleRetriever,
    QueryRanking,
    RankingSettings,
    prior_rank,
)

OLD, NEW = "vnu_qd_3079_2010", "vnu_qd_3626_2022"
QUESTION = "Điều kiện thay đổi thế nào giữa quy chế 2010 và 2022?"
PRIOR = HierarchicalRAGRankingProfile.GRAPH_PRIOR_V1


def operators(monkeypatch: pytest.MonkeyPatch, ranking: RankingSettings,
              rankings: dict[str, tuple[str, ...]]) -> PaperStyleRetriever:
    records: dict[str, Any] = {}
    for node_id, document in (("old-a", OLD), ("old-b", OLD), ("new-x", NEW), ("new-y", NEW)):
        records[node_id] = {
            "node_id": node_id, "document_id": document, "node_type": "CLAUSE",
            "parent_node_id": None, "source_text": f"Rule {node_id}.",
            "hierarchy_path": [document, node_id], "order": len(records), "provenance": {},
        }
    bundle = {
        "entities": {"p-old": {"type": "PROVISION"}, "p-new": {"type": "PROVISION"}},
        "mapping": {"p-old": {"old-a"}, "p-new": {"new-x"}},
        "edges": [("p-old", "p-new", "CORRESPONDS_TO", {"old-a", "new-x"})],
    }
    embeddings = SimpleNamespace(matrix=lambda collection, ids: np.ones((len(ids), 1)),
                                 manifest={"fixture": True})
    retriever = PaperStyleRetriever(records, set(records), bundle, embeddings, ranking=ranking)

    def rank(query: str, entity_query: str, allowed: set[str], **_: Any) -> QueryRanking:
        families = rankings[query]
        return QueryRanking(
            family_ids=families, dense_scores={f: 1.0 for f in families},
            graph_scores={f: 0.0 for f in families}, skyline_layers={f: 0 for f in families},
            seed_entities=(), scope_entities=(),
        )

    monkeypatch.setattr(retriever, "rank_families", rank)
    return retriever


def run(retriever: PaperStyleRetriever, subqueries: list[str]) -> dict[str, Any]:
    return retriever.retrieve(QUESTION, {"category": "MULTI_HOP", "subqueries": subqueries,
                                         "entities": []}, family_limit=4, context_bytes=10_000)


def test_legacy_settings_are_the_default_and_reject_adr_0101_weights() -> None:
    assert RankingSettings() == RankingSettings(
        profile=HierarchicalRAGRankingProfile.SKYLINE_LEGACY
    )
    with pytest.raises(ValueError):
        RankingSettings(graph_weight=0.25)
    with pytest.raises(ValueError):
        RankingSettings(profile=PRIOR, subquery_weight=-1)
    with pytest.raises(ValueError):
        RankingSettings(profile=PRIOR, question_weight=0)


def test_prior_rank_is_text_first_with_a_bounded_graph_prior() -> None:
    points = {"hub": (1.0, 0.1), "match": (0.0, 0.9), "both": (0.5, 0.7)}
    assert prior_rank(points, 3, 0.0)[0] == ["match", "both", "hub"]
    assert prior_rank(points, 3, 0.5)[0] == ["both", "match", "hub"]
    assert prior_rank(points, 2, 0.0)[1] == {"match": 0, "both": 1}


def test_question_outranks_planner_subquery_when_weighted(monkeypatch: pytest.MonkeyPatch) -> None:
    rankings = {QUESTION: ("old-b", "new-y"), "Phụ": ("old-a", "new-x")}
    legacy = run(operators(monkeypatch, RankingSettings(), rankings), ["Phụ"])
    # Equal weights tie the two queries; ids break the tie.
    assert legacy["rankedFamilyIds"][:2] == ["old-a", "old-b"]
    weighted = run(operators(monkeypatch, RankingSettings(
        profile=PRIOR, subquery_weight=0.25), rankings), ["Phụ"])
    assert weighted["rankedFamilyIds"][:2] == ["old-b", "new-y"]
    assert weighted["config"]["ranking"]["subqueryWeight"] == 0.25
    assert "ranking" not in legacy["config"] and legacy["config"]["skyline"] is True


def test_correspondence_pulls_an_unranked_counterpart_in_a_comparison(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rankings = {QUESTION: ("old-a", "new-y")}
    without = run(operators(monkeypatch, RankingSettings(profile=PRIOR), rankings), [])
    assert "new-x" not in without["rankedFamilyIds"]
    linked = run(operators(monkeypatch, RankingSettings(
        profile=PRIOR, correspondence_weight=0.5), rankings), [])
    assert linked["rankedFamilyIds"] == ["old-a", "new-y", "new-x"]  # 0.5·(1/20) < 1/21
    strong = run(operators(monkeypatch, RankingSettings(
        profile=PRIOR, correspondence_weight=1.0), rankings), [])
    assert strong["rankedFamilyIds"] == ["new-x", "old-a", "new-y"]  # tie broken by id


def test_correspondence_is_inert_outside_multi_regulation_comparisons(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    question = "Theo quy chế 2010, điều kiện là gì?"
    retriever = operators(monkeypatch, RankingSettings(profile=PRIOR, correspondence_weight=1),
                          {question: ("old-a",)})
    result = retriever.retrieve(question, {"category": "SINGLE_HOP", "subqueries": [],
                                           "entities": []}, family_limit=4, context_bytes=10_000)
    assert result["rankedFamilyIds"] == ["old-a"]


def test_graph_pool_keeps_the_text_head_and_appends_graph_found_families() -> None:
    from edu_law_rag.retrieval.hierarchical_rag.operators import pooled_rank

    points = {"text-1": (0.0, 0.9), "text-2": (0.1, 0.8), "graph": (1.0, 0.0)}
    head, _ = prior_rank(points, 2, 0.0)
    pooled, layers = pooled_rank(points, 2, 0.0)
    assert head == ["text-1", "text-2"]
    assert pooled == ["text-1", "text-2", "graph"]
    assert layers["graph"] == 2
    with pytest.raises(ValueError):
        RankingSettings(graph_pool=True)  # legacy profile takes no ADR-0101 option


def test_selected_ranking_config_is_the_graph_pool_on_graph_v2() -> None:
    from pathlib import Path

    from edu_law_rag.retrieval.hierarchical_rag.operators import ranking_bundle_path

    root = Path(__file__).resolve().parents[4]
    settings = RankingSettings.load(root)
    assert settings == RankingSettings(profile=PRIOR, subquery_weight=0.0, graph_pool=True)
    # 26/10: the same graph v2 release re-published on clean-tree-v1-2 (edu-law-rag tree-rebase).
    assert ranking_bundle_path(root).as_posix() == (
        "data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261026")


def test_ranking_bundle_must_stay_under_data_indexes(tmp_path: Any) -> None:
    from edu_law_rag.retrieval.hierarchical_rag.operators import (
        HIERARCHICAL_RAG_RANKING_CONFIG,
        ranking_bundle_path,
    )

    config = tmp_path / HIERARCHICAL_RAG_RANKING_CONFIG
    config.parent.mkdir(parents=True)
    for bad in ("../outside", "data/other/bundle", "/abs/data/indexes/x"):
        config.write_text(f"bundlePath: {bad}\n", encoding="utf-8")
        with pytest.raises(ValueError):
            ranking_bundle_path(tmp_path)
