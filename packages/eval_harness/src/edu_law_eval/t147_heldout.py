"""T147 one-shot held-out run for the T145 configuration (ADR-0103).

Code and configuration must be byte-identical to the T145 dev freeze; the dataset may
only differ through the recorded, user-approved T146 revision (lock + split revision +
archived previous bytes). The saved Adaptive T141 baseline rows are re-scored on the
current dataset after a parity check on the previous one. Held-out cases are
selected only with an explicit confirmation flag and the run refuses to start twice.
Retrieval compares Adaptive V4 with the saved Adaptive T141 held-out rows; answers compare
the T145 configuration with the T141 configuration + COMPACT_V2, both end to end. The pass
criteria R1 and A1–A3 were fixed in ADR-0103 before this run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.benchmark_paths import GOLD_360_V1_LOCK
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.evaluation_split import load_split
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import DATASET, METRICS, offline_providers, summarize
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES, visible_context
from edu_law_eval.retrieval_scoring import score_retrieval_case
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t140_dev_answer import summarize as summarize_answers
from edu_law_eval.t140_dev_retrieval import collect
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE, no_loss
from edu_law_eval.t145_adaptive_dev import (
    FCR_TOLERANCE,
    FROZEN,
    RANKING_ENV,
    SPLIT,
    CappedAnswerBudget,
    CappedRetrievalBudget,
    _answer_rows,
    _flat,
    _sha,
    memoize_retrieval_roles,
    preflight,
)

DEV_FREEZE = Path("tmp/t145/dev-v1/freeze.json")
LOCK = Path(GOLD_360_V1_LOCK)
PREVIOUS_DATASET = Path(
    "output/archives/benchmark-history-20261018/gold-300-candidates-v1.pre-t146.json")
DATA_FILES = (SPLIT, DATASET)
T141_ROWS = Path("tmp/t141/retrieval300-v1/adaptive_t141.jsonl")
CANDIDATE = "ADAPTIVE_V4_PLAN_SOLVE_V1"
BASELINE = "ADAPTIVE_T141_COMPACT_V2"
# ADR-0103 envelope (user approved 18/10/2026).
RETRIEVAL_QWEN_CAP, ANSWER_QWEN_CAP, JUDGE_CAP = 300, 1400, 350


def heldout_cases(root: Path, *, confirmed: bool, grounded_only: bool) -> list[dict[str, Any]]:
    if not confirmed:
        raise ValueError("Held-out cases need the explicit one-shot confirmation (ADR-0103)")
    split = load_split(root / SPLIT, root / DATASET)
    held = set(split["heldOutCaseIds"])
    cases: list[dict[str, Any]] = json.loads((root / DATASET).read_text(encoding="utf-8"))
    return [c for c in cases if c["caseId"] in held
            and (not grounded_only or c["caseType"] in GROUNDED_TYPES)]


def verify_dataset_revision(root: Path, dev: Mapping[str, str]) -> dict[str, str]:
    """Accept the dataset only through the recorded T146 revision chain."""
    current = _sha(root / DATASET)
    previous = dev[DATASET.as_posix()]
    if current == previous:
        return {"dataset": current, "revision": "NONE"}
    lock = json.loads((root / LOCK).read_text(encoding="utf-8"))
    split = json.loads((root / SPLIT).read_text(encoding="utf-8"))
    revision = split.get("sourceRevision") or {}
    if not (lock.get("sourceSha256") == current == split.get("sourceSha256")
            and revision.get("previousSourceSha256") == previous
            and _sha(root / PREVIOUS_DATASET) == previous):
        raise ValueError("Dataset differs from the dev freeze without a recorded revision")
    return {"dataset": current, "previous": previous, "revision": str(revision.get("task"))}


def freeze(root: Path, output: Path) -> dict[str, Any]:
    """Lock code/config to the T145 dev freeze; the dataset only via its recorded revision."""
    output = output.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Held-out runs once: use a new directory under repository tmp")
    dev = json.loads((root / DEV_FREEZE).read_text(encoding="utf-8"))["hashes"]
    current = {p.as_posix(): _sha(root / p) for p in FROZEN}
    drift = [p.as_posix() for p in FROZEN
             if p not in DATA_FILES and dev.get(p.as_posix()) != current[p.as_posix()]]
    if drift:
        raise ValueError(f"Configuration differs from the T145 dev freeze: {drift}")
    dataset = verify_dataset_revision(root, dev)
    payload = {"schemaVersion": "t147-heldout-freeze-v1", "devFreeze": DEV_FREEZE.as_posix(),
               "devFreezeSha256": _sha(root / DEV_FREEZE), "hashes": current,
               "dataset": dataset}
    output.mkdir(parents=True)
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


async def _replay_t141(root: Path, cases: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Exact 0-LLM replay of the Adaptive T141 Hybrid branch (router V2 sent all to Hybrid)."""
    runtime = build_workflow_runtime(root, {}, providers=offline_providers(), **T141_PROFILE)
    evidence = {}
    try:
        for case in cases:
            result = await runtime.workflow.retrieve(
                str(case["question"]), QuestionContext(),
                request_id=f"t147-replay-{case['caseId']}", hybrid_only=True)
            evidence[str(case["caseId"])] = result.evidence
        return {"evidence": evidence, "sources": runtime.sources}
    finally:
        runtime.close()


