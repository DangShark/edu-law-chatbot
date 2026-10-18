import json
from collections import Counter
from pathlib import Path

from edu_law_eval.development_quality_check import (
    DEFAULT_ALLOCATION,
    DEFAULT_SAMPLE_SEED,
    _judge_evidence,
    evidence_requirement_groups,
    load_candidate_cases,
    select_stratified_sample,
)
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import AnswerResponse, Citation, Route

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CANDIDATES = (
    REPOSITORY_ROOT
    / "output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json"
)


def test_stratified_sample_is_reproducible_and_covers_requested_dimensions() -> None:
    cases = load_candidate_cases(CANDIDATES)

    first, first_attempt = select_stratified_sample(cases, seed=DEFAULT_SAMPLE_SEED)
    second, second_attempt = select_stratified_sample(cases, seed=DEFAULT_SAMPLE_SEED)

    assert [case["caseId"] for case in first] == [case["caseId"] for case in second]
    assert first_attempt == second_attempt
    assert len(first) == 40
    assert len({case["caseId"] for case in first}) == 40
    assert len({case["questionFamilyId"] for case in first}) == 40
    assert Counter(case["caseType"] for case in first) == DEFAULT_ALLOCATION
    assert {case["coverage"]["questionStyle"] for case in first} >= {
        "NATURAL",
        "FORMAL",
        "ABBREVIATED",
    }
    assert {form for case in first for form in case["coverage"]["sourceForms"]} >= {
        "PROSE",
        "TABLE",
        "FORMULA",
        "EXCEPTION",
    }
    assert {
        year
        for case in first
        for year in case["applicability"]["requestedRegulationYears"]
    } >= {2010, 2014, 2022}


def test_sample_matches_the_checked_in_candidate_source_without_promoting_status() -> None:
    sample, _ = select_stratified_sample(load_candidate_cases(CANDIDATES))

    assert {case["candidateStatus"] for case in sample} == {"CANDIDATE_UNREVIEWED"}
    assert all(case["schemaVersion"] == "answer-gold-candidate-v1" for case in sample)


def test_required_claim_support_options_become_any_of_all_of_node_groups() -> None:
    case = {
        "evidence": [
            {"evidenceId": "ev-1", "nodeId": "node-a"},
            {"evidenceId": "ev-2", "nodeId": "node-b"},
            {"evidenceId": "ev-3", "nodeId": "node-c"},
        ],
        "requiredClaims": [
            {
                "claimId": "claim-1",
                "supportOptions": [
                    {"allOfEvidenceIds": ["ev-1"]},
                    {"allOfEvidenceIds": ["ev-2", "ev-3"]},
                ],
            }
        ],
    }

    groups = evidence_requirement_groups(case)

    assert len(groups) == 1
    assert [option.all_of for option in groups[0].any_of] == [
        ("node-a",),
        ("node-b", "node-c"),
    ]


def test_candidate_file_is_plain_json_array() -> None:
    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    assert isinstance(payload, list)
    assert len(payload) == 200


def test_judge_context_keeps_top_five_and_all_cited_units_with_original_ids() -> None:
    evidence = tuple(
        Evidence(
            node_id=f"node-{index}",
            document_id="doc",
            text=f"text {index}",
            hierarchy_path=("Điều 1",),
            page_start=1,
            page_end=1,
            retrieval_methods=(RetrievalMethod.DENSE,),
            score=1 / index,
        )
        for index in range(1, 9)
    )
    response = AnswerResponse(
        request_id="request-1",
        route=Route.STANDARD_RAG,
        answer="Câu trả lời [E8].",
        citations=(
            Citation(
                evidence_id="E8",
                node_id="node-8",
                document_id="doc",
                document_number="1/2022",
                hierarchy_path=("Điều 1",),
                canonical_page=1,
            ),
        ),
    )

    selected = _judge_evidence(evidence, response)

    assert [item.evidence_id for item in selected] == ["E1", "E2", "E3", "E4", "E5", "E8"]
    assert selected[-1].node_id == "node-8"
