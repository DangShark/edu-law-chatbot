"""F28.2: the scope probe harness, offline (no call)."""

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_eval.scope_probe import (
    ScopeCase,
    extraction_rows,
    gate,
    load_development_cases,
    load_probe_cases,
    regex_rows,
    regressions,
    summary,
)
from edu_law_rag.workflow.question_scope import (
    DOCUMENTS,
    ScopeExtraction,
    ScopeExtractionStatus,
)

BENCHMARKS = Path(__file__).resolve().parents[3] / "data" / "benchmarks"
PROBE = BENCHMARKS / "scope-probe-v1.json"


def test_the_locked_probe_set_loads_and_rejects_other_bytes(tmp_path: Path) -> None:
    cases = load_probe_cases(PROBE)
    assert len(cases) == 53
    assert all(set(case.expected) <= set(DOCUMENTS) for case in cases)
    copy = tmp_path / "probe.json"
    copy.write_bytes(PROBE.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="locked sha256"):
        load_probe_cases(copy)


def test_regex_baseline_on_the_probe_set_is_reproducible() -> None:
    rows = regex_rows(load_probe_cases(PROBE))
    assert summary(rows)["exact"] == 25  # measured 13/11 before the code change


def test_development_cases_skip_out_of_scope_and_ungrounded(tmp_path: Path) -> None:
    path = tmp_path / "v23.json"
    path.write_text(json.dumps([
        {"caseId": "a", "question": "Theo quy chế 2022 thì sao?",
         "reasoning": {"type": "L1_LOOKUP", "documents": [DOCUMENTS[2]]}},
        {"caseId": "b", "question": "Thời tiết?", "reasoning": {"type": "OUT_OF_SCOPE",
                                                                  "documents": []}},
        {"caseId": "c", "question": "Gì?", "reasoning": {"type": "L1_LOOKUP", "documents": []}},
    ]), encoding="utf-8")
    assert [case.case_id for case in load_development_cases(path)] == ["a"]


class _Fixed:
    def __init__(self, scope: ScopeExtraction) -> None:
        self.scope = scope

    async def extract(self, question: str) -> ScopeExtraction:
        return self.scope


def test_extraction_rows_record_the_step_and_gate_counts_regressions() -> None:
    case = ScopeCase("x", "B", "Theo quy chế đào tạo đại học năm 2022 thì sao?", (DOCUMENTS[2],))
    before = regex_rows([case])
    assert before[0]["verdict"] == "SUPERSET"
    after = asyncio.run(extraction_rows([case], _Fixed(ScopeExtraction(
        ScopeExtractionStatus.EXTRACTED, named_documents=(DOCUMENTS[2],)))))
    assert after[0]["verdict"] == "EXACT"
    assert after[0]["extraction"]["status"] == "EXTRACTED"
    assert regressions(after, before) == ["x"]
    assert regressions(before, after) == []
    verdict = gate(before, after, after)
    assert not verdict["checks"]["G1_probeExact"]["pass"]  # 1 < 48
    assert verdict["checks"]["G2_probeRegressions"]["pass"]
    assert not verdict["pass"]


def test_probe_v2_is_registered_with_its_declared_gate() -> None:
    from edu_law_eval.scope_probe import PROBE_SETS

    cases = load_probe_cases(BENCHMARKS / "scope-probe-v2.json")
    assert len(cases) == 42
    assert PROBE_SETS["scope-probe-v2.json"][1] == 38  # declared before measuring (F28.2f)


def test_qwen_only_scores_the_same_output_raw_and_checked() -> None:
    from edu_law_eval.scope_probe import qwen_only_documents, qwen_only_rows
    from edu_law_rag.workflow.scope_extraction import _Extraction

    assert qwen_only_documents((), ()) == DOCUMENTS
    assert qwen_only_documents((), (2012, 2023)) == (DOCUMENTS[0], DOCUMENTS[2])
    assert qwen_only_documents((DOCUMENTS[1],), (2023,)) == (DOCUMENTS[1],)

    class Proposer:
        async def propose(self, question: str) -> _Extraction:
            return _Extraction.model_validate({"regulations": [
                {"quote": "quy chế năm 2014", "regulation": "5115/2014"}],  # not in the question
                "admissionYears": []})

    case = ScopeCase("y", "B", "Theo quy chế đào tạo đại học 2014 thì sao?", (DOCUMENTS[1],))
    raw, checked, hybrid, always = asyncio.run(qwen_only_rows([case], Proposer()))
    assert raw[0]["verdict"] == "EXACT"
    assert checked[0]["verdict"] == "SUPERSET"
    assert hybrid[0]["verdict"] == "SUPERSET"  # the regexes do not read "đại học 2014" either
    assert always[0]["verdict"] == "SUPERSET"
    assert checked[0]["rejections"] == ["regulation:5115/2014:NOT_QUOTED"]


def test_the_always_arm_uses_the_call_even_without_a_regex_cue() -> None:
    """F28.3b: QWEN_ALWAYS_V1 scored from the same call; gated QWEN_V1 ignores it here."""
    from edu_law_eval.scope_probe import qwen_only_rows
    from edu_law_rag.workflow.question_scope import unresolved_scope_cues
    from edu_law_rag.workflow.scope_extraction import _Extraction

    question = "Quy chế đang dùng hiện giờ quy định gì về học lại?"
    assert unresolved_scope_cues(question) == ()

    class Proposer:
        async def propose(self, question: str) -> _Extraction:
            return _Extraction.model_validate({"regulations": [
                {"quote": "Quy chế đang dùng hiện giờ", "regulation": "LATEST"}],
                "admissionYears": []})

    case = ScopeCase("z", "B", question, (DOCUMENTS[2],))
    _, checked, gated, always = asyncio.run(qwen_only_rows([case], Proposer()))
    assert checked[0]["verdict"] == "EXACT"
    assert gated[0]["verdict"] == "SUPERSET"
    assert always[0]["verdict"] == "EXACT"


def test_the_study_period_rule_needs_every_study_year_in_2010_2013() -> None:
    from edu_law_eval.scope_probe import qwen_only_documents

    assert qwen_only_documents((), (), (2011, 2012)) == (DOCUMENTS[0],)
    assert qwen_only_documents((), (), (2012, 2016)) == DOCUMENTS
    assert qwen_only_documents((), (2019,), (2012,)) == (DOCUMENTS[1],)  # admission decides


def test_probe_v3_is_registered_with_its_declared_gate() -> None:
    from edu_law_eval.scope_probe import PROBE_SETS

    assert len(load_probe_cases(BENCHMARKS / "scope-probe-v3.json")) == 43
    assert PROBE_SETS["scope-probe-v3.json"][1] == 39  # declared before measuring (F28.2j)



def test_probe_v4_is_registered_with_its_declared_gate() -> None:
    from edu_law_eval.scope_probe import PROBE_SETS

    assert len(load_probe_cases(BENCHMARKS / "scope-probe-v4.json")) == 40
    assert PROBE_SETS["scope-probe-v4.json"][1] == 36  # declared before measuring (F28.3)
