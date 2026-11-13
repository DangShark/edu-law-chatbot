"""T167: the native HybridRAG-only baseline end to end on benchmark v2.3 (300 questions).

Every question goes through the baseline checkout ``D:/base_line_KLTN/hybrid_RAG`` unchanged:
``HybridRAG.answer(top_k=5)`` retrieves (dense + BM25 + RRF), builds the native prompt and
rejects answers without valid ``[E<n>]`` citations. Only the LLM call is pinned here (T167-Q,
user 02/11): the Adaptive answer client itself (``build_query_providers(...).deep``: Qwen 3.5-4B,
thinking with a 1 024-token budget, temperature 0), so both systems answer with the same model.
DeepSeek is the judge only, the same ``AnswerJudge`` and pinned settings as Adaptive. The
baseline has no router, clarification or abstention, so the behaviour cases are answered too
and only ``behaviorMatched`` is reported for them.

Scoring, all in this repository:

- retrieval: ADR-0117 Recall/allFound; a native chunk credits only the canonical nodes whose
  text it shows in full (``CanonicalChunkBridge.metric_units``). ``answer`` is the top-5 the
  LLM saw; ``ranking`` is a top-20 retrieval of the same question (its top-5 must be the same).
- answer: the pinned DeepSeek judge (``AnswerJudge``) on ``make_candidate_judge_input``.

A rejected answer (citation check, truncated/empty/invalid model output) is ``NO_ANSWER``; a
transport failure is ``ERROR``.

T167-C (user 10/11, ``--answer-profile grounded``): the checkout's own ``GROUNDED_V1`` answer stage
(``hybrid_rag.grounded``, the ideas of the Adaptive Hybrid branch: 40 candidates packed round-robin
per regulation into 24 KB, JSON claims, checks, Verifier, repair, abstention) through the same
Adaptive Qwen client, now via ``complete_json`` with the stage's schema. Every Qwen call is metered;
a case starts only when its worst case (12 calls) fits the cap, so no case is cut midway. An
abstention is ``ABSTENTION`` with its text in ``reason``.
Neither is retried. Rows resume by case ID; ``freeze.json`` pins the inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter
from typing import Any

from edu_law_rag.providers.chat import (
    ChatMessage,
    DeepSeekOpenAIChatClient,
    ProviderRequestError,
)
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient
from edu_law_rag.providers.output_schema import output_schema
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.retrieval.bookrag.encoder import load_encoder
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.contracts import AnswerResponse, Citation, Route
from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.baseline_comparison import NativeEncoderBridge
from edu_law_eval.baseline_inventory import BaselinePaths
from edu_law_eval.behavior_judge import (
    UNSCORED_CASE_TYPES,
    baseline_behaviour,
    judge_baseline_rows,
)
from edu_law_eval.benchmark_paths import BENCHMARK_V2_3, BENCHMARK_V2_3_SPLIT
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.development_quality_check import (
    _EXPECTED_RESPONSE_TYPE,
    _expected_behavior,
    make_candidate_judge_input,
)
from edu_law_eval.diagnostic_budget import DiagnosticStop, append_receipt
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.native_baselines import (
    BudgetedRetriever,
    GroundedHybrid,
    NativeHit,
    open_grounded_hybrid_pipeline,
    open_native_hybrid_pipeline,
)
from edu_law_eval.retrieval_recall import CUTOFFS, Cutoff, case_recall, context_unit, grouped_macro
from edu_law_eval.t141_retrieval300 import BASELINE_ROOT
from edu_law_eval.t163_dev_live import LedgerJudge, _metrics
from edu_law_eval.thinking_leak import RULE as THINKING_RULE
from edu_law_eval.thinking_leak import strip_leaked_thinking

DATASET, SPLIT = Path(BENCHMARK_V2_3), Path(BENCHMARK_V2_3_SPLIT)
# The 30/10 DeepSeek-generator run in tmp/t167/hybrid-baseline-v2.3 is history (T167-Q).
BEHAVIOUR_FILE = "behaviour-judge.jsonl"
OUTPUT = Path("tmp/t167/hybrid-baseline-qwen-v2.3")
# T167-B (user 06/11): the same 24 KB answer budget as Adaptive ``DEEP_24KB``.
OUTPUT_BUDGET = Path("tmp/t167/hybrid-baseline-qwen-24kb-v2.3")
ANSWER_TOP_K, RANKING_TOP_K, CANDIDATE_DEPTH = 5, 20, 40
# ``JudgeInput.answer`` is capped at 12 000 characters; a longer answer cannot be judged and
# counts as not answered rather than being truncated (T167-B).
JUDGE_ANSWER_LIMIT = 12_000
# The answer context is the native top-5, so only the unit cutoffs differ from ADR-0117 there;
# the ranking adds top-20 and caps its full list at the engine's 36 KB.
RANKING_CUTOFFS = (*CUTOFFS[:4], Cutoff("top-20", units=20), Cutoff("36KB", max_bytes=36000))
# With a byte budget the answer context is the budgeted prefix (24 KB = all of it) and the
# ranking is the native list at the candidate depth.
BUDGET_CUTOFFS = (*CUTOFFS[:2], Cutoff("top-20", units=20), *CUTOFFS[2:4],
                  Cutoff("24KB", max_bytes=24000))
BUDGET_RANKING_CUTOFFS = (*BUDGET_CUTOFFS, Cutoff("top-40", units=40),
                          Cutoff("36KB", max_bytes=36000))
SCORED_ROUTES = frozenset({"HYBRID_RAG", "HIERARCHICAL_RAG"})
# T167-C (user 10/11): the baseline's GROUNDED_V1 answer stage at the Adaptive 24 KB budget.
OUTPUT_GROUNDED = Path("tmp/t167/hybrid-baseline-grounded-24kb-v2.3")
GROUNDED_CONTEXT_BYTES = 24000
# The worst case of one question: (draft + 2 repairs) x (2 draft + 2 Verifier attempts).
GROUNDED_MAX_CALLS_PER_CASE = 12
GROUNDED_FROZEN = ("hybrid_RAG/hybrid_rag/config.py", "hybrid_RAG/hybrid_rag/runtime.py")
GROUNDED_PACKAGE = "hybrid_RAG/hybrid_rag/grounded"
FROZEN = ("hybrid_RAG/artifacts/index-vietnamese-embedding/chunks.jsonl",
          "hybrid_RAG/artifacts/index-vietnamese-embedding/manifest.json",
          "hybrid_RAG/artifacts/bm25-vietnamese-embedding/manifest.json",
          "hybrid_RAG/standard_rag/generator.py",  # build_messages: the native prompt
          "hybrid_RAG/hybrid_rag/retriever.py",
          "hybrid_RAG/hybrid_rag/pipeline.py")


class LedgerGenerator:
    """Hard cap on answer calls: each is appended to the ledger before it is sent. The raw
    output is kept because ``answer`` discards it when the citation check rejects it."""

    def __init__(self, generator: Any, ledger: Path, cap: int) -> None:
        self.inner, self._ledger, self._cap = generator, ledger, cap
        self.calls = sum(1 for line in ledger.read_text("utf-8").splitlines() if line) \
            if ledger.exists() else 0
        self.last: str | None = None

    def generate(self, question: str, evidences: list[Any]) -> str:
        if self.calls >= self._cap:
            raise DiagnosticStop("ANSWER_CAP")
        self.calls += 1
        append_receipt(self._ledger, {"call": self.calls})
        self.last = None
        self.last = self.inner.generate(question, evidences)
        return self.last

    @property
    def last_raw(self) -> str | None:
        """The model text before any post-processing (equal to ``last`` without one)."""
        return getattr(self.inner, "last_raw", self.last)


class LedgerCompletion:
    """Hard cap on the grounded stage's Qwen calls: every call (draft, Verifier, repair, retry)
    is appended to the ledger before it is sent. ``reserve`` admits a case only when its worst
    case still fits, so a cap never stops a question midway."""

    def __init__(self, complete: Callable[[list[dict[str, str]], dict[str, Any]], str],
                 ledger: Path, cap: int) -> None:
        self._complete, self._ledger, self._cap = complete, ledger, cap
        self.calls = (sum(1 for line in ledger.read_text("utf-8").splitlines() if line)
                      if ledger.exists() else 0)

    def reserve(self) -> None:
        if self.calls + GROUNDED_MAX_CALLS_PER_CASE > self._cap:
            raise DiagnosticStop("ANSWER_CAP")

    def __call__(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> str:
        if self.calls >= self._cap:
            raise DiagnosticStop("ANSWER_CAP")
        self.calls += 1
        append_receipt(self._ledger, {"call": self.calls})
        return self._complete(messages, schema)


def qwen_json(client: Any) -> Callable[[list[dict[str, str]], dict[str, Any]], str]:
    """The Adaptive client's structured call: the stage's schema is the response format."""

    def complete(messages: list[dict[str, str]], schema: dict[str, Any]) -> str:
        with output_schema(schema):
            return str(client.complete_json(
                [ChatMessage.model_validate(message) for message in messages]))

    return complete


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def answer_llm(client: Any) -> dict[str, Any]:
    """The answer client's identity; it must be the Adaptive DEEP role with thinking."""
    if not isinstance(client, EmpirioLabsChatClient) or not client.settings.enable_thinking:
        raise ValueError("The answer LLM must be the EmpirioLabs DEEP client with thinking on")
    settings = client.settings
    return {"provider": "EMPIRIOLABS", "model": settings.model, "temperature": 0,
            "enableThinking": settings.enable_thinking,
            "thinkingBudget": settings.thinking_budget, "maxTokens": settings.max_tokens}


