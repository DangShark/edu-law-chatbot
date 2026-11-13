import json

import pytest
from capability_fixture import cases, load_bank, write_bank
from edu_law_eval.capability.dataset import (
    BenchmarkIntegrityError,
    load_benchmark,
    load_committed_benchmark,
)


def test_f08_f10_gold_derivation(tmp_path):
    bench = load_bank(tmp_path).by_id()
    assert bench["cap-001"].required_evidence_ids == ("ev-1",)  # T1 ANCHOR cited by REQUIRED
    # F08: T4 ANCHOR is acceptable only, TARGET required.
    assert bench["cap-002"].required_evidence_ids == ("ev-2",)
    assert bench["cap-002"].acceptable_evidence_ids == ("ev-1",)
    # F10: SUPPORT reached only by an OPTIONAL claim is acceptable.
    assert bench["cap-004"].required_evidence_ids == ("ev-1", "ev-2")
    assert bench["cap-004"].acceptable_evidence_ids == ("ev-3",)
    assert bench["cap-005"].required_evidence_ids == ()
    assert [c.claimId for c in bench["cap-005"].required_claims] == ["claim-insufficient"]


def test_hidden_exposed_pairs_share_cluster(tmp_path):
    bench = load_bank(tmp_path).by_id()
    assert bench["cap-002"].pair_id == bench["cap-003"].pair_id == "pair:cap-002+cap-003"
    assert bench["cap-002"].cluster_id == bench["cap-003"].cluster_id
    assert bench["cap-004"].pair_id is None and bench["cap-004"].cluster_id == "cap-004"


def test_refuses_bytes_other_than_the_locked_ones(tmp_path):
    dataset, commitment = write_bank(tmp_path)
    dataset.write_text(dataset.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(BenchmarkIntegrityError, match="sha256"):
        load_committed_benchmark(dataset, commitment)


def test_commitment_counts_are_checked(tmp_path):
    dataset, commitment = write_bank(tmp_path)
    body = json.loads(commitment.read_text(encoding="utf-8"))
    body["countsByCapability"]["T1"] = 2
    commitment.write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(BenchmarkIntegrityError, match="capability counts"):
        load_committed_benchmark(dataset, commitment)


def test_case_without_required_evidence_is_rejected(tmp_path):
    items = cases()
    items[1]["evidence"][1]["role"] = "ANCHOR"  # T4 without TARGET: nothing required
    dataset, _ = write_bank(tmp_path, items)
    import hashlib
    with pytest.raises(BenchmarkIntegrityError, match="no required evidence"):
        load_benchmark(dataset, expected_sha256=hashlib.sha256(dataset.read_bytes()).hexdigest())
