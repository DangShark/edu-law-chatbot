"""Source-reviewed fixed controls and exclusive T113E freeze; no model/retrieval."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.runtime import bookrag_sources, load_bookrag_config
from edu_law_rag.workflow.source_catalog import quote_catalog

from edu_law_eval.baseline_comparison import _digest, _inputs_unchanged, _write_new
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.branch_ablation_protocol import authored_inputs
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation
from edu_law_eval.native_baselines import NativeHit

RECIPE = "docs/evaluation/t113e-controls-v1.json"
SPEC = "docs/specs/t113e-question-bound-answerability-v1.md"
ADR = "docs/decisions/0088-question-bound-answerability-profile.md"
POLICY = {"maxCalls": 1536, "workflowCalls": 32, "seconds": 28800,
          "slots": 48, "judgeCalls": 0, "temperature": 0, "thinking": False,
          "contextBytes": 36000, "promotionAllowed": False}
ROLE_BUDGETS = {"decision": 1024, "fast": 8192, "deep": 16384}


def question_bound_pairs(cases: list[dict[str, Any]]) -> list[dict[str, str]]:
    if len(cases) != 12 or len({c["caseId"] for c in cases}) != 12 or (
        sum(c["answerable"] is True for c in cases) != 6
        or sum(c["answerable"] is False for c in cases) != 6
    ):
        raise ValueError("T113E requires twelve unique balanced controls")
    pairs = [(c["caseId"], fmt) for c in cases for fmt in ("NATIVE", "FAMILY")]
    random.Random(20261014).shuffle(pairs)
    slots = []
    for index, (case_id, fmt) in enumerate(pairs):
        profiles = ("LEGACY", "QUESTION_BOUND_V1")
        for profile in profiles if index % 2 == 0 else reversed(profiles):
            slots.append({"caseId": case_id, "format": fmt, "profile": profile})
    return slots


def prepare_question_bound(root: Path, freeze: Path) -> dict[str, Any]:
    root, freeze = root.resolve(), freeze.resolve()
    if not freeze.is_relative_to(root / "tmp") or freeze.exists():
        raise ValueError("New freeze under repository tmp required")
    manifest = _build_manifest(root)
    freeze.parent.mkdir(parents=True, exist_ok=True)
    _write_new(freeze, manifest)
    return manifest


def _build_manifest(
    root: Path, *, recipe_path: str = RECIPE, spec_path: str = SPEC, adr_path: str = ADR,
    experimental_profile: str = "QUESTION_BOUND_V1",
    schema_version: str = "question-bound-freeze-v1",
    recipe_override: dict[str, Any] | None = None, extra_files: tuple[Path, ...] = (),
) -> dict[str, Any]:
    recipe = (recipe_override if recipe_override is not None
              else json.loads((root / recipe_path).read_text(encoding="utf-8")))
    if recipe["reviewStatus"] != "USER_DELEGATED_AI_SOURCE_REVIEWED" or recipe["heldOut"]:
        raise ValueError("Source review/provenance missing")
    controls, source_review, native_path = build_fixed_control_contexts(root, recipe)
    config = load_bookrag_config(root)
    if len(recipe["pairs"]) != 6 or any(len(p["controls"]) != 2 for p in recipe["pairs"]):
        raise ValueError("Six contrast pairs required")
    extras = [root / name for name in (
        recipe_path, spec_path, adr_path, "pyproject.toml", "uv.lock",
        GOLD_360_V1.as_posix(), "data/processed/clean-tree-v1-1.json")]
    extras.extend((root / "data/main_data/canonical").glob("*.pdf"))
    extras.extend(p for p in (root / config.bundle_path).rglob("*") if p.is_file())
    extras.extend(extra_files)
    inputs = authored_inputs(root, tuple(extras))
    inputs[str(native_path.resolve())] = _digest(native_path)
    slots = [slot | {"profile": experimental_profile
                      if slot["profile"] == "QUESTION_BOUND_V1" else "LEGACY"}
             for slot in question_bound_pairs(controls)]
    return {"schemaVersion": schema_version, "policy": POLICY,
                "cases": controls, "slots": slots,
                "sourceReview": source_review, "inputHashes": inputs,
                "roleBudgets": ROLE_BUDGETS, "timeoutSeconds": 240,
                "reasoningMode": "DEEP", "provider": "EMPIRIOLABS", "model": "qwen3-5-4b",
                "authoredHashes": authored_inputs(root), "heldOut": False,
                "reviewStatus": recipe["reviewStatus"]}


def build_fixed_control_contexts(
    root: Path, recipe: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Path]:
    """Shared canonical/native presentation builder; no selection or label inference."""
    native_path = Path(recipe["nativeChunksPath"])
    chunks = [json.loads(line) for line in native_path.read_text(encoding="utf-8").splitlines()]
    config = load_bookrag_config(root)
    tree_path = root / config.bundle_path / "citation-tree.json"
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    node_ids = [node["nodeId"] for doc in tree["documents"] for node in doc["nodes"]]
    sources = bookrag_sources(root)
    bridge = CanonicalChunkBridge(chunks=chunks, node_ids=node_ids, sources=sources)
    chunks_by_id = {c["id"]: c for c in chunks}
    presentation = CanonicalHeadingPresentation(sources)
    controls, source_review = [], []
    for pair in recipe["pairs"]:
        prefix = f"node:{pair['documentId']}:attached_regulation:"
        families = []
        for address in pair["familyRoots"]:
            target = prefix + address
            members = tuple(node for node in node_ids if node == target
                            or node.startswith(target + ":"))
            group = sources.resolve_group(target, members)
            families.append(Evidence(
                node_id=target, document_id=group.document_id, text=group.excerpt,
                hierarchy_path=group.hierarchy_path, page_start=group.canonical_page_start,
                page_end=group.canonical_page_end, covered_node_ids=members,
                retrieval_methods=(RetrievalMethod.TREE,), score=1,
            ))
        native = []
        for identifier in pair["nativeChunkIds"]:
            chunk = chunks_by_id[identifier]
            native.append(NativeHit(identifier, chunk["text"], chunk["metadata"]["source"],
                                    chunk["metadata"], 1))
        formats = {"NATIVE": presentation(bridge.convert(native, method="B2_HYBRID")),
                   "FAMILY": presentation(tuple(families))}
        for fmt, evidence in formats.items():
            if not evidence or sum(len(e.text.encode("utf-8")) for e in evidence) > 36000:
                raise ValueError("Fixed source context missing or over budget")
            catalog = quote_catalog(evidence, sources)
            for suffix in pair["requiredOwnNodes"]:
                target = prefix + suffix
                candidates = [row for row in catalog if row["nodeId"] == target]
                if not candidates:
                    raise ValueError("Required intrinsic source missing from fixed context")
                source_review.append({"pairId": pair["pairId"], "format": fmt,
                    "nodeId": target, "canonical": sources.resolve_own(target).model_dump(
                        mode="json", by_alias=True), "visibleSpans": candidates})
        for control in pair["controls"]:
            controls.append(dict(control) | {"pairId": pair["pairId"],
                "context": {}, "documentId": pair["documentId"],
                "nativeChunkIds": pair["nativeChunkIds"],
                "formats": {fmt: [e.model_dump(mode="json", by_alias=True) for e in items]
                            for fmt, items in formats.items()}})
    return controls, source_review, native_path


def validate_question_bound(root: Path, freeze: Path) -> dict[str, Any]:
    if freeze.is_symlink() or not freeze.resolve().is_relative_to(root.resolve() / "tmp"):
        raise ValueError("Unsafe freeze path")
    manifest: dict[str, Any] = json.loads(freeze.read_text(encoding="utf-8"))
    if manifest["schemaVersion"] != "question-bound-freeze-v1" or manifest["policy"] != POLICY:
        raise ValueError("Question-bound policy drift")
    if manifest["slots"] != question_bound_pairs(manifest["cases"]):
        raise ValueError("Question-bound pair/order drift")
    if not _inputs_unchanged(manifest) or authored_inputs(root) != manifest["authoredHashes"]:
        raise ValueError("Question-bound input drift")
    expected = json.loads(json.dumps(_build_manifest(root), ensure_ascii=False))
    if manifest != expected:
        raise ValueError("Question-bound derived controls/source review drift")
    return manifest
