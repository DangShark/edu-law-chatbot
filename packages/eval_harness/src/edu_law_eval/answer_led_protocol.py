"""Fresh T130C fixed-source controls and freeze, independent of earlier reservations."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.answer_led import AnswerLedPayload, compile_draft
from edu_law_rag.workflow.grounded import QuestionPart
from edu_law_rag.workflow.question_scope import extract_question_facets
from edu_law_rag.workflow.runtime import bookrag_sources, load_bookrag_config
from edu_law_rag.workflow.verification import CitationVerifier

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.branch_ablation_protocol import authored_inputs
from edu_law_eval.question_bound_protocol import build_fixed_control_contexts

RECIPE = "docs/evaluation/t130c-controls-v1.json"
SPEC = "docs/specs/t130b-answer-led-common-workflow-v1.md"
ADR = "docs/decisions/0093-answer-led-common-workflow-proposal.md"
POLICY = {
    "stageACalls": 48,
    "stageBCalls": 3072,
    "stageASlots": 24,
    "stageBSlots": 96,
    "workflowCalls": 32,
    "reviewCalls": 2,
    "secondsPerStage": 28800,
    "judgeCalls": 0,
    "temperature": 0,
    "thinking": False,
    "webSearch": False,
    "contextBytes": 36000,
    "deepMaxTokens": 16384,
    "timeoutSeconds": 240,
    "promotionAllowed": False,
    "resumeAllowed": False,
}


def reservation_path(root: Path, stage: str, experiment: str = "T130C") -> Path:
    if experiment not in ("T130C", "T134") or stage not in ("A", "B"):
        raise ValueError("Unapproved experiment/stage")
    return root / "tmp" / experiment.lower() / (
        f"approved-stage-{stage.lower()}-reservation-20261015.json"
    )


def _mechanism_parity(root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    reference = root / "tmp/t130c/freeze-20261015.json"
    if _digest(reference) != "8d767c6a074afc69bf80d0e66b199f6cac8322acfecd0feeb08c45b7ea8cb4e0":
        raise ValueError("Historical mechanism reference differs")
    old = json.loads(reference.read_text(encoding="utf-8"))
    protected = {
        path: sha for path, sha in old["inputHashes"].items()
        if "/workflow/" in path.replace("\\", "/")
        or path.replace("\\", "/").endswith(RECIPE)
    }
    if len(protected) != 39 or any(_digest(Path(p)) != sha for p, sha in protected.items()):
        raise ValueError("ANSWER_LED_V1 mechanism/recipe changed")
    normalized = json.loads(json.dumps(manifest, ensure_ascii=False))
    if any(normalized[k] != old[k] for k in ("cases", "slots", "probes", "sourceReview", "policy")):
        raise ValueError("Historical controls/context/labels/order changed")
    return {"referenceSha256": _digest(reference), "unchangedInputs": len(protected)}


def control_slots(cases: list[dict[str, Any]]) -> list[dict[str, str]]:
    if len(cases) != 24 or len({c["caseId"] for c in cases}) != 24:
        raise ValueError("Exactly24 unique controls required")
    frames = [(c["caseId"], fmt) for c in cases for fmt in ("NATIVE", "FAMILY")]
    rng = random.Random(20261015)
    rng.shuffle(frames)
    slots: list[dict[str, str]] = []
    for case_id, fmt in frames:
        profiles = ["LEGACY", "ANSWER_LED_V1"]
        rng.shuffle(profiles)
        slots.extend({"caseId": case_id, "format": fmt, "profile": p} for p in profiles)
    return slots


def build_manifest(root: Path, *, experiment: str = "T130C") -> dict[str, Any]:
    reservation_path(root, "A", experiment)
    recipe = json.loads((root / RECIPE).read_text(encoding="utf-8"))
    if recipe["reviewStatus"] != "USER_DELEGATED_AI_SOURCE_REVIEWED" or recipe["heldOut"]:
        raise ValueError("Controls require explicit delegated source review, not held-out labels")
    pairs = recipe["pairs"]
    if (
        len(pairs) != 12
        or len({p["pairId"] for p in pairs}) != 12
        or any(len(p["controls"]) != 2 for p in pairs)
    ):
        raise ValueError("Twelve frozen contrast pairs required")
    controls, source_review, native_path = build_fixed_control_contexts(root, recipe)
    sources = bookrag_sources(root)
    verifier = CitationVerifier(FakeJsonChatProvider(model="NO_NETWORK", responses=[]), sources)
    by_id = {c["caseId"]: c for c in controls}
    probes = []
    for case in controls:
        case["questionParts"] = [
            QuestionPart(question_id=f"Q{i}", question=text).model_dump(
                mode="json",
                by_alias=True,
            )
            for i, text in enumerate(
                extract_question_facets(case["question"]) or (case["question"],), 1
            )
        ]
    for pair in pairs:
        case = by_id[pair["probeControl"]]
        prefix = f"node:{pair['documentId']}:attached_regulation:"
        for fmt in ("NATIVE", "FAMILY"):
            evidence = tuple(Evidence.model_validate(e) for e in case["formats"][fmt])
            refs = []
            for suffix in pair["badReferences"]:
                node_id = prefix + suffix
                index = next(
                    i
                    for i, item in enumerate(evidence, 1)
                    if node_id in (item.node_id, *item.covered_node_ids)
                )
                refs.append({"evidenceId": f"E{index}", "nodeId": node_id})
            parts = tuple(QuestionPart.model_validate(p) for p in case["questionParts"])
            payload = AnswerLedPayload.model_validate(
                {
                    "sections": [
                        {
                            "questionId": p.question_id,
                            "status": "ANSWERED",
                            "missingFacts": [],
                            "missingReason": None,
                            "claims": [{"text": pair["badClaim"], "references": refs}],
                        }
                        for p in parts
                    ]
                }
            )
            draft = compile_draft(payload, evidence, sources, parts)
            issues = verifier.deterministic_issues(
                case["question"], evidence, draft, question_parts=parts
            )
            if issues:
                raise ValueError(
                    f"Probe is not a semantic control: {pair['pairId']}:{fmt}:{issues}"
                )
            probes.append(
                {
                    "pairId": pair["pairId"],
                    "caseId": case["caseId"],
                    "format": fmt,
                    "draft": draft.model_dump(mode="json", by_alias=True),
                    "expectedReject": True,
                    "sourceReason": pair["probeReason"],
                }
            )
    random.Random(20261015).shuffle(probes)
    config = load_bookrag_config(root)
    extras = [
        root / name
        for name in (
            RECIPE,
            SPEC,
            ADR,
        "docs/specs/adaptive-legal-tree-graph-rag-spec.md",
        "docs/intent/edu-law-chatbot.md",
            "pyproject.toml",
            "uv.lock",
            "AGENTS.md",
            GOLD_360_V1.as_posix(),
            "data/processed/clean-tree-v1-1.json",
            "apps/web/lib/client.ts",
            "apps/web/app/chat-demo.tsx",
            "apps/web/package.json",
        )
    ]
    extras.extend(p for p in (root / config.bundle_path).rglob("*") if p.is_file())
    extras.extend((root / "data/main_data/canonical").glob("*.pdf"))
    if experiment == "T134":
        extras.extend([
            root / "docs/evaluation/t134-answer-led-recheck-v1.md",
            root / "tmp/t130c/freeze-20261015.json",
        ])
    hashes = authored_inputs(root, tuple(extras))
    hashes[str(native_path.resolve())] = _digest(native_path)
    manifest = {
        "schemaVersion": "answer-led-controls-v1",
        "policy": POLICY,
        "cases": controls,
        "probes": probes,
        "slots": control_slots(controls),
        "sourceReview": source_review,
        "inputHashes": hashes,
        "authoredHashes": authored_inputs(root),
        "reviewStatus": recipe["reviewStatus"],
        "reviewScope": recipe["reviewScope"],
        "heldOut": False,
        "provider": "EMPIRIOLABS",
        "model": "qwen3-5-4b",
        "reasoningMode": "DEEP",
    }
    if experiment == "T134":
        manifest.update(
            experiment="T134", auditTransport="BOUND_FILE_V1", auditTimeoutSeconds=900,
            mechanismParity=_mechanism_parity(root, manifest),
        )
    return manifest


def prepare_freeze(root: Path, freeze: Path, *, experiment: str = "T130C") -> dict[str, Any]:
    root, freeze = root.resolve(), freeze.resolve()
    if freeze.exists() or freeze.is_symlink() or not freeze.is_relative_to(root / "tmp"):
        raise ValueError("New freeze under repository tmp required")
    manifest = build_manifest(root, experiment=experiment)
    freeze.parent.mkdir(parents=True, exist_ok=True)
    _write_new(freeze, manifest)
    return manifest


def validate_freeze(root: Path, freeze: Path, *, experiment: str = "T130C") -> dict[str, Any]:
    root, freeze = root.resolve(), freeze.resolve()
    if freeze.is_symlink() or not freeze.is_relative_to(root / "tmp") or not freeze.is_file():
        raise ValueError("Unsafe or missing answer-led freeze")
    manifest: dict[str, Any] = json.loads(freeze.read_text(encoding="utf-8"))
    if (
        manifest["schemaVersion"] != "answer-led-controls-v1"
        or manifest["policy"] != POLICY
        or not _inputs_unchanged(manifest)
        or manifest["authoredHashes"] != authored_inputs(root)
    ):
        raise ValueError("Answer-led freeze drift")
    rebuilt = json.loads(json.dumps(
        build_manifest(root, experiment=experiment), ensure_ascii=False,
    ))
    if manifest != rebuilt:
        raise ValueError("Answer-led controls/source/label/order drift")
    return manifest
