"""BOOKRAG_V5_EXPERIMENT: hash-bound, resumable ER to review candidates only."""

from __future__ import annotations

import hashlib
import importlib
import json
from collections.abc import Callable
from pathlib import Path

from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset
from pydantic import Field

from edu_law_rag.graph.entities.gradient_backend import GradientModels, ModelGradientBackend
from edu_law_rag.graph.entities.gradient_candidate import build_gradient_candidate
from edu_law_rag.graph.entities.gradient_contracts import RawExtractionArtifact
from edu_law_rag.graph.entities.gradient_journal import CallJournal, json_bytes, write_immutable
from edu_law_rag.graph.entities.gradient_models import MODEL_CONFIG, LocalGradientModels
from edu_law_rag.graph.entities.gradient_provenance import verify_raw_journal
from edu_law_rag.graph.entities.gradient_repair_journal import (
    REPAIR_PROMPT_VERSION,
    RepairingCallJournal,
)
from edu_law_rag.graph.entities.gradient_run import experiment_directory
from edu_law_rag.graph.entities.gradient_selection import DEFAULT_SELECTION_POLICY
from edu_law_rag.graph.entities.gradient_state import GradientState, resolve_source_unit
from edu_law_rag.graph.entities.gradient_synthesis import synthesize_descriptions
from edu_law_rag.providers.chat import JsonChatProvider
from edu_law_rag.retrieval.contracts import ContractModel

WEIGHT_SHA256 = {
    "embedding": "1f2debafdf03659e8273022a3e902b94deec73cd20c2b7262ab7e21630163f6d",
    "reranker": "1cecccab406ec6d3f13da8ccdc5e853a1372e51845322163655ab530d3730071",
}


class ERCheckpoint(ContractModel):
    raw_input_sha256: str
    config_sha256: str
    completed_unit_count: int = Field(ge=0)
    state_sha256: str
    state: GradientState


def _state_hash(state: GradientState) -> str:
    return hashlib.sha256(state.model_dump_json(by_alias=True).encode("utf-8")).hexdigest()


def _verify_weights(root: Path) -> None:
    for role in ("embedding", "reranker"):
        model_name = str(MODEL_CONFIG[role + "Model"])
        revision = str(MODEL_CONFIG[role + "Revision"])
        if role == "embedding":
            huggingface_hub = importlib.import_module("huggingface_hub")
            snapshot = Path(
                huggingface_hub.snapshot_download(
                    repo_id=model_name,
                    revision=revision,
                    local_files_only=True,
                )
            )
            path = snapshot / "model.safetensors"
        else:
            weights = root / "data/model_cache/graph-v5-v2/weights"
            path = (
                weights
                / ("models--" + model_name.replace("/", "--"))
                / "snapshots"
                / revision
                / "model.safetensors"
            )
            if not path.resolve().is_relative_to(weights):
                raise ValueError("model weight path escapes its fixed cache")
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != WEIGHT_SHA256[role]:
            raise ValueError("local model weight hash differs from pinned public artifact")


def _validate_checkpoint(
    checkpoint: ERCheckpoint, raw: RawExtractionArtifact, raw_hash: str, config_hash: str
) -> None:
    if checkpoint.raw_input_sha256 != raw_hash or checkpoint.config_sha256 != config_hash:
        raise ValueError("checkpoint input/config mismatch")
    if checkpoint.state_sha256 != _state_hash(checkpoint.state):
        raise ValueError("checkpoint state hash mismatch")
    count = checkpoint.completed_unit_count
    if count > len(raw.units):
        raise ValueError("checkpoint exceeds source coverage")
    units = raw.units[:count]
    if checkpoint.state.completed_context_ids != tuple(u.context_id for u in units):
        raise ValueError("checkpoint source order mismatch")
    if set(checkpoint.state.mention_redirects) != {e.mention_id for u in units for e in u.entities}:
        raise ValueError("checkpoint mention coverage mismatch")


