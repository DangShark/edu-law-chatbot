from pathlib import Path

from edu_law_eval.legacy_retrieval.hierarchical.tree_expansion import (
    TreeExpansionConfig,
    TreeOperator,
    load_tree_expander,
)

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)
CONFIG_PATH = REPO_ROOT / "configs/retrieval/tree-expansion-v1.yaml"


def test_tree_expansion_derives_parent_children_and_siblings_from_clean_tree() -> None:
    expander = load_tree_expander(
        config_path=CONFIG_PATH,
        repository_root=REPO_ROOT,
    )
    article = "node:vnu_qd_3626_2022:attached_regulation:article_23"
    clause_two = article + ":clause_2"

    parent = expander.expand((clause_two,), (TreeOperator.PARENT,))
    children = expander.expand((article,), (TreeOperator.CHILDREN,))
    siblings = expander.expand((clause_two,), (TreeOperator.SIBLINGS,))

    assert parent.expanded_node_ids == (article,)
    assert all(node_id.startswith(article + ":clause_") for node_id in children.expanded_node_ids)
    assert clause_two not in siblings.expanded_node_ids
    assert article + ":clause_1" in siblings.expanded_node_ids
    assert article + ":clause_3" in siblings.expanded_node_ids
    assert parent.hits[0].traces[0].operator is TreeOperator.PARENT


def test_referenced_nodes_only_follow_reviewed_refers_to_edges() -> None:
    expander = load_tree_expander(
        config_path=CONFIG_PATH,
        repository_root=REPO_ROOT,
    )
    source = "node:vnu_qd_3626_2022:attached_regulation:article_29:clause_3"

    result = expander.expand((source,), (TreeOperator.REFERENCED_NODES,))

    assert "node:vnu_qd_3626_2022:attached_regulation:article_24" in result.expanded_node_ids
    reference = next(
        hit
        for hit in result.hits
        if hit.node_id == "node:vnu_qd_3626_2022:attached_regulation:article_24"
    )
    assert reference.traces[0].relation_id == "relation:refers_to:31c7a8d4a37a3c3cc4725c5b"
    assert reference.traces[0].supporting_node_ids == (f"{source}:point_b",)


def test_tree_expansion_caps_fan_out_and_reports_truncation() -> None:
    config = TreeExpansionConfig(
        clean_tree_path=Path("output/archives/legacy-processed/clean-tree.json"),
        graph_path=Path("output/archives/legacy-processed/clean-graph.json"),
        mapping_path=Path("output/archives/legacy-processed/entity-tree-mapping.json"),
        children_limit=10,
        siblings_limit=10,
        referenced_limit=10,
        max_expanded_nodes=2,
    )
    expander = load_tree_expander(
        config=config,
        repository_root=REPO_ROOT,
    )

    result = expander.expand(
        ("node:vnu_qd_3626_2022:attached_regulation:article_23",),
        (TreeOperator.CHILDREN,),
    )

    assert len(result.hits) == 2
    assert result.was_truncated is True
    assert result.limit_reason == "NODE_LIMIT"


def test_tree_expansion_rejects_unknown_nodes_and_duplicate_operators() -> None:
    expander = load_tree_expander(
        config_path=CONFIG_PATH,
        repository_root=REPO_ROOT,
    )

    try:
        expander.expand(("node:missing",), (TreeOperator.PARENT,))
    except ValueError as exc:
        assert "unknown clean Tree node" in str(exc)
    else:
        raise AssertionError("unknown Tree nodes must fail closed")

    try:
        expander.expand(
            ("node:vnu_qd_3626_2022:attached_regulation:article_23",),
            (TreeOperator.PARENT, TreeOperator.PARENT),
        )
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("duplicate tree operators must fail closed")
