"""Assemble authored calibration variants; never approve their proposed labels."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Annotated

from pydantic import Field

from edu_law_eval.answer_judge import (
    AnswerStage,
    JudgeCitation,
    JudgeEvidence,
    JudgeInput,
    SourceLookup,
)
from edu_law_eval.contracts import Behavior, EvaluationModel
from edu_law_eval.judge_calibration import CalibrationSeed, Score

Index = Annotated[int, Field(strict=True, ge=0)]


class PilotSource(EvaluationModel):
    node_id: str = Field(min_length=1)
    start: Index = 0
    end: Index | None = None


class PilotVariant(EvaluationModel):
    variant_id: str = Field(min_length=1, max_length=80)
    answer: str = Field(min_length=1, max_length=12_000)
    citation_indices: tuple[Index, ...] = Field(max_length=30)
    proposed_scores: tuple[Score, Score, Score]
    rationale: str = Field(min_length=1, max_length=2_000)
    question: str | None = Field(default=None, min_length=1, max_length=5_000)
    reference_answer: str | None = Field(default=None, min_length=1, max_length=12_000)


class PilotFamily(EvaluationModel):
    family_id: str = Field(min_length=1, max_length=160)
    source_case_id: str = Field(min_length=1, max_length=160)
    question: str = Field(min_length=1, max_length=5_000)
    reference_answer: str = Field(min_length=1, max_length=12_000)
    source_nodes: tuple[PilotSource, ...] = Field(min_length=1, max_length=20)
    gold_indices: tuple[Index, ...] = Field(min_length=1, max_length=20)
    tags: tuple[str, ...] = Field(min_length=1, max_length=12)
    variants: tuple[PilotVariant, ...] = Field(min_length=4, max_length=4)


def _check_indices(indices: tuple[int, ...], count: int) -> None:
    if len(set(indices)) != len(indices) or any(i >= count for i in indices):
        raise ValueError("Source indices must be unique and in range")


def build_calibration_pilot(
    families: Sequence[PilotFamily], *, expected_family_ids: Sequence[str], sources: SourceLookup,
) -> tuple[CalibrationSeed, ...]:
    """Resolve canonical evidence, validate balance/deduplication, return label-free seeds.

    Exactly four authored variants per planned family, two proposed Strict passes
    and two failures. Structural QC is not a semantic verdict or human approval.
    Source spans are literal slices; the caller must audit them against PDFs.
    No filesystem, credentials, providers, or runtime switches are accessed here.
    """
    expected = set(expected_family_ids)
    actual = {family.family_id for family in families}
    if not 8 <= len(families) <= 25 or len(expected) != len(expected_family_ids) or (
        expected != actual or len(actual) != len(families)
        or len({family.source_case_id for family in families}) != len(families)
    ):
        raise ValueError("Require 8–25 unique families matching the frozen selection")
    seeds: list[CalibrationSeed] = []
    seen_inputs: set[str] = set()
    for family in families:
        if len({s.node_id for s in family.source_nodes}) != len(family.source_nodes):
            raise ValueError("Duplicate source nodes")
        if len({v.variant_id for v in family.variants}) != 4 or sum(
            v.proposed_scores == (1, 1, 1) for v in family.variants
        ) != 2:
            raise ValueError("Require four unique variants with proposed Strict balance 2/2")
        metadata = [sources.resolve(source.node_id) for source in family.source_nodes]
        evidence: list[JudgeEvidence] = []
        for index, (source, canonical) in enumerate(
            zip(family.source_nodes, metadata, strict=True)
        ):
            end = len(canonical.excerpt) if source.end is None else source.end
            if canonical.node_id != source.node_id or not 0 <= source.start < end <= len(
                canonical.excerpt
            ):
                raise ValueError("Source node or literal span does not match canonical lookup")
            evidence.append(JudgeEvidence(
                node_id=canonical.node_id, document_id=canonical.document_id,
                text=canonical.excerpt[source.start:end], evidence_id=f"E{index + 1}",
                covered_node_ids=canonical.covered_node_ids,
            ))
        _check_indices(family.gold_indices, len(evidence))
        for variant in family.variants:
            _check_indices(variant.citation_indices, len(evidence))
            item = JudgeInput(
                case_id=f"{family.source_case_id}/{variant.variant_id}",
                stage=AnswerStage.PRE_VERIFIER, expected_behavior=Behavior.GROUNDED_ANSWER,
                question=variant.question or family.question,
                reference_answer=variant.reference_answer or family.reference_answer,
                answer=variant.answer,
                gold_evidence=tuple(evidence[i] for i in family.gold_indices),
                retrieved_evidence=tuple(evidence), citations=tuple(JudgeCitation(
                    node_id=metadata[i].node_id, document_id=metadata[i].document_id,
                    canonical_page=metadata[i].canonical_page_start,
                    evidence_id=evidence[i].evidence_id,
                ) for i in variant.citation_indices),
            )
            identity = json.dumps(item.model_dump(mode="json", by_alias=True, exclude={
                "case_id", "stage",
            }), ensure_ascii=False, sort_keys=True)
            if identity in seen_inputs:
                raise ValueError("Exact duplicate judge input; do not fill balance by copying")
            seen_inputs.add(identity)
            seeds.append(CalibrationSeed(
                family_id=family.family_id, tags=family.tags, judge_input=item,
            ))
    return tuple(seeds)
