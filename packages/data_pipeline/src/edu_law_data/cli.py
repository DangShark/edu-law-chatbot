from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from dotenv import load_dotenv

from edu_law_data.pipeline import prepare_markdown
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
    return parser


def _under_root(path: Path, repo_root: Path) -> Path:
    return path if path.is_absolute() else repo_root / path


def run(argv: Sequence[str] | None = None) -> int:
    _configure_utf8_console()
    args = build_parser().parse_args(argv)
    repo_root = args.repo_root.resolve()
    output_dir = _under_root(args.output, repo_root).resolve()

    if args.data_command == "prepare-markdown":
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
