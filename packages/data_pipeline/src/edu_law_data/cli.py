from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from dotenv import load_dotenv

from edu_law_data.candidates import build_tree_candidates
from edu_law_data.pipeline import prepare_markdown
from edu_law_data.review_assistance import (
    ConservativeOfflineAdjudicator,
    QwenReviewAdjudicator,
    ReviewAdjudicator,
    ReviewSuggestionResponseError,
    run_review_suggestions,
)
from edu_law_data.suspicion_audit import (
    QwenAuditSettings,
    QwenSuspicionAuditor,
    SuspicionAuditRequestError,
    SuspicionAuditResponseError,
    SuspicionAuditSettingsError,
)
from edu_law_data.tree_audit_workflow import (
    ReviewGateError,
    build_tree_audit_manifest,
    prepare_human_review,
    publish_clean_tree,
    run_tree_audit,
)
from edu_law_data.vlm import QwenVlmClient, QwenVlmSettings, VlmConfigurationError
from edu_law_data.vlm_batch import load_vlm_queue, process_vlm_queue, select_review_required


def _configure_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edu-law",
        description="Pipeline dữ liệu cho chatbot quy chế đào tạo đại học.",
    )
    commands = parser.add_subparsers(dest="area", required=True)
    data = commands.add_parser("data", help="Chuẩn bị dữ liệu Markdown và VLM.")
    data_commands = data.add_subparsers(dest="data_command", required=True)

    prepare = data_commands.add_parser(
        "prepare-markdown",
        help="Trích xuất PDF text, ánh xạ bản hỗ trợ và tạo hàng đợi trang scan.",
    )
    prepare.add_argument("--repo-root", type=Path, default=Path("."))
    prepare.add_argument("--config", type=Path, default=Path("configs/data/corpus.yaml"))
    prepare.add_argument("--output", type=Path, default=Path("data/interim_markdown"))
    prepare.add_argument("--dpi", type=int, default=300)
    prepare.add_argument(
        "--no-render-vlm",
        action="store_true",
        help="Chỉ tạo manifest; không render ảnh cho các trang cần VLM.",
    )

    extract = data_commands.add_parser(
        "vlm-extract",
        help="Gửi các ảnh trong hàng đợi tới Qwen-VL; có thể chạy tiếp tục.",
    )
    extract.add_argument("--repo-root", type=Path, default=Path("."))
    extract.add_argument("--output", type=Path, default=Path("data/interim_markdown"))
    extract.add_argument("--queue", type=Path)
    extract.add_argument("--env-file", type=Path, default=Path(".env"))
    extract.add_argument("--limit", type=int)
    extract.add_argument("--overwrite", action="store_true")
    extract.add_argument(
        "--review-only",
        action="store_true",
        help="Chỉ gọi lại các trang hiện có marker [KHÔNG ĐỌC ĐƯỢC].",
    )
    tree = data_commands.add_parser(
        "build-tree-candidates",
        help="Phân đoạn Markdown và tạo candidate Tree chưa kiểm duyệt.",
    )
    tree.add_argument("--repo-root", type=Path, default=Path("."))
    tree.add_argument("--input", type=Path, default=Path("data/interim_markdown"))
    tree.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/interim_markdown/tree_candidates/candidate-tree.json"),
    )
    tree.add_argument(
        "--report",
        type=Path,
        default=Path("data/interim_markdown/reports/tree-candidate-validation.json"),
    )

    prepare_audit = data_commands.add_parser(
        "prepare-tree-audit",
        help="Kiểm tra candidate Tree và tạo manifest audit offline.",
    )
    prepare_audit.add_argument("--repo-root", type=Path, default=Path("."))
    prepare_audit.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/interim_markdown/tree_candidates/candidate-tree.json"),
    )
    prepare_audit.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/audit-manifest.json"),
    )
    prepare_audit.add_argument("--sibling-radius", type=int, default=1)
    prepare_audit.add_argument("--max-children", type=int, default=4)
    prepare_audit.add_argument("--sample-per-stratum", type=int, default=1)

    audit = data_commands.add_parser(
        "audit-tree-candidates",
        help="Gọi Qwen text LLM để audit Tree theo lô có thể chạy tiếp.",
    )
    audit.add_argument("--repo-root", type=Path, default=Path("."))
    audit.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/interim_markdown/tree_candidates/candidate-tree.json"),
    )
    audit.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/audit-manifest.json"),
    )
    audit.add_argument(
        "--report",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/audit-report.json"),
    )
    audit.add_argument("--env-file", type=Path, default=Path(".env"))
    audit.add_argument("--limit", type=int)

    review = data_commands.add_parser(
        "prepare-tree-review",
        help="Tạo biểu mẫu human review sau khi audit hoàn tất.",
    )
    review.add_argument("--repo-root", type=Path, default=Path("."))
    review.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/interim_markdown/tree_candidates/candidate-tree.json"),
    )
    review.add_argument(
        "--audit",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/audit-report.json"),
    )
    review.add_argument(
        "--review",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/human-review.json"),
    )

    suggest_review = data_commands.add_parser(
        "suggest-tree-review",
        help="Gọi Qwen để tạo gợi ý review độc lập; không sửa human-review.json.",
    )
    suggest_review.add_argument("--repo-root", type=Path, default=Path("."))
    suggest_review.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/interim_markdown/tree_candidates/candidate-tree.json"),
    )
    suggest_review.add_argument(
        "--audit",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/audit-report.json"),
    )
    suggest_review.add_argument(
        "--human-review",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/human-review.json"),
    )
    suggest_review.add_argument(
        "--output",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/review-suggestions.json"),
    )
    suggest_review.add_argument("--env-file", type=Path, default=Path(".env"))
    suggest_review.add_argument("--limit", type=int)
    suggest_review.add_argument(
        "--offline-conservative",
        action="store_true",
        help="Không gọi API; chỉ bác false positive chắc chắn và đẩy ca mơ hồ cho người duyệt.",
    )

    correct = data_commands.add_parser(
        "correct-clean-tree",
        help="Sửa lỗi trích xuất của clean Tree theo trang PDF canonical (ghi phiên bản mới).",
    )
    correct.add_argument("--repo-root", type=Path, default=Path("."))
    correct.add_argument("--tree", type=Path, default=Path("data/processed/clean-tree-v1-2.json"))
    correct.add_argument("--corrections", type=Path, required=True)
    correct.add_argument("--output", type=Path, required=True)
    correct.add_argument("--report", type=Path, required=True)
    publish = data_commands.add_parser(
        "publish-clean-tree",
        help="Publish clean Tree sau khi mọi gate được phê duyệt.",
    )
    publish.add_argument("--repo-root", type=Path, default=Path("."))
    publish.add_argument(
        "--candidate",
        type=Path,
        default=Path("data/interim_markdown/tree_candidates/candidate-tree.json"),
    )
    publish.add_argument(
        "--audit",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/audit-report.json"),
    )
    publish.add_argument(
        "--review",
        type=Path,
        default=Path("data/interim_markdown/tree_audit/human-review.json"),
    )
    publish.add_argument(
        "--output", type=Path, default=Path("output/archives/legacy-processed/clean-tree.json")
    )
    publish.add_argument(
        "--quality-report",
        type=Path,
        default=Path("data/reports/clean-tree-quality.json"),
    )
    return parser