def _load_parent_checkpoint(
    *,
    base: Path,
    parent_run: Path,
    raw: RawExtractionArtifact,
    raw_hash: str,
    execution_mode: str,
) -> tuple[ERCheckpoint, str, str]:
    parent = parent_run.resolve()
    runs = (base / "er-runs").resolve()
    if parent.parent != runs:
        raise ValueError("parent ER run must be a direct child of the experiment run directory")
    config_path = parent / "config.json"
    config_bytes = config_path.read_bytes()
    config_hash = hashlib.sha256(config_bytes).hexdigest()
    if parent.name != config_hash[:16]:
        raise ValueError("parent ER directory does not match its config hash")
    config = json.loads(config_bytes)
    if (
        config.get("executionMode") != execution_mode
        or config.get("rawInputSha256") != raw_hash
        or config.get("models") != MODEL_CONFIG
        or config.get("weightSha256") != WEIGHT_SHA256
        or config.get("policy")
        != DEFAULT_SELECTION_POLICY.model_dump(mode="json", by_alias=True)
    ):
        raise ValueError("parent ER configuration is not compatible with this continuation")
    checkpoints = sorted((parent / "checkpoints").glob("*.json"))
    if not checkpoints:
        raise ValueError("parent ER run has no verified checkpoint")
    checkpoint_path = checkpoints[-1]
    if checkpoint_path.resolve() != checkpoint_path:
        raise ValueError("parent checkpoint path must not be redirected")
    checkpoint_bytes = checkpoint_path.read_bytes()
    checkpoint = ERCheckpoint.model_validate_json(checkpoint_bytes)
    _validate_checkpoint(checkpoint, raw, raw_hash, config_hash)
    return checkpoint, config_hash, hashlib.sha256(checkpoint_bytes).hexdigest()


