from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from edu_law_eval.development_quality_check import (
    DEFAULT_SAMPLE_SEED,
    rejudge_development_answers,
    retry_failed_development_judges,
    run_development_quality_check,
)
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
        default=Path("tmp/legacy-reports/hierarchical-rag-pilot.json"),
    )
    pilot.add_argument("--top-k", type=int, default=5)
    pilot.add_argument(
        "--standard-config", type=Path, default=Path("configs/retrieval/standard-v1.yaml")
    )
    pilot.add_argument(
        "--development-manifest",
        type=Path,
        default=Path("data/benchmarks/development-v1.manifest.json"),
    )
    pilot.add_argument(
        "--hierarchical-config",
        type=Path,
        default=Path("configs/retrieval/hierarchical-v1.yaml"),
    )
    pilot.add_argument(
        "--graph",
        type=Path,
        default=Path("output/archives/legacy-processed/clean-graph.json"),
    )
    pilot.add_argument(
        "--mapping",
        type=Path,
        default=Path("output/archives/legacy-processed/entity-tree-mapping.json"),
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
        default=Path("output/archives/legacy-reports/hierarchical-rag-pilot.json"),
    )
    compare.add_argument(
        "--candidate",
        type=Path,
        default=Path("output/archives/legacy-reports/hierarchical-rag-pilot-v4.json"),
    )
    compare.add_argument(
        "--output",
        type=Path,
        default=Path("tmp/legacy-reports/hierarchical-rag-pilot-v1-v4-comparison.json"),
    )
    quality = commands.add_parser(
        "development-quality-check",
        help="Chạy live 40 candidate phân tầng để chẩn đoán chất lượng hiện tại.",
    )
    quality.add_argument(
        "--candidates",
        type=Path,
        default=Path("data/benchmarks/gold-pilot-200-candidates.json"),
    )
    quality.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tmp/development-quality-check-40-seed-20260925"),
    )
    quality.add_argument("--env-file", type=Path, default=Path(".env"))
    quality.add_argument("--seed", type=int, default=DEFAULT_SAMPLE_SEED)
    quality.add_argument("--confirm-live-api", action="store_true")
    retry_judges = commands.add_parser(
        "retry-development-quality-judges",
        help="Chấm lại chỉ các judge failure trong quality-check đã checkpoint.",
    )
    retry_judges.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tmp/development-quality-check-40-seed-20260925"),
    )
    retry_judges.add_argument("--env-file", type=Path, default=Path(".env"))
    retry_judges.add_argument("--confirm-live-api", action="store_true")
    rejudge = commands.add_parser(
        "rejudge-development-quality-answers",
        help="Chấm lại mọi answer bằng policy top-5 cộng evidence được trích dẫn.",
    )
    rejudge.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tmp/development-quality-check-40-seed-20260925"),
    )
    rejudge.add_argument("--env-file", type=Path, default=Path(".env"))
    rejudge.add_argument("--confirm-live-api", action="store_true")
    return parser


def main() -> None:
    _configure_utf8_streams()
    args = _parser().parse_args()
    repository_root = Path.cwd()
    if args.command == "rejudge-development-quality-answers":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api is required because this command calls live APIs")

        def resolve_rejudge_path(path: Path) -> Path:
            return path if path.is_absolute() else repository_root / path

        rejudge_report = asyncio.run(
            rejudge_development_answers(
                repository_root=repository_root,
                output_dir=resolve_rejudge_path(args.output_dir),
                env_path=resolve_rejudge_path(args.env_file),
            )
        )
        regrade = rejudge_report.get("judgeRegrade", {})
        print(
            "Answer rejudge hoàn tất: "
            f"remaining={regrade.get('remainingFailureCount')}; "
            f"report={resolve_rejudge_path(args.output_dir) / 'report.json'}"
        )
        return
    if args.command == "retry-development-quality-judges":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api is required because this command calls live APIs")

        def resolve_retry_path(path: Path) -> Path:
            return path if path.is_absolute() else repository_root / path

        retry_report = asyncio.run(
            retry_failed_development_judges(
                repository_root=repository_root,
                output_dir=resolve_retry_path(args.output_dir),
                env_path=resolve_retry_path(args.env_file),
            )
        )
        retry = retry_report.get("judgeRetry", {})
        print(
            "Judge retry hoàn tất: "
            f"remaining={retry.get('remainingFailureCount')}; "
            f"report={resolve_retry_path(args.output_dir) / 'report.json'}"
        )
        return
    if args.command == "development-quality-check":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api is required because this command calls live APIs")

        def resolve_quality_path(path: Path) -> Path:
            return path if path.is_absolute() else repository_root / path

        quality_report = asyncio.run(
            run_development_quality_check(
                repository_root=repository_root,
                candidate_path=resolve_quality_path(args.candidates),
                output_dir=resolve_quality_path(args.output_dir),
                env_path=resolve_quality_path(args.env_file),
                seed=args.seed,
            )
        )
        aggregate = quality_report["aggregate"]
        retrieval = aggregate["retrieval"]
        answers = aggregate["postVerifierAnswer"]
        print(
            "Development quality check hoàn tất: "
            f"Recall@5={retrieval['recallAt5']}; "
            f"Strict 3/3={answers['strictAnswerSuccess']}; "
            f"report={resolve_quality_path(args.output_dir) / 'report.json'}"
        )
        return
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
            standard_config_path=repository_root / args.standard_config,
            hierarchical_config_path=(
                args.hierarchical_config
                if args.hierarchical_config.is_absolute()
                else repository_root / args.hierarchical_config
            ),
            development_data_path=repository_root / "data/benchmarks/development-v1.jsonl",
            development_manifest_path=repository_root / args.development_manifest,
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
