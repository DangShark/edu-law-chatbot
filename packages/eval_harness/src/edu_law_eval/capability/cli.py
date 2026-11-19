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

DEFAULT_COMMITMENT = Path("data/benchmarks/capability-v1.commitment.json")
DEFAULT_TREE = Path("data/processed/clean-tree-v1-2.json")


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--dataset", type=Path, required=True,
                        help="bản khóa ngoài repo: capability-v1-300.json hoặc "
                             "test-v1-200.json (chọn qua --commitment)")
    parser.add_argument("--commitment", type=Path, default=DEFAULT_COMMITMENT)
    parser.add_argument("--run", type=Path, action="append", required=True,
                        help="thư mục run (run-manifest.json + records.jsonl); "
                             "lặp cho mỗi hệ thống")
    _case_ids(parser)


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
    _case_ids(arm)
    probe = commands.add_parser(
        "probe-hierarchical",
        help="Chỉ truy xuất ép Hierarchical: ngữ cảnh trả lời + căn cứ, không sinh, không judge.")
    probe.add_argument("--dataset", type=Path, required=True)
    probe.add_argument("--commitment", type=Path, default=DEFAULT_COMMITMENT)
    probe.add_argument("--output", type=Path, required=True)
    probe.add_argument("--repository-root", type=Path, default=Path("."))
    probe.add_argument("--live", action="store_true")
    probe.add_argument("--qwen-cap", type=int, default=0,
                       help="trần số call Qwen của lượt, tính cả các lượt đã ghi")
    probe.add_argument("--parallel", type=int, default=4)
    probe.add_argument("--set", action="append", default=[], metavar="ADAPTIVE_KEY=VALUE",
                       help="đổi một khóa profile cho thí nghiệm (ghi vào config hash)")
    _case_ids(probe)
    select = commands.add_parser(
        "replay-evidence-set",
        help="Phát lại riêng bước Qwen chọn căn cứ trên gói của một probe (1 call/câu).")
    select.add_argument("--dataset", type=Path, required=True)
    select.add_argument("--commitment", type=Path, default=DEFAULT_COMMITMENT)
    select.add_argument("--probe", type=Path, required=True)
    select.add_argument("--profile", required=True,
                        choices=["QWEN_V2"])
    select.add_argument("--output", type=Path, required=True)
    select.add_argument("--repository-root", type=Path, default=Path("."))
    select.add_argument("--live", action="store_true")
    select.add_argument("--qwen-cap", type=int, default=0)
    select.add_argument("--parallel", type=int, default=4)
    _case_ids(select)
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

    benchmark = load_committed_benchmark(args.dataset, args.commitment)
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
        from dotenv import load_dotenv

        load_dotenv(args.repository_root / ".env", override=False)  # never printed
        receipt = asyncio.run(run_adaptive_arm(
            args.repository_root.resolve(), benchmark, SystemId(args.system), args.output,
            qwen_cap=args.qwen_cap, base_environment=dict(os.environ)))
        print(json.dumps(receipt, ensure_ascii=False))
        return 0 if receipt["complete"] else 2
    if args.command == "probe-hierarchical":
        if not args.live or args.qwen_cap <= 0:
            parser.error("probe-hierarchical cần --live và --qwen-cap > 0")
        from dotenv import load_dotenv

        from edu_law_eval.capability.retrieval_probe import run_hierarchical_probe

        load_dotenv(args.repository_root / ".env", override=False)  # never printed
        overrides = dict(item.split("=", 1) for item in args.set)
        receipt = asyncio.run(run_hierarchical_probe(
            args.repository_root.resolve(), benchmark, args.output, qwen_cap=args.qwen_cap,
            base_environment=dict(os.environ), parallel=args.parallel, overrides=overrides))
        print(json.dumps(receipt, ensure_ascii=False))
        return 0 if receipt["complete"] else 2
    if args.command == "replay-evidence-set":
        if not args.live or args.qwen_cap <= 0:
            parser.error("replay-evidence-set cần --live và --qwen-cap > 0")
        from dotenv import load_dotenv

        from edu_law_eval.capability.selection_replay import run_selection_replay

        load_dotenv(args.repository_root / ".env", override=False)  # never printed
        receipt = asyncio.run(run_selection_replay(
            args.repository_root.resolve(), benchmark, args.probe, args.output,
            profile=args.profile, qwen_cap=args.qwen_cap, base_environment=dict(os.environ),
            parallel=args.parallel))
        print(json.dumps(receipt, ensure_ascii=False))
        return 0 if not receipt["capReached"] else 2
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