def freeze(root: Path, baseline_root: Path, llm: Mapping[str, Any],
           context_bytes: int | None = None, grounded: bool = False) -> dict[str, Any]:
    hashes = {**{p.as_posix(): _sha(root / p) for p in (DATASET, SPLIT)},
              **{p: _sha(baseline_root / p) for p in FROZEN}}
    if grounded:  # T167-C: the answer stage is the checkout's grounded package
        package = sorted((baseline_root / GROUNDED_PACKAGE).glob("*.py"))
        hashes |= {p: _sha(baseline_root / p) for p in GROUNDED_FROZEN}
        hashes |= {f"{GROUNDED_PACKAGE}/{f.name}": _sha(f) for f in package}
        return {"schemaVersion": "t167-hybrid-baseline-grounded-v1",
                "answerProfile": "GROUNDED_V1", "baselineRoot": baseline_root.as_posix(),
                "answerLlm": dict(llm), "answerContextBytes": context_bytes,
                "candidateDepth": CANDIDATE_DEPTH, "contextRule": "pack_balanced_context",
                "maxCallsPerCase": GROUNDED_MAX_CALLS_PER_CASE, "hashes": hashes}
    budget = ({"answerContextBytes": context_bytes, "candidateDepth": CANDIDATE_DEPTH,
               "contextRule": "cap_context_bytes", "answerPostprocess": THINKING_RULE}
              if context_bytes is not None else {})
    return {"schemaVersion": "t167-hybrid-baseline-v2", "answerTopK": ANSWER_TOP_K,
            "rankingTopK": RANKING_TOP_K, "baselineRoot": baseline_root.as_posix(),
            "answerLlm": dict(llm), **budget, "hashes": hashes}


