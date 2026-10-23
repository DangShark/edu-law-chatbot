"""Pilot assembly is offline; proposed labels never enter judge inputs."""

import hashlib
import importlib
import json
from pathlib import Path

import pytest
from edu_law_eval.benchmark_paths import resolve_recorded_path
from edu_law_rag.retrieval.sources import CitationMetadata


def api():
    return importlib.import_module("edu_law_eval.calibration_pilot")


class Sources:
    def resolve(self, node_id):
        return CitationMetadata(
            node_id=node_id, document_id="doc", document_number="1/2022",
            document_title="Regulation", hierarchy_path=("Article",),
            excerpt="Verified rule. Unverified extra.", canonical_path="canonical.pdf",
            canonical_page_start=7, canonical_page_end=8,
        )


def families():
    return [{
        "familyId": f"family-{i}", "sourceCaseId": f"source-{i}",
        "question": f"Question {i}", "referenceAnswer": "Verified rule.",
        "sourceNodes": [{"nodeId": f"node-{i}", "end": 14}], "goldIndices": [0],
        "tags": ["DIRECT"],
        "variants": [{"variantId": f"v-{j}", "answer": f"Answer {i}-{j} [E1]",
                      "citationIndices": [0], "proposedScores": [1, 1, int(j < 2)],
                      "rationale": "Proposed only."} for j in range(4)],
    } for i in range(8)]


def build(records=None):
    module = api()
    rows = [module.PilotFamily.model_validate(row) for row in
            (families() if records is None else records)]
    return module.build_calibration_pilot(
        rows, expected_family_ids=tuple(f"family-{i}" for i in range(8)), sources=Sources(),
    )


def test_balanced_32_assembly_derives_sources_without_labels_or_network(monkeypatch):
    monkeypatch.setattr("httpx.Client", lambda *a, **k: pytest.fail("Network forbidden"))
    seeds = build()
    assert len(seeds) == 32 and len({s.family_id for s in seeds}) == 8
    first = seeds[0].judge_input
    assert first.gold_evidence[0].text == "Verified rule."
    assert first.citations[0].canonical_page == 7
    assert first.citations[0].document_id == "doc"
    assert first.retrieved_evidence[0].evidence_id == "E1"
    assert not {"proposedScores", "rationale", "variantId", "tags"}.intersection(
        first.model_dump(by_alias=True))


def test_question_reference_overrides_do_not_mutate_family():
    records = families()
    records[0]["variants"][1].update(question="Boundary question", referenceAnswer="Boundary ref")
    seeds = build(records)
    assert seeds[1].judge_input.question == "Boundary question"
    assert seeds[1].judge_input.reference_answer == "Boundary ref"
    assert seeds[0].judge_input.question == "Question 0"
    assert records[0]["question"] == "Question 0"


@pytest.mark.parametrize("mutation", [
    "missing-family", "duplicate-family", "missing-variant", "duplicate-variant",
    "imbalance", "duplicate-input", "bad-index", "duplicate-index", "bad-span",
    "empty-span", "bool-score", "no-gold",
])
def test_invalid_or_leaky_authoring_fails(mutation):
    records = families()
    if mutation == "missing-family":
        records.pop()
    elif mutation == "duplicate-family":
        records[-1] = records[0]
    elif mutation == "missing-variant":
        records[0]["variants"].pop()
    elif mutation == "duplicate-variant":
        records[0]["variants"][1]["variantId"] = "v-0"
    elif mutation == "imbalance":
        records[0]["variants"][2]["proposedScores"] = [1, 1, 1]
    elif mutation == "duplicate-input":
        records[0]["variants"][1]["answer"] = records[0]["variants"][0]["answer"]
    elif mutation == "bad-index":
        records[0]["variants"][0]["citationIndices"] = [1]
    elif mutation == "duplicate-index":
        records[0]["variants"][0]["citationIndices"] = [0, 0]
    elif mutation == "bad-span":
        records[0]["sourceNodes"][0]["end"] = 999
    elif mutation == "empty-span":
        records[0]["sourceNodes"][0].update(start=14, end=14)
    elif mutation == "bool-score":
        records[0]["variants"][0]["proposedScores"] = [True, 1, 1]
    else:
        records[0]["goldIndices"] = []
    with pytest.raises(ValueError):
        build(records)


def test_frozen_authored_pilot_matches_metadata_and_resolves_real_canonical_nodes():
    from edu_law_rag.workflow.runtime import bookrag_sources

    root = Path(__file__).resolve().parents[3]
    plan = json.loads((root / "docs/evaluation/judge-calibration-family-plan-v1.json").read_text(
        encoding="utf-8"))
    original = resolve_recorded_path(root, plan["sourcePath"]).read_bytes()
    assert hashlib.sha256(original).hexdigest() == plan["sourceSha256"]
    cases = {c["caseId"]: c for c in json.loads(original)}
    records = json.loads((root / "docs/evaluation/judge-calibration-authored-pilot32-v1.json")
                         .read_text(encoding="utf-8"))
    module = api()
    rows = [module.PilotFamily.model_validate(row) for row in records]
    for selection, family in zip(plan["families"], rows, strict=True):
        case = cases[selection["caseId"]]
        assert family.source_case_id == case["caseId"]
        assert family.family_id == selection["familyId"] == case["questionFamilyId"]
        assert family.question == case["question"]
        assert selection["caseType"] == case["caseType"]
    seeds = module.build_calibration_pilot(
        rows, expected_family_ids=[s["familyId"] for s in plan["families"]],
        sources=bookrag_sources(root),
    )
    assert len(seeds) == 32
    assert sum(v.proposed_scores == (1, 1, 1) for f in rows for v in f.variants) == 16
    scoped_2014 = seeds[8].judge_input.retrieved_evidence[1]
    assert "07 giờ đến 21 giờ" in scoped_2014.text
    assert "Thời gian nghỉ" not in scoped_2014.text
    assert "6 tín chỉ" in seeds[25].judge_input.question
    assert "7 tín chỉ" in seeds[24].judge_input.question


def test_fresh_pilot_has_distinct_families_and_source_bound_metadata():
    from edu_law_rag.workflow.runtime import bookrag_sources

    root = Path(__file__).resolve().parents[3]
    current = json.loads((root / "docs/evaluation/judge-calibration-fresh-family-plan-v1.json")
                         .read_text(encoding="utf8"))
    old = json.loads((root / "docs/evaluation/judge-calibration-family-plan-v1.json")
                     .read_text(encoding="utf8"))
    assert not {r["familyId"] for r in current["families"]}.intersection(
        r["familyId"] for r in old["families"])
    source = resolve_recorded_path(root, current["sourcePath"]).read_bytes()
    assert hashlib.sha256(source).hexdigest() == current["sourceSha256"]
    cases = {c["caseId"]: c for c in json.loads(source)}
    authored = json.loads((root / "docs/evaluation/judge-calibration-authored-fresh32-v1.json")
                          .read_text(encoding="utf8"))
    families = [api().PilotFamily.model_validate(row) for row in authored]
    for selection, family in zip(current["families"], families, strict=True):
        case = cases[selection["caseId"]]
        assert case["question"] == family.question
        assert case["questionFamilyId"] == selection["familyId"] == family.family_id
        assert case["caseType"] == selection["caseType"]
    seeds = api().build_calibration_pilot(
        families, expected_family_ids=[r["familyId"] for r in current["families"]],
        sources=bookrag_sources(root),
    )
    assert len(seeds) == 32
    assert sum(v.proposed_scores == (1, 1, 1) for f in families for v in f.variants) == 16
