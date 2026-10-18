"""Approved T121B controls entry point. Matrix requires source-audit PASS."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

from edu_law_rag.providers.query_factory import QueryProviders, build_query_providers

from edu_law_eval.question_bound_experiment import _run_fixed_context_profiles
from edu_law_eval.source_reference_protocol import (
    prepare_source_reference,
    validate_source_reference,
)


async def run_source_reference(
    root: Path, freeze: Path, output: Path, providers: QueryProviders, *, confirm_live_api: bool,
) -> dict[str, Any]:
    return await _run_fixed_context_profiles(
        root, freeze, output, providers, confirm_live_api=confirm_live_api, source_reference=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-max-1536-live-calls", action="store_true")
    args = parser.parse_args()
    root, freeze = Path.cwd().resolve(), args.freeze.resolve()
    if args.prepare:
        prepare_source_reference(root, freeze)
        print("T121B controls freeze created; no provider calls.")
        return 0
    if args.output is None or not args.confirm_max_1536_live_calls:
        parser.error("Live requires new --output and --confirm-max-1536-live-calls")
    validate_source_reference(root, freeze)
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    if os.environ.get("WORKFLOW_LLM_PROVIDER") != "EMPIRIOLABS" or any(
        os.environ.get(key, "DISABLED") != "DISABLED" for key in (
            "BOOKRAG_EVIDENCE_RERANK_MODE", "RETRIEVAL_RERANKER", "BOOKRAG_SUPPORT_MODE",
        )
    ):
        raise ValueError("T121B requires EmpirioLabs with optional features disabled")
    with build_query_providers(os.environ) as providers:
        report = asyncio.run(run_source_reference(
            root, freeze, args.output.resolve(), providers, confirm_live_api=True,
        ))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "MEASUREMENT_COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