def check_freeze(directory: Path, current: Mapping[str, Any]) -> None:
    path = directory / "freeze.json"
    if not path.exists():
        path.write_text(json.dumps(current, ensure_ascii=False, indent=1) + "\n", "utf-8")
        return
    if json.loads(path.read_text("utf-8")) != current:
        raise SystemExit("T167: benchmark or baseline inputs changed since freeze.json")


def cases_with_sides(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    cases: list[dict[str, Any]] = json.loads((root / DATASET).read_text("utf-8"))
    split = json.loads((root / SPLIT).read_text("utf-8"))
    sides = {**{c: "dev" for c in split["devCaseIds"]},
             **{c: "heldout" for c in split["heldOutCaseIds"]}}
    return cases, sides


def rows_of(directory: Path) -> dict[str, dict[str, Any]]:
    sink = directory / "rows.jsonl"
    if not sink.exists():
        return {}
    return {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines()) if r}


def native_hits(evidences: Sequence[Any]) -> tuple[NativeHit, ...]:
    return tuple(NativeHit(e.id, e.text, e.source, dict(e.metadata), float(e.score))
                 for e in evidences)


def recall_of(case: Mapping[str, Any], bridge: CanonicalChunkBridge,
              hits: Sequence[NativeHit], cutoffs: Sequence[Cutoff]) -> dict[str, Any] | None:
    """ADR-0117 recall of a gold-routed case; ``None`` for behaviour cases."""
    gold = {str(e["nodeId"]) for e in case.get("evidence", ())}
    if case["reasoning"].get("expectedRoute") not in SCORED_ROUTES or not gold:
        return None
    units = [context_unit(u.node_id, u.covered_node_ids, u.text)
             for u in bridge.metric_units(hits)]
    return case_recall(gold, units, cutoffs)


