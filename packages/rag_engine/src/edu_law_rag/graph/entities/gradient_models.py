"""BOOKRAG_V5_EXPERIMENT: revision-pinned local models with hash-bound inference cache.

Optional dependencies are loaded only during real model inference. No remote code,
pickle weights, implicit model substitution or hidden vector truncation is allowed.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from edu_law_rag.graph.entities.gradient_journal import json_bytes, write_immutable

MODEL_CONFIG = {
    "embeddingModel": "AITeamVN/Vietnamese_Embedding",
    "embeddingRevision": "dea33aa1ab339f38d66ae0a40e6c40e0a9249568",
    "rerankerModel": "AITeamVN/Vietnamese_Reranker",
    "rerankerRevision": "f536976248403314225d7fdfdbc87f0e9516a54e",
    "embeddingDimension": 1024,
    "embeddingPrefix": "",
    "truncateDimension": None,
    "normalizeEmbeddings": True,
    "embeddingMaxTokens": 2048,
    "rerankerMaxTokens": 512,
    "batchSize": 4,
    "device": "cpu",
    "dtype": "float32",
    "torchThreads": 4,
    "rerankerScore": "RAW_SINGLE_LOGIT",
    "gradientScoreTransform": "SIGMOID_ONCE",
    "trustRemoteCode": False,
    "useSafetensors": True,
}

Encoder = Callable[[tuple[str, ...]], tuple[tuple[float, ...], ...]]
Reranker = Callable[[str, tuple[str, ...]], tuple[float, ...]]


class LocalGradientModels:
    def __init__(
        self,
        directory: Path,
        *,
        allow_download: bool = False,
        encoder: Encoder | None = None,
        reranker: Reranker | None = None,
    ) -> None:
        self.directory = directory.absolute()
        self.allow_download = allow_download
        self._encoder = encoder or self._encode_model
        self._reranker = reranker or self._rerank_model
        self._embedding_model: Any = None
        self._reranking_model: Any = None
        self._tokenizer: Any = None
        self._vectors: dict[str, tuple[float, ...]] = {}
        self._config = json_bytes(MODEL_CONFIG)
        config_sha256 = hashlib.sha256(self._config).hexdigest()
        write_immutable(
            self.directory / "model-configs" / f"{config_sha256}.json",
            self._config,
        )

    def _cache_path(self, kind: str, inputs: object) -> Path:
        key = hashlib.sha256(self._config + json_bytes(inputs)).hexdigest()
        return self.directory / kind / f"{key}.json"

    def _validate_vector(self, vector: tuple[float, ...]) -> None:
        if len(vector) != MODEL_CONFIG["embeddingDimension"]:
            raise ValueError("actual embedding dimension differs from locked dimension")
        if any(not math.isfinite(v) for v in vector):
            raise ValueError("embedding must be finite")
        if abs(math.sqrt(sum(v * v for v in vector)) - 1.0) > 1e-4:
            raise ValueError("embedding must be L2-normalized")

    def embed(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        missing = []
        for text in dict.fromkeys(texts):
            if text in self._vectors:
                continue
            path = self._cache_path("vectors", text)
            if path.exists():
                vector = tuple(float(v) for v in json.loads(path.read_bytes()))
                self._validate_vector(vector)
                self._vectors[text] = vector
            else:
                missing.append(text)
        if missing:
            vectors = self._encoder(tuple(missing))
            if len(vectors) != len(missing):
                raise ValueError("embedding model output count mismatch")
            for text, vector in zip(missing, vectors, strict=True):
                self._validate_vector(vector)
                write_immutable(self._cache_path("vectors", text), json_bytes(vector))
                self._vectors[text] = vector
        return tuple(self._vectors[text] for text in texts)

    def rerank(self, query: str, documents: tuple[str, ...]) -> tuple[float, ...]:
        path = self._cache_path("reranker", (query, documents))
        if path.exists():
            logits = tuple(float(v) for v in json.loads(path.read_bytes()))
        else:
            logits = self._reranker(query, documents)
        if len(logits) != len(documents) or any(not math.isfinite(v) for v in logits):
            raise ValueError("reranker returned invalid logits/count")
        write_immutable(path, json_bytes(logits))
        return logits

    def _encode_model(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        torch = importlib.import_module("torch")
        torch.set_num_threads(4)
        if self._embedding_model is None:
            sentence_transformers = importlib.import_module("sentence_transformers")
            self._embedding_model = sentence_transformers.SentenceTransformer(
                MODEL_CONFIG["embeddingModel"],
                revision=MODEL_CONFIG["embeddingRevision"],
                device="cpu",
                trust_remote_code=False,
                local_files_only=not self.allow_download,
                token=False,
                model_kwargs={"use_safetensors": True, "torch_dtype": torch.float32},
                truncate_dim=None,
            )
            self._embedding_model.max_seq_length = MODEL_CONFIG["embeddingMaxTokens"]
            dimension_getter = getattr(
                self._embedding_model, "get_embedding_dimension", None
            )
            actual_dimension = (
                dimension_getter()
                if dimension_getter is not None
                else self._embedding_model.get_sentence_embedding_dimension()
            )
            if actual_dimension != MODEL_CONFIG["embeddingDimension"]:
                raise ValueError("model architecture has unexpected embedding dimension")
        prefix = str(MODEL_CONFIG["embeddingPrefix"])
        encoded = self._embedding_model.encode(
            [f"{prefix}{text}" if prefix else text for text in texts],
            batch_size=4,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return tuple(tuple(float(v) for v in row) for row in encoded)

    def _rerank_model(self, query: str, documents: tuple[str, ...]) -> tuple[float, ...]:
        torch = importlib.import_module("torch")
        torch.set_num_threads(4)
        if self._reranking_model is None:
            transformers = importlib.import_module("transformers")
            options = {
                "revision": MODEL_CONFIG["rerankerRevision"],
                "cache_dir": str(self.directory / "weights"),
                "trust_remote_code": False,
                "local_files_only": not self.allow_download,
                "token": False,
            }
            self._tokenizer = transformers.AutoTokenizer.from_pretrained(
                MODEL_CONFIG["rerankerModel"],
                **options,
            )
            self._reranking_model = (
                transformers.AutoModelForSequenceClassification.from_pretrained(
                    MODEL_CONFIG["rerankerModel"],
                    use_safetensors=True,
                    torch_dtype=torch.float32,
                    **options,
                )
                .to("cpu")
                .eval()
            )
            if self._reranking_model.config.num_labels != 1:
                raise ValueError("reranker must have exactly one logit")
        results: list[float] = []
        for offset in range(0, len(documents), 4):
            batch = documents[offset : offset + 4]
            inputs = self._tokenizer(
                [query] * len(batch),
                list(batch),
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            )
            with torch.inference_mode():
                logits = self._reranking_model(**inputs).logits.reshape(-1).float().tolist()
            results.extend(float(logit) for logit in logits)
        return tuple(results)


def smoke_local_models(repository_root: Path, *, allow_download: bool) -> dict[str, object]:
    import time

    directory = repository_root.resolve() / "data/model_cache/graph-v5-v2"
    models = LocalGradientModels(directory, allow_download=allow_download)
    started = time.monotonic()
    texts = ("Name: Chuyển trường\nType: LEGAL_CONCEPT", "Name: Học phí\nType: LEGAL_CONCEPT")
    vectors = models.embed(texts)
    embedding_seconds = time.monotonic() - started
    started = time.monotonic()
    logits = models.rerank(
        "Điều kiện chuyển trường",
        (
            "Sinh viên chuyển trường cần đáp ứng các điều kiện chuyển trường.",
            "Mức học phí của chương trình đào tạo.",
        ),
    )
    report: dict[str, object] = {
        "status": "MODEL_SMOKE_PASS",
        "config": MODEL_CONFIG,
        "dimension": len(vectors[0]),
        "embeddingSecondsIncludingLoad": embedding_seconds,
        "rerankerSecondsIncludingLoad": time.monotonic() - started,
        "rawLogits": logits,
    }
    # Timing is a run observation, not part of the reproducibility/cache key.
    content = json_bytes(report)
    key = hashlib.sha256(content).hexdigest()
    write_immutable(directory / "smoke" / f"{key}.json", content)
    return report
