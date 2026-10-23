"""T151 development measurement of Qwen thinking on the DEEP role (ADR-0105).

``run`` answers every dev case (grounded + behavior) with router V4 + PLAN_SOLVE_V1, first
with thinking OFF, then with thinking ON for the DEEP role only (``enable_thinking=true``,
``thinking_budget=1024``, temperature 0 — the ADR-0069 opt-in). The router, clarification
and planner responses are memoized across both arms, so both see the same route and
retrieval. The judge is the pinned official DeepSeek client. ``gate`` is fixed by ADR-0105.
Held-out cases are refused by ``development_cases``.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from statistics import median, quantiles
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.routing import RouterProfile

from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t140_dev_answer import summarize as summarize_answers
from edu_law_eval.t145_adaptive_dev import (
    FROZEN as T145_FROZEN,
)
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    CappedAnswerBudget,
    _answer_cases,
    _answer_rows,
    memoize_retrieval_roles,
    preflight,
)
from edu_law_eval.t150_rule_graph_dev import TARGET_TYPES, verifier_fail

ARM = BookRAGAnswerProfile.PLAN_SOLVE_V1
OFF, ON = "ADAPTIVE_V4_PLAN_SOLVE_V1", "ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024"
# User-approved envelope (19/10/2026): T151 ≤ 1.100 Qwen / ≤ 260 DeepSeek judge.
QWEN_CAP, JUDGE_CAP = 1100, 260
MIN_GAIN, MAX_EXTRA_VERIFIER_FAIL, MAX_EXTRA_PROVIDER_ERRORS = 0.03, 2, 2
FROZEN = (
    *T145_FROZEN,
    *(Path("packages/rag_engine/src/edu_law_rag") / name for name in (
        "providers/empiriolabs.py", "providers/query_factory.py", "workflow/rule_check.py",
        "workflow/rule_context.py")),
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t151-dev-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN}}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T151 freeze: {drift}")


def provider_error(row: Mapping[str, Any]) -> bool:
    return row.get("actualResponseType") == "ERROR"


def gate(off: Sequence[Mapping[str, Any]], on: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """ADR-0105 gate on the cases both arms completed."""
    base = {r["caseId"]: r for r in off}
    cand = {r["caseId"]: r for r in on}
    shared = sorted(set(base) & set(cand))

    def strict(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> float:
        return sum(_strict(rows[i]) for i in ids) / len(ids) if ids else 0.0

    def count(rows: Mapping[str, Mapping[str, Any]], test: Any, ids: Sequence[str]) -> int:
        return sum(bool(test(rows[i])) for i in ids)

    target = [i for i in shared if base[i]["caseType"] in TARGET_TYPES]
    direct = [i for i in shared if base[i]["caseType"] == "DIRECT"]
    behavior = [i for i in shared if base[i]["caseType"] not in GROUNDED_TYPES]
    wins = sum(_strict(cand[i]) > _strict(base[i]) for i in target)
    losses = sum(_strict(cand[i]) < _strict(base[i]) for i in target)
    matched = {"off": count(base, lambda r: r.get("behaviorMatched"), behavior),
               "on": count(cand, lambda r: r.get("behaviorMatched"), behavior)}
    fails = {"off": count(base, verifier_fail, shared), "on": count(cand, verifier_fail, shared)}
    errors = {"off": count(base, provider_error, shared), "on": count(cand, provider_error, shared)}
    checks = {
        "targetGain": strict(cand, target) >= strict(base, target) + MIN_GAIN,
        "winsExceedLosses": wins > losses,
        "directNotLower": strict(cand, direct) >= strict(base, direct),
        "behaviorNotLower": matched["on"] >= matched["off"],
        "verifierFail": fails["on"] <= fails["off"] + MAX_EXTRA_VERIFIER_FAIL,
        "providerErrors": errors["on"] <= errors["off"] + MAX_EXTRA_PROVIDER_ERRORS,
    }
    return {"shared": len(shared), "targetCases": len(target), "directCases": len(direct),
            "behaviorCases": len(behavior),
            "strictTarget": {"off": strict(base, target), "on": strict(cand, target)},
            "strictDirect": {"off": strict(base, direct), "on": strict(cand, direct)},
            "winsLosses": [wins, losses], "behaviorMatched": matched, "verifierFail": fails,
            "providerErrors": errors, "checks": checks, "pass": all(checks.values())}


def telemetry(journal: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Calls, tokens, latency and finish reasons per ``method/role`` from attempts.jsonl."""
    started: dict[int, tuple[str, str]] = {}
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for event in journal:
        if event.get("event") == "START":
            started[int(event["call"])] = (str(event["method"]), str(event["role"]))
        elif event.get("event") == "FINISH" and int(event["call"]) in started:
            method, role = started[int(event["call"])]
            groups[f"{method}/{role}"].append(event)
    report: dict[str, dict[str, Any]] = {}
    for key, events in sorted(groups.items()):
        wires = [e.get("wireResponse") or {} for e in events]
        usages = [w.get("usage") or {} for w in wires]

        def total(name: str, usages: list[Mapping[str, Any]] = usages) -> int:
            return sum(u.get(name) or 0 for u in usages)

        reasoning = sum((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
                        for u in usages)
        elapsed = sorted(float(e["elapsedMs"]) for e in events if e.get("elapsedMs") is not None)
        report[key] = {
            "calls": len(events),
            "errors": dict(Counter(str(e["errorCode"]) for e in events if e.get("errorCode"))),
            "finishReasons": dict(Counter(str(w.get("finishReason")) for w in wires)),
            "promptTokens": total("prompt_tokens"), "completionTokens": total("completion_tokens"),
            "reasoningTokens": reasoning,
            "medianMs": median(elapsed) if elapsed else None,
            "p90Ms": quantiles(elapsed, n=10)[-1] if len(elapsed) >= 2 else None,
        }
    return report


def _journal(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def run(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    return run_pair(root, output, environment, _answer_cases(root, None, behavior=True),
                    qwen_cap=QWEN_CAP, judge_cap=JUDGE_CAP, side="DEV_ONLY")


def run_pair(root: Path, output: Path, environment: Mapping[str, str],
             cases: Sequence[Mapping[str, Any]], *, qwen_cap: int, judge_cap: int,
             side: str) -> dict[str, Any]:
    """Thinking OFF then ON on the given cases with shared router/planner memo (T151)."""
    env = {**environment, **RANKING_ENV}
    (output / "run").mkdir(parents=True, exist_ok=False)
    budget = CappedAnswerBudget(output / "run-budget", qwen_cap)
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings), cap=judge_cap)
    rows: dict[str, list[dict[str, Any]]] = {}
    stop = None
    with ExitStack() as resources:
        off = memoize_retrieval_roles(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env)), budget))
        thinking = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        # Same memoized router/clarification/planner clients: identical routes and retrieval.
        on = replace(thinking, decision=off.decision, planner=off.planner)
        try:
            for label, providers in ((OFF, off), (ON, on)):
                rows[label] = asyncio.run(_answer_rows(
                    root, output / "run", env, providers, judge_provider, budget, label, cases,
                    router=RouterProfile.V4, arm=ARM, force_bookrag=False))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    grounded = sum(c["caseType"] in GROUNDED_TYPES for c in cases)
    summary: dict[str, Any] = {
        "schemaVersion": "t151-run-v1", "side": side,
        "thinking": {"role": "DEEP", "enableThinking": True, "thinkingBudget": 1024,
                     "temperature": 0},
        "judge": judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True),
        "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls, "stopReason": stop,
        "memoHits": {"decision": getattr(off.decision, "hits", 0),
                     "planner": getattr(off.planner, "hits", 0)},
        "cases": len(cases), "groundedCases": grounded,
        "summary": {label: summarize_answers(r, grounded) for label, r in rows.items()},
        "telemetry": telemetry(_journal(budget.journal)),
    }
    if len(rows) == 2:
        summary["gate"] = gate(rows[OFF], rows[ON])
    (output / "run-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "run"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output), indent=1)[:600])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api:
        raise SystemExit("Live T151 runs require --confirm-live-api (user-approved envelope)")
    preflight(environment)
    report = run(root, output, environment)
    print(json.dumps({k: report[k] for k in ("qwenCalls", "judgeCalls", "stopReason")}))
    print(json.dumps(report.get("gate", report["summary"]), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
