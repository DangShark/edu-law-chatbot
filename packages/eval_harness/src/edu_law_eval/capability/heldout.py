"""Load the locked held-out bank test-v1 (ADR-0124) into the shared scoring gold.

test-v1 states its gold explicitly: ``evidence[].scoring`` is REQUIRED or ACCEPTABLE (no F08/F10
derivation), claims carry ``supportEvidenceIds``, OPTIONAL claims are never scored, and
topology A0 cases have no evidence and are answered by the meaning judge. Cases are grouped by
topology; reach, operation, applicability and freshness are further breakdowns. A ``pairId``
joins one HIDDEN and one LEXICAL case built on the same provisions. ``userFacts``,
``calculations`` and ``relations`` are authoring checks, never shown to a system or the judge.
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from edu_law_eval.capability.dataset import (
    Benchmark,
    BenchmarkIntegrityError,
    Claim,
    Evidence,
    GoldCase,
    SupportOption,
    Taxonomy,
    sha256_file,
)
from edu_law_eval.capability.errata import ErrataError, apply_errata, load_errata

TOPOLOGIES: tuple[str, ...] = ("A0", "A1", "A2", "A3", "A4", "A5", "A6")
INSUFFICIENT_TOPOLOGY = "A0"
AXES: tuple[str, ...] = ("reach", "operation", "applicability", "freshness")
HELDOUT_TAXONOMY = Taxonomy(
    name="test-v1", group_label="Topology", groups=TOPOLOGIES,
    insufficient_group=INSUFFICIENT_TOPOLOGY,
    exposure_values=("HIDDEN", "LEXICAL", "PARAPHRASE"),
    exposure_groups=TOPOLOGIES[1:], pair_variants=("HIDDEN", "LEXICAL"), axes=AXES)


class _Authored(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Axes(_Authored):
    topology: Literal["A0", "A1", "A2", "A3", "A4", "A5", "A6"]
    reach: Literal["HIDDEN", "LEXICAL", "PARAPHRASE", "NA"]
    operation: Literal["READ", "APPLY", "COMPUTE", "COMPARE", "OVERRIDE", "ABSTAIN"]
    applicability: Literal["NAMED", "COHORT", "COUNTERFACTUAL"]


class HeldoutClaim(_Authored):
    claimId: str = Field(min_length=1)
    tier: Literal["REQUIRED", "OPTIONAL"]
    text: str = Field(min_length=1)
    supportEvidenceIds: tuple[str, ...] = ()


class AuthoringNotes(_Authored):
    a0Scoring: str | None = None


class HeldoutCase(_Authored):
    caseId: str = Field(pattern=r"^test-\d{3}$")
    axes: Axes
    freshness: Literal["NEW_SOURCE", "VARIANT"]
    pairId: str | None = None
    question: str = Field(min_length=1)
    evidence: tuple[Evidence, ...] = ()
    referenceAnswer: str = Field(min_length=1)
    requiredClaims: tuple[HeldoutClaim, ...] = Field(min_length=1)
    nearestProvisions: tuple[str, ...] = ()
    authoringNotes: AuthoringNotes = AuthoringNotes()


def _check(case: HeldoutCase) -> None:
    known = {e.evidenceId for e in case.evidence}
    if len(known) != len(case.evidence):
        raise BenchmarkIntegrityError(f"{case.caseId}: duplicate evidenceId")
    required_claims = [c for c in case.requiredClaims if c.tier == "REQUIRED"]
    if not required_claims:
        raise BenchmarkIntegrityError(f"{case.caseId}: no REQUIRED claim")
    for claim in case.requiredClaims:
        if not set(claim.supportEvidenceIds) <= known:
            raise BenchmarkIntegrityError(f"{case.caseId}: claim cites unknown evidence")
    if any(e.scoring is None for e in case.evidence):
        raise BenchmarkIntegrityError(f"{case.caseId}: evidence without explicit scoring")
    insufficient = case.axes.topology == INSUFFICIENT_TOPOLOGY
    if insufficient and case.evidence:
        raise BenchmarkIntegrityError(f"{case.caseId}: A0 must have no evidence")
    if not insufficient and not any(e.scoring == "REQUIRED" for e in case.evidence):
        raise BenchmarkIntegrityError(f"{case.caseId}: no REQUIRED evidence")
    if case.authoringNotes.a0Scoring and not insufficient:
        raise BenchmarkIntegrityError(f"{case.caseId}: a0Scoring outside A0")


def _check_pairs(cases: list[HeldoutCase]) -> None:
    members: dict[str, list[HeldoutCase]] = defaultdict(list)
    for case in cases:
        if case.pairId:
            members[case.pairId].append(case)
    for pair, group in members.items():
        if sorted(c.axes.reach for c in group) != sorted(HELDOUT_TAXONOMY.pair_variants):
            raise BenchmarkIntegrityError(f"{pair}: a pair is one HIDDEN and one LEXICAL case")


def gold_case(case: HeldoutCase) -> GoldCase:
    required = tuple(e.evidenceId for e in case.evidence if e.scoring == "REQUIRED")
    return GoldCase(
        case_id=case.caseId,
        capability=case.axes.topology,
        question=case.question,
        reference_answer=case.referenceAnswer,
        evidence_items=case.evidence,
        required_evidence_ids=required,
        acceptable_evidence_ids=tuple(
            e.evidenceId for e in case.evidence if e.scoring == "ACCEPTABLE"),
        required_claims=tuple(
            Claim(claimId=c.claimId, text=c.text, tier="REQUIRED",
                  supportOptions=(SupportOption(allOfEvidenceIds=c.supportEvidenceIds),))
            for c in case.requiredClaims if c.tier == "REQUIRED"),
        pair_id=case.pairId,
        exposure=case.axes.reach,
        insufficient=case.axes.topology == INSUFFICIENT_TOPOLOGY,
        nearest_node_ids=case.nearestProvisions,
        axes={"reach": case.axes.reach, "operation": case.axes.operation,
              "applicability": case.axes.applicability, "freshness": case.freshness},
        closed_list_a0=bool(case.authoringNotes.a0Scoring),
    )


def load_heldout_benchmark(path: Path, *, expected_sha256: str,
                           errata_path: Path | None = None) -> Benchmark:
    """Refuse anything but the exact locked bytes, then check every scoring invariant.

    With ``errata_path`` the gold-only corrections are applied in memory; the benchmark keeps the
    locked sha256 (runs made on the locked questions stay valid) and carries an errata stamp."""
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise BenchmarkIntegrityError(
            f"dataset sha256 {actual[:12]}… differs from the locked {expected_sha256[:12]}…")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise BenchmarkIntegrityError("dataset must be a JSON array of cases")
    stamp = None
    if errata_path is not None:
        errata, stamp = load_errata(errata_path)
        try:
            raw = apply_errata(raw, errata, locked_sha256=actual)
        except ErrataError as exc:
            raise BenchmarkIntegrityError(f"{errata.erratumId}: {exc}") from exc
    cases = [HeldoutCase.model_validate(item) for item in raw]
    ids = [c.caseId for c in cases]
    if len(set(ids)) != len(ids):
        raise BenchmarkIntegrityError("duplicate caseId")
    for case in cases:
        _check(case)
    _check_pairs(cases)
    return Benchmark(cases=tuple(gold_case(c) for c in cases), sha256=actual,
                     taxonomy=HELDOUT_TAXONOMY, errata=stamp)


class CompatibleDataset(_Authored):
    lockVersion: str = Field(min_length=1)
    datasetSha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    via: str = Field(min_length=1)


class HeldoutCommitment(_Authored):
    schemaVersion: Literal["test-benchmark-commitment-v1"]
    # F47: the bank's name in reports; test-v2 (18/11/2026) shares test-v1's schema.
    benchmark: str = Field(default="test-v1", pattern=r"^test-v\d+$")
    status: Literal["LOCKED"]
    datasetSha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: int
    pairs: int
    countsByTopology: dict[str, int]
    countsByReach: dict[str, int]
    countsByOperation: dict[str, int]
    countsByFreshness: dict[str, int]
    # LOCK-R2 (19/11/2026): earlier locks whose questions are identical (only gold-only errata
    # between them), so runs and subsets made on them are still scored against this lock.
    questionCompatibleDatasets: tuple[CompatibleDataset, ...] = ()


def load_committed_heldout_benchmark(path: Path, commitment_path: Path,
                                     errata_path: Path | None = None) -> Benchmark:
    commitment = HeldoutCommitment.model_validate_json(commitment_path.read_text(encoding="utf-8"))
    bench = load_heldout_benchmark(path, expected_sha256=commitment.datasetSha256,
                                   errata_path=errata_path)
    counts: dict[str, Any] = {
        "rows": len(bench.cases),
        "pairs": len({c.pair_id for c in bench.cases if c.pair_id}),
        "countsByTopology": dict(Counter(c.capability for c in bench.cases)),
        "countsByReach": dict(Counter(c.axes["reach"] for c in bench.cases)),
        "countsByOperation": dict(Counter(c.axes["operation"] for c in bench.cases)),
        "countsByFreshness": dict(Counter(c.axes["freshness"] for c in bench.cases)),
    }
    for key, value in counts.items():
        if getattr(commitment, key) != value:
            raise BenchmarkIntegrityError(f"{key} differs from the commitment")
    if commitment.benchmark != bench.taxonomy.name:
        bench = dataclasses.replace(
            bench, taxonomy=dataclasses.replace(bench.taxonomy, name=commitment.benchmark))
    # An erratum never changes a question, so the earlier compatible locks stay compatible.
    compatible = tuple(d.datasetSha256 for d in commitment.questionCompatibleDatasets)
    return dataclasses.replace(bench, question_compatible_sha256=compatible)
