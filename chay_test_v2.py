"""Chạy test-v2 trên hệ thống đang phục vụ rồi chấm bằng LLM judge, bằng một lệnh trong terminal.

Cách chạy (ở thư mục gốc repo):
  uv run python chay_test_v2.py                      HHRAG (AdaptiveRAG), đủ 200 câu
  uv run python chay_test_v2.py hybrid               HybridRAG (luôn đi nhánh Hybrid)
  uv run python chay_test_v2.py hierarchical         HierarchicalRAG (luôn đi nhánh Hierarchical)
  uv run python chay_test_v2.py hhrag --so-cau 10    chỉ 10 câu, để demo nhanh

Các bước (F69, user 10/12/2026):
  1. Kiểm cấu hình trong .env (Qwen EmpirioLabs, judge DeepSeek, profile phục vụ), không gọi mạng.
  2. Chạy hệ thống trên 200 câu test-v2 (bộ đã khóa data/benchmarks/test-v2-200.json), lưu từng
     câu trả lời.
  3. Chấm bằng LLM judge DeepSeek, cùng cách chấm với các lần chạy chính thức (score --live,
     không errata).
  4. In và lưu tóm tắt KET-QUA.md.

Kết quả nằm trong output/test-v2-demo/<thời điểm>-<hệ thống>/:
  chay/   run-manifest.json, records.jsonl (câu trả lời), progress.jsonl, qwen-calls.jsonl
  diem/   case-scores.jsonl (điểm từng câu), report.md, report.json, judge-journal.jsonl
  KET-QUA.md, chay.log, cham.log, cau-hinh.json

Tùy chọn:
  hhrag | hybrid | hierarchical   hệ thống cần chạy (mặc định hhrag)
  --so-cau N         chỉ chạy N câu, chọn tất định, phân tầng theo topology (lệnh `subset`)
  --song-song N      số câu chạy cùng lúc (mặc định 3, như các lần chạy chính thức)
  --tiep-tuc THU_MUC chạy tiếp một lần bị ngắt (câu đang chạy dở lúc ngắt được ghi lỗi
                     INTERRUPTED, như quy ước của eval harness)

200 câu AdaptiveRAG mất khoảng 2 giờ (3 câu cùng lúc), gọi Qwen khoảng 1.500 lần và DeepSeek
khoảng 200 lần. File này chỉ điều phối: chạy và chấm là các lệnh của edu_law_eval.capability.cli.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "data/benchmarks/test-v2-200.json"
COMMITMENT = ROOT / "data/benchmarks/test-v2.commitment.json"
OUTPUT = ROOT / "output/test-v2-demo"
TOTAL_CASES = 200
# Qwen calls allowed per case: the caps of the final passes (2200, 1400, 3200 for 200 cases).
SYSTEMS = {"ADAPTIVE": 11, "FORCED_HYBRID": 7, "FORCED_HIERARCHICAL": 16}
NAMES = {"ADAPTIVE": "HHRAG (AdaptiveRAG)", "FORCED_HYBRID": "HybridRAG",
         "FORCED_HIERARCHICAL": "HierarchicalRAG"}
# The short names typed on the command line (the web shows the served system as HHRAG).
ALIASES = {"hhrag": "ADAPTIVE", "hybrid": "FORCED_HYBRID", "hierarchical": "FORCED_HIERARCHICAL"}


def _in_project_environment() -> bool:
    return Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()


def _relaunch_in_project_environment() -> int:
    """`python chay_test_v2.py` starts the system Python; the project runs in its uv environment."""
    uv = shutil.which("uv")
    if uv is None:
        print("Không tìm thấy lệnh `uv`. Cài uv (https://docs.astral.sh/uv/) rồi chạy lại.")
        return 1
    script = str(Path(__file__).resolve())
    return subprocess.call([uv, "run", "--project", str(ROOT), "python", script, *sys.argv[1:]],
                           cwd=ROOT)


def _say(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def _lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _minutes(seconds: float) -> str:
    whole = int(seconds)
    if whole >= 3600:
        return f"{whole // 3600} giờ {whole % 3600 // 60:02d} phút"
    return f"{whole // 60} phút"


def _cli(*arguments: str) -> list[str]:
    return [sys.executable, "-m", "edu_law_eval.capability.cli", *arguments]


def _child_environment() -> dict[str, str]:
    # The children write Vietnamese into the log files, never in the console code page.
    return {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def _check_configuration() -> None:
    """The settings of the run and of the judge, read by the package's own validation, before
    any call: a missing judge key must not appear only after two hours of answering."""
    from dotenv import load_dotenv
    from edu_law_eval.capability.adaptive_adapter import research_environment
    from edu_law_eval.judge_provider import make_deepseek_judge_settings
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking

    if not (ROOT / ".env").exists():
        raise SystemExit("Thiếu file .env ở thư mục gốc repo (khóa Qwen EmpirioLabs và DeepSeek).")
    load_dotenv(ROOT / ".env", override=False)  # values are never printed
    try:
        environment = research_environment(dict(os.environ))
    except ValueError as exc:
        raise SystemExit(f".env đang ghi đè profile phục vụ, hãy bỏ các biến này: {exc}") from None
    try:
        thinking = runtime_deep_thinking(environment)
        with build_query_providers(environment, development_deep_thinking=thinking):
            pass  # settings only: no request is sent
        make_deepseek_judge_settings(os.environ)
    except ValueError as exc:  # ProviderSettingsError and pydantic errors: names, never values
        raise SystemExit(f"Cấu hình chưa đủ ({type(exc).__name__}): {exc}") from None


def _count(path: Path, event: str | None) -> int:
    return sum(1 for line in _lines(path) if event is None or line.get("event") == event)


def _watch(command: list[str], log: Path, count: Path, total: int, label: str,
           event: str | None = None) -> int:
    """Run one CLI step, its output going to ``log``; every few seconds show how many lines
    ``count`` holds (answers, or finished judge calls: ``event``) and the time left."""
    started = time.monotonic()
    initial = _count(count, event)
    shown = -1
    with log.open("a", encoding="utf-8") as stream:
        stream.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} {' '.join(command[1:])}\n")
        stream.flush()
        process = subprocess.Popen(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                                   env=_child_environment())
        try:
            while process.poll() is None:
                time.sleep(5)
                done = _count(count, event)
                if done == shown:
                    continue
                shown = done
                elapsed = time.monotonic() - started
                new = done - initial
                left = ""
                if new > 0 and done < total:
                    left = f" · còn khoảng {_minutes(elapsed / new * (total - done))}"
                _say(f"{label}: {done}/{total} · đã chạy {_minutes(elapsed)}{left}")
        except KeyboardInterrupt:
            process.terminate()
            process.wait()
            raise
    return process.returncode


def _answer(folder: Path, system: str, cases: int, parallel: int, common: list[str],
            subset: list[str]) -> int:
    """Step 2: ``run-adaptive`` with the Qwen call cap of the final passes, per case."""
    command = _cli("run-adaptive", *common, "--system", system, "--output", str(folder / "chay"),
                   "--live", "--qwen-cap", str(math.ceil(SYSTEMS[system] * cases)),
                   "--parallel", str(parallel), "--repository-root", str(ROOT), *subset)
    return _watch(command, folder / "chay.log", folder / "chay/records.jsonl", cases,
                  "Đã trả lời")


def _judge(folder: Path, cases: int, common: list[str], subset: list[str]) -> int:
    """Step 3: ``score --live``; judge calls already in the journal are replayed, not repeated."""
    command = _cli("score", *common, "--run", str(folder / "chay"), "--output",
                   str(folder / "diem"), "--live", "--judge-cap",
                   str(max(20, math.ceil(cases * 1.1))), "--repository-root", str(ROOT), *subset)
    return _watch(command, folder / "cham.log", folder / "diem/judge-journal.jsonl", cases,
                  "Lượt judge", event="FINISH")


def _summary(folder: Path, system: str, settings: dict[str, Any]) -> str:
    report = json.loads((folder / "diem/report.json").read_text(encoding="utf-8"))
    result = report["report"]["systems"][system]
    overall = result["overall"]
    meta = report["meta"]
    run = meta["runs"][0]
    records = _lines(folder / "chay/records.jsonl")
    errors = [r["caseId"] for r in records if r.get("responseType") == "ERROR"]
    routes: dict[str, int] = {}
    for key, value in result.get("router", {}).get("routesWithoutGold", {}).items():
        route = key.split(":", 1)[1]
        routes[route] = routes.get(route, 0) + value
    recall = ", ".join(f"{budget}: {values['recall']:.3f}"
                       for budget, values in overall.get("evidence", {}).items()
                       if isinstance(values, dict) and values.get("recall") is not None)
    subset = (f", tập con {settings['cases']} câu (lệnh `subset`)"
              if settings["cases"] < TOTAL_CASES else "")
    strict = overall["strict"]
    lines = [
        f"# Kết quả test-v2: {NAMES[system]} ({len(records)} câu)",
        "",
        f"- Thời điểm: {settings['startedAt']} → {datetime.now():%Y-%m-%d %H:%M}",
        f"- Bộ test: test-v2, sha `{meta['datasetSha256'][:12]}…`{subset}",
        f"- Code `{run['codeRevision'][:12]}`, model trả lời `{run['answerModel']}`, judge "
        f"`{meta['judge']['model']}` ({meta['judge']['answerProfile']})",
        f"- Loại câu trả lời: {json.dumps(overall['responseTypes'], ensure_ascii=False)}",
        f"- Câu lỗi (tính 0 điểm): {len(errors)}" + (f" ({', '.join(errors)})" if errors else ""),
        f"- Lượt judge: {meta['judgeCallsInJournal']}, judge lỗi: {meta['judgeFailed']}",
        "",
        "| Chỉ số | Giá trị |",
        "|---|---|",
        f"| **Overall** | **{overall['overall']:.3f}** |",
        f"| Macro Overall (theo topology) | {result['macroOverall']:.3f} |",
        f"| Citation | {overall['citation']:.3f} |",
        f"| Reasoning | {overall['reasoning']:.3f} |",
        f"| Conclusion | {overall['conclusion']:.3f} |",
        f"| Strict | {strict['rate']:.3f} ({strict['k']}/{strict['n']}) |",
    ]
    if recall:
        lines.append(f"| Evidence recall | {recall} |")
    if routes:
        chosen = ", ".join(f"{route}: {count}" for route, count in sorted(routes.items()))
        lines.append(f"| Nhánh router chọn | {chosen} |")
    lines += [
        "",
        "Chi tiết theo topology: `diem/report.md`; điểm từng câu: `diem/case-scores.jsonl`;",
        "câu trả lời từng câu: `chay/records.jsonl`.",
        "",
        "Đây là lần chạy mới trên hệ thống hiện tại, không thay số liệu khóa luận (bản",
        "`freeze-20261120`, thư mục `final_result/`).",
    ]
    return "\n".join(lines) + "\n"


def _start(args: argparse.Namespace, parser: argparse.ArgumentParser
           ) -> tuple[Path, dict[str, Any]]:
    if args.tiep_tuc:
        folder = args.tiep_tuc.resolve()
        return folder, json.loads((folder / "cau-hinh.json").read_text(encoding="utf-8"))
    if not 1 <= args.so_cau <= TOTAL_CASES:
        parser.error(f"--so-cau phải từ 1 đến {TOTAL_CASES}")
    if args.song_song < 1:
        parser.error("--song-song phải >= 1")
    started = datetime.now()
    folder = OUTPUT / f"{started:%Y%m%d-%H%M%S}-{args.he_thong}"
    folder.mkdir(parents=True)
    settings = {"system": ALIASES[args.he_thong], "cases": args.so_cau, "parallel": args.song_song,
                "startedAt": f"{started:%Y-%m-%d %H:%M}"}
    (folder / "cau-hinh.json").write_text(
        json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return folder, settings


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="uv run python chay_test_v2.py",
        description="Chạy test-v2 rồi chấm bằng LLM judge (kết quả trong output/test-v2-demo/).")
    parser.add_argument("he_thong", nargs="?", default="hhrag", choices=list(ALIASES),
                        help="hệ thống cần chạy (mặc định hhrag)")
    parser.add_argument("--so-cau", type=int, default=TOTAL_CASES,
                        help=f"số câu (1–{TOTAL_CASES}, mặc định {TOTAL_CASES})")
    parser.add_argument("--song-song", type=int, default=3, help="số câu chạy cùng lúc")
    parser.add_argument("--tiep-tuc", type=Path, metavar="THU_MUC",
                        help="chạy tiếp một lần bị ngắt")
    folder, settings = _start(parser.parse_args(argv), parser)
    system, cases = settings["system"], settings["cases"]
    resume = f'uv run python chay_test_v2.py --tiep-tuc "{folder}"'
    parallel = settings["parallel"]
    print(f"\n=== test-v2 · {NAMES[system]} · {cases} câu · {parallel} câu cùng lúc ===")
    print(f"Thư mục kết quả: {folder}\n")

    _say("Bước 1/4: kiểm cấu hình (không gọi mạng)")
    _check_configuration()
    _say("Cấu hình đủ: Qwen, judge DeepSeek, profile phục vụ")

    common = ["--dataset", str(DATASET), "--commitment", str(COMMITMENT)]
    subset: list[str] = []
    if cases < TOTAL_CASES:
        chosen = folder / "tap-con.json"
        if not chosen.exists():
            command = _cli("subset", *common, "--size", str(cases), "--output", str(chosen))
            if subprocess.call(command, cwd=ROOT, env=_child_environment(),
                               stdout=subprocess.DEVNULL) != 0:
                raise SystemExit("Không chọn được tập con câu hỏi (lệnh subset).")
        subset = ["--case-ids", str(chosen)]

    code = 0
    if len(_lines(folder / "chay/records.jsonl")) >= cases:
        _say(f"Bước 2/4: đã có đủ {cases} câu trả lời, bỏ qua")
    else:
        _say(f"Bước 2/4: chạy {NAMES[system]} trên {cases} câu (log: chay.log)")
        code = _answer(folder, system, cases, settings["parallel"], common, subset)
    records = _lines(folder / "chay/records.jsonl")
    if code != 0 or len(records) < cases:
        _say(f"Chạy chưa xong ({len(records)}/{cases} câu, mã {code}); xem chay.log. "
             f"Chạy tiếp: {resume}")
        return 2
    errors = sum(r.get("responseType") == "ERROR" for r in records)
    _say(f"Xong {len(records)} câu"
         + (f", {errors} câu lỗi phía nhà cung cấp (tính 0 điểm)" if errors else ""))

    _say(f"Bước 3/4: LLM judge chấm {cases} câu (log: cham.log)")
    code = _judge(folder, cases, common, subset)
    if code != 0 or not (folder / "diem/report.json").exists():
        _say(f"Chấm chưa xong (mã {code}); xem cham.log. Chạy tiếp: {resume} "
             "(lượt judge đã ghi được dùng lại, không gọi lại)")
        return 2

    _say("Bước 4/4: tổng hợp")
    text = _summary(folder, system, settings)
    (folder / "KET-QUA.md").write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"Đã lưu: {folder / 'KET-QUA.md'}")
    return 0


def main() -> int:
    if not _in_project_environment():
        return _relaunch_in_project_environment()
    try:
        code = run(sys.argv[1:])
    except KeyboardInterrupt:
        print("\nĐã dừng. Chạy tiếp bằng --tiep-tuc <thư mục kết quả> (in ở đầu màn hình).")
        code = 130
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(f"\nLỖI: {exc.code}")
            code = 1
        else:
            code = int(exc.code or 0)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
