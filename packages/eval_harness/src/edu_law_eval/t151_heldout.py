"""T151 one-shot held-out run of Qwen DEEP thinking (ADR-0105).

Code and configuration must be byte-identical to the T151 dev freeze; the run refuses to
start twice. Thinking OFF and ON are compared end to end on every held-out case with the
same harness as dev (``t151_thinking_dev.run_pair``) and the same gate. Held-out cases are
selected only with the explicit one-shot confirmation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t147_heldout import heldout_cases
from edu_law_eval.t151_thinking_dev import FROZEN, run_pair

DEV_FREEZE = Path("tmp/t151/dev-v1/freeze.json")
# Proposed envelope for the user (19/10/2026); the run is refused until it is approved.
QWEN_CAP, JUDGE_CAP = 1150, 300


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(root: Path, output: Path) -> dict[str, Any]:
    """Refuse any code/config drift from the T151 dev freeze; run once per directory."""
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Held-out runs once: use a new directory under repository tmp")
    dev = json.loads((root / DEV_FREEZE).read_text(encoding="utf-8"))["hashes"]
    current = {p.as_posix(): _sha(root / p) for p in FROZEN}
    drift = sorted(p for p, digest in current.items() if dev.get(p) != digest)
    if drift:
        raise ValueError(f"Configuration differs from the T151 dev freeze: {drift}")
    output.mkdir(parents=True)
    payload = {"schemaVersion": "t151-heldout-freeze-v1", "devFreeze": DEV_FREEZE.as_posix(),
               "devFreezeSha256": _sha(root / DEV_FREEZE), "hashes": current}
    (output / "freeze.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def check_freeze(root: Path, output: Path) -> None:
    frozen = json.loads((output / "freeze.json").read_text("utf-8"))["hashes"]
    drift = [p for p, digest in frozen.items() if _sha(root / p) != digest]
    if drift:
        raise ValueError(f"Inputs changed since the T151 held-out freeze: {drift}")
    if (output / "run").exists():
        raise ValueError("The T151 held-out run already started in this directory")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "preflight", "run"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm-heldout-once", action="store_true")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output_dir.resolve()
    if args.mode == "freeze":
        print(json.dumps(freeze(root, output), indent=1)[:400])
        return
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # Runtime only; credentials are never logged.
    environment = dict(os.environ)
    if args.mode == "preflight":
        print(json.dumps(preflight(environment), indent=1, ensure_ascii=False))
        return
    if not (args.confirm_heldout_once and args.confirm_live_api):
        raise SystemExit("Held-out needs --confirm-heldout-once and --confirm-live-api")
    check_freeze(root, output)
    cases = heldout_cases(root, confirmed=True, grounded_only=False)
    report = run_pair(root, output, environment, cases, qwen_cap=QWEN_CAP, judge_cap=JUDGE_CAP,
                      side="HELD_OUT")
    print(json.dumps({k: report[k] for k in ("qwenCalls", "judgeCalls", "stopReason")}))
    print(json.dumps(report.get("gate", report["summary"]), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
