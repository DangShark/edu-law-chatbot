from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from edu_law_eval.hierarchical_pilot import (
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
    return parser


def main() -> None:
    _configure_utf8_streams()
    args = _parser().parse_args()
    if args.command != "hierarchical-pilot":
        raise AssertionError("unreachable command")
    repository_root = Path.cwd()
    report = asyncio.run(
        run_local_hierarchical_pilot(
            repository_root=repository_root,
            standard_config_path=repository_root
            / "configs/retrieval/standard-v1.yaml",
            hierarchical_config_path=repository_root
            / "configs/retrieval/hierarchical-v1.yaml",
            development_data_path=repository_root
            / "data/benchmarks/development-v1.jsonl",
            development_manifest_path=repository_root
            / "data/benchmarks/development-v1.manifest.json",
            graph_path=repository_root / "data/processed/clean-graph.json",
            mapping_path=repository_root
            / "data/processed/entity-tree-mapping.json",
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
