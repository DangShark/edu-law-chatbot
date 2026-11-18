import asyncio
import json
from types import SimpleNamespace

import pytest
from capability_fixture import N_A, N_C3, load_bank, node_text
from edu_law_eval.capability.adaptive_adapter import (
    AdaptiveRun,
    CallCapReached,
    CallCounter,
    CappedClient,
    citation_label,
    record_from_response,
    research_environment,
)
from edu_law_eval.capability.run_contract import SystemId, load_run
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    Citation,
    ClarificationResponse,
    ErrorResponse,
    GeneralAnswerResponse,
    Route,
)

D14 = "vnu_qd_5115_2014"


def citation(node=N_C3, number="5115/QĐ-ĐHQGHN", document=D14, path=("Điều 20", "Khoản 3")):
    return Citation(evidence_id="E1", node_id=node, document_id=document,
                    document_number=number,
                    hierarchy_path=(number, "Quy chế đính kèm", "Chương III", *path),
                    canonical_page=20)


def evidence(node=N_C3):
    return Evidence(node_id=node, document_id=D14, text=node_text(node),
                    hierarchy_path=("5115/QĐ-ĐHQGHN",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def answer(text="ý-neo và ý-đích [E1]", route=Route.HYBRID_RAG):
    return AnswerResponse(request_id="r", route=route, answer=text, citations=(citation(),))


def test_citation_label_matches_the_web_ui():
    assert citation_label(citation()) == "Quy chế 5115/QĐ-ĐHQGHN (2014) — Điều 20, Khoản 3"
    assert citation_label(citation(number="3079/QĐ-ĐHQGHN", document="vnu_qd_3079_2010",
                                   path=("Điều 51",))) == (
        "Quy chế 3079/QĐ-ĐHQGHN (2010) — Điều 51")


def test_every_response_type_becomes_what_the_user_saw():
    record = record_from_response("cap-001", answer(), (evidence(),), latency_ms=5, llm_calls=3)
    assert record.response_type.value == "ANSWER" and record.route == "HYBRID_RAG"
    assert record.citation_labels == ("Quy chế 5115/QĐ-ĐHQGHN (2014) — Điều 20, Khoản 3",)
    assert record.context_units[0].document_ids == (D14,)
    assert record.context_units[0].source_id == N_C3 and record.llm_calls == 3
    general = record_from_response("cap-001", GeneralAnswerResponse(
        request_id="r", answer="Câu chung."), ())
    assert general.route == "GENERAL_LLM" and "Không sử dụng" in general.answer_text
    abstain = record_from_response("cap-001", AbstentionResponse(
        request_id="r", route=Route.HIERARCHICAL_RAG, reason="Chưa đủ căn cứ."), ())
    assert (abstain.response_type.value, abstain.answer_text) == ("ABSTENTION", "Chưa đủ căn cứ.")
    clarify = record_from_response("cap-001", ClarificationResponse(
        request_id="r", question="Bạn khóa nào?", missing_slots=("ADMISSION_YEAR",)), ())
    assert clarify.response_type.value == "CLARIFICATION"
    error = record_from_response("cap-001", ErrorResponse(request_id="r", code="PROVIDER",
                                                          message="m"), ())
    assert (error.response_type.value, error.error_code) == ("ERROR", "PROVIDER")


class FakeWorkflow:
    def __init__(self, counter=None, fail_on=None, cap_on=None):
        self.calls, self.counter, self.fail_on, self.cap_on = [], counter, fail_on, cap_on

    async def run(self, question, context, **kwargs):
        self.calls.append((question, kwargs))
        if self.counter is not None:
            if self.cap_on and self.cap_on in question:
                self.counter.reached = True
                raise CallCapReached("cap")
            self.counter.reserve("deep")
        if self.fail_on and self.fail_on in question:
            raise KeyError("boom")
        snapshot = SimpleNamespace(evidence=(evidence(), evidence(N_A)))
        return SimpleNamespace(response=answer(route=kwargs.get("retrieval_route",
                                                                 Route.HIERARCHICAL_RAG)),
                               context_snapshots=(snapshot,))


def arm(bench, system, output, cap=100):
    counter = CallCounter(cap, output / "qwen-calls.jsonl")
    return AdaptiveRun(bench, system, output, {"ADAPTIVE_ANSWER_CONTEXT_BYTES": "24000"},
                       answer_model="qwen", code_revision="test", counter=counter), counter


@pytest.mark.parametrize("system,route", [(SystemId.ADAPTIVE, None),
                                          (SystemId.FORCED_HYBRID, Route.HYBRID_RAG),
                                          (SystemId.FORCED_HIERARCHICAL,
                                           Route.HIERARCHICAL_RAG)])
def test_arm_writes_a_valid_run_with_question_only(tmp_path, system, route):
    bench = load_bank(tmp_path)
    run, counter = arm(bench, system, tmp_path / "out")
    workflow = FakeWorkflow(counter)
    receipt = asyncio.run(run.run(workflow))
    assert receipt["complete"] and receipt["qwenCalls"] == len(bench.cases)
    assert [q for q, _ in workflow.calls] == [g.question for g in bench.cases]
    assert all(kw.get("retrieval_route") == route for _, kw in workflow.calls)
    loaded = load_run(tmp_path / "out", bench)
    assert loaded.manifest.system is system
    assert all(r.context_units for r in loaded.records)


def test_interrupted_case_is_recorded_not_rerun(tmp_path):
    bench = load_bank(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "progress.jsonl").write_text(json.dumps({"event": "START", "caseId": "cap-001"})
                                        + "\n", encoding="utf-8")
    run, counter = arm(bench, SystemId.ADAPTIVE, out)
    workflow = FakeWorkflow(counter)
    asyncio.run(run.run(workflow))
    records = {r.case_id: r for r in load_run(out, bench).records}
    assert records["cap-001"].error_code == "INTERRUPTED"
    assert "Câu hỏi cap-001?" not in [q for q, _ in workflow.calls]


def test_cap_discards_the_case_in_progress_and_resume_continues(tmp_path):
    bench = load_bank(tmp_path)
    out = tmp_path / "out"
    run, counter = arm(bench, SystemId.ADAPTIVE, out)
    receipt = asyncio.run(run.run(FakeWorkflow(counter, cap_on="cap-003")))
    assert receipt["stopReason"] == "QWEN_CAP" and receipt["records"] == 2
    run, counter = arm(bench, SystemId.ADAPTIVE, out)
    counter.calls = 2
    receipt = asyncio.run(run.run(FakeWorkflow(counter)))
    assert receipt["complete"]
    assert load_run(out, bench).by_case()["cap-003"].response_type.value == "ANSWER"


def test_workflow_exception_becomes_an_error_record(tmp_path):
    bench = load_bank(tmp_path)
    run, counter = arm(bench, SystemId.ADAPTIVE, tmp_path / "out")
    asyncio.run(run.run(FakeWorkflow(counter, fail_on="cap-002")))
    record = load_run(tmp_path / "out", bench).by_case()["cap-002"]
    assert record.error_code == "EXCEPTION_KeyError"


def test_output_of_another_arm_is_refused(tmp_path):
    bench = load_bank(tmp_path)
    arm(bench, SystemId.ADAPTIVE, tmp_path / "out")
    with pytest.raises(ValueError, match="another system"):
        arm(bench, SystemId.FORCED_HYBRID, tmp_path / "out")


def test_profile_overrides_stop_the_run():
    with pytest.raises(ValueError, match="overrides the research profile"):
        research_environment({"ADAPTIVE_ROUTER_PROFILE": "V7"})
    environment = research_environment({"EMPIRIOLABS_API_KEY": "k"})
    assert environment["ADAPTIVE_ROUTER_PROFILE"] == "V14_ENSEMBLE" and environment[  # ADR-0132
        "EMPIRIOLABS_API_KEY"] == "k"


def test_capped_client_counts_every_role_and_forwards(tmp_path):
    counter = CallCounter(1, tmp_path / "ledger.jsonl")
    client = CappedClient(SimpleNamespace(complete_json=lambda m: "{}", model="qwen"), counter,
                          "decision")
    assert client.complete_json([]) == "{}" and client.model == "qwen"
    with pytest.raises(CallCapReached):
        client.complete_json([])
    assert counter.reached and counter.calls == 1


def test_config_hash_ignores_the_shell_and_tracks_the_profile():
    """F39.2 (bug F32.B/F34.2): the hash covered all of os.environ, so another shell (PATH, a
    rotated key) refused a resume; it must cover the configuration only."""
    from edu_law_eval.capability.adaptive_adapter import config_sha256
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT

    profile = dict(RESEARCH_PROFILE_ENVIRONMENT)
    first = config_sha256(SystemId.ADAPTIVE, {**profile, "PATH": "/a", "QWEN_API_KEY": "k1"})
    assert first == config_sha256(SystemId.ADAPTIVE, {**profile, "PATH": "/b",
                                                      "QWEN_API_KEY": "k2", "TEMP": "x"})
    assert first != config_sha256(SystemId.ADAPTIVE,
                                  {**profile, "ADAPTIVE_CALCULATOR": "SERVER_V2"})
    # A behaviour flag the profile does not pin still changes the configuration.
    assert first != config_sha256(SystemId.ADAPTIVE, {**profile, "ADAPTIVE_RELATION_MAP_X": "ON"})
    assert first != config_sha256(SystemId.FORCED_HYBRID, profile)


class SlowTracedWorkflow(FakeWorkflow):
    """Cases overlap (each yields) and report their own calls in the response trace."""

    def __init__(self, counter):
        super().__init__(counter)
        self.in_flight = self.peak = 0

    async def run(self, question, context, **kwargs):
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        await asyncio.sleep(0.01)
        run = await super().run(question, context, **kwargs)
        self.in_flight -= 1
        trace = run.response.trace.model_copy(update={"provider_call_count": 3})
        return SimpleNamespace(response=run.response.model_copy(update={"trace": trace}),
                               context_snapshots=run.context_snapshots)


def test_parallel_cases_overlap_and_take_their_calls_from_the_trace(tmp_path):
    bench = load_bank(tmp_path)
    out = tmp_path / "out"
    run, counter = arm(bench, SystemId.FORCED_HIERARCHICAL, out)
    workflow = SlowTracedWorkflow(counter)
    receipt = asyncio.run(run.run(workflow, parallel=3))
    assert receipt["complete"] and workflow.peak > 1
    records = load_run(out, bench).records
    assert sorted(r.case_id for r in records) == sorted(g.case_id for g in bench.cases)
    assert all(r.llm_calls == 3 for r in records)
    with pytest.raises(ValueError, match="parallel"):
        asyncio.run(run.run(workflow, parallel=0))


def test_parallel_cases_stop_at_the_cap(tmp_path):
    bench = load_bank(tmp_path)
    run, counter = arm(bench, SystemId.ADAPTIVE, tmp_path / "out")
    receipt = asyncio.run(run.run(FakeWorkflow(counter, cap_on="cap-002"), parallel=2))
    assert receipt["stopReason"] == "QWEN_CAP" and not receipt["complete"]
