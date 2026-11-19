"""F49.2a: forced-Hierarchical retrieval only, scored with the capability evidence rule."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from capability_fixture import N_A, N_C3, load_bank, node_text
from edu_law_eval.capability.adaptive_adapter import CallCapReached, CallCounter
from edu_law_eval.capability.retrieval_probe import HierarchicalProbe, pack_row, probe_row, rows
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import WorkflowTrace

D14 = "vnu_qd_5115_2014"


def evidence(node: str) -> Evidence:
    return Evidence(node_id=node, document_id=D14, text=node_text(node),
                    hierarchy_path=("5115/QĐ-ĐHQGHN",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


PACK = {"packBytes": 10, "units": [{"nodeId": N_A, "origin": "ANCHOR_WINDOW", "kept": True}]}


def retrieval(*nodes: str) -> SimpleNamespace:
    trace = WorkflowTrace(provider_call_count=3, retrieval_plan={"intent": "APPLY"},
                          hierarchical_pack=PACK)
    pack = [evidence(n).model_dump(mode="json", by_alias=True) for n in (*nodes, N_C3)]
    return SimpleNamespace(status="READY", error_code=None, trace=trace,
                           evidence=tuple(evidence(n) for n in nodes),
                           diagnostics={"hierarchicalPackEvidence": pack,
                                        "bookIndexRelations": {N_C3: "GRAPH_V3:REQUIRES:1"}})


class FakeWorkflow:
    """Gives the T4 cases only the anchor; counts the forced-Hierarchical calls."""

    def __init__(self, counter: CallCounter | None = None, stop_after: int | None = None) -> None:
        self.calls: list[tuple[str, bool]] = []
        self.counter, self.stop_after = counter, stop_after

    async def retrieve(self, question: str, context: object, *, request_id: str,
                       bookrag_only: bool = False) -> SimpleNamespace:
        self.calls.append((question, bookrag_only))
        if self.stop_after is not None and len(self.calls) > self.stop_after:
            assert self.counter is not None
            self.counter.reached = True
            raise CallCapReached("cap")
        return retrieval(N_A)


def test_a_row_scores_the_context_with_the_capability_rule(tmp_path) -> None:
    bench = load_bank(tmp_path)
    # cap-002: the target is required, the anchor only acceptable
    gold = next(c for c in bench.cases if c.case_id == "cap-002")

    partial = probe_row(gold, retrieval(N_A), latency_ms=12.4)
    full = probe_row(gold, retrieval(N_A, N_C3), latency_ms=1)

    assert partial["evidence"]["FINAL"] == {"recall": 0.0, "allFound": False,
                                            "requiredFound": [], "acceptableFound": ["ev-1"]}
    assert full["evidence"]["FINAL"]["allFound"] is True
    assert partial["units"] == [{"nodeId": N_A, "bytes": len(node_text(N_A).encode())}]
    assert (partial["providerCalls"], partial["latencyMs"]) == (3, 12)
    assert partial["hierarchicalPack"] == PACK and partial["retrievalPlan"] == {"intent": "APPLY"}


def test_the_probe_forces_the_hierarchical_branch_and_resumes(tmp_path) -> None:
    bench = load_bank(tmp_path)
    out = tmp_path / "probe"
    counter = CallCounter(100, out / "qwen-calls.jsonl")
    flow = FakeWorkflow()
    receipt = asyncio.run(HierarchicalProbe(bench, out, {}, "test", counter).run(flow, parallel=2))

    assert receipt["complete"] and receipt["rows"] == len(bench.cases)
    assert all(forced for _, forced in flow.calls)
    assert receipt["grounded"] == 5 and receipt["allFound"] == 1  # cap-001 needs only the anchor
    again = FakeWorkflow()
    asyncio.run(HierarchicalProbe(bench, out, {}, "test", counter).run(again))
    assert again.calls == [] and len(rows(out)) == len(bench.cases)


def test_a_case_cut_by_the_cap_writes_no_row(tmp_path) -> None:
    bench = load_bank(tmp_path)
    out = tmp_path / "probe"
    counter = CallCounter(100, out / "qwen-calls.jsonl")
    receipt = asyncio.run(HierarchicalProbe(bench, out, {}, "test", counter).run(
        FakeWorkflow(counter, stop_after=2)))
    assert receipt["rows"] == 2 and not receipt["complete"] and receipt["capReached"]


def test_another_config_or_code_cannot_resume_into_the_same_folder(tmp_path) -> None:
    bench = load_bank(tmp_path)
    out = tmp_path / "probe"
    counter = CallCounter(100, out / "qwen-calls.jsonl")
    HierarchicalProbe(bench, out, {}, "test", counter)
    assert json.loads((out / "probe-manifest.json").read_text())["schemaVersion"] == (
        "hierarchical-probe-v1")
    with pytest.raises(ValueError, match="another dataset, config or code"):
        HierarchicalProbe(bench, out, {"ADAPTIVE_X": "ON"}, "test", counter)
    with pytest.raises(ValueError, match="another dataset, config or code"):
        HierarchicalProbe(bench, out, {}, "other", counter)


def test_the_pre_cut_pack_is_kept_for_offline_replays(tmp_path) -> None:
    bench = load_bank(tmp_path)
    gold = next(c for c in bench.cases if c.case_id == "cap-002")
    row = pack_row(gold, retrieval(N_A))
    assert [Evidence.model_validate(e).node_id for e in row["pack"]] == [N_A, N_C3]
    assert row["origins"] == {N_C3: "GRAPH_V3:REQUIRES:1"}
    assert pack_row(gold, SimpleNamespace(diagnostics=None)) == {
        "caseId": "cap-002", "pack": [], "origins": {}}


class RateLimitedOnce(FakeWorkflow):
    """The first call of cap-002 comes back as a provider rate limit."""

    async def retrieve(self, question: str, context: object, *, request_id: str,
                       bookrag_only: bool = False) -> SimpleNamespace:
        run = await super().retrieve(question, context, request_id=request_id,
                                     bookrag_only=bookrag_only)
        if question.startswith("Câu hỏi cap-002") and len(
                [q for q, _ in self.calls if q == question]) == 1:
            return SimpleNamespace(status="ERROR", error_code="PROVIDER_RATE_LIMIT",
                                   trace=WorkflowTrace(), evidence=(), diagnostics={})
        return run


def test_a_rate_limited_case_runs_again_on_resume_and_its_last_row_counts(tmp_path) -> None:
    bench = load_bank(tmp_path)
    out = tmp_path / "probe"
    counter = CallCounter(100, out / "qwen-calls.jsonl")
    flow = RateLimitedOnce()
    asyncio.run(HierarchicalProbe(bench, out, {}, "test", counter).run(flow))
    first = {r["caseId"]: r["status"] for r in rows(out)}
    assert first["cap-002"] == "ERROR"

    asyncio.run(HierarchicalProbe(bench, out, {}, "test", counter).run(flow))
    assert [q for q, _ in flow.calls].count("Câu hỏi cap-002?") == 2
    assert len(flow.calls) == len(bench.cases) + 1  # only the rate-limited case ran again
    assert {r["caseId"]: r["status"] for r in rows(out)}["cap-002"] == "READY"
    assert len(rows(out)) == len(bench.cases)
