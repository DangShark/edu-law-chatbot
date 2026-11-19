"""Errata for a locked held-out bank: gold-only corrections applied on load, never to the file.

A locked bank (LOCK.json, repo commitment) is never edited. Errors found after the lock go to a
separate errata file with the old and new value of every field it touches. Scoring with an
erratum keeps the locked bank's sha256 as the key runs are checked against, because an erratum
may only change the gold (reference answer, claims, evidence, nearest provisions, notes), never
what a system was asked.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ERRATA_SCHEMA = "test-v2-errata/1.0"
# Fields an erratum may touch. Everything a system sees or a report groups by stays locked.
GOLD_FIELDS = frozenset({
    "evidence", "relations", "calculations", "referenceAnswer", "requiredClaims",
    "prohibitedClaims", "sourceSearchPlan", "missingInformation", "nearestProvisions",
    "authoringNotes",
})


class ErrataError(ValueError):
    """An errata file that does not apply cleanly to the locked bank."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class ErrataTarget(_Strict):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ErrataOperation(_Strict):
    caseId: str = Field(min_length=1)
    op: Literal["set", "append"]
    # Keys and list indices, or {"field": value} to select one list item by a key field.
    path: tuple[str | int | dict[str, str], ...] = Field(min_length=1)
    old: Any = None
    new: Any
    reason: str = Field(min_length=1)


class Errata(_Strict):
    schemaVersion: Literal["test-v2-errata/1.0"]
    erratumId: str = Field(pattern=r"^errata-\d{2}$")
    appliesTo: ErrataTarget
    changedCases: tuple[str, ...]
    questionChanged: tuple[str, ...] = ()
    operations: tuple[ErrataOperation, ...] = Field(min_length=1)


class ErrataStamp(_Strict):
    """What a report records about the erratum it was scored with."""

    erratumId: str
    sha256: str
    changedCases: tuple[str, ...]


def _select(items: Any, selector: dict[str, str], case_id: str) -> int:
    if not isinstance(items, list) or len(selector) != 1:
        raise ErrataError(f"{case_id}: a selector needs a list and exactly one key")
    ((key, value),) = selector.items()
    hits = [i for i, item in enumerate(items) if isinstance(item, dict) and item.get(key) == value]
    if len(hits) != 1:
        raise ErrataError(f"{case_id}: selector {selector} matches {len(hits)} items")
    return hits[0]


def _apply(case: dict[str, Any], operation: ErrataOperation) -> None:
    head = operation.path[0]
    if head not in GOLD_FIELDS:
        raise ErrataError(f"{operation.caseId}: an erratum may not change {head!r}")
    container: Any = case
    for step in operation.path[:-1]:
        index = _select(container, step, operation.caseId) if isinstance(step, dict) else step
        container = container[index]
    last = operation.path[-1]
    key = _select(container, last, operation.caseId) if isinstance(last, dict) else last
    if operation.op == "set":
        if container[key] != operation.old:
            raise ErrataError(
                f"{operation.caseId}: {list(operation.path)} is not the recorded old value")
        container[key] = copy.deepcopy(operation.new)
    else:
        if not isinstance(container[key], list):
            raise ErrataError(f"{operation.caseId}: append needs a list at {list(operation.path)}")
        container[key].append(copy.deepcopy(operation.new))


def apply_errata(items: list[dict[str, Any]], errata: Errata, *,
                 locked_sha256: str) -> list[dict[str, Any]]:
    """Return corrected copies of the locked cases; the input list is left untouched."""
    if errata.appliesTo.sha256 != locked_sha256:
        raise ErrataError(f"{errata.erratumId} was written for another bank")
    if errata.questionChanged:
        raise ErrataError(
            "an erratum may not change a question: that needs new runs, not a re-score")
    corrected = copy.deepcopy(items)
    by_id = {c["caseId"]: c for c in corrected}
    for operation in errata.operations:
        if operation.caseId not in by_id:
            raise ErrataError(f"unknown caseId {operation.caseId}")
        _apply(by_id[operation.caseId], operation)
    before = {c["caseId"]: c for c in items}
    changed = sorted(c["caseId"] for c in corrected if c != before[c["caseId"]])
    if changed != sorted(errata.changedCases):
        raise ErrataError(f"changedCases {sorted(errata.changedCases)} != actual {changed}")
    return corrected


def load_errata(path: Path) -> tuple[Errata, ErrataStamp]:
    data = path.read_bytes()
    errata = Errata.model_validate(json.loads(data.decode("utf-8")))
    stamp = ErrataStamp(erratumId=errata.erratumId, sha256=hashlib.sha256(data).hexdigest(),
                        changedCases=errata.changedCases)
    return errata, stamp
