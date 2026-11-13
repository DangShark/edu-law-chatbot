"""F21.7 (user 09/11): can routing reach 90% on benchmark v2.3? Three declared steps, one hard cap.

Step 1, no call: the "new number" rule. Step 2: the dependency question with thinking. Step 3: the
two-way check on the stored Hybrid attempts, two arms on dev, the chosen candidate once on held-out.
No answer and no judge, so Overall is not measured here. Only v2.3; the real number comes from the
sealed benchmark.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.route_adjudication import (
    ADJUDICATION_PROMPT_SHA256,
    AnswerRouteAdjudicator,
)
from edu_law_rag.workflow.route_escalation import (
    DEPENDENCY_PROMPT_SHA256,
    ArticleDependencyJudge,
    ArticleRelation,
    cited_articles,
    derives_number,
    writes_calculation,
)
from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_V7_ENVIRONMENT

from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t164_q4_answers import RETRIEVALS, routed, rows_of
from edu_law_eval.t164_route_dependency import (
    HIERARCHICAL,
    HYBRID,
    RETRIEVAL,
    _answer,
    _inputs,
    candidates,
)

OUTPUT = Path("tmp/t164/route-90")
QWEN_CAP = 401
TARGET = 221  # 90% of the 245 grounded cases
CASE_CALLS = 2  # one call; one more only for a rate-limited attempt the budget journals
DEPENDENCY_ARM = "dependency-deep"
ARMS = ("adjudication-fast", "adjudication-deep")


def spent(output: Path) -> int:
    """Qwen calls of every step: one budget, never reset by a new arm."""
    return sum(1 for journal in output.glob("*/budget-*/attempts.jsonl")
               for line in journal.read_text("utf-8").splitlines()
               if '"event": "START"' in line)


def _evidence(row: Mapping[str, Any]) -> tuple[Evidence, ...]:
    return tuple(Evidence.model_validate(item) for item in row["contextSnapshots"][-1]["evidence"])


def code_signals(v2: Mapping[str, Mapping[str, Any]], hybrid: Mapping[str, Mapping[str, Any]],
                 ) -> dict[str, dict[str, bool]]:
    """What the Hybrid attempt shows without any call, on every grounded case."""
    grounded = [c for c, r in v2.items() if r.get("expectedRoute") in (HYBRID, HIERARCHICAL)]
    signals: dict[str, dict[str, bool]] = {"calculation": {}, "newNumber": {}, "v7": {}}
    for case_id in grounded:
        row = hybrid[case_id]
        answer = _answer(row)
        signals["v7"][case_id] = routed(v2[case_id]) == HIERARCHICAL
        signals["calculation"][case_id] = bool(answer and writes_calculation(answer))
        signals["newNumber"][case_id] = bool(answer and derives_number(
            str(row["question"]), answer, _evidence(row)))
    return signals


def evaluate(hierarchical: Mapping[str, bool], v2: Mapping[str, Mapping[str, Any]],
             dev_ids: set[str]) -> dict[str, Any]:
    """Branch accuracy on the decided cases; dev and held-out apart."""
    ids = list(hierarchical)
    hits = {c: hierarchical[c] == (v2[c]["expectedRoute"] == HIERARCHICAL) for c in ids}
    dev = [c for c in ids if c in dev_ids]
    held = [c for c in ids if c not in dev_ids]

    def rate(group: Sequence[str]) -> dict[str, Any]:
        good = sum(hits[c] for c in group)
        return {"correct": good, "cases": len(group),
                "rate": round(good / len(group), 4) if group else None}

    return {"all": rate(ids), "dev": rate(dev), "heldout": rate(held),
            "wrongMoves": sorted(c for c in ids
                                 if hierarchical[c] and v2[c]["expectedRoute"] == HYBRID),
            "missed": sorted(c for c in ids
                             if not hierarchical[c] and v2[c]["expectedRoute"] == HIERARCHICAL)}


def step1(signals: Mapping[str, Mapping[str, bool]]) -> dict[str, bool]:
    return {c: signals["v7"][c] or signals["calculation"][c] or signals["newNumber"][c]
            for c in signals["v7"]}


def with_dependency(signals: Mapping[str, Mapping[str, bool]],
                    decisions: Mapping[str, Mapping[str, Any]]) -> dict[str, bool]:
    """An unanswered question stays on Hybrid, as in the pilot."""
    return {c: value or decisions.get(c, {}).get("relation") == ArticleRelation.DEPENDENT
            for c, value in step1(signals).items()}


def adjudicated(signals: Mapping[str, Mapping[str, bool]],
                decisions: Mapping[str, Mapping[str, Any]],
                *, with_v7: bool) -> dict[str, bool]:
    """Declared flow: Hierarchical on an R type, DEPENDENT, a calculation or a new number. A case
    without a valid decision keeps V7's branch."""
    verdicts: dict[str, bool] = {}
    for case_id, decision in decisions.items():
        v7 = signals["v7"][case_id]
        kind = decision.get("reasoningType")
        if kind is None:
            verdicts[case_id] = v7
            continue
        verdicts[case_id] = (str(kind).startswith("R")
                             or decision.get("relation") == ArticleRelation.DEPENDENT
                             or signals["calculation"][case_id] or signals["newNumber"][case_id]
                             or (with_v7 and v7))
    return verdicts


