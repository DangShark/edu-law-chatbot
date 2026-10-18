"""Serial, read-only access to the original baseline retrievers for evaluation.

This is a trusted-operator CLI boundary, not an API plugin loader. Run the
inventory first. Do not use inside a concurrent web process: Python's import
path and bytecode policy are process-global. No generator or pipeline query
method is called, so native query loggers remain unused.
"""

from __future__ import annotations

import importlib
import math
import sys
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edu_law_eval.baseline_inventory import DOCUMENT_IDS, ENCODER_CONTRACT, BaselinePaths

_IMPORT_LOCK = threading.RLock()
# B1 Dense (standard_RAG) was dropped from the thesis baselines on 16/10/2026;
# ``standard_rag`` remains only as the shared library inside hybrid_RAG. The B1
# label stays known so historical protocols can replay saved runs with injected
# retrievers; ``open_native_retrievers`` loads only B2/B3.
_IDENTITIES = {
    "B1_DENSE": "DENSE_ONLY",
    "B2_HYBRID": "DENSE_BM25_RRF",
    "B3_GRAPH": "ENTITY_GRAPH_TRAVERSAL",
}


@dataclass(frozen=True)
class NativeHit:
    chunk_id: str
    text: str
    source: str
    metadata: dict[str, Any]
    score: float


class NativeRetrievers:
    """Preserve native IDs, text, scores and order; never expand or rerank hits."""

    def __init__(self, retrievers: Mapping[str, Any]) -> None:
        if not retrievers or set(retrievers) - set(_IDENTITIES):
            raise ValueError("Unknown native baseline method")
        self._retrievers = dict(retrievers)
        self._identities = {method: _IDENTITIES[method] for method in retrievers}
        self._closed = False

    @property
    def identities(self) -> dict[str, str]:
        return dict(self._identities)

    def close(self) -> None:
        self._closed = True
        self._retrievers.clear()

    def retrieve(self, method: str, question: str, *, top_k: int) -> tuple[NativeHit, ...]:
        if self._closed:
            raise RuntimeError("Native baseline scope is closed")
        if (
            method not in self._retrievers
            or not question.strip()
            or isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or not 1 <= top_k <= 100
        ):
            raise ValueError("Invalid native method/question/top_k")
        raw = self._retrievers[method].retrieve(question, top_k=top_k)
        hits = []
        for item in raw:
            chunk_id = getattr(item, "id", None)
            text = getattr(item, "text", None)
            source = getattr(item, "source", None)
            metadata = getattr(item, "metadata", None)
            score = getattr(item, "score", None)
            if (
                not isinstance(chunk_id, str)
                or not chunk_id.strip()
                or not isinstance(text, str)
                or not text.strip()
                or not isinstance(source, str)
                or not source.strip()
                or not isinstance(metadata, dict)
                or metadata.get("document_id") not in DOCUMENT_IDS
                or isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
            ):
                raise ValueError("Native retriever returned invalid evidence")
            hits.append(NativeHit(chunk_id, text, source, dict(metadata), float(score)))
        if len(hits) > top_k or len({hit.chunk_id for hit in hits}) != len(hits):
            raise ValueError("Native retriever returned duplicate or excess evidence")
        return tuple(hits)


def _check_origins(roots: Mapping[str, Path]) -> None:
    for name, module in tuple(sys.modules.items()):
        root = roots.get(name.split(".")[0])
        if root is None:
            continue
        origin = getattr(module, "__file__", None)
        if not origin or not Path(origin).resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unexpected baseline module origin: {name}")


@contextmanager
def _native_imports(paths: BaselinePaths) -> Iterator[None]:
    roots = {
        "standard_rag": paths.shared_library,
        "hybrid_rag": paths.hybrid_repo / "hybrid_rag",
        "kg_rag": paths.graph_repo / "kg_rag",
    }
    with _IMPORT_LOCK:
        _check_origins(roots)
        before_modules = set(sys.modules)
        before_path, before_bytecode = list(sys.path), sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        sys.path[:0] = [str(paths.hybrid_repo), str(paths.graph_repo)]
        try:
            yield
            _check_origins(roots)
        finally:
            sys.path[:] = before_path
            sys.dont_write_bytecode = before_bytecode
            for name in set(sys.modules) - before_modules:
                if name.split(".")[0] in roots:
                    del sys.modules[name]


@contextmanager
def open_native_retrievers(
    paths: BaselinePaths,
    *,
    embedder: Any,
    repository_root: Path,
    log_path: Path,
    graph_options: Mapping[str, Any] | None = None,
) -> Iterator[NativeRetrievers]:
    """Load the HybridRAG and GraphRAG native runtimes with an injected encoder.

    Native runtime validators check their corpus/index/graph. The injected
    encoder must expose the original Embedder query interface and pinned model
    metadata; no fallback downloads or environment/provider discovery occur.
    GraphRAG does not use the encoder. Logs are never written by this interface.
    """
    attributes = (
        "model_name",
        "revision",
        "dimension",
        "query_prefix",
        "passage_prefix",
        "max_sequence_length",
    )
    if (
        embedder is None
        or not callable(getattr(embedder, "encode_query", None))
        or any(
            getattr(embedder, name, None) != value
            for name, value in zip(attributes, ENCODER_CONTRACT.values(), strict=True)
        )
    ):
        raise ValueError("An injected pinned embedder is required; model download is forbidden")
    log = log_path.resolve()
    temp_root = (repository_root.resolve() / "tmp").resolve()
    if not log.is_relative_to(temp_root) or log == temp_root:
        raise ValueError("Native logger configuration must stay under repository tmp")
    with _native_imports(paths):
        dense_config = importlib.import_module("standard_rag.config")
        hybrid_config = importlib.import_module("hybrid_rag.config")
        graph_config = importlib.import_module("kg_rag.config")
        hybrid_runtime = importlib.import_module("hybrid_rag.runtime")
        graph_runtime = importlib.import_module("kg_rag.runtime")
        dense_settings = dense_config.Settings(
            project_root=paths.hybrid_repo,
            corpus_dir=paths.corpus_dir,
            corpus_files=tuple(doc + ".md" for doc in DOCUMENT_IDS),
            index_dir=paths.dense_index,
            log_path=log,
            **ENCODER_CONTRACT,
        )
        hybrid_settings = hybrid_config.Settings(
            project_root=paths.hybrid_repo,
            standard=dense_settings,
            bm25_index_dir=paths.bm25_index,
            log_path=log,
        )
        graph_settings = graph_config.Settings(
            project_root=paths.graph_repo,
            corpus_dir=paths.corpus_dir,
            shared_index_dir=paths.dense_index,
            data_dir=paths.graph_dir,
            log_path=log,
            # T142: GraphRAG retrieval mode/parameters; None keeps the original LEGACY_V1.
            **dict(graph_options or {}),
        )
        local_search = getattr(graph_settings, "retrieval_mode", "LEGACY_V1") != "LEGACY_V1"
        suite = NativeRetrievers(
            {
                "B2_HYBRID": hybrid_runtime.load_pipeline(
                    hybrid_settings, embedder=embedder, generator=None
                ).retriever,
                "B3_GRAPH": graph_runtime.load_pipeline(
                    graph_settings, generator=None,
                    **({"embedder": embedder} if local_search else {}),
                ).retriever,
            }
        )
        try:
            yield suite
        finally:
            suite.close()
