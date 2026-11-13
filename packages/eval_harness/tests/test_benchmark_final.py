"""Tests for the sealed final benchmark builder (T168, ADR-0118). Fixtures are synthetic only."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval.benchmark_final import (
    AUTHORING_SCHEMA,
    FINAL_TARGETS,
    AuthoringError,
    applicable_document,
    build_final_files,
    check_issues,
    evaluate_arithmetic,
    expand_case,
    qc_report,
    question_similarity,
    render_final_review_packet,
    select_final_review_sample,
)

ROOT = Path(__file__).resolve().parents[3]
DOC = "vnu_qd_5115_2014"
DOC_22 = "vnu_qd_3626_2022"


def _node(
    node_id: str, document: str, path: list[str], text: str, pages: tuple[int, ...] = (7,)
) -> dict[str, Any]:
    words = text.split(" ")
    size = max(1, len(words) // len(pages))
    fragments = [
        {
            "sourceOrder": index,
            "canonicalPage": page,
            "text": " ".join(
                words[index * size : None if index == len(pages) - 1 else (index + 1) * size]
            ),
        }
        for index, page in enumerate(pages)
    ]
    return {
        "nodeId": node_id,
        "documentId": document,
        "nodeType": "CLAUSE",
        "hierarchyPath": path,
        "normalizedText": text,
        "sourceFragments": fragments,
    }


def _tree() -> dict[str, Any]:
    a = "node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1"
    b = "node:vnu_qd_5115_2014:attached_regulation:article_21:clause_2"
    c = "node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1"
    p = "node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1:point_a"
    eff14 = "node:vnu_qd_5115_2014:attached_regulation:article_47:clause_1"
    eff22 = "node:vnu_qd_3626_2022:attached_regulation:article_51"
    nodes14 = [
        _node(
            a,
            DOC,
            ["5115/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương III", "Điều 20", "Khoản 1"],
            "1. Sinh viên đăng ký tối thiểu 14 tín chỉ mỗi học kỳ chính.",
        ),
        _node(
            p,
            DOC,
            ["5115/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương III", "Điều 20", "Khoản 1", "Điểm a"],
            "a) Chương trình chuẩn: tối thiểu 14 tín chỉ.",
        ),
        _node(
            b,
            DOC,
            ["5115/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương III", "Điều 21", "Khoản 2"],
            "2. Việc rút bớt học phần chỉ được chấp nhận trong 2 tuần kể từ đầu học kỳ chính.",
            pages=(8, 9),
        ),
        _node(
            eff14,
            DOC,
            ["5115/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương IX", "Điều 47", "Khoản 1"],
            "1. Quy chế này áp dụng cho các khóa học từ QH2014 trở đi.",
        ),
    ]
    nodes22 = [
        _node(
            c,
            DOC_22,
            ["3626/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương III", "Điều 21", "Khoản 1"],
            "1. Khối lượng tối thiểu không ít hơn 2/3 khối lượng trung bình.",
        ),
        _node(
            eff22,
            DOC_22,
            ["3626/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương IX", "Điều 51"],
            "Điều 51. Quy chế này áp dụng cho các khóa tuyển sinh từ năm 2022 trở đi.",
        ),
    ]
    return {
        "documents": [
            {
                "documentId": DOC,
                "canonicalPath": "data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf",
                "canonicalSha256": "1" * 64,
                "nodes": nodes14,
            },
            {
                "documentId": DOC_22,
                "canonicalPath": "data/main_data/canonical/"
                "3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf",
                "canonicalSha256": "2" * 64,
                "nodes": nodes22,
            },
        ]
    }


def _index() -> tuple[dict[str, Any], dict[str, Any]]:
    tree = _tree()
    nodes = {n["nodeId"]: n for d in tree["documents"] for n in d["nodes"]}
    return nodes, {d["documentId"]: d for d in tree["documents"]}


A = "node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1"
B = "node:vnu_qd_5115_2014:attached_regulation:article_21:clause_2"
C = "node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1"
P = "node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1:point_a"


def _l1(**changes: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "id": "new-501",
        "family": "family-f1-min-credits",
        "type": "L1_LOOKUP",
        "caseType": "DIRECT",
        "question": "Em khóa 2016 học chương trình chuẩn, kỳ chính phải đăng ký ít nhất "
        "bao nhiêu tín chỉ?",
        "facts": ["Khóa 2016"],
        "style": "NATURAL",
        "topic": "Khối lượng đăng ký tối thiểu",
        "forms": ["PROSE"],
        "cohort": 2016,
        "years": [],
        "answer": "Tối thiểu 14 tín chỉ.",
        "claims": [{"text": "Tối thiểu 14 tín chỉ mỗi học kỳ chính.", "ev": [["e1"]]}],
        "prohibited": ["Nói mức tối thiểu là 12 tín chỉ."],
        "evidence": {"e1": {"node": A, "quote": "@full"}},
    }
    raw.update(changes)
    return raw


def test_applicable_document_follows_effectivity_cohorts() -> None:
    assert applicable_document(2010) == "vnu_qd_3079_2010"
    assert applicable_document(2013) == "vnu_qd_3079_2010"
    assert applicable_document(2014) == "vnu_qd_5115_2014"
    assert applicable_document(2021) == "vnu_qd_5115_2014"
    assert applicable_document(2025) == "vnu_qd_3626_2022"
    with pytest.raises(AuthoringError):
        applicable_document(2009)


def test_expand_fills_evidence_from_tree_and_derives_fields() -> None:
    nodes, documents = _index()
    row = expand_case(_l1(), nodes, documents)
    assert (row["caseId"], row["sourceCaseId"]) == ("bench-501", "new-501")
    assert row["schemaVersion"] == "answer-gold-candidate-v2"
    evidence = row["evidence"][0]
    assert evidence["evidenceId"] == "ev-1" and evidence["documentId"] == DOC
    assert (
        evidence["legalLocation"]
        == "5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 20 > Khoản 1"
    )
    assert evidence["canonicalPdfPage"] == 7 and evidence["canonicalPdfSha256"] == "1" * 64
    assert evidence["quote"] == nodes[A]["normalizedText"]
    assert row["requiredClaims"][0] == {
        "claimId": "claim-1",
        "text": "Tối thiểu 14 tín chỉ mỗi học kỳ chính.",
        "supportOptions": [{"allOfEvidenceIds": ["ev-1"]}],
    }
    assert row["reasoning"] == {
        "type": "L1_LOOKUP",
        "expectedRoute": "HYBRID_RAG",
        "traits": [],
        "hops": 0,
        "documents": [DOC],
        "path": [],
    }
    assert row["coverage"]["sourceScope"] == "SINGLE_PASSAGE"
    assert "QH2014" in row["applicability"]["basis"]


def test_expand_point_and_parent_clause_are_one_passage() -> None:
    nodes, documents = _index()
    raw = _l1(
        evidence={"e1": {"node": A, "quote": "@full"}, "e2": {"node": P, "quote": "@full"}},
        claims=[{"text": "x", "ev": [["e1", "e2"]]}],
    )
    assert expand_case(raw, nodes, documents)["coverage"]["sourceScope"] == "SINGLE_PASSAGE"


def test_expand_quote_from_to_and_page_split() -> None:
    nodes, documents = _index()
    raw = _l1(
        type="L2_LIGHT_REASONING",
        caseType="SCENARIO_CALCULATION",
        evidence={"e1": {"node": B, "quote": {"from": "Việc rút", "to": "học kỳ chính."}}},
    )
    row = expand_case(raw, nodes, documents)
    assert [e["canonicalPdfPage"] for e in row["evidence"]] == [8, 9]
    assert row["requiredClaims"][0]["supportOptions"] == [{"allOfEvidenceIds": ["ev-1", "ev-2"]}]


@pytest.mark.parametrize("quote", ["không có trong văn bản", {"from": "không có", "to": "x"}])
def test_expand_rejects_quote_not_in_node(quote: Any) -> None:
    nodes, documents = _index()
    with pytest.raises(AuthoringError, match="new-501"):
        expand_case(_l1(evidence={"e1": {"node": A, "quote": quote}}), nodes, documents)


def test_expand_rejects_unknown_node_and_claim_reference() -> None:
    nodes, documents = _index()
    with pytest.raises(AuthoringError):
        expand_case(
            _l1(evidence={"e1": {"node": A + ":point_z", "quote": "@full"}}), nodes, documents
        )
    with pytest.raises(AuthoringError):
        expand_case(_l1(claims=[{"text": "x", "ev": [["e9"]]}]), nodes, documents)


def test_expand_rejects_id_outside_final_range() -> None:
    nodes, documents = _index()
    with pytest.raises(AuthoringError):
        expand_case(_l1(id="new-050"), nodes, documents)


def test_out_of_scope_template() -> None:
    nodes, documents = _index()
    raw = {
        "id": "new-790",
        "family": "family-f1-oos-cooking",
        "type": "OUT_OF_SCOPE",
        "caseType": "OUT_OF_SCOPE",
        "question": "Nấu chè đỗ đen thế nào cho bùi?",
        "style": "NATURAL",
        "answer": "@oos",
    }
    row = expand_case(raw, nodes, documents)
    assert row["reasoning"]["expectedRoute"] == "GENERAL_LLM"
    assert row["coverage"] == {
        "topic": "Ngoài phạm vi quy chế đào tạo",
        "questionStyle": "NATURAL",
        "sourceForms": [],
        "sourceScope": "NONE",
    }
    assert row["requiredClaims"][0]["supportOptions"] == [] and len(row["prohibitedClaims"]) == 2


@pytest.mark.parametrize(
    ("expr", "value"),
    [("(3.7*3 + 3.0*4)/7", 3.3), ("16 - 2", 14), ("max(18, 10*3/2)", 18), ("-2 + 5", 3)],
)
def test_evaluate_arithmetic(expr: str, value: float) -> None:
    assert evaluate_arithmetic(expr) == pytest.approx(value)


@pytest.mark.parametrize(
    "expr", ['__import__("os")', "a + 1", "2 ** 3", 'open("x")', "1 if 1 else 2"]
)
def test_evaluate_arithmetic_rejects_non_arithmetic(expr: str) -> None:
    with pytest.raises(AuthoringError):
        evaluate_arithmetic(expr)


def test_check_issues_rounds_to_places() -> None:
    assert check_issues([{"expr": "27.1/9", "expect": "3.01", "places": 2}]) == []
    assert check_issues([{"expr": "27.1/9", "expect": "3.02", "places": 2}])


def test_question_similarity_is_symmetric_and_bounded() -> None:
    assert question_similarity("abc def", "abc def") == 1.0
    assert question_similarity("hôm nay trời mưa", "tín chỉ tối thiểu") < 0.1


def _history() -> list[dict[str, Any]]:
    return [
        {
            "caseId": "bench-001",
            "question": "Theo Quy chế 2022 khối lượng tối thiểu mỗi kỳ là bao nhiêu?",
            "questionFamilyId": "family-old",
            "evidence": [{"nodeId": C}],
        }
    ]


def test_qc_report_blocks_copied_node_set_and_similar_question() -> None:
    nodes, documents = _index()
    copied = _l1(
        id="new-502",
        family="family-f1-copied",
        cohort=2022,
        facts=["Khóa 2022"],
        question="Theo Quy chế 2022 khối lượng tối thiểu mỗi kỳ là bao nhiêu?",
        years=[2022],
        evidence={"e1": {"node": C, "quote": "@full"}},
    )
    rows = [expand_case(_l1(), nodes, documents), expand_case(copied, nodes, documents)]
    report = qc_report(rows, _history(), targets={"L1_LOOKUP": 2})
    blocking = report["blocking"]
    assert "bench-501" not in blocking
    assert any("N1" in item for item in blocking["bench-502"])
    assert any("N3" in item for item in blocking["bench-502"])
    assert report["novelty"]["bench-501"]["unusedNodes"] == 1


def test_qc_report_blocks_applicability_and_style_problems() -> None:
    nodes, documents = _index()
    rows = [
        expand_case(
            _l1(question="Kỳ chính phải đăng ký ít nhất bao nhiêu tín chỉ?"), nodes, documents
        ),
        expand_case(
            _l1(
                id="new-503",
                cohort=2022,
                question="Khóa 2022 theo Điều 20 thì tối thiểu bao nhiêu?",
            ),
            nodes,
            documents,
        ),
        expand_case(_l1(id="new-504", prohibited=[]), nodes, documents),
    ]
    blocking = qc_report(rows, [], targets={})["blocking"]
    assert any("cohort" in item for item in blocking["bench-501"])
    assert any("applicable document" in item for item in blocking["bench-503"])
    assert any("article number" in item for item in blocking["bench-503"])
    assert any("prohibited" in item for item in blocking["bench-504"])


def test_qc_report_flags_telegraphing_behavior_question() -> None:
    nodes, documents = _index()
    raw = {
        "id": "new-760",
        "family": "family-f1-clar-x",
        "type": "CLARIFICATION",
        "caseType": "CLARIFICATION",
        "style": "NATURAL",
        "topic": "Đăng ký tín chỉ",
        "question": "Em chưa nói khóa tuyển sinh thì có kết luận được trần tín chỉ không?",
        "answer": "Cần biết khóa.",
        "claims": [{"text": "Hỏi khóa tuyển sinh."}],
        "prohibited": ["Đưa một con số chung."],
        "missing": ["Khóa tuyển sinh."],
    }
    report = qc_report([expand_case(raw, nodes, documents)], [], targets={})
    assert any("telegraph" in item for item in report["review"]["bench-760"])


def test_qc_report_counts_distribution_gaps() -> None:
    nodes, documents = _index()
    report = qc_report(
        [expand_case(_l1(), nodes, documents)], [], targets={"L1_LOOKUP": 2, "R4_CALCULATION": 1}
    )
    assert report["distribution"]["L1_LOOKUP"] == {"target": 2, "actual": 1}
    assert report["complete"] is False


def test_final_targets_exclude_removed_groups_and_flag_leftover_rows() -> None:
    # ADR-0118 decision 3 as amended 08/11/2026: 265 cases, no CLARIFICATION, no OUT_OF_SCOPE.
    assert "CLARIFICATION" not in FINAL_TARGETS
    assert "OUT_OF_SCOPE" not in FINAL_TARGETS
    assert sum(FINAL_TARGETS.values()) == 265
    nodes, documents = _index()
    raw = {
        "id": "new-766",
        "family": "family-f1-clar-left",
        "type": "CLARIFICATION",
        "caseType": "CLARIFICATION",
        "style": "NATURAL",
        "topic": "Tổng hợp",
        "question": "Quy định này áp dụng cho em thế nào?",
        "answer": "Còn tùy khóa.",
        "claims": [{"text": "Hỏi lại khóa tuyển sinh."}],
        "prohibited": ["Đưa một kết luận chung."],
        "missing": ["Khóa tuyển sinh."],
    }
    out_of_scope = {
        "id": "new-747",
        "family": "family-f1-oos-left",
        "type": "OUT_OF_SCOPE",
        "caseType": "OUT_OF_SCOPE",
        "question": "Nấu chè đỗ đen thế nào cho bùi?",
        "style": "NATURAL",
        "answer": "@oos",
    }
    rows = [expand_case(item, nodes, documents) for item in (raw, out_of_scope)]
    report = qc_report(rows, [], targets=FINAL_TARGETS)
    assert report["distribution"]["CLARIFICATION"] == {"target": 0, "actual": 1}
    assert report["distribution"]["OUT_OF_SCOPE"] == {"target": 0, "actual": 1}
    assert report["complete"] is False


def test_build_writes_inside_sealed_dir_and_refuses_overwrite(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed"
    (sealed / "authoring").mkdir(parents=True)
    tree_path = tmp_path / "tree.json"
    tree_path.write_text(json.dumps(_tree(), ensure_ascii=False), encoding="utf-8")
    batch = {"schemaVersion": AUTHORING_SCHEMA, "batch": "A", "cases": [_l1()]}
    (sealed / "authoring" / "a.json").write_text(
        json.dumps(batch, ensure_ascii=False), encoding="utf-8"
    )
    schema = ROOT / "data/benchmarks/edu-law-benchmark-v2.schema.json"
    manifest = build_final_files(
        sealed_dir=sealed,
        tree_path=tree_path,
        schema_path=schema,
        history_paths=[],
        output_name="draft-1",
        targets={"L1_LOOKUP": 1},
    )
    output = sealed / "build" / "draft-1"
    rows = json.loads((output / "dataset.json").read_text(encoding="utf-8"))
    assert [row["caseId"] for row in rows] == ["bench-501"]
    assert manifest["schemaErrors"] == {} and manifest["qc"]["complete"] is True
    assert (output / "manifest.json").exists() and (output / "qc-report.json").exists()
    with pytest.raises(ValueError):
        build_final_files(
            sealed_dir=sealed,
            tree_path=tree_path,
            schema_path=schema,
            history_paths=[],
            output_name="draft-1",
            targets={"L1_LOOKUP": 1},
        )


def test_build_rejects_duplicate_ids_across_batches(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed"
    (sealed / "authoring").mkdir(parents=True)
    tree_path = tmp_path / "tree.json"
    tree_path.write_text(json.dumps(_tree(), ensure_ascii=False), encoding="utf-8")
    for name in ("a", "b"):
        batch = {"schemaVersion": AUTHORING_SCHEMA, "batch": name, "cases": [copy.deepcopy(_l1())]}
        (sealed / "authoring" / f"{name}.json").write_text(json.dumps(batch), encoding="utf-8")
    with pytest.raises(AuthoringError, match="duplicate"):
        build_final_files(
            sealed_dir=sealed,
            tree_path=tree_path,
            schema_path=ROOT / "data/benchmarks/edu-law-benchmark-v2.schema.json",
            history_paths=[],
            output_name="d",
            targets={},
        )


def test_review_sample_is_seeded_and_stratified() -> None:
    nodes, documents = _index()
    rows = [expand_case(_l1(id=f"new-{500 + i}"), nodes, documents) for i in range(1, 11)]
    first = select_final_review_sample(rows, size=4, seed=7)
    assert first == select_final_review_sample(rows, size=4, seed=7) and len(first) == 4
    packet = render_final_review_packet(rows, first)
    assert all(case_id in packet for case_id in first)
