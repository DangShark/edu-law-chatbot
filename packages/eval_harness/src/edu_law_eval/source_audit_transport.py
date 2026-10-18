"""Hash-bound UTF-8 human/operator audit handshake; never derives correctness labels."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from time import monotonic
from typing import Any

from edu_law_eval.baseline_comparison import _digest, _write_new


def _binding(value: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _safe(path: Path) -> None:
    if any(
        p.is_symlink() or getattr(p, "is_junction", lambda: False)()
        for p in (path, *path.parents)
    ):
        raise ValueError("Audit paths cannot contain links/junctions")


def _read(path: Path) -> dict[str, Any]:
    _safe(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError("Missing or invalid committed audit JSON") from error
    if not isinstance(value, dict):
        raise ValueError("Audit JSON object required")
    return value


def _label(value: dict[str, Any]) -> None:
    if (
        type(value.get("sourceCorrect")) is not bool
        or type(value.get("unsupportedRelease")) is not bool
        or not isinstance(value.get("reason"), str)
        or not value["reason"].strip()
        or (value["sourceCorrect"] and value["unsupportedRelease"])
    ):
        raise ValueError("Explicit consistent source-review booleans and reason required")


def _request(path: Path) -> dict[str, Any]:
    if not path.name.endswith(".request.json"):
        raise ValueError("Audit request path required")
    packet = _read(path)
    core = {k: packet[k] for k in ("freezeSha256", "payload") if k in packet}
    if len(core) != 2 or packet.get("bindingSha256") != _binding(core):
        raise ValueError("Audit request binding differs")
    return packet


def _sibling(path: Path, kind: str) -> Path:
    result = path.with_name(path.name.removesuffix(".request.json") + f".{kind}.json")
    _safe(result)
    return result


def submit_source_audit(request: Path, label: dict[str, Any]) -> None:
    """Commit one operator judgment, then publish its hash-bound readiness marker."""
    packet = _request(request)
    _label(label)
    if set(label) != {"sourceCorrect", "unsupportedRelease", "reason"}:
        raise ValueError("Only explicit judgment fields allowed")
    response, ready = _sibling(request, "response"), _sibling(request, "ready")
    if response.exists() or ready.exists():
        raise FileExistsError("Audit already submitted; no overwrite/retry")
    _write_new(response, label | {"bindingSha256": packet["bindingSha256"]})
    _write_new(ready, {
        "bindingSha256": packet["bindingSha256"], "responseSha256": _digest(response),
    })


class FileSourceAudit:
    def __init__(self, directory: Path, freeze_sha: str, *, timeout_seconds: float = 900):
        _safe(directory)
        if not 0 < timeout_seconds <= 900:
            raise ValueError("Audit wait must not exceed approved900seconds")
        self.directory, self.freeze_sha = directory, freeze_sha
        self.timeout_seconds = timeout_seconds
        self._hashes: dict[str, str] = {}

    async def __call__(self, row: dict[str, Any]) -> dict[str, Any]:
        self.artifact_hashes()
        _safe(self.directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        core = {"freezeSha256": self.freeze_sha, "payload": row}
        binding = _binding(core)
        request = self.directory / f"{row['slotIndex']:03d}-{binding[:16]}.request.json"
        _write_new(request, core | {"bindingSha256": binding})
        request_hash = _digest(request)
        self._hashes[request.name] = request_hash
        response, ready = _sibling(request, "response"), _sibling(request, "ready")
        print(f"PRIMARY_SOURCE_AUDIT_FILE {request}", flush=True)
        deadline = monotonic() + self.timeout_seconds
        while not ready.exists():
            if monotonic() >= deadline:
                raise TimeoutError("Primary source audit not committed before deadline")
            await asyncio.sleep(min(0.1, self.timeout_seconds / 10))
        packet, marker, value = _request(request), _read(ready), _read(response)
        if (
            _digest(request) != request_hash
            or packet["bindingSha256"] != binding
            or marker.get("bindingSha256") != binding
            or value.get("bindingSha256") != binding
            or marker.get("responseSha256") != _digest(response)
        ):
            raise ValueError("Source audit request/response/ready binding differs")
        _label(value)
        self._hashes.update({response.name: _digest(response), ready.name: _digest(ready)})
        return value | {"requestSha256": request_hash, "responseSha256": _digest(response)}

    def artifact_hashes(self, *, verify: bool = True) -> dict[str, str]:
        """Validate committed receipts again before sealing the batch."""
        if verify and any(
            _digest(self.directory / name) != sha for name, sha in self._hashes.items()
        ):
            raise ValueError("Previously audited artifact drift")
        return {
            p.name: _digest(p) for p in self.directory.glob("*.json")
            if p.is_file()
        }