def baseline_rows(root: Path, case_ids: Sequence[str]) -> list[dict[str, Any]]:
    """Score the T141 baseline on the current dataset from an exact replay of its evidence.

    Parity: every saved READY row must be reproduced unit for unit and, scored on the
    previous dataset, give the saved scores. Rows saved without evidence (asked to clarify)
    keep a zero score, as in the original summary.
    """
    saved = {json.loads(x)["caseId"]: json.loads(x)
             for x in (root / T141_ROWS).read_text("utf-8").splitlines()}
    datasets = {name: {c["caseId"]: c for c in json.loads((root / path).read_text("utf-8"))}
                for name, path in (("previous", PREVIOUS_DATASET), ("current", DATASET))}
    replayable = [i for i in case_ids if saved[i]["status"] == "READY"]
    replay = asyncio.run(_replay_t141(root, [datasets["current"][i] for i in replayable]))
    rows, mismatched = [], []
    for case_id in case_ids:
        if case_id not in replayable:
            rows.append({"caseId": case_id, **{m: 0.0 for m in METRICS}})
            continue
        evidence = replay["evidence"][case_id]
        units = visible_context(evidence, replay["sources"])
        scores = {name: score_retrieval_case(evidence_requirement_groups(cases[case_id]), units)
                  for name, cases in datasets.items()}
        previous = {"recallAt5": scores["previous"].recall_at_5 or 0.0,
                    "mrrAt5": scores["previous"].mrr_at_5 or 0.0,
                    "finalContextRecall": scores["previous"].final_context_recall or 0.0}
        if [e.node_id for e in evidence] != saved[case_id]["evidenceIds"] or any(
                abs(previous[m] - _flat(saved[case_id])[m]) > 1e-9 for m in METRICS):
            mismatched.append(case_id)
        current = scores["current"]
        rows.append({"caseId": case_id, "recallAt5": current.recall_at_5 or 0.0,
                     "mrrAt5": current.mrr_at_5 or 0.0,
                     "finalContextRecall": current.final_context_recall or 0.0})
    if mismatched:
        raise ValueError(f"T141 replay does not reproduce saved rows: {mismatched}")
    return rows


def paired_bootstrap(left: Sequence[float], right: Sequence[float], *, rounds: int = 10_000,
                     seed: int = 20261018) -> dict[str, float]:
    """Mean(right − left) with a 95% percentile interval (descriptive only)."""
    if len(left) != len(right) or not left:
        raise ValueError("Paired bootstrap needs equal, non-empty samples")
    diffs = [b - a for a, b in zip(left, right, strict=True)]
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(rounds))
    return {"mean": sum(diffs) / len(diffs), "low": means[int(0.025 * rounds)],
            "high": means[int(0.975 * rounds) - 1]}


