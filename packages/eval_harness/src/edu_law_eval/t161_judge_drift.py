"""T161D: judge drift check before any T161 answer comparison (ADR-0112 §5).

The pinned judge is the API model name ``deepseek-flash`` with prompt ``7025b82b…``; DeepSeek can
ship a new model under the same name. This re-judges a fixed, seeded, stratified sample of saved
answer rows of the best configuration with the current judge and compares the scores with the
stored ones. The judge input is rebuilt with the shared ``make_candidate_judge_input`` boundary;
a row whose rebuilt judge context differs from the stored ``judgeContextEvidenceIds`` is refused.

Rule fixed before the run: strict agreement ≥ 0.90 → T161 compares against the stored baseline
scores; lower → every T161 comparison re-judges the baseline with the current judge first.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.contracts import WorkflowResponseAdapter
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.answer_judge import AnswerJudge, JudgeInput, JudgeStatus
from edu_law_eval.development_quality_check import make_candidate_judge_input
from edu_law_eval.diagnostic_budget import append_receipt
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.offline_branch_eval import DATASET
from edu_law_eval.t140_dev_answer import CountedJudgeProvider, _strict
from edu_law_eval.t159_version_e3 import T151_SUMMARY, baseline_rows

SAMPLE_SIZE, SAMPLE_SEED, JUDGE_CAP, AGREEMENT = 40, 20261022, 60, 0.90
AXES = ("citationScore", "reasoningScore", "conclusionScore")


def _rank(case_id: str) -> str:
    return hashlib.sha256(f"{SAMPLE_SEED}:{case_id}".encode()).hexdigest()


def drift_sample(rows: Mapping[str, Mapping[str, Any]], size: int = SAMPLE_SIZE) -> list[str]:
    """Seeded sample stratified by (case type, stored strict), proportional, largest remainder."""
    scored = {i: r for i, r in rows.items()
              if (r.get("judgeScore") or {}).get("status") == JudgeStatus.SCORED.value}
    strata: dict[tuple[str, int], list[str]] = {}
    for case_id, row in scored.items():
        strata.setdefault((str(row["caseType"]), _strict(row)), []).append(case_id)
    total = len(scored)
    quota = {k: size * len(v) / total for k, v in strata.items()}
    counts = {k: int(q) for k, q in quota.items()}
    for key in sorted(quota, key=lambda k: (counts[k] - quota[k], k))[:size - sum(counts.values())]:
        counts[key] += 1
    return sorted(i for k, ids in strata.items() for i in sorted(ids, key=_rank)[:counts[k]])


def judge_input(case: Mapping[str, Any], row: Mapping[str, Any]) -> JudgeInput:
    response = WorkflowResponseAdapter.validate_python(row["workflowResponse"])
    evidence = tuple(Evidence.model_validate(item) for item in row.get("finalContext") or ())
    item = make_candidate_judge_input(case=case, response=response, evidence=evidence)
    stored = list(row.get("judgeContextEvidenceIds") or [])
    if [e.evidence_id for e in item.retrieved_evidence] != stored:
        raise ValueError(f"Rebuilt judge context differs from the stored one: {case['caseId']}")
    return item


def agreement(pairs: Sequence[tuple[Mapping[str, Any], Mapping[str, Any]]]) -> dict[str, Any]:
    """Agreement of (stored, new) judge scores; EVALUATION_FAILED on either side is reported."""
    usable = [(a, b) for a, b in pairs if a.get("status") == b.get("status") == "SCORED"]

    def strict(score: Mapping[str, Any]) -> int:
        return int(all(score.get(axis) == 1 for axis in AXES))

    def mean(values: Sequence[int]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    result: dict[str, Any] = {
        "cases": len(pairs), "scoredBoth": len(usable),
        "failed": len(pairs) - len(usable),
        "strictAgreement": mean([int(strict(a) == strict(b)) for a, b in usable]),
        "strictStoredMean": mean([strict(a) for a, _ in usable]),
        "strictNewMean": mean([strict(b) for _, b in usable]),
    }
    for axis in AXES:
        result[f"{axis}Agreement"] = (round(sum(a.get(axis) == b.get(axis) for a, b in usable)
                                            / len(usable), 4) if usable else None)
    value = result["strictAgreement"]
    result["decision"] = ("USE_STORED_BASELINE" if value is not None and value >= AGREEMENT
                          else "REJUDGE_BASELINE")
    return result


def run(root: Path, output: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    settings = make_deepseek_judge_settings(environment)
    manifest = judge_config_manifest(settings).model_dump(mode="json", by_alias=True)
    stored_manifest = json.loads((root / T151_SUMMARY).read_text("utf-8"))["judge"]
    if manifest != stored_manifest:
        raise ValueError("Judge configuration (model name/prompt/params) differs from the baseline")
    cases = {c["caseId"]: c for c in json.loads((root / DATASET).read_text("utf-8"))}
    rows = baseline_rows(root)
    sample = drift_sample(rows)
    inputs = {case_id: judge_input(cases[case_id], rows[case_id]) for case_id in sample}
    output.mkdir(parents=True, exist_ok=False)
    provider = CountedJudgeProvider(DeepSeekOpenAIChatClient(settings), cap=JUDGE_CAP)
    judge = AnswerJudge(provider, bookrag_sources(root), max_attempts=2)
    pairs = []
    for case_id in sample:
        new = judge.evaluate(inputs[case_id]).model_dump(mode="json", by_alias=True)
        old = dict(rows[case_id]["judgeScore"])
        pairs.append((old, new))
        append_receipt(output / "rejudged.jsonl", {"caseId": case_id, "stored": old, "new": new})
        fresh = int(all(new.get(axis) == 1 for axis in AXES))
        print(f"{case_id} stored={_strict(rows[case_id])} new={fresh} calls={provider.calls}",
              flush=True)
    report = {"schema": "t161-judge-drift/1.0", "judge": manifest, "sampleSeed": SAMPLE_SEED,
              "sample": sample, "strata": dict(Counter(f"{rows[i]['caseType']}:{_strict(rows[i])}"
                                                       for i in sample)),
              "judgeCalls": provider.calls, "threshold": AGREEMENT, **agreement(pairs)}
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if not args.confirm_live_api:
        raise SystemExit("T161D calls the judge API; pass --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    report = run(root, args.output_dir.resolve(), dict(os.environ))
    print(json.dumps({k: report[k] for k in ("strictAgreement", "decision", "judgeCalls")}))


if __name__ == "__main__":
    main()
