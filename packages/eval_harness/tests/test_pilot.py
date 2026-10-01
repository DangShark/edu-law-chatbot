from edu_law_eval.pilot import PilotVariantResult, evidence_recall_at_k, select_variant


def test_evidence_recall_does_not_treat_one_child_as_the_whole_article() -> None:
    recall = evidence_recall_at_k(
        retrieved_node_ids=(
            "node:vnu_qd_3626_2022:attached_regulation:article_23:clause_1",
            "node:other",
        ),
        required_node_ids=("node:vnu_qd_3626_2022:attached_regulation:article_23",),
        k=2,
    )

    assert recall == 0.0


def test_evidence_recall_counts_only_explicit_aggregate_coverage() -> None:
    assert (
        evidence_recall_at_k(
            retrieved_node_ids=("article",),
            required_node_ids=("clause2", "clause3"),
            k=1,
            coverage_by_node={"article": ("article", "clause2")},
        )
        == 0.5
    )


def test_reciprocal_rank_uses_acceptable_evidence_without_inflating_recall() -> None:
    from edu_law_eval.pilot import evidence_reciprocal_rank

    assert evidence_reciprocal_rank(("other", "alternative"), ("required", "alternative")) == 0.5
    assert (
        evidence_recall_at_k(
            retrieved_node_ids=("alternative",),
            required_node_ids=("required",),
            k=1,
        )
        == 0
    )


def test_pilot_selects_quality_before_latency_and_complexity() -> None:
    selected = select_variant(
        (
            PilotVariantResult(
                name="dense",
                recall_at_5=0.7,
                mean_reciprocal_rank=0.6,
                median_latency_ms=5,
                complexity_rank=1,
            ),
            PilotVariantResult(
                name="hybrid",
                recall_at_5=0.9,
                mean_reciprocal_rank=0.7,
                median_latency_ms=12,
                complexity_rank=2,
            ),
        )
    )

    assert selected == "hybrid"


def test_pilot_can_require_a_hybrid_dense_lexical_variant() -> None:
    results = (
        PilotVariantResult(
            name="article_only_lexical",
            recall_at_5=0.95,
            mean_reciprocal_rank=0.8,
            median_latency_ms=2,
            complexity_rank=1,
        ),
        PilotVariantResult(
            name="article_only_hybrid_rrf",
            recall_at_5=0.9,
            mean_reciprocal_rank=0.75,
            median_latency_ms=10,
            complexity_rank=3,
        ),
    )

    assert select_variant(results) == "article_only_lexical"
    assert select_variant(results, required_name_fragment="hybrid") == ("article_only_hybrid_rrf")
