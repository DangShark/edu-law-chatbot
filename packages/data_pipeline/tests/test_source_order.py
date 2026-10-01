from pathlib import Path

import pytest
from edu_law_data.candidates import TreeCandidateDataset, build_tree_candidates
from edu_law_data.source_order import enrich_published_tree_order
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset

ROOT = Path(__file__).resolve().parents[3]


def test_order_enrichment_preserves_every_preexisting_node_field(tmp_path: Path) -> None:
    old = PublishedCleanTreeDataset.model_validate_json(
        (ROOT / "output/archives/legacy-processed/clean-tree.json").read_text(encoding="utf-8")
    )
    candidates = build_tree_candidates(
        interim_dir=ROOT / "data/interim_markdown",
        candidate_path=tmp_path / "candidates.json",
        report_path=tmp_path / "report.json",
    )
    result = enrich_published_tree_order(old, candidates)
    for before, after in zip(old.documents, result.documents, strict=True):
        for a, b in zip(before.nodes, after.nodes, strict=True):
            assert a.model_dump(exclude={"source_fragments"}) == b.model_dump(
                exclude={"source_fragments"}
            )
            if b.node_type.value in {"ARTICLE", "CLAUSE", "POINT"}:
                assert b.source_fragments
    bad = candidates.model_dump()
    bad["documents"][0]["nodes"][0]["normalized_text"] = "changed legal text"
    with pytest.raises(ValueError, match="changed"):
        enrich_published_tree_order(old, TreeCandidateDataset.model_validate(bad))
