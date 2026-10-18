"""Authorized fresh-run orchestration; legacy freezes and reservations are untouched."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from time import time
from typing import Any

from edu_law_rag.providers.chat import DeepSeekChatSettings, DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.workflow.runtime import bookrag_sources

from edu_law_eval.baseline_comparison import (
    ComparisonHooks,
    _digest,
    _inputs_unchanged,
    _write_new,
    run_native_baseline_comparison,
)
from edu_law_eval.branch_ablation import review_branch_smoke
from edu_law_eval.branch_ablation_execution import (
    BranchBudget,
    audit_branch_journal,
    write_branch_batch,
)
from edu_law_eval.branch_ablation_protocol import (
    PROTOCOL_DIR as PROTOCOL_DIR,
)
from edu_law_eval.branch_ablation_protocol import (
    branch_layout,
    validate_branch_protocol,
)
from edu_law_eval.branch_judge_audit import audit_judge_records
from edu_law_eval.common_answer_judgment import prepare_common_judge_inputs
from edu_law_eval.diagnostic_budget import wrap_diagnostic_providers
from edu_law_eval.retrieval_comparison import GROUNDED_TYPES
from edu_law_eval.v6_judgment import judge_saved_inputs

BATCH_DIRS = {"SMOKE": "tmp/t121a/smoke-20261014",
              "DEVELOPMENT": "tmp/t121a/development-20261014"}


def saved_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def validate_seal(directory: Path, names: set[str], freeze_sha: str) -> None:
    seal = json.loads((directory / "settled.json").read_text(encoding="utf-8"))
    if set(seal["artifactHashes"]) != names or seal["freezeSha256"] != freeze_sha:
        raise ValueError("Settled branch artifact inventory/freeze differs")
    if any((directory / name).is_symlink() or _digest(directory / name) != value
           for name, value in seal["artifactHashes"].items()):
        raise ValueError("Settled branch artifacts changed")


def validate_branch_run(
    root: Path, batch: str, *, experiment: str | None = None,
) -> dict[str, Any]:
    layout = branch_layout(experiment)
    options: dict[str, Any] = {"experiment": experiment} if experiment else {}
    dirs = BATCH_DIRS if experiment is None else layout.batch_dirs
    frozen = validate_branch_protocol(root, **options)
    directory = root / dirs[batch]
    freeze_sha = _digest(root / layout.protocol_dir / "freeze.json")
    names = {"manifest.json", "report.json", "cases.jsonl", "attempts.jsonl", "workflows.jsonl"}
    if batch == "DEVELOPMENT" and (directory / "judge-inputs.jsonl").exists():
        names.add("judge-inputs.jsonl")
    validate_seal(directory, names, freeze_sha)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    reservation_path = root / layout.protocol_dir / f"{batch.lower()}-reservation.json"
    reservation = json.loads(reservation_path.read_text(encoding="utf-8"))
    if reservation["freezeSha256"] != freeze_sha or reservation["batch"] != batch or (
        reservation["output"] != dirs[batch]
    ) or reservation["resumeAllowed"] or manifest["inputHashes"] != frozen["inputHashes"] or (
        not _inputs_unchanged(manifest)
    ):
        raise ValueError("Branch run source/freeze drift")
    records = saved_lines(directory / "cases.jsonl")
    expected = frozen["smokePairs" if batch == "SMOKE" else "developmentPairs"]
    if [{key: row[key] for key in ("caseId", "method")} for row in records] != expected:
        raise ValueError("Branch saved pair order differs")
    journal = saved_lines(directory / "attempts.jsonl")
    report: dict[str, Any] = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    cap = frozen["policy"]["smokeMaxCalls" if batch == "SMOKE" else "developmentMaxCalls"]
    issues = audit_branch_journal(journal, records, cap)
    if manifest["maxCalls"] != cap or issues:
        raise ValueError("Branch attempt lineage differs")
    if report["physicalCalls"] != sum(row["event"] == "START" for row in journal):
        raise ValueError("Branch physical counter differs")
    if batch == "SMOKE" and any(row.get("event") == "FINISH" and row.get("status") == "ERROR"
            and row.get("errorCode") != "PROVIDER_OUTPUT_ERROR" for row in journal):
        issues.append("SMOKE_TRANSPORT_ERROR")
    complete = all(row["status"] == "COMPLETE" for row in records)
    gate = review_branch_smoke(records)["gate"] if batch == "SMOKE" else (
        "PASS_DIAGNOSTIC_ONLY" if complete else "FAIL")
    if issues or report["stopReason"]:
        gate = "FAIL"
    status = "COMPLETE" if complete and not issues and not report["stopReason"] else "INCOMPLETE"
    if report["gate"] != gate or report["status"] != status or (
        report["technicalIssues"] != issues
    ) or report["settledSlots"] != sum(row["status"] == "COMPLETE" for row in records):
        raise ValueError("Branch saved completion gate differs")
    return report


async def run_branch_measurement(
    root: Path, environment: Mapping[str, str], *, batch: str, confirm_live_api: bool,
    experiment: str | None = None,
) -> dict[str, Any]:
    if not confirm_live_api or batch not in BATCH_DIRS:
        raise ValueError("Authorized branch batch and live opt-in required")
    root = root.resolve()
    layout = branch_layout(experiment)
    options: dict[str, Any] = {"experiment": experiment} if experiment else {}
    dirs = BATCH_DIRS if experiment is None else layout.batch_dirs
    frozen = validate_branch_protocol(root, **options)
    output = root / dirs[batch]
    reservation = root / layout.protocol_dir / f"{batch.lower()}-reservation.json"
    if output.exists() or reservation.exists():
        raise ValueError("Branch batch reserved; no resume, retry or cap reset")
    if batch == "DEVELOPMENT" and validate_branch_run(root, "SMOKE", **options)["gate"] != (
        "PASS_DIAGNOSTIC_ONLY"
    ):
        raise ValueError("Branch smoke gate did not pass")
    budget: BranchBudget | None = None

    def transform(providers: QueryProviders) -> QueryProviders:
        nonlocal budget
        validate_branch_protocol(root, **options)
        _write_new(reservation, {
            "freezeSha256": _digest(root / layout.protocol_dir / "freeze.json"),
            "batch": batch, "startedEpoch": time(), "resumeAllowed": False,
            "output": output.relative_to(root).as_posix()})
        budget = BranchBudget(output, batch)
        return wrap_diagnostic_providers(providers, budget)

    async def writer(**kwargs: Any) -> dict[str, Any]:
        assert budget is not None
        validate_branch_protocol(root, **options)
        manifest = dict(kwargs.pop("manifest"))
        if any(frozen["inputHashes"].get(path, "").lower() != value.lower()
               for path, value in manifest["inputHashes"].items()):
            raise ValueError("Common loader introduced unfrozen inputs")
        manifest["inputHashes"] = frozen["inputHashes"]
        return await write_branch_batch(
            **kwargs, manifest=manifest, budget=budget,
            protocol_validator=lambda path: validate_branch_protocol(path, **options),
            request_prefix=layout.experiment.lower(),
        )

    report = await run_native_baseline_comparison(
        repository_root=root, baseline_root=Path(frozen["baselineRoot"]),
        protocol_dir=root / layout.protocol_dir / "bootstrap-common", output_dir=output,
        environment=environment, confirm_live_api=True, protocol_reviewed=True,
        hooks=ComparisonHooks(transform_providers=transform, writer=writer),
    )
    names = ["manifest.json", "report.json", "cases.jsonl", "attempts.jsonl", "workflows.jsonl"]
    if (output / "judge-inputs.jsonl").exists():
        names.append("judge-inputs.jsonl")
    _write_new(output / "settled.json", {
        "freezeSha256": _digest(root / layout.protocol_dir / "freeze.json"),
        "artifactHashes": {name: _digest(output / name) for name in names},
    })
    return report


def validated_judge_inputs(root: Path, *, experiment: str | None = None) -> Path:
    layout = branch_layout(experiment)
    dirs = BATCH_DIRS if experiment is None else layout.batch_dirs
    directory = root / dirs["DEVELOPMENT"]
    sample = root / layout.protocol_dir / "bootstrap-common/sample/sample.json"
    cases = json.loads(sample.read_text(encoding="utf-8"))
    by_id = {case["caseId"]: case for case in cases}
    expected: list[dict[str, Any]] = []
    for row in saved_lines(directory / "cases.jsonl"):
        case = by_id[row["caseId"]]
        if case["caseType"] in GROUNDED_TYPES:
            expected.extend({"caseId": row["caseId"], "method": row["method"],
                "stage": item.stage.value, "input": item.model_dump(mode="json", by_alias=True)}
                for item in prepare_common_judge_inputs(row, case))
    source = directory / "judge-inputs.jsonl"
    if len(expected) != 360 or expected != saved_lines(source):
        raise ValueError("Saved judge stages differ; no generation or selective rejudge")
    return source


def validate_branch_judge(root: Path, *, experiment: str | None = None) -> dict[str, Any]:
    layout = branch_layout(experiment)
    options: dict[str, Any] = {"experiment": experiment} if experiment else {}
    validate_branch_run(root, "DEVELOPMENT", **options)
    source = validated_judge_inputs(root, **options)
    output = source.parent / "judge"
    freeze_sha = _digest(root / layout.protocol_dir / "freeze.json")
    validate_seal(output, {"results.jsonl", "report.json", "attempts.jsonl"}, freeze_sha)
    reservation = json.loads((root / layout.protocol_dir / "judge-reservation.json").read_text(
        encoding="utf-8"))
    report: dict[str, Any] = json.loads((output / "report.json").read_text(encoding="utf-8"))
    if reservation["sourceSha256"] != _digest(source) or report["sourceSha256"] != (
        _digest(source)
    ) or reservation["batch"] != "DEVELOPMENT" or reservation["resumeAllowed"] or (
        Path(reservation["output"]).resolve() != output.resolve()
    ):
        raise ValueError("Judge reservation/source lineage differs")
    audit_judge_records(saved_lines(source), saved_lines(output / "results.jsonl"),
                        saved_lines(output / "attempts.jsonl"), report, bookrag_sources(root))
    return report


def judge_branch_answers(
    root: Path, environment: Mapping[str, str], *, confirm_live_api: bool,
    experiment: str | None = None,
) -> dict[str, Any]:
    if not confirm_live_api:
        raise ValueError("Explicit saved-answer judge opt-in required")
    layout = branch_layout(experiment)
    options: dict[str, Any] = {"experiment": experiment} if experiment else {}
    generation = validate_branch_run(root, "DEVELOPMENT", **options)
    if generation["gate"] != "PASS_DIAGNOSTIC_ONLY":
        raise ValueError("Development unsettled; do not open judge batch")
    source = validated_judge_inputs(root, **options)
    settings = DeepSeekChatSettings.from_mapping(
        {**environment, "DEEPSEEK_MODEL": "deepseek-flash"},
        max_tokens=2048, timeout_seconds=240, thinking="disabled",
    ).model_copy(update={"temperature": 0.0})
    with DeepSeekOpenAIChatClient(settings) as provider:
        report = judge_saved_inputs(
            source=source, output=source.parent / "judge",
            reservation=root / layout.protocol_dir / "judge-reservation.json",
            provider=provider, sources=bookrag_sources(root), batch="DEVELOPMENT",
            deadline_epoch=time() + 28800, confirm_live_api=True,
        )
    validate_branch_protocol(root, **options)
    output = source.parent / "judge"
    _write_new(output / "settled.json", {
        "freezeSha256": _digest(root / layout.protocol_dir / "freeze.json"),
        "artifactHashes": {name: _digest(output / name)
                           for name in ("results.jsonl", "report.json", "attempts.jsonl")},
    })
    validate_branch_judge(root, **options)
    return report
