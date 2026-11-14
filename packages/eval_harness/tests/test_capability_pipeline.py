import json

import pytest
from capability_fixture import (
    N_2010,
    N_2022,
    N_A,
    N_C3,
    N_L1,
    N_L2,
    REPO,
    TREE,
    FakeJudge,
    load_bank,
    source,
    write_bank,
    write_run,
)
from edu_law_eval.answer_judge import (
    JUDGE_PROMPT_SHA256,
    AnswerJudge,
    JudgeInstructionProfile,
    judge_prompt_sha256,
)
from edu_law_eval.behavior_judge import MeaningJudge
from edu_law_eval.capability.answer_scoring import (
    T9_MEANING_SHA256,
    T9_MEANING_SYSTEM,
    CaseScorer,
    required_claims,
)
from edu_law_eval.capability.cli import main
from edu_law_eval.capability.judge_journal import JournalingProvider
from edu_law_eval.capability.pipeline import score_runs, write_outputs
from edu_law_eval.capability.run_contract import RunContractError, load_run
from edu_law_eval.capability.tree_index import TreeIndex
from edu_law_rag.retrieval.sources import SourceResolver

# Changing the judge prompt changes every score: update only with a recorded user decision.
LOCKED_PROMPT_SHA256 = "9d281f2ee0a308b958c159edeac2c67386e3a67915edb6af442f66bf68b200e0"


def answer(text, *units, route=None, labels=()):
    return {"responseType": "ANSWER", "answerText": text, "citationLabels": list(labels),
            "contextUnits": list(units), "route": route}


def adaptive_records():
    return {
        "cap-001": answer("ý-chính.", source(N_A), route="HYBRID_RAG",
                          labels=["Quy chế 2014, Điều 20, khoản 1, điểm a"]),
        "cap-002": answer("ý-neo và ý-đích. Quy chế 2014, Điều 20, khoản 3.", source(N_A),
                          source(N_C3), route="HIERARCHICAL_RAG"),
        "cap-003": answer("ý-neo và ý-đích", source(N_C3), route="HYBRID_RAG"),
        "cap-004": answer("mục-một, mục-hai. Quy chế 2014, Điều 30, khoản 1; Quy chế 2014, "
                          "Điều 31, khoản 2.", source(N_L1), source(N_L2),
                          route="HIERARCHICAL_RAG"),
        "cap-005": {"responseType": "ABSTENTION", "answerText": "chưa-đủ-căn-cứ trong quy chế.",
                    "route": "HIERARCHICAL_RAG"},
        "cap-006": answer("ý-2010; ý-2022. Quy chế 2010, Điều 29, khoản 2; Quy chế 2022, Điều "
                          "23, khoản 2.", source(N_2010), source(N_2022), route="HYBRID_RAG"),
    }


def baseline_records():
    derived = {"text": "Tóm tắt do mô hình viết.", "kind": "DERIVED", "documentIds": []}
    return {
        "cap-001": answer("ý-chính. Quy chế 2014, Điều 99.", source(N_A)),  # made-up Điều
        "cap-002": answer("ý-neo, sai-lập-luận. Quy chế 2014, Điều 20, khoản 3.", source(N_A)),
        "cap-004": answer("mục-một. Quy chế 2014, Điều 30, khoản 1.", source(N_L1)),
        "cap-005": answer("Quy chế quy định rõ: 10 phút."),
        "cap-006": answer("ý-2010; ý-2022. Điều 29 khoản 2.", derived, source(N_2010)),
    }  # cap-003 stays an ERROR record


@pytest.fixture(scope="module")
def shared():
    return TreeIndex(TREE), SourceResolver(clean_tree_path=TREE, repository_root=REPO)


def scorer_for(bench, provider, shared):
    tree, sources = shared
    return CaseScorer(
        answer_judge=AnswerJudge(provider, sources,
                                 instruction_profile=JudgeInstructionProfile.REQUIRED_CLAIMS_V1,
                                 required_claims=required_claims(bench)),
        meaning_judge=MeaningJudge(provider, system=T9_MEANING_SYSTEM), tree=tree,
        sources=sources)


