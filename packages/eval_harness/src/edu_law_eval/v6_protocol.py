"""Credential-free approved v6 freeze and bounded smoke entrypoint."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.workflow.runtime import load_bookrag_config

from edu_law_eval.baseline_comparison import (
    ComparisonHooks,
    _digest,
    _inputs_unchanged,
    _write_new,
    load_frozen_common_protocol,
    run_native_baseline_comparison,
)
from edu_law_eval.baseline_inventory import BaselinePaths, audit_baseline_inventory
from edu_law_eval.benchmark_paths import resolve_recorded_path
from edu_law_eval.development_protocol import freeze_development_protocol
from edu_law_eval.diagnostic_budget import DiagnosticBudget, wrap_diagnostic_providers
from edu_law_eval.diagnostic_protocol import (
    LOCK_SHA,
    PROTOCOL_SHA,
    DiagnosticExecution,
    WebCase,
    freeze_diagnostic_inputs,
    write_diagnostic_batch,
)
from edu_law_eval.v6_smoke_gate import review_v6_smoke

PROTOCOL = "docs/evaluation/empiriolabs-development-protocol-v6.md"
V6_PROTOCOL_SHA = "a820fc93ba5c24f0e462446d790a87c374aef9d86a293e845dc9159fd2ebd2ee"
APPROVAL = "docs/decisions/0085-approved-v6-diagnostic-gate-and-freeze.md"
V6_APPROVAL_SHA = "d42c39d0d0562caf2b8ea2e2ba9ee1d0ae18b08681e3b755fc4fe1e72ce72c3d"


def _new_under_tmp(root: Path, output: Path) -> None:
    if not output.resolve().is_relative_to(root.resolve() / "tmp") or (
        output.resolve() == root.resolve() / "tmp"
    ):
        raise ValueError("Use a run directory under repository tmp")
    if output.exists():
        raise ValueError("Use a new output; never overwrite or retry a frozen batch")


def _approved_files(root: Path) -> None:
    if _digest(root / PROTOCOL) != V6_PROTOCOL_SHA or _digest(root / APPROVAL) != V6_APPROVAL_SHA:
        raise ValueError("Approved v6 protocol/ADR differs")


def freeze_v6_protocol(
    root: Path, baseline_root: Path, prior: Path, output: Path,
) -> dict[str, Any]:
    """Pin same sample and all authored runtime/data inputs without credentials/network."""
    root, baseline_root, prior, output = (
        path.resolve() for path in (root, baseline_root, prior, output)
    )
    _new_under_tmp(root, output)
    _approved_files(root)
    if not prior.is_relative_to(root / "tmp") or (
        _digest(prior / "protocol-manifest.json") != LOCK_SHA
        or _digest(prior / "protocol.md") != PROTOCOL_SHA
    ):
        raise ValueError("Prior v5 lock identity differs")
    old = json.loads((prior / "protocol-manifest.json").read_text(encoding="utf8"))
    source = resolve_recorded_path(root, old["sourcePath"]).resolve()
    if not source.is_relative_to(root) or source.name.startswith(".env") or (
        source.suffix != ".json" or _digest(source) != old["sourceSha256"]
        or _digest(prior / "sample/sample.json") != old["sampleSha256"]
    ):
        raise ValueError("Prior approved source/sample differs")
    inventory = audit_baseline_inventory(BaselinePaths.from_root(baseline_root),
                                         root / "data/processed/clean-tree-v1-1.json")
    output.mkdir(parents=True, exist_ok=False)
    lock = freeze_development_protocol(
        repository_root=root, candidate_path=source, protocol_path=root / PROTOCOL,
        output_dir=output, size=50, seed=old["seed"],
    )
    if any(lock[key] != old[key] for key in (
        "sourceSha256", "sampleSha256", "caseIds", "familyIds", "denominators", "scorerSha256",
        "judgePromptSha256", "queryProfile", "judgeProfile",
    )):
        raise ValueError("v6 must preserve approved sample/scorer/model conditions")
    inputs = {str(baseline_root / path): digest for path, digest in inventory["fileHashes"].items()}
    for directory in ("packages/rag_engine/src", "packages/eval_harness/src", "apps/api"):
        inputs.update({str(path): _digest(path) for path in (root / directory).rglob("*.py")})
    for path in (root / "configs/retrieval").glob("*.yaml"):
        inputs[str(path)] = _digest(path)
    config = load_bookrag_config(root)
    bundle = root / config.bundle_path
    bundle_manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf8"))
    for path in (
        root / APPROVAL, root / PROTOCOL, output / "protocol-manifest.json",
        output / "protocol.md", output / "sample/sample.json", source,
        prior / "protocol-manifest.json", prior / "protocol.md", bundle / "manifest.json",
        root / config.model_cache_path / "model-manifest.json",
        root / "data/indexes/standard-v1-3/manifest.json",
        root / "data/processed/clean-tree-v1-1.json", root / "data/processed/clean-graph-v5.json",
        root / "data/processed/entity-tree-mapping-v5.json",
        root / "docs/specs/shared-answer-contract-v3.md",
        root / "docs/specs/c2-diagnostic-next-step-v1.md",
    ):
        inputs[str(path)] = _digest(path)
    for path, digest in bundle_manifest["files"].items():
        inputs[str(bundle / path)] = digest
    for path, digest in bundle_manifest["canonicalFiles"].items():
        inputs[str(root / path)] = digest
    inputs = freeze_diagnostic_inputs(root, inputs)
    if any(
        not any(Path(path).resolve().is_relative_to(base) for base in (root, baseline_root))
        or Path(path).name.startswith(".env") for path in inputs
    ):
        raise ValueError("Unsafe v6 frozen input path")
    if not _inputs_unchanged({"inputHashes": inputs}):
        raise ValueError("INPUT_DRIFT while freezing")
    receipt = {"profile": "DIAGNOSTIC_V6_RUNTIME_FREEZE_V1", "approval": APPROVAL,
               "protocolLockSha256": _digest(output / "protocol-manifest.json"),
               "baselineRoot": str(baseline_root), "inputHashes": inputs,
               "priorLockSha256": LOCK_SHA, "maxCalls": 320, "maxCallsPerWorkflow": 32,
               "judgeCalls": 0, "gatePolicy": "HANDLED_OUTPUT_OUTCOMES_V1",
               "smokeStatus": "NOT_RUN", "qualityAcceptance": "NOT_ESTABLISHED"}
    _write_new(output / "v6-runtime-freeze.json", receipt)
    return validate_v6_freeze(root, output)


def validate_v6_freeze(root: Path, protocol: Path) -> dict[str, Any]:
    root, protocol = root.resolve(), protocol.resolve()
    if not protocol.is_relative_to(root / "tmp") or protocol == root / "tmp":
        raise ValueError("v6 protocol must be under repository tmp")
    receipt: dict[str, Any] = json.loads(
        (protocol / "v6-runtime-freeze.json").read_text(encoding="utf8"),
    )
    if receipt.get("profile") != "DIAGNOSTIC_V6_RUNTIME_FREEZE_V1" or (
        receipt.get("approval") != APPROVAL or receipt.get("maxCalls") != 320
        or receipt.get("maxCallsPerWorkflow") != 32 or receipt.get("judgeCalls") != 0
        or receipt.get("gatePolicy") != "HANDLED_OUTPUT_OUTCOMES_V1"
    ):
        raise ValueError("v6 frozen contract differs")
    _approved_files(root)
    load_frozen_common_protocol(root, protocol)
    if _digest(protocol / "protocol-manifest.json") != receipt["protocolLockSha256"]:
        raise ValueError("v6 protocol lock differs")
    allowed = (root, Path(receipt["baselineRoot"]).resolve())
    if not receipt.get("inputHashes") or any(
        not Path(path).is_absolute()
        or not any(Path(path).resolve().is_relative_to(base) for base in allowed)
        for path in receipt["inputHashes"]
    ) or not _inputs_unchanged(receipt):
        raise ValueError("INPUT_DRIFT: v6 authored runtime/data inputs differ")
    return receipt


async def run_v6_smoke(
    *, repository_root: Path, baseline_root: Path, protocol_dir: Path, output_dir: Path,
    environment: Mapping[str, str], confirm_live_api: bool, web_case: WebCase | None = None,
) -> dict[str, Any]:
    if not confirm_live_api:
        raise ValueError("Explicit live opt-in is required")
    root, protocol, output = (
        path.resolve() for path in (repository_root, protocol_dir, output_dir)
    )
    receipt = validate_v6_freeze(root, protocol)
    if baseline_root.resolve() != Path(receipt["baselineRoot"]) or web_case is None:
        raise ValueError("Frozen baseline root and real web/API/SSE driver required")
    _new_under_tmp(root, output)
    reservation = protocol / "v6-smoke-reservation.json"
    if reservation.exists():
        raise ValueError("v6 smoke already reserved; no whole-case retry or reset")
    budget: DiagnosticBudget | None = None

    def transform(providers: QueryProviders) -> QueryProviders:
        nonlocal budget
        # Revalidate immediately before reserving any inference attempt.
        validate_v6_freeze(root, protocol)
        _write_new(reservation, {"freezeSha256": _digest(protocol / "v6-runtime-freeze.json"),
                                 "output": str(output), "approval": APPROVAL,
                                 "resumeAllowed": False})
        budget = DiagnosticBudget(output, "SMOKE")
        return wrap_diagnostic_providers(providers, budget)

    async def writer(**kwargs: Any) -> dict[str, Any]:
        assert budget is not None
        manifest = dict(kwargs.pop("manifest"))
        if any(receipt["inputHashes"].get(path) != digest
               for path, digest in manifest["inputHashes"].items()):
            raise ValueError("INPUT_DRIFT: runtime contains an unfrozen or changed input")
        manifest["inputHashes"] = dict(receipt["inputHashes"])
        manifest["v6FreezeSha256"] = _digest(protocol / "v6-runtime-freeze.json")
        return await write_diagnostic_batch(
            **kwargs, manifest=manifest, budget=budget, web_case=web_case,
            execution=DiagnosticExecution("v6", APPROVAL, review_v6_smoke),
        )

    return await run_native_baseline_comparison(
        repository_root=root, baseline_root=baseline_root, protocol_dir=protocol, output_dir=output,
        environment=environment, confirm_live_api=True, protocol_reviewed=True,
        hooks=ComparisonHooks(transform_providers=transform, writer=writer),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Approved v6 offline freeze/validation")
    parser.add_argument("action", choices=("freeze", "validate"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--baseline-root", type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--protocol-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "freeze":
        if args.baseline_root is None or args.prior is None:
            parser.error("freeze requires --baseline-root and --prior")
        result = freeze_v6_protocol(args.root, args.baseline_root, args.prior, args.protocol_dir)
    else:
        result = validate_v6_freeze(args.root, args.protocol_dir)
    print(f"v6 freeze PASS; inputs={len(result['inputHashes'])}; smoke NOT_RUN; no network")


if __name__ == "__main__":
    main()
