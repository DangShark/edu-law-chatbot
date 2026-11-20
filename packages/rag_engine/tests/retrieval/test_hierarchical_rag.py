from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any

import httpx
import networkx as nx
import numpy as np
import pytest
from edu_law_rag.providers.chat import ProviderResponseError, ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import RetrievalRequest
from edu_law_rag.retrieval.hierarchical_rag.bundle import (
    DOCUMENT_IDS,
    MODEL_ID,
    MODEL_REVISION,
    HierarchicalRAGConfig,
    load_bundle,
    sha256,
)
from edu_law_rag.retrieval.hierarchical_rag.families import EvidenceFamilyIndex
from edu_law_rag.retrieval.hierarchical_rag.operators import (
    PaperStyleRetriever,
    scoped_personalized_pagerank,
    skyline_rank,
)
from edu_law_rag.retrieval.hierarchical_rag.planner import (
    FPTPlannerProvider,
    QueryPlanner,
    parse_plan,
)
from edu_law_rag.retrieval.hierarchical_rag.retriever import HierarchicalRAGRetriever
from edu_law_rag.retrieval.hierarchical_rag.vectors import EmbeddingStore, stable_id


class Encoder:
    model_name = "fixture"
    calls: list[list[str]]

    def __init__(self) -> None:
        self.calls = []

    def embed_documents(self, texts: Any) -> Any:
        self.calls.append(list(texts))
        return tuple(tuple([1.0] + [0.0] * 1023) for _ in texts)

    def embed_query(self, text: str) -> Any:
        return self.embed_documents([text])[0]


def fixture_retriever(tmp_path: Path, context_bytes: int = 36000) -> HierarchicalRAGRetriever:
    records: dict[str, Any] = {}
    entities: dict[str, Any] = {}
    mapping: dict[str, Any] = {}
    for doc in ("doc-a", "doc-b"):
        for label, kind, parent in (
            ("article", "ARTICLE", None),
            ("clause", "CLAUSE", "article"),
            ("point", "POINT", "clause"),
        ):
            key = f"{doc}:{label}"
            records[key] = {
                "node_id": key,
                "document_id": doc,
                "node_type": kind,
                "parent_node_id": f"{doc}:{parent}" if parent else None,
                "source_text": f"{doc} training conditions exceptions {label}",
                "hierarchy_path": [doc, label],
                "order": len(records),
                "provenance": {"canonical_page_start": 1, "canonical_page_end": 1},
            }
            entities[key] = {"type": "PROVISION", "name": label, "document_id": doc}
            mapping[key] = {key}
    allowed = set(records)
    index = EvidenceFamilyIndex(records, allowed, include_ancestor_text=True)
    arrays = {}
    for name, ids in (("families", sorted(index.families)), ("entities", sorted(entities))):
        arrays[f"ids__{name}"] = np.asarray(ids)
        arrays[f"vectors__{name}"] = np.asarray([[1.0] + [0.0] * 1023 for _ in ids])
    path = tmp_path / "vectors.npz"
    np.savez(path, manifest=json.dumps({"dimension": 1024, "maxLength": 2048}), **arrays)
    store = EmbeddingStore(path, Encoder())
    bundle = {
        "entities": entities,
        "mapping": mapping,
        "edges": [
            ("doc-a:clause", "doc-b:clause", "REFERS_TO", {"doc-b:clause"}),
            ("doc-a:clause", "doc-a:point", "EXCEPTION_TO", {"doc-a:point"}),
        ],
    }
    operators = PaperStyleRetriever(records, allowed, bundle, store)
    plan = json.dumps(
        {"category": "MULTI_HOP", "subqueries": ["training exceptions"], "entities": ["training"]}
    )
    provider = FakeJsonChatProvider(model="fake", responses=(plan,))
    return HierarchicalRAGRetriever(operators, QueryPlanner(provider), context_bytes)


def test_online_uncached_question_embeds_and_keeps_workflow_scope(tmp_path: Path) -> None:
    retriever = fixture_retriever(tmp_path)
    result = asyncio.run(
        retriever.retrieve_prepared(
            RetrievalRequest(question="A previously unseen situation", document_ids=("doc-a",))
        )
    )
    assert result.evidence
    assert {item.document_id for item in result.evidence} == {"doc-a"}
    assert all(item.node_id in item.covered_node_ids for item in result.evidence)
    clause = next(item for item in result.evidence if item.node_id == "doc-a:clause")
    assert clause.covered_node_ids == ("doc-a:clause", "doc-a:point")
    assert "doc-a training conditions exceptions point" in clause.text
    assert len(retriever.planner.provider.calls) == 1
    for trace in result.diagnostics["graphTrace"]:
        assert all(key.startswith("doc-a:") for key in trace["seedEntityIds"])
    assert result.context_bytes <= 36000


