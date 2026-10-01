from __future__ import annotations

import json

from edu_law_rag.graph.entities.gradient_run import run_raw_extraction
from test_gradient_contracts import _inputs


class FixtureProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self):
        self.calls = 0

    def complete_json(self, messages):
        self.calls += 1
        source = json.loads(messages[1].content)
        kind = source["nodeType"]
        entity_type = "DOCUMENT" if kind == "DOCUMENT" else "PROVISION"
        entities = (
            []
            if kind == "DOCUMENT_PART"
            else [
                {
                    "localId": "e0",
                    "entityType": entity_type,
                    "name": "Fixture",
                    "description": "Fixture description",
                    "quote": source["sourceText"],
                    "confidence": 0.9,
                }
            ]
        )
        return json.dumps({"reason": "Fixture decision", "entities": entities, "relations": []})


def test_full_fixture_extraction_publishes_validated_raw_only_and_resumes(tmp_path):
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    tree, _ = _inputs()
    path.write_bytes(tree)
    provider = FixtureProvider()
    report = run_raw_extraction(tmp_path, provider, workers=1)
    assert report["status"] == "VALIDATED_RAW_INPUT"
    assert provider.calls == 9
    assert not (path.parent / "clean-graph-v5.json").exists()
    assert run_raw_extraction(tmp_path, provider, workers=1) == report
    assert provider.calls == 9


def test_smoke_does_not_publish_partial_raw_artifact(tmp_path):
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    tree, _ = _inputs()
    path.write_bytes(tree)
    report = run_raw_extraction(tmp_path, FixtureProvider(), workers=1, limit=1)
    assert report["status"] == "SMOKE_ONLY"
    assert not (tmp_path / "data/graph_extraction/bookrag-v5/raw-extraction.json").exists()


def test_explicit_repair_preserves_rejected_calls_and_generates_new_verbatim_response(tmp_path):
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    tree, _ = _inputs()
    path.write_bytes(tree)

    class RepairProvider(FixtureProvider):
        def complete_json(self, messages):
            response = json.loads(super().complete_json(messages))
            if "REPAIR_EXACT_SOURCE_V1" not in messages[0].content:
                for entity in response["entities"]:
                    entity["quote"] = "Not in source"
            return json.dumps(response)

    provider = RepairProvider()
    result = run_raw_extraction(tmp_path, provider, workers=1, limit=1, retry_failed=True)
    assert result["status"] == "SMOKE_ONLY"
    assert provider.calls == 4
    rejected = list(
        (tmp_path / "data/graph_extraction/bookrag-v5").glob(
            "bookrag-v5-raw-node-v2/extraction-calls/*.response.json"
        )
    )
    assert len(rejected) == 3
    assert all("Not in source" in p.read_text() for p in rejected)
    assert run_raw_extraction(tmp_path, provider, workers=1, limit=1, retry_failed=True) == result
    assert provider.calls == 4


def test_second_repair_stage_is_separate_and_only_runs_after_first_stage_is_exhausted(tmp_path):
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    tree, _ = _inputs()
    path.write_bytes(tree)

    class SecondRepairProvider(FixtureProvider):
        def complete_json(self, messages):
            response = json.loads(super().complete_json(messages))
            if "REPAIR_CATALOG_ID_V2" not in messages[0].content:
                for entity in response["entities"]:
                    entity["quote"] = "Not in source"
            return json.dumps(response)

    provider = SecondRepairProvider()
    result = run_raw_extraction(tmp_path, provider, workers=1, limit=1, retry_failed=True)

    assert result["status"] == "SMOKE_ONLY"
    assert provider.calls == 7
    directory = tmp_path / "data/graph_extraction/bookrag-v5/bookrag-v5-raw-node-v2"
    assert (directory / "repair-v2-config.json").exists()
    assert len(list((directory / "repair-v2-calls").glob("*.response.json"))) == 1


def test_second_repair_full_artifact_can_be_verified_from_all_three_journals(tmp_path):
    from edu_law_rag.graph.entities.gradient_provenance import verify_raw_journal

    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    tree, _ = _inputs()
    path.write_bytes(tree)

    class SecondRepairProvider(FixtureProvider):
        def complete_json(self, messages):
            response = json.loads(super().complete_json(messages))
            if "REPAIR_CATALOG_ID_V2" not in messages[0].content:
                for entity in response["entities"]:
                    entity["quote"] = "Not in source"
            return json.dumps(response)

    provider = SecondRepairProvider()
    report = run_raw_extraction(tmp_path, provider, workers=1, retry_failed=True)
    raw_path = tmp_path / "data/graph_extraction/bookrag-v5/raw-extraction.json"

    assert report["status"] == "VALIDATED_RAW_INPUT"
    assert provider.calls == 45
    assert verify_raw_journal(
        tmp_path,
        tree_bytes=tree,
        raw_bytes=raw_path.read_bytes(),
    ) == 9
