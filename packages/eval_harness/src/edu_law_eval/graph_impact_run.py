"""Bounded T129 data-impact pilot; shared workflow/scorer/judge remain owners."""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import os
from contextlib import ExitStack, contextmanager
from pathlib import Path
from time import time
from typing import Any

from dotenv import load_dotenv
from edu_law_rag.providers.chat import DeepSeekChatSettings, DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import build_query_providers
from edu_law_rag.providers.workflow import AsyncChatAdapter
from edu_law_rag.retrieval.bookrag.bundle import read_json
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.runtime import (
    bookrag_sources,
    build_workflow_runtime,
    load_bookrag_config,
)

from edu_law_eval.baseline_comparison import (
    NativeEncoderBridge,
    _digest,
    _write_new,
    validate_common_profile,
)
from edu_law_eval.baseline_inventory import BaselinePaths
from edu_law_eval.branch_ablation_execution import BranchBudget, audit_branch_journal
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_eval.development_quality_check import evidence_requirement_groups
from edu_law_eval.diagnostic_budget import (
    DiagnosticStop,
    append_receipt,
    validate_diagnostic_providers,
    wrap_diagnostic_providers,
)
from edu_law_eval.graph_impact_protocol import (
    CONDITIONS,
    DIRECTORY,
    NEW_BUNDLE,
    OLD_BUNDLE,
    POLICY,
    freeze_graph_impact,
    validate_graph_impact,
)
from edu_law_eval.graph_impact_replay import saved_lines
from edu_law_eval.native_baselines import open_native_retrievers
from edu_law_eval.retrieval_scoring import FinalContextUnit, score_retrieval_case
from edu_law_eval.v6_judgment import judge_saved_inputs
from edu_law_eval.v6_report import summarize_conditions

OUTPUT = Path("tmp/t129/live-20261015")


class ImpactBudget(BranchBudget):
    def __init__(self, directory: Path):
        super().__init__(directory, "DEVELOPMENT")
        self.cap = POLICY["maxCalls"]


def graph_condition(method: str) -> tuple[str, Route | None]:
    if method not in CONDITIONS:
        raise ValueError("Unknown graph condition")
    return (
        ("B2_HYBRID", None)
        if method == "N_HYBRID"
        else ("ADAPTIVE", Route.HIERARCHICAL_RAG if method.startswith("T_") else None)
    )


def audit_impact_journal(journal: Any, records: Any) -> list[str]:
    def mapped(row: Any) -> dict[str, Any]:
        method = row["method"]
        graph_condition(method)
        target = (
            "N_NATIVE_HYBRID"
            if method == "N_HYBRID"
            else "T_HIERARCHY"
            if method.startswith("T_")
            else "A_ADAPTIVE"
        )
        return dict(row) | {"caseId": row["caseId"] + "::" + method, "method": target}

    calls = [mapped(r) if r.get("event") == "START" else r for r in journal]
    return audit_branch_journal(calls, [mapped(r) for r in records], POLICY["maxCalls"])


@contextmanager
def open_suite(root: Path, environment: Any, providers: Any, release: str, baseline: Path) -> Any:
    """Factory glue only; no private workflow mutation or alternate answer pipeline."""
    config = load_bookrag_config(root).model_copy(
        update={"bundle_path": OLD_BUNDLE if release == "OLD" else NEW_BUNDLE}
    )
    with ExitStack() as resources:
        runtime = build_workflow_runtime(
            root, environment, providers=providers, bookrag_config=config
        )
        resources.callback(runtime.close)
        if runtime.dense_encoder is None:
            raise ValueError("Runtime must expose the pinned encoder")
        paths = BaselinePaths.from_root(baseline)
        native = resources.enter_context(
            open_native_retrievers(
                paths,
                embedder=NativeEncoderBridge(runtime.dense_encoder),
                repository_root=root,
                log_path=root / "tmp/t129/native-query-logger-unused.jsonl",
            )
        )
        chunks = saved_lines(paths.dense_index / "chunks.jsonl")
        tree = read_json(root / config.bundle_path / "citation-tree.json")
        bridge = CanonicalChunkBridge(
            chunks=chunks,
            sources=runtime.sources,
            node_ids=[n["nodeId"] for d in tree["documents"] for n in d["nodes"]],
        )
        if bridge.audit()["unmappedChunkIds"]:
            raise ValueError("Native bridge has unmapped chunks")
        yield CommonWorkflowSuite(
            native=native,
            bridge=bridge,
            adaptive=runtime.workflow,
            decision=AsyncChatAdapter(providers.decision),
            fast=AsyncChatAdapter(providers.fast),
            deep=AsyncChatAdapter(providers.deep),
            context_bytes=config.context_bytes,
        )