def _under_root(path: Path, repo_root: Path) -> Path:
    return path if path.is_absolute() else repo_root / path


def run(argv: Sequence[str] | None = None) -> int:
    _configure_utf8_console()
    args = build_parser().parse_args(argv)
    repo_root = args.repo_root.resolve()

    if args.data_command == "prepare-markdown":
        output_dir = _under_root(args.output, repo_root).resolve()
        config_path = _under_root(args.config, repo_root).resolve()
        prepare_report = prepare_markdown(
            repo_root=repo_root,
            config_path=config_path,
            output_dir=output_dir,
            render_vlm_images=not args.no_render_vlm,
            render_dpi=args.dpi,
        )
        print(prepare_report.model_dump_json(indent=2))
        return 0

    if args.data_command == "build-tree-candidates":
        candidate_path = _under_root(args.candidate, repo_root).resolve()
        report_path = _under_root(args.report, repo_root).resolve()
        dataset = build_tree_candidates(
            interim_dir=_under_root(args.input, repo_root).resolve(),
            candidate_path=candidate_path,
            report_path=report_path,
        )
        print(
            json.dumps(
                {
                    "status": dataset.status,
                    "totalDocuments": len(dataset.documents),
                    "totalNodes": sum(
                        len(document.nodes) for document in dataset.documents
                    ),
                    "candidatePath": str(candidate_path),
                    "reportPath": str(report_path),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.data_command == "prepare-tree-audit":
        manifest_path = _under_root(args.manifest, repo_root).resolve()
        manifest = build_tree_audit_manifest(
            candidate_path=_under_root(args.candidate, repo_root).resolve(),
            manifest_path=manifest_path,
            sibling_radius=args.sibling_radius,
            max_children=args.max_children,
            sample_per_stratum=args.sample_per_stratum,
        )
        print(
            json.dumps(
                {
                    "status": "READY_FOR_LLM_AUDIT",
                    "totalTargets": len(manifest.target_node_ids),
                    "mandatoryReviewNodes": len(manifest.mandatory_review_node_ids),
                    "manifestPath": str(manifest_path),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.data_command == "audit-tree-candidates":
        env_path = _under_root(args.env_file, repo_root)
        load_dotenv(dotenv_path=env_path, override=False)
        try:
            audit_settings = QwenAuditSettings.from_mapping(os.environ)
        except SuspicionAuditSettingsError as exc:
            print(f"Lỗi cấu hình Qwen audit: {exc}", file=sys.stderr)
            return 2
        auditor = QwenSuspicionAuditor(audit_settings)
        try:
            audit_report = run_tree_audit(
                candidate_path=_under_root(args.candidate, repo_root).resolve(),
                manifest_path=_under_root(args.manifest, repo_root).resolve(),
                report_path=_under_root(args.report, repo_root).resolve(),
                auditor=auditor,
                limit=args.limit,
            )
        except (SuspicionAuditRequestError, SuspicionAuditResponseError) as exc:
            print(f"Qwen audit dừng an toàn: {exc}", file=sys.stderr)
            return 3
        finally:
            auditor.close()
        print(audit_report.model_dump_json(indent=2, by_alias=True))
        return 0

    if args.data_command == "prepare-tree-review":
        try:
            human_review = prepare_human_review(
                candidate_path=_under_root(args.candidate, repo_root).resolve(),
                audit_path=_under_root(args.audit, repo_root).resolve(),
                review_path=_under_root(args.review, repo_root).resolve(),
            )
        except ReviewGateError as exc:
            print(f"Chưa thể tạo human review: {exc}", file=sys.stderr)
            return 4
        print(
            json.dumps(
                {
                    "status": human_review.dataset_decision.value,
                    "nodeReviews": len(human_review.node_reviews),
                    "findingReviews": len(human_review.finding_reviews),
                    "reviewPath": str(_under_root(args.review, repo_root).resolve()),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.data_command == "suggest-tree-review":
        qwen_adjudicator: QwenReviewAdjudicator | None = None
        adjudicator: ReviewAdjudicator
        if args.offline_conservative:
            adjudicator = ConservativeOfflineAdjudicator()
        else:
            env_path = _under_root(args.env_file, repo_root)
            load_dotenv(dotenv_path=env_path, override=False)
            try:
                review_settings = QwenAuditSettings.from_mapping(os.environ)
            except SuspicionAuditSettingsError as exc:
                print(f"Lỗi cấu hình Qwen review: {exc}", file=sys.stderr)
                return 2
            qwen_adjudicator = QwenReviewAdjudicator(review_settings)
            adjudicator = qwen_adjudicator
        output_path = _under_root(args.output, repo_root).resolve()
        try:
            suggestion_report = run_review_suggestions(
                candidate_path=_under_root(args.candidate, repo_root).resolve(),
                audit_path=_under_root(args.audit, repo_root).resolve(),
                human_review_path=_under_root(args.human_review, repo_root).resolve(),
                output_path=output_path,
                adjudicator=adjudicator,
                limit=args.limit,
            )
        except (SuspicionAuditRequestError, ReviewSuggestionResponseError) as exc:
            print(f"Qwen review dừng an toàn: {exc}", file=sys.stderr)
            return 3
        finally:
            if qwen_adjudicator is not None:
                qwen_adjudicator.close()
        print(
            json.dumps(
                {
                    "status": "COMPLETED" if suggestion_report.completed else "PARTIAL",
                    "processedNodes": suggestion_report.processed_node_count,
                    "totalReviewNodes": suggestion_report.total_review_nodes,
                    "failedNodes": suggestion_report.failed_node_count,
                    "manualReviewNodes": len(suggestion_report.manual_review_node_ids),
                    "models": suggestion_report.models,
                    "outputPath": str(output_path),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.data_command == "correct-clean-tree":
        from edu_law_data.source_corrections import write_corrected_tree

        correction_report = write_corrected_tree(
            repo_root=repo_root, tree_path=args.tree, corrections_path=args.corrections,
            output_path=args.output, report_path=args.report,
        )
        print(json.dumps({"output": correction_report["output"],
                          "changedNodes": len(correction_report["changedNodes"])},
                         ensure_ascii=False))
        return 0

    if args.data_command == "publish-clean-tree":
        try:
            published = publish_clean_tree(
                candidate_path=_under_root(args.candidate, repo_root).resolve(),
                audit_path=_under_root(args.audit, repo_root).resolve(),
                review_path=_under_root(args.review, repo_root).resolve(),
                output_path=_under_root(args.output, repo_root).resolve(),
                quality_report_path=_under_root(args.quality_report, repo_root).resolve(),
            )
        except ReviewGateError as exc:
            print(f"Publish bị chặn: {exc}", file=sys.stderr)
            return 5
        print(
            json.dumps(
                {
                    "status": published.status,
                    "totalDocuments": len(published.documents),
                    "totalNodes": sum(
                        len(document.nodes) for document in published.documents
                    ),
                    "outputPath": str(_under_root(args.output, repo_root).resolve()),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    output_dir = _under_root(args.output, repo_root).resolve()
    env_path = _under_root(args.env_file, repo_root)
    load_dotenv(dotenv_path=env_path, override=False)
    try:
        settings = QwenVlmSettings.from_mapping(os.environ)
    except VlmConfigurationError as exc:
        print(f"Lỗi cấu hình VLM: {exc}", file=sys.stderr)
        return 2

    queue_path = (
        _under_root(args.queue, repo_root)
        if args.queue is not None
        else output_dir / "manifests/vlm-queue.json"
    )
    queue = load_vlm_queue(queue_path)
    if args.review_only:
        queue = select_review_required(output_dir=output_dir, queue=queue)
    client = QwenVlmClient(settings)
    try:
        batch_report = process_vlm_queue(
            output_dir=output_dir,
            queue=queue,
            client=client,
            limit=args.limit,
            overwrite=args.overwrite or args.review_only,
        )
    finally:
        client.close()
    print(batch_report.model_dump_json(indent=2))
    return 0


def main() -> None:
    raise SystemExit(run())
