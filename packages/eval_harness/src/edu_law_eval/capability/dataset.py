"""Load the locked capability-v1 bank and derive the scoring gold (F08, F09, F10)."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CAPABILITIES: tuple[str, ...] = (
    "T1", "T1B", "T2", "T3", "T4", "T5A", "T5B", "T5C", "T6A", "T7", "T8", "T9",
)
# F08: in these capabilities ANCHOR evidence is only acceptable.
ANCHOR_ACCEPTABLE_ONLY: frozenset[str] = frozenset({"T4", "T5A", "T5B"})
INSUFFICIENT_CAPABILITY = "T9"


class Route(StrEnum):
    HYBRID_RAG = "HYBRID_RAG"
    HIERARCHICAL_RAG = "HIERARCHICAL_RAG"


class _Authored(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Evidence(_Authored):
    evidenceId: str = Field(min_length=1)
    role: Literal["ANCHOR", "TARGET", "SUPPORT"]
    nodeId: str = Field(min_length=1)
    legalLocation: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class SupportOption(_Authored):
    allOfEvidenceIds: tuple[str, ...]


class Claim(_Authored):
    claimId: str = Field(min_length=1)
    text: str = Field(min_length=1)
    tier: Literal["REQUIRED", "OPTIONAL"]
    supportOptions: tuple[SupportOption, ...] = ()


class NearProvision(_Authored):
    """Outside T9 these are look-alike provisions that are NOT evidence (distractors)."""

    nodeId: str = Field(min_length=1)


class Reasoning(_Authored):
    expectedRoute: Route | None = None


class CapabilityCase(_Authored):
    caseId: str = Field(pattern=r"^cap-\d{3}$")
    capability: Literal["T1", "T1B", "T2", "T3", "T4", "T5A", "T5B", "T5C", "T6A", "T7", "T8", "T9"]
    exposureVariant: Literal["HIDDEN", "EXPOSED", "NA"]
    questionFamilyId: str = Field(min_length=1)
    question: str = Field(min_length=1)
    caseType: str = Field(min_length=1)
    evidence: tuple[Evidence, ...] = ()
    referenceAnswer: str = Field(min_length=1)
    requiredClaims: tuple[Claim, ...] = Field(min_length=1)
    prohibitedClaims: tuple[str, ...] = ()
    nearestProvisions: tuple[str | NearProvision, ...] = ()
    reasoning: Reasoning

    @property
    def nearest_node_ids(self) -> tuple[str, ...]:
        return tuple(n if isinstance(n, str) else n.nodeId for n in self.nearestProvisions)


@dataclass(frozen=True)
class GoldCase:
    """A case plus the gold every system is scored against."""

    case: CapabilityCase
    required_evidence_ids: tuple[str, ...]
    acceptable_evidence_ids: tuple[str, ...]
    pair_id: str | None

    @property
    def case_id(self) -> str:
        return self.case.caseId

    @property
    def capability(self) -> str:
        return self.case.capability

    @property
    def expected_route(self) -> Route | None:
        return self.case.reasoning.expectedRoute

    @property
    def cluster_id(self) -> str:
        """Bootstrap cluster: the two cases of a HIDDEN/EXPOSED pair resample together."""
        return self.pair_id or self.case.caseId

    def evidence(self, evidence_id: str) -> Evidence:
        return next(e for e in self.case.evidence if e.evidenceId == evidence_id)

    @property
    def required_claims(self) -> tuple[Claim, ...]:
        return tuple(c for c in self.case.requiredClaims if c.tier == "REQUIRED")


@dataclass(frozen=True)
class Benchmark:
    cases: tuple[GoldCase, ...]
    sha256: str

    def by_id(self) -> dict[str, GoldCase]:
        return {c.case_id: c for c in self.cases}


class BenchmarkIntegrityError(ValueError):
    """The bank on disk is not the locked one, or breaks a scoring invariant."""


def required_evidence_ids(case: CapabilityCase) -> tuple[str, ...]:
    """F10: TARGET, or cited by a REQUIRED claim; F08 exempts ANCHOR in T4/T5A/T5B."""
    by_required = {
        evidence_id
        for claim in case.requiredClaims if claim.tier == "REQUIRED"
        for option in claim.supportOptions for evidence_id in option.allOfEvidenceIds
    }
    required = []
    for item in case.evidence:
        if item.role == "ANCHOR" and case.capability in ANCHOR_ACCEPTABLE_ONLY:
            continue
        if item.role == "TARGET" or item.evidenceId in by_required:
            required.append(item.evidenceId)
    return tuple(required)


def pair_ids(cases: list[CapabilityCase]) -> dict[str, str]:
    """HIDDEN/EXPOSED pairs: same capability and the same set of evidence nodes."""
    groups: dict[tuple[str, frozenset[str]], list[CapabilityCase]] = defaultdict(list)
    for case in cases:
        if case.exposureVariant != "NA":
            groups[(case.capability, frozenset(e.nodeId for e in case.evidence))].append(case)
    result: dict[str, str] = {}
    for members in groups.values():
        if sorted(c.exposureVariant for c in members) == ["EXPOSED", "HIDDEN"]:
            pair = "pair:" + "+".join(sorted(c.caseId for c in members))
            result.update({c.caseId: pair for c in members})
    return result


def build_gold(cases: list[CapabilityCase], sha256: str) -> Benchmark:
    ids = [c.caseId for c in cases]
    if len(set(ids)) != len(ids):
        raise BenchmarkIntegrityError("duplicate caseId")
    pairs = pair_ids(cases)
    gold = []
    for case in cases:
        known = {e.evidenceId for e in case.evidence}
        for claim in case.requiredClaims:
            for option in claim.supportOptions:
                if not set(option.allOfEvidenceIds) <= known:
                    raise BenchmarkIntegrityError(f"{case.caseId}: claim cites unknown evidence")
        if not any(c.tier == "REQUIRED" for c in case.requiredClaims):
            raise BenchmarkIntegrityError(f"{case.caseId}: no REQUIRED claim (F09)")
        required = required_evidence_ids(case)
        if case.capability != "T9" and not required:
            raise BenchmarkIntegrityError(f"{case.caseId}: no required evidence (F10)")
        gold.append(GoldCase(
            case=case,
            required_evidence_ids=required,
            acceptable_evidence_ids=tuple(
                e.evidenceId for e in case.evidence if e.evidenceId not in required),
            pair_id=pairs.get(case.caseId),
        ))
    return Benchmark(cases=tuple(gold), sha256=sha256)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_benchmark(path: Path, *, expected_sha256: str) -> Benchmark:
    """Refuse anything but the exact locked bytes."""
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise BenchmarkIntegrityError(
            f"dataset sha256 {actual[:12]}… differs from the locked {expected_sha256[:12]}…")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise BenchmarkIntegrityError("dataset must be a JSON array of cases")
    cases = [CapabilityCase.model_validate(item) for item in raw]
    return build_gold(cases, actual)


class Commitment(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    schemaVersion: Literal["capability-benchmark-commitment-v1"]
    status: Literal["LOCKED"]
    datasetSha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: int
    countsByCapability: dict[str, int]
    countsByExposure: dict[str, int]


def load_committed_benchmark(path: Path, commitment_path: Path) -> Benchmark:
    """Load the bank and check it against the repo commitment (counts and 34 pairs too)."""
    commitment = Commitment.model_validate_json(commitment_path.read_text(encoding="utf-8"))
    bench = load_benchmark(path, expected_sha256=commitment.datasetSha256)
    if len(bench.cases) != commitment.rows:
        raise BenchmarkIntegrityError("row count differs from the commitment")
    if dict(Counter(c.capability for c in bench.cases)) != commitment.countsByCapability:
        raise BenchmarkIntegrityError("capability counts differ from the commitment")
    if dict(Counter(c.case.exposureVariant for c in bench.cases)) != commitment.countsByExposure:
        raise BenchmarkIntegrityError("exposure counts differ from the commitment")
    return bench


def capability_sort_key(capability: str) -> int:
    return CAPABILITIES.index(capability)
