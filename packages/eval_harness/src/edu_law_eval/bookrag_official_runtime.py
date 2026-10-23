"""T158: run the official BookRAG code (``sam234990/BookRAG``) on our index.

Only the algorithm layer of the official checkout is executed unmodified: ``Core/rag/gbc_rag``
(entity linking, section selector, PPR + text reranker + Skyline), ``gbc_plan`` (planner),
``gbc_answer`` (map/synthesis answers), ``gbc_utils``, ``Core/Index/Tree|Graph`` and the
``local`` backend of ``Core/provider/rerank``. Providers are replaced at the import boundary:

- LLM: Qwen3.5-4B (EmpirioLabs), thinking off as in the official config; JSON calls are
  constrained by the official Pydantic schema like ``beta.chat.completions.parse``; the
  official wrapper's three attempts per call are kept. Requests go through ``CallGate``
  (request journal + hard call caps); a replayed request is not a new call.
- Embedding: AITeamVN of our index (entity VDB, semantic graph links, PPR seed weights).
- Entity VDB: exact cosine search over the official node keys (Chroma uses HNSW cosine).
- Reranker: Qwen3-Reranker (official prompt/scoring) loaded from a pinned local snapshot.

``modelscope`` (a hub wrapper) maps to ``transformers``; ``Core/rag/__init__`` (which imports
every baseline and its heavy dependencies) is bypassed. Trusted-operator boundary: the
checkout path comes from the CLI, never from data.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
import threading
import types
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Any

import numpy as np
from edu_law_rag.providers.chat import (
    ChatMessage,
    ProviderRequestError,
    ProviderSettingsError,
)
from edu_law_rag.providers.output_schema import output_schema

from edu_law_eval.bookrag_official_index import OfficialIndexData

OFFICIAL_COMMIT = "5ddf9eb"
RERANKER_ID = "Qwen/Qwen3-Reranker-0.6B"
RERANKER_REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"
RERANKER_CACHE = Path("data/model_cache/qwen3-reranker-0.6b-e61197ed")
RERANKER_FILES = ("config.json", "generation_config.json", "merges.txt", "model.safetensors",
                  "tokenizer.json", "tokenizer_config.json", "vocab.json")
OFFICIAL_LLM_MAX_TOKENS = 5000  # LLMConfig.max_tokens: evidence chunk budget of AnswerAgent
OFFICIAL_ATTEMPTS = 3  # LLM.get_completion / get_json_completion retry loop
_IMPORT_LOCK = threading.RLock()
_STUBBED = ("Core.provider.llm", "Core.provider.vlm", "Core.provider.embedding",
            "Core.provider.vdb", "modelscope")


class BudgetStop(BaseException):  # noqa: N818 - must escape the official ``except Exception``
    """Hard stop; derives from BaseException so official error handlers cannot swallow it."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def request_key(kind: str, messages: Sequence[Mapping[str, str]], schema: Any,
                attempt: int) -> str:
    payload = {"kind": kind, "messages": list(messages), "schema": schema, "attempt": attempt}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True)
                          .encode("utf-8")).hexdigest()


