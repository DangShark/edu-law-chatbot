"""Pinned local AITeamVN encoder; choose CUDA only when the active torch supports it."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.hierarchical_rag.bundle import MODEL_ID, MODEL_REVISION, sha256
from edu_law_rag.retrieval.standard.embeddings import SentenceTransformerDenseEncoder

MODEL_FILES = (
    "config.json",
    "config_sentence_transformers.json",
    "model.safetensors",
    "modules.json",
    "sentencepiece.bpe.model",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "1_Pooling/config.json",
)


def import_model(source: Path, destination: Path) -> None:
    if destination.exists():
        raise ValueError("Model import requires a new cache directory")
    for relative in MODEL_FILES:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    manifest = {
        "modelId": MODEL_ID,
        "revision": MODEL_REVISION,
        "files": {relative: sha256(destination / relative) for relative in MODEL_FILES},
    }
    (destination / "model-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def validate_model(root: Path, model_path: Path) -> Path:
    path = (root / model_path).resolve()
    if not path.is_relative_to((root / "data/model_cache").resolve()):
        raise ValueError("HierarchicalRAG model cache must be inside the repository")
    manifest = json.loads((path / "model-manifest.json").read_text(encoding="utf-8"))
    if (manifest["modelId"], manifest["revision"]) != (MODEL_ID, MODEL_REVISION):
        raise ValueError("HierarchicalRAG model revision mismatch")
    if set(manifest["files"]) != set(MODEL_FILES):
        raise ValueError("HierarchicalRAG model manifest omits required files")
    if any(sha256(path / relative) != expected for relative, expected in manifest["files"].items()):
        raise ValueError("HierarchicalRAG model weight/tokenizer hash mismatch")
    return path


def load_encoder(root: Path, model_path: Path) -> SentenceTransformerDenseEncoder:
    path = validate_model(root, model_path)
    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    kwargs: dict[str, Any] = {"torch_dtype": torch.float16} if device == "cuda" else {}
    model = SentenceTransformer(
        str(path),
        device=device,
        local_files_only=True,
        trust_remote_code=False,
        model_kwargs=kwargs,
    )
    return SentenceTransformerDenseEncoder(
        MODEL_ID,
        revision=MODEL_REVISION,
        dimension=1024,
        query_prefix="",
        passage_prefix="",
        max_sequence_length=2048,
        model=model,
        batch_size=4,
    )
