"""T150I/T150K development measurement of the Legal Rule Graph answer profiles (ADR-0104).

``answers`` runs the PLAN_SOLVE_V1 baseline (re-judged on the T146 dataset) and the frozen
candidate (RULE_GRAPH_V1 for T150I, RULE_CHECK_V1 for T150K) on the dev grounded cases
that router V4 sent to BookRAG in T145F, with the router/planner responses memoized so
both arms see the same retrieval. ``end2end`` runs
V4 + the candidate on every dev case (behavior cases included). ``gate`` applies Gate A.
Qwen serves every workflow role; the judge is the pinned official DeepSeek client.
Held-out cases are refused by ``development_cases``.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.answer_augmentation import BookRAGAnswerProfile
from edu_law_rag.workflow.routing import RouterProfile

from edu_law_eval.benchmark_paths import GOLD_360_V1, T140_SPLIT_V1
from edu_law_eval.diagnostic_budget import DiagnosticStop, wrap_diagnostic_providers
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t140_dev_answer import summarize as summarize_answers
from edu_law_eval.t145_adaptive_dev import (
    RANKING_ENV,
    CappedAnswerBudget,
    _answer_cases,
    _answer_rows,
    memoize_retrieval_roles,
    preflight,
)

ROUTED = Path("tmp/t145/dev-v1/adaptive_v4.jsonl")
BASELINE = BookRAGAnswerProfile.PLAN_SOLVE_V1
CANDIDATES = (BookRAGAnswerProfile.RULE_GRAPH_V1, BookRAGAnswerProfile.RULE_CHECK_V1)
TARGET_TYPES = ("SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION")
# User-approved envelope (18/10/2026): T150I ≤ 2.000 Qwen / ≤ 490 DeepSeek judge.
ANSWER_QWEN_CAP, ANSWER_JUDGE_CAP = 1400, 340
END2END_QWEN_CAP, END2END_JUDGE_CAP = 600, 150
MIN_GAIN, MAX_EXTRA_VERIFIER_FAIL = 0.03, 2
RULE_GRAPH = Path("packages/rag_engine/src/edu_law_rag/retrieval/rule_graph")
FROZEN_CODE = (
    Path(T140_SPLIT_V1), Path(GOLD_360_V1),
    Path("configs/retrieval/bookrag-ranking-v1.yaml"),
    Path("data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017/manifest.json"), ROUTED,
    *(Path("packages/rag_engine/src/edu_law_rag/workflow") / name for name in (
        "routing.py", "engine.py", "grounded.py", "answer_augmentation.py", "rule_context.py",
        "runtime.py", "verification.py", "rule_check.py")),
    *(RULE_GRAPH / name for name in ("contracts.py", "release.py")),
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_paths(release: Path) -> tuple[Path, ...]:
    return (*FROZEN_CODE, release / "manifest.json")


def freeze(root: Path, output: Path, release: Path,
           candidate: BookRAGAnswerProfile = CANDIDATES[0]) -> dict[str, Any]:
    if candidate not in CANDIDATES:
        raise ValueError(f"Unsupported T150 candidate: {candidate.value}")
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t150-dev-freeze-v1", "release": release.as_posix(),
               "candidate": candidate.value,
               "hashes": {p.as_posix(): _sha(root / p) for p in frozen_paths(release)}}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> tuple[Path, BookRAGAnswerProfile]:
    """The frozen release and candidate; T150I freezes predate ``candidate``."""
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))
    release = Path(frozen["release"])
    drift = [p for p, digest in frozen["hashes"].items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T150 freeze: {drift}")
    return release, BookRAGAnswerProfile(frozen.get("candidate", CANDIDATES[0].value))


def verifier_fail(row: Mapping[str, Any]) -> bool:
    final = ((row.get("verificationAudit") or {}).get("finalResult") or {})
    return final.get("status") == "FAIL"


def gate_a(baseline: Sequence[Mapping[str, Any]],
           candidate: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """ADR-0104 Gate A on paired grounded rows (same cases, same retrieval)."""
    base = {r["caseId"]: r for r in baseline}
    cand = {r["caseId"]: r for r in candidate}
    shared = sorted(set(base) & set(cand))

    def strict(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> float:
        return sum(_strict(rows[i]) for i in ids) / len(ids) if ids else 0.0

    target = [i for i in shared if base[i]["caseType"] in TARGET_TYPES]
    direct = [i for i in shared if base[i]["caseType"] == "DIRECT"]
    wins = sum(_strict(cand[i]) > _strict(base[i]) for i in target)
    losses = sum(_strict(cand[i]) < _strict(base[i]) for i in target)
    fails = {"baseline": sum(verifier_fail(base[i]) for i in shared),
             "candidate": sum(verifier_fail(cand[i]) for i in shared)}
    checks = {
        "targetGain": strict(cand, target) >= strict(base, target) + MIN_GAIN,
        # Implied by targetGain on paired binary outcomes; kept because ADR-0104 lists it.
        "winsExceedLosses": wins > losses,
        "directNotLower": strict(cand, direct) >= strict(base, direct),
        "verifierFail": fails["candidate"] <= fails["baseline"] + MAX_EXTRA_VERIFIER_FAIL,
    }
    return {"shared": len(shared), "targetCases": len(target), "directCases": len(direct),
            "strictTarget": {"baseline": strict(base, target), "candidate": strict(cand, target)},
            "strictDirect": {"baseline": strict(base, direct), "candidate": strict(cand, direct)},
            "strictAll": {"baseline": strict(base, shared), "candidate": strict(cand, shared)},
            "winsLosses": [wins, losses], "verifierFail": fails, "checks": checks,
            "pass": all(checks.values())}


def run(root: Path, output: Path, environment: Mapping[str, str], *, end2end: bool,
        ) -> dict[str, Any]:
    release, candidate = check_freeze(root, output)
    env = {**environment, **RANKING_ENV, "ADAPTIVE_RULE_GRAPH_BUNDLE": release.as_posix()}
    if end2end:
        plan = [(f"ADAPTIVE_V4_{candidate.value}", candidate, False)]
        cases = _answer_cases(root, None, behavior=True)
        qwen_cap, judge_cap, stage = END2END_QWEN_CAP, END2END_JUDGE_CAP, "end2end"
    else:
        plan = [(f"BOOKRAG_{arm.value}", arm, True) for arm in (BASELINE, candidate)]
        cases = _answer_cases(root, root / ROUTED, behavior=False)
        qwen_cap, judge_cap, stage = ANSWER_QWEN_CAP, ANSWER_JUDGE_CAP, "answers"
    (output / stage).mkdir(parents=True, exist_ok=False)
    budget = CappedAnswerBudget(output / f"{stage}-budget", qwen_cap)
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = CountedJudgeProvider(DeepSeekOpenAIChatClient(judge_settings), cap=judge_cap)
    rows: dict[str, list[dict[str, Any]]] = {}
    stop = None
    with ExitStack() as resources:
        providers = memoize_retrieval_roles(wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env)), budget))
        try:
            for label, arm, force in plan:
                rows[label] = asyncio.run(_answer_rows(
                    root, output / stage, env, providers, judge_provider, budget, label, cases,
                    router=RouterProfile.V4, arm=arm, force_bookrag=force))
        except (DiagnosticStop, ValueError, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
    grounded = sum(c["caseType"] in GROUNDED_TYPES for c in cases)
    summary: dict[str, Any] = {
        "schemaVersion": f"t150-{stage}-v1", "side": "DEV_ONLY", "release": release.as_posix(),
        "candidate": candidate.value,
        "judge": judge_config_manifest(judge_settings).model_dump(mode="json", by_alias=True),
        "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls, "stopReason": stop,
        "cases": len(cases), "groundedCases": grounded,
        "summary": {label: summarize_answers(r, grounded) for label, r in rows.items()},
    }
    if not end2end and len(rows) == 2:
        summary["gateA"] = gate_a(*(rows[f"BOOKRAG_{a.value}"] for a in (BASELINE, candidate)))
    (output / f"{stage}-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "answers", "end2end"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--release", type=Path)
    parser.add_argument("--candidate", choices=[c.value for c in CANDIDATES],
                        default=CANDIDATES[0].value, help="freeze only")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        if args.release is None:
            raise SystemExit("freeze needs --release data/indexes/legal-rule-graph-v1-…")
        frozen = freeze(root, output, args.release, BookRAGAnswerProfile(args.candidate))
        print(json.dumps(frozen, indent=1)[:600])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not args.confirm_live_api:
        raise SystemExit("Live T150 runs require --confirm-live-api (user-approved envelope)")
    preflight(environment)
    report = run(root, output, environment, end2end=args.mode == "end2end")
    print(json.dumps({k: report[k] for k in ("qwenCalls", "judgeCalls", "stopReason")}))
    print(json.dumps(report.get("gateA", report["summary"]), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
