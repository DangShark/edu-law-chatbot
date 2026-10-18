import pytest
from edu_law_eval.v6_sources import fixed_ids, random_audit_pairs, validate_source_packet


def test_frozen_selection_uses_metadata_and_not_scores():
    sample = [{"caseId": f"c{i}", "caseType": kind, "questionFamilyId": f"f{i}"}
              for i, kind in enumerate(["DIRECT"] * 5 + ["SYNTHESIS_COMPARISON"] * 5
                                       + ["SCENARIO_CALCULATION"] * 5)]
    assert len(fixed_ids(sample)) == 12
    assert fixed_ids(sample) == fixed_ids(list(reversed(sample)))
    assert len(random_audit_pairs(sample)) == 24
    for item in sample:
        item["score"] = 0
    assert len(random_audit_pairs(sample)) == 24


def test_source_packet_rejects_reference_leakage_and_mutation():
    packet = {"cases": [{"caseId": "x", "question": "q", "context": {},
                          "evidence": [], "requiredDocumentIds": [], "questionParts": []}],
              "reviewProvenance": "USER_DELEGATED_AI"}
    with pytest.raises(ValueError):
        validate_source_packet(packet)
    packet["cases"][0]["referenceAnswer"] = "leak"
    with pytest.raises(ValueError, match="fields"):
        validate_source_packet(packet)
