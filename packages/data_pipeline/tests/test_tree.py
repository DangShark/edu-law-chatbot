import pytest
from edu_law_data.schemas import ExtractionMethod
from edu_law_data.segmentation import PageSource, parse_legal_markdown
from edu_law_data.tree import TreeValidationError, validate_tree
from test_segmentation import DOCUMENT_ID, SUPPORT_PATH, _markdown


def _document():  # type: ignore[no-untyped-def]
    sources = {
        1: PageSource(canonical_page=1, extraction_method=ExtractionMethod.QWEN_VL),
        2: PageSource(
            canonical_page=2,
            extraction_method=ExtractionMethod.SUPPORT_TEXT,
            support_page=1,
        ),
        3: PageSource(
            canonical_page=3,
            extraction_method=ExtractionMethod.SUPPORT_TEXT,
            support_page=2,
        ),
    }
    return parse_legal_markdown(
        _markdown(),
        page_sources=sources,
        support_path=SUPPORT_PATH,
        support_sha256="b" * 64,
    )


def test_tree_validator_rejects_orphan_and_cycle() -> None:
    document = _document()
    nodes = list(document.nodes)
    article_index = next(
        index
        for index, node in enumerate(nodes)
        if node.node_id.endswith(":attached_regulation:article_1")
    )
    orphan = nodes[article_index].model_copy(
        update={"parent_node_id": f"node:{DOCUMENT_ID}:missing"}
    )
    nodes[article_index] = orphan

    with pytest.raises(TreeValidationError, match="orphan"):
        validate_tree(document.model_copy(update={"nodes": tuple(nodes)}))

    nodes = list(document.nodes)
    decision_index = next(
        index for index, node in enumerate(nodes) if node.node_id.endswith(":decision_body")
    )
    nodes[decision_index] = nodes[decision_index].model_copy(
        update={"parent_node_id": nodes[decision_index].node_id}
    )
    with pytest.raises(TreeValidationError, match="cycle"):
        validate_tree(document.model_copy(update={"nodes": tuple(nodes)}))


def test_tree_validator_rejects_duplicate_sibling_order() -> None:
    document = _document()
    nodes = list(document.nodes)
    point_indexes = [
        index for index, node in enumerate(nodes) if node.node_id.endswith((":point_a", ":point_b"))
    ]
    nodes[point_indexes[1]] = nodes[point_indexes[1]].model_copy(
        update={"order": nodes[point_indexes[0]].order}
    )

    with pytest.raises(TreeValidationError, match="duplicate sibling order"):
        validate_tree(document.model_copy(update={"nodes": tuple(nodes)}))