def scored(tmp_path, shared, live=True, cap=100):
    bench = load_bank(tmp_path)
    runs = [load_run(write_run(tmp_path / "a", bench, "ADAPTIVE", adaptive_records()), bench),
            load_run(write_run(tmp_path / "b", bench, "LIGHTRAG", baseline_records()), bench)]
    fake = FakeJudge()
    provider = JournalingProvider(fake if live else None, tmp_path / "journal.jsonl", cap)
    result = score_runs(bench, runs, scorer_for(bench, provider, shared))
    return bench, runs, fake, provider, result


def row(result, system, case_id):
    return next(r for r in result.rows if r["system"] == system and r["caseId"] == case_id)


def test_prompt_is_locked_and_legacy_unchanged():
    assert judge_prompt_sha256(JudgeInstructionProfile.REQUIRED_CLAIMS_V1) == LOCKED_PROMPT_SHA256
    # The ADR-0119 LEGACY prompt used for v2.3 and T164 stays byte for byte the same.
    assert judge_prompt_sha256(JudgeInstructionProfile.LEGACY) == JUDGE_PROMPT_SHA256 == (
        "7025b82b4925677b203a493bce1ebeb76a131f10cf66d84b92968ce403107801")


def test_t9_meaning_prompt_is_locked_and_t164_prompt_unchanged():
    from edu_law_eval.behavior_judge import MEANING_PROMPT_SHA256
    assert T9_MEANING_SHA256 == (
        "da245769d0d3126f2be0600ac30920a5b6562e6c6fb99c1ca11fd820e52dd96c")
    assert MEANING_PROMPT_SHA256 == (
        "8253ba99e0ea1b32b3b4b06256a665e531c6cf1dd3a891c1bc4c16f987d514c3")


def test_answer_scores_follow_adr_0119(tmp_path, shared):
    _, _, fake, _, result = scored(tmp_path, shared)
    a1 = row(result, "ADAPTIVE", "cap-001")
    assert (a1["citation"], a1["reasoning"], a1["conclusion"], a1["strict"]) == (1, 1, 1, 1)
    assert a1["overall"] == 1 and a1["routeCorrect"] is True
    assert a1["citedNodeIds"] == [N_A]
    a3 = row(result, "ADAPTIVE", "cap-003")  # no citation at all: Citation = 0
    assert (a3["citation"], a3["overall"], a3["routeCorrect"]) == (0, 2 / 3, False)
    assert row(result, "ADAPTIVE", "cap-006")["routeCorrect"] is None  # T6A has no route gold
    # Made-up Điều and a citation outside the retrieved context both fail Citation.
    assert row(result, "LIGHTRAG", "cap-001")["citation"] == 0
    b2 = row(result, "LIGHTRAG", "cap-002")
    assert (b2["citation"], b2["reasoning"], b2["conclusion"]) == (0, 0, 0)
    assert b2["evidence"]["FINAL"]["recall"] == 0.0  # ANCHOR alone is only acceptable (F08)
    assert row(result, "LIGHTRAG", "cap-003")["judgeStatus"] == "NO_ANSWER"
    # Unresolved regulation resolves to the candidate present in the context.
    b6 = row(result, "LIGHTRAG", "cap-006")
    assert b6["citedNodeIds"] == [N_2010] and b6["citation"] == 1
    # Only REQUIRED claims reach the judge; no system name does.
    answer_bodies = [b for b in fake.bodies if "requiredClaims" in b]
    assert all("ý-phụ" not in json.dumps(b, ensure_ascii=False) for b in answer_bodies)
    assert not any(name in json.dumps(fake.bodies) for name in ("ADAPTIVE", "LIGHTRAG"))


