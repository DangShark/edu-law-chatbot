"""T121B shared runtime/engine wiring; synthetic inputs and no live providers."""

import asyncio
import copy
import json
from contextlib import ExitStack
from types import SimpleNamespace

import pytest
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.common_baseline_workflow import CommonWorkflowSuite, run_common_case
from edu_law_eval.native_baselines import NativeRetrievers
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext, Route
from edu_law_rag.workflow.diagnostics import ClarificationReview, SourceReferenceClarificationReview
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.source_reference_models import CompiledSourceBoundClarificationDecision
from pydantic import TypeAdapter

DOC = "vnu_qd_3626_2022"
NODE = f"node:{DOC}:attached_regulation:article_1"
TEXT = "Điều 1. Synthetic selected source " + "điều kiện nguyên văn; " * 120 + "final exception."
QUESTION = "Tôi cần biết điều kiện đăng ký học theo quy chế 2022."
DRAFT = json.dumps({"sections": [{
    "questionId": "Q1", "status": "ANSWERED", "claims": [{
        "text": "Synthetic grounded claim.", "references": [{"evidenceId": "E1", "nodeId": NODE}],
    }],
}]})
PASS = '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}'
RECORD = {
    "id": "synthetic-article-one", "text": TEXT,
    "metadata": {"document_id": DOC, "segment": "quy_che", "article": "Điều 1",
                 "clause": None, "point": None, "source": DOC + ".md"},
}


class Sources:
    def resolve(self, node):
        if node != NODE:
            raise KeyError(node)
        return CitationMetadata(
            node_id=NODE, document_id=DOC, document_number="3626/2022",
            document_title="Synthetic source", hierarchy_path=("Điều 1",), excerpt=TEXT,
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=7, canonical_page_end=7,
        )


class Retriever:
    async def retrieve(self, request):
        return (Evidence(
            node_id=NODE, document_id=DOC, text=TEXT, hierarchy_path=("Điều 1",),
            page_start=7, page_end=7, score=1, retrieval_methods=(RetrievalMethod.DENSE,),
        ),)


def workflow(provider, *, generation=None, **updates):
    return AdaptiveWorkflow(**({
        "provider": provider, "reasoning_provider": generation or provider,
        "deep_reasoning_provider": generation or provider,
        "retriever": Retriever(), "hybrid_retriever": Retriever(), "sources": Sources(),
        "source_bound_clarification_release": True, "source_reference_clarification": True,
    } | updates))


def test_adaptive_engine_accepts_approved_reference_profile():
    provider = FakeJsonChatProvider(model="fake", responses=[])
    engine = workflow(provider)
    assert engine.source_reference_clarification is True
    assert provider.calls == ()