def answer_response(case_id: str, answer: str, labels: Sequence[str],
                    evidence: Sequence[Evidence], sources: Any) -> AnswerResponse:
    """The native answer as a workflow response: ``[En]`` is the n-th native evidence."""
    citations = []
    for label in labels:
        item = evidence[int(label[1:]) - 1]
        source = sources.resolve(item.node_id)
        citations.append(Citation(evidence_id=label, node_id=item.node_id,
                                  document_id=item.document_id,
                                  document_number=source.document_number,
                                  hierarchy_path=item.hierarchy_path,
                                  canonical_page=item.page_start))
    return AnswerResponse(request_id=f"t167-{case_id}", route=Route.HYBRID_RAG, answer=answer,
                          citations=tuple(citations))


def run_case(case: Mapping[str, Any], side: str | None, *, pipeline: Any,
             generator: LedgerGenerator, bridge: CanonicalChunkBridge, judge: AnswerJudge,
             sources: Any, provider_errors: tuple[type[BaseException], ...]) -> dict[str, Any]:
    case_id, question = str(case["caseId"]), str(case["question"])
    retriever = getattr(pipeline, "retriever", None)
    budgeted = isinstance(retriever, BudgetedRetriever)
    # The ranking diagnostic: the native top-20, or with a budget the uncut candidate list;
    # the answer context must be what that ranking gives under the same rule.
    if isinstance(retriever, BudgetedRetriever):
        ranking = native_hits(
            retriever.inner.retrieve_with_trace(question, retriever.depth).evidences)
        expected_ids = [h.chunk_id for h in retriever.cap(list(ranking))]
    else:
        ranking = native_hits(pipeline.retrieve(question, top_k=RANKING_TOP_K))
        expected_ids = [h.chunk_id for h in ranking[:ANSWER_TOP_K]]
    started, calls = perf_counter(), generator.calls
    answer: str | None = None
    labels: list[str] = []
    error: str | None = None
    response_type = "ANSWER"
    try:
        result = pipeline.answer(question, top_k=ANSWER_TOP_K)
        answer, labels = result.answer, list(result.citations)
        shown = native_hits(result.evidences)
    except DiagnosticStop:
        raise
    except provider_errors as exc:
        error, response_type = f"PROVIDER:{type(exc).__name__}", "ERROR"
    except (ValueError, RuntimeError) as exc:  # the baseline or the model contract rejected it
        code = getattr(exc, "code", None)
        error = f"BASELINE:{type(exc).__name__}" + (f":{code}" if code else "")
        response_type = "NO_ANSWER"
    latency_ms = (perf_counter() - started) * 1000
    if answer is not None and len(answer) > JUDGE_ANSWER_LIMIT:
        answer, labels = None, []
        error, response_type = "BASELINE:ANSWER_TOO_LONG", "NO_ANSWER"
    raw = generator.last_raw if generator.calls > calls else None
    if answer is None:
        shown = native_hits(pipeline.retrieve(question, top_k=ANSWER_TOP_K))
    evidence = bridge.convert(shown, method="B2_HYBRID")
    response = (answer_response(case_id, answer, labels, evidence, sources)
                if answer is not None else None)
    judge_result = judge.evaluate(
        make_candidate_judge_input(case=case, response=response, evidence=evidence))
    expected = _expected_behavior(case)
    return {
        "caseId": case_id, "caseType": case["caseType"], "side": side,
        "reasoningTypeGold": case["reasoning"].get("type"),
        "expectedRoute": case["reasoning"].get("expectedRoute"),
        "expectedBehavior": expected.value,
        "actualResponseType": response_type,
        "behaviorMatched": response_type == _EXPECTED_RESPONSE_TYPE[expected],
        "answer": answer, "citations": labels, "answerError": error,
        "rejectedAnswer": (generator.last or raw) if answer is None else None,
        "rawAnswerChars": len(raw) if raw is not None else None,
        "thinkingStripped": raw is not None and generator.last is not None
        and generator.last != raw.strip(),
        "latencyMs": round(latency_ms, 1), "qwenCalls": generator.calls - calls,
        "answerContext": [{"chunkId": h.chunk_id, "nodeId": e.node_id, "score": h.score,
                           "coveredNodeIds": list(e.covered_node_ids)}
                          for h, e in zip(shown, evidence, strict=True)],
        "answerContextBytes": sum(len(h.text.encode("utf-8")) for h in shown),
        "rankingChunkIds": [h.chunk_id for h in ranking],
        # The answer context must be what the ranking gives under the same rule.
        "rankingPrefixMatches": expected_ids == [h.chunk_id for h in shown],
        "recallAt": recall_of(case, bridge, shown,
                              BUDGET_CUTOFFS if budgeted else CUTOFFS[:1]),
        "rankingRecallAt": recall_of(case, bridge, ranking,
                                     BUDGET_RANKING_CUTOFFS if budgeted else RANKING_CUTOFFS),
        "judgeScore": judge_result.model_dump(mode="json", by_alias=True),
    }


