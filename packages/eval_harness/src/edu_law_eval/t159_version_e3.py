"""T159 E3: version-aware ablations and additions on our Adaptive system (ADR-0111 §6, dev only).

Baseline: the saved dev rows of the best configuration (V4 + GRAPH_PRIOR_V1 + PLAN_SOLVE_V1 +
thinking DEEP; T151 dev ON rows and the T157 Gate A fresh baseline rows). Each arm changes one
version-aware component and re-runs only the dev cases whose retrieval request it can change,
chosen deterministically from the question before any call; every other case keeps its
baseline row. Router, clarification, planner and DEEP requests identical to a saved live run are
replayed from its journal, so an unchanged input reproduces the baseline output exactly.

Arms (``ARMS``): ``NO_DOC_FILTER`` and ``NO_APPLICABILITY`` remove a component (report only);
``SUBQUERY_V1`` and ``SUBQUERY_EDIFF`` add one and are gated (ADR-0111 §6). User-approved
envelope (21/10/2026): E3 ≤ 2.000 Qwen / ≤ 600 judge; the per-arm caps below sum within it.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import DOCUMENTS, analyze_question
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.version_plan import VersionAblation

from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import DATASET, development_cases
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    SPLIT,
    CappedAnswerBudget,
    _answer_rows,
    preflight,
)
from edu_law_eval.t150_rule_graph_dev import verifier_fail
from edu_law_eval.t151_thinking_dev import provider_error
from edu_law_eval.t153_g3_offline import JOURNALS, load_responses
from edu_law_eval.t153_structured_offline import RULE_GRAPH
from edu_law_eval.t157_bookindex_live import replay_hits, replaying, routed_to_bookrag
from edu_law_eval.t157_bookindex_offline import STRESS_MANIFESTS, stress_categories
from edu_law_eval.t159_version_leakage import RowKind, score_row

BASE = "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024"
BASE_ROWS = (Path("tmp/t151/dev-v1/run/cases.jsonl"), Path("tmp/t157/live-v1/answers/cases.jsonl"))
REVISED_IN_T151 = frozenset({"pilot-057"})  # T154 gold revision; T157 re-ran it fresh
T151_SUMMARY = Path("tmp/t151/dev-v1/run-summary.json")
EXTRA_JOURNALS = (Path("tmp/t157/live-v1/answers-budget/attempts.jsonl"),
                  Path("tmp/t157/live-v1/retrieval-budget/attempts.jsonl"))
CASE_CALLS = 30
MIN_GAIN, MAX_DEV_DROP, MAX_EXTRA_FAILS = 0.03, 0.01, 2
SOURCES = Path("packages/rag_engine/src/edu_law_rag")
HARNESS = Path("packages/eval_harness/src/edu_law_eval")
FROZEN = (
    DATASET, SPLIT, RULE_GRAPH / "manifest.json", *STRESS_MANIFESTS, *BASE_ROWS, T151_SUMMARY,
    *(SOURCES / name for name in (
        "workflow/version_plan.py", "workflow/question_scope.py", "workflow/engine.py",
        "workflow/runtime.py", "workflow/grounded.py", "workflow/answer_augmentation.py",
        "workflow/rule_context.py", "workflow/routing.py", "workflow/clarification.py",
        "retrieval/bookrag/operators.py", "retrieval/bookrag/retriever.py",
        "retrieval/bookrag/structure.py", "retrieval/family_hybrid.py", "retrieval/hybrid.py",
        "providers/query_factory.py", "providers/empiriolabs.py")),
    *(HARNESS / name for name in ("t159_version_e3.py", "t145_adaptive_dev.py",
                                  "t159_version_leakage.py", "version_leakage.py")),
)

Selector = Callable[[Mapping[str, Any], Mapping[str, Any]], bool]


def _scope(case: Mapping[str, Any]) -> Any:
    return analyze_question(str(case["question"]), QuestionContext())


def narrowed_scope(case: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Grounded case whose retrieval scope is narrower than the three regulations."""
    return case["caseType"] in GROUNDED_TYPES and _scope(case).document_ids != DOCUMENTS


