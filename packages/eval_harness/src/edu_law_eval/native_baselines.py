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
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.workflow.article_merge import cap_context_bytes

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


_EMBEDDER_ATTRIBUTES = (
    "model_name",
    "revision",
    "dimension",
    "query_prefix",
    "passage_prefix",
    "max_sequence_length",
)


def _check_embedder(embedder: Any) -> None:
    if (
        embedder is None
        or not callable(getattr(embedder, "encode_query", None))
        or any(
            getattr(embedder, name, None) != value
            for name, value in zip(_EMBEDDER_ATTRIBUTES, ENCODER_CONTRACT.values(), strict=True)
        )
    ):
        raise ValueError("An injected pinned embedder is required; model download is forbidden")


def _native_log(repository_root: Path, log_path: Path) -> Path:
    log = log_path.resolve()
    temp_root = (repository_root.resolve() / "tmp").resolve()
    if not log.is_relative_to(temp_root) or log == temp_root:
        raise ValueError("Native logger configuration must stay under repository tmp")
    return log


def _hybrid_settings(paths: BaselinePaths, log: Path, **options: Any) -> Any:
    """Native HybridRAG settings on the pinned shared index; call inside ``_native_imports``.
    ``options`` are extra baseline settings (the T167-C answer profile and budget)."""
    dense_config = importlib.import_module("standard_rag.config")
    hybrid_config = importlib.import_module("hybrid_rag.config")
    dense_settings = dense_config.Settings(
        project_root=paths.hybrid_repo,
        corpus_dir=paths.corpus_dir,
        corpus_files=tuple(doc + ".md" for doc in DOCUMENT_IDS),
        index_dir=paths.dense_index,
        log_path=log,
        **ENCODER_CONTRACT,
    )
    return hybrid_config.Settings(
        project_root=paths.hybrid_repo,
        standard=dense_settings,
        bm25_index_dir=paths.bm25_index,
        log_path=log,
        **options,
    )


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
    _check_embedder(embedder)
    log = _native_log(repository_root, log_path)
    with _native_imports(paths):
        graph_config = importlib.import_module("kg_rag.config")
        hybrid_runtime = importlib.import_module("hybrid_rag.runtime")
        graph_runtime = importlib.import_module("kg_rag.runtime")
        hybrid_settings = _hybrid_settings(paths, log)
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


class NativePromptGenerator:
    """The baseline's own prompt (``build_messages``) sent through the caller's text completion,
    so the answer LLM is the one the comparison pins rather than the checkout's client."""

    def __init__(self, build_messages: Callable[[str, Any], list[dict[str, str]]],
                 complete_text: Callable[[list[dict[str, str]]], str],
                 postprocess: Callable[[str], str] | None = None) -> None:
        self._build_messages, self._complete_text = build_messages, complete_text
        self._postprocess = postprocess
        self.last_raw: str | None = None

    def generate(self, question: str, evidences: list[Any]) -> str:
        # As the native generator: stripped content, empty output is an error. ``postprocess``
        # runs before the native citation check sees the text (T167-B thinking leak).
        self.last_raw = None
        self.last_raw = self._complete_text(self._build_messages(question, evidences))
        content = self.last_raw.strip()
        if self._postprocess is not None:
            content = self._postprocess(content).strip()
        if not content:
            raise RuntimeError("Answer generation returned empty content")
        return content


class BudgetedRetriever:
    """The native retriever at ``depth`` candidates, cut to ``budget`` bytes by the Adaptive
    rule (``cap_context_bytes``: order kept, a unit that no longer fits is skipped), so the
    baseline answers from the same context budget as Adaptive (T167-B, user 06/11)."""

    def __init__(self, inner: Any, *, depth: int, budget: int) -> None:
        if depth < 1 or budget < 1:
            raise ValueError("Candidate depth and context budget must be positive")
        self.inner, self.depth, self.budget = inner, depth, budget

    def retrieve_with_trace(self, question: str, top_k: int) -> Any:
        # ``top_k`` from ``answer`` is the native default; the budget decides the size here.
        trace = self.inner.retrieve_with_trace(question, self.depth)
        return replace(trace, evidences=self.cap(trace.evidences))

    def retrieve(self, question: str, top_k: int) -> list[Any]:
        return list(self.retrieve_with_trace(question, top_k).evidences)

    def cap(self, evidences: list[Any]) -> list[Any]:
        return list(cap_context_bytes(cast(Any, evidences), self.budget))


