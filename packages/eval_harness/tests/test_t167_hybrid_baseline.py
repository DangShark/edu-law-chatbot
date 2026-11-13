import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval.answer_judge import JudgeResult, JudgeStatus
from edu_law_eval.diagnostic_budget import DiagnosticStop
from edu_law_eval.native_baselines import NativeHit
from edu_law_eval.retrieval_scoring import FinalContextUnit
from edu_law_eval.t167_hybrid_baseline import (
    LedgerCompletion,
    LedgerGenerator,
    answer_llm,
    check_freeze,
    pending_cases,
    qwen_json,
    report,
    run_case,
    run_grounded_case,
)
from edu_law_rag.providers.chat import (
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod

GOLD = "node:vnu_qd_3626_2022:attached_regulation:article_5:clause_1"
OTHER = "node:vnu_qd_3626_2022:attached_regulation:article_9"


def chunk(index: int) -> SimpleNamespace:
    return SimpleNamespace(id=f"c{index}", text=f"text {index}", source="fixture.md",
                           metadata={"document_id": "vnu_qd_3626_2022"}, score=1.0 / index)


class FakePipeline:
    def __init__(self, generator, failure=None):
        self.generator, self.failure, self.retrieved = generator, failure, []

    def retrieve(self, question, top_k):
        self.retrieved.append(top_k)
        return [chunk(i) for i in range(1, top_k + 1)]

    def answer(self, question, top_k):
        evidences = self.retrieve(question, top_k)
        text = self.generator.generate(question, evidences)
        if self.failure is not None:
            raise self.failure
        return SimpleNamespace(answer=text, citations=["E2"], evidences=evidences)


class FakeNative:
    def __init__(self, text="Đáp án [E2]"):
        self.text = text

    def generate(self, question, evidences):
        return self.text


class FakeBridge:
    """Chunk c2 shows the gold node in full; c1 names it but shows it cut (no credit)."""

    def convert(self, hits, *, method):
        assert method == "B2_HYBRID"
        return tuple(Evidence(node_id=OTHER if h.chunk_id != "c2" else GOLD,
                              document_id="vnu_qd_3626_2022", text=h.text,
                              hierarchy_path=("Điều 5",), page_start=3, page_end=3,
                              retrieval_methods=(RetrievalMethod.DENSE,), score=h.score)
                     for h in hits)

    def metric_units(self, hits):
        return tuple(FinalContextUnit(node_id=h.chunk_id, text=h.text, self_visible=False,
                                      document_id="vnu_qd_3626_2022",
                                      covered_node_ids=(GOLD,) if h.chunk_id == "c2" else ())
                     for h in hits)


class FakeJudge:
    def __init__(self):
        self.inputs = []

    def evaluate(self, item):
        self.inputs.append(item)
        if item.answer is None:
            return JudgeResult(case_id=item.case_id, stage=item.stage,
                               status=JudgeStatus.NO_ANSWER, citation_score=0,
                               reasoning_score=0, conclusion_score=0, error_type="NO_ANSWER")
        return JudgeResult(case_id=item.case_id, stage=item.stage, status=JudgeStatus.SCORED,
                           citation_score=1, reasoning_score=1, conclusion_score=1)


class FakeSources:
    def resolve(self, node_id):
        return SimpleNamespace(document_number="3626/QĐ-ĐHQGHN", document_id="vnu_qd_3626_2022")


CASE = {"caseId": "bench-001", "caseType": "DIRECT", "question": "Hỏi gì?",
        "referenceAnswer": "Đáp", "reasoning": {"type": "R1", "expectedRoute": "HYBRID_RAG"},
        "evidence": [{"evidenceId": "ev1", "nodeId": GOLD, "documentId": "vnu_qd_3626_2022",
                      "quote": "q"}]}


def make(tmp_path: Path, native=None, failure=None):
    generator = LedgerGenerator(native or FakeNative(), tmp_path / "answer.jsonl", cap=5)
    return generator, FakePipeline(generator, failure), FakeJudge()


def test_answer_is_judged_with_native_citations_and_canonical_recall(tmp_path):
    generator, pipeline, judge = make(tmp_path)
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=())
    assert pipeline.retrieved == [20, 5]
    assert row["actualResponseType"] == "ANSWER" and row["behaviorMatched"]
    assert row["rankingPrefixMatches"] and len(row["rankingChunkIds"]) == 20
    assert row["recallAt"] == {"top-5": {"recall": 1.0, "allFound": True}}
    citation = judge.inputs[0].citations[0]
    assert (citation.evidence_id, citation.node_id, citation.canonical_page) == ("E2", GOLD, 3)
    assert row["judgeScore"]["status"] == "SCORED" and row["rejectedAnswer"] is None


