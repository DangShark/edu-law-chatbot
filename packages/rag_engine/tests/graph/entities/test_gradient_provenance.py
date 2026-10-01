import json

import pytest
from edu_law_rag.graph.entities.gradient_provenance import verify_raw_journal
from edu_law_rag.graph.entities.gradient_run import run_raw_extraction
from test_gradient_contracts import _inputs
from test_gradient_run import FixtureProvider


def prepare(tmp_path):
    tree, _ = _inputs()
    path = tmp_path / "data/processed/clean-tree-v1-1.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(tree)
    run_raw_extraction(tmp_path, FixtureProvider(), workers=1)
    return tree, (tmp_path / "data/graph_extraction/bookrag-v5/raw-extraction.json").read_bytes()


def test_raw_journal_links_every_unit_to_exact_request_response_and_config(tmp_path):
    tree, raw = prepare(tmp_path)
    assert verify_raw_journal(tmp_path, tree_bytes=tree, raw_bytes=raw) == 9


def test_config_tampering_blocks_er(tmp_path):
    tree, raw = prepare(tmp_path)
    path = next(tmp_path.glob("data/graph_extraction/bookrag-v5/*/extraction-config.json"))
    path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="config"):
        verify_raw_journal(tmp_path, tree_bytes=tree, raw_bytes=raw)


def test_response_tampering_blocks_er_even_if_raw_quotes_are_valid(tmp_path):
    tree, raw = prepare(tmp_path)
    path = next(
        tmp_path.glob("data/graph_extraction/bookrag-v5/*/extraction-calls/*.response.json")
    )
    data = json.loads(path.read_bytes())
    data["response"] = "{}"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="response"):
        verify_raw_journal(tmp_path, tree_bytes=tree, raw_bytes=raw)
