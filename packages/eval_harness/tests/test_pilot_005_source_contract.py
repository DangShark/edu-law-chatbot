"""Development candidate evidence contract; not automated legal approval."""

import hashlib
import json
import re
from pathlib import Path

from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.development_quality_check import evidence_requirement_groups, load_candidate_cases
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / GOLD_360_V1
ARTICLE = "node:vnu_qd_3626_2022:attached_regulation:article_22"


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _case():
    return next(case for case in load_candidate_cases(SOURCE) if case["caseId"] == "pilot-005")


def test_pilot_005_retains_question_identity_and_uses_direct_clause_support():
    case = _case()
    assert case["question"] == (
        "Theo Quy chế 2022, học phần em đã tích lũy ở một trường đại học nước ngoài "
        "có được mang về VNU để công nhận không?"
    )
    assert case["questionFamilyId"] == "family-2022-cong-nhan-tin-chi"
    assert case["candidateStatus"] == "CANDIDATE_UNREVIEWED"
    assert case["caseType"] == "DIRECT"
    assert case["coverage"]["sourceScope"] == "MULTI_PASSAGE_ONE_DOCUMENT"
    assert {ev["nodeId"] for ev in case["evidence"]} == {
        ARTICLE + ":clause_1",
        ARTICLE + ":clause_2",
    }
    assert "Hội đồng chuyên môn" in case["referenceAnswer"]
    assert "không tự động" in case["referenceAnswer"].lower()
    groups = evidence_requirement_groups(case)
    assert len(groups) == len(case["requiredClaims"]) == 3
    assert {node for group in groups for option in group.any_of for node in option.all_of} == {
        ev["nodeId"] for ev in case["evidence"]
    }


def test_pilot_005_evidence_quotes_match_locked_tree_page_and_pdf_hash():
    case = _case()
    tree = json.loads((ROOT / "data/processed/clean-tree-v1-1.json").read_text("utf-8"))
    nodes = {n["nodeId"]: n for d in tree["documents"] for n in d["nodes"]}
    for ev in case["evidence"]:
        node = nodes[ev["nodeId"]]
        assert _normalized(ev["quote"]) == _normalized(node["normalizedText"])
        assert ev["canonicalPdfPage"] == node["provenance"]["canonicalPageStart"] == 21
        assert ev["canonicalPdfPath"] == node["provenance"]["canonicalPath"]
        assert (
            ev["canonicalPdfSha256"]
            == hashlib.sha256((ROOT / ev["canonicalPdfPath"]).read_bytes()).hexdigest()
        )


def test_pilot_005_updated_record_satisfies_candidate_schema():
    schema = json.loads(
        (ROOT / "data/benchmarks/gold-pilot-candidate-v1.schema.json").read_text("utf-8")
    )
    Draft202012Validator(schema).validate(_case())
