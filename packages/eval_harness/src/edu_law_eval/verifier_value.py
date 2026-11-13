"""T164-R (user 30/10/2026): what does the Verifier change in the answers people see?

The Verifier (~12 thousand prompt tokens per answer) passed 20 of the 29 wrong Hierarchical
answers. Where it did act, the answer shown is not the first draft: a repaired draft, or an
abstention. Judging the first draft of exactly those cases (same judge, same inputs as the
saved row) tells whether the Verifier turned wrong answers right, right answers wrong, or
blocked correct answers. Cases where it fell back to the first draft change nothing and are not
judged.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import Route, WorkflowTrace
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.grounded import GroundedDraft
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.development_quality_check import make_candidate_judge_input
from edu_law_eval.judge_provider import make_deepseek_judge_settings
from edu_law_eval.t140_dev_answer import _strict
from edu_law_eval.t163_dev_live import LedgerJudge

ANSWERS = Path("tmp/t164/r2-answers")


def outcome(row: Mapping[str, Any]) -> str | None:
    """``REPAIRED`` (a repaired draft is shown), ``BLOCKED`` (abstention after the Verifier),
    or None when the shown answer is the first draft."""
    response, trace = row["workflowResponse"], row["workflowResponse"]["trace"]
    audit = row.get("verificationAudit") or {}
    if response["type"] == "ABSTENTION" and audit.get("initialDraft"):
        return "BLOCKED"
    if (trace.get("repairAttempted") and audit.get("repairedDraft")
            and trace.get("finalVerification") == "PASS" and response["type"] != "ABSTENTION"):
        return "REPAIRED"
    return None


def changed(rows: Sequence[Mapping[str, Any]], only: str | None = None) -> list[Mapping[str, Any]]:
    return [r for r in rows if (o := outcome(r)) is not None and (only is None or o == only)]


def first_draft_input(case: Mapping[str, Any], row: Mapping[str, Any]) -> Any:
    draft = GroundedDraft.model_validate(row["verificationAudit"]["initialDraft"])
    response = AdaptiveWorkflow._answer_response(
        str(row["workflowResponse"].get("requestId") or case["caseId"]),
        Route(row["workflowResponse"]["route"]), draft,
        WorkflowTrace.model_validate(row["workflowResponse"]["trace"]))
    evidence = tuple(Evidence.model_validate(item) for item in row["finalContext"])
    return make_candidate_judge_input(case=case, response=response, evidence=evidence)


def report(pairs: Sequence[tuple[str, int, int]]) -> dict[str, Any]:
    """(outcome, first-draft strict, shown strict) -> how the Verifier moved the answer."""
    tally: Counter[str] = Counter()
    for kind, first, shown in pairs:
        tally[f"{kind}:{'right' if first else 'wrong'}->{'right' if shown else 'wrong'}"] += 1
    gained = sum(1 for _, first, shown in pairs if shown > first)
    lost = sum(1 for _, first, shown in pairs if shown < first)
    return {"cases": len(pairs), "moves": dict(sorted(tally.items())), "gained": gained,
            "lost": lost, "net": gained - lost}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.verifier_value")
    parser.add_argument("--arm", action="append", required=True,
                        help="ARM or ARM:BLOCKED (judge only that outcome)")
    parser.add_argument("--judge-cap", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_live_api:
        raise SystemExit("--confirm-live-api is required (DeepSeek judge calls)")
    root = Path.cwd().resolve()
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    cases = {c["caseId"]: c for c in json.loads(
        (root / "data/benchmarks/edu-law-benchmark-v2.3.json").read_text("utf-8"))}
    judge_provider = LedgerJudge(DeepSeekOpenAIChatClient(
        make_deepseek_judge_settings(dict(os.environ))), args.output.with_suffix(".judge.jsonl"),
        args.judge_cap)
    judge = AnswerJudge(judge_provider, bookrag_sources(root))
    pairs, rows_out = [], []
    for spec in args.arm:
        arm, _, only = spec.partition(":")
        rows = [json.loads(line) for line in
                (root / ANSWERS / arm / "rows.jsonl").read_text("utf-8").splitlines() if line]
        for row in changed(rows, only or None):
            case = cases[row["caseId"]]
            result = judge.evaluate(first_draft_input(case, row))
            first = _strict({"judgeScore": result.model_dump(mode="json", by_alias=True)})
            pairs.append((outcome(row) or "", first, _strict(row)))
            rows_out.append({"arm": arm, "caseId": row["caseId"], "outcome": outcome(row),
                             "firstDraftStrict": first, "shownStrict": _strict(row),
                             "firstDraftJudge": result.model_dump(mode="json", by_alias=True)})
    summary = {"report": report(pairs), "rows": rows_out, "judgeCalls": judge_provider.calls}
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(summary["report"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