def test_rejected_answer_keeps_raw_output_and_is_not_retried(tmp_path):
    generator, pipeline, judge = make(tmp_path, FakeNative("không trích dẫn"),
                                      ValueError("Answer does not cite any evidence label"))
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=())
    assert row["actualResponseType"] == "NO_ANSWER" and not row["behaviorMatched"]
    assert row["answerError"] == "BASELINE:ValueError"
    assert row["rejectedAnswer"] == "không trích dẫn" and generator.calls == 1
    assert judge.inputs[0].answer is None and row["judgeScore"]["status"] == "NO_ANSWER"
    assert len(row["answerContext"]) == 5


def test_provider_failure_is_an_error_row(tmp_path):
    class Outage(Exception):
        pass

    generator, pipeline, judge = make(tmp_path, failure=Outage())
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=(Outage,))
    assert row["actualResponseType"] == "ERROR" and row["answerError"] == "PROVIDER:Outage"


def test_behaviour_case_is_answered_but_never_matches(tmp_path):
    generator, pipeline, judge = make(tmp_path)
    case = {**CASE, "caseType": "OUT_OF_SCOPE", "evidence": [],
            "reasoning": {"type": None, "expectedRoute": "GENERAL_LLM"}}
    row = run_case(case, "heldout", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=())
    assert row["expectedBehavior"] == "GENERAL_ANSWER" and not row["behaviorMatched"]
    assert row["recallAt"] is None and row["rankingRecallAt"] is None


def test_answer_cap_stops_before_sending(tmp_path):
    generator = LedgerGenerator(FakeNative(), tmp_path / "answer.jsonl", cap=1)
    generator.generate("q", [])
    with pytest.raises(DiagnosticStop, match="ANSWER_CAP"):
        generator.generate("q", [])
    assert LedgerGenerator(FakeNative(), tmp_path / "answer.jsonl", cap=1).calls == 1


def test_report_groups_answers_and_recall(tmp_path):
    generator, pipeline, judge = make(tmp_path)
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=())
    output = Path("out")
    (tmp_path / output).mkdir()
    (tmp_path / output / "rows.jsonl").write_text(json.dumps(row) + "\n", "utf-8")
    summary = report(tmp_path, output)
    assert summary["answers"]["ALL"]["strict"] == 1.0
    assert summary["answers"]["HYBRID_RAG"]["grounded"] == 1
    assert summary["retrievalAnswerContext"]["ALL"]["top-5"]["allFound"] == 1.0
    assert summary["retrievalRanking"]["dev"]["top-20"]["recall"] == 1.0
    # T167-C: grounded rows can abstain, so the report counts ABSTENTION too.
    assert summary["responseTypes"] == {"ANSWER": 1, "ABSTENTION": 0, "NO_ANSWER": 0,
                                        "ERROR": 0}


def test_native_hit_round_trip_preserves_order():
    from edu_law_eval.t167_hybrid_baseline import native_hits

    hits = native_hits([chunk(1), chunk(2)])
    assert [h.chunk_id for h in hits] == ["c1", "c2"] and isinstance(hits[0], NativeHit)