class DecisionProvider:
    model = "fake"

    def __init__(self, *, route=Route.HYBRID_RAG, invalid=False):
        self.route, self.invalid = route, invalid
        self.calls = []
        self.schemas = []

    async def complete_json(self, messages):
        self.calls.append(tuple(messages))
        schema = current_output_schema()
        self.schemas.append(copy.deepcopy(schema))
        if "route" in schema.get("properties", {}):
            return json.dumps({"route": self.route.value, "confidence": 0.99,
                               "reason": "DIRECT_PROVISION"})
        payload = json.loads(messages[-1].content)
        if "sourceCatalog" not in payload:
            return json.dumps({"required": True, "missingSlots": ["PROGRAM"],
                               "question": "Bạn học chương trình nào?", "normalizedContext": {}})
        reference = max(payload["sourceCatalog"], key=lambda row: len(row["quote"]))["sourceRef"]
        return json.dumps({
            "catalogId": payload["catalogId"], "required": False, "missingSlots": [],
            "question": None, "normalizedContext": {}, "answerableConditionally": False,
            "requirements": [], "release": {
                "kind": "IRRELEVANT_PENDING", "reason": "Synthetic irrelevant pending.",
                "inputQuote": None,
                "evidenceRefs": [{"sourceRef": "S999" if self.invalid else reference}],
            },
        })


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
@pytest.mark.parametrize("invalid", [False, True])
def test_real_engine_captures_long_private_review_and_failure_receipt_for_both_routes(
    route, invalid,
):
    decision = DecisionProvider(route=route, invalid=invalid)
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS])
    result = asyncio.run(workflow(decision, generation=generation).run(
        QUESTION, QuestionContext(), request_id="source-reference-private-audit",
    ))
    assert result.response.type == ("ERROR" if invalid else "ANSWER")
    assert result.response.trace.initial_route is route
    assert len(result.clarification_reviews) == 1
    review = result.clarification_reviews[0]
    assert isinstance(review, SourceReferenceClarificationReview)
    assert review.profile == "SOURCE_REFERENCE_V1"
    assert review.catalog_receipt is not None
    assert any(entry.quote == TEXT for entry in review.catalog_receipt.entries)
    reference_calls = [messages for messages in decision.calls
                       if "sourceCatalog" in json.loads(messages[-1].content)]
    assert len(reference_calls) == (2 if invalid else 1)
    assert bool(generation.calls) is not invalid
    if invalid:
        assert review.resolved is None
        assert result.response.trace.failures[-1].stage == "clarification_grounding"
    else:
        assert isinstance(review.resolved, CompiledSourceBoundClarificationDecision)
        assert review.resolved.release.evidence_refs[0].quote == TEXT
        assert len(review.resolved.release.evidence_refs[0].quote) > 2000
    stored = TypeAdapter(type(result)).dump_python(result, mode="json", by_alias=True)
    restored = TypeAdapter(type(result)).validate_python(stored)
    loaded = restored.clarification_reviews[0]
    assert isinstance(loaded, SourceReferenceClarificationReview)
    assert loaded.catalog_receipt == review.catalog_receipt
    loaded.validate_lineage(question=QUESTION, sources=Sources())
    assert loaded.resolved == review.resolved
    direct = SourceReferenceClarificationReview.model_validate_json(review.model_dump_json())
    direct.validate_lineage(question=QUESTION, sources=Sources())
    assert direct == review
    public = result.response.model_dump_json(by_alias=True)
    for private_field in ("catalogReceipt", "sourceCatalog", "catalogId", "sourceRef", TEXT):
        assert private_field not in public


@pytest.mark.parametrize("conflict", [
    "source_bound_clarification_release", "question_bound_answerability",
    "sources_first_presentation",
    "rule_bound_review", "server_owned_rule_witnesses", "isolated_rule_review",
    "source_first_rule_review", "premise_bound_rule_review", "frozen_requirement_review",
])
def test_engine_rejects_reference_conflicts_before_provider_calls(conflict):
    provider = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError):
        workflow(provider, **{conflict: conflict != "source_bound_clarification_release"})
    assert provider.calls == ()


def test_off_workflow_capture_dump_load_keeps_legacy_review_type_and_wire_shape():
    class LegacyDecisionProvider(DecisionProvider):
        async def complete_json(self, messages):
            schema = current_output_schema()
            if schema.get("title") != "SourceBoundClarificationDecision":
                return await super().complete_json(messages)
            self.calls.append(tuple(messages))
            self.schemas.append(copy.deepcopy(schema))
            return json.dumps({
                "required": False, "missingSlots": [], "question": None,
                "normalizedContext": {}, "answerableConditionally": False, "requirements": [],
                "release": {"kind": "IRRELEVANT_PENDING", "reason": "Synthetic release.",
                            "inputQuote": None, "evidenceRefs": [{
                                "evidenceId": "E1", "nodeId": NODE,
                                "quote": "Synthetic selected source",
                            }]},
            })

    decision = LegacyDecisionProvider()
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS])
    result = asyncio.run(workflow(
        decision, generation=generation, source_reference_clarification=False,
    ).run(QUESTION, QuestionContext(), request_id="legacy-private-audit"))
    assert result.response.type == "ANSWER"
    assert type(result.clarification_reviews[0]) is ClarificationReview
    stored = TypeAdapter(type(result)).dump_python(result, mode="json", by_alias=True)
    assert set(stored["clarification_reviews"][0]) == {"pending", "context", "evidence", "resolved"}
    restored = TypeAdapter(type(result)).validate_python(stored)
    assert type(restored.clarification_reviews[0]) is ClarificationReview
    assert TypeAdapter(type(result)).dump_python(restored, mode="json", by_alias=True) == stored


