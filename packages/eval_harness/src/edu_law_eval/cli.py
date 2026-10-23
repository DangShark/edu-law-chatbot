from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from edu_law_eval.answer_comparison import run_answer_comparison
from edu_law_eval.benchmark_paths import GOLD_360_V1, RULE_CHAIN_V1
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
from edu_law_eval.oracle_diagnostic import run_oracle_diagnostic
from edu_law_eval.retrieval_comparison import run_retrieval_comparison
from edu_law_eval.saved_answer_judgment import run_saved_answer_judgment
from edu_law_eval.saved_evidence_reranking import run_saved_evidence_reranking
from edu_law_eval.saved_facet_selection import run_saved_facet_selection
from edu_law_eval.saved_retrieval import rescore_saved_retrieval


def _configure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edu-law-eval")
    commands = parser.add_subparsers(dest="command", required=True)
    requirements_prepare = commands.add_parser('requirements-controls-prepare',
        help='Compile authored offline fixtures; no inference.')
    requirements_prepare.add_argument('--recipe', type=Path, required=True)
    requirements_prepare.add_argument('--output', type=Path, required=True)
    requirements_freeze = commands.add_parser('requirements-controls-freeze',
        help='Freeze both T109 batches before inference.')
    requirements_freeze.add_argument('--original', type=Path, required=True)
    requirements_freeze.add_argument('--fresh', type=Path, required=True)
    requirements_freeze.add_argument('--synthetic-sources', type=Path)
    requirements_freeze.add_argument('--output-dir', type=Path, required=True)
    requirements_run = commands.add_parser('requirements-controls-run',
        help='Bounded frozen requirement controls; no whole-case retry.')
    requirements_run.add_argument('--frozen-dir', type=Path, required=True)
    requirements_run.add_argument('--synthetic-sources', type=Path)
    requirements_run.add_argument('--output-dir', type=Path, required=True)
    requirements_run.add_argument('--batch', choices=('original', 'fresh'), required=True)
    requirements_run.add_argument('--previous-report', type=Path)
    requirements_run.add_argument('--confirm-live-api', action='store_true')
    checklist_prepare = commands.add_parser('judge-checklist-prepare',
        help='Expand authored family checklists from frozen reviewed references, offline.')
    checklist_prepare.add_argument('--frozen-dir', type=Path, required=True)
    checklist_prepare.add_argument('--recipe', type=Path, required=True)
    checklist_prepare.add_argument('--output', type=Path, required=True)
    checklist_prepare.add_argument('--case-overrides', type=Path)
    qc = commands.add_parser("benchmark-qc", help="Offline candidate QC and pending review packet.")
    qc.add_argument("--candidates", type=Path, required=True)
    qc.add_argument("--output-dir", type=Path, required=True)
    qc.add_argument("--schema", type=Path,
                    default=Path("data/benchmarks/gold-pilot-candidate-v1.schema.json"))
    qc.add_argument("--tree", type=Path, default=Path("data/processed/clean-tree-v1-1.json"))
    qc.add_argument("--standards", type=Path,
                    default=Path("data/benchmarks/gold-pilot-standards-v1.md"))
    qc.add_argument("--protocol", type=Path,
                    default=Path("docs/evaluation/empiriolabs-development-protocol-v4.md"))
    qc.add_argument("--prior-inputs", type=Path, nargs="+", default=[])
    qc.add_argument("--usage-ledger", type=Path)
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
    v2_split = commands.add_parser("benchmark-v2-split", help="Stratified dev/held-out split.")
    v2_split.add_argument("--dataset", type=Path, required=True)
    v2_split.add_argument("--output", type=Path, required=True)
    v2_split.add_argument("--seed", type=int, default=20261023)
    calibration_prep = commands.add_parser(
        "judge-calibration-prepare", help="Offline blinded judge input/human review packet."
    )
    calibration_prep.add_argument("--inputs", type=Path, required=True)
    calibration_prep.add_argument("--protocol", type=Path, required=True)
    calibration_prep.add_argument("--output-dir", type=Path, required=True)
    calibration_freeze = commands.add_parser(
        "judge-calibration-freeze", help="Freeze reviewed labels/sources before live inference."
    )
    calibration_freeze.add_argument("--input-dir", type=Path, required=True)
    calibration_freeze.add_argument("--reviews", type=Path, required=True)
    calibration_freeze.add_argument("--authorization", type=Path, required=True)
    calibration_freeze.add_argument("--output-dir", type=Path, required=True)
    calibration_freeze.add_argument("--instruction-profile", default="LEGACY",
                                   choices=("LEGACY", "EXPLICIT_FRAMEWORK_V2", "ANSWER_WITNESS_V3"))
    calibration_freeze.add_argument("--required-claims", type=Path)
    calibration_run = commands.add_parser(
        "judge-calibration-run", help="One bounded official DeepSeek calibration run."
    )
    calibration_run.add_argument("--frozen-dir", type=Path, required=True)
    calibration_run.add_argument("--output-dir", type=Path, required=True)
    calibration_run.add_argument("--allow-delegated-ai", action="store_true")
    calibration_run.add_argument("--confirm-live-api", action="store_true")
    calibration_run.add_argument("--instruction-profile", default="LEGACY",
                                 choices=("LEGACY", "EXPLICIT_FRAMEWORK_V2", "ANSWER_WITNESS_V3"))
    calibration_confirm = commands.add_parser(
        "judge-calibration-confirm", help="Conditional two-batch explicit-framework V2 calibration."
    )
    calibration_confirm.add_argument("--development-dir", type=Path, required=True)
    calibration_confirm.add_argument("--confirmation-dir", type=Path, required=True)
    calibration_confirm.add_argument("--output-dir", type=Path, required=True)
    calibration_confirm.add_argument("--allow-delegated-ai", action="store_true")
    calibration_confirm.add_argument("--confirm-live-api", action="store_true")
    witness_confirm = commands.add_parser('judge-witness-calibration-confirm',
        help='Conditional two-batch answer-owned witness calibration, opt-in only.')
    witness_confirm.add_argument('--development-dir', type=Path, required=True)
    witness_confirm.add_argument('--confirmation-dir', type=Path, required=True)
    witness_confirm.add_argument('--output-dir', type=Path, required=True)
    witness_confirm.add_argument('--allow-delegated-ai', action='store_true')
    witness_confirm.add_argument('--confirm-live-api', action='store_true')
    coverage = commands.add_parser("coverage-calibration", help="Independent coverage feasibility.")
    coverage.add_argument("--dataset", type=Path, required=True)
    coverage.add_argument("--output-dir", type=Path, required=True)
    coverage.add_argument("--confirm-live-api", action="store_true")
    support = commands.add_parser(
        "requirement-support-saved", help="Paired requirement support check."
    )
    support.add_argument("--candidates", type=Path, required=True)
    support.add_argument("--source-dir", type=Path, required=True)
    support.add_argument("--output-dir", type=Path, required=True)
    support.add_argument("--confirm-live-api", action="store_true")
    support.add_argument("--span-references", action="store_true")
    facets = commands.add_parser(
        "facet-selection-saved", help="Replay facet family packing offline."
    )
    facets.add_argument("--candidates", type=Path, required=True)
    facets.add_argument("--source-dir", type=Path, required=True)
    facets.add_argument("--output-dir", type=Path, required=True)
    oracle = commands.add_parser("retrieval-oracle", help="Offline bounded top-five diagnostic.")
    oracle.add_argument("--candidates", type=Path, required=True)
    oracle.add_argument("--source-dir", type=Path, required=True)
    oracle.add_argument("--output-dir", type=Path, required=True)
    oracle.add_argument("--max-subsets", type=int, default=5000)
    classifier = commands.add_parser(
        "cross-encoder-saved", help="Paired Vietnamese scorer ablation."
    )
    classifier.add_argument("--candidates", type=Path, required=True)
    classifier.add_argument("--source-dir", type=Path, required=True)
    classifier.add_argument("--output-dir", type=Path, required=True)
    classifier.add_argument("--confirm-live-api", action="store_true")
    classifier_smoke = commands.add_parser("cross-encoder-smoke", help="Synthetic host checks.")
    classifier_smoke.add_argument("--output", type=Path, required=True)
    classifier_smoke.add_argument("--confirm-live-api", action="store_true")
    rerank = commands.add_parser("evidence-rerank-saved", help="Rerank saved contexts bằng Qwen.")
    rerank.add_argument("--candidates", type=Path, required=True)
    rerank.add_argument("--source-dir", type=Path, required=True)
    rerank.add_argument("--output-dir", type=Path, required=True)
    rerank.add_argument("--confirm-live-api", action="store_true")
    rerank.add_argument("--max-new-inputs", type=int)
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
    diagnostic = commands.add_parser("diagnostic-v5", help="Smoke v5 đã duyệt, capped/no resume.")
    diagnostic.add_argument("--baseline-root", type=Path, required=True)
    diagnostic.add_argument("--protocol-dir", type=Path, required=True)
    diagnostic.add_argument("--output-dir", type=Path, required=True)
    diagnostic.add_argument("--confirm-live-api", action="store_true")
    continuation = commands.add_parser("diagnostic-v5-continue", help="Chỉ sáu slot ADR0082.")
    continuation.add_argument("--baseline-root", type=Path, required=True)
    continuation.add_argument("--protocol-dir", type=Path, required=True)
    continuation.add_argument("--output-dir", type=Path, required=True)
    continuation.add_argument("--confirm-live-api", action="store_true")
    answers = commands.add_parser(
        "answer-comparison", help="Đo full answer ba nhánh với gate chung."
    )
    answers.add_argument("--candidates", type=Path, required=True)
    answers.add_argument("--output-dir", type=Path, required=True)
    answers.add_argument("--env-file", type=Path)
    answers.add_argument("--confirm-live-api", action="store_true")
    answers.add_argument("--include-non-grounded", action="store_true")
    answers.add_argument("--defer-judging", action="store_true")
    saved_answers = commands.add_parser(
        "answer-judge-consistent", help="Chấm saved full answers nhất quán, chỉ gọi judge."
    )
    saved_answers.add_argument("--source-dir", type=Path, required=True)
    saved_answers.add_argument("--output-dir", type=Path, required=True)
    saved_answers.add_argument("--env-file", type=Path)
    saved_answers.add_argument("--confirm-live-api", action="store_true")
    rescore = commands.add_parser(
        "retrieval-rescore", help="Chấm lại saved contexts, không gọi LLM."
    )
    rescore.add_argument(
        "--candidates",
        type=Path,
        default=Path("output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json"),
    )
    rescore.add_argument("--hybrid-artifact", type=Path, required=True)
    rescore.add_argument("--comparison-dir", type=Path, required=True)
    rescore.add_argument("--output-dir", type=Path, required=True)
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
    if args.command == "diagnostic-v5-continue":
        if not args.confirm_live_api:
            raise SystemExit("Cần --confirm-live-api và continuation ADR0082.")
        import os

        from dotenv import load_dotenv

        from edu_law_eval.diagnostic_continuation import (
            run_smoke_continuation,
            validate_continuation,
        )

        protocol = repository_root / args.protocol_dir
        validate_continuation(repository_root, protocol)
        load_dotenv(repository_root / ".env", override=False)
        continuation_report = asyncio.run(run_smoke_continuation(
            repository_root=repository_root, baseline_root=args.baseline_root,
            protocol_dir=protocol, output_dir=repository_root / args.output_dir,
            environment=os.environ, confirm_live_api=True,
        ))
        print(f"Segmented v5 smoke: {continuation_report['gate']}; "
              f"pairs={continuation_report['completedPairs']}/10; "
              f"physicalCalls={continuation_report['physicalCalls']}; no reset/judge")
        return
    if args.command == "diagnostic-v5":
        if not args.confirm_live_api:
            raise SystemExit("Cần --confirm-live-api cho protocol v5 đã duyệt.")
        import os

        from dotenv import load_dotenv

        from edu_law_eval.diagnostic_protocol import run_v5_diagnostic, validate_v5_protocol
        from edu_law_eval.diagnostic_web import run_web_smoke

        protocol = repository_root / args.protocol_dir
        validate_v5_protocol(repository_root, protocol)
        load_dotenv(repository_root / ".env", override=False)
        v5_report = asyncio.run(run_v5_diagnostic(
            repository_root=repository_root, baseline_root=args.baseline_root,
            protocol_dir=protocol, output_dir=repository_root / args.output_dir,
            environment=os.environ, confirm_live_api=True, batch="SMOKE", web_case=run_web_smoke,
        ))
        print(f"Diagnostic v5: {v5_report['gate']}; "
              f"pairs={v5_report['completedPairs']}/{v5_report['expectedPairs']}; "
              f"physicalCalls={v5_report['physicalCalls']}; judge NOT_SCORED")
        return
    if args.command == 'judge-checklist-prepare':
        from edu_law_rag.workflow.runtime import bookrag_sources

        from edu_law_eval.calibration_freeze import prepare_reference_checklists

        prepare_reference_checklists(repository_root=repository_root,
            frozen_dir=repository_root / args.frozen_dir, recipe_path=repository_root / args.recipe,
            output_path=repository_root / args.output, sources=bookrag_sources(repository_root),
            overrides_path=(repository_root / args.case_overrides
                            if args.case_overrides is not None else None))
        print('Reference checklists prepared; providerCalls=0')
        return
    if args.command.startswith('requirements-controls-'):
        import json

        from edu_law_rag.retrieval.sources import CitationMetadata
        from edu_law_rag.workflow.runtime import bookrag_sources

        from edu_law_eval.calibration_freeze import _file
        from edu_law_eval.requirements_controls import (
            ControlSources,
            freeze_requirement_controls,
            prepare_requirement_controls,
            run_requirement_controls,
            validate_requirement_controls,
        )

        if args.command == 'requirements-controls-run' and not args.confirm_live_api:
            raise ValueError('Controls require --confirm-live-api')
        canonical = bookrag_sources(repository_root)
        if args.command == 'requirements-controls-prepare':
            asyncio.run(prepare_requirement_controls(repository_root=repository_root,
                recipe_path=repository_root / args.recipe,
                output_path=repository_root / args.output,
                sources=canonical))
            print('Offline controls prepared; providerCalls=0')
            return
        fixture_path = args.synthetic_sources
        fixtures = tuple(CitationMetadata.model_validate(row) for row in json.loads(
            _file(repository_root.resolve(), repository_root / fixture_path).read_text(
                encoding='utf8')
        )) if fixture_path is not None else ()
        control_sources = ControlSources(canonical, fixtures)
        if args.command == 'requirements-controls-freeze':
            freeze_requirement_controls(repository_root=repository_root,
                original_path=repository_root / args.original,
                fresh_path=repository_root / args.fresh,
                output_dir=repository_root / args.output_dir, sources=control_sources)
            print('Both control batches frozen; providerCalls=0')
            return
        frozen_dir = repository_root / args.frozen_dir
        validate_requirement_controls(repository_root, frozen_dir, control_sources)
        import os

        from dotenv import load_dotenv
        from edu_law_rag.providers.query_factory import build_query_providers
        from edu_law_rag.providers.workflow import AsyncChatAdapter

        load_dotenv(repository_root / '.env', override=False)
        if os.environ.get('WORKFLOW_LLM_PROVIDER') != 'EMPIRIOLABS':
            raise ValueError('T109 controls require EmpirioLabs')
        with build_query_providers(os.environ) as providers:
            control_report = asyncio.run(run_requirement_controls(
                repository_root=repository_root,
                frozen_dir=frozen_dir, output_dir=repository_root / args.output_dir,
                provider=AsyncChatAdapter(providers.fast), sources=control_sources,
                batch=args.batch,
                confirm_live_api=True,
                previous_report_path=(repository_root / args.previous_report
                    if args.previous_report is not None else None)))
        print(f"Controls: {control_report['gate']}; "
              f"providerCalls={control_report['providerCalls']}")
        return
    if args.command.startswith("benchmark-v2-"):
        from edu_law_eval.benchmark_v2 import run_benchmark_v2_command

        print(run_benchmark_v2_command(args.command, vars(args), repository_root=repository_root))
        return
    if args.command == "benchmark-qc":
        from edu_law_eval.benchmark_review import prepare_benchmark_qc

        manifest = prepare_benchmark_qc(
            repository_root=repository_root, candidate_path=args.candidates,
            schema_path=args.schema, clean_tree_path=args.tree, standards_path=args.standards,
            protocol_path=args.protocol, output_dir=args.output_dir,
            prior_paths=args.prior_inputs, usage_path=args.usage_ledger,
        )
        print(f"QC pending review: {manifest['schemaValidCount']}/{manifest['totalCount']} schema; "
              f"{manifest['evidenceValidCount']}/{manifest['evidenceTotalCount']} evidence; "
              f"{manifest['blockerCount']} blocker issues; no provider calls.")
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
    if args.command == "coverage-calibration":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api required for coverage verification calls")
        import os

        from edu_law_rag.providers.query_factory import build_query_providers
        from edu_law_rag.providers.workflow import AsyncChatAdapter

        from edu_law_eval.coverage_calibration import run_coverage_calibration
        with build_query_providers(os.environ) as providers:
            result = asyncio.run(run_coverage_calibration(
                repository_root=repository_root, dataset_path=args.dataset.resolve(),
                output_dir=args.output_dir.resolve(), provider=AsyncChatAdapter(providers.support),
                provider_settings=providers.support.settings.model_dump(
                    mode="json", exclude={"token"}
                ),
            ))
            print(f"Coverage: gate={result['gate']['passed']}; calls={result['modelCalls']}")
        return
    if args.command == "requirement-support-saved":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api required for requirements/support calls")
        import os

        from edu_law_rag.providers.query_factory import build_query_providers
        from edu_law_rag.providers.workflow import AsyncChatAdapter

        from edu_law_eval.saved_requirement_support import run_saved_requirement_support
        with build_query_providers(os.environ) as providers:
            support_settings = {
                "planner": providers.planner.settings.model_dump(mode="json", exclude={"token"}),
                "support": providers.support.settings.model_dump(mode="json", exclude={"token"}),
            }
            result = asyncio.run(run_saved_requirement_support(
                repository_root=repository_root, candidate_path=args.candidates.resolve(),
                source_dir=args.source_dir.resolve(), output_dir=args.output_dir.resolve(),
                planner_provider=AsyncChatAdapter(providers.planner),
                support_provider=AsyncChatAdapter(providers.support),
                provider_settings=support_settings,
                span_references=args.span_references,
            ))
            print(f"Requirement support: {result['freshGate']}; calls={result['modelCalls']}")
        return
    if args.command == "cross-encoder-smoke":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api required for classifier GPU calls")
        import os

        from edu_law_rag.retrieval.cross_encoder import CrossEncoderClient

        from edu_law_eval.classifier_smoke import run_classifier_smoke
        output = args.output.resolve()
        if not output.is_relative_to(repository_root.resolve()/"tmp"):
            raise ValueError("Smoke output must stay under tmp")
        classifier_client = CrossEncoderClient(os.environ.get("RERANKER_BASE_URL", ""),
                                    os.environ.get("RERANKER_TOKEN", ""))
        try:
            result = asyncio.run(run_classifier_smoke(classifier_client, output))
            print(f"Classifier smoke: {result['status']}")
            if result["status"] != "PASS":
                raise SystemExit(1)
        finally:
            classifier_client.close()
        return
    if args.command == "facet-selection-saved":
        result = run_saved_facet_selection(
            repository_root=repository_root, candidate_path=args.candidates.resolve(),
            source_dir=args.source_dir.resolve(), output_dir=args.output_dir.resolve(),
        )
        print(f"Facet selection: {result['freshGate']}; exact={result['exactReconstructionCount']}")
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
    if args.command == "retrieval-oracle":
        def oracle_path(path: Path) -> Path:
            return path if path.is_absolute() else repository_root / path
        result = run_oracle_diagnostic(repository_root=repository_root,
            candidate_path=oracle_path(args.candidates), source_dir=oracle_path(args.source_dir),
            output_dir=oracle_path(args.output_dir), max_subsets=args.max_subsets)
        print(result["variants"])
        return
    if args.command == "evidence-rerank-saved":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api is required because reranking calls Qwen")
        import os

        from edu_law_rag.providers.remote import RemoteChatClient, RemoteChatSettings
        from edu_law_rag.providers.workflow import AsyncChatAdapter

        settings = RemoteChatSettings.from_mapping(
            dict(os.environ), max_tokens=2048, enable_thinking=False, timeout_seconds=600,
        )
        with RemoteChatClient(settings) as client:
            rerank_report = asyncio.run(run_saved_evidence_reranking(
                repository_root=repository_root,
                candidate_path=args.candidates.resolve(), source_dir=args.source_dir.resolve(),
                output_dir=args.output_dir.resolve(), provider=AsyncChatAdapter(client),
                max_new_inputs=args.max_new_inputs,
            ))
        print(f"Saved rerank: {rerank_report['status']}, "
              f"unique inputs={rerank_report['uniqueModelInputs']}")
        return
    if args.command == "answer-judge-consistent":
        if not args.confirm_live_api:
            raise SystemExit(
                "--confirm-live-api is required because this command calls the judge API"
            )
        judge_report = run_saved_answer_judgment(
            repository_root=repository_root,
            source_dir=repository_root / args.source_dir,
            output_dir=repository_root / args.output_dir,
            env_path=repository_root / args.env_file if args.env_file else None,
        )
        for variant, summary in judge_report["variants"].items():
            print(f"{variant}: {summary['runStatus']}; {summary['postVerifierAnswer']}")
        return
    if args.command == "retrieval-rescore":
        rescore_report = rescore_saved_retrieval(
            repository_root=repository_root,
            candidate_path=repository_root / args.candidates,
            hybrid_artifact=repository_root / args.hybrid_artifact,
            comparison_dir=repository_root / args.comparison_dir,
            output_dir=repository_root / args.output_dir,
        )
        for variant, summary in rescore_report["variants"].items():
            print(f"{variant}: {summary['runStatus']}; final={summary['finalContextRecall']}")
        return
    if args.command == "judge-calibration-prepare":
        from edu_law_eval.judge_calibration import prepare_judge_calibration

        calibration_manifest = prepare_judge_calibration(
            repository_root=repository_root, input_path=repository_root / args.inputs,
            protocol_path=repository_root / args.protocol,
            output_dir=repository_root / args.output_dir,
        )
        print(f"Judge calibration: {calibration_manifest['status']}; "
              f"cases={calibration_manifest['caseCount']}; providerCalls=0")
        return
    if args.command == "judge-calibration-freeze":
        from edu_law_rag.workflow.runtime import bookrag_sources

        from edu_law_eval.calibration_freeze import freeze_calibration_review

        frozen_calibration = freeze_calibration_review(
            repository_root=repository_root, input_dir=repository_root / args.input_dir,
            review_path=repository_root / args.reviews,
            authorization_path=repository_root / args.authorization,
            output_dir=repository_root / args.output_dir, sources=bookrag_sources(repository_root),
            instruction_profile=args.instruction_profile,
            required_claims_path=(repository_root / args.required_claims
                                  if args.required_claims is not None else None),
        )
        print(f"Calibration freeze: {frozen_calibration['status']}; "
              f"humanReviewed={frozen_calibration['humanReviewed']}; providerCalls=0")
        return
    if args.command in ('judge-calibration-confirm', 'judge-witness-calibration-confirm'):
        calibration_profile = ('ANSWER_WITNESS_V3'
            if args.command == 'judge-witness-calibration-confirm' else 'EXPLICIT_FRAMEWORK_V2')
        if not args.confirm_live_api:
            raise ValueError("judge-calibration-confirm requires --confirm-live-api")
        import os

        from dotenv import load_dotenv
        from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
        from edu_law_rag.workflow.runtime import bookrag_sources

        from edu_law_eval.calibration_freeze import validate_frozen_calibration
        from edu_law_eval.judge_calibration_run import run_conditional_judge_calibration
        from edu_law_eval.judge_provider import make_deepseek_judge_settings

        pair_sources = bookrag_sources(repository_root)
        for directory in (args.development_dir, args.confirmation_dir):
            validate_frozen_calibration(
                repository_root=repository_root, frozen_dir=repository_root / directory,
                sources=pair_sources, allow_delegated_ai=args.allow_delegated_ai,
                instruction_profile=calibration_profile,
            )
        load_dotenv(repository_root / ".env", override=False)
        with DeepSeekOpenAIChatClient(make_deepseek_judge_settings(os.environ)) as judge_client:
            pair_report = run_conditional_judge_calibration(
                repository_root=repository_root,
                development_dir=repository_root / args.development_dir,
                confirmation_dir=repository_root / args.confirmation_dir,
                output_dir=repository_root / args.output_dir, provider=judge_client,
                sources=pair_sources, confirm_live_api=True,
                allow_delegated_ai=args.allow_delegated_ai,
                progress=lambda message: print(message, flush=True),
                instruction_profile=calibration_profile,
            )
        print(f"Calibration pair: {pair_report['gate']}; "
              f"confirmation={pair_report['confirmationStatus']}; "
              f"providerCalls={pair_report['totalProviderCalls']}")
        return
    if args.command == "judge-calibration-run":
        if not args.confirm_live_api:
            raise ValueError("judge-calibration-run requires --confirm-live-api")
        import os

        from dotenv import load_dotenv
        from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
        from edu_law_rag.workflow.runtime import bookrag_sources

        from edu_law_eval.calibration_freeze import validate_frozen_calibration
        from edu_law_eval.judge_calibration_run import run_frozen_judge_calibration
        from edu_law_eval.judge_provider import make_deepseek_judge_settings

        calibration_sources = bookrag_sources(repository_root)
        validate_frozen_calibration(
            repository_root=repository_root, frozen_dir=repository_root / args.frozen_dir,
            sources=calibration_sources, allow_delegated_ai=args.allow_delegated_ai,
            instruction_profile=args.instruction_profile,
        )
        load_dotenv(repository_root / ".env", override=False)
        with DeepSeekOpenAIChatClient(make_deepseek_judge_settings(os.environ)) as judge_client:
            calibration_report = run_frozen_judge_calibration(
                repository_root=repository_root, frozen_dir=repository_root / args.frozen_dir,
                output_dir=repository_root / args.output_dir, provider=judge_client,
                sources=calibration_sources, confirm_live_api=True,
                allow_delegated_ai=args.allow_delegated_ai,
                progress=lambda message: print(message, flush=True),
                instruction_profile=args.instruction_profile,
            )
        print(f"Calibration: {calibration_report['gate']}; "
              f"providerCalls={calibration_report['providerCalls']}; "
              f"errors={calibration_report['evaluationErrorCount']}")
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
    if args.command == "answer-comparison":
        if not args.confirm_live_api:
            raise SystemExit("--confirm-live-api is required because this command calls live APIs")
        answer_report = asyncio.run(
            run_answer_comparison(
                repository_root=repository_root,
                candidate_path=repository_root / args.candidates,
                output_dir=repository_root / args.output_dir,
                env_path=repository_root / args.env_file if args.env_file else None,
                include_non_grounded=args.include_non_grounded,
                defer_judging=args.defer_judging,
            )
        )
        for variant, summary in answer_report["variants"].items():
            print(f"{variant}: {summary['runStatus']}; {summary['postVerifierAnswer']}")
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