def test_report_counts_a_behaviour_case_once_when_type_repeats_case_type(tmp_path):
    generator, pipeline, judge = make(tmp_path)
    case = {**CASE, "caseType": "INSUFFICIENT_EVIDENCE", "evidence": [],
            "reasoning": {"type": "INSUFFICIENT_EVIDENCE", "expectedRoute": None}}
    row = run_case(case, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=())
    (tmp_path / "out").mkdir()
    (tmp_path / "out/rows.jsonl").write_text(json.dumps(row) + "\n", "utf-8")
    assert report(tmp_path, Path("out"))["answers"]["INSUFFICIENT_EVIDENCE"]["n"] == 1


def test_report_leaves_out_the_case_types_outside_the_measured_scope(tmp_path):
    """User 08-09/11: saved clarification and out-of-scope rows of earlier runs are not counted."""
    generator, pipeline, judge = make(tmp_path)
    rows = []
    for index, kind in enumerate(("CLARIFICATION", "OUT_OF_SCOPE", "INSUFFICIENT_EVIDENCE")):
        case = {**CASE, "caseId": f"case-{index}", "caseType": kind, "evidence": [],
                "reasoning": {"type": kind, "expectedRoute": None}}
        rows.append(run_case(case, "dev", pipeline=pipeline, generator=generator,
                             bridge=FakeBridge(), judge=judge, sources=FakeSources(),
                             provider_errors=()))
    (tmp_path / "out").mkdir()
    (tmp_path / "out/rows.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), "utf-8")
    summary = report(tmp_path, Path("out"))
    assert summary["rows"] == 1 and summary["answers"]["ALL"]["n"] == 1
    assert not {"CLARIFICATION", "OUT_OF_SCOPE"} & set(summary["answers"])
    assert summary["scoredBehaviour"]["cases"] == 1


def qwen_client(**overrides):
    settings = EmpirioLabsChatSettings.from_mapping(
        {"EMPIRIOLABS_API_KEY": "k"}, max_tokens=16384, timeout_seconds=240,
        enable_thinking=True, thinking_budget=1024)
    return EmpirioLabsChatClient(settings.model_copy(update=overrides))


def test_answer_llm_is_the_adaptive_deep_client_with_thinking():
    with qwen_client() as client:
        assert answer_llm(client) == {
            "provider": "EMPIRIOLABS", "model": "qwen3-5-4b", "temperature": 0,
            "enableThinking": True, "thinkingBudget": 1024, "maxTokens": 16384}
    with qwen_client(enable_thinking=False, thinking_budget=None) as client, \
            pytest.raises(ValueError, match="thinking on"):
        answer_llm(client)
    with pytest.raises(ValueError, match="EmpirioLabs DEEP"):
        answer_llm(SimpleNamespace(settings=None))


def test_answer_llm_is_part_of_the_freeze(tmp_path):
    first = {"model": "qwen3-5-4b", "enableThinking": True}
    check_freeze(tmp_path, {"answerLlm": first})
    check_freeze(tmp_path, {"answerLlm": first})
    with pytest.raises(SystemExit, match="changed since freeze"):
        check_freeze(tmp_path, {"answerLlm": {**first, "enableThinking": False}})


def test_truncated_model_output_is_a_rejected_answer_with_its_code(tmp_path):
    truncated = ProviderResponseError("EmpirioLabs output is incomplete",
                                      code=ProviderResponseCode.TRUNCATED)
    generator, pipeline, judge = make(tmp_path, failure=truncated)
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=(ProviderRequestError,))
    assert row["actualResponseType"] == "NO_ANSWER" and row["qwenCalls"] == 1
    assert row["answerError"] == "BASELINE:ProviderResponseError:TRUNCATED"