def pending_cases(cases: Sequence[Mapping[str, Any]], done: Mapping[str, Any], *,
                  grounded: bool, limit: int | None) -> list[Mapping[str, Any]]:
    """Cases still to answer. T167-C: the report leaves clarification and out-of-scope cases
    out (user 08-09/11), so the grounded run spends no call on them; the native runs keep their
    recorded protocol (every case)."""
    return [c for c in cases if c["caseId"] not in done
            and not (grounded and c["caseType"] in UNSCORED_CASE_TYPES)][:limit]


def run_grounded_case(case: Mapping[str, Any], side: str | None, *, handle: GroundedHybrid,
                      ledger: LedgerCompletion, bridge: CanonicalChunkBridge, judge: AnswerJudge,
                      sources: Any, provider_errors: tuple[type[BaseException], ...]
                      ) -> dict[str, Any]:
    """One question through the baseline's ``GROUNDED_V1`` stage (T167-C); the same row keys as
    ``run_case`` plus ``verification``, ``groundedTrace`` and an abstention ``reason``."""
    case_id, question = str(case["caseId"]), str(case["question"])
    candidates = handle.ranking(question)
    ranking = native_hits(candidates)
    expected = handle.expected_context(candidates)
    ledger.reserve()
    started, calls = perf_counter(), ledger.calls
    answer: str | None = None
    reason: str | None = None
    labels: list[str] = []
    error: str | None = None
    result: Any = None
    response_type = "ANSWER"
    try:
        result = handle.pipeline.answer(question)
        if result.status == "ANSWER":
            answer, labels = result.answer, list(result.citations)
        else:
            reason, response_type = result.answer, "ABSTENTION"
    except DiagnosticStop:
        raise
    except provider_errors as exc:
        error, response_type = f"PROVIDER:{type(exc).__name__}", "ERROR"
    except (ValueError, RuntimeError) as exc:  # no usable output after the allowed attempts
        code = getattr(exc, "code", None)
        error = f"BASELINE:{type(exc).__name__}" + (f":{code}" if code else "")
        response_type = "NO_ANSWER"
    latency_ms = (perf_counter() - started) * 1000
    if answer is not None and len(answer) > JUDGE_ANSWER_LIMIT:
        answer, labels = None, []
        error, response_type = "BASELINE:ANSWER_TOO_LONG", "NO_ANSWER"
    # Without a result the context is the one the stage would have read (same packing rule).
    shown = native_hits(result.evidences if result is not None else expected)
    evidence = bridge.convert(shown, method="B2_HYBRID")
    response = (answer_response(case_id, answer, labels, evidence, sources)
                if answer is not None else None)
    judge_result = judge.evaluate(
        make_candidate_judge_input(case=case, response=response, evidence=evidence))
    behavior = _expected_behavior(case)
    return {
        "caseId": case_id, "caseType": case["caseType"], "side": side,
        "reasoningTypeGold": case["reasoning"].get("type"),
        "expectedRoute": case["reasoning"].get("expectedRoute"),
        "expectedBehavior": behavior.value,
        "actualResponseType": response_type,
        "behaviorMatched": response_type == _EXPECTED_RESPONSE_TYPE[behavior],
        "answer": answer, "citations": labels, "reason": reason, "answerError": error,
        "verification": result.verification if result is not None else None,
        "groundedTrace": result.grounded if result is not None else None,
        "latencyMs": round(latency_ms, 1), "qwenCalls": ledger.calls - calls,
        "answerContext": [{"chunkId": h.chunk_id, "nodeId": e.node_id, "score": h.score,
                           "coveredNodeIds": list(e.covered_node_ids)}
                          for h, e in zip(shown, evidence, strict=True)],
        "answerContextBytes": sum(len(h.text.encode("utf-8")) for h in shown),
        "rankingChunkIds": [h.chunk_id for h in ranking],
        "rankingPrefixMatches": [e.id for e in expected] == [h.chunk_id for h in shown],
        "recallAt": recall_of(case, bridge, shown, BUDGET_CUTOFFS),
        "rankingRecallAt": recall_of(case, bridge, ranking, BUDGET_RANKING_CUTOFFS),
        "judgeScore": judge_result.model_dump(mode="json", by_alias=True),
    }