@contextmanager
def open_native_hybrid_pipeline(
    paths: BaselinePaths,
    *,
    embedder: Any,
    repository_root: Path,
    log_path: Path,
    complete_text: Callable[[list[dict[str, str]]], str],
    wrap_generator: Callable[[Any], Any] = lambda generator: generator,
    context_bytes: int | None = None,
    candidate_depth: int = 40,
    postprocess: Callable[[str], str] | None = None,
) -> Iterator[Any]:
    """The native HybridRAG pipeline answering through ``complete_text`` (T167).

    ``answer`` runs unchanged: native top-k retrieval, the native prompt and its fail-closed
    ``[E<n>]`` citation check. Only the LLM call is the caller's, so every compared system
    answers with the same pinned model (T167-Q, user 02/11). ``wrap_generator`` lets the
    caller meter calls. ``context_bytes`` replaces the native top-k by a byte budget
    (``BudgetedRetriever``); ``postprocess`` cleans the model text before the citation check.
    The native query log is written under repository tmp.
    """
    _check_embedder(embedder)
    log = _native_log(repository_root, log_path)
    with _native_imports(paths):
        hybrid_runtime = importlib.import_module("hybrid_rag.runtime")
        generator_module = importlib.import_module("standard_rag.generator")
        generator = wrap_generator(
            NativePromptGenerator(generator_module.build_messages, complete_text, postprocess))
        pipeline = hybrid_runtime.load_pipeline(
            _hybrid_settings(paths, log), embedder=embedder, generator=generator)
        if context_bytes is not None:
            pipeline.retriever = BudgetedRetriever(
                pipeline.retriever, depth=candidate_depth, budget=context_bytes)
        yield pipeline


# The Adaptive client's retryable output codes; the baseline asks again for these (T167-C).
_RETRYABLE_OUTPUT_CODES = frozenset({"TRUNCATED", "INCOMPLETE", "EMPTY_CONTENT", "INVALID_JSON"})


@dataclass(frozen=True)
class GroundedHybrid:
    """The baseline pipeline in its ``GROUNDED_V1`` answer profile, with the baseline's own
    context rule so a harness can check the answer context against the uncut ranking."""

    pipeline: Any
    pack: Callable[[list[Any], int], list[Any]]
    context_bytes: int
    candidate_depth: int

    def ranking(self, question: str) -> list[Any]:
        return list(self.pipeline.retriever.retrieve_with_trace(
            question, self.candidate_depth).evidences)

    def expected_context(self, ranking: list[Any]) -> list[Any]:
        return list(self.pack(ranking, self.context_bytes))


@contextmanager
def open_grounded_hybrid_pipeline(
    paths: BaselinePaths,
    *,
    embedder: Any,
    repository_root: Path,
    log_path: Path,
    complete_json: Callable[[list[dict[str, str]], dict[str, Any]], str],
    context_bytes: int = 24000,
    candidate_depth: int = 40,
) -> Iterator[GroundedHybrid]:
    """T167-C (user 10/11): the baseline's own ``GROUNDED_V1`` answer stage
    (``hybrid_rag.grounded``) answering through the caller's JSON-schema completion.

    A ``ProviderResponseError`` with a retryable output code becomes the baseline's
    ``LLMOutputError``, so the baseline asks again exactly as with its own client; any other
    error propagates. Retrieval, packing, checks, Verifier and repair are the checkout's code.
    """
    _check_embedder(embedder)
    log = _native_log(repository_root, log_path)
    with _native_imports(paths):
        hybrid_runtime = importlib.import_module("hybrid_rag.runtime")
        grounded = importlib.import_module("hybrid_rag.grounded")

        def complete(messages: Any, schema: Any) -> str:
            try:
                return complete_json([dict(m) for m in messages], dict(schema))
            except ProviderResponseError as exc:
                if exc.code.value in _RETRYABLE_OUTPUT_CODES:
                    raise grounded.LLMOutputError(exc.code.value) from exc
                raise

        settings = _hybrid_settings(paths, log, answer_profile="GROUNDED_V1",
                                    answer_context_bytes=context_bytes,
                                    answer_candidate_depth=candidate_depth)
        pipeline = hybrid_runtime.load_pipeline(
            settings, embedder=embedder, answerer=grounded.GroundedAnswerer(complete))
        yield GroundedHybrid(pipeline, grounded.pack_balanced_context, context_bytes,
                             candidate_depth)