@pytest.mark.parametrize("explicit", [None, False, True], ids=["default", "off", "on"])
def test_runtime_flag_is_explicit_defaults_off_and_forwards_to_internal_builder(
    tmp_path, monkeypatch, explicit,
):
    import edu_law_rag.workflow.runtime as runtime

    captured = []

    def build(root, providers, resources, **options):
        captured.append(options["source_reference_clarification"])
        return runtime.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    def forbidden(*args, **kwargs):
        pytest.fail("Borrowed-provider runtime unexpectedly constructed providers")

    monkeypatch.setattr(runtime, "build_query_providers", forbidden)
    monkeypatch.setattr(runtime, "_build_runtime", build)
    options = {} if explicit is None else {"source_reference_clarification": explicit}
    built = runtime.build_workflow_runtime(
        tmp_path, {"SOURCE_REFERENCE_CLARIFICATION": "1", "SOURCE_REFERENCE_PROFILE": "1"},
        providers=SimpleNamespace(), **options,
    )
    built.close()
    assert captured == [explicit is True]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("conflict", [
    "source_bound_clarification_release", "sources_first_presentation",
    "question_bound_answerability", "development_source_review", "development_source_first_review",
    "development_premise_review", "development_requirements_review",
])
def test_runtime_rejects_reference_conflict_before_provider_or_artifact_loading(
    tmp_path, monkeypatch, conflict,
):
    import edu_law_rag.workflow.runtime as runtime

    def forbidden(*args, **kwargs):
        pytest.fail("Invalid reference profile crossed provider/artifact boundary")

    monkeypatch.setattr(runtime, "build_query_providers", forbidden)
    monkeypatch.setattr(runtime, "_build_runtime", forbidden)
    with pytest.raises(ValueError):
        runtime.build_workflow_runtime(
            tmp_path, {}, source_reference_clarification=True,
            **{conflict: conflict != "source_bound_clarification_release"},
        )
    assert list(tmp_path.iterdir()) == []


def _fake_runtime_resources(tmp_path, monkeypatch) -> list[dict[str, object]]:
    """Every heavy resource of ``_build_runtime`` faked; returns the Qdrant opens it records."""
    import edu_law_rag.workflow.runtime as runtime

    config = SimpleNamespace(bundle_path=tmp_path, model_cache_path=tmp_path, context_bytes=36000)
    hybrid = SimpleNamespace(
        dense_model=runtime.MODEL_ID, dense_model_revision=runtime.MODEL_REVISION,
        dense_dimension=1024, dense_query_prefix="", dense_passage_prefix="",
        dense_max_sequence_length=2048, clean_tree_path=tmp_path,
        index_path=tmp_path, manifest_path="synthetic-manifest.json", collection_name="synthetic",
        candidate_limit=100, dense_rrf_weight=1, lexical_rrf_weight=1,
    )
    (tmp_path / hybrid.manifest_path).write_text("{}", encoding="utf-8")
    client = SimpleNamespace(count=lambda *a, **kw: SimpleNamespace(count=0), close=lambda: None)
    opened: list[dict[str, object]] = []

    def open_qdrant(**kw):
        opened.append(kw)
        return client

    monkeypatch.setattr(runtime, "load_hierarchical_rag_config", lambda *a: config)
    monkeypatch.setattr(runtime, "load_bundle", lambda *a: ([], [], None))
    monkeypatch.setattr(runtime, "validate_standard_index", lambda *a: hybrid)
    monkeypatch.setattr(runtime, "sha256_file", lambda *a: "same-synthetic-hash")
    monkeypatch.setattr(runtime, "SourceResolver", lambda **kw: Sources())
    monkeypatch.setattr(runtime, "load_encoder", lambda *a: SimpleNamespace())
    monkeypatch.setattr(runtime, "QdrantClient", open_qdrant)
    monkeypatch.setattr(runtime, "IndexManifest", SimpleNamespace(
        model_validate_json=lambda *a: SimpleNamespace(point_count=0),
    ))
    monkeypatch.setattr(runtime, "validate_payloads", lambda *a: None)
    monkeypatch.setattr(runtime, "load_content_units", lambda *a: ())
    monkeypatch.setattr(runtime, "create_sparse_encoder", lambda *a: None)
    monkeypatch.setattr(runtime, "HybridRetriever", lambda **kw: Retriever())
    monkeypatch.setattr(runtime, "EmbeddingStore", lambda *a: None)
    monkeypatch.setattr(runtime, "PaperStyleRetriever", lambda *a, **kw: None)
    monkeypatch.setattr(runtime, "HierarchicalRAGRetriever", lambda *a, **kw: Retriever())
    monkeypatch.setattr(runtime, "FamilyHybridSettings", SimpleNamespace(load=lambda root: (
        SimpleNamespace(dense_rrf_weight=1, lexical_rrf_weight=1, candidate_limit=50,
                        rank_constant=60))))
    monkeypatch.setattr(runtime, "FamilyHybridRetriever", lambda *a, **kw: Retriever())
    return opened