class CallGate:
    """Journal-then-live LLM calls with a run cap, a per-case cap and fatal stops.

    ``text_client`` (e.g. a thinking profile) answers free-text calls; its ``text_profile``
    is part of the journal key so answers of different profiles never replay each other.
    """

    def __init__(self, journal: Path, client: Any, *, cap: int, case_cap: int,
                 text_client: Any = None, text_profile: str = "text",
                 transport_stop: int = 5) -> None:
        self._journal, self._client = journal, client
        self._text_client = text_client if text_client is not None else client
        self._text_profile = text_profile
        self.cap, self.case_cap, self._transport_stop = cap, case_cap, transport_stop
        self._lock = threading.Lock()
        self._local = threading.local()
        self._responses: dict[str, str] = {}
        if journal.exists():
            for line in journal.read_text("utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self._responses[row["key"]] = row["response"]
        self.calls = self.replays = self.failures = 0
        self._consecutive_transport = 0
        self.stop_reason: str | None = None

    def begin_case(self, case_id: str) -> None:
        self._local.case = {"caseId": case_id, "calls": 0, "replays": 0, "failures": 0,
                            "errors": []}

    def end_case(self) -> dict[str, Any]:
        counts: dict[str, Any] = getattr(self._local, "case", {})
        self._local.case = None
        return counts

    def _case(self) -> dict[str, Any]:
        case = getattr(self._local, "case", None)
        if case is None:
            raise RuntimeError("CallGate used outside a case")
        return case  # type: ignore[no-any-return]

    def complete(self, kind: str, messages: Sequence[Mapping[str, str]], schema: Any,
                 attempt: int) -> str:
        case = self._case()
        key = request_key(kind if kind == "json" else self._text_profile, messages, schema,
                          attempt)
        with self._lock:
            if self.stop_reason:
                raise BudgetStop(self.stop_reason)
            if key in self._responses:
                self.replays += 1
                case["replays"] += 1
                return self._responses[key]
            if self.calls >= self.cap:
                self.stop_reason = "RUN_CAP"
                raise BudgetStop(self.stop_reason)
            if case["calls"] >= self.case_cap:
                raise BudgetStop("CASE_CAP")
            self.calls += 1
            case["calls"] += 1
        chat = [ChatMessage(role=m["role"], content=m["content"]) for m in messages]  # type: ignore[arg-type]
        try:
            if kind == "json":
                with output_schema(schema):
                    response = str(self._client.complete_json(chat))
            else:
                response = str(self._text_client.complete_text(chat))
        except ProviderSettingsError:
            self.stop_reason = "CONFIGURATION"
            raise BudgetStop(self.stop_reason) from None
        except ProviderRequestError as error:
            with self._lock:
                self.failures += 1
                case["failures"] += 1
                case["errors"].append(f"{kind}:{type(error).__name__}:{error.status_code}")
                if error.status_code in (401, 403):
                    self.stop_reason = "AUTH"
                elif error.status_code is None or error.status_code >= 500:
                    self._consecutive_transport += 1
                    if self._consecutive_transport >= self._transport_stop:
                        self.stop_reason = "TRANSPORT"
            if self.stop_reason:
                raise BudgetStop(self.stop_reason) from None
            raise
        except Exception as error:
            with self._lock:
                self.failures += 1
                case["failures"] += 1
                code = getattr(getattr(error, "code", None), "value", None)
                case["errors"].append(f"{kind}:{type(error).__name__}:{code}")
            raise
        with self._lock:
            self._consecutive_transport = 0
            self._responses[key] = response
            with self._journal.open("a", encoding="utf-8") as sink:
                sink.write(json.dumps({"key": key, "kind": kind, "caseId": case["caseId"],
                                       "response": response}, ensure_ascii=False) + "\n")
        return response


def _memory_messages(prompt_or_memory: Any, *, system: bool) -> list[dict[str, str]]:
    """``OpenAIController._prepare_messages`` / ``get_json_completion`` message layout."""
    if isinstance(prompt_or_memory, str):
        head = [{"role": "system", "content": "You are a helpful assistant."}] if system else []
        return [*head, {"role": "user", "content": prompt_or_memory}]
    return [{"role": str(m.role), "content": str(m.content)} for m in prompt_or_memory.storage]


class OfficialLLM:
    """The official ``LLM`` wrapper contract (retry loop included) over ``CallGate``."""

    def __init__(self, gate: CallGate) -> None:
        self.gate = gate
        self.config = types.SimpleNamespace(max_tokens=OFFICIAL_LLM_MAX_TOKENS,
                                            temperature=0.0, max_workers=1)
        self.max_workers = 1

    def get_completion(self, prompt_or_memory: Any, json_response: bool = False) -> str:
        messages = _memory_messages(prompt_or_memory, system=True)
        for attempt in range(OFFICIAL_ATTEMPTS):
            try:
                text = self.gate.complete("text", messages, None, attempt)
                if text.strip():
                    return text
            except BudgetStop:
                raise
            except Exception:  # noqa: BLE001 - mirrors the official retry loop
                continue
        raise RuntimeError("Failed to get completion after multiple retries")

    def get_json_completion(self, prompt_or_memory: Any, schema: Any, images: Any = None,
                            think_mode: bool = False) -> Any:
        if images:
            raise ValueError("The legal corpus has no image evidence")
        messages = _memory_messages(prompt_or_memory, system=False)
        json_schema = schema.model_json_schema()
        for attempt in range(OFFICIAL_ATTEMPTS):
            try:
                return schema.model_validate_json(
                    self.gate.complete("json", messages, json_schema, attempt))
            except BudgetStop:
                raise
            except Exception:  # noqa: BLE001 - mirrors the official retry loop
                continue
        raise RuntimeError("Failed to get JSON completion after multiple retries")


class CachedEmbedder:
    """``TextEmbeddingProvider`` contract on AITeamVN; one vector per distinct text."""

    def __init__(self, encode: Callable[[Sequence[str]], Sequence[Sequence[float]]]) -> None:
        self._encode = encode
        self._cache: dict[str, np.ndarray] = {}
        self._lock = threading.Lock()

    def embed_texts(self, texts: Sequence[str]) -> np.ndarray:
        texts = [t if t.strip() else "." for t in texts]
        with self._lock:
            missing = list(dict.fromkeys(t for t in texts if t not in self._cache))
            for start in range(0, len(missing), 64):
                batch = missing[start:start + 64]
                for text, vector in zip(batch, self._encode(batch), strict=True):
                    self._cache[text] = np.asarray(vector, dtype=np.float32)
            stacked: np.ndarray = np.stack([self._cache[t] for t in texts])
            return stacked

    def compute_texts_sim(self, text1: str, text2: str) -> float:
        a, b = self.embed_texts([text1, text2])
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

    def close(self) -> None:
        return None


class EntityVDB:
    """``VectorStore.search`` contract (cosine distance) over the official node keys."""

    def __init__(self, index: OfficialIndexData, embedder: CachedEmbedder) -> None:
        self._keys = [e.key for e in index.entities]
        self._meta = [{"entity_name": e.entity_name, "entity_type": e.entity_type,
                       "description": e.description} for e in index.entities]
        self._embedder = embedder
        self._matrix = embedder.embed_texts(self._keys)

    def search(self, query_text: str, top_k: int = 3) -> list[dict[str, Any]]:
        query = self._embedder.embed_texts([query_text])[0]
        similarity = self._matrix @ query
        order = np.argsort(-similarity, kind="stable")[:top_k]
        return [{"id": self._keys[i], "distance": float(1.0 - similarity[i]),
                 "content": self._keys[i], "metadata": dict(self._meta[i])} for i in order]


@dataclass
class OfficialModules:
    tree: Any
    graph: Any
    gbc_rag: Any
    gbc_utils: Any
    gbc_plan: Any
    rerank: Any
    prompts: Any
    root: Path


def _stub(name: str, **attributes: Any) -> types.ModuleType:
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


@contextmanager
def load_official(checkout: Path) -> Iterator[OfficialModules]:
    """Import the official algorithm modules with providers stubbed at the boundary."""
    root = checkout.resolve()
    if not (root / "Core/rag/gbc_rag.py").is_file():
        raise ValueError(f"Not a BookRAG checkout: {root}")
    from transformers import AutoModelForCausalLM, AutoTokenizer

    placeholder = type("ReplacedProvider", (), {})
    with _IMPORT_LOCK:
        if any(name == "Core" or name.startswith("Core.") for name in sys.modules):
            raise RuntimeError("Another Core package is already imported")
        before_path, before_bytecode = list(sys.path), sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(root))
        saved = {name: sys.modules.get(name) for name in _STUBBED}
        # ``Core/Index/Graph.py`` has an unused ``from numpy import source`` that numpy 2
        # removed (the official environment pins numpy 1.x); provide it only while importing.
        numpy_source = "source" not in vars(np)
        if numpy_source:
            np.source = lambda *_args, **_kwargs: None  # type: ignore[attr-defined]
        try:
            sys.modules["modelscope"] = _stub("modelscope", AutoTokenizer=AutoTokenizer,
                                              AutoModelForCausalLM=AutoModelForCausalLM)
            importlib.import_module("Core.provider")
            sys.modules["Core.provider.llm"] = _stub("Core.provider.llm", LLM=OfficialLLM)
            sys.modules["Core.provider.vlm"] = _stub("Core.provider.vlm", VLM=placeholder)
            sys.modules["Core.provider.embedding"] = _stub(
                "Core.provider.embedding", TextEmbeddingProvider=CachedEmbedder,
                MMRerankerProvider=placeholder, BaseEmbedder=placeholder)
            sys.modules["Core.provider.vdb"] = _stub("Core.provider.vdb", VectorStore=EntityVDB)
            rag_package = _stub("Core.rag")
            rag_package.__path__ = [str(root / "Core/rag")]
            sys.modules["Core.rag"] = rag_package
            modules = OfficialModules(
                tree=importlib.import_module("Core.Index.Tree"),
                graph=importlib.import_module("Core.Index.Graph"),
                gbc_rag=importlib.import_module("Core.rag.gbc_rag"),
                gbc_utils=importlib.import_module("Core.rag.gbc_utils"),
                gbc_plan=importlib.import_module("Core.rag.gbc_plan"),
                rerank=importlib.import_module("Core.provider.rerank"),
                prompts=importlib.import_module("Core.prompts.gbc_prompt"),
                root=root)
            for name, module in sys.modules.items():
                origin = getattr(module, "__file__", None)
                if (name == "Core" or name.startswith("Core.")) and origin and not \
                        Path(origin).resolve().is_relative_to(root):
                    raise ValueError(f"Unexpected BookRAG module origin: {name}")
            yield modules
        finally:
            if numpy_source:
                del np.source  # type: ignore[attr-defined]
            sys.path[:] = before_path
            sys.dont_write_bytecode = before_bytecode
            for name in [n for n in sys.modules if n == "Core" or n.startswith("Core.")]:
                del sys.modules[name]
            for name, previous in saved.items():
                if previous is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = previous