async def run_pilot(root: Path, environment: Any) -> dict[str, Any]:
    frozen = validate_graph_impact(root)
    validate_common_profile(environment)
    output, reservation = root / OUTPUT, root / DIRECTORY / "generation-reservation.json"
    if output.exists() or reservation.exists():
        raise ValueError("T129 generation reserved; no resume/retry/counter reset")
    with build_query_providers(environment) as clients:
        validate_diagnostic_providers(clients)
        # Local locks/imports/model/index failures must not spend the live reservation.
        for release in frozen["releaseBlocks"]:
            with open_suite(
                root, environment, clients, release, Path(frozen["baselineRoot"])
            ) as checked:
                if checked.presentation.context_bytes != 36000:
                    raise ValueError("Common context budget differs")
            del checked
            gc.collect()
        validate_graph_impact(root)
        _write_new(
            reservation,
            {
                "freezeSha256": _digest(root / DIRECTORY / "freeze.json"),
                "output": str(output),
                "startedEpoch": time(),
                "resumeAllowed": False,
                "maxCalls": POLICY["maxCalls"],
            },
        )
        budget = ImpactBudget(output)
        providers = wrap_diagnostic_providers(clients, budget)
        _write_new(
            output / "manifest.json",
            frozen | {"queryProfile": validate_common_profile(environment)},
        )
        by_id = {c["caseId"]: c for c in read_json(root / DIRECTORY / "sample.json")}
        rows = []
        for release in frozen["releaseBlocks"]:
            if budget.stop_reason:
                break
            with open_suite(
                root, environment, providers, release, Path(frozen["baselineRoot"])
            ) as suite:
                for slot in (s for s in frozen["slots"] if s["release"] == release):
                    if budget.stop_reason:
                        break
                    case = by_id[slot["caseId"]]
                    row: dict[str, Any] = dict(slot) | {
                        "status": "NOT_RUN",
                        "caseType": case["caseType"],
                    }
                    try:
                        validate_graph_impact(root)
                        budget.begin(slot["caseId"], slot["method"])
                        method, forced = graph_condition(slot["method"])
                        task = asyncio.ensure_future(
                            run_common_case(
                                suite,
                                method=method,
                                question=case["question"],
                                context=QuestionContext(),
                                request_id=f"t129-{slot['method']}-{slot['caseId']}",
                                forced_retrieval_route=forced,
                            )
                        )
                        done, _ = await asyncio.wait({task}, timeout=32 * 240 + 120)
                        if not done:
                            budget.stop_reason = "WORKFLOW_DEADLINE"
                        result = (
                            await task
                        )  # settle threaded transport before closing or changing bundle
                        row.update(result)
                        row.update(
                            method=slot["method"], methodIdentity=slot["method"], status="COMPLETE"
                        )
                        row["retrievalScore"] = score_retrieval_case(
                            evidence_requirement_groups(case),
                            [FinalContextUnit.model_validate(v) for v in row["metricContext"]],
                            evaluate_precision=True,
                        ).model_dump(mode="json", by_alias=True)
                        row["rawRetrievalScore"] = score_retrieval_case(
                            evidence_requirement_groups(case),
                            [FinalContextUnit.model_validate(v) for v in row["rawMetricContext"]],
                            evaluate_precision=True,
                        ).model_dump(mode="json", by_alias=True)
                        if row["presentationReceipt"]["finalTextBytes"] > 36000:
                            raise DiagnosticStop("CONTEXT_BUDGET_DRIFT")
                        for item in prepare_common_judge_inputs(row, case):
                            append_receipt(
                                output / "judge-inputs.jsonl",
                                {
                                    **slot,
                                    "stage": item.stage.value,
                                    "input": item.model_dump(mode="json", by_alias=True),
                                },
                            )
                        validate_graph_impact(root)
                    except (DiagnosticStop, ValueError) as error:
                        budget.stop_reason = "INPUT_OR_CONTRACT_FAILURE"
                        row.update(status="ERROR", exceptionType=type(error).__name__)
                    except Exception as error:
                        budget.stop_reason = "UNEXPECTED_RUNTIME_FAILURE"
                        row.update(status="ERROR", exceptionType=type(error).__name__)
                    finally:
                        row["physicalCalls"] = budget.workflow_calls
                        budget.end()
                    append_receipt(output / "cases.jsonl", row)
                    rows.append(row)
                    print(
                        f"T129 {slot['caseId']} {slot['method']} {row['status']} "
                        f"calls={budget.calls}",
                        flush=True,
                    )
            del suite
            gc.collect()
        done_keys = {(r["caseId"], r["method"]) for r in rows}
        for slot in frozen["slots"]:
            if (slot["caseId"], slot["method"]) not in done_keys:
                row = dict(slot) | {"status": "NOT_RUN", "stopReason": budget.stop_reason}
                rows.append(row)
                append_receipt(output / "cases.jsonl", row)
        issues = audit_impact_journal(saved_lines(budget.journal), rows)
        report = {
            "status": "COMPLETE" if not budget.stop_reason and not issues else "INCOMPLETE",
            "physicalCalls": budget.calls,
            "maxCalls": budget.cap,
            "stopReason": budget.stop_reason,
            "technicalIssues": issues,
            "plannedSlots": 60,
            "settledSlots": sum(r["status"] == "COMPLETE" for r in rows),
        }
        _write_new(output / "report.json", report)
        _write_new(
            output / "settled.json",
            {
                "freezeSha256": _digest(root / DIRECTORY / "freeze.json"),
                "artifactHashes": {p.name: _digest(p) for p in output.iterdir() if p.is_file()},
            },
        )
        return report


