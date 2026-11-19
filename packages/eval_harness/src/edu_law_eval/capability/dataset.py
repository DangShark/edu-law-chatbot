"""Load a locked bank and derive the scoring gold every system is held to.

capability-v1 (dev): F08, F09, F10 below. test-v1 (held-out, ADR-0124): ``heldout``.
Both end in the same ``GoldCase`` and ``Benchmark``, so one scorer serves both; the bank's
``Taxonomy`` says how its cases are grouped and which group has no sufficient basis."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from edu_law_eval.capability.errata import ErrataStamp

CAPABILITIES: tuple[str, ...] = (
    "T1", "T1B", "T2", "T3", "T4", "T5A", "T5B", "T5C", "T6A", "T7", "T8", "T9",
)
# F08: in these capabilities ANCHOR evidence is only acceptable.
ANCHOR_ACCEPTABLE_ONLY: frozenset[str] = frozenset({"T4", "T5A", "T5B"})
INSUFFICIENT_CAPABILITY = "T9"


class Route(StrEnum):
    HYBRID_RAG = "HYBRID_RAG"
    HIERARCHICAL_RAG = "HIERARCHICAL_RAG"


@dataclass(frozen=True)
class Taxonomy:
    """How a bank groups its cases for scoring and reporting."""

    name: str
    group_label: str
    groups: tuple[str, ...]
    insufficient_group: str  # answered by the meaning judge: "no sufficient basis"
    exposure_values: tuple[str, ...]  # values of ``GoldCase.exposure`` summarized apart
    exposure_groups: tuple[str, ...]  # groups whose cases enter the exposure summary
    pair_variants: tuple[str, str]  # (hidden, exposed) inside one pair
    axes: tuple[str, ...] = ()  # further breakdowns read from ``GoldCase.axes``


CAPABILITY_TAXONOMY = Taxonomy(
    name="capability-v1", group_label="Năng lực", groups=CAPABILITIES,
    insufficient_group=INSUFFICIENT_CAPABILITY, exposure_values=("HIDDEN", "EXPOSED"),
    exposure_groups=("T3", "T4", "T5A", "T5B", "T5C", "T7", "T8"),
    pair_variants=("HIDDEN", "EXPOSED"))


class _Authored(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Evidence(_Authored):
    evidenceId: str = Field(min_length=1)
    role: Literal["ANCHOR", "TARGET", "SUPPORT"]
    nodeId: str = Field(min_length=1)
    legalLocation: str = Field(min_length=1)
    quote: str = Field(min_length=1)
    # test-v1 writes REQUIRED/ACCEPTABLE explicitly; capability-v1 derives it (F08/F10).
    scoring: Literal["REQUIRED", "ACCEPTABLE"] | None = None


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
    """A case reduced to what scoring reads, the same for every bank.

    ``capability`` is the case's group in its bank's taxonomy (capability-v1: T1..T9; test-v1:
    topology A0..A6). ``required_claims`` holds REQUIRED claims only: OPTIONAL ones are never
    scored. Only ``question`` is ever shown to a system."""

    case_id: str
    capability: str
    question: str
    reference_answer: str
    evidence_items: tuple[Evidence, ...]
    required_evidence_ids: tuple[str, ...]
    acceptable_evidence_ids: tuple[str, ...]
    required_claims: tuple[Claim, ...]
    pair_id: str | None
    exposure: str
    insufficient: bool
    expected_route: Route | None = None
    nearest_node_ids: tuple[str, ...] = ()
    axes: dict[str, str] = field(default_factory=dict)
    # test-v1 A0 with ``authoringNotes.a0Scoring``: a yes/no question over a closed list.
    closed_list_a0: bool = False

    @property
    def cluster_id(self) -> str:
        """Bootstrap cluster: the two cases of a pair resample together."""
        return self.pair_id or self.case_id

    def evidence(self, evidence_id: str) -> Evidence:
        return next(e for e in self.evidence_items if e.evidenceId == evidence_id)


@dataclass(frozen=True)
class Benchmark:
    cases: tuple[GoldCase, ...]
    sha256: str
    taxonomy: Taxonomy = CAPABILITY_TAXONOMY
    # sha256 of the subset file when only part of the bank is run and scored (``subset``).
    subset_sha256: str | None = None
    # Held-out bank loaded with a gold-only erratum; ``sha256`` stays the locked bank's (runs key).
    errata: ErrataStamp | None = None
    # Earlier locks with the same questions (gold-only errata): their runs and subsets stay valid.
    question_compatible_sha256: tuple[str, ...] = ()

    def by_id(self) -> dict[str, GoldCase]:
        return {c.case_id: c for c in self.cases}

    def accepts_dataset(self, sha256: str) -> bool:
        """A run or subset made on this bank, or on an earlier lock with the same questions."""
        return sha256 == self.sha256 or sha256 in self.question_compatible_sha256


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
            case_id=case.caseId,
            capability=case.capability,
            question=case.question,
            reference_answer=case.referenceAnswer,
            evidence_items=case.evidence,
            required_evidence_ids=required,
            acceptable_evidence_ids=tuple(
                e.evidenceId for e in case.evidence if e.evidenceId not in required),
            required_claims=tuple(c for c in case.requiredClaims if c.tier == "REQUIRED"),
            pair_id=pairs.get(case.caseId),
            exposure=case.exposureVariant,
            insufficient=case.capability == INSUFFICIENT_CAPABILITY,
            expected_route=case.reasoning.expectedRoute,
            nearest_node_ids=case.nearest_node_ids,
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


def load_committed_benchmark(path: Path, commitment_path: Path,
                             errata_path: Path | None = None) -> Benchmark:
    """Load the bank and check it against the repo commitment; the commitment's schema says
    which bank it is (capability-v1 dev or test-v1 held-out). Errata exist for held-out banks
    only."""
    raw: dict[str, Any] = json.loads(commitment_path.read_text(encoding="utf-8"))
    if raw.get("schemaVersion") == "test-benchmark-commitment-v1":
        from edu_law_eval.capability.heldout import load_committed_heldout_benchmark

        return load_committed_heldout_benchmark(path, commitment_path, errata_path)
    if errata_path is not None:
        raise BenchmarkIntegrityError("errata apply to a held-out bank only")
    commitment = Commitment.model_validate(raw)
    bench = load_benchmark(path, expected_sha256=commitment.datasetSha256)
    if len(bench.cases) != commitment.rows:
        raise BenchmarkIntegrityError("row count differs from the commitment")
    if dict(Counter(c.capability for c in bench.cases)) != commitment.countsByCapability:
        raise BenchmarkIntegrityError("capability counts differ from the commitment")
    if dict(Counter(c.exposure for c in bench.cases)) != commitment.countsByExposure:
        raise BenchmarkIntegrityError("exposure counts differ from the commitment")
    return bench


def capability_sort_key(capability: str) -> int:
    return CAPABILITIES.index(capability)
