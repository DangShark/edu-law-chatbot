"""Native BookRAG-only baseline for retrieval-only comparison (T140S, user 17/10/2026).

Runs the paper-style retriever of the ``D:/base_line_KLTN/BookRAG`` checkout over its
frozen legal Tree/Graph/Mapping and AITeamVN-2048 embedding cache. The native planner
prompt, JSON parsing and single repair are kept; only the LLM client is swapped from
FPT to the common Qwen3.5-4B planner role. Query vectors absent from the native cache
are encoded with the repository's pinned encoder (same model, revision and max
length). No answer is generated. Trusted-operator CLI boundary; imports are serial.
"""

from __future__ import annotations

import importlib
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod

RUN_DIR = Path("output/legal-index/full-corpus-candidate-v3-20260929")
BUNDLE_DIR = "candidate-leaf-explicit-exception-v3"
EMBEDDING_DIR = RUN_DIR / "evaluation/bookrag-paper-embedding-20260930"
CACHE_2048 = EMBEDDING_DIR / "aiteamvn-2048.npz"
FAMILY_LIMIT, CONTEXT_BYTES = 24, 36000
_IMPORT_LOCK = threading.RLock()
_METHODS = (RetrievalMethod.DENSE, RetrievalMethod.GRAPH, RetrievalMethod.TREE)


class QwenPlannerClient:
    """Native ``FPTClient.complete`` contract backed by the common planner role."""

    def __init__(self, provider: Any) -> None:
        self._provider = provider
        self.calls = 0

    def complete(self, messages: Sequence[Mapping[str, str]], *, max_tokens: int = 4096) -> str:
        # The role budget comes from the frozen common profile, not the native 900.
        del max_tokens
        self.calls += 1
        content: str = self._provider.complete_json(
            [ChatMessage(role=m["role"], content=m["content"]) for m in messages]  # type: ignore[arg-type]
        )
        return content


class QueryVectorStore:
    """Native ``EmbeddingStore`` contract; adds only missing query vectors."""

    def __init__(self, store: Any, encode_query: Callable[[str], Any],
                 stable_id: Callable[[str], str]) -> None:
        self._store, self._encode, self._stable_id = store, encode_query, stable_id
        self._extra: dict[str, np.ndarray] = {}
        self.cached_hits = 0

    @property
    def manifest(self) -> dict[str, Any]:
        return {**self._store.manifest,
                "queryVectorsAddedBy": "edu_law_eval pinned AITeamVN encoder (CPU)"}

    @property
    def encoded(self) -> int:
        return len(self._extra)

    def _cached(self, item_id: str) -> bool:
        try:
            self._store.vector("queries", item_id)
        except KeyError:
            return False
        return True

    def ensure_queries(self, texts: Sequence[str]) -> None:
        for text in dict.fromkeys(texts):
            item_id = self._stable_id(text)
            if item_id in self._extra:
                continue
            if self._cached(item_id):
                self.cached_hits += 1
                continue
            vector = np.asarray(self._encode(text), dtype=np.float32)
            if vector.ndim != 1 or not np.isfinite(vector).all():
                raise ValueError("Query encoder returned an invalid vector")
            self._extra[item_id] = vector

    def vector(self, collection: str, item_id: str) -> np.ndarray:
        if collection == "queries" and item_id in self._extra:
            return self._extra[item_id]
        vector: np.ndarray = np.asarray(self._store.vector(collection, item_id), np.float32)
        return vector

    def matrix(self, collection: str, item_ids: list[str]) -> np.ndarray:
        stacked: np.ndarray = np.stack([self.vector(collection, item) for item in item_ids])
        return stacked


def query_texts(question: str, plan: Mapping[str, Any]) -> list[str]:
    """Every string the native retriever embeds: subqueries and entity queries."""
    queries = list(dict.fromkeys([question, *plan.get("subqueries", [])]))
    entities = " ".join(plan.get("entities", []))
    return [*queries, *(f"{query} {entities}".strip() for query in queries)]


def _evidence(record: Mapping[str, Any], node_id: str, text: str, covered: Sequence[str],
              rank: int, pages: Sequence[Mapping[str, Any]]) -> Evidence:
    path = tuple(record.get("hierarchy_path") or [node_id])
    return Evidence(
        node_id=node_id, document_id=str(record["document_id"]), text=text,
        hierarchy_path=path,
        page_start=min(int(p["canonical_page_start"]) for p in pages),
        page_end=max(int(p["canonical_page_end"]) for p in pages),
        covered_node_ids=tuple(covered), retrieval_methods=_METHODS, score=1.0 / (1 + rank),
    )