def test_embedding_cache_never_reads_benchmark_queries_in_online_mode(tmp_path: Path) -> None:
    retriever = fixture_retriever(tmp_path)
    file = tmp_path / 'vectors.npz'
    with np.load(file, allow_pickle=False) as data:
        arrays = {key: data[key].copy() for key in data.files}
    arrays['ids__queries'] = np.asarray([stable_id('unseen')])
    arrays['vectors__queries'] = np.asarray([[0.0, 1.0] + [0.0] * 1022])
    np.savez(file, **arrays)
    store = EmbeddingStore(file, retriever.operators.embeddings.encoder)
    store.encode_queries(["unseen"])
    store.encode_queries(["unseen"])
    assert len(store.encoder.calls) == 1
    assert store.vector('queries', stable_id('unseen'))[0] == 1.0
    store.encode_queries([f"question {index}" for index in range(300)])
    assert len(store._queries) <= 256


def test_empty_budget_does_not_claim_complete_context(tmp_path: Path) -> None:
    retriever = fixture_retriever(tmp_path, context_bytes=1)
    result = asyncio.run(retriever.retrieve_prepared(RetrievalRequest(question="conditions")))
    assert result.evidence == ()
    assert not result.diagnostics["groupCompleteness"]["complete"]


def test_skyline_preserves_both_relevance_dimensions_deterministically() -> None:
    points = {"graph": (1.0, 0.1), "text": (0.1, 1.0), "low": (0.0, 0.0)}
    ranked, layers = skyline_rank(points, 3)
    assert ranked == ["graph", "text", "low"]
    assert layers == {"graph": 0, "text": 0, "low": 1}


def test_pagerank_keeps_all_seeds_but_does_not_expand_beyond_the_neighbor_cap() -> None:
    graph = nx.DiGraph()
    graph.add_nodes_from(str(index) for index in range(400))
    ranking, scope = scoped_personalized_pagerank(
        graph, {str(index): 1.0 for index in range(300)}, cap=64
    )
    assert len(scope) == 300
    assert set(ranking) == set(scope)
    assert "399" not in ranking
    assert sum(ranking.values()) == pytest.approx(1.0)


def test_query_planner_repairs_schema_once_and_fails_closed() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=("{}", "{}"))
    with pytest.raises(ProviderResponseError, match="invalid JSON/schema"):
        asyncio.run(QueryPlanner(provider).plan("question"))
    assert len(provider.calls) == 2


@pytest.mark.parametrize("entries", [1, ["valid", 1], {"question": "x"}])
def test_planner_rejects_non_string_subqueries(entries: Any) -> None:
    with pytest.raises(ValueError):
        parse_plan(json.dumps({"category": "MULTI_HOP", "subqueries": entries}))


def test_fpt_planner_requires_key_without_network() -> None:
    with pytest.raises(ProviderSettingsError, match="FPT_API_KEY"):
        FPTPlannerProvider({})


def test_fpt_planner_rejects_truncated_provider_output_without_logging_body() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "mkp-api.fptcloud.com"
        body = json.loads(request.content)
        assert body["model"] == "DeepSeek-V4-Flash"
        assert body["reasoning_effort"] == "none"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"finish_reason": "length", "message": {"content": "private partial output"}}
                ]
            },
        )

    provider = FPTPlannerProvider(
        {"FPT_API_KEY": "test-only"}, httpx.Client(transport=httpx.MockTransport(respond))
    )
    try:
        with pytest.raises(ProviderResponseError, match="invalid envelope") as error:
            asyncio.run(provider.complete_json([]))
        assert "private partial" not in str(error.value)
        assert "test-only" not in str(error.value)
    finally:
        provider.close()


def test_bundle_rejects_external_path_before_reading(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="within data/indexes"):
        load_bundle(tmp_path, HierarchicalRAGConfig(bundle_path=Path("../outside")))


def test_release_requires_2048_not_silent_512() -> None:
    with pytest.raises(ValueError):
        HierarchicalRAGConfig(bundle_path=Path("data/indexes/test"), max_sequence_length=512)


