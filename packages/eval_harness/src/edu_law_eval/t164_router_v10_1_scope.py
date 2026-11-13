"""F21.13 (user 09/11): the 20 former out-of-scope cases through router V10.1, nothing else.

The 265-case arm has no out-of-scope group, so this prompt's ``outOfScope`` was never measured. Only
the router's own call through ``AdaptiveWorkflow.route_decision``: no answer, no judge, one run, a
hard cap of 20 Qwen calls. The result is reported as it is; it never tunes the prompt or the guard.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter
from typing import Any

from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile, router_prompt_sha256
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_ENVIRONMENT, build_workflow_runtime

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t164_q4_answers import RETRIEVALS, rows_of
from edu_law_eval.t164_router_v9 import RETRIEVAL, cases_for
from edu_law_eval.t164_router_v10 import GENERAL, decision_row

OUTPUT = Path("tmp/t164/router-v10-1-outscope")
QWEN_CAP = CASES = 20
CASE_CALLS = 1  # never a second call: a failed case stays failed and is reported
ENVIRONMENT = {**RESEARCH_PROFILE_ENVIRONMENT,
               "ADAPTIVE_ROUTER_PROFILE": RouterProfile.V10_1.value}
PROMPT_SHA256 = router_prompt_sha256(RouterProfile.V10_1)


def spent(output: Path) -> int:
    """Every call this check ever sent: a resumed run shares the same 20."""
    return sum(1 for journal in output.glob("budget-*/attempts.jsonl")
               for line in journal.read_text("utf-8").splitlines()
               if '"event": "START"' in line)


def said_out_of_scope(output: Path) -> dict[str, bool | None]:
    """What the LLM itself answered per case; ``None`` when it left no valid JSON object."""
    said: dict[str, bool | None] = {}
    for journal in sorted(output.glob("budget-*/attempts.jsonl")):
        starts: dict[str, str] = {}
        for line in journal.read_text("utf-8").splitlines():
            event = json.loads(line)
            if event.get("event") == "START":
                starts[str(event["call"])] = str(event["caseId"])
            elif event.get("event") == "FINISH" and str(event.get("call")) in starts:
                case_id = starts[str(event["call"])]
                try:
                    payload = json.loads(event.get("responseText") or "")
                    said[case_id] = bool(payload["outOfScope"])
                except (json.JSONDecodeError, KeyError, TypeError):
                    said[case_id] = None
    return said


def summarize(rows: Sequence[Mapping[str, Any]],
              said: Mapping[str, bool | None]) -> dict[str, Any]:
    """How many reach ``GENERAL_LLM``, and for the rest whether the LLM or the guard kept them."""
    kept = [r for r in rows if r["route"] != GENERAL]
    return {
        "cases": len(rows),
        "general": len(rows) - len(kept),
        "kept": sorted(r["caseId"] for r in kept),
        "llmSaidOutOfScope": sum(said.get(r["caseId"]) is True for r in rows),
        "reopenedByGuard": sorted(r["caseId"] for r in kept
                                  if said.get(r["caseId"]) is True and not r["fallbackCause"]),
        "fallbacks": dict(Counter(str(r["fallbackCause"]) for r in rows if r["fallbackCause"])),
        "branches": dict(Counter(str(r["route"]) for r in rows)),
        "promptSha256": PROMPT_SHA256,
    }


def run(root: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    output = root / OUTPUT
    output.mkdir(parents=True, exist_ok=True)
    freeze = output / "freeze.json"
    if freeze.exists() and json.loads(freeze.read_text("utf-8"))["promptSha256"] != PROMPT_SHA256:
        raise SystemExit("The prompt changed since freeze.json: this check has one prompt")
    every = cases_for(root, "outscope")
    if len(every) != CASES:
        raise SystemExit(f"Expected {CASES} out-of-scope cases, found {len(every)}: nothing sent")
    if not freeze.exists():
        freeze.write_text(json.dumps({"promptSha256": PROMPT_SHA256}, indent=1) + "\n", "utf-8")
    done = rows_of(output)
    cases = [c for c in every if c["caseId"] not in done]
    before = spent(output)
    if before + len(cases) > QWEN_CAP:
        raise SystemExit(f"{before + len(cases)} calls needed, cap {QWEN_CAP}: nothing was sent")
    budget = DiagnosticBudget(output / f"budget-{len(list(output.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=before)
    budget.cap, budget.workflow_limit = QWEN_CAP, CASE_CALLS
    env = {**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT}
    stop: str | None = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        runtime = build_workflow_runtime(root, env, providers=providers)

        async def decide_all() -> None:
            for index, case in enumerate(cases, 1):
                calls = budget.calls
                budget.begin(str(case["caseId"]), "ROUTER_V10_1_OUTSCOPE")
                started = perf_counter()
                try:
                    decision = await runtime.workflow.route_decision(
                        str(case["question"]), QuestionContext())
                finally:
                    budget.end()
                append_receipt(output / "rows.jsonl", decision_row(
                    case, "outscope", decision, budget.calls - calls, perf_counter() - started))
                print(f"outscope {index}/{len(cases)} {case['caseId']} {decision.route.value} "
                      f"{decision.fallback_cause or ''} qwen={budget.calls}/{QWEN_CAP}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(decide_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"written": len(rows_of(output)), "stopReason": stop, "qwenCallsTotal": budget.calls,
               "qwenCap": QWEN_CAP, "promptSha256": PROMPT_SHA256}
    append_receipt(output / "segments.jsonl", receipt)
    return receipt


def report(root: Path) -> dict[str, Any]:
    output = root / OUTPUT
    summary = summarize(list(rows_of(output).values()), said_out_of_scope(output))
    (output / "report.json").write_bytes(
        (json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_router_v10_1_scope")
    parser.add_argument("mode", choices=("run", "report"))
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "report":
        print(json.dumps(report(root), ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api:
        raise SystemExit("A run calls Qwen: it requires --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **RETRIEVALS[RETRIEVAL][1], **ENVIRONMENT})
    print(json.dumps(run(root, environment)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