def materialize_tree(modules: OfficialModules, index: OfficialIndexData, save_dir: Path) -> Any:
    """Official ``DocumentTree``: nodes added in ``index_id`` order, depth via ``add_child``."""
    tree_module = modules.tree
    config = types.SimpleNamespace(save_path=str(save_dir))
    root = index.nodes[0]
    tree = tree_module.DocumentTree(
        {"file_name": "edu-law-3-regulations", "content": root.content, "page_idx": 0}, config)
    objects = [tree.root_node]
    for data in index.nodes[1:]:
        node = tree_module.TreeNode({"file_name": data.document_id, "content": data.content,
                                     "page_idx": data.page_idx})
        node.type = tree_module.NodeType(data.node_type)
        objects[data.parent_id].add_child(node)  # type: ignore[index]
        tree.add_node(node)
        if node.index_id != data.index_id:
            raise ValueError("Official tree index differs from the converted index")
        objects.append(node)
    return tree


def materialize_graph(modules: OfficialModules, index: OfficialIndexData, save_dir: Path) -> Any:
    """Official ``Graph`` with ``tree2kg`` from the converted GT-Link."""
    graph_module = modules.graph
    graph = graph_module.Graph(save_path=str(save_dir))
    for entity in index.entities:
        graph.add_kg_node(graph_module.Entity(
            entity_name=entity.entity_name, entity_type=entity.entity_type,
            description=entity.description, source_ids=set(entity.source_ids)))
        for tree_id in entity.source_ids:
            graph.tree2kg[tree_id].add(entity.key)
    for edge in index.edges:
        graph.kg.add_edge(edge.source, edge.target, relation_name=edge.relation_name,
                          weight=1.0)
    return graph


