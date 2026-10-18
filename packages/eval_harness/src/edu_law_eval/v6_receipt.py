"""Read-only binding to the accepted v6 smoke; never an answer-quality certificate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from edu_law_eval.baseline_comparison import _digest
from edu_law_eval.v6_protocol import APPROVAL, validate_v6_freeze
from edu_law_eval.v6_smoke_gate import review_v6_smoke

PROTOCOL_DIR = "tmp/t117/protocol-v6-20261013"
SMOKE_DIR = "tmp/t117/v6-smoke-20261013"
# These are measurement identities, not question-specific answer/routing rules.
APPROVED_HASHES = {
    f"{PROTOCOL_DIR}/protocol-manifest.json":
        "0e6366445e1662dcb1de30970f2be91c4dc76d175aa910708edd701af28ca7b3",
    f"{PROTOCOL_DIR}/v6-runtime-freeze.json":
        "7a965cad708169ea889f5f53e7e3d1796f4a847f845ec36e4630768f2f6a1c93",
    f"{PROTOCOL_DIR}/sample/sample.json":
        "3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb",
    f"{SMOKE_DIR}/manifest.json":
        "6d1ec9b112b06ba9198969d62a38e715cfb0d81dbc8176780c0b4b5a1483a517",
    f"{SMOKE_DIR}/report.json":
        "c89e31362082eb8e31dcf70f8f79f2445c484ae8fcba0ba411aac7767de3f31b",
    f"{SMOKE_DIR}/cases.jsonl":
        "8b2dad5a7757d0c8e54b595652967040fc28cf474b1c0c6e91e0fe4abf0358ca",
    f"{SMOKE_DIR}/attempts.jsonl":
        "7b7242768edd126ee713ae4c388ee3b95569002c913e7cc26194ca6966c3526f",
    f"{SMOKE_DIR}/browser-receipt.json":
        "7d62451bb8f6c48debc1bac340e950c1581f9b005d0e7209de9803acc26b1778",
    f"{SMOKE_DIR}/browser.png":
        "cc8c0e4a490f4d0aea27d983a73344b9b7cd7ba6ea73e9858b5badc7c843d978",
}


def _object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(value, dict):
        raise ValueError("Expected a receipt JSON object")
    return value


def validate_v6_receipt(root: Path) -> dict[str, Any]:
    """Rehash approved artifacts, validate current runtime, and replay the smoke gate.

    Reads only explicit credential-free paths. Unknown or copied/rebound batches
    cannot confer acceptance. Existing strict FAIL and semantic outcomes survive.
    """
    root = root.resolve()
    for relative, expected in APPROVED_HASHES.items():
        path = root / relative
        if not path.resolve().is_relative_to(root / "tmp") or not path.is_file() or (
            _digest(path) != expected
        ):
            raise ValueError("Approved v6 receipt identity differs or is missing")
    protocol, smoke = root / PROTOCOL_DIR, root / SMOKE_DIR
    receipt = validate_v6_freeze(root, protocol)
    reservation_path = protocol / "v6-smoke-reservation.json"
    reservation = _object(reservation_path)
    freeze_sha = _digest(protocol / "v6-runtime-freeze.json")
    if reservation != {
        "freezeSha256": freeze_sha, "output": str(smoke),
        "approval": APPROVAL, "resumeAllowed": False,
    }:
        raise ValueError("Approved v6 smoke reservation differs")
    manifest = _object(smoke / "manifest.json")
    report = _object(smoke / "report.json")
    if manifest.get("executionProfile") != "v6" or manifest.get("batch") != "SMOKE" or (
        manifest.get("approval") != APPROVAL or manifest.get("v6FreezeSha256") != freeze_sha
        or report.get("status") != "COMPLETE" or report.get("gate") != "PASS_DIAGNOSTIC_ONLY"
    ):
        raise ValueError("Approved v6 receipt profile or gate differs")
    rows = []
    for filename in ("cases.jsonl", "attempts.jsonl"):
        rows.append([json.loads(line) for line in
                     (smoke / filename).read_text(encoding="utf8").splitlines()])
    review = review_v6_smoke(rows[0], rows[1], manifest, report)
    if review["gate"] != "PASS_DIAGNOSTIC_ONLY" or review["diagnosticIssues"]:
        raise ValueError("Approved v6 smoke gate cannot be reproduced")
    inputs = dict(receipt["inputHashes"])
    inputs.update({str(root / path): digest for path, digest in APPROVED_HASHES.items()})
    inputs[str(reservation_path)] = _digest(reservation_path)
    return {"physicalCalls": report["physicalCalls"], "inputHashes": inputs,
            "baselineRoot": receipt["baselineRoot"], "gate": review["gate"],
            "qualityAcceptance": "NOT_ESTABLISHED"}