@dataclass
class NativeBookRAG:
    retriever: Any
    store: QueryVectorStore
    plan_question: Callable[[Any, str], Any]

    @property
    def records(self) -> Mapping[str, Mapping[str, Any]]:
        records: Mapping[str, Mapping[str, Any]] = self.retriever.records
        return records

    def plan(self, client: Any, question: str) -> dict[str, Any]:
        plan: dict[str, Any] = self.plan_question(client, question).model_dump()
        return plan

    def retrieve(self, question: str, plan: Mapping[str, Any]) -> dict[str, Any]:
        self.store.ensure_queries(query_texts(question, plan))
        result: dict[str, Any] = self.retriever.retrieve(
            question, dict(plan), family_limit=FAMILY_LIMIT, context_bytes=CONTEXT_BYTES)
        return result

    def node_units(self, result: Mapping[str, Any]) -> tuple[Evidence, ...]:
        """Native final context: one unit per selected node, in native order."""
        units = []
        for rank, item in enumerate(result["context"]):
            record = self.records[item["nodeId"]]
            if not item["text"].strip():
                continue
            units.append(_evidence(record, item["nodeId"], item["text"], (), rank,
                                   [record["provenance"]]))
        return tuple(units)

    def selection_units(self, result: Mapping[str, Any]) -> tuple[Evidence, ...]:
        """Primary view (T142): one unit per family the native selector packed.

        The selector adds ancestor context (e.g. the article heading) before a selected
        family's members; an ancestor belongs to the next selected family in context
        order, exactly as the selector inserted it. Order is the native context order.
        """
        trace = result["selectionTrace"]
        chosen = [*trace["selectedFamilies"], *trace["partialFamilies"]]
        families = self.retriever.family_index.families
        owner_of = {node: family for family in chosen
                    for node in families[family].member_node_ids}
        items = [item for item in result["context"] if item["text"].strip()]
        owners: list[str | None] = [owner_of.get(item["nodeId"]) for item in items]
        following: str | None = None
        for index in range(len(items) - 1, -1, -1):
            if owners[index] is None:
                owners[index] = following
            else:
                following = owners[index]
        groups: dict[str, list[Mapping[str, Any]]] = {}
        for item, owner in zip(items, owners, strict=True):
            groups.setdefault(owner or str(item["nodeId"]), []).append(item)
        units = []
        for rank, (family_id, members) in enumerate(groups.items()):
            node_id = family_id if family_id in self.records else str(members[0]["nodeId"])
            units.append(_evidence(
                self.records[node_id], node_id, "\n".join(m["text"] for m in members),
                [str(m["nodeId"]) for m in members], rank,
                [self.records[str(m["nodeId"])]["provenance"] for m in members]))
        return tuple(units)

    def family_units(self, result: Mapping[str, Any]) -> tuple[Evidence, ...]:
        """Diagnostic view: visible nodes grouped by their native family, first-seen order."""
        family_of = self.retriever.family_index.family_for_node
        groups: dict[str, list[Mapping[str, Any]]] = {}
        for item in result["context"]:
            if item["text"].strip():
                groups.setdefault(family_of.get(item["nodeId"], item["nodeId"]), []).append(item)
        units = []
        for rank, (family_id, items) in enumerate(groups.items()):
            record = self.records[family_id] if family_id in self.records else \
                self.records[items[0]["nodeId"]]
            node_id = family_id if family_id in self.records else items[0]["nodeId"]
            units.append(_evidence(
                record, node_id, "\n".join(item["text"] for item in items),
                [item["nodeId"] for item in items], rank,
                [self.records[item["nodeId"]]["provenance"] for item in items]))
        return tuple(units)


def replay_saved_cases(native: NativeBookRAG, cases_dir: Path,
                       arm: str = "paper_aiteamvn_36") -> dict[str, Any]:
    """Re-run saved native cases with their saved plans; IDs/order must match exactly."""
    import json

    results = []
    for path in sorted(cases_dir.glob("*.json")):
        saved = json.loads(path.read_text(encoding="utf-8"))
        expected = saved["arms"][arm]
        result = native.retrieve(saved["question"], saved["plan"])
        visible = [item["nodeId"] for item in result["context"]]
        results.append({
            "caseId": saved["caseId"],
            "rankedMatch": result["rankedNodeIds"] == expected["rankedNodeIds"],
            "visibleMatch": visible == expected["visibleNodeIds"],
            "bytesMatch": result["contextBytes"] == expected["contextBytes"],
        })
    keys = ("rankedMatch", "visibleMatch", "bytesMatch")
    # The scored output is the visible context; the full ranked list is reported only.
    gated = ("visibleMatch", "bytesMatch")
    return {
        "cases": len(results), **{k: sum(r[k] for r in results) for k in keys},
        "queryVectorsEncoded": native.store.encoded,
        "status": "PASS" if results and all(all(r[k] for k in gated) for r in results)
        and native.store.encoded == 0 else "FAIL",
        "mismatches": [r for r in results if not all(r[k] for k in keys)],
    }


def _check_origins(root: Path) -> None:
    for name, module in tuple(sys.modules.items()):
        if name.split(".")[0] != "Core":
            continue
        origin = getattr(module, "__file__", None)
        if not origin or not Path(origin).resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unexpected BookRAG module origin: {name}")


@contextmanager
def open_native_bookrag(
    bookrag_root: Path, clean_tree_dir: Path, encode_query: Callable[[str], Any],
    *, cache: Path = CACHE_2048,
) -> Iterator[NativeBookRAG]:
    root = bookrag_root.resolve()
    with _IMPORT_LOCK:
        _check_origins(root / "Core")
        before_modules, before_path = set(sys.modules), list(sys.path)
        before_bytecode = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(root))
        try:
            paper = importlib.import_module("Core.pipelines.legal_bookrag_paper")
            planner = importlib.import_module("Core.pipelines.legal_paper_planner")
            embedding = importlib.import_module("Core.pipelines.legal_embedding_runner")
            retrieval = importlib.import_module("Core.pipelines.legal_retrieval")
            _check_origins(root / "Core")
            run = root / RUN_DIR
            records, allowed = retrieval.load_records(run, clean_tree_dir)
            bundle = retrieval.load_bundle(run / BUNDLE_DIR, allowed)
            store = QueryVectorStore(embedding.EmbeddingStore(root / cache), encode_query,
                                     embedding.stable_id)
            yield NativeBookRAG(paper.PaperStyleRetriever(records, allowed, bundle, store),
                                store, planner.plan_question)
        finally:
            sys.path[:] = before_path
            sys.dont_write_bytecode = before_bytecode
            for name in set(sys.modules) - before_modules:
                if name.split(".")[0] == "Core":
                    del sys.modules[name]
