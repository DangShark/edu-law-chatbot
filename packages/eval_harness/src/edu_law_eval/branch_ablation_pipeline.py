"""Thin CLI for approved branch freezes, bounded batches and saved reports."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from edu_law_eval.baseline_comparison import validate_common_profile
from edu_law_eval.branch_ablation_protocol import freeze_branch_protocol, validate_branch_protocol
from edu_law_eval.branch_ablation_report import write_branch_report, write_branch_review_packets
from edu_law_eval.branch_ablation_runner import judge_branch_answers, run_branch_measurement


async def run_milestone(
    root: Path, *, confirm_live_api: bool, experiment: str | None = None,
) -> dict[str, object]:
    if not confirm_live_api:
        raise ValueError("Explicit branch live opt-in required")
    options: dict[str, Any] = {"experiment": experiment} if experiment else {}
    validate_branch_protocol(root, **options)
    # Only clients consume private configuration; never print/persist credentials.
    load_dotenv(root / ".env", override=False)
    environment = dict(os.environ)
    validate_common_profile(environment)
    smoke = await run_branch_measurement(
        root, environment, batch="SMOKE", confirm_live_api=True, **options)
    if smoke["gate"] == "PASS_DIAGNOSTIC_ONLY":
        development = await run_branch_measurement(
            root, environment, batch="DEVELOPMENT", confirm_live_api=True, **options)
        if development["gate"] == "PASS_DIAGNOSTIC_ONLY":
            judge_branch_answers(root, environment, confirm_live_api=True, **options)
    return write_branch_report(root, **options)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "validate", "run", "report", "audit-packets"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--confirm-live-api", action="store_true")
    parser.add_argument("--experiment", choices=("T121A", "T132C"), default="T121A")
    args = parser.parse_args()
    root = args.root.resolve()
    options: dict[str, Any] = {"experiment": "T132C"} if args.experiment == "T132C" else {}
    if args.action == "audit-packets":
        print(json.dumps(write_branch_review_packets(root, experiment=args.experiment)))
    elif args.action == "run":
        summary = asyncio.run(run_milestone(
            root, confirm_live_api=args.confirm_live_api, **options))
        print(json.dumps({"measurementStatus": summary["measurementStatus"]}))
    elif args.action == "report":
        report = write_branch_report(root, **options)
        print(json.dumps({"measurementStatus": report["measurementStatus"]}))
    else:
        freeze = freeze_branch_protocol(root, **options) if args.action == "freeze" else (
            validate_branch_protocol(root, **options))
        print(json.dumps({"status": "PASS_OFFLINE", "inputCount": len(freeze["inputHashes"]),
                          "smokePairs": freeze["smokePairs"]}))


if __name__ == "__main__":
    main()