def test_transport_failure_is_an_error_but_a_local_cap_still_stops(tmp_path):
    generator, pipeline, judge = make(tmp_path, failure=ProviderRequestError("down"))
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=(ProviderRequestError,))
    assert row["actualResponseType"] == "ERROR"
    generator, pipeline, judge = make(tmp_path, failure=DiagnosticStop("ANSWER_CAP"))
    with pytest.raises(DiagnosticStop):
        run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                 judge=judge, sources=FakeSources(), provider_errors=(ProviderRequestError,))


class BudgetPipeline:
    """``answer``/``retrieve`` go through the retriever, as the native ``HybridRAG``."""

    def __init__(self, generator, retriever):
        self.generator, self.retriever = generator, retriever

    def retrieve(self, question, top_k):
        return self.retriever.retrieve_with_trace(question, top_k).evidences

    def answer(self, question, top_k):
        evidences = self.retrieve(question, top_k)
        text = self.generator.generate(question, evidences)
        return SimpleNamespace(answer=text, citations=["E2"], evidences=evidences)


@dataclass(frozen=True)
class Trace:
    evidences: list


class DepthRetriever:
    def __init__(self):
        self.depths = []

    def retrieve_with_trace(self, question, top_k):
        self.depths.append(top_k)
        return Trace(evidences=[chunk(i) for i in range(1, top_k + 1)])


def test_budget_mode_answers_from_the_capped_ranking_and_scores_byte_cutoffs(tmp_path):
    from edu_law_eval.native_baselines import BudgetedRetriever

    inner = DepthRetriever()
    # "text 1".."text 9" are 6 bytes (54), "text 10".. are 7: each would exceed 60, so skipped.
    retriever = BudgetedRetriever(inner, depth=40, budget=60)
    generator = LedgerGenerator(FakeNative(), tmp_path / "answer.jsonl", cap=5)
    row = run_case(CASE, "dev", pipeline=BudgetPipeline(generator, retriever),
                   generator=generator, bridge=FakeBridge(), judge=FakeJudge(),
                   sources=FakeSources(), provider_errors=())
    assert inner.depths == [40, 40]
    assert [u["chunkId"] for u in row["answerContext"]] == [f"c{i}" for i in range(1, 10)]
    assert row["answerContextBytes"] == 54 and row["rankingPrefixMatches"]
    assert len(row["rankingChunkIds"]) == 40
    assert set(row["recallAt"]) == {"top-5", "top-10", "top-20", "6KB", "12KB", "24KB"}
    assert {"top-40", "36KB"} <= set(row["rankingRecallAt"])


def test_budget_is_part_of_the_freeze(tmp_path):
    native = freeze_of(tmp_path, None)
    budget = freeze_of(tmp_path, 24000)
    assert "answerContextBytes" not in native
    assert (budget["answerContextBytes"], budget["candidateDepth"],
            budget["contextRule"]) == (24000, 40, "cap_context_bytes")
    assert budget["answerPostprocess"] == "THINKING_TAIL_V1" and "answerPostprocess" not in native


def freeze_of(tmp_path, context_bytes):
    from edu_law_eval import t167_hybrid_baseline as module

    original = module._sha
    module._sha = lambda path: "0" * 64
    try:
        return module.freeze(tmp_path, tmp_path, {"model": "qwen3-5-4b"}, context_bytes)
    finally:
        module._sha = original


class StripNative:
    """A generator whose model text leaked a trace; the cleaned answer is returned."""

    def __init__(self, raw, clean):
        self.raw, self.clean, self.last_raw = raw, clean, None

    def generate(self, question, evidences):
        self.last_raw = self.raw
        return self.clean


def test_stripped_answer_records_the_raw_size(tmp_path):
    raw = "    Wait.\n\n\nĐáp án [E2]"
    generator = LedgerGenerator(StripNative(raw, "Đáp án [E2]"), tmp_path / "a.jsonl", cap=5)
    row = run_case(CASE, "dev", pipeline=FakePipeline(generator), generator=generator,
                   bridge=FakeBridge(), judge=FakeJudge(), sources=FakeSources(),
                   provider_errors=())
    assert row["thinkingStripped"] and row["rawAnswerChars"] == len(raw)
    assert row["answer"] == "Đáp án [E2]"


