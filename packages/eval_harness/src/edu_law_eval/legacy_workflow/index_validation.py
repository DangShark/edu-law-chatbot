from pathlib import Path

from edu_law_rag.retrieval.standard.index import (
    LOCKED_DOCUMENT_IDS,
    IndexManifest,
    StandardIndexConfig,
    load_index_config,
    sha256_file,
)


def _resolve(root: Path, relative: Path) -> Path:
    return relative if relative.is_absolute() else root / relative


def validate_standard_index(root: Path, config_path: Path) -> StandardIndexConfig:
    config = load_index_config(config_path)
    manifest_path = _resolve(root, config.manifest_path)
    if not manifest_path.is_file():
        raise FileNotFoundError("Standard index manifest is missing")
    tree_path = _resolve(root, config.clean_tree_path)
    index_path = _resolve(root, config.index_path)
    if not tree_path.is_file() or not index_path.is_dir():
        raise FileNotFoundError("Standard index or clean Tree is missing")
    manifest = IndexManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    if (
        manifest.collection_name != config.collection_name
        or manifest.clean_tree_sha256 != sha256_file(tree_path)
        or manifest.config_sha256 != sha256_file(config_path)
        or manifest.dense_model != config.dense_model
        or manifest.dense_model_revision != config.dense_model_revision
        or (
            config.dense_dimension is not None
            and manifest.dense_dimension != config.dense_dimension
        )
        or manifest.dense_query_prefix != config.dense_query_prefix
        or manifest.dense_passage_prefix != config.dense_passage_prefix
        or manifest.dense_max_sequence_length != config.dense_max_sequence_length
        or manifest.sparse_model != config.sparse_model
        or set(manifest.document_ids) != LOCKED_DOCUMENT_IDS
    ):
        raise ValueError("Standard index manifest does not match locked runtime artifacts")
    return config