def test_t9_uses_the_meaning_rule(tmp_path, shared):
    _, _, _, _, result = scored(tmp_path, shared)
    a5, b5 = row(result, "ADAPTIVE", "cap-005"), row(result, "LIGHTRAG", "cap-005")
    assert a5["judge"] == "MEANING_JUDGE" and a5["overall"] == 1 and a5["strict"] == 1
    assert b5["overall"] == 0


def test_report_and_outputs(tmp_path, shared):
    bench, runs, fake, provider, result = scored(tmp_path, shared)
    adaptive = result.report["systems"]["ADAPTIVE"]
    assert adaptive["router"]["accuracy"]["n"] == 4 and adaptive["router"]["accuracy"]["k"] == 3
    assert adaptive["hiddenExposedPairs"]["pairs"] == 1
    assert "router" not in result.report["systems"]["LIGHTRAG"]
    comparison = result.report["comparisons"]["LIGHTRAG"]
    assert comparison["overall"]["status"] == "COMPLETE"
    assert comparison["overall"]["primaryContrasts"] == 1
    # F31.3 (user 14/11): no McNemar and no Bonferroni family, whatever the number of baselines.
    assert "strictMcNemar" not in comparison
    write_outputs(tmp_path / "out", bench, runs, result, judge_manifest={"provider": "FAKE"},
                  tree_sha256="t", judge_calls=provider.calls)
    report = json.loads((tmp_path / "out/report.json").read_text(encoding="utf-8"))
    assert report["meta"]["complete"] is True
    assert report["meta"]["judge"]["answerProfile"] == "REQUIRED_CLAIMS_V1"
    assert report["meta"]["judge"]["answerPromptSha256"] == LOCKED_PROMPT_SHA256
    markdown = (tmp_path / "out/report.md").read_text(encoding="utf-8")
    assert "| T7 |" in markdown
    assert "McNemar" not in markdown and "hiệu chỉnh" not in markdown


def test_replay_costs_nothing_and_matches(tmp_path, shared):
    _, _, fake, provider, first = scored(tmp_path, shared)
    calls = provider.calls
    _, _, _, replay, second = scored(tmp_path, shared, live=False)
    assert replay.calls == calls and fake.calls == calls
    assert [r["overall"] for r in first.rows] == [r["overall"] for r in second.rows]


def test_offline_without_journal_is_incomplete_not_zero(tmp_path, shared):
    _, _, _, _, result = scored(tmp_path, shared, live=False)
    failed = row(result, "ADAPTIVE", "cap-001")
    assert failed["judgeStatus"] == "EVALUATION_FAILED" and failed["overall"] is None
    assert result.judge_failed > 0


def test_cap_stops_scoring(tmp_path, shared):
    _, _, _, provider, result = scored(tmp_path, shared, cap=3)
    assert result.cap_reached and provider.calls == 3 and result.report == {}


def test_many_units_are_merged_for_the_judge(tmp_path, shared):
    bench = load_bank(tmp_path)
    units = [source(N_A)] + [source(f"đoạn đệm số {i}.") for i in range(60)]
    record = load_run(write_run(tmp_path / "m", bench, "RAPTOR",
                                {"cap-001": answer("ý-chính. Quy chế 2014, Điều 20, khoản 1, "
                                                   "điểm a.", *units)}), bench).by_case()["cap-001"]
    item, cited = scorer_for(bench, FakeJudge(), shared).judge_input(bench.by_id()["cap-001"],
                                                                     record)
    assert len(item.retrieved_evidence) <= 40 and cited == [N_A]
    assert any(N_A in e.covered_node_ids for e in item.retrieved_evidence)


def test_citation_without_any_context_is_not_retrieved(tmp_path, shared):
    bench = load_bank(tmp_path)
    record = load_run(write_run(tmp_path / "n", bench, "RAPTOR", {
        "cap-001": answer("ý-chính. Quy chế 2014, Điều 20, khoản 1, điểm a.")}),
        bench).by_case()["cap-001"]
    scorer = scorer_for(bench, JournalingProvider(FakeJudge(), tmp_path / "j.jsonl", 5), shared)
    assert scorer.score(bench.by_id()["cap-001"], record, record_system())["citation"] == 0