def test_an_answer_over_the_judge_limit_counts_as_not_answered(tmp_path):
    long = "Đáp án [E2] " + "x" * 12_000
    generator, pipeline, judge = make(tmp_path, FakeNative(long))
    row = run_case(CASE, "dev", pipeline=pipeline, generator=generator, bridge=FakeBridge(),
                   judge=judge, sources=FakeSources(), provider_errors=())
    assert row["actualResponseType"] == "NO_ANSWER"
    assert row["answerError"] == "BASELINE:ANSWER_TOO_LONG"
    assert row["rejectedAnswer"] == long and judge.inputs[0].answer is None
    assert row["judgeScore"]["status"] == "NO_ANSWER" and not row["thinkingStripped"]


# T167-C: the baseline's GROUNDED_V1 stage -------------------------------------------------------

class GroundedPipeline:
    """Spends ``spend`` metered calls, then returns the scripted grounded result."""

    def __init__(self, ledger, *, status="ANSWER", failure=None, spend=2):
        self.retriever, self.ledger = DepthRetriever(), ledger
        self.status, self.failure, self.spend = status, failure, spend

    def answer(self, question):
        for _ in range(self.spend):
            self.ledger([{"role": "user", "content": question}], {"type": "object"})
        if self.failure is not None:
            raise self.failure
        evidences = [chunk(i) for i in range(1, 4)]
        if self.status == "ABSTAIN":
            return SimpleNamespace(status="ABSTAIN", answer="Không đủ căn cứ về học phí.",
                                   citations=[], evidences=evidences, verification="NOT_RUN",
                                   grounded={"abstention": "ALL_PARTS_INSUFFICIENT"})
        return SimpleNamespace(status="ANSWER", answer="Đáp án [E2]", citations=["E2"],
                               evidences=evidences, verification="PASS",
                               grounded={"llmCalls": self.spend})


def grounded_handle(tmp_path, **options):
    from edu_law_eval.native_baselines import GroundedHybrid

    ledger = LedgerCompletion(lambda messages, schema: "{}", tmp_path / "answer.jsonl", cap=40)
    pipeline = GroundedPipeline(ledger, **options)
    return GroundedHybrid(pipeline, lambda evidences, budget: evidences[:3], 24000, 40), ledger


def test_grounded_answer_row_meters_every_call_and_checks_the_packing(tmp_path):
    handle, ledger = grounded_handle(tmp_path)
    judge = FakeJudge()
    row = run_grounded_case(CASE, "dev", handle=handle, ledger=ledger, bridge=FakeBridge(),
                            judge=judge, sources=FakeSources(), provider_errors=())
    assert handle.pipeline.retriever.depths == [40]
    assert (row["actualResponseType"], row["verification"], row["qwenCalls"]) == (
        "ANSWER", "PASS", 2)
    assert row["rankingPrefixMatches"] and len(row["rankingChunkIds"]) == 40
    assert [u["chunkId"] for u in row["answerContext"]] == ["c1", "c2", "c3"]
    assert set(row["recallAt"]) == {"top-5", "top-10", "top-20", "6KB", "12KB", "24KB"}
    assert judge.inputs[0].citations[0].node_id == GOLD and row["reason"] is None


def test_grounded_abstention_is_an_abstention_with_its_reason(tmp_path):
    handle, ledger = grounded_handle(tmp_path, status="ABSTAIN", spend=1)
    case = {**CASE, "caseType": "INSUFFICIENT_EVIDENCE", "evidence": [],
            "reasoning": {"type": None, "expectedRoute": "HYBRID_RAG"}}
    judge = FakeJudge()
    row = run_grounded_case(case, "dev", handle=handle, ledger=ledger, bridge=FakeBridge(),
                            judge=judge, sources=FakeSources(), provider_errors=())
    assert (row["actualResponseType"], row["expectedBehavior"], row["behaviorMatched"]) == (
        "ABSTENTION", "ABSTENTION", True)
    assert row["reason"] == "Không đủ căn cứ về học phí." and row["answer"] is None
    assert judge.inputs[0].answer is None