def run_gradient_er(
    repository_root: Path,
    provider: JsonChatProvider,
    *,
    models: GradientModels | None = None,
    checkpoint_interval: int = 25,
    synthesis_workers: int = 8,
    progress: Callable[[str], None] | None = None,
    retry_failed: bool = False,
    resume_parent_run: Path | None = None,
) -> dict[str, object]:
    if not 1 <= checkpoint_interval <= 100:
        raise ValueError("invalid checkpoint interval")
    if provider.model not in {"deepseek-flash", "DeepSeek-V4-Flash"}:
        raise ValueError("ER requires the locked DeepSeek Flash model")
    root = repository_root.resolve()
    base = experiment_directory(root)
    tree_path = root / "data/processed/clean-tree-v1-1.json"
    raw_path = base / "raw-extraction.json"
    if tree_path.resolve() != tree_path or raw_path.resolve() != raw_path:
        raise ValueError("ER source paths must not be redirected")
    tree_bytes = tree_path.read_bytes()
    raw_bytes = raw_path.read_bytes()
    verify_raw_journal(root, tree_bytes=tree_bytes, raw_bytes=raw_bytes)
    raw = RawExtractionArtifact.model_validate_json(raw_bytes)
    raw_hash = hashlib.sha256(raw_bytes).hexdigest()
    tree = PublishedCleanTreeDataset.model_validate_json(tree_bytes)
    node_docs = {n.node_id: n.document_id for d in tree.documents for n in d.nodes}
    mode = "OFFLINE_TEST_DOUBLE" if models is not None else "LIVE_PINNED_MODELS"
    if models is None:
        _verify_weights(root)
        models = LocalGradientModels(root / "data/model_cache/graph-v5-v2", allow_download=False)
    parent_checkpoint: ERCheckpoint | None = None
    parent_config_hash: str | None = None
    parent_checkpoint_hash: str | None = None
    if resume_parent_run is not None:
        parent_checkpoint, parent_config_hash, parent_checkpoint_hash = _load_parent_checkpoint(
            base=base,
            parent_run=resume_parent_run,
            raw=raw,
            raw_hash=raw_hash,
            execution_mode=mode,
        )
    source_files = (
        "gradient_er_run.py",
        "gradient_state.py",
        "gradient_selection.py",
        "gradient_backend.py",
        "gradient_vectors.py",
        "gradient_models.py",
        "gradient_synthesis.py",
        "gradient_candidate.py",
        "gradient_provenance.py",
        "gradient_journal.py",
        "gradient_repair_journal.py",
        "gradient_contracts.py",
    )
    code_hashes = {
        name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in source_files
    }
    config_bytes = json_bytes(
        {
            "experiment": "BOOKRAG_V5_EXPERIMENT",
            "executionMode": mode,
            "rawInputSha256": raw_hash,
            "models": MODEL_CONFIG,
            "weightSha256": WEIGHT_SHA256,
            "policy": DEFAULT_SELECTION_POLICY.model_dump(mode="json", by_alias=True),
            "sourceCodeSha256": code_hashes,
            "checkpointInterval": checkpoint_interval,
            "llmModel": provider.model,
            "llmMaxTokens": 8192,
            "llmTimeoutSeconds": 180,
            "repairEnabled": retry_failed,
            "repairPromptVersion": REPAIR_PROMPT_VERSION if retry_failed else None,
            "resumeParentConfigSha256": parent_config_hash,
            "resumeCheckpointSha256": parent_checkpoint_hash,
            "resumeCompletedUnitCount": (
                parent_checkpoint.completed_unit_count if parent_checkpoint else None
            ),
        }
    )
    config_hash = hashlib.sha256(config_bytes).hexdigest()
    directory = base / "er-runs" / config_hash[:16]
    write_immutable(directory / "config.json", config_bytes)
    base_journal = CallJournal(
        directory / "llm-calls", provider, config_sha256=config_hash
    )
    journal: CallJournal | RepairingCallJournal = base_journal
    if retry_failed:
        repair_config = json_bytes(
            {
                "parentConfigSha256": config_hash,
                "repairPromptVersion": REPAIR_PROMPT_VERSION,
                "retryAttempts": 3,
                "maxApiCalls": 10000,
            }
        )
        repair_config_hash = hashlib.sha256(repair_config).hexdigest()
        write_immutable(directory / "repair-config.json", repair_config)
        journal = RepairingCallJournal(
            base=base_journal,
            repair=CallJournal(
                directory / "llm-repair-calls",
                provider,
                config_sha256=repair_config_hash,
            ),
        )
    backend = ModelGradientBackend(models, journal)
    checkpoint_paths = sorted((directory / "checkpoints").glob("*.json"))
    state = parent_checkpoint.state if parent_checkpoint else GradientState()
    start = parent_checkpoint.completed_unit_count if parent_checkpoint else 0
    if checkpoint_paths:
        if checkpoint_paths[-1].resolve() != checkpoint_paths[-1]:
            raise ValueError("checkpoint path must not be redirected")
        checkpoint = ERCheckpoint.model_validate_json(checkpoint_paths[-1].read_bytes())
        _validate_checkpoint(checkpoint, raw, raw_hash, config_hash)
        state = checkpoint.state
        start = checkpoint.completed_unit_count
    if progress:
        progress(f"ER resume {start}/{len(raw.units)} entities={len(state.entities)}")
    for index in range(start, len(raw.units)):
        unit = raw.units[index]
        state = resolve_source_unit(
            state, unit, document_id=node_docs[unit.source_node_id], backend=backend
        )
        count = index + 1
        if count % checkpoint_interval == 0 or count == len(raw.units):
            checkpoint = ERCheckpoint(
                raw_input_sha256=raw_hash,
                config_sha256=config_hash,
                completed_unit_count=count,
                state_sha256=_state_hash(state),
                state=state,
            )
            write_immutable(
                directory / "checkpoints" / f"{count:05d}.json",
                (checkpoint.model_dump_json(indent=2, by_alias=True) + "\n").encode("utf-8"),
            )
        if progress:
            progress(
                f"ER {count}/{len(raw.units)} entities={len(state.entities)} "
                f"mentions={len(state.mention_redirects)} llm_calls={journal.calls}"
            )
    bundle = build_gradient_candidate(tree_bytes=tree_bytes, raw_bytes=raw_bytes, state=state)
    descriptions = synthesize_descriptions(
        state, journal, workers=synthesis_workers, progress=progress
    )
    artifacts = {
        "graph-v5-candidate.json": bundle.graph.model_dump(mode="json", by_alias=True),
        "entity-tree-mapping-v5-candidate.json": bundle.mapping.model_dump(
            mode="json", by_alias=True
        ),
        "er-state.json": state.model_dump(mode="json", by_alias=True),
        "entity-descriptions.json": [
            d.model_dump(mode="json", by_alias=True) for d in descriptions
        ],
        "relation-lineage.json": [
            r.model_dump(mode="json", by_alias=True) for r in bundle.relation_lineage
        ],
        "review-required.json": {
            "reviewStatus": "UNREVIEWED",
            "semanticReview": "REQUIRED",
            "regulatesPrecisionReview": "REQUIRED",
            "ownershipReview": "REQUIRED",
            "pendingIsolateEntityIds": bundle.pending_isolate_entity_ids,
            "collapsedRelationIds": [
                r.raw_relation_id
                for r in bundle.relation_lineage
                if r.canonical_relation_id is None
            ],
        },
    }
    hashes = {}
    for name, artifact in artifacts.items():
        content = json_bytes(artifact)
        write_immutable(directory / name, content)
        hashes[name] = hashlib.sha256(content).hexdigest()
    result: dict[str, object] = {
        "status": "CANDIDATE_READY_FOR_REVIEW",
        "executionMode": mode,
        "reviewStatus": "UNREVIEWED",
        "rawInputSha256": raw_hash,
        "configSha256": config_hash,
        "graphPath": str(directory / "graph-v5-candidate.json"),
        "mappingPath": str(directory / "entity-tree-mapping-v5-candidate.json"),
        "entityCount": len(bundle.graph.entities),
        "relationCount": len(bundle.graph.relations),
        "sourceUnitCount": len(raw.units),
        "artifactSha256": hashes,
        "resumeParentConfigSha256": parent_config_hash,
    }
    write_immutable(directory / "candidate-manifest.json", json_bytes(result))
    return result
