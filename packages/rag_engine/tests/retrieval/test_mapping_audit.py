from copy import deepcopy

import pytest
from edu_law_rag.retrieval.bookrag.full_review import compile_primary_review
from edu_law_rag.retrieval.bookrag.mapping_audit import inspect_mapping_alignment


def mapping_inputs():
    records = {}
    crosswalk = {}
    for i in range(2):
        key = f"r{i}"
        records[key] = {
            "node_id": key, "document_id": "doc", "node_type": "ARTICLE",
            "parent_node_id": None, "hierarchy_path": ["doc", f"Article{i}"],
            "source_text": "Eligible courses", "provenance": {
                "canonical_page_start": i + 1, "canonical_page_end": i + 1,
            },
        }
        crosswalk[key] = {"documentId": "doc", "globalId": i, "nativeId": i}
    graph = {"nodes": [{
        "id": "c", "entity_type": "LEGAL_CONCEPT", "name": "Eligible courses",
        "document_id": "doc", "source_ids": [0, 1], "review_status": "UNREVIEWED",
        "evidence": [{"node_id": k, "quote": "Eligible courses", "start": 0, "end": 16}
                     for k in records],
    }], "edges": []}
    mapping = {"graphToTree": {"c": ["r0", "r1"]},
               "treeToGraph": {"r0": ["c"], "r1": ["c"]},
               "nativeGlobalTreeToGraph": {"0": ["c"], "1": ["c"]}}
    notes = {"reviewStatus": "COMPLETE_PRIMARY_SOURCE_REVIEW",
             "defaultDisposition": "KEEP_AFTER_PRIMARY_SOURCE_REVIEW",
             "sourceGraphSha256": "pinned", "readPacketRanges": [[0, 1]]}
    ledger = compile_primary_review(graph, records, mapping["graphToTree"], notes, "pinned")
    from edu_law_rag.retrieval.bookrag.full_review import apply_primary_review

    current = apply_primary_review(graph, ledger["decisions"])
    return records, current, mapping, crosswalk, ledger, graph


def test_all_pairs_replay_original_review_without_claiming_fresh_semantic_approval():
    inputs = mapping_inputs()
    before = deepcopy(inputs)
    result = inspect_mapping_alignment(*inputs)
    assert result["findings"] == []
    assert result["counts"]["mappingPairs"] == 2
    assert len(result["pairs"]) == 2
    assert all(p["reviewBasis"] == "INHERITED_T128_SOURCE_REVIEW" for p in result["pairs"])
    assert result["freshSemanticApproval"] is False
    assert inputs == before


@pytest.mark.parametrize("fault,code", [
    ("global", "MAPPING_GLOBAL_REVERSE_MISMATCH"),
    ("reverse", "MAPPING_REVERSE_MISMATCH"),
    ("duplicate", "MAPPING_DUPLICATE"),
    ("missing", "MAPPING_EVIDENCE_NODE_MISMATCH"),
    ("document", "MAPPING_DOCUMENT_MISMATCH"),
    ("entity", "MAPPING_REVIEW_ENTITY_MISMATCH"),
    ("source", "MAPPING_REVIEW_SOURCE_MISMATCH"),
    ("unknown", "MAPPING_UNKNOWN_ENTITY"),
])
def test_mapping_alignment_detects_integrity_or_stale_review_even_if_other_views_match(fault, code):
    args = mapping_inputs()
    records, current, mapping, _, _, _ = args
    if fault == "global":
        mapping["nativeGlobalTreeToGraph"]["0"] = []
    elif fault == "reverse":
        mapping["treeToGraph"]["r0"] = []
    elif fault == "duplicate":
        mapping["graphToTree"]["c"].append("r0")
    elif fault == "missing":
        mapping["graphToTree"]["c"] = ["r0"]
        mapping["treeToGraph"].pop("r1")
        mapping["nativeGlobalTreeToGraph"].pop("1")
        current["nodes"][0]["source_ids"] = [0]
    elif fault == "document":
        current["nodes"][0]["document_id"] = "other"
    elif fault == "entity":
        current["nodes"][0]["name"] = "An unrelated legal concept"
    elif fault == "source":
        records["r0"]["source_text"] = "An unrelated rule"
    else:
        mapping["graphToTree"]["unknown"] = ["r0"]
    result = inspect_mapping_alignment(*args)
    assert code in {f["code"] for f in result["findings"]}
    if fault in {"entity", "source", "document"}:
        assert any(p["reviewBasis"] == "UNVERIFIED_REVIEW_BINDING" for p in result["pairs"])


def test_retired_mapping_is_historical_not_a_reason_to_delete_its_raw_provenance():
    args = list(mapping_inputs())
    args[4]["decisions"][0]["verdict"] = "REJECT"
    from edu_law_rag.retrieval.bookrag.full_review import apply_primary_review

    args[1] = apply_primary_review(args[5], args[4]["decisions"])
    result = inspect_mapping_alignment(*args)
    assert result["findings"] == []
    assert result["counts"]["inactiveHistoricalPairs"] == 2
    assert all(p["consumerPolicy"] == "HISTORICAL_ONLY" for p in result["pairs"])


@pytest.mark.parametrize("destination", ["outside", "data/reports/existing"])
def test_artifact_writer_rejects_unsafe_or_existing_destination_before_reading_inputs(
    tmp_path, destination,
):
    from edu_law_rag.retrieval.bookrag.bundle import BookRAGConfig
    from edu_law_rag.retrieval.bookrag.mapping_audit import write_mapping_audit

    target = tmp_path / destination
    if destination.endswith("existing"):
        target.mkdir(parents=True)
    with pytest.raises(ValueError, match="new directory under data/reports"):
        write_mapping_audit(tmp_path, BookRAGConfig(bundle_path="data/indexes/missing"), target)
