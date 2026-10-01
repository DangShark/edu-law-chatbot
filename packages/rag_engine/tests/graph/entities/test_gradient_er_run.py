from pathlib import Path

from edu_law_rag.graph.entities.gradient_er_run import run_gradient_er
from edu_law_rag.graph.entities.gradient_run import run_raw_extraction
from test_gradient_contracts import _inputs
from test_gradient_run import FixtureProvider


class OfflineModels:
    def embed(self, texts):
        raise AssertionError("fixture stays below bootstrap threshold")

    def rerank(self, query, documents):
        raise AssertionError("fixture stays below bootstrap threshold")


def test_full_offline_pipeline_produces_only_unreviewed_candidates_and_resumes(tmp_path):
    tree, _ = _inputs()
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(tree)
    provider = FixtureProvider()
    run_raw_extraction(tmp_path, provider, workers=1)
    first = run_gradient_er(tmp_path, provider, models=OfflineModels(), checkpoint_interval=2)
    assert first["status"] == "CANDIDATE_READY_FOR_REVIEW"
    assert first["executionMode"] == "OFFLINE_TEST_DOUBLE"
    assert Path(first["graphPath"]).exists()
    assert Path(first["mappingPath"]).exists()
    assert not (tmp_path / "data/processed/clean-graph-v5.json").exists()
    assert not (tmp_path / "data/processed/entity-tree-mapping-v5.json").exists()
    calls = provider.calls
    second = run_gradient_er(tmp_path, provider, models=OfflineModels(), checkpoint_interval=2)
    assert second == first
    assert provider.calls == calls


def test_repair_child_run_imports_a_hash_valid_parent_checkpoint(tmp_path):
    tree, _ = _inputs()
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(tree)
    provider = FixtureProvider()
    run_raw_extraction(tmp_path, provider, workers=1)
    parent = run_gradient_er(tmp_path, provider, models=OfflineModels(), checkpoint_interval=2)
    parent_run = Path(parent["graphPath"]).parent

    child = run_gradient_er(
        tmp_path,
        provider,
        models=OfflineModels(),
        checkpoint_interval=2,
        retry_failed=True,
        resume_parent_run=parent_run,
    )

    assert Path(child["graphPath"]).parent != parent_run
    assert child["sourceUnitCount"] == parent["sourceUnitCount"]
    assert child["entityCount"] == parent["entityCount"]
    assert child["resumeParentConfigSha256"] == parent["configSha256"]