def record_system():
    from edu_law_eval.capability.run_contract import SystemId
    return SystemId.RAPTOR


def test_resolve_falls_back_to_existing_parent_only_under_a_real_article(shared):
    from edu_law_eval.capability.legal_location import LegalLocation
    tree, _ = shared
    d14 = "vnu_qd_5115_2014"
    assert tree.resolve(LegalLocation(d14, 20, 3, "z")) == N_C3
    assert tree.resolve(LegalLocation(d14, 20, 1, "a")) == N_A
    assert not tree.exists(tree.resolve(LegalLocation(d14, 99, 1)))


def test_run_contract_violations(tmp_path):
    bench = load_bank(tmp_path)
    records = adaptive_records()
    with pytest.raises(RunContractError, match="only Adaptive"):
        load_run(write_run(tmp_path / "l", bench, "LIGHTRAG", records), bench)
    with pytest.raises(RunContractError, match="left its branch"):
        load_run(write_run(tmp_path / "f", bench, "FORCED_HYBRID", records), bench)
    directory = write_run(tmp_path / "m", bench, "RAPTOR", {})
    lines = (directory / "records.jsonl").read_text(encoding="utf-8").splitlines()[:-1]
    (directory / "records.jsonl").write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(RunContractError, match="missing"):
        load_run(directory, bench)
    bad = {"cap-001": answer("x", {"text": "y", "kind": "SOURCE", "documentIds": []})}
    with pytest.raises(RunContractError, match="SOURCE units"):
        load_run(write_run(tmp_path / "s", bench, "RAPTOR", bad), bench)


def test_cli_validate_and_offline_score(tmp_path, capsys):
    dataset, commitment = write_bank(tmp_path)
    from edu_law_eval.capability.dataset import load_committed_benchmark
    bench = load_committed_benchmark(dataset, commitment)
    run = write_run(tmp_path / "a", bench, "ADAPTIVE", adaptive_records())
    common = ["--dataset", str(dataset), "--commitment", str(commitment), "--run", str(run)]
    assert main(["validate", *common]) == 0
    assert '"ADAPTIVE"' in capsys.readouterr().out
    scoring = ["score", *common, "--output", str(tmp_path / "out"), "--tree", str(TREE),
               "--repository-root", str(REPO)]
    assert main(scoring) == 2  # nothing judged yet: incomplete, exit code says so
    with pytest.raises(SystemExit):
        main([*scoring, "--live"])


def test_a_real_provision_named_as_not_applicable_is_not_a_citation(tmp_path, shared):
    """F31.3 (user 14/11): "Điều 30 khoản 1 không áp dụng" outside the context passes the
    in-context check; a made-up provision named that way still counts and still fails it."""
    bench = load_bank(tmp_path)
    scorer = scorer_for(bench, FakeJudge(), shared)
    texts = {
        "real": "ý-chính. Quy chế 2014, Điều 20, khoản 1, điểm a. Lưu ý Quy chế 2014, Điều 30, "
                "khoản 1 không áp dụng ở đây.",
        "made-up": "ý-chính. Quy chế 2014, Điều 20, khoản 1, điểm a. Lưu ý Quy chế 2014, Điều 99 "
                   "không áp dụng ở đây.",
    }
    cited = {}
    for name, text in texts.items():
        record = load_run(write_run(tmp_path / name, bench, "RAPTOR", {
            "cap-001": answer(text, source(N_A))}), bench).by_case()["cap-001"]
        item, cited[name] = scorer.judge_input(bench.by_id()["cap-001"], record)
    assert cited["real"] == [N_A]
    assert cited["made-up"][0] == N_A and len(cited["made-up"]) == 2
    assert "article_99" in cited["made-up"][1]