def _providers() -> SimpleNamespace:
    provider = SimpleNamespace(model="fake")
    return SimpleNamespace(planner=provider, decision=provider, fast=provider, deep=provider)


@pytest.mark.parametrize("enabled", [False, True], ids=["off", "on"])
def test_internal_runtime_builder_passes_reference_flag_to_actual_engine(
    tmp_path, monkeypatch, enabled,
):
    import edu_law_rag.workflow.runtime as runtime

    _fake_runtime_resources(tmp_path, monkeypatch)
    with ExitStack() as resources:
        built = runtime._build_runtime(
            tmp_path, _providers(), resources, source_reference_clarification=enabled,
        )
        try:
            assert type(built.workflow) is AdaptiveWorkflow
            assert built.workflow.source_reference_clarification is enabled
        finally:
            built.close()


@pytest.mark.parametrize(("profile", "opens"), [("ARTICLE_LEGACY", 1), ("FAMILY_V1", 0)])
def test_only_the_article_hybrid_opens_the_local_qdrant_collection(
    tmp_path, monkeypatch, profile, opens,
):
    """F52: the served FAMILY_V1 ranks bundle vectors; Qdrant local mode locks one process."""
    import edu_law_rag.workflow.runtime as runtime
    from edu_law_rag.retrieval.family_hybrid import HybridProfile

    opened = _fake_runtime_resources(tmp_path, monkeypatch)
    with ExitStack() as resources:
        built = runtime._build_runtime(tmp_path, _providers(), resources,
                                       hybrid_profile=HybridProfile(profile))
        try:
            assert len(opened) == opens
            assert (built.article_hybrid is None) is (opens == 0)
            assert built.workflow._hybrid_retriever is not None
        finally:
            built.close()


class Native:
    def __init__(self):
        self.calls = []

    def retrieve(self, question, *, top_k):
        self.calls.append((question, top_k))
        return [SimpleNamespace(id=RECORD["id"], text=TEXT, source=DOC + ".md",
                                metadata=RECORD["metadata"], score=1)]


class TypedDecisionProvider(DecisionProvider):
    async def complete_json(self, messages):
        schema = current_output_schema()
        if schema.get("title") != "TypedClarificationDecision":
            return await super().complete_json(messages)
        self.calls.append(tuple(messages))
        self.schemas.append(copy.deepcopy(schema))
        payload = json.loads(messages[-1].content)
        return json.dumps({
            "catalogId": payload["catalogId"], "mode": "IRRELEVANT_PENDING",
            "question": None, "requirements": [],
            "sourceRefs": [{"sourceRef": payload["sourceCatalog"][0]["sourceRef"]}],
            "callerRef": None, "reason": "Synthetic pending is irrelevant.",
        })