def run(root: Path, environment: Mapping[str, str], *, baseline_root: Path, output: Path,
        answer_cap: int, judge_cap: int, answer_client: Any, limit: int | None = None,
        judge_provider: Any | None = None, encoder_factory: Callable[[], Any] | None = None,
        llm: Mapping[str, Any] | None = None,
        provider_errors: tuple[type[BaseException], ...] = (ProviderRequestError,),
        context_bytes: int | None = None, grounded: bool = False,
        ) -> dict[str, Any]:
    """``answer_client`` exposes ``complete_text`` (``complete_json`` when ``grounded``); ``llm``
    is its manifest (``answer_llm``); ``context_bytes`` replaces the native top-5 by that answer
    budget (T167-B); ``grounded`` runs the baseline's GROUNDED_V1 stage (T167-C)."""
    if grounded:
        context_bytes = context_bytes or GROUNDED_CONTEXT_BYTES
    directory = root / output
    directory.mkdir(parents=True, exist_ok=True)
    check_freeze(directory, freeze(root, baseline_root, llm or answer_llm(answer_client),
                                   context_bytes, grounded))
    done = rows_of(directory)
    cases, sides = cases_with_sides(root)
    todo = pending_cases(cases, done, grounded=grounded, limit=limit)
    paths = BaselinePaths.from_root(baseline_root)
    config = load_bookrag_config(root)
    tree_path = root / config.bundle_path / "citation-tree.json"
    sources = SourceResolver(clean_tree_path=tree_path, repository_root=root,
                             aggregate_articles=True)
    tree = json.loads(tree_path.read_text("utf-8"))
    bridge = CanonicalChunkBridge(
        chunks=[json.loads(line) for line in
                (paths.dense_index / "chunks.jsonl").read_text("utf-8").splitlines() if line],
        node_ids=[n["nodeId"] for d in tree["documents"] for n in d["nodes"]], sources=sources)
    judge_settings = make_deepseek_judge_settings(environment)
    ledger_judge = LedgerJudge(judge_provider or DeepSeekOpenAIChatClient(judge_settings),
                               directory / "judge.jsonl", judge_cap)
    judge = AnswerJudge(ledger_judge, sources)
    encoder = encoder_factory() if encoder_factory else NativeEncoderBridge(
        load_encoder(root, config.model_cache_path))
    generators: list[LedgerGenerator] = []

    def meter(native: Any) -> LedgerGenerator:
        generators.append(LedgerGenerator(native, directory / "answer.jsonl", answer_cap))
        return generators[-1]

    stop: str | None = None
    with ExitStack() as stack:
        run_one: Callable[[Mapping[str, Any]], dict[str, Any]]
        answer_calls: Callable[[], int]
        if grounded:
            ledger = LedgerCompletion(qwen_json(answer_client), directory / "answer.jsonl",
                                      answer_cap)
            handle = stack.enter_context(open_grounded_hybrid_pipeline(
                paths, embedder=encoder, repository_root=root,
                log_path=directory / "native-log.jsonl", complete_json=ledger,
                context_bytes=context_bytes or GROUNDED_CONTEXT_BYTES,
                candidate_depth=CANDIDATE_DEPTH))

            def run_one(case: Mapping[str, Any]) -> dict[str, Any]:
                return run_grounded_case(case, sides.get(case["caseId"]), handle=handle,
                                         ledger=ledger, bridge=bridge, judge=judge,
                                         sources=sources, provider_errors=provider_errors)

            def answer_calls() -> int:
                return ledger.calls
        else:
            pipeline = stack.enter_context(open_native_hybrid_pipeline(
                paths, embedder=encoder, repository_root=root,
                log_path=directory / "native-log.jsonl",
                complete_text=lambda messages: answer_client.complete_text(
                    [ChatMessage.model_validate(message) for message in messages]),
                wrap_generator=meter, context_bytes=context_bytes,
                candidate_depth=CANDIDATE_DEPTH,
                # The budget run strips a leaked thinking trace before the citation check
                # (user 06/11).
                postprocess=(lambda text: strip_leaked_thinking(text).text)
                if context_bytes is not None else None))
            generator = generators[0]

            def run_one(case: Mapping[str, Any]) -> dict[str, Any]:
                return run_case(case, sides.get(case["caseId"]), pipeline=pipeline,
                                generator=generator, bridge=bridge, judge=judge,
                                sources=sources, provider_errors=provider_errors)

            def answer_calls() -> int:
                return generator.calls
        for index, case in enumerate(todo, 1):
            try:
                row = run_one(case)
            except DiagnosticStop as exc:
                stop = str(exc)
                break
            append_receipt(directory / "rows.jsonl", row)
            score = row["judgeScore"]
            print(f"T167 {len(done) + index}/{len(cases)} {row['caseId']} "
                  f"{row['actualResponseType']} judge={score['status']} "
                  f"answer={answer_calls()}/{answer_cap} judge={ledger_judge.calls}/{judge_cap}",
                  flush=True)
    receipt = {"written": len(rows_of(directory)), "stopReason": stop,
               "answerCalls": answer_calls(),
               "judgeCalls": ledger_judge.calls,
               "judge": judge_config_manifest(judge_settings).model_dump(mode="json",
                                                                         by_alias=True)}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def _groups(row: Mapping[str, Any]) -> list[str]:
    return [g for g in ("ALL", row.get("expectedRoute"), row.get("reasoningTypeGold"),
                        row.get("side")) if g]


