"""CLI: ``python -m edu_law_eval.capability.cli {validate,score}``.

``validate`` checks run directories against the contract with no calls. ``score`` replays
the judge journal (0 calls) unless ``--live`` is given; ``--live`` needs ``--judge-cap``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import JsonChatProvider
from edu_law_rag.retrieval.sources import SourceResolver

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.behavior_judge import MeaningJudge
from edu_law_eval.capability.adaptive_adapter import ADAPTIVE_SYSTEMS, run_adaptive_arm
from edu_law_eval.capability.answer_scoring import (
    A0_CLOSED_LIST_MEANING_SYSTEM,
    T9_MEANING_SYSTEM,
    CaseScorer,
    required_claims,
)
from edu_law_eval.capability.dataset import load_committed_benchmark
from edu_law_eval.capability.judge_journal import JournalingProvider
from edu_law_eval.capability.merge import merge_runs
from edu_law_eval.capability.pipeline import ANSWER_JUDGE_PROFILE, score_runs, write_outputs
from edu_law_eval.capability.run_contract import MAX_CONTEXT_BYTES, SystemId, load_run
from edu_law_eval.capability.subset import load_subset, select_subset, subset_counts, write_subset
from edu_law_eval.capability.tree_index import TreeIndex

# F54.1 (user 19/11/2026): test-v2 is the official benchmark; capability-v1's commitment is archived
# in D:/KLTN/data-archive-20261119 and is passed explicitly to re-score its old runs.
DEFAULT_COMMITMENT = Path("data/benchmarks/test-v2.commitment.json")
DEFAULT_TREE = Path("data/processed/clean-tree-v1-2.json")


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--dataset", type=Path, required=True,
                        help="bộ câu đã khóa; mặc định cam kết test-v2 "
                             "(data/benchmarks/test-v2-200.json), bộ khác chọn qua --commitment")
    parser.add_argument("--commitment", type=Path, default=DEFAULT_COMMITMENT)
    parser.add_argument("--run", type=Path, action="append", required=True,
                        help="thư mục run (run-manifest.json + records.jsonl); "
                             "lặp cho mỗi hệ thống")
    _case_ids(parser)
    parser.add_argument("--errata", type=Path,
                        help="file errata của bộ held-out đã khóa: chỉ sửa gold, giữ nguyên "
                             "câu hỏi; run làm trên bản khóa vẫn hợp lệ")


def _case_ids(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--case-ids", type=Path,
                        help="file subset (lệnh `subset`): chỉ chạy/chấm các câu trong đó")


def _live_provider(root: Path) -> tuple[JsonChatProvider, Mapping[str, Any]]:
    from dotenv import load_dotenv
    from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient

    from edu_law_eval.judge_provider import make_deepseek_judge_settings

    load_dotenv(root / ".env", override=False)  # credentials are never printed
    settings = make_deepseek_judge_settings(os.environ)  # the pinned ADR-0119 judge
    manifest = {"provider": "DEEPSEEK_API", "model": settings.model,
                "temperature": settings.temperature, "maxTokens": settings.max_tokens}
    return DeepSeekOpenAIChatClient(settings), manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.capability.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    _common(commands.add_parser("validate", help="Kiểm run theo contract, 0 call."))
    score = commands.add_parser("score", help="Chấm; mặc định chỉ phát lại journal judge.")
    _common(score)
    score.add_argument("--output", type=Path, required=True)
    score.add_argument("--tree", type=Path, default=DEFAULT_TREE)
    score.add_argument("--repository-root", type=Path, default=Path("."))
    score.add_argument("--live", action="store_true", help="cho phép gọi judge DeepSeek")
    score.add_argument("--judge-cap", type=int, default=0,
                       help="trần số lượt gọi judge, tính cả các lượt đã ghi trong journal")
    arm = commands.add_parser(
        "run-adaptive", help="Chạy Adaptive hoặc một arm ép nhánh (gọi Qwen, cần --live).")
    arm.add_argument("--dataset", type=Path, required=True)
    arm.add_argument("--commitment", type=Path, default=DEFAULT_COMMITMENT)
    arm.add_argument("--system", required=True,
                     choices=[s.value for s in ADAPTIVE_SYSTEMS])
    arm.add_argument("--output", type=Path, required=True)
    arm.add_argument("--repository-root", type=Path, default=Path("."))
    arm.add_argument("--live", action="store_true")
    arm.add_argument("--qwen-cap", type=int, default=0,
                     help="trần số call Qwen của arm, tính cả các lượt đã ghi")
    arm.add_argument("--parallel", type=int, default=1,
                     help="số câu chạy cùng lúc (mặc định 1: lần lượt từng câu)")
    _case_ids(arm)
    join = commands.add_parser(
        "merge-runs", help="Ghép các run cùng hệ thống (mỗi run một phần bộ đề) thành một, 0 call.")
    _common(join)
    join.add_argument("--output", type=Path, required=True)
    join.add_argument("--accept-config-difference", metavar="REASON",
                      help="ghép dù configSha256 các phần khác nhau; lý do ghi vào mergeNote")
    draw = commands.add_parser("subset", help="Chọn tất định một tập con phân tầng, 0 call.")
    draw.add_argument("--dataset", type=Path, required=True)
    draw.add_argument("--commitment", type=Path, default=DEFAULT_COMMITMENT)
    draw.add_argument("--size", type=int, required=True)
    draw.add_argument("--trials", type=int, default=2000)
    draw.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    benchmark = load_committed_benchmark(args.dataset, args.commitment,
                                         getattr(args, "errata", None))
    if args.command == "subset":
        subset = select_subset(benchmark, args.size, trials=args.trials)
        digest = write_subset(args.output, subset)
        chosen = load_subset(args.output, benchmark)
        print(json.dumps({"output": str(args.output), "sha256": digest, "seed": subset.seed,
                          "gap": subset.gap, "counts": subset_counts(chosen)},
                         ensure_ascii=False))
        return 0
    if args.case_ids:
        benchmark = load_subset(args.case_ids, benchmark)
    if args.command == "merge-runs":
        print(json.dumps(merge_runs(args.run, benchmark, args.output,
                                    accept_config_difference=args.accept_config_difference),
                         ensure_ascii=False))
        return 0
    if args.command == "run-adaptive":
        if not args.live or args.qwen_cap <= 0:
            parser.error("run-adaptive cần --live và --qwen-cap > 0")
        if args.parallel < 1:
            parser.error("--parallel phải >= 1")
        from dotenv import load_dotenv

        load_dotenv(args.repository_root / ".env", override=False)  # never printed
        receipt = asyncio.run(run_adaptive_arm(
            args.repository_root.resolve(), benchmark, SystemId(args.system), args.output,
            qwen_cap=args.qwen_cap, base_environment=dict(os.environ), parallel=args.parallel))
        print(json.dumps(receipt, ensure_ascii=False))
        return 0 if receipt["complete"] else 2
    runs = [load_run(directory, benchmark) for directory in args.run]
    if args.command == "validate":
        for run in runs:
            types = Counter(r.response_type.value for r in run.records)
            over = sum(1 for r in run.records if r.context_bytes > MAX_CONTEXT_BYTES)
            print(json.dumps({"system": run.manifest.system.value, "runId": run.manifest.run_id,
                              "records": len(run.records), "responseTypes": dict(types),
                              "overBudget": over}, ensure_ascii=False))
        return 0
    if args.live and args.judge_cap <= 0:
        parser.error("--live cần --judge-cap > 0")
    live, manifest = (_live_provider(args.repository_root) if args.live
                      else (None, {"provider": "REPLAY_ONLY"}))
    args.output.mkdir(parents=True, exist_ok=True)
    provider = JournalingProvider(live, args.output / "judge-journal.jsonl", args.judge_cap)
    tree = TreeIndex(args.tree)
    sources = SourceResolver(clean_tree_path=args.tree, repository_root=args.repository_root)
    scorer = CaseScorer(
        answer_judge=AnswerJudge(provider, sources, instruction_profile=ANSWER_JUDGE_PROFILE,
                                 required_claims=required_claims(benchmark)),
        meaning_judge=MeaningJudge(provider, system=T9_MEANING_SYSTEM), tree=tree,
        sources=sources,
        closed_list_meaning_judge=MeaningJudge(provider, system=A0_CLOSED_LIST_MEANING_SYSTEM))
    result = score_runs(benchmark, runs, scorer,
                        progress=lambda message: print(message, file=sys.stderr, flush=True))
    write_outputs(args.output, benchmark, runs, result, judge_manifest=manifest,
                  tree_sha256=tree.sha256, judge_calls=provider.calls)
    print(json.dumps({"output": str(args.output), "judgeCalls": provider.calls,
                      "judgeFailed": result.judge_failed, "capReached": result.cap_reached},
                     ensure_ascii=False))
    return 2 if result.cap_reached or result.judge_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
