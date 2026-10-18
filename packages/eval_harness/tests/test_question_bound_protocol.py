"""Frozen controls/derived source integrity, without providers or private config."""

import copy
import json
from collections import Counter
from pathlib import Path

import pytest
from edu_law_eval import question_bound_protocol as protocol
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.source_witness import find_quote_span

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "pyproject.toml").is_file())


@pytest.fixture(scope="module")
def actual_manifest():
    # The real builder only reads the frozen canonical bundle/native chunk store.
    return protocol._build_manifest(ROOT)


def test_real_controls_are_twelve_balanced_questions_and_six_minimal_pairs(actual_manifest):
    cases = actual_manifest["cases"]
    assert len(cases) == len({case["caseId"] for case in cases}) == 12
    assert Counter(case["answerable"] for case in cases) == {True: 6, False: 6}
    assert Counter(case["pairId"] for case in cases) == dict.fromkeys(
        {case["pairId"] for case in cases}, 2,
    )
    assert len({case["pairId"] for case in cases}) == 6
    assert actual_manifest["heldOut"] is False
    assert actual_manifest["reviewStatus"] == "USER_DELEGATED_AI_SOURCE_REVIEWED"


def test_real_slots_cover_exactly_every_question_format_profile_once(actual_manifest):
    slots = actual_manifest["slots"]
    cases = actual_manifest["cases"]
    assert slots == protocol.question_bound_pairs(cases)
    assert len(slots) == 48
    assert Counter((row["caseId"], row["format"], row["profile"]) for row in slots) == {
        (case["caseId"], fmt, profile): 1
        for case in cases for fmt in ("NATIVE", "FAMILY")
        for profile in ("LEGACY", "QUESTION_BOUND_V1")
    }
    # Each fixed frame runs both profiles adjacently with counterbalanced order.
    for index in range(0, 48, 2):
        first, second = slots[index:index + 2]
        assert (first["caseId"], first["format"]) == (second["caseId"], second["format"])
        assert first["profile"] != second["profile"]
    assert Counter(row["profile"] for row in slots[::2]) == {
        "LEGACY": 12, "QUESTION_BOUND_V1": 12,
    }


def test_contrast_controls_share_identical_sources_without_oracle_fields(actual_manifest):
    grouped = {}
    for case in actual_manifest["cases"]:
        prior = grouped.setdefault(case["pairId"], case["formats"])
        assert prior == case["formats"]
        assert set(case["formats"]) == {"NATIVE", "FAMILY"}
        for items in case["formats"].values():
            evidence = tuple(Evidence.model_validate(item) for item in items)
            assert evidence
            assert sum(len(item.text.encode("utf-8")) for item in evidence) <= 36000
            for item in items:
                assert not ({"expected", "answerable", "forbidden", "caseId", "pairId"}
                            & item.keys())


def test_every_reviewed_catalog_span_is_owned_and_visible_in_its_exact_frame(actual_manifest):
    by_pair = {case["pairId"]: case for case in actual_manifest["cases"]}
    assert actual_manifest["sourceReview"]
    for review in actual_manifest["sourceReview"]:
        evidence = by_pair[review["pairId"]]["formats"][review["format"]]
        canonical = review["canonical"]
        assert canonical["nodeId"] == review["nodeId"]
        assert review["visibleSpans"]
        for row in review["visibleSpans"]:
            index = int(row["evidenceId"][1:]) - 1  # Trusted builder-generated labels only.
            assert row["nodeId"] == canonical["nodeId"]
            assert row["documentId"] == canonical["documentId"] == evidence[index]["documentId"]
            assert find_quote_span(canonical["excerpt"], row["ownExcerpt"]) is not None
            assert find_quote_span(evidence[index]["text"], row["ownExcerpt"]) is not None


@pytest.mark.parametrize("defect", ["count", "duplicate", "unbalanced", "nonboolean"])
def test_pair_generation_rejects_invalid_control_inventory(actual_manifest, defect):
    cases = copy.deepcopy(actual_manifest["cases"])
    if defect == "count":
        cases.pop()
    elif defect == "duplicate":
        cases[-1]["caseId"] = cases[0]["caseId"]
    elif defect == "unbalanced":
        next(case for case in cases if case["answerable"] is False)["answerable"] = True
    else:
        cases[0]["answerable"] = int(cases[0]["answerable"])
    with pytest.raises(ValueError):
        protocol.question_bound_pairs(cases)


def frozen_fixture(tmp_path, monkeypatch, actual_manifest):
    expected = json.loads(json.dumps(actual_manifest, ensure_ascii=False))
    expected["inputHashes"] = {}
    expected["authoredHashes"] = {}
    monkeypatch.setattr(protocol, "_inputs_unchanged", lambda manifest: True)
    monkeypatch.setattr(protocol, "authored_inputs", lambda root: {})
    monkeypatch.setattr(protocol, "_build_manifest", lambda root: copy.deepcopy(expected))
    freeze = tmp_path / "tmp/controls.json"
    freeze.parent.mkdir()
    freeze.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    return freeze, expected


def test_validator_accepts_an_exact_rebuilt_freeze(tmp_path, monkeypatch, actual_manifest):
    freeze, expected = frozen_fixture(tmp_path, monkeypatch, actual_manifest)
    assert protocol.validate_question_bound(tmp_path, freeze) == expected


@pytest.mark.parametrize("defect", [
    "question", "oracle_label", "context_text", "source_review", "source_identity", "order",
])
def test_validator_rejects_derived_tampering_even_when_raw_input_hashes_pass(
    tmp_path, monkeypatch, actual_manifest, defect,
):
    freeze, expected = frozen_fixture(tmp_path, monkeypatch, actual_manifest)
    tampered = copy.deepcopy(expected)
    if defect == "question":
        tampered["cases"][0]["question"] += " Modified after freeze."
    elif defect == "oracle_label":
        tampered["cases"][0]["expected"] = "Replace the source-audited expectation."
    elif defect == "context_text":
        tampered["cases"][0]["formats"]["NATIVE"][0]["text"] += " Invented rule."
    elif defect == "source_review":
        tampered["sourceReview"][0]["visibleSpans"][0]["ownExcerpt"] = "Invented quote."
    elif defect == "source_identity":
        tampered["sourceReview"][0]["canonical"]["nodeId"] = "node:unrelated"
    else:
        tampered["slots"] = list(reversed(tampered["slots"]))
    freeze.write_text(json.dumps(tampered, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError):
        protocol.validate_question_bound(tmp_path, freeze)
