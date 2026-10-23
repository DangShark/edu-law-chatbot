import json
from pathlib import Path

import pytest
from edu_law_eval import t159_version_leakage as e1
from edu_law_eval.t159_version_leakage import RowKind, Source, row_units, score_row

Q2010, Q2014, Q2022 = "vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"


def node(document: str, article: int) -> str:
    return f"node:{document}:attached_regulation:article_{article}"


CASES = [
    {"caseId": "c-named", "question": "Theo quy chế 2014, học phí thế nào?",
     "applicability": {"requestedRegulationYears": [2014], "cohortYear": None},
     "evidence": [{"documentId": Q2014}]},
    {"caseId": "c-compare", "question": "So sánh quy chế 2014 và 2022 về học phí.",
     "applicability": {"requestedRegulationYears": [2014, 2022], "cohortYear": None},
     "evidence": [{"documentId": Q2014}, {"documentId": Q2022}]},
    {"caseId": "c-cohort", "question": "Khóa QH2015 học cải thiện thế nào?",
     "applicability": {"requestedRegulationYears": [], "cohortYear": 2015},
     "evidence": [{"documentId": Q2014}, {"documentId": Q2022}]},
    {"caseId": "c-clarify", "question": "Điểm nào được cải thiện?",
     "applicability": {"requestedRegulationYears": [], "cohortYear": None}, "evidence": []},
]


def test_answer_row_uses_unique_final_context_and_citations() -> None:
    row = {"finalContext": [{"nodeId": node(Q2014, 1)}, {"nodeId": node(Q2014, 1)},
                            {"nodeId": node(Q2022, 2)}],
           "workflowResponse": {"citations": [{"documentId": Q2022}]}}
    units = row_units(row, RowKind.ANSWER)
    assert units["top5"] == [Q2014, Q2022]
    assert units["context"] == [Q2014, Q2022]
    assert units["citations"] == [Q2022]


def test_official_row_reads_subquery_iterations() -> None:
    row = {"nodeIds": [node(Q2014, 1), node(Q2022, 2)],
           "trace": {"iterations": [{"subQuery": "Học phí theo quy chế 2014",
                                     "nodeIds": [node(Q2014, 1), node(Q2022, 2)]}]}}
    scored = score_row(CASES[1], row, RowKind.OFFICIAL)
    assert scored is not None
    assert scored["subqueryPurity"] == [0.5]
    assert scored["vlrCitation"] is None


def test_paper_style_row_uses_visible_node_ids() -> None:
    row = {"visibleNodeIds": [node(Q2022, 1), node(Q2014, 2)]}
    assert row_units(row, RowKind.RETRIEVAL)["context"] == [Q2022, Q2014]


def test_case_without_gold_evidence_is_skipped() -> None:
    assert score_row(CASES[3], {"evidenceIds": [node(Q2014, 1)]}, RowKind.RETRIEVAL) is None


def test_retrieval_row_leakage() -> None:
    row = {"evidenceIds": [node(Q2022, 1), node(Q2014, 2), node(Q2010, 3), node(Q2014, 4),
                           node(Q2014, 5), node(Q2022, 6)]}
    scored = score_row(CASES[0], row, RowKind.RETRIEVAL)
    assert scored is not None
    assert scored["vlrAt5"] == pytest.approx(0.4)
    assert scored["leakyAt5"] is True
    assert scored["vlrContext"] == pytest.approx(0.5)


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows), "utf-8")


def test_run_merges_sources_by_case_and_reports_resolver(tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / e1.DATASET).parent.mkdir(parents=True)
    (tmp_path / e1.DATASET).write_text(json.dumps(CASES), "utf-8")
    (tmp_path / e1.SPLIT).write_text(json.dumps({"devCaseIds": ["c-named"]}), "utf-8")
    (tmp_path / e1.T158_FREEZE).parent.mkdir(parents=True)
    (tmp_path / e1.T158_FREEZE).write_text(json.dumps({"sample": ["c-compare"]}), "utf-8")
    old = {"method": "M", "caseId": "c-named", "evidenceIds": [node(Q2022, 1)]}
    new = {"method": "M", "caseId": "c-named", "evidenceIds": [node(Q2014, 1)]}
    other = {"method": "OTHER", "caseId": "c-compare", "evidenceIds": [node(Q2010, 1)]}
    _write(tmp_path / "a.jsonl", [old, other])
    _write(tmp_path / "b.jsonl", [new])
    monkeypatch.setattr(e1, "SOURCES", (
        Source("LABEL", Path("a.jsonl"), "M", RowKind.RETRIEVAL),
        Source("LABEL", Path("b.jsonl"), "M", RowKind.RETRIEVAL),
    ))
    report = e1.run(tmp_path)
    label = report["labels"]["LABEL"]
    assert label["all"]["ALL"]["cases"] == 1
    assert label["all"]["ALL"]["vlrAt5"] == 0.0  # the later file replaced the leaking row
    assert [item["replaced"] for item in report["inventory"]] == [0, 1]
    assert report["resolver"]["outcomes"]["ALL"] == {"EXACT": 2, "SUBSET": 1}
    assert report["cohortAudit"] == [{"caseId": "c-cohort", "cohortYear": 2015,
                                      "goldDocuments": [Q2014, Q2022]}]