def bundle_fixture(root: Path, defect: str = "") -> HierarchicalRAGConfig:
    path = root / "data/indexes/test"
    graph_nodes, records, canonical = [], {}, {}

    def write(relative: str, value: Any) -> None:
        file = path / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(value), encoding="utf-8")

    for doc in sorted(DOCUMENT_IDS):
        relative = f"data/main_data/canonical/{doc}.pdf"
        file = root / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"%PDF-fixture")
        canonical[relative] = sha256(file)
        record = {
            "node_id": doc,
            "document_id": doc,
            "node_type": "ARTICLE",
            "parent_node_id": doc if defect == "cycle" else None,
            "source_text": "A source-grounded training condition",
            "provenance": {
                "canonical_path": relative,
                "canonical_sha256": canonical[relative],
                "source_text_sha256": hashlib.sha256(
                    b"A source-grounded training condition"
                ).hexdigest(),
            },
        }
        records[doc] = record
        write(f"source/trees/{doc}/legal-records.json", [record])
        graph_nodes.append(
            {
                "id": doc,
                "entity_type": "PROVISION",
                "name": doc,
                "document_id": doc,
                "review_status": "UNREVIEWED",
            }
        )
    ids = sorted(DOCUMENT_IDS)
    edge = {
        "layer": "semantic",
        "relation_name": "REFERS_TO",
        "source": ids[0],
        "target": "unknown" if defect == "endpoint" else ids[1],
        "review_status": "UNREVIEWED",
        "evidence": [
            {
                "node_id": ids[0],
                "quote": "Invented legal content" if defect == "quote" else "training condition",
            }
        ],
    }
    write("source/graph.json", {"nodes": graph_nodes, "edges": [edge]})
    mapping = {doc: [doc] for doc in ids}
    reverse = {} if defect == "mapping" else mapping
    write("source/mapping.json", {"graphToTree": mapping, "treeToGraph": reverse})
    write("source/crosswalk.json", records)
    write("citation-tree.json", {})
    write("vectors.npz", {})
    manifest = {
        "documentIds": ids,
        "activationAuthorized": defect != "approval",
        "canonicalFiles": canonical,
        "files": {
            file.relative_to(path).as_posix(): sha256(file)
            for file in path.rglob("*")
            if file.is_file()
        },
        "embedding": {
            "modelId": MODEL_ID,
            "revision": MODEL_REVISION,
            "maxLength": 2048,
            "dimension": 1024,
            "queryPrefix": "",
            "passagePrefix": "",
        },
    }
    if defect == "missing_hash":
        manifest["files"].pop("source/graph.json")
    write("manifest.json", manifest)
    if defect == "hash":
        write("source/graph.json", {"changed": True})
    return HierarchicalRAGConfig(bundle_path=Path("data/indexes/test"))


@pytest.mark.parametrize(
    ("defect", "message"),
    [
        ("hash", "hash mismatch"),
        ("missing_hash", "omits required"),
        ("approval", "not authorized"),
        ("mapping", "not bidirectional"),
        ("cycle", "parent cycle"),
        ("endpoint", "endpoint is missing"),
        ("quote", "quote is absent"),
    ],
)
def test_imported_bundle_fails_closed_on_invalid_sources_and_mappings(
    tmp_path: Path, defect: str, message: str
) -> None:
    config = bundle_fixture(tmp_path, defect)
    with pytest.raises(ValueError, match=message):
        load_bundle(tmp_path, config)


def test_authorization_does_not_relabel_unreviewed_graph_as_human_reviewed(tmp_path: Path) -> None:
    config = bundle_fixture(tmp_path)
    _, _, bundle = load_bundle(tmp_path, config)
    assert len(bundle["entities"]) == 3
    original = json.loads((tmp_path / config.bundle_path / "source/graph.json").read_text())
    assert {node["review_status"] for node in original["nodes"]} == {"UNREVIEWED"}


def test_query_cache_keeps_every_requested_vector_when_full(tmp_path: Path) -> None:
    # Regression (T141): a cache hit at the oldest position was evicted while the
    # same request added a new query, so the operator then raised KeyError.
    store = fixture_retriever(tmp_path).operators.embeddings
    store.encode_queries([f"question {index}" for index in range(256)])
    store.encode_queries(["question 0", "brand new"])
    assert store.vector("queries", stable_id("question 0")) is not None
    assert store.vector("queries", stable_id("brand new")) is not None
    assert len(store._queries) <= 256
