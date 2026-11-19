"""Score every run directory against the locked bank and write the evidence files."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_eval.answer_judge import JudgeInstructionProfile, judge_prompt_sha256
from edu_law_eval.capability.answer_scoring import (
    A0_CLOSED_LIST_MEANING_SHA256,
    T9_MEANING_SHA256,
    CaseScorer,
)
from edu_law_eval.capability.dataset import Benchmark
from edu_law_eval.capability.judge_journal import JudgeCapReached
from edu_law_eval.capability.report import build_report, render_markdown
from edu_law_eval.capability.run_contract import SystemRun

PACKAGE_DIR = Path(__file__).parent
ANSWER_JUDGE_PROFILE = JudgeInstructionProfile.REQUIRED_CLAIMS_V1


def scorer_sha256() -> str:
    """Hash of this package's source, recorded with every score."""
    digest = hashlib.sha256()
    for path in sorted(PACKAGE_DIR.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


@dataclass(frozen=True)
class ScoreResult:
    rows: list[dict[str, Any]]
    report: dict[str, Any]
    cap_reached: bool
    judge_failed: int


def score_runs(benchmark: Benchmark, runs: Sequence[SystemRun], scorer: CaseScorer, *,
               progress: Callable[[str], None] | None = None) -> ScoreResult:
    systems = [run.manifest.system for run in runs]
    if len(systems) != len(set(systems)):
        raise ValueError("one run per system")
    cap_reached = False
    rows: list[dict[str, Any]] = []
    for run in runs:
        records = run.by_case()
        for index, gold in enumerate(benchmark.cases, 1):
            if cap_reached:
                break
            try:
                rows.append(scorer.score(gold, records[gold.case_id], run.manifest.system))
            except JudgeCapReached:
                cap_reached = True
            if progress and index % 25 == 0:
                progress(f"{run.manifest.system.value}: {index}/{len(benchmark.cases)}")
    return ScoreResult(
        rows=rows, report=build_report(rows, benchmark.taxonomy) if not cap_reached else {},
        cap_reached=cap_reached,
        judge_failed=sum(1 for r in rows if r["judgeStatus"] == "EVALUATION_FAILED"),
    )


def write_outputs(output: Path, benchmark: Benchmark, runs: Sequence[SystemRun],
                  result: ScoreResult, *, judge_manifest: Mapping[str, Any],
                  tree_sha256: str, judge_calls: int) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "case-scores.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in result.rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    meta = {
        "schemaVersion": "capability-score-v2",
        "dataset": benchmark.taxonomy.name,
        "datasetSha256": benchmark.sha256,
        **({"caseSubset": {"sha256": benchmark.subset_sha256, "cases": len(benchmark.cases)}}
           if benchmark.subset_sha256 else {}),
        **({"errata": benchmark.errata.model_dump(mode="json")} if benchmark.errata else {}),
        **({"questionCompatibleDatasetSha256": list(benchmark.question_compatible_sha256)}
           if benchmark.question_compatible_sha256 else {}),
        "treeSha256": tree_sha256,
        "scorerSha256": scorer_sha256(),
        "judge": {**judge_manifest,
                  "answerProfile": ANSWER_JUDGE_PROFILE.value,
                  "answerPromptSha256": judge_prompt_sha256(ANSWER_JUDGE_PROFILE),
                  "t9MeaningPromptSha256": T9_MEANING_SHA256,
                  **({"a0ClosedListMeaningPromptSha256": A0_CLOSED_LIST_MEANING_SHA256}
                     if any(c.closed_list_a0 for c in benchmark.cases) else {})},
        "judgeCallsInJournal": judge_calls,
        "capReached": result.cap_reached,
        "judgeFailed": result.judge_failed,
        "complete": not result.cap_reached and not result.judge_failed,
        "runs": [run.manifest.model_dump(by_alias=True, mode="json") for run in runs],
    }
    (output / "report.json").write_text(
        json.dumps({"meta": meta, "report": result.report}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    if result.report:
        (output / "report.md").write_text(render_markdown(result.report, benchmark.taxonomy),
                                          encoding="utf-8")
