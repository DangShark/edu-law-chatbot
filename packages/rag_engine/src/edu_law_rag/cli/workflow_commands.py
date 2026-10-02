from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from edu_law_rag.providers.chat import (
    ProviderRequestError,
    ProviderResponseError,
    ProviderSettingsError,
)
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.workflow import (
    AsyncChatAdapter,
    smoke_workflow_provider,
)
from edu_law_rag.workflow.route_pilot import run_route_pilot


def register_workflow_commands(subcommands: Any) -> None:
    smoke = subcommands.add_parser(
        "workflow-provider-smoke", help="One opt-in remote Qwen workflow request"
    )
    smoke.add_argument("--repository-root", type=Path, default=Path.cwd())
    smoke.add_argument("--env-file", type=Path, default=Path(".env"))
    smoke.add_argument("--confirm-live-api", action="store_true")
    route_report = subcommands.add_parser(
        "workflow-route-dev-report", help="Opt-in 18-call remote Qwen route report"
    )
    route_report.add_argument("--repository-root", type=Path, default=Path.cwd())
    route_report.add_argument("--env-file", type=Path, default=Path(".env"))
    route_report.add_argument("--confirm-18-live-calls", action="store_true")
    route_report.add_argument("--output", type=Path, required=True)


def dispatch_workflow_command(
    args: argparse.Namespace, repository_root: Path, _config_path: Path
) -> int | None:
    if args.command not in ("workflow-provider-smoke", "workflow-route-dev-report"):
        return None
    is_report = args.command == "workflow-route-dev-report"
    if is_report and not args.confirm_18_live_calls:
        print("Route development report requires --confirm-18-live-calls.", file=sys.stderr)
        return 2
    if not is_report and not args.confirm_live_api:
        print("Qwen workflow smoke requires --confirm-live-api.", file=sys.stderr)
        return 2
    report_path = None
    if is_report:
        report_path = (repository_root / args.output).resolve()
        allowed = (repository_root / "tmp", repository_root / "data/reports")
        if (
            not any(report_path.is_relative_to(directory.resolve()) for directory in allowed)
            or report_path.suffix != ".json"
            or report_path.exists()
        ):
            print("Report must be a new JSON file under tmp/ or data/reports/.", file=sys.stderr)
            return 2
    env_path = args.env_file if args.env_file.is_absolute() else repository_root / args.env_file
    load_dotenv(dotenv_path=env_path.resolve(), override=False)
    try:
        clients = build_query_providers(os.environ)
    except ProviderSettingsError as exc:
        print(f"Invalid workflow provider configuration: {exc}", file=sys.stderr)
        return 2
    try:
        with clients:
            if not clients.decision.probe():
                raise ProviderRequestError("Remote model/revision is not ready")
            provider = AsyncChatAdapter(clients.decision)
            if is_report:
                dataset_path = repository_root / "data/benchmarks/development-v1.jsonl"
                manifest_path = repository_root / "data/benchmarks/development-v1.manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                report = asyncio.run(run_route_pilot(dataset_path.read_bytes(), manifest, provider))
            else:
                passed = asyncio.run(smoke_workflow_provider(provider))
    except (OSError, ValueError, ProviderRequestError, ProviderResponseError) as exc:
        operation = "Route development report" if is_report else "Qwen workflow smoke"
        print(f"{operation} failed: {exc}", file=sys.stderr)
        return 1
    if is_report:
        assert report_path is not None
        report_path.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation also protects against a file appearing during inference.
        with report_path.open("x", encoding="utf-8") as destination:
            destination.write(report.model_dump_json(by_alias=True, indent=2) + "\n")
        print(
            f"Route development report written: {report.case_count} cases, "
            f"{report.correct_count} correct."
        )
        return 0
    if not passed:
        print("Workflow provider smoke failed schema check.", file=sys.stderr)
        return 1
    print("Workflow provider smoke passed.")
    return 0


__all__ = ["dispatch_workflow_command", "register_workflow_commands"]
