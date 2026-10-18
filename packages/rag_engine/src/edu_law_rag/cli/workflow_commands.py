from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from edu_law_rag.providers.chat import (
    ProviderRequestError,
    ProviderResponseError,
    ProviderSettingsError,
)
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.workflow import (
    AsyncChatAdapter,
    smoke_workflow_provider,
)
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import SourceResolver
from edu_law_rag.workflow.provider_smoke import run_role_schema_smoke
from edu_law_rag.workflow.route_pilot import run_route_pilot


def register_workflow_commands(subcommands: Any) -> None:
    roles = subcommands.add_parser(
        "workflow-role-smoke", help="Opt-in real role schemas; at most 10 inference calls",
    )
    roles.add_argument("--repository-root", type=Path, default=Path.cwd())
    roles.add_argument("--env-file", type=Path, default=Path(".env"))
    roles.add_argument("--output", type=Path, required=True)
    roles.add_argument("--confirm-max-10-live-calls", action="store_true")
    smoke = subcommands.add_parser(
        "workflow-provider-smoke",
        help="One opt-in configured Qwen JSON request (not full workflow)",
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
    if args.command == "workflow-role-smoke":
        return _dispatch_role_smoke(args, repository_root)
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
                raise ProviderRequestError("Configured provider model check did not pass")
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


def _dispatch_role_smoke(args: argparse.Namespace, repository_root: Path) -> int:
    if not args.confirm_max_10_live_calls:
        print("Role smoke requires --confirm-max-10-live-calls.", file=sys.stderr)
        return 2
    output = (repository_root / args.output).resolve()
    allowed = (repository_root / "tmp", repository_root / "data/reports")
    if (output.suffix != ".json" or output.exists()
        or not any(output.is_relative_to(path.resolve()) for path in allowed)):
        print("Receipt must be a new JSON file under tmp/ or data/reports/.", file=sys.stderr)
        return 2
    tree = repository_root / "data/processed/clean-tree-v1-1.json"
    try:
        sources = SourceResolver(clean_tree_path=tree, repository_root=repository_root,
                                 aggregate_articles=False)
        source = sources.resolve("node:vnu_qd_3079_2010:attached_regulation:article_42")
        evidence = Evidence(
            node_id=source.node_id, document_id=source.document_id, text=source.excerpt,
            hierarchy_path=source.hierarchy_path, page_start=source.canonical_page_start,
            page_end=source.canonical_page_end, retrieval_methods=(RetrievalMethod.DENSE,), score=1,
        )
        tree_hash = sha256(tree.read_bytes()).hexdigest()
    except (OSError, KeyError, ValueError):
        print("Canonical smoke fixture is unavailable or invalid; no inference sent.",
              file=sys.stderr)
        return 2
    env_path = args.env_file if args.env_file.is_absolute() else repository_root / args.env_file
    load_dotenv(dotenv_path=env_path.resolve(), override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS":
        print("T109 role smoke requires EMPIRIOLABS; no provider fallback.", file=sys.stderr)
        return 2
    report: dict[str, Any] = {
        "status": "ROLE_SCHEMA_SMOKE_FAILED", "stage": "catalog_probe", "attemptCount": 0,
        "legalAccuracyMeasured": False,
    }
    try:
        with build_query_providers(os.environ) as clients:
            report["roleBudgets"] = {
                "decision": clients.decision.settings.max_tokens,
                "planner": clients.planner.settings.max_tokens,
                "generationVerificationRepair": clients.deep.settings.max_tokens,
            }
            report["timeoutSeconds"] = clients.decision.settings.timeout_seconds
            if not clients.decision.probe():
                raise ProviderRequestError("Catalog model check failed")
            result = asyncio.run(run_role_schema_smoke(
                decision=AsyncChatAdapter(clients.decision),
                planner=AsyncChatAdapter(clients.planner),
                generation=AsyncChatAdapter(clients.deep), sources=sources, evidence=(evidence,),
                question="Theo Quy chế đào tạo năm 2010, điểm thi kết thúc môn học "
                "phải chiếm tối thiểu bao nhiêu phần trăm điểm của môn học?",
            ))
            report.update(result)
            report["stage"] = "role_schemas"
    except ProviderSettingsError:
        print("Role smoke configuration is invalid; no inference sent.", file=sys.stderr)
        return 2
    except (ProviderRequestError, ProviderResponseError) as error:
        report["errorCode"] = provider_failure_code(error)
        if isinstance(error, ProviderRequestError):
            report["statusCode"] = error.status_code
    report.update({
        "provider": "EMPIRIOLABS", "cleanTreeSha256": tree_hash,
        "temperature": 0, "thinking": False, "webSearch": False,
        "maxInferenceAttempts": 10,
    })
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as destination:
            destination.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        print("Cannot create a new smoke receipt; existing files were not overwritten.",
              file=sys.stderr)
        return 1
    print(f"Role smoke: {report['status']}; inference attempts={report['attemptCount']}.")
    return 0 if report["status"] == "ROLE_SCHEMA_SMOKE_PASS" else 1


__all__ = ["dispatch_workflow_command", "register_workflow_commands"]
