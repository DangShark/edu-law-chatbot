from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from edu_law_eval.hierarchical_pilot import (
    compare_pilot_reports,
    run_local_hierarchical_pilot,
    write_hierarchical_pilot_report,
)


def _configure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edu-law-eval")
    commands = parser.add_subparsers(dest="command", required=True)
    pilot = commands.add_parser(
        "hierarchical-pilot",
        help="Chạy paired pilot Standard–Hierarchical trên development set.",
    )
    pilot.add_argument(
        "--output",
        type=Path,
        default=Path("data/reports/hierarchical-rag-pilot.json"),
    )
    pilot.add_argument("--top-k", type=int, default=5)
    pilot.add_argument(
        "--hierarchical-config",
        type=Path,
        default=Path("configs/retrieval/hierarchical-v1.yaml"),
    )
    pilot.add_argument(
        "--graph",
        type=Path,
        default=Path("data/processed/clean-graph.json"),
    )
    pilot.add_argument(
        "--mapping",
        type=Path,
        default=Path("data/processed/entity-tree-mapping.json"),
    )
    pilot.add_argument("--redirects", type=Path)
    pilot.add_argument("--isolate-audit", type=Path)
    compare = commands.add_parser(
        "compare-hierarchical-pilots",
        help="So sánh paired pilot baseline R2-v1 với candidate R2-v2.",
    )
    compare.add_argument(
        "--baseline",
        type=Path,
        default=Path("data/reports/hierarchical-rag-pilot.json"),
    )
    compare.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/reports/hierarchical-rag-pilot-v4.json"),
    )
    compare.add_argument(
        "--output",
        type=Path,
        default=Path("data/reports/hierarchical-rag-pilot-v1-v4-comparison.json"),
    )
    return parser


def main() -> None:
    _configure_utf8_streams()
    args = _parser().parse_args()
    repository_root = Path.cwd()
    if args.command == "compare-hierarchical-pilots":

        def resolve(path: Path) -> Path:
            return path if path.is_absolute() else repository_root / path

        comparison = compare_pilot_reports(
            baseline_path=resolve(args.baseline),
            candidate_path=resolve(args.candidate),
            output_path=resolve(args.output),
        )
        print(
            "So sánh pilot hoàn tất: "
            f"status={comparison.status}; "
            f"delta Recall@K={comparison.recall_at_k_delta:.4f}; "
            f"regression={len(comparison.regression_case_ids)}; "
            f"report={resolve(args.output)}"
        )
        return
    if args.command != "hierarchical-pilot":
        raise AssertionError("unreachable command")
    report = asyncio.run(
        run_local_hierarchical_pilot(
            repository_root=repository_root,
            standard_config_path=repository_root / "configs/retrieval/standard-v1.yaml",
            hierarchical_config_path=(
                args.hierarchical_config
                if args.hierarchical_config.is_absolute()
                else repository_root / args.hierarchical_config
            ),
            development_data_path=repository_root / "data/benchmarks/development-v1.jsonl",
            development_manifest_path=repository_root
            / "data/benchmarks/development-v1.manifest.json",
            graph_path=(args.graph if args.graph.is_absolute() else repository_root / args.graph),
            mapping_path=(
                args.mapping if args.mapping.is_absolute() else repository_root / args.mapping
            ),
            redirects_path=(
                args.redirects
                if args.redirects is None or args.redirects.is_absolute()
                else repository_root / args.redirects
            ),
            isolate_audit_path=(
                args.isolate_audit
                if args.isolate_audit is None or args.isolate_audit.is_absolute()
                else repository_root / args.isolate_audit
            ),
            top_k=args.top_k,
        )
    )
    output = args.output if args.output.is_absolute() else repository_root / args.output
    write_hierarchical_pilot_report(output, report)
    print(
        "Paired pilot hoàn tất: "
        f"Standard Recall@{report.top_k}={report.standard.recall_at_k:.4f}; "
        f"Hierarchical Recall@{report.top_k}={report.hierarchical.recall_at_k:.4f}; "
        f"report={output}"
    )


if __name__ == "__main__":
    main()