def inferred_scope(case: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Grounded case whose regulation is inferred from a cohort/admission/study year."""
    analysis = _scope(case)
    return (case["caseType"] in GROUNDED_TYPES and not analysis.explicit_documents
            and analysis.document_ids != DOCUMENTS)


def bookrag_multi_document(case: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Baseline sent it to BookRAG with two or more regulations in scope (``V_s`` can differ)."""
    return routed_to_bookrag(row) and len(_scope(case).document_ids) >= 2


@dataclass(frozen=True)
class E3Arm:
    name: str
    select: Selector
    qwen_cap: int
    judge_cap: int
    gated: bool
    env: Mapping[str, str] = field(default_factory=dict)
    options: Mapping[str, Any] = field(default_factory=dict)


ARMS = {arm.name: arm for arm in (
    E3Arm("NO_DOC_FILTER", narrowed_scope, 900, 200, gated=False,
          options={"version_ablation": VersionAblation.NO_DOC_FILTER}),
    E3Arm("NO_APPLICABILITY", inferred_scope, 300, 80, gated=False,
          options={"version_ablation": VersionAblation.NO_APPLICABILITY}),
    E3Arm("SUBQUERY_V1", bookrag_multi_document, 400, 120, gated=True,
          env={"ADAPTIVE_BOOKRAG_VERSION_SCOPE": "SUBQUERY_V1"}),
    E3Arm("SUBQUERY_EDIFF", bookrag_multi_document, 400, 120, gated=True,
          env={"ADAPTIVE_BOOKRAG_VERSION_SCOPE": "SUBQUERY_V1",
               "ADAPTIVE_BOOKRAG_EDIFF": "EDIFF_PAIRS_V1"}),
)}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def freeze(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t159-e3-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN},
               "arms": {name: {"qwenCap": a.qwen_cap, "judgeCap": a.judge_cap,
                               "gated": a.gated, "env": dict(a.env),
                               "options": {k: str(v) for k, v in a.options.items()}}
                        for name, a in ARMS.items()}}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T159 E3 freeze: {drift}")


def baseline_rows(root: Path) -> dict[str, dict[str, Any]]:
    """Saved dev rows of the best configuration; a later file replaces an earlier row."""
    dev = set(json.loads((root / SPLIT).read_text("utf-8"))["devCaseIds"])
    rows: dict[str, dict[str, Any]] = {}
    for path in BASE_ROWS:
        for row in _rows(root / path):
            if row["method"] != BASE or row["caseId"] not in dev:
                continue
            if path == BASE_ROWS[0] and row["caseId"] in REVISED_IN_T151:
                continue
            rows[row["caseId"]] = row
    return rows


def arm_cases(root: Path, arm: E3Arm) -> list[dict[str, Any]]:
    base = baseline_rows(root)
    return [case for case in development_cases(root, root / SPLIT, include_behavior=True)
            if case["caseId"] in base and arm.select(case, base[case["caseId"]])]