class SharedReranker:
    """One loaded official ``TextRerankerProvider`` shared by arms; GPU calls serialised."""

    def __init__(self, modules: OfficialModules, model_dir: Path, *, max_length: int = 4096):
        provider_class = modules.rerank.TextRerankerProvider
        self._provider = provider_class(model_name=str(model_dir), device="auto",
                                        max_length=max_length, use_flash_attention=False,
                                        backend="local")
        self._lock = threading.Lock()
        self.max_length = max_length
        self.seconds = 0.0

    def rerank(self, query: str, documents: list[str], instruction: str | None = None,
               batch_size: int = 4) -> list[float]:
        with self._lock:
            started = monotonic()
            scores: list[float] = self._provider.rerank(query, documents, instruction,
                                                        batch_size=batch_size)
            self.seconds += monotonic() - started
            return scores

    def clean_cache(self) -> None:
        return None  # the official per-call cache purge is kept inside ``rerank``

    def close(self) -> None:
        return None

    def factory(self, **_: Any) -> SharedReranker:
        """Stands in for the class ``GBCRAG.__init__`` instantiates from its config."""
        return self


def ensure_reranker(root: Path) -> Path:
    """Pinned local snapshot (downloaded once into the git-ignored model cache)."""
    target = root / RERANKER_CACHE
    if all((target / name).is_file() for name in RERANKER_FILES):
        return target
    from huggingface_hub import snapshot_download

    snapshot_download(RERANKER_ID, revision=RERANKER_REVISION, local_dir=str(target),
                      allow_patterns=list(RERANKER_FILES))
    missing = [name for name in RERANKER_FILES if not (target / name).is_file()]
    if missing:
        raise ValueError(f"Reranker snapshot incomplete: {missing}")
    return target


VARIANTS = ("standard", "wo_plan", "wo_selector", "wo_graph", "wo_text")