@pytest.mark.parametrize("route", [Route.HYBRID_RAG, Route.HIERARCHICAL_RAG])
def test_typed_wire_reaches_unchanged_answer_pipeline_through_both_routes(route):
    decision = TypedDecisionProvider(route=route)
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS])
    result = asyncio.run(workflow(
        decision, generation=generation, typed_clarification=True,
    ).run(QUESTION, QuestionContext(), request_id="typed-shared-route"))
    assert result.response.type == "ANSWER"
    assert result.response.trace.initial_route is route
    assert len(generation.calls) == 2  # Existing draft and verifier, no new review loop.
    review = result.clarification_reviews[0]
    assert isinstance(review, SourceReferenceClarificationReview)
    review.validate_lineage(question=QUESTION, sources=Sources())
    assert review.resolved.release.kind == "IRRELEVANT_PENDING"
    assert sum(s.get("title") == "TypedClarificationDecision" for s in decision.schemas) == 1
    public = result.response.model_dump_json(by_alias=True)
    assert "callerSpanCatalog" not in public and "sourceCatalog" not in public


def test_typed_wire_is_inherited_by_all_common_native_baselines_without_extra_generator_calls():
    decision = TypedDecisionProvider()
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS] * 4)
    adaptive = workflow(decision, generation=generation, typed_clarification=True)
    native = {method: Native() for method in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH")}
    suite = CommonWorkflowSuite(
        native=NativeRetrievers(native),
        bridge=CanonicalChunkBridge(chunks=[RECORD], node_ids=[NODE], sources=Sources()),
        adaptive=adaptive, decision=decision, fast=generation, deep=generation,
    )
    assert all(item.typed_clarification for item in suite.workflows.values())
    results = [asyncio.run(run_common_case(
        suite, method=method, question=QUESTION, context=QuestionContext(), request_id=method,
    )) for method in suite.methods]
    assert all(r["postVerifier"]["response"]["type"] == "ANSWER" for r in results)
    assert sum(s.get("title") == "TypedClarificationDecision" for s in decision.schemas) == 4
    assert len(generation.calls) == 8
    assert all(item.calls == [(QUESTION, 100)] for item in native.values())


def test_three_native_common_consumers_inherit_and_execute_adaptive_reference_profile():
    decision = DecisionProvider()
    generation = FakeJsonChatProvider(model="fake", responses=[DRAFT, PASS] * 4)
    adaptive = workflow(decision, generation=generation)
    native = {method: Native() for method in ("B1_DENSE", "B2_HYBRID", "B3_GRAPH")}
    suite = CommonWorkflowSuite(
        native=NativeRetrievers(native),
        bridge=CanonicalChunkBridge(chunks=[RECORD], node_ids=[NODE], sources=Sources()),
        adaptive=adaptive, decision=decision, fast=generation, deep=generation,
    )
    assert all(item.source_reference_clarification for item in suite.workflows.values())
    results = [asyncio.run(run_common_case(
        suite, method=method, question=QUESTION, context=QuestionContext(), request_id=method,
    )) for method in suite.methods]
    assert all(row["postVerifier"]["response"]["type"] == "ANSWER" for row in results)
    assert [row["methodIdentity"] for row in results] == [
        "DENSE_ONLY", "DENSE_BM25_RRF", "ENTITY_GRAPH_TRAVERSAL", "ADAPTIVE_ROUTER",
    ]
    reference_schemas = [schema for schema in decision.schemas
                         if schema.get("title") == "ReferenceClarificationDecision"]
    assert len(reference_schemas) == 4
    assert len(generation.calls) == 8
    for messages in generation.calls:
        payload = json.loads(messages[-1].content)
        assert "catalogId" not in payload and "sourceCatalog" not in payload
    assert all(item.calls == [(QUESTION, 100)] for item in native.values())
