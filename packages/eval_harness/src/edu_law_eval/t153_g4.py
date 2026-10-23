"""T153D G4: Adaptive V4 vs Adaptive V5 + STRUCTURED_V1 on the held-out BookRAG stress cases.

The 30 held-out cases ``pilot-516…560`` were written, reviewed, split and hashed before any
system saw them (ADR-0108); the criteria were fixed in ADR-0107 before this run.
``retrieval`` (G4-R) runs both arms with router/clarification/planner responses memoized, so
V5 (which uses the V4 prompt) replays the V4 decisions. ``answers`` (G4-A) answers only the
cases whose route or top-5 evidence differ between the arms, with thinking on the DEEP role
(the runtime default since ADR-0105); identical inputs count as ties.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.routing import RouterProfile

from edu_law_eval.benchmark_paths import STRESS_V2_MANIFEST
from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import DATASET, METRICS, summarize
from edu_law_eval.retrieval_benchmark import RetrievalBudget
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t140_dev_answer import summarize as summarize_answers
from edu_law_eval.t140_dev_retrieval import collect
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE
from edu_law_eval.t145_adaptive_dev import FROZEN as T145_FROZEN
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    SPLIT,
    CappedAnswerBudget,
    _answer_rows,
    memoize_retrieval_roles,
    preflight,
)
from edu_law_eval.t150_rule_graph_dev import verifier_fail

MANIFEST = Path(STRESS_V2_MANIFEST)
RELEASE = Path("data/indexes/legal-rule-graph-v1-20261018")
BASE, CAND = "ADAPTIVE_V4", "ADAPTIVE_V5_STRUCTURED_V1"
ARMS: tuple[tuple[str, RouterProfile, dict[str, str]], ...] = (
    (BASE, RouterProfile.V4, {}),
    (CAND, RouterProfile.V5, {"ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE": "STRUCTURED_V1",
                              "ADAPTIVE_RULE_GRAPH_BUNDLE": RELEASE.as_posix()}),
)
# User-approved envelope (19/10/2026).
RETRIEVAL_QWEN_CAP, ANSWER_QWEN_CAP, ANSWER_JUDGE_CAP = 150, 400, 100
MIN_GAIN, FCR_TOLERANCE, MAX_EXTRA_VERIFIER_FAIL = 0.05, 0.006, 2
FROZEN = (
    *T145_FROZEN, MANIFEST, RELEASE / "manifest.json",
    *(Path("packages/rag_engine/src/edu_law_rag") / name for name in (
        "retrieval/bookrag/structure.py", "retrieval/rule_graph/release.py",
        "providers/query_factory.py", "providers/empiriolabs.py")),
)


class G4RetrievalBudget(RetrievalBudget):
    def __init__(self, directory: Path) -> None:
        super().__init__(directory)
        self.cap = RETRIEVAL_QWEN_CAP


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def heldout_stress_cases(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """The held-out stress cases (from the main benchmark) and their categories."""
    manifest = json.loads((root / MANIFEST).read_text("utf-8"))
    chosen = {cid: str(e["category"]) for cid, e in manifest["cases"].items()
              if e["split"] == "HELD_OUT"}
    split = json.loads((root / SPLIT).read_text("utf-8"))
    if not set(chosen) <= set(split["heldOutCaseIds"]):
        raise ValueError("Stress held-out cases are not held-out in the main split")
    cases = [c for c in json.loads((root / DATASET).read_text("utf-8")) if c["caseId"] in chosen]
    if len(cases) != len(chosen):
        raise ValueError("Stress held-out cases are missing from the main benchmark")
    return cases, chosen


def freeze(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Held-out G4 runs once: use a new directory under repository tmp")
    heldout_stress_cases(root)
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t153-g4-freeze-v1",
               "hashes": {p.as_posix(): _sha(root / p) for p in FROZEN}}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the G4 freeze: {drift}")


def _flat(record: Mapping[str, Any]) -> dict[str, Any]:
    score = record.get("score") or {}
    return {"caseId": record["caseId"], **{m: float(score.get(m) or 0.0) for m in METRICS}}


def gate_retrieval(records: Sequence[Mapping[str, Any]],
                   categories: Mapping[str, str]) -> dict[str, Any]:
    """ADR-0107 G4-R on the held-out stress cases."""
    by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_method[str(record["method"])].append(_flat(record))
    groups: dict[str, dict[str, dict[str, float]]] = {}
    for method, rows in by_method.items():
        per: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            per["ALL"].append(row)
            per[categories[row["caseId"]]].append(row)
        groups[method] = {g: {"n": float(len(r)), **summarize(r)} for g, r in sorted(per.items())}
    base, cand = groups.get(BASE, {}), groups.get(CAND, {})
    if "ALL" not in base or "ALL" not in cand:
        return {"metrics": groups, "checks": {}, "pass": False}
    checks = {
        "recallGain": cand["ALL"]["recallAt5"] >= base["ALL"]["recallAt5"] + MIN_GAIN,
        "fcrTolerance": (cand["ALL"]["finalContextRecall"]
                         >= base["ALL"]["finalContextRecall"] - FCR_TOLERANCE),
        "noGroupLower": all(cand[g]["recallAt5"] >= base[g]["recallAt5"]
                            for g in base if g != "ALL" and g in cand),
    }
    return {"metrics": groups, "checks": checks, "pass": all(checks.values())}


def differing_cases(records: Sequence[Mapping[str, Any]]) -> list[str]:
    """Held-out cases whose route or top-5 evidence differ between the two arms."""
    seen: dict[str, dict[str, tuple[Any, tuple[str, ...]]]] = defaultdict(dict)
    for record in records:
        seen[str(record["caseId"])][str(record["method"])] = (
            record.get("initialRoute"), tuple(record.get("evidenceIds") or ())[:5])
    return sorted(cid for cid, arms in seen.items()
                  if BASE in arms and CAND in arms and arms[BASE] != arms[CAND])


def gate_answers(base: Sequence[Mapping[str, Any]],
                 cand: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """ADR-0107 G4-A on the differing cases; identical inputs are ties."""
    b = {r["caseId"]: r for r in base}
    c = {r["caseId"]: r for r in cand}
    shared = sorted(set(b) & set(c))
    wins = sum(_strict(c[i]) > _strict(b[i]) for i in shared)
    losses = sum(_strict(c[i]) < _strict(b[i]) for i in shared)
    fails = {"base": sum(verifier_fail(b[i]) for i in shared),
             "candidate": sum(verifier_fail(c[i]) for i in shared)}
    strict = {"base": sum(_strict(b[i]) for i in shared),
              "candidate": sum(_strict(c[i]) for i in shared)}
    checks = {"strictNotLower": strict["candidate"] >= strict["base"],
              "winsAtLeastLosses": wins >= losses,
              "verifierFail": fails["candidate"] <= fails["base"] + MAX_EXTRA_VERIFIER_FAIL}
    return {"shared": len(shared), "strictCount": strict, "winsLosses": [wins, losses],
            "verifierFail": fails, "checks": checks, "pass": all(checks.values())}


def _arm_env(environment: Mapping[str, str], extra: Mapping[str, str]) -> dict[str, str]:
    env = {k: v for k, v in environment.items() if k not in (
        "ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE", "ADAPTIVE_RULE_GRAPH_BUNDLE")}
    return {**env, **RANKING_ENV, **extra}


def run_retrieval(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    cases, categories = heldout_stress_cases(root)
    budget = G4RetrievalBudget(output / "retrieval-budget")
    sink = output / "retrieval.jsonl"
    stop = None
    records: list[dict[str, Any]] = []
    with ExitStack() as resources:
        providers = memoize_retrieval_roles(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(_arm_env(environment, {}))), budget))
        try:
            for name, router, extra in ARMS:
                records += asyncio.run(collect(
                    providers, root, _arm_env(environment, extra), name, cases, budget, sink,
                    options={**T141_PROFILE, "router_profile": router}))
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
            records = [json.loads(x) for x in sink.read_text("utf-8").splitlines()] \
                if sink.exists() else []
    summary = {
        "schemaVersion": "t153-g4-retrieval-v1", "side": "HELD_OUT", "qwenCalls": budget.calls,
        "memoHits": {"decision": getattr(providers.decision, "hits", 0),
                     "planner": getattr(providers.planner, "hits", 0)},
        "stopReason": stop, "cases": len(cases),
        "routes": {m: dict(Counter(str(r["initialRoute"]) for r in records if r["method"] == m))
                   for m, _, _ in ARMS},
        "differingCases": differing_cases(records),
        "gate": gate_retrieval(records, categories),
    }
    (output / "retrieval-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def run_answers(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    check_freeze(root, output)
    retrieval = json.loads((output / "retrieval-summary.json").read_text("utf-8"))
    wanted = set(retrieval["differingCases"])
    cases = [c for c in heldout_stress_cases(root)[0] if c["caseId"] in wanted]
    (output / "answers").mkdir(parents=True, exist_ok=False)
    budget = CappedAnswerBudget(output / "answers-budget", ANSWER_QWEN_CAP)
    judge_settings = make_deepseek_judge_settings(environment)
    judge = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings), cap=ANSWER_JUDGE_CAP)
    rows: dict[str, list[dict[str, Any]]] = {}
    stop = None
    with ExitStack() as resources:
        providers = memoize_retrieval_roles(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(
                _arm_env(environment, {}), development_deep_thinking=True)),
            budget, allow_deep_thinking=True))
        try:
            for name, router, extra in ARMS:
                rows[name] = asyncio.run(_answer_rows(
                    root, output / "answers", _arm_env(environment, extra), providers, judge,
                    budget, name, cases, router=router, arm=BookRAGAnswerProfile.PLAN_SOLVE_V1,
                    force_bookrag=False))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    summary: dict[str, Any] = {
        "schemaVersion": "t153-g4-answers-v1", "side": "HELD_OUT",
        "thinking": {"role": "DEEP", "thinkingBudget": 1024, "temperature": 0},
        "judge": judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True),
        "qwenCalls": budget.calls, "judgeCalls": judge.calls, "stopReason": stop,
        "cases": len(cases),
        "summary": {name: summarize_answers(r, len(cases)) for name, r in rows.items()},
    }
    if len(rows) == 2:
        summary["gate"] = gate_answers(rows[BASE], rows[CAND])
    (output / "answers-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "retrieval", "answers"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-heldout-once", action="store_true")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output), indent=1)[:400])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not (args.confirm_heldout_once and args.confirm_live_api):
        raise SystemExit("G4 needs --confirm-heldout-once and --confirm-live-api")
    preflight(environment)
    report = (run_retrieval if args.mode == "retrieval" else run_answers)(root, output,
                                                                          environment)
    print(json.dumps({k: report.get(k) for k in ("qwenCalls", "judgeCalls", "stopReason")}))
    print(json.dumps(report.get("gate"), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