def behaviour_judgments(directory: Path) -> dict[str, dict[str, Any]]:
    """The latest saved behaviour judgment of each case."""
    sink = directory / BEHAVIOUR_FILE
    if not sink.exists():
        return {}
    return {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines()) if r}


def report(root: Path, output: Path = OUTPUT) -> dict[str, Any]:
    directory = root / output
    # Clarification and out-of-scope rows of earlier runs left the measured scope (user 08-09/11).
    rows = [r for r in rows_of(directory).values() if r["caseType"] not in UNSCORED_CASE_TYPES]
    by_group: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        # A behaviour case's reasoning type repeats its case type: count it once.
        for group in dict.fromkeys((*_groups(row), row["caseType"])):
            by_group[group].append(row)
    summary = {
        "schemaVersion": "t167-hybrid-baseline-report-v1", "rows": len(rows),
        # User 09/11: insufficient evidence judged on the text; the response type stays in
        # ``answers`` as the secondary number.
        **baseline_behaviour(rows, behaviour_judgments(directory)),
        "answers": {g: _metrics(group) for g, group in sorted(by_group.items())},
        "retrievalAnswerContext": grouped_macro(rows, _groups, "recallAt"),
        "retrievalRanking": grouped_macro(rows, _groups, "rankingRecallAt"),
        "responseTypes": {t: sum(r["actualResponseType"] == t for r in rows)
                          for t in ("ANSWER", "ABSTENTION", "NO_ANSWER", "ERROR")},
        # T167-C rows: the grounded stage's verification outcome and kept-draft fallbacks.
        "verification": dict(sorted(Counter(
            str(r["verification"]) for r in rows if r.get("verification")).items())),
        "keptDrafts": dict(sorted(Counter(
            str((r.get("groundedTrace") or {}).get("kept")) for r in rows
            if (r.get("groundedTrace") or {}).get("kept")).items())),
        "answerErrors": sorted({r["answerError"] for r in rows if r["answerError"]}),
        "rankingPrefixMismatch": [r["caseId"] for r in rows if not r["rankingPrefixMatches"]],
        "thinkingStripped": [r["caseId"] for r in rows if r.get("thinkingStripped")],
        "answerContextBytesMean": round(sum(r.get("answerContextBytes", 0) for r in rows)
                                        / len(rows)) if rows else None,
    }
    (directory / "report.json").write_bytes(
        (json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t167_hybrid_baseline")
    parser.add_argument("mode", choices=("run", "report", "behaviour-judge"))
    parser.add_argument("--output-dir", type=Path, default=None,
                        help=f"Default {OUTPUT} (top-5) or {OUTPUT_BUDGET} (--context-bytes)")
    parser.add_argument("--context-bytes", type=int, default=None,
                        help="Answer from this byte budget instead of the native top-5")
    parser.add_argument("--answer-profile", choices=("native", "grounded"), default="native",
                        help=f"grounded: the baseline's GROUNDED_V1 stage, {OUTPUT_GROUNDED}")
    parser.add_argument("--baseline-root", type=Path, default=BASELINE_ROOT)
    parser.add_argument("--answer-cap", type=int, default=300)
    parser.add_argument("--judge-cap", type=int, default=600)
    parser.add_argument("--limit", type=int, default=None, help="Answer at most N new cases")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    grounded = args.answer_profile == "grounded"
    output = args.output_dir or (OUTPUT_GROUNDED if grounded else
                                 OUTPUT if args.context_bytes is None else OUTPUT_BUDGET)
    if args.mode == "report":
        summary = report(root, output)
        print(json.dumps({"rows": summary["rows"], "ALL": summary["answers"].get("ALL"),
                          "retrievalAnswerContext":
                          summary["retrievalAnswerContext"].get("ALL"),
                          "responseTypes": summary["responseTypes"]},
                         ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api:
        raise SystemExit("T167 runs call Qwen and DeepSeek: pass --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    if args.mode == "behaviour-judge":  # saved responses only: DeepSeek, 0 Qwen
        directory = root / output
        provider = LedgerJudge(
            DeepSeekOpenAIChatClient(make_deepseek_judge_settings(environment)),
            directory / "behaviour-judge-calls.jsonl", args.judge_cap)
        receipt = judge_baseline_rows(cases_with_sides(root)[0], rows_of(directory),
                                      behaviour_judgments(directory), provider,
                                      directory / BEHAVIOUR_FILE)
        print(json.dumps({**receipt, "judgeCalls": provider.calls}))
        return 0
    missing = [k for k in ("EMPIRIOLABS_API_KEY", "DEEPSEEK_API_KEY") if not environment.get(k)]
    if missing:
        raise SystemExit(f"Missing credentials: {missing}")
    # The Adaptive answer client: the same factory and thinking opt-in as t164_q4_answers.
    with build_query_providers(environment, development_deep_thinking=True) as providers:
        receipt = run(root, environment, baseline_root=args.baseline_root.resolve(),
                      output=output, answer_cap=args.answer_cap, judge_cap=args.judge_cap,
                      limit=args.limit, answer_client=providers.deep,
                      context_bytes=args.context_bytes, grounded=grounded)
    print(json.dumps({k: receipt[k] for k in ("written", "stopReason", "answerCalls",
                                              "judgeCalls")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
