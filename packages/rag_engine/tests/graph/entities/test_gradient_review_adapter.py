from pathlib import Path

from edu_law_rag.graph.entities.contracts import EntityCandidateSet
from edu_law_rag.graph.entities.gradient_er_run import run_gradient_er
from edu_law_rag.graph.entities.gradient_review_adapter import prepare_gradient_review_sources
from edu_law_rag.graph.entities.gradient_run import run_raw_extraction
from edu_law_rag.graph.relations.candidates import RelationCandidateSet
from edu_law_rag.graph.review.candidate_review import prepare_graph_review_batches
from test_gradient_contracts import _inputs
from test_gradient_er_run import OfflineModels
from test_gradient_run import FixtureProvider


def test_candidate_is_adapted_to_hash_bound_review_sources(tmp_path):
    tree, _ = _inputs()
    tree_path = tmp_path / "data/processed/clean-tree-v1-1.json"
    tree_path.parent.mkdir(parents=True)
    tree_path.write_bytes(tree)
    provider = FixtureProvider()
    run_raw_extraction(tmp_path, provider, workers=1)
    result = run_gradient_er(tmp_path, provider, models=OfflineModels(), checkpoint_interval=2)

    review_sources = prepare_gradient_review_sources(
        repository_root=tmp_path,
        candidate_manifest_path=Path(result["graphPath"]).with_name("candidate-manifest.json"),
    )

    entities = EntityCandidateSet.model_validate_json(
        review_sources.entity_candidates_path.read_bytes()
    )
    relations = RelationCandidateSet.model_validate_json(
        review_sources.relation_candidates_path.read_bytes()
    )
    assert entities.candidate_count == result["entityCount"]
    assert relations.candidate_count == result["relationCount"]
    assert entities.raw_candidate_count == 6
    assert relations.entity_candidates_sha256 == review_sources.entity_candidates_sha256
    assert all(candidate.source_context_ids for candidate in entities.candidates)
    batches = prepare_graph_review_batches(
        clean_tree_path=tree_path,
        entity_candidates_path=review_sources.entity_candidates_path,
        relation_candidates_path=review_sources.relation_candidates_path,
        batch_size=4,
    )
    assert sum(len(batch.items) for batch in batches) == (
        entities.candidate_count + relations.candidate_count
    )


def test_adapter_rejects_candidate_manifest_hash_mismatch(tmp_path):
    tree, _ = _inputs()
    tree_path = tmp_path / "data/processed/clean-tree-v1-1.json"
    tree_path.parent.mkdir(parents=True)
    tree_path.write_bytes(tree)
    provider = FixtureProvider()
    run_raw_extraction(tmp_path, provider, workers=1)
    result = run_gradient_er(tmp_path, provider, models=OfflineModels())
    graph_path = Path(result["graphPath"])
    graph_path.write_text("{}", encoding="utf-8")

    try:
        prepare_gradient_review_sources(
            repository_root=tmp_path,
            candidate_manifest_path=graph_path.with_name("candidate-manifest.json"),
        )
    except ValueError as exc:
        assert "hash" in str(exc)
    else:
        raise AssertionError("tampered graph candidate must be rejected")