class OfficialBookRAG:
    """One official ``GBCRAG`` arm on a converted index. Arms run one at a time."""

    def __init__(self, modules: OfficialModules, index: OfficialIndexData, *, llm: OfficialLLM,
                 embedder: CachedEmbedder, reranker: SharedReranker, variant: str,
                 select_depth: int, workdir: Path, topk: int = 10) -> None:
        if variant not in VARIANTS:
            raise ValueError(f"Unsupported official variant: {variant}")
        workdir.mkdir(parents=True, exist_ok=True)
        self.modules, self.index, self.variant = modules, index, variant
        self.node_of = index.node_of
        tree = materialize_tree(modules, index, workdir)
        graph = materialize_graph(modules, index, workdir)
        gbc_index = types.SimpleNamespace(TreeIndex=tree, GraphIndex=graph, embedder=embedder,
                                          entity_vdb=EntityVDB(index, embedder))
        gbc_rag = modules.gbc_rag
        # The official question-entity type list is generic; the graph's own types are added
        # (the official KG builder and question extractor are meant to share one type list).
        base = list(modules.prompts.QUESTION_ENTITY_TYPES)
        gbc_rag.QUESTION_ENTITY_TYPES = [*base, *(t for t in index.entity_types() if t not in base)]
        gbc_rag.TextRerankerProvider = reranker.factory
        config = gbc_rag.GBCRAGConfig(variant=variant, topk=topk, sim_threshold_e=0.3,
                                      select_depth=select_depth, max_retry=2)
        self.rag = gbc_rag.GBCRAG(llm=llm, vlm=None, config=config, gbc_index=gbc_index)

    def run_case(self, question: str, *, answer: bool) -> dict[str, Any]:
        utils, plan_module = self.modules.gbc_utils, self.modules.gbc_plan
        started = monotonic()
        if self.variant == "wo_plan":
            plan = plan_module.PlanResult(query_type="simple", original_query=question)
        else:
            plan = self.rag.planner.analyze(question)
        context = utils.GBCRAGContext(query=question)
        context.plan = plan
        if answer:
            self.rag.process_analysis(context, plan)
        else:
            self._retrieve_only(context, plan)
        return self._trace(context, monotonic() - started)

    def _retrieve_only(self, context: Any, plan: Any) -> None:
        """Retrieval half of ``GBCRAG.process_analysis``: same steps, no answer calls."""
        utils, rag = self.modules.gbc_utils, self.rag
        if plan.query_type == "simple":
            steps = [plan.original_query]
        elif plan.query_type == "complex":
            steps = [s.question for s in plan.sub_questions if s.type == "retrieval"]
        else:
            step = utils.SubStep(sub_query=plan.original_query, sub_number=1)
            nodes = utils.filter_tree_nodes(rag.gbc_index.TreeIndex, plan.filters)
            data = rag.gbc_index.TreeIndex.get_nodes_data([n.index_id for n in nodes])
            rag._process_retrieved_nodes(data, step)
            context.iterations.append(step)
            return
        for number, query in enumerate(steps, 1):
            step = utils.SubStep(sub_query=query, sub_number=number)
            rag._retrieve(query, step)
            context.iterations.append(step)

    def _trace(self, context: Any, seconds: float) -> dict[str, Any]:
        iterations = []
        for step in context.iterations:
            ids = [int(n["index_id"]) for n in (*step.iteration_text_nodes,
                                                *step.iteration_image_nodes)]
            iterations.append({
                "subQuery": step.sub_query,
                "entityMap": {k: list(v) for k, v in step.gbc_entity_map.items()},
                "linkedTreeNodes": len(step.linked_tree_nodes),
                "linkedSectionIds": list(step.linked_section_ids),
                "supplementaryIds": list(step.supplementary_ids),
                "retrievalSectionIds": list(step.retrieval_sec_ids),
                "selectedExplanation": step.selected_explanation,
                "indexIds": ids,
                "nodeIds": [self.node_of[i] for i in ids if i in self.node_of],
                "graphEntities": [f"{e['entity_name']} ({e['entity_type']})"
                                  for e in step.iteration_graph_nodes],
                "partialAnswers": len(step.partial_answers),
                "generatedAnswer": step.generated_answer,
            })
        plan = context.plan
        return {
            "plan": plan.model_dump(mode="json") if plan is not None else None,
            "iterations": iterations,
            "answer": context.final_answer,
            "seconds": round(seconds, 3),
        }


def ordered_node_ids(trace: Mapping[str, Any]) -> list[str]:
    """Context in the order the official pipeline hands it to generation, deduplicated."""
    return list(dict.fromkeys(n for step in trace["iterations"] for n in step["nodeIds"]))