def run_arm(root: Path, output: Path, environment: Mapping[str, str], name: str
            ) -> dict[str, Any]:
    check_freeze(root, output)
    arm = ARMS[name]
    settings = make_deepseek_judge_settings(environment)
    manifest = judge_config_manifest(settings).model_dump(mode="json", by_alias=True)
    if manifest != json.loads((root / T151_SUMMARY).read_text("utf-8"))["judge"]:
        raise ValueError("Judge configuration differs from the one that scored the baseline")
    sink = output / name
    sink.mkdir(parents=True, exist_ok=True)
    done = {row["caseId"] for row in _rows(sink / "cases.jsonl")}
    cases = [case for case in arm_cases(root, arm) if case["caseId"] not in done]
    env = {**environment, **RANKING_ENV, **arm.env,
           "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix()}
    journals = [root / p for p in (*JOURNALS, *EXTRA_JOURNALS)] + [
        output / f"{other}-budget" / "attempts.jsonl" for other in ARMS]
    responses = load_responses([p for p in journals if p.exists()])
    budget = CappedAnswerBudget(output / f"{name}-budget", arm.qwen_cap)
    budget.workflow_limit = CASE_CALLS
    judge = CountedJudgeProvider(DeepSeekOpenAIChatClient(settings), cap=arm.judge_cap)
    stop = None
    with ExitStack() as resources:
        providers = replaying(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True), responses)
        try:
            asyncio.run(_answer_rows(
                root, sink, env, providers, judge, budget, f"T159_E3_{name}", cases,
                router=RouterProfile.V4, arm=BookRAGAnswerProfile.PLAN_SOLVE_V1,
                force_bookrag=False, runtime_options=arm.options))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    summary = {"arm": name, "cases": len(cases) + len(done), "recorded":
               len(_rows(sink / "cases.jsonl")), "qwenCalls": budget.calls,
               "judgeCalls": judge.calls, "stopReason": stop,
               "replayHits": replay_hits(providers), "judge": manifest}
    with (output / "runs.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(summary, ensure_ascii=False) + "\n")
    return summary


# --- report --------------------------------------------------------------------------------

def _rate(values: Sequence[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _vlr(cases: Mapping[str, Mapping[str, Any]], rows: Mapping[str, Mapping[str, Any]],
         ids: Sequence[str]) -> dict[str, float | None]:
    scored = [s for i in ids if (s := score_row(cases[i], rows[i], RowKind.ANSWER))]
    return {key: _rate([float(s[key]) for s in scored if s[key] is not None])
            for key in ("vlrAt5", "vlrContext", "vlrCitation")}


def compare_arm(cases: Mapping[str, Mapping[str, Any]], base: Mapping[str, Mapping[str, Any]],
                arm_rows: Mapping[str, Mapping[str, Any]], stress: Mapping[str, str],
                gated: bool) -> dict[str, Any]:
    """Arm vs baseline on the arm's cases, and (gated arms) the ADR-0111 E3 gate over dev."""
    ids = sorted(arm_rows)
    candidate = {**base, **arm_rows}
    wins = sum(_strict(arm_rows[i]) > _strict(base[i]) for i in ids)
    losses = sum(_strict(arm_rows[i]) < _strict(base[i]) for i in ids)
    result: dict[str, Any] = {
        "cases": len(ids),
        "strict": {"base": _rate([_strict(base[i]) for i in ids]),
                   "arm": _rate([_strict(arm_rows[i]) for i in ids])},
        "conclusion": {
            "base": _rate([float((base[i].get("judgeScore") or {}).get("conclusionScore") or 0)
                           for i in ids]),
            "arm": _rate([float((arm_rows[i].get("judgeScore") or {}).get("conclusionScore")
                                or 0) for i in ids])},
        "winsLosses": [wins, losses],
        "leakage": {"base": _vlr(cases, base, ids), "arm": _vlr(cases, arm_rows, ids)},
    }
    if not gated:
        return result
    every = sorted(base)
    target = [i for i in every
              if base[i]["caseType"] == "SYNTHESIS_COMPARISON" or stress.get(i) == "CHANGE"]
    direct = [i for i in every if base[i]["caseType"] == "DIRECT" and i not in stress]
    behavior = [i for i in every if base[i]["caseType"] not in GROUNDED_TYPES]

    def strict(rows: Mapping[str, Mapping[str, Any]], group: Sequence[str]) -> float:
        return sum(_strict(rows[i]) for i in group) / len(group) if group else 0.0

    def count(rows: Mapping[str, Mapping[str, Any]], test: Any) -> int:
        return sum(bool(test(rows[i])) for i in every)

    target_wins = sum(_strict(candidate[i]) > _strict(base[i]) for i in target)
    target_losses = sum(_strict(candidate[i]) < _strict(base[i]) for i in target)
    base_vlr, cand_vlr = _vlr(cases, base, every), _vlr(cases, candidate, every)
    checks = {
        "targetGain": strict(candidate, target) >= strict(base, target) + MIN_GAIN,
        "targetWinsExceedLosses": target_wins > target_losses,
        "devNotLower": strict(candidate, every) >= strict(base, every) - MAX_DEV_DROP,
        "directNotLower": strict(candidate, direct) >= strict(base, direct),
        "behaviorNotLower": (count(candidate, lambda r: r.get("behaviorMatched") and
                                   r["caseId"] in behavior)
                             >= count(base, lambda r: r.get("behaviorMatched") and
                                      r["caseId"] in behavior)),
        "verifierFail": count(candidate, verifier_fail) <= count(base, verifier_fail)
        + MAX_EXTRA_FAILS,
        "providerErrors": count(candidate, provider_error) <= count(base, provider_error)
        + MAX_EXTRA_FAILS,
        "leakageNotHigher": (cand_vlr["vlrContext"] or 0.0) <= (base_vlr["vlrContext"] or 0.0),
    }
    result["gate"] = {"targetCases": len(target), "devCases": len(every),
                      "strictTarget": {"base": strict(base, target),
                                       "candidate": strict(candidate, target)},
                      "strictDev": {"base": strict(base, every),
                                    "candidate": strict(candidate, every)},
                      "targetWinsLosses": [target_wins, target_losses],
                      "checks": checks, "pass": all(checks.values())}
    return result


def report(root: Path, output: Path) -> dict[str, Any]:
    cases = {c["caseId"]: c for c in json.loads((root / DATASET).read_text("utf-8"))}
    base = baseline_rows(root)
    stress = stress_categories(root)
    arms = {}
    for name, arm in ARMS.items():
        rows = {r["caseId"]: r for r in _rows(output / name / "cases.jsonl")}
        if rows:
            arms[name] = compare_arm(cases, base, rows, stress, arm.gated)
    result = {"schemaVersion": "t159-e3-report-v1", "baselineRows": len(base), "arms": arms}
    (output / "report.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "plan", "preflight", "run", "report"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--arm", choices=sorted(ARMS))
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output)["arms"], indent=1))
        return
    if args.mode == "plan":
        print(json.dumps({name: len(arm_cases(root, arm)) for name, arm in ARMS.items()}))
        return
    if args.mode == "report":
        print(json.dumps(report(root, output), indent=1, ensure_ascii=False)[:6000])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("Live T159 E3 runs need --arm and --confirm-live-api")
    preflight(environment)
    print(json.dumps(run_arm(root, output, environment, args.arm), ensure_ascii=False))


if __name__ == "__main__":
    main()
