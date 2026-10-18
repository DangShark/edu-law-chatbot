"""Offline human-review preparation, separate from runtime and judge inference."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, TypeAdapter

from edu_law_eval.answer_judge import JUDGE_PROMPT_SHA256, JudgeInput
from edu_law_eval.contracts import Behavior, EvaluationModel
from edu_law_eval.judge_provider import JUDGE_MAX_TOKENS, JUDGE_MODEL

Score = Annotated[int, Field(strict=True, ge=0, le=1)]


class CalibrationSeed(EvaluationModel):
    family_id: str = Field(min_length=1, max_length=160)
    tags: tuple[str, ...] = Field(min_length=1, max_length=12)
    judge_input: JudgeInput


class CalibrationReview(EvaluationModel):
    case_id: str
    family_id: str
    tags: tuple[str, ...]
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: Literal["PENDING", "HUMAN_REVIEWED", "AI_REVIEWED"] = "PENDING"
    reviewer_kind: Literal["HUMAN", "USER_DELEGATED_AI"] = "HUMAN"
    delegation_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_reviewed: bool = Field(default=False, strict=True)
    reviewer: str | None = Field(default=None, min_length=1, max_length=160)
    citation_score: Score | None = None
    reasoning_score: Score | None = None
    conclusion_score: Score | None = None
    reference_answer: str | None = Field(default=None, min_length=1, max_length=12_000)
    review_note: str | None = Field(default=None, max_length=2_000)


def _input_hash(item: JudgeInput) -> str:
    return hashlib.sha256(json.dumps(
        item.model_dump(mode="json", by_alias=True), ensure_ascii=False, sort_keys=True,
    ).encode("utf-8")).hexdigest()


def calibration_readiness(
    inputs: Sequence[JudgeInput], reviews: Sequence[dict[str, Any]], *,
    tolerances_approved: bool = False,
    delegated_ai_authorization_sha256: str | None = None,
) -> dict[str, Any]:
    """Check operator attestations/input bindings, not human identity or legal truth.

    This never calls a provider, approves tolerances or promotes a dataset. A
    caller must freeze actual tolerances and reviewer records before a live run.
    """
    rows = TypeAdapter(tuple[CalibrationReview, ...]).validate_python(reviews)
    by_id = {item.case_id: item for item in inputs}
    if len(by_id) != len(inputs) or len({row.case_id for row in rows}) != len(rows) or (
        set(by_id) != {row.case_id for row in rows}
    ):
        raise ValueError("Review/input case IDs must match exactly without duplicates")
    human_approved = ai_approved = 0
    for row in rows:
        item = by_id[row.case_id]
        if row.input_sha256 != _input_hash(item):
            raise ValueError("Review input hash drift")
        complete = bool(
            row.source_reviewed and row.reviewer
            and row.citation_score is not None and row.reasoning_score is not None
            and row.conclusion_score is not None
            and (item.expected_behavior is not Behavior.GROUNDED_ANSWER or (
                row.reference_answer and item.gold_evidence
            ))
        )
        human_approved += bool(complete and row.status == "HUMAN_REVIEWED"
                               and row.reviewer_kind == "HUMAN"
                               and row.delegation_sha256 is None)
        ai_approved += bool(complete and row.status == "AI_REVIEWED"
                            and row.reviewer_kind == "USER_DELEGATED_AI"
                            and delegated_ai_authorization_sha256
                            and row.delegation_sha256 == delegated_ai_authorization_sha256)
    approved = human_approved + ai_approved
    ready = bool(inputs) and approved == len(inputs) and tolerances_approved
    return {
        "ready": ready, "status": "READY_FOR_CALIBRATION_REVIEW" if ready else "NOT_READY",
        "totalCount": len(inputs), "approvedCount": approved,
        "humanApprovedCount": human_approved, "delegatedAIApprovedCount": ai_approved,
        "tolerancesApproved": tolerances_approved, "providerCalls": 0,
    }


def prepare_judge_calibration(
    *, repository_root: Path, input_path: Path, protocol_path: Path, output_dir: Path,
) -> dict[str, Any]:
    """Create one immutable packet under tmp; unknown/invalid input fails before writes."""
    root = repository_root.resolve()
    source, protocol, output = input_path.resolve(), protocol_path.resolve(), output_dir.resolve()
    if not output.is_relative_to(root / "tmp") or output == root / "tmp":
        raise ValueError("Calibration output must be a run directory under repository tmp")
    if output.exists():
        raise ValueError("Calibration output directory exists; never overwrite a review packet")
    for path, suffix in ((source, ".json"), (protocol, ".md")):
        if not path.is_relative_to(root) or path.suffix != suffix or not path.is_file() or (
            path.name.startswith(".env")
        ):
            raise ValueError("Calibration input/protocol path is outside scope or invalid")
    if source.stat().st_size > 5_000_000:
        raise ValueError("Calibration input exceeds preparation limit")
    raw = source.read_bytes()
    seeds = TypeAdapter(tuple[CalibrationSeed, ...]).validate_json(raw)
    if not seeds or len(seeds) > 100 or len({s.judge_input.case_id for s in seeds}) != len(seeds):
        raise ValueError("Calibration seeds must contain 1–100 unique case IDs")
    if any(seed.judge_input.expected_behavior is not Behavior.GROUNDED_ANSWER for seed in seeds):
        raise ValueError(
            "Answer-axis calibration only accepts expected-grounded inputs; others are N/A"
        )
    blind = [s.judge_input.model_copy(update={"case_id": f"cal-{i:03d}"})
             for i, s in enumerate(seeds, 1)]
    reviews = [CalibrationReview(
        case_id=item.case_id, family_id=seed.family_id, tags=seed.tags,
        input_sha256=_input_hash(item), reference_answer=item.reference_answer,
    ) for item, seed in zip(blind, seeds, strict=True)]
    manifest = {
        "schemaVersion": "judge-calibration-preparation-v1", "status": "PENDING_HUMAN_REVIEW",
        "heldOut": False, "humanReviewed": False, "providerCalls": 0,
        "sourcePath": source.relative_to(root).as_posix(),
        "sourceSha256": hashlib.sha256(raw).hexdigest(),
        "protocolSha256": hashlib.sha256(protocol.read_bytes()).hexdigest(),
        "judgeProfile": {"provider": "DEEPSEEK_API", "model": JUDGE_MODEL,
                         "temperature": 0, "maxTokens": JUDGE_MAX_TOKENS,
                         "promptSha256": JUDGE_PROMPT_SHA256, "revision": None},
        "caseCount": len(blind), "familyCount": len({s.family_id for s in seeds}),
        "tags": sorted({tag for seed in seeds for tag in seed.tags}),
        "tolerancesApproved": False,
        "privateLineage": [{"caseId": item.case_id, "sourceCaseId": seed.judge_input.case_id}
                           for item, seed in zip(blind, seeds, strict=True)],
    }
    packet = ["# Phiếu rà calibration judge", "",
              "PENDING: người rà xác nhận nguồn/reference và ba axes; "
              "không dùng verifier PASS làm nhãn.",
              "Nhãn và lineage không gửi vào judge. Đây là development, chưa calibration PASS.", ""]
    for item in blind:
        packet += [f"## {item.case_id}", "", item.question, "", "### Câu trả lời cần chấm", "",
                   item.answer or "(Không có câu trả lời)", "", "### Reference đang đề xuất", "",
                   item.reference_answer or "(Người rà cần bổ sung)", "",
                   "### Gold evidence đề xuất", ""]
        for evidence in item.gold_evidence:
            packet += [f"{evidence.document_id} — {evidence.node_id}", "", evidence.text, ""]
        packet += ["### Evidence thực tế đã truy xuất", ""]
        for evidence in item.retrieved_evidence:
            packet += [f"{evidence.document_id} — {evidence.node_id}", "", evidence.text, ""]
        packet += ["### Citation được dẫn", ""]
        for citation in item.citations:
            packet += [f"{citation.document_id}, {citation.node_id}, "
                       f"trang PDF {citation.canonical_page}, {citation.evidence_id}", ""]
        packet += ["Điền referenceAnswer/sourceReviewed/reviewer/ba score "
                   "vào review-sheet.json.", ""]
    output.mkdir(parents=True, exist_ok=False)
    files = {
        "blind-inputs.json": [item.model_dump(mode="json", by_alias=True) for item in blind],
        "review-sheet.json": [row.model_dump(mode="json", by_alias=True) for row in reviews],
        "manifest.json": manifest,
    }
    for name, content in files.items():
        with (output / name).open("x", encoding="utf-8") as stream:
            json.dump(content, stream, ensure_ascii=False, indent=2)
    with (output / "review-packet.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(packet))
    return manifest