def choose(signals: Mapping[str, Mapping[str, bool]],
           dev_rows: Mapping[str, Mapping[str, Mapping[str, Any]]],
           v2: Mapping[str, Mapping[str, Any]], dev_ids: set[str]) -> dict[str, Any]:
    """The declared choice on dev: best accuracy, then fewest wrong moves, then the cheaper arm
    and the check alone. The order of ``ARMS`` and of the policies encodes that preference."""
    best: dict[str, Any] | None = None
    table = []
    for arm in ARMS:
        for with_v7 in (False, True):
            view = evaluate(adjudicated(signals, dev_rows[arm], with_v7=with_v7), v2, dev_ids)
            entry = {"arm": arm, "withV7": with_v7, "correct": view["dev"]["correct"],
                     "cases": view["dev"]["cases"], "wrongMoves": len(view["wrongMoves"])}
            table.append(entry)
            if best is None or (entry["correct"], -entry["wrongMoves"]) > (
                    best["correct"], -best["wrongMoves"]):
                best = entry
    assert best is not None
    return {"chosen": best, "candidates": table}


def _check_freeze(directory: Path, prompt: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    freeze = directory / "freeze.json"
    if not freeze.exists():
        freeze.write_text(json.dumps({"promptSha256": prompt, "target": TARGET}, indent=1) + "\n",
                          "utf-8")
    elif json.loads(freeze.read_text("utf-8"))["promptSha256"] != prompt:
        raise SystemExit("The prompt changed since freeze.json: this step has one prompt")


def check_heldout(output: Path, arm: str, chosen_arm: str, side: str) -> None:
    if side != "heldout":
        return
    if arm != chosen_arm:
        raise SystemExit(f"Held-out runs once, on the arm chosen on dev: {chosen_arm}")


async def _ask_each(budget: DiagnosticBudget, directory: Path, name: str, cap: int,
                    ids: Sequence[str],
                    ask: Callable[[str], Awaitable[dict[str, Any] | None]]) -> None:
    for index, case_id in enumerate(ids, 1):
        before = budget.calls
        budget.begin(case_id, name)
        decision: dict[str, Any] | None = None
        error: str | None = None
        try:
            decision = await ask(case_id)
        except ProviderRequestError as exc:
            error = type(exc).__name__  # recorded; a case is never retried
        finally:
            budget.end()
        append_receipt(directory / "rows.jsonl", {
            "caseId": case_id, **(decision or {"relation": None, "reasoningType": None,
                                               "reason": None}),
            "error": error, "qwenCalls": budget.calls - before})
        label = (decision or {}).get("relation") or error or "INVALID"
        print(f"{name} {index}/{len(ids)} {case_id} {label} qwen={budget.calls}/{cap}", flush=True)
        if budget.stop_reason:
            raise DiagnosticStop(budget.stop_reason)


def run_step(root: Path, environment: Mapping[str, str], arm: str, side: str,
             *, qwen_cap: int) -> dict[str, Any]:
    v2, hybrid, dev_ids = _inputs(root)
    output = root / OUTPUT
    grounded = [c for c, r in v2.items() if r.get("expectedRoute") in (HYBRID, HIERARCHICAL)]
    if arm == DEPENDENCY_ARM:
        prompt, ids, deep = DEPENDENCY_PROMPT_SHA256, candidates(v2, hybrid), True
    else:
        if arm not in ARMS:
            raise SystemExit(f"Unknown arm {arm}")
        prompt, deep = ADJUDICATION_PROMPT_SHA256, arm.endswith("deep")
        wanted = [c for c in grounded if (c in dev_ids) == (side == "dev")]
        ids = wanted
        if side == "heldout":
            signals = code_signals(v2, hybrid)
            dev_rows = {name: {c: d for c, d in rows_of(output / name).items() if c in dev_ids}
                        for name in ARMS}
            if any(len(rows) != len(dev_ids & set(grounded)) for rows in dev_rows.values()):
                raise SystemExit("Both arms must finish dev before held-out")
            chosen_arm = choose(signals, dev_rows, v2, dev_ids)["chosen"]["arm"]
            check_heldout(output, arm, chosen_arm, side)
    directory = output / arm
    _check_freeze(directory, prompt)
    done = rows_of(directory)
    todo = [c for c in ids if c not in done]
    before = spent(output)
    if before + len(todo) > qwen_cap:
        raise SystemExit(f"{before + len(todo)} calls needed, cap {qwen_cap}: nothing was sent")
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=before)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    env = {**environment, **RETRIEVALS[RETRIEVAL][1], **RESEARCH_PROFILE_V7_ENVIRONMENT}
    stop: str | None = None
    with ExitStack() as resources:
        providers = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)
        client = AsyncChatAdapter(providers.deep if deep else providers.decision)
        judge, adjudicator = ArticleDependencyJudge(client), AnswerRouteAdjudicator(client)

        async def ask(case_id: str) -> dict[str, Any] | None:
            row = hybrid[case_id]
            answer, evidence = _answer(row), _evidence(row)
            if arm == DEPENDENCY_ARM:
                assert answer is not None
                found = await judge.decide(str(row["question"]), answer.answer,
                                           cited_articles(answer, evidence))
                if found is None:
                    return None
                return {"relation": found.relation.value, "reason": found.reason}
            made = await adjudicator.decide(str(row["question"]), answer, evidence)
            if made is None:
                return None
            return {"relation": made.relation.value, "reason": made.reason,
                    "reasoningType": made.reasoning_type.value}

        try:
            asyncio.run(_ask_each(budget, directory, arm, qwen_cap, todo, ask))
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    receipt = {"arm": arm, "side": side, "written": len(rows_of(directory)), "stopReason": stop,
               "qwenCallsTotal": budget.calls, "qwenCap": qwen_cap, "promptSha256": prompt}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def report(root: Path) -> dict[str, Any]:
    v2, hybrid, dev_ids = _inputs(root)
    output = root / OUTPUT
    signals = code_signals(v2, hybrid)
    summary: dict[str, Any] = {
        "target": TARGET, "qwenCallsTotal": spent(output),
        "v7": evaluate(signals["v7"], v2, dev_ids),
        "step1NewNumber": evaluate(step1(signals), v2, dev_ids),
    }
    dependency = rows_of(output / DEPENDENCY_ARM)
    if dependency:
        step2 = evaluate(with_dependency(signals, dependency), v2, dev_ids)
        summary["step2DependencyDeep"] = {**step2, "passed": step2["all"]["correct"] >= TARGET}
    arms = {name: rows_of(output / name) for name in ARMS}
    grounded_dev = {c for c, r in v2.items() if c in dev_ids
                    and r.get("expectedRoute") in (HYBRID, HIERARCHICAL)}
    if all(grounded_dev <= set(rows) for rows in arms.values()):
        dev_rows = {name: {c: rows[c] for c in grounded_dev} for name, rows in arms.items()}
        picked = choose(signals, dev_rows, v2, dev_ids)
        summary["step3Dev"] = picked
        chosen = picked["chosen"]
        rows = arms[chosen["arm"]]
        view = evaluate(adjudicated(signals, rows, with_v7=chosen["withV7"]), v2, dev_ids)
        complete = view["all"]["cases"] == len(signals["v7"])
        summary["step3"] = {**view, "complete": complete,
                            "passed": complete and view["all"]["correct"] >= TARGET,
                            "errors": sorted(c for c, d in rows.items() if d.get("error")),
                            "invalid": sorted(c for c, d in rows.items()
                                              if not d.get("relation") and not d.get("error"))}
    target = output / "report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_route_90")
    parser.add_argument("mode", choices=("run", "report"))
    parser.add_argument("--arm", choices=(DEPENDENCY_ARM, *ARMS))
    parser.add_argument("--side", choices=("dev", "heldout"), default="dev")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "report":
        print(json.dumps(report(root), ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("A run calls Qwen: it requires --arm and --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    preflight({**environment, **RETRIEVALS[RETRIEVAL][1], **RESEARCH_PROFILE_V7_ENVIRONMENT})
    print(json.dumps(run_step(root, environment, args.arm, args.side, qwen_cap=QWEN_CAP)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