def gate(retrieval: Mapping[str, Mapping[str, float]],
         answers: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """ADR-0103: R1 retrieval no-loss (FCR tolerance), A1 strict >, A2 DIRECT ≥, A3 behavior ≥."""
    r1 = no_loss(retrieval["candidate"], retrieval["baseline"], FCR_TOLERANCE)
    cand, base = answers["candidate"], answers["baseline"]
    a1 = cand["strict"] > base["strict"]
    a2 = cand["directStrict"] >= base["directStrict"]
    a3 = cand["behaviorMatched"] >= base["behaviorMatched"]
    return {"R1": r1, "A1": a1, "A2": a2, "A3": a3,
            "decision": "PASS" if r1 and a1 and a2 and a3 else "FAIL"}


def _answer_facts(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    grounded = [r for r in rows if r["caseType"] in GROUNDED_TYPES]
    direct = [r for r in grounded if r["caseType"] == "DIRECT"]
    behavior = [r for r in rows if r["caseType"] not in GROUNDED_TYPES]
    return {
        "strict": sum(_strict(r) for r in grounded) / max(1, len(grounded)),
        "directStrict": sum(_strict(r) for r in direct) / max(1, len(direct)),
        "behaviorMatched": sum(bool(r.get("behaviorMatched")) for r in behavior),
        "byType": {kind: sum(_strict(r) for r in grounded if r["caseType"] == kind)
                   / max(1, sum(r["caseType"] == kind for r in grounded))
                   for kind in sorted(GROUNDED_TYPES)},
    }


def run(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    root, output = root.resolve(), output.resolve()
    freeze(root, output)
    profile = preflight(environment)
    candidate_env = {**environment, **RANKING_ENV}
    report: dict[str, Any] = {"schemaVersion": "t147-heldout-v1", "side": "HELD_OUT_ONCE",
                              "reuseNote": "Second use of the 143 grounded held-out cases "
                                           "(first: T141 retrieval).", "profile": profile}
    # Retrieval (R1): Adaptive V4 vs saved Adaptive T141 held-out rows.
    grounded = heldout_cases(root, confirmed=True, grounded_only=True)
    budget = CappedRetrievalBudget(output / "retrieval-budget")
    budget.cap = RETRIEVAL_QWEN_CAP
    stops: dict[str, str | None] = {}
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(candidate_env)), budget)
        try:
            records = asyncio.run(collect(
                providers, root, candidate_env, "ADAPTIVE_V4", grounded, budget,
                output / "retrieval-v4.jsonl",
                options={**T141_PROFILE, "router_profile": RouterProfile.V4}))
            stops["retrieval"] = None
        except (DiagnosticStop, OSError) as exc:
            stops["retrieval"] = budget.stop_reason or f"{type(exc).__name__}: {exc}"
            sink = output / "retrieval-v4.jsonl"
            records = [json.loads(x) for x in sink.read_text("utf-8").splitlines()] \
                if sink.exists() else []
    ids = [r["caseId"] for r in records]
    cand_rows = [_flat(r) for r in records]
    base_rows = baseline_rows(root, ids)
    retrieval = {"candidate": summarize(cand_rows), "baseline": summarize(base_rows)}
    report["retrieval"] = {
        **retrieval, "cases": len(ids), "qwenCalls": budget.calls,
        "bookragShare": sum(r["initialRoute"] == "HIERARCHICAL_RAG" for r in records)
        / max(1, len(records)),
        "paired": {m: paired_bootstrap([b[m] for b in base_rows], [c[m] for c in cand_rows])
                   for m in METRICS} if ids else {},
    }
    # Answers (A1–A3): candidate vs baseline end to end on all 159 held-out cases.
    cases = heldout_cases(root, confirmed=True, grounded_only=False)
    answer_budget = CappedAnswerBudget(output / "answers-budget", ANSWER_QWEN_CAP)
    judge_settings = make_deepseek_judge_settings(environment)
    judge = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings), cap=JUDGE_CAP)
    (output / "answers").mkdir()
    rows: dict[str, list[dict[str, Any]]] = {}
    plan = ((CANDIDATE, candidate_env, RouterProfile.V4, BookRAGAnswerProfile.PLAN_SOLVE_V1),
            (BASELINE, dict(environment), RouterProfile.V2, BookRAGAnswerProfile.LEGACY))
    for label, env, router, arm in plan:
        with ExitStack() as resources:
            providers = memoize_retrieval_roles(wrap_diagnostic_providers(
                resources.enter_context(build_query_providers(env)), answer_budget))
            try:
                rows[label] = asyncio.run(_answer_rows(
                    root, output / "answers", env, providers, judge, answer_budget, label, cases,
                    router=router, arm=arm, force_bookrag=False))
                stops[label] = None
            except (DiagnosticStop, ValueError, OSError) as exc:
                stops[label] = answer_budget.stop_reason or f"{type(exc).__name__}: {exc}"
    facts = {"candidate": _answer_facts(rows.get(CANDIDATE, [])),
             "baseline": _answer_facts(rows.get(BASELINE, []))}
    complete = all(len(rows.get(label, [])) == len(cases) for label in (CANDIDATE, BASELINE))
    by_case = {label: {r["caseId"]: _strict(r) for r in rows.get(label, [])
                       if r["caseType"] in GROUNDED_TYPES} for label in (CANDIDATE, BASELINE)}
    shared = sorted(set(by_case[CANDIDATE]) & set(by_case[BASELINE]))
    report["answers"] = {
        **facts, "cases": len(cases), "complete": complete,
        "qwenCalls": answer_budget.calls, "judgeCalls": judge.calls,
        "judge": judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True),
        "summary": {label: summarize_answers(r, sum(c["caseType"] in GROUNDED_TYPES
                                                    for c in cases)) for label, r in rows.items()},
        "pairedStrict": paired_bootstrap([by_case[BASELINE][i] for i in shared],
                                         [by_case[CANDIDATE][i] for i in shared])
        if shared else {},
        "winsLosses": [sum(by_case[CANDIDATE][i] > by_case[BASELINE][i] for i in shared),
                       sum(by_case[CANDIDATE][i] < by_case[BASELINE][i] for i in shared)],
    }
    report["stops"] = stops
    report["gate"] = gate(retrieval, facts) if complete and all(
        v is None for v in stops.values()) else {"decision": "INCOMPLETE"}
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-heldout-once", action="store_true")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    if not (args.confirm_heldout_once and args.confirm_live_api):
        raise SystemExit("T147 needs --confirm-heldout-once and --confirm-live-api (ADR-0103)")
    from dotenv import load_dotenv

    root = Path.cwd().resolve()
    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    report = run(root, args.output_dir, dict(os.environ))
    print(json.dumps({"gate": report["gate"], "stops": report["stops"],
                      "retrieval": {k: report["retrieval"][k] for k in
                                    ("candidate", "baseline", "cases", "qwenCalls",
                                     "bookragShare")},
                      "answers": {k: report["answers"][k] for k in
                                  ("candidate", "baseline", "qwenCalls", "judgeCalls",
                                   "winsLosses", "pairedStrict")}},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