def test_grounded_failure_is_a_coded_no_answer_on_the_context_it_would_read(tmp_path):
    class GroundedAnswerError(RuntimeError):
        code = "TRUNCATED"

    handle, ledger = grounded_handle(tmp_path, failure=GroundedAnswerError("cut"), spend=2)
    row = run_grounded_case(CASE, "dev", handle=handle, ledger=ledger, bridge=FakeBridge(),
                            judge=FakeJudge(), sources=FakeSources(), provider_errors=())
    assert row["actualResponseType"] == "NO_ANSWER" and row["qwenCalls"] == 2
    assert row["answerError"] == "BASELINE:GroundedAnswerError:TRUNCATED"
    assert row["verification"] is None and len(row["answerContext"]) == 3


def test_grounded_ledger_admits_a_case_only_when_its_worst_case_fits(tmp_path):
    sent = []
    ledger = LedgerCompletion(lambda messages, schema: sent.append(schema) or "{}",
                              tmp_path / "answer.jsonl", cap=12)
    ledger.reserve()
    assert ledger([], {"a": 1}) == "{}" and sent == [{"a": 1}]
    with pytest.raises(DiagnosticStop, match="ANSWER_CAP"):
        ledger.reserve()  # 1 + 12 > 12: the next case would not be admitted
    assert LedgerCompletion(lambda m, s: "{}", tmp_path / "answer.jsonl", cap=12).calls == 1
    full = LedgerCompletion(lambda m, s: "{}", tmp_path / "full.jsonl", cap=0)
    with pytest.raises(DiagnosticStop):
        full([], {})


def test_qwen_json_sends_the_stage_schema_as_the_response_format():
    from edu_law_rag.providers.output_schema import current_output_schema

    seen = []

    class Client:
        def complete_json(self, messages):
            seen.append((messages[0].content, current_output_schema()))
            return "{}"

    assert qwen_json(Client())([{"role": "user", "content": "q"}], {"type": "object"}) == "{}"
    assert seen == [("q", {"type": "object"})] and current_output_schema() is None


def test_grounded_freeze_pins_the_profile_and_the_grounded_package(tmp_path):
    from edu_law_eval import t167_hybrid_baseline as module

    package = tmp_path / module.GROUNDED_PACKAGE
    package.mkdir(parents=True)
    for name in ("answerer.py", "checks.py"):
        (package / name).write_text("x")
    original = module._sha
    module._sha = lambda path: "0" * 64
    try:
        frozen = module.freeze(tmp_path, tmp_path, {"model": "qwen3-5-4b"}, 24000, True)
    finally:
        module._sha = original
    assert (frozen["answerProfile"], frozen["answerContextBytes"], frozen["contextRule"],
            frozen["maxCallsPerCase"]) == ("GROUNDED_V1", 24000, "pack_balanced_context", 12)
    assert f"{module.GROUNDED_PACKAGE}/answerer.py" in frozen["hashes"]
    assert "hybrid_RAG/hybrid_rag/config.py" in frozen["hashes"]


def test_the_grounded_run_skips_the_case_types_outside_the_measured_scope():
    cases = [{"caseId": f"b{i}", "caseType": kind} for i, kind in enumerate(
        ("DIRECT", "CLARIFICATION", "OUT_OF_SCOPE", "INSUFFICIENT_EVIDENCE", "DIRECT"))]
    done = {"b0": {}}
    assert [c["caseId"] for c in pending_cases(cases, done, grounded=True, limit=None)] == [
        "b3", "b4"]
    assert [c["caseId"] for c in pending_cases(cases, done, grounded=False, limit=2)] == [
        "b1", "b2"]
