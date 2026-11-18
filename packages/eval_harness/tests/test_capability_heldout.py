"""F34.4: the held-out bank test-v1 through the shared scorer (synthetic cases only)."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from capability_fixture import N_A, N_C3, N_L1, R14, REPO, TREE, node_text, source, write_run
from edu_law_eval.answer_judge import AnswerJudge, JudgeInstructionProfile
from edu_law_eval.behavior_judge import MeaningJudge
from edu_law_eval.capability.answer_scoring import (
    A0_CLOSED_LIST_MEANING_SHA256,
    A0_CLOSED_LIST_MEANING_SYSTEM,
    T9_MEANING_SYSTEM,
    CaseScorer,
    required_claims,
)
from edu_law_eval.capability.cli import main
from edu_law_eval.capability.dataset import BenchmarkIntegrityError, load_committed_benchmark
from edu_law_eval.capability.heldout import HELDOUT_TAXONOMY, load_heldout_benchmark
from edu_law_eval.capability.pipeline import score_runs, write_outputs
from edu_law_eval.capability.report import render_markdown
from edu_law_eval.capability.run_contract import load_run
from edu_law_eval.capability.tree_index import TreeIndex
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.retrieval.sources import SourceResolver


def ev(eid: str, role: str, node: str, scoring: str) -> dict[str, Any]:
    return {"evidenceId": eid, "role": role, "scoring": scoring, "nodeId": node,
            "legalLocation": node, "quote": node_text(node)}


def claim(cid: str, text: str, tier: str, *evidence_ids: str) -> dict[str, Any]:
    return {"claimId": cid, "tier": tier, "text": text, "supportEvidenceIds": list(evidence_ids),
            "usesFacts": [], "usesCalculations": [], "derivation": "giả lập"}


def case(case_id: str, topology: str, reach: str, evidence: list[dict[str, Any]],
         claims: list[dict[str, Any]], *, operation: str = "APPLY",
         freshness: str = "NEW_SOURCE", pair: str | None = None,
         a0_scoring: str | None = None) -> dict[str, Any]:
    notes: dict[str, Any] = {"whyThisReach": "giả lập"}
    if a0_scoring:
        notes["a0Scoring"] = a0_scoring
    return {
        "caseId": case_id, "freshness": freshness, "variantOf": [], "pairId": pair,
        "axes": {"topology": topology, "reach": reach, "operation": operation,
                 "applicability": "NAMED"},
        "questionFamilyId": f"family-{case_id}", "question": f"Câu hỏi {case_id}?",
        "userFacts": ["dữ-kiện-không-gửi-cho-hệ-thống"], "applicability": {},
        "evidence": evidence, "relations": [], "calculations": [],
        "referenceAnswer": f"Đáp án mẫu {case_id}.", "requiredClaims": claims,
        "prohibitedClaims": [], "nearestProvisions": [f"{R14}:article_18"] if not evidence else [],
        "authoringNotes": notes,
    }


def cases() -> list[dict[str, Any]]:
    a2_evidence = [ev("ev-1", "ANCHOR", N_A, "ACCEPTABLE"), ev("ev-2", "TARGET", N_C3, "REQUIRED")]
    a2_claims = [claim("claim-1", "ý-đích", "REQUIRED", "ev-2"),
                 claim("claim-2", "ý-bên-lề", "OPTIONAL", "ev-1")]
    return [
        case("test-001", "A0", "NA", [], [claim("claim-1", "chưa-đủ-căn-cứ", "REQUIRED")],
             operation="ABSTAIN"),
        case("test-002", "A0", "NA", [], [claim("claim-1", "chưa-đủ-căn-cứ", "REQUIRED")],
             operation="ABSTAIN", a0_scoring="danh sách đóng"),
        case("test-003", "A1", "LEXICAL", [ev("ev-1", "ANCHOR", N_L1, "REQUIRED")],
             [claim("claim-1", "ý-chính", "REQUIRED", "ev-1")], operation="READ",
             freshness="VARIANT"),
        case("test-004", "A2", "HIDDEN", a2_evidence, a2_claims, pair="pair-01"),
        case("test-005", "A2", "LEXICAL", a2_evidence, a2_claims, pair="pair-01"),
    ]


def write_bank(directory: Path, items: list[dict[str, Any]] | None = None,
               **override: Any) -> tuple[Path, Path]:
    items = cases() if items is None else items
    directory.mkdir(parents=True, exist_ok=True)
    dataset = directory / "test-bank.json"
    dataset.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    commitment = directory / "test-commitment.json"
    commitment.write_text(json.dumps({
        "schemaVersion": "test-benchmark-commitment-v1", "status": "LOCKED",
        "datasetSha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "rows": len(items), "pairs": len({c["pairId"] for c in items if c["pairId"]}),
        "countsByTopology": dict(Counter(c["axes"]["topology"] for c in items)),
        "countsByReach": dict(Counter(c["axes"]["reach"] for c in items)),
        "countsByOperation": dict(Counter(c["axes"]["operation"] for c in items)),
        "countsByFreshness": dict(Counter(c["freshness"] for c in items)),
        **override,
    }), encoding="utf-8")
    return dataset, commitment


class RecordingJudge:
    """Meaning: 1 when the response says "chưa-đủ-căn-cứ" or, for the closed-list prompt only,
    "không thuộc các trường hợp". Answer: conclusion 1 when every required claim is present."""

    model = "fake-judge"

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def complete_json(self, messages: list[ChatMessage]) -> str:
        system, body = messages[0].content, json.loads(messages[1].content)
        self.calls.append((system, body))
        if "response" in body:
            closed = system.startswith(A0_CLOSED_LIST_MEANING_SYSTEM[:200]) and (
                "Trường hợp riêng của câu này" in system)
            said = "chưa-đủ-căn-cứ" in body["response"] or (
                closed and "không thuộc các trường hợp" in body["response"])
            return json.dumps({"conveysInsufficient": int(said), "reason": "giả lập"})
        conclusion = int(all(c["text"] in body["answer"] for c in body["requiredClaims"]))
        return json.dumps({"citationScore": 1, "reasoningScore": 1, "conclusionScore": conclusion,
                           "citationReason": "-", "reasoningReason": "-",
                           "conclusionReason": "-", "errorType": None})


@pytest.fixture(scope="module")
def shared() -> tuple[TreeIndex, SourceResolver]:
    return TreeIndex(TREE), SourceResolver(clean_tree_path=TREE, repository_root=REPO)


def scorer(bench: Any, judge: RecordingJudge, shared: Any, closed: bool = True) -> CaseScorer:
    tree, sources = shared
    return CaseScorer(
        answer_judge=AnswerJudge(judge, sources,
                                 instruction_profile=JudgeInstructionProfile.REQUIRED_CLAIMS_V1,
                                 required_claims=required_claims(bench)),
        meaning_judge=MeaningJudge(judge, system=T9_MEANING_SYSTEM), tree=tree, sources=sources,
        closed_list_meaning_judge=(MeaningJudge(judge, system=A0_CLOSED_LIST_MEANING_SYSTEM)
                                   if closed else None))


def records() -> dict[str, dict[str, Any]]:
    def answer(text: str, *units: dict[str, Any]) -> dict[str, Any]:
        return {"responseType": "ANSWER", "answerText": text, "citationLabels": [],
                "contextUnits": list(units), "route": "HIERARCHICAL_RAG"}
    return {
        "test-001": {"responseType": "ABSTENTION", "answerText": "chưa-đủ-căn-cứ.",
                     "route": "HYBRID_RAG"},
        "test-002": answer("Không, vì không thuộc các trường hợp quy chế nêu."),
        "test-003": answer("ý-chính. Quy chế 2014, Điều 30, khoản 1.", source(N_L1)),
        "test-004": answer("ý-đích. Quy chế 2014, Điều 20, khoản 3.", source(N_A), source(N_C3)),
        "test-005": answer("ý-khác.", source(N_A)),
    }


def test_the_gold_is_read_from_the_bank_not_derived(tmp_path: Path) -> None:
    bench = load_committed_benchmark(*write_bank(tmp_path))
    assert bench.taxonomy is HELDOUT_TAXONOMY
    gold = bench.by_id()
    a2 = gold["test-004"]
    assert (a2.capability, a2.required_evidence_ids, a2.acceptable_evidence_ids) == (
        "A2", ("ev-2",), ("ev-1",))
    assert [c.claimId for c in a2.required_claims] == ["claim-1"]  # OPTIONAL is never scored
    assert a2.axes == {"reach": "HIDDEN", "operation": "APPLY", "applicability": "NAMED",
                       "freshness": "NEW_SOURCE"}
    assert a2.exposure == "HIDDEN" and a2.cluster_id == gold["test-005"].cluster_id == "pair-01"
    assert gold["test-001"].insufficient and not gold["test-001"].closed_list_a0
    assert gold["test-002"].closed_list_a0 and not gold["test-003"].insufficient
    assert gold["test-001"].nearest_node_ids == (f"{R14}:article_18",)


@pytest.mark.parametrize("broken, message", [
    (lambda c: c[0].update(evidence=[ev("ev-1", "ANCHOR", N_A, "REQUIRED")]), "A0 must have"),
    (lambda c: c[2]["evidence"][0].update(scoring="ACCEPTABLE"), "no REQUIRED evidence"),
    (lambda c: c[2]["evidence"][0].pop("scoring"), "without explicit scoring"),
    (lambda c: c[4]["axes"].update(reach="HIDDEN"), "one HIDDEN and one LEXICAL"),
    (lambda c: c[2]["authoringNotes"].update(a0Scoring="x"), "a0Scoring outside A0"),
    (lambda c: c[2]["requiredClaims"][0].update(supportEvidenceIds=["ev-9"]), "unknown evidence"),
])
def test_integrity_rules(tmp_path: Path, broken: Any, message: str) -> None:
    items = cases()
    broken(items)
    with pytest.raises(BenchmarkIntegrityError, match=message):
        load_committed_benchmark(*write_bank(tmp_path, items))


def test_only_the_locked_bytes_and_counts_load(tmp_path: Path) -> None:
    dataset, _ = write_bank(tmp_path)
    with pytest.raises(BenchmarkIntegrityError, match="differs from the locked"):
        load_heldout_benchmark(dataset, expected_sha256="0" * 64)
    with pytest.raises(BenchmarkIntegrityError, match="countsByFreshness"):
        load_committed_benchmark(*write_bank(tmp_path / "c", countsByFreshness={"VARIANT": 5}))


def test_scores_reports_and_the_a0_closed_list_rule(tmp_path: Path, shared: Any) -> None:
    bench = load_committed_benchmark(*write_bank(tmp_path))
    runs = [load_run(write_run(tmp_path / "a", bench, "ADAPTIVE", records()), bench)]
    judge = RecordingJudge()
    result = score_runs(bench, runs, scorer(bench, judge, shared))
    rows = {r["caseId"]: r for r in result.rows}
    assert rows["test-001"]["judge"] == "MEANING_JUDGE" and rows["test-001"]["overall"] == 1
    closed = rows["test-002"]
    assert closed["judge"] == "MEANING_JUDGE_A0_CLOSED_LIST" and closed["overall"] == 1
    assert rows["test-004"]["overall"] == 1 and rows["test-005"]["conclusion"] == 0
    assert rows["test-004"]["axes"]["reach"] == "HIDDEN"
    assert rows["test-004"]["expectedRoute"] is None and rows["test-004"]["routeCorrect"] is None
    # Facts the bank keeps for authoring checks never reach the judge.
    assert "dữ-kiện-không-gửi-cho-hệ-thống" not in json.dumps(
        [body for _, body in judge.calls], ensure_ascii=False)
    systems = [system for system, _ in judge.calls]
    assert sum(s == A0_CLOSED_LIST_MEANING_SYSTEM for s in systems) == 1
    assert sum(s == T9_MEANING_SYSTEM for s in systems) == 1

    adaptive = result.report["systems"]["ADAPTIVE"]
    assert result.report["taxonomy"] == "test-v1"
    assert list(adaptive["byCapability"]) == ["A0", "A1", "A2"]
    assert adaptive["hiddenExposedPairs"]["pairs"] == 1
    # LEXICAL test-005 (no citation, wrong conclusion: 1/3) minus HIDDEN test-004 (1).
    assert adaptive["hiddenExposedPairs"]["overallExposedMinusHidden"] == pytest.approx(-2 / 3)
    assert adaptive["overall"]["evidence"]["FINAL"]["recall"] is not None  # A0 left out
    assert set(adaptive["byAxis"]) == {"reach", "operation", "applicability", "freshness"}
    assert adaptive["byAxis"]["freshness"]["VARIANT"]["n"] == 1
    assert adaptive["router"]["accuracy"]["n"] == 0  # test-v1 has no route gold
    markdown = render_markdown(result.report, bench.taxonomy)
    assert markdown.startswith("# test-v1") and "| A2 |" in markdown
    assert "Overall theo freshness" in markdown and "| T1 |" not in markdown
    write_outputs(tmp_path / "out", bench, runs, result, judge_manifest={"provider": "FAKE"},
                  tree_sha256="t", judge_calls=len(judge.calls))
    meta = json.loads((tmp_path / "out/report.json").read_text(encoding="utf-8"))["meta"]
    assert meta["dataset"] == "test-v1"
    assert meta["judge"]["a0ClosedListMeaningPromptSha256"] == A0_CLOSED_LIST_MEANING_SHA256


def test_a_closed_list_case_needs_its_meaning_judge(tmp_path: Path, shared: Any) -> None:
    bench = load_committed_benchmark(*write_bank(tmp_path))
    run = load_run(write_run(tmp_path / "a", bench, "ADAPTIVE", records()), bench)
    with pytest.raises(ValueError, match="closed-list meaning judge"):
        scorer(bench, RecordingJudge(), shared, closed=False).score(
            bench.by_id()["test-002"], run.by_case()["test-002"], run.manifest.system)


def test_the_a0_closed_list_prompt_is_locked_and_extends_t9() -> None:
    assert A0_CLOSED_LIST_MEANING_SYSTEM.startswith(T9_MEANING_SYSTEM)
    assert A0_CLOSED_LIST_MEANING_SHA256 == (
        "df5e818d9b8500a2df9f57f6aad1c0a6e01edb1aed94e7736796611f493f7cde")


def test_cli_validates_a_heldout_run(tmp_path: Path, capsys: Any) -> None:
    dataset, commitment = write_bank(tmp_path)
    bench = load_committed_benchmark(dataset, commitment)
    baseline = {k: {**v, "route": None} for k, v in records().items()}  # baselines have no route
    run = write_run(tmp_path / "a", bench, "LIGHTRAG", baseline)
    assert main(["validate", "--dataset", str(dataset), "--commitment", str(commitment),
                 "--run", str(run)]) == 0
    assert '"LIGHTRAG"' in capsys.readouterr().out


def test_the_repository_commitment_pins_the_user_locked_r5() -> None:
    """User 16/11/2026: test-v1 r5 is the held-out bank; the commitment may not drift."""
    from edu_law_eval.capability.heldout import HeldoutCommitment

    path = REPO / "data/benchmarks/test-v1.commitment.json"
    commitment = HeldoutCommitment.model_validate_json(path.read_text(encoding="utf-8"))
    assert commitment.datasetSha256 == (
        "b22e6d4e35ab42f74857abaefc3350bc3cf607f048be174f461f2f41144fcb88")
    assert (commitment.rows, commitment.pairs) == (200, 31)
    assert commitment.countsByTopology == {"A0": 22, "A1": 53, "A2": 22, "A3": 21, "A4": 12,
                                           "A5": 44, "A6": 26}
    assert commitment.countsByFreshness == {"NEW_SOURCE": 121, "VARIANT": 79}


def test_commitment_names_the_bank_in_reports(tmp_path: Path) -> None:
    """F47: test-v2 shares test-v1's schema; its reports must not say test-v1."""
    v1 = load_committed_benchmark(*write_bank(tmp_path / "v1"))
    assert v1.taxonomy.name == "test-v1"
    v2 = load_committed_benchmark(*write_bank(tmp_path / "v2", benchmark="test-v2"))
    assert v2.taxonomy.name == "test-v2" and v2.taxonomy.groups == v1.taxonomy.groups