def judge_pilot(root: Path, environment: Any) -> dict[str, Any]:
    validate_graph_impact(root)
    output = root / OUTPUT
    if read_json(output / "report.json")["status"] != "COMPLETE":
        raise ValueError("Generation incomplete; do not open judge batch")
    seal = read_json(output / "settled.json")
    if any(_digest(output / p) != h for p, h in seal["artifactHashes"].items()):
        raise ValueError("Saved generation changed")
    source = output / "judge-inputs.jsonl"
    if len(saved_lines(source)) != 120:
        raise ValueError("Judge requires all120 saved PRE/POST stages")
    settings = DeepSeekChatSettings.from_mapping(
        {**environment, "DEEPSEEK_MODEL": "deepseek-flash"},
        max_tokens=2048,
        timeout_seconds=240,
        thinking="disabled",
    ).model_copy(update={"temperature": 0.0})
    with DeepSeekOpenAIChatClient(settings) as provider:
        report = judge_saved_inputs(
            source=source,
            output=output / "judge",
            reservation=root / DIRECTORY / "judge-reservation.json",
            provider=provider,
            sources=bookrag_sources(root),
            batch="DEVELOPMENT",
            deadline_epoch=time() + 28800,
            confirm_live_api=True,
            max_calls=POLICY["judgeMaxCalls"],
        )
    validate_graph_impact(root)
    return report


def report_pilot(root: Path) -> dict[str, Any]:
    validate_graph_impact(root)
    output = root / OUTPUT
    cases = read_json(root / DIRECTORY / "sample.json")
    records = saved_lines(output / "cases.jsonl")
    judge_path = output / "judge/results.jsonl"
    judgments = saved_lines(judge_path) if judge_path.exists() else []
    result = summarize_conditions(cases, records, judgments, CONDITIONS, "A_NEW")
    result["hierarchyGraphContrast"] = summarize_conditions(
        cases, records, judgments, ("T_OLD", "T_NEW"), "T_NEW"
    )["paired"]
    raw = [dict(row) | {"retrievalScore": row.get("rawRetrievalScore", {})} for row in records]
    result["rawRetrieval"] = summarize_conditions(cases, raw, judgments, CONDITIONS, "A_NEW")
    _write_new(output / "summary.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "validate", "run", "judge", "report"))
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if args.action in ("run", "judge"):
        if not args.confirm_live_api:
            raise ValueError("Explicit live opt-in required")
        validate_graph_impact(root)
        load_dotenv(
            root / ".env", override=False
        )  # clients only; never inspect or persist credentials
        environment = dict(os.environ)
        result = (
            asyncio.run(run_pilot(root, environment))
            if args.action == "run"
            else (judge_pilot(root, environment))
        )
    elif args.action == "report":
        result = report_pilot(root)
    else:
        result = (
            freeze_graph_impact(root) if args.action == "freeze" else validate_graph_impact(root)
        )
    print(json.dumps({"status": result.get("status", "PASS_OFFLINE")}))


if __name__ == "__main__":
    main()
