"""Authorized v6 milestone entry point; preflight, bounded batches, saved summaries."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from time import time
from typing import Any

from dotenv import load_dotenv
from edu_law_rag.providers.chat import DeepSeekChatSettings, DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.baseline_comparison import _write_new, validate_common_profile
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.v6_development import (
    RESERVATION_FILE,
    freeze_v6_development,
    run_v6_development,
    validate_v6_development,
)
from edu_law_eval.v6_fixed import run_v6_fixed
from edu_law_eval.v6_judgment import judge_saved_inputs
from edu_law_eval.v6_receipt import PROTOCOL_DIR
from edu_law_eval.v6_report import summarize_development

DEVELOPMENT = "tmp/t117/v6-development-20261014"
FIXED = "tmp/t117/v6-fixed12-20261014"


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def validate_saved_stages(root: Path, directory: Path) -> None:
    """Rebuild blinded inputs from saved outcomes before opening the judge client."""
    cases = json.loads((root / PROTOCOL_DIR / "sample/sample.json").read_text(encoding="utf8"))
    by_id = {case["caseId"]: case for case in cases}
    expected: list[dict[str, Any]] = []
    for row in _lines(directory / "cases.jsonl"):
        case = by_id[row["caseId"]]
        if row["status"] == "COMPLETE" and case["caseType"] in (
            "DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"):
            expected.extend({"caseId": row["caseId"], "method": row["method"],
                "stage": item.stage.value, "input": item.model_dump(mode="json", by_alias=True)}
                for item in prepare_common_judge_inputs(row, case))
    if expected != _lines(directory / "judge-inputs.jsonl"):
        raise ValueError("Saved judge input/source/stage binding differs")


async def run_milestone(root: Path, *, confirm_live_api: bool) -> dict[str, Any]:
    if not confirm_live_api:
        raise ValueError("Explicit live opt-in required")
    validate_v6_development(root)
    if (root / RESERVATION_FILE).exists():
        raise ValueError("Development already reserved; disposition required, no automatic resume")
    # Credentials are consumed only by configured clients, never printed or persisted.
    load_dotenv(root / ".env", override=False)
    environment = dict(os.environ)
    validate_common_profile(environment)
    judge_settings = DeepSeekChatSettings.from_mapping(environment, max_tokens=2048,
                                                      timeout_seconds=240, thinking="disabled")
    generation = await run_v6_development(repository_root=root, output_dir=root / DEVELOPMENT,
        environment=environment, confirm_live_api=True)
    source = root / DEVELOPMENT / "judge-inputs.jsonl"
    reservation = json.loads((root / RESERVATION_FILE).read_text(encoding="utf8"))
    judge_report: dict[str, Any] = {"status": "SKIPPED_BY_STOP"}
    if generation.get("stopReason") is None and source.is_file():
        validate_v6_development(root)
        validate_saved_stages(root, root / DEVELOPMENT)
        with DeepSeekOpenAIChatClient(judge_settings) as provider:
            judge_report = judge_saved_inputs(source=source, output=root / DEVELOPMENT / "judge",
                reservation=root / PROTOCOL_DIR / "v6-development-judge-reservation.json",
                provider=provider, sources=bookrag_sources(root), batch="DEVELOPMENT",
                deadline_epoch=reservation["startedEpoch"] + 28800, confirm_live_api=True)
    cases = json.loads((root / PROTOCOL_DIR / "sample/sample.json").read_text(encoding="utf8"))
    results = root / DEVELOPMENT / "judge/results.jsonl"
    summary = summarize_development(cases, _lines(root / DEVELOPMENT / "cases.jsonl"),
                                    _lines(results) if results.exists() else [])
    _write_new(root / DEVELOPMENT / "summary.json", summary)
    fixed_report: dict[str, Any] = {"status": "SKIPPED_BY_STOP"}
    if generation.get("stopReason") is None and judge_report.get("stopReason") is None:
        validate_v6_development(root)
        with build_query_providers(environment) as providers:
            fixed_report = await run_v6_fixed(root, root / FIXED, providers, confirm_live_api=True)
        if fixed_report.get("stopReason") is None:
            fixed_manifest = json.loads((root / FIXED / "manifest.json").read_text(encoding="utf8"))
            with DeepSeekOpenAIChatClient(judge_settings) as provider:
                fixed_report["judge"] = judge_saved_inputs(
                    source=root / FIXED / "judge-inputs.jsonl", output=root / FIXED / "judge",
                    reservation=root / PROTOCOL_DIR / "v6-fixed-judge-reservation.json",
                    provider=provider, sources=bookrag_sources(root), batch="FIXED_EVIDENCE",
                    deadline_epoch=fixed_manifest["deadlineEpoch"], confirm_live_api=True)
    report = {"generation": generation, "judge": judge_report, "fixed": fixed_report,
              "finishedEpoch": time(), "qualityAcceptance": "NOT_ESTABLISHED",
              "sourceAdjudication": "PENDING_AGENT_REVIEW"}
    _write_new(root / DEVELOPMENT / "milestone.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "validate", "run"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == "run":
        report = asyncio.run(run_milestone(root, confirm_live_api=args.confirm_live_api))
        print(json.dumps({"generationStatus": report["generation"]["status"],
                          "judgeStatus": report["judge"]["status"]}))
    else:
        overlay = (freeze_v6_development(root) if args.action == "freeze"
                   else validate_v6_development(root))
        print(json.dumps({"status": "PASS_OFFLINE", "inputCount": len(overlay["inputHashes"])}))


if __name__ == "__main__":
    main()
