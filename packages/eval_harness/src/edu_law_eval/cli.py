from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from edu_law_eval.benchmark_paths import (
    BENCHMARK_V2_1,
    BENCHMARK_V2_1_SPLIT,
    GOLD_360_V1,
    RULE_CHAIN_V1,
)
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
from edu_law_eval.retrieval_comparison import run_retrieval_comparison


def _configure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edu-law-eval")
    commands = parser.add_subparsers(dest="command", required=True)
    v2_build = commands.add_parser("benchmark-v2-build", help="Build benchmark v2 (ADR-0114).")
    v2_build.add_argument("--sources", type=Path, nargs="+", default=[
        Path(GOLD_360_V1),
        Path(RULE_CHAIN_V1)])
    v2_build.add_argument("--relabel", type=Path,
                          default=Path("data/benchmarks/v2-authoring/relabel-v1.json"))
    v2_build.add_argument("--new-cases", type=Path,
                          default=Path("data/benchmarks/v2-authoring/new-cases-v1.json"))
    v2_build.add_argument("--revisions", type=Path,
                          default=Path("data/benchmarks/v2-authoring/revisions-v1.json"))
    v2_build.add_argument("--tree", type=Path, default=Path("data/processed/clean-tree-v1-1.json"))
    v2_build.add_argument("--output", type=Path, required=True)
    v2_build.add_argument("--seed", type=int, default=20261023)
    v2_review = commands.add_parser("benchmark-v2-review", help="Write the human review packet.")
    v2_review.add_argument("--dataset", type=Path, required=True)
    v2_review.add_argument("--output-dir", type=Path, required=True)
    v2_review.add_argument("--seed", type=int, default=20261023)
    v2_correct = commands.add_parser(
        "benchmark-v2-correct", help="Apply audited case corrections to the locked v2 (v2.1).")
    v2_correct.add_argument("--dataset", type=Path,
                            default=Path("data/benchmarks/edu-law-benchmark-v2.json"))
    v2_correct.add_argument("--corrections", type=Path, required=True)
    v2_correct.add_argument("--tree", type=Path,
                            default=Path("data/processed/clean-tree-v1-2.json"))
    v2_correct.add_argument("--split", type=Path,
                            default=Path("data/benchmarks/edu-law-benchmark-v2-split-v1.json"))
    v2_correct.add_argument("--output", type=Path, required=True)
    v2_correct.add_argument("--split-output", type=Path, required=True)
    v2_subset = commands.add_parser(
        "benchmark-v2-subset", help="Score-blind 300-case subset of v2.1 (v2.2).")
    v2_subset.add_argument("--dataset", type=Path, default=Path(BENCHMARK_V2_1))
    v2_subset.add_argument("--split", type=Path, default=Path(BENCHMARK_V2_1_SPLIT))
    v2_subset.add_argument("--selection", type=Path,
                           default=Path("data/benchmarks/v2-authoring/subset-v2.2.json"))
    v2_subset.add_argument("--output", type=Path, required=True)
    v2_subset.add_argument("--split-output", type=Path, required=True)
    final_build = commands.add_parser(
        "benchmark-final-build", help="Dựng + QC benchmark báo cáo cuối niêm phong (ADR-0118).")
    final_build.add_argument("--sealed-dir", type=Path, required=True)
    final_build.add_argument("--output-name", required=True)
    final_build.add_argument(
        "--tree", type=Path, default=Path("data/processed/clean-tree-v1-2.json"))
    final_build.add_argument(
        "--schema", type=Path, default=Path("data/benchmarks/edu-law-benchmark-v2.schema.json"))
    final_build.add_argument("--history", type=Path, nargs="*")
    final_review = commands.add_parser(
        "benchmark-final-review", help="Gói duyệt mẫu có seed cho benchmark cuối (ADR-0118).")
    final_review.add_argument("--sealed-dir", type=Path, required=True)
    final_review.add_argument("--build", required=True)
    final_review.add_argument("--output-name", required=True)
    final_review.add_argument("--size", type=int, default=60)
    final_review.add_argument("--seed", type=int, default=20261103)
    v2_split = commands.add_parser("benchmark-v2-split", help="Stratified dev/held-out split.")
    v2_split.add_argument("--dataset", type=Path, required=True)
    v2_split.add_argument("--output", type=Path, required=True)
    v2_split.add_argument("--seed", type=int, default=20261023)
    classifier = commands.add_parser(
        "cross-encoder-saved", help="Paired Vietnamese scorer ablation."
    )
    classifier.add_argument("--candidates", type=Path, required=True)
    classifier.add_argument("--source-dir", type=Path, required=True)
    classifier.add_argument("--output-dir", type=Path, required=True)
    classifier.add_argument("--confirm-live-api", action="store_true")
    retrieval = commands.add_parser(
        "retrieval-comparison", help="Đo BookRAG-only và Adaptive qua router thật."
    )
    retrieval.add_argument(
        "--candidates", type=Path, default=Path(GOLD_360_V1)
    )
    retrieval.add_argument("--output-dir", type=Path, required=True)
    retrieval.add_argument("--confirm-live-api", action="store_true")
    retrieval.add_argument("--retry-errors", action="store_true")
    retrieval.add_argument("--include-hybrid", action="store_true")
    retrieval.add_argument("--include-router-only", action="store_true")
    retrieval.add_argument("--include-non-grounded", action="store_true")
    retrieval.add_argument("--include-support-counterfactual", action="store_true")
    sample = commands.add_parser("answer-sample", help="Freeze a stratified random sample offline.")
    sample.add_argument("--candidates", type=Path, required=True)
    sample.add_argument("--output-dir", type=Path, required=True)
    sample.add_argument("--size", type=int, default=50)
    sample.add_argument("--seed", type=int, default=20261008)
    protocol = commands.add_parser("protocol-freeze", help="Lock development protocol offline.")
    protocol.add_argument(
        "--candidates", type=Path, default=Path(GOLD_360_V1)
    )
    protocol.add_argument(
        "--protocol", type=Path,
        default=Path("docs/evaluation/empiriolabs-development-protocol-v1.md"),
    )
    protocol.add_argument("--output-dir", type=Path, required=True)
    protocol.add_argument("--size", type=int, default=50)
    protocol.add_argument("--seed", type=int, default=20261008)
    common = commands.add_parser(
        "baseline-comparison", help="B1/B2/B3 native + Adaptive qua common workflow T115."
    )
    common.add_argument("--baseline-root", type=Path, required=True)
    common.add_argument("--protocol-dir", type=Path, required=True)
    common.add_argument("--output-dir", type=Path, required=True)
    common.add_argument("--confirm-live-api", action="store_true")
    common.add_argument("--protocol-reviewed", action="store_true")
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
        default=Path(GOLD_360_V1),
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
    if args.command.startswith("benchmark-final-"):
        from edu_law_eval.benchmark_final import run_benchmark_final_command

        print(run_benchmark_final_command(
            args.command, vars(args), repository_root=repository_root))
        return
    if args.command.startswith("benchmark-v2-"):
        from edu_law_eval.benchmark_v2 import run_benchmark_v2_command

        print(run_benchmark_v2_command(args.command, vars(args), repository_root=repository_root))
        return
    if args.command == "baseline-comparison":
        if not args.confirm_live_api or not args.protocol_reviewed:
            raise SystemExit("Cần --confirm-live-api và review T110C (--protocol-reviewed).")
        import os

        from edu_law_eval.baseline_comparison import run_native_baseline_comparison

        common_report = asyncio.run(run_native_baseline_comparison(
            repository_root=repository_root, baseline_root=args.baseline_root,
            protocol_dir=repository_root / args.protocol_dir,
            output_dir=repository_root / args.output_dir, environment=os.environ,
            confirm_live_api=args.confirm_live_api, protocol_reviewed=args.protocol_reviewed,
        ))
        print(f"Common comparison: {common_report['status']}; "
              f"pairs={common_report['completedPairs']}/{common_report['expectedPairs']}; "
              "judge NOT_SCORED")
        return
    if args.command == "cross-encoder-saved":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api required for classifier GPU calls")
        import os

        from edu_law_rag.retrieval.cross_encoder import CrossEncoderClient

        from edu_law_eval.saved_cross_encoder import run_saved_cross_encoder
        classifier_client = CrossEncoderClient(os.environ.get("RERANKER_BASE_URL", ""),
                                    os.environ.get("RERANKER_TOKEN", ""))
        try:
            result = asyncio.run(run_saved_cross_encoder(repository_root=repository_root,
                candidate_path=args.candidates.resolve(), source_dir=args.source_dir.resolve(),
                output_dir=args.output_dir.resolve(), scorer=classifier_client))
            print(f"Classifier ablation: {result['freshGate']}")
        finally:
            classifier_client.close()
        return
    if args.command == "protocol-freeze":
        from edu_law_eval.development_protocol import freeze_development_protocol

        protocol_manifest = freeze_development_protocol(
            repository_root=repository_root, candidate_path=repository_root / args.candidates,
            protocol_path=repository_root / args.protocol,
            output_dir=repository_root / args.output_dir, size=args.size, seed=args.seed,
        )
        print(f"Development protocol: {protocol_manifest['status']}; "
              f"denominators={protocol_manifest['denominators']}")
        return
    if args.command == "answer-sample":
        from edu_law_eval.answer_sample import freeze_answer_sample

        sample_report = freeze_answer_sample(
            repository_root=repository_root, candidate_path=repository_root / args.candidates,
            output_dir=repository_root / args.output_dir, size=args.size, seed=args.seed,
        )
        print(f"Frozen sample: {sample_report['size']}; quotas={sample_report['allocation']}")
        return
    if args.command == "retrieval-comparison":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api is required because this command calls live APIs")
        retrieval_report = asyncio.run(
            run_retrieval_comparison(
                repository_root=repository_root,
                candidate_path=repository_root / args.candidates,
                output_dir=repository_root / args.output_dir,
                retry_errors=args.retry_errors,
                include_hybrid=args.include_hybrid,
                include_router_only=args.include_router_only,
                include_non_grounded=args.include_non_grounded,
                include_support_counterfactual=args.include_support_counterfactual,
            )
        )
        for variant, summary in retrieval_report["variants"].items():
            print(
                f"{variant}: {summary['runStatus']}; n={summary['evaluatedCaseCount']}; "
                f"Recall@5={summary['recallAt5']}; final={summary['finalContextRecall']}"
            )
        return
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
