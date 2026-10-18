"""Hash-bound source/reference review freeze; no credentials or inference here."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import Field, TypeAdapter

from edu_law_eval.answer_judge import (
    AnswerJudge,
    JudgeInput,
    JudgeInstructionProfile,
    SourceLookup,
    judge_prompt_sha256,
)
from edu_law_eval.answer_witness import ChecklistClaim
from edu_law_eval.contracts import Behavior, EvaluationModel
from edu_law_eval.judge_calibration import CalibrationReview, calibration_readiness
from edu_law_eval.judge_provider import JUDGE_MAX_TOKENS, JUDGE_MODEL


class FrozenCalibration(EvaluationModel):
    inputs: tuple[JudgeInput, ...]
    reviews: tuple[CalibrationReview, ...]
    manifest: dict[str, Any]
    required_claims: dict[str, tuple[ChecklistClaim, ...]] = Field(default_factory=dict)


class _OfflineProvider:
    model = JUDGE_MODEL

    def complete_json(self, messages: Any) -> str:
        raise RuntimeError("No inference is permitted during calibration freeze")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _file(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if (
        not resolved.is_relative_to(root)
        or not resolved.is_file()
        or any(part.startswith(".env") for part in resolved.parts)
        or path.is_symlink()
    ):
        raise ValueError("Calibration input outside scope or unsafe alias")
    return resolved


def _output(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root / "tmp") or resolved == root / "tmp":
        raise ValueError("Calibration output must be a run directory under tmp")
    if resolved.exists():
        raise ValueError("Calibration output exists; never overwrite")
    return resolved


def _profile(
    instruction_profile: JudgeInstructionProfile | str = JudgeInstructionProfile.LEGACY,
) -> dict[str, Any]:
    chosen = JudgeInstructionProfile(instruction_profile)
    profile = {
        "provider": "DEEPSEEK_API",
        "model": JUDGE_MODEL,
        "temperature": 0,
        "thinking": "disabled",
        "maxTokens": JUDGE_MAX_TOKENS,
        "promptSha256": judge_prompt_sha256(chosen),
        "revision": None,
        "maxAttemptsPerInput": 2,
        "maxProviderCalls": 64,
    }
    if chosen is not JudgeInstructionProfile.LEGACY:
        profile["instructionProfile"] = chosen.value
    if chosen is JudgeInstructionProfile.ANSWER_WITNESS_V3:
        profile["witnessContractSha256"] = _hash(Path(__file__).with_name("answer_witness.py"))
    return profile


def _checklist(path: Path, inputs: tuple[JudgeInput, ...]) -> dict[str, tuple[ChecklistClaim, ...]]:
    rows = TypeAdapter(dict[str, tuple[ChecklistClaim, ...]]).validate_json(path.read_bytes())
    if set(rows) != {item.case_id for item in inputs} or any(
        not 1 <= len(claims) <= 32 or len({claim.claim_id for claim in claims}) != len(claims)
        for claims in rows.values()
    ):
        raise ValueError("Frozen checklist requires exact case IDs and unique nonempty claim IDs")
    return rows


def prepare_reference_checklists(
    *,
    repository_root: Path,
    frozen_dir: Path,
    recipe_path: Path,
    output_path: Path,
    sources: SourceLookup,
    overrides_path: Path | None = None,
) -> dict[str, Any]:
    """Expand source-reviewed family checklists, never generate them from answers/scores."""
    root = repository_root.resolve()
    state = validate_frozen_calibration(
        repository_root=root,
        frozen_dir=frozen_dir,
        sources=sources,
        allow_delegated_ai=True,
        instruction_profile=JudgeInstructionProfile.EXPLICIT_FRAMEWORK_V2,
    )
    recipe = _file(root, recipe_path)
    families = TypeAdapter(dict[str, tuple[ChecklistClaim, ...]]).validate_json(recipe.read_bytes())
    if set(families) != {review.family_id for review in state.reviews}:
        raise ValueError("Checklist recipe must cover exactly the reviewed reference families")
    override_file = _file(root, overrides_path) if overrides_path is not None else None
    overrides = TypeAdapter(dict[str, tuple[ChecklistClaim, ...]]).validate_json(
        override_file.read_bytes()) if override_file is not None else {}
    if set(overrides) - {item.case_id for item in state.inputs}:
        raise ValueError('Checklist override has unknown case IDs')
    by_id = {item.case_id: item for item in state.inputs}
    for family in families:
        members = [r.case_id for r in state.reviews if r.family_id == family]
        if len({(by_id[c].question, by_id[c].reference_answer) for c in members}) > 1 and not (
            set(members) <= set(overrides)
        ):
            raise ValueError('Variant references require explicit case-owned checklists')
    rows = {review.case_id: overrides.get(review.case_id, families[review.family_id])
            for review in state.reviews}
    if any(
        not 1 <= len(claims) <= 32 or len({c.claim_id for c in claims}) != len(claims)
        for claims in rows.values()
    ):
        raise ValueError("Invalid reference checklist")
    output = output_path.resolve()
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Checklist output must be new and under tmp")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as stream:
        json.dump(
            {
                case_id: [c.model_dump(mode="json", by_alias=True) for c in claims]
                for case_id, claims in rows.items()
            },
            stream,
            ensure_ascii=False,
            indent=2,
        )
    provenance = {
        "recipePath": recipe.relative_to(root).as_posix(),
        "recipeSha256": _hash(recipe),
        "parentFreezeSha256": _hash(frozen_dir / "manifest.json"),
        "checklistSha256": _hash(output),
        "providerCalls": 0,
    }
    if override_file is not None:
        provenance['overridesPath'] = override_file.relative_to(root).as_posix()
        provenance['overridesSha256'] = _hash(override_file)
    with output.with_suffix(".provenance.json").open("x", encoding="utf8") as stream:
        json.dump(provenance, stream, ensure_ascii=False, indent=2)
    return provenance


def _check_reviews(
    inputs: tuple[JudgeInput, ...],
    reviews: tuple[CalibrationReview, ...],
    authority_sha: str | None,
) -> dict[str, Any]:
    readiness = calibration_readiness(
        inputs,
        [r.model_dump(mode="json", by_alias=True) for r in reviews],
        tolerances_approved=True,
        delegated_ai_authorization_sha256=authority_sha,
    )
    if (
        not readiness["ready"]
        or len(inputs) != 32
        or any(
            item.expected_behavior is not Behavior.GROUNDED_ANSWER
            or not item.answer
            or not item.reference_answer
            or not item.gold_evidence
            for item in inputs
        )
    ):
        raise ValueError("Calibration review not ready: incomplete labels, delegation or inputs")
    by_id = {item.case_id: item for item in inputs}
    if any(row.reference_answer != by_id[row.case_id].reference_answer for row in reviews):
        raise ValueError("Approved reference differs from actual judge input reference")
    counts = Counter(r.family_id for r in reviews)
    if (
        len(counts) < 8
        or any(count != 4 for count in counts.values())
        or any(
            sum(
                (r.citation_score, r.reasoning_score, r.conclusion_score) == (1, 1, 1)
                for r in reviews
                if r.family_id == family
            )
            != 2
            for family in counts
        )
    ):
        raise ValueError("Require four variants/family, reviewed Strict balance two/two")
    return readiness


def _source_hashes(
    root: Path,
    inputs: tuple[JudgeInput, ...],
    sources: SourceLookup,
) -> dict[str, str]:
    paths = set()
    for item in inputs:
        for evidence in (*item.gold_evidence, *item.retrieved_evidence):
            metadata = sources.resolve(evidence.node_id)
            if (
                metadata.document_id != evidence.document_id
                or evidence.text not in metadata.excerpt
            ):
                raise ValueError("Evidence does not match the current canonical source lookup")
        node_ids = {e.node_id for e in (*item.gold_evidence, *item.retrieved_evidence)} | {
            c.node_id for c in item.citations
        }
        for node_id in node_ids:
            path = _file(root, root / sources.resolve(node_id).canonical_path)
            if not path.is_relative_to(root / "data/main_data/canonical"):
                raise ValueError("Calibration source is outside canonical corpus")
            paths.add(path)
    for name in ("clean-tree-v1-1.json", "clean-graph-v5.json", "entity-tree-mapping-v5.json"):
        path = root / "data/processed" / name
        if path.is_file():
            paths.add(_file(root, path))
    return {p.relative_to(root).as_posix(): _hash(p) for p in sorted(paths)}


def freeze_calibration_review(
    *,
    repository_root: Path,
    input_dir: Path,
    review_path: Path,
    authorization_path: Path,
    output_dir: Path,
    sources: SourceLookup,
    instruction_profile: JudgeInstructionProfile | str = JudgeInstructionProfile.LEGACY,
    required_claims_path: Path | None = None,
) -> dict[str, Any]:
    """Freeze the reviewed inputs and literal current sources before seeing judge outputs."""
    root = repository_root.resolve()
    output = _output(root, output_dir)
    input_path = _file(root, input_dir / "blind-inputs.json")
    review = _file(root, review_path)
    authority = _file(root, authorization_path)
    inputs = TypeAdapter(tuple[JudgeInput, ...]).validate_json(input_path.read_bytes())
    reviews = TypeAdapter(tuple[CalibrationReview, ...]).validate_json(review.read_bytes())
    readiness = _check_reviews(inputs, reviews, _hash(authority))
    chosen = JudgeInstructionProfile(instruction_profile)
    if (chosen is JudgeInstructionProfile.ANSWER_WITNESS_V3) != (required_claims_path is not None):
        raise ValueError(
            "Witness profile requires a checklist; earlier profiles must not receive it"
        )
    checklist_path = _file(root, required_claims_path) if required_claims_path is not None else None
    required_claims = _checklist(checklist_path, inputs) if checklist_path is not None else {}
    judge = AnswerJudge(
        _OfflineProvider(), sources, instruction_profile=chosen, required_claims=required_claims
    )
    identities = {item.case_id: judge.input_identity(item) for item in inputs}
    if len(set(identities.values())) != 32:
        raise ValueError("Exact duplicate judge prompts cannot fill the calibration sample")
    source_hashes = _source_hashes(root, inputs, sources)
    manifest = {
        "schemaVersion": "judge-calibration-freeze-v1",
        "status": "FROZEN_FOR_CALIBRATION",
        "caseCount": 32,
        "familyCount": len({r.family_id for r in reviews}),
        "uniqueInputCount": 32,
        "heldOut": False,
        "humanReviewed": readiness["humanApprovedCount"] == 32,
        "readiness": readiness,
        "judgeProfile": _profile(instruction_profile),
        "inputIdentities": identities,
        "authorizationPath": authority.relative_to(root).as_posix(),
        "authorizationSha256": _hash(authority),
        "sourceHashes": source_hashes,
        "sourceInputSha256": _hash(input_path),
        "sourceReviewSha256": _hash(review),
        "files": {},
        "providerCalls": 0,
    }
    if checklist_path is not None:
        manifest["checklistPath"] = checklist_path.relative_to(root).as_posix()
        manifest["checklistSha256"] = _hash(checklist_path)
    output.mkdir(parents=True, exist_ok=False)
    for name, values in (("blind-inputs.json", inputs), ("reviewed-labels.json", reviews)):
        with (output / name).open("x", encoding="utf-8") as stream:
            json.dump(
                [v.model_dump(mode="json", by_alias=True) for v in values],
                stream,
                ensure_ascii=False,
                indent=2,
            )
        manifest["files"][name] = _hash(output / name)
    if checklist_path is not None:
        with (output / "required-claims.json").open("x", encoding="utf-8") as stream:
            stream.write(checklist_path.read_text(encoding="utf-8"))
        manifest["files"]["required-claims.json"] = _hash(output / "required-claims.json")
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    return manifest


def validate_frozen_calibration(
    *,
    repository_root: Path,
    frozen_dir: Path,
    sources: SourceLookup,
    allow_delegated_ai: bool = False,
    instruction_profile: JudgeInstructionProfile | str = JudgeInstructionProfile.LEGACY,
) -> FrozenCalibration:
    """Validate every frozen binding before provider construction or inference."""
    root = repository_root.resolve()
    path = _file(root, frozen_dir / "manifest.json")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest["judgeProfile"] != _profile(instruction_profile) or manifest["schemaVersion"] != (
        "judge-calibration-freeze-v1"
    ):
        raise ValueError("Judge profile/schema drift")
    for name in ("blind-inputs.json", "reviewed-labels.json"):
        if _hash(_file(root, frozen_dir / name)) != manifest["files"][name]:
            raise ValueError("Frozen input/review hash drift")
    for relative, expected in manifest["sourceHashes"].items():
        if _hash(_file(root, root / relative)) != expected:
            raise ValueError("Canonical source hash drift")
    authority = _file(root, root / manifest["authorizationPath"])
    if _hash(authority) != manifest["authorizationSha256"]:
        raise ValueError("Delegation authorization hash drift")
    inputs = TypeAdapter(tuple[JudgeInput, ...]).validate_json(
        (frozen_dir / "blind-inputs.json").read_bytes()
    )
    reviews = TypeAdapter(tuple[CalibrationReview, ...]).validate_json(
        (frozen_dir / "reviewed-labels.json").read_bytes()
    )
    readiness = _check_reviews(inputs, reviews, _hash(authority) if allow_delegated_ai else None)
    if manifest["readiness"] != readiness or manifest["humanReviewed"] != (
        readiness["humanApprovedCount"] == 32
    ):
        raise ValueError("Frozen reviewer provenance drift")
    if manifest["sourceHashes"] != _source_hashes(root, inputs, sources):
        raise ValueError("Frozen source hash ledger coverage drift")
    required_claims = {}
    if JudgeInstructionProfile(instruction_profile) is JudgeInstructionProfile.ANSWER_WITNESS_V3:
        checklist_path = _file(root, root / manifest["checklistPath"])
        frozen_checklist = _file(root, frozen_dir / "required-claims.json")
        if (
            _hash(checklist_path) != manifest["checklistSha256"]
            or _hash(frozen_checklist) != manifest["files"]["required-claims.json"]
            or _hash(frozen_checklist) != manifest["checklistSha256"]
        ):
            raise ValueError("Frozen checklist hash drift")
        required_claims = _checklist(frozen_checklist, inputs)
    judge = AnswerJudge(
        _OfflineProvider(),
        sources,
        instruction_profile=instruction_profile,
        required_claims=required_claims,
    )
    identities = {i.case_id: judge.input_identity(i) for i in inputs}
    if identities != manifest["inputIdentities"] or len(set(identities.values())) != 32:
        raise ValueError("Exact judge input/source/prompt identity drift")
    return FrozenCalibration(
        inputs=inputs, reviews=reviews, manifest=manifest, required_claims=required_claims
    )
