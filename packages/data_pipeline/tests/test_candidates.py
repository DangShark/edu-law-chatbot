from pathlib import Path

from edu_law_data.candidates import build_tree_candidates
from edu_law_data.normalization import normalize_legal_node_text
from edu_law_data.schemas import NodeType, ReviewStatus

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_builds_deterministic_valid_candidates_for_the_locked_corpus(tmp_path: Path) -> None:
    candidate_path = tmp_path / "candidate-tree.json"
    report_path = tmp_path / "tree-candidate-validation.json"

    first = build_tree_candidates(
        interim_dir=REPO_ROOT / "data/interim_markdown",
        candidate_path=candidate_path,
        report_path=report_path,
    )
    first_bytes = candidate_path.read_bytes()
    second = build_tree_candidates(
        interim_dir=REPO_ROOT / "data/interim_markdown",
        candidate_path=candidate_path,
        report_path=report_path,
    )

    assert len(first.documents) == 3
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert candidate_path.read_bytes() == first_bytes
    assert report_path.is_file()
    assert all(
        node.review_status is ReviewStatus.UNREVIEWED
        for document in first.documents
        for node in document.nodes
    )
    assert all(
        normalize_legal_node_text(node.normalized_text) == node.normalized_text
        for document in first.documents
        for node in document.nodes
    )
    for document in first.documents:
        source = "\n".join(node.source_text for node in document.nodes)
        normalized = "\n".join(node.normalized_text for node in document.nodes)
        assert source.count("|") == normalized.count("|")
        assert source.count("$$") == normalized.count("$$")
    article_counts = {
        document.document_id: sum(
            node.node_type is NodeType.ARTICLE for node in document.nodes
        )
        for document in first.documents
    }
    assert article_counts == {
        "vnu_qd_3079_2010": 60,
        "vnu_qd_5115_2014": 50,
        "vnu_qd_3626_2022": 54,
    }
