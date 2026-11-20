import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from edu_law_eval.baseline_inventory import ENCODER_CONTRACT, BaselinePaths
from edu_law_eval.native_baselines import (
    BudgetedRetriever,
    NativePromptGenerator,
    open_grounded_hybrid_pipeline,
    open_native_hybrid_pipeline,
    open_native_retrievers,
)


class FakeEmbedder:
    model_name = ENCODER_CONTRACT["embedding_model"]
    revision = ENCODER_CONTRACT["embedding_revision"]
    dimension = 1024
    query_prefix = ""
    passage_prefix = ""
    max_sequence_length = 2048

    def encode_query(self, text):
        raise AssertionError("Fixture retrievers must not load an embedding model")


@pytest.fixture
def checkouts(tmp_path: Path) -> tuple[BaselinePaths, Path, Path]:
    paths = BaselinePaths.from_root(tmp_path / "baselines")
    for repo, package in (
        (paths.hybrid_repo, "standard_rag"),
        (paths.hybrid_repo, "hybrid_rag"),
        (paths.graph_repo, "kg_rag"),
    ):
        directory = repo / package
        directory.mkdir(parents=True)
        (directory / "__init__.py").write_text("")
        (directory / "config.py").write_text(
            "class Settings:\n    def __init__(self, **kwargs): self.__dict__.update(kwargs)\n"
        )
        (directory / "runtime.py").write_text(
            "from types import SimpleNamespace\n"
            "class Retriever:\n"
            "    def __init__(self, settings, embedder):\n"
            "        self.settings, self.embedder, self.calls = settings, embedder, []\n"
            "    def retrieve(self, question, top_k):\n"
            "        self.calls.append((question, top_k))\n"
            f"        return [SimpleNamespace(id='{package}',text=question,source='fixture.md',"
            "metadata={'document_id':'vnu_qd_3626_2022'},score=0.9)]\n"
            "def load_pipeline(settings, *, embedder=None, generator=None):\n"
            "    assert generator is None\n"
            "    return SimpleNamespace(retriever=Retriever(settings,embedder))\n"
        )
    root = tmp_path / "main"
    return paths, root, root / "tmp/native-unused-log.jsonl"


def test_native_loader_preserves_method_query_and_does_not_invoke_generator_or_log(checkouts):
    paths, root, log = checkouts
    before_path = list(sys.path)
    before_bytecode = sys.dont_write_bytecode
    embedder = FakeEmbedder()
    with open_native_retrievers(
        paths, embedder=embedder, repository_root=root, log_path=log
    ) as suite:
        for method, expected in (
            ("B2_HYBRID", "hybrid_rag"),
            ("B3_GRAPH", "kg_rag"),
        ):
            hits = suite.retrieve(method, "Một câu hỏi không biến đổi?", top_k=5)
            assert hits[0].chunk_id == expected
            assert hits[0].text == "Một câu hỏi không biến đổi?"
            assert hits[0].score == 0.9
        assert suite.identities == {
            "B2_HYBRID": "DENSE_BM25_RRF",
            "B3_GRAPH": "ENTITY_GRAPH_TRAVERSAL",
        }
    assert sys.path == before_path and sys.dont_write_bytecode == before_bytecode
    assert not log.exists()
    assert not list(paths.root.rglob("__pycache__"))
    assert not any(
        name.split(".")[0] in {"standard_rag", "hybrid_rag", "kg_rag"} for name in sys.modules
    )
    with pytest.raises(RuntimeError, match="closed"):
        suite.retrieve("B2_HYBRID", "hỏi tiếp", top_k=5)


def test_loader_rejects_module_shadowing_without_evicting_existing_module(checkouts, monkeypatch):
    paths, root, log = checkouts
    module = ModuleType("standard_rag")
    module.__file__ = str(root / "untrusted/standard_rag/__init__.py")
    monkeypatch.setitem(sys.modules, "standard_rag", module)
    before = list(sys.path)
    with (
        pytest.raises(ValueError, match="module origin"),
        open_native_retrievers(paths, embedder=FakeEmbedder(), repository_root=root, log_path=log),
    ):
        pytest.fail("Must not import a shadowed baseline")
    assert sys.modules["standard_rag"] is module and sys.path == before


def test_loader_restores_import_state_when_a_native_runtime_fails(checkouts):
    paths, root, log = checkouts
    (paths.graph_repo / "kg_rag/runtime.py").write_text("raise ValueError('native failed')\n")
    before_path, before_bytecode = list(sys.path), sys.dont_write_bytecode
    with (
        pytest.raises(ValueError, match="native failed"),
        open_native_retrievers(paths, embedder=FakeEmbedder(), repository_root=root, log_path=log),
    ):
        pytest.fail("Must not suppress a native validation error")
    assert sys.path == before_path and sys.dont_write_bytecode == before_bytecode
    assert not any(name.startswith("kg_rag") for name in sys.modules)


@pytest.mark.parametrize("model", [None, object()])
def test_loader_does_not_download_a_model_when_embedder_is_missing(checkouts, model):
    paths, root, log = checkouts
    with (
        pytest.raises(ValueError, match="injected pinned embedder"),
        open_native_retrievers(paths, embedder=model, repository_root=root, log_path=log),
    ):
        pytest.fail("No fallback to native model download")


def test_native_log_path_cannot_target_external_checkout(checkouts):
    paths, root, _ = checkouts
    with (
        pytest.raises(ValueError, match="repository tmp"),
        open_native_retrievers(
            paths,
            embedder=FakeEmbedder(),
            repository_root=root,
            log_path=paths.graph_repo / "logs/query.jsonl",
        ),
    ):
        pytest.fail("External checkout must stay read-only")


@pytest.mark.parametrize(
    "method,top_k,question",
    [
        ("HIERARCHICAL_RAG_ONLY", 5, "q"),
        ("B3_GRAPH", 0, "q"),
        ("B2_HYBRID", 101, "q"),
        ("B2_HYBRID", 5, " "),
        ("B1_DENSE", 5, "q"),
    ],
)
def test_native_query_boundary_rejects_invalid_inputs(checkouts, method, top_k, question):
    paths, root, log = checkouts
    with (
        open_native_retrievers(
            paths, embedder=FakeEmbedder(), repository_root=root, log_path=log
        ) as suite,
        pytest.raises(ValueError),
    ):
        suite.retrieve(method, question, top_k=top_k)


def test_empty_graph_result_is_not_replaced_by_dense_or_hybrid(checkouts):
    paths, root, log = checkouts
    runtime = paths.graph_repo / "kg_rag/runtime.py"
    runtime.write_text(
        runtime.read_text().replace("return [SimpleNamespace(", "return [] # [SimpleNamespace(")
    )
    with open_native_retrievers(
        paths, embedder=FakeEmbedder(), repository_root=root, log_path=log
    ) as suite:
        assert suite.retrieve("B3_GRAPH", "q", top_k=5) == ()


@pytest.mark.parametrize(
    "original,replacement",
    [
        ("id='kg_rag',", ""),
        ("score=0.9", "score=float('nan')"),
        ("'document_id':'vnu_qd_3626_2022'", "'document_id':'outside_corpus'"),
    ],
)
def test_invalid_native_evidence_is_a_domain_error(checkouts, original, replacement):
    paths, root, log = checkouts
    runtime = paths.graph_repo / "kg_rag/runtime.py"
    runtime.write_text(runtime.read_text().replace(original, replacement))
    with (
        open_native_retrievers(
            paths, embedder=FakeEmbedder(), repository_root=root, log_path=log
        ) as suite,
        pytest.raises(ValueError, match="invalid evidence"),
    ):
        suite.retrieve("B3_GRAPH", "q", top_k=5)


def test_hybrid_pipeline_sends_the_native_prompt_through_the_callers_llm(checkouts):
    paths, root, log = checkouts
    (paths.hybrid_repo / "standard_rag/generator.py").write_text(
        "def build_messages(question, evidences):\n"
        "    return [{'role': 'system', 'content': 'native'},\n"
        "            {'role': 'user', 'content': question + '|' + ','.join(evidences)}]\n"
    )
    (paths.hybrid_repo / "hybrid_rag/runtime.py").write_text(
        "from types import SimpleNamespace\n"
        "def load_pipeline(settings, *, embedder=None, generator=None):\n"
        "    return SimpleNamespace(settings=settings, embedder=embedder, generator=generator)\n"
    )
    sent, wrapped = [], []
    embedder = FakeEmbedder()
    with open_native_hybrid_pipeline(
        paths, embedder=embedder, repository_root=root, log_path=log,
        complete_text=lambda messages: sent.append(messages) or "  Đáp án [E1]\n",
        wrap_generator=lambda native: wrapped.append(native) or native,
    ) as pipeline:
        assert pipeline.generator is wrapped[0] and pipeline.embedder is embedder
        assert pipeline.generator.generate("Hỏi?", ["E1", "E2"]) == "Đáp án [E1]"
        assert sent == [[{"role": "system", "content": "native"},
                         {"role": "user", "content": "Hỏi?|E1,E2"}]]
        assert pipeline.settings.bm25_index_dir == paths.bm25_index
        assert pipeline.settings.standard.index_dir == paths.dense_index
    assert not any(name.split(".")[0] in {"standard_rag", "hybrid_rag"} for name in sys.modules)


def test_native_prompt_generator_rejects_empty_content():
    generator = NativePromptGenerator(lambda q, e: [{"role": "user", "content": q}],
                                      lambda messages: "  \n")
    with pytest.raises(RuntimeError, match="empty content"):
        generator.generate("q", [])


def test_hybrid_pipeline_keeps_embedder_and_log_guards(checkouts):
    paths, root, log = checkouts
    with (
        pytest.raises(ValueError, match="injected pinned embedder"),
        open_native_hybrid_pipeline(paths, embedder=None, repository_root=root, log_path=log,
                                    complete_text=lambda messages: "x"),
    ):
        pytest.fail("No fallback to native model download")
    with (
        pytest.raises(ValueError, match="repository tmp"),
        open_native_hybrid_pipeline(paths, embedder=FakeEmbedder(), repository_root=root,
                                    log_path=paths.hybrid_repo / "logs/q.jsonl",
                                    complete_text=lambda messages: "x"),
    ):
        pytest.fail("External checkout must stay read-only")


def test_budgeted_retriever_uses_the_adaptive_cap_rule_at_the_candidate_depth():
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Trace:
        evidences: list
        fused_hits: list

    class Inner:
        def __init__(self):
            self.depths = []

        def retrieve_with_trace(self, question, top_k):
            self.depths.append(top_k)
            items = [SimpleNamespace(id=f"c{i}", text="x" * size)
                     for i, size in enumerate((10, 15, 3, 20, 2))]
            return Trace(evidences=items, fused_hits=["kept"])

    inner = Inner()
    retriever = BudgetedRetriever(inner, depth=40, budget=16)
    trace = retriever.retrieve_with_trace("q", 5)
    # Order kept; a unit that no longer fits is skipped, later smaller units still enter.
    assert [e.id for e in trace.evidences] == ["c0", "c2", "c4"]
    assert trace.fused_hits == ["kept"] and inner.depths == [40]
    assert [e.id for e in retriever.retrieve("q", 5)] == ["c0", "c2", "c4"]
    with pytest.raises(ValueError, match="positive"):
        BudgetedRetriever(inner, depth=0, budget=16)


def test_hybrid_pipeline_applies_the_budget_only_when_asked(checkouts):
    paths, root, log = checkouts
    (paths.hybrid_repo / "standard_rag/generator.py").write_text(
        "def build_messages(question, evidences):\n    return []\n")
    (paths.hybrid_repo / "hybrid_rag/runtime.py").write_text(
        "from types import SimpleNamespace\n"
        "def load_pipeline(settings, *, embedder=None, generator=None):\n"
        "    return SimpleNamespace(retriever='native', generator=generator)\n"
    )
    for budget, expected in ((None, False), (24000, True)):
        with open_native_hybrid_pipeline(
            paths, embedder=FakeEmbedder(), repository_root=root, log_path=log,
            complete_text=lambda messages: "x", context_bytes=budget,
        ) as pipeline:
            assert isinstance(pipeline.retriever, BudgetedRetriever) is expected
            if expected:
                assert (pipeline.retriever.inner, pipeline.retriever.depth,
                        pipeline.retriever.budget) == ("native", 40, 24000)


def test_postprocess_runs_before_the_citation_check_and_keeps_the_raw_text():
    generator = NativePromptGenerator(lambda q, e: [{"role": "user", "content": q}],
                                      lambda messages: "  notes\n\n\nĐáp án [E1]  ",
                                      postprocess=lambda text: text.split("\n\n\n")[-1])
    assert generator.generate("q", []) == "Đáp án [E1]"
    assert generator.last_raw == "  notes\n\n\nĐáp án [E1]  "


def test_grounded_pipeline_uses_the_checkouts_stage_and_maps_retryable_output_errors(checkouts):
    from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError

    paths, root, log = checkouts
    (paths.hybrid_repo / "hybrid_rag/grounded.py").write_text(
        "class LLMOutputError(RuntimeError):\n"
        "    def __init__(self, code): super().__init__(code); self.code = code\n"
        "class GroundedAnswerer:\n"
        "    def __init__(self, complete): self.complete = complete\n"
        "def pack_balanced_context(evidences, budget): return list(evidences)[:2]\n"
    )
    (paths.hybrid_repo / "hybrid_rag/runtime.py").write_text(
        "from types import SimpleNamespace\n"
        "def load_pipeline(settings, *, embedder=None, answerer=None):\n"
        "    return SimpleNamespace(settings=settings, embedder=embedder, answerer=answerer)\n"
    )
    outputs = [ProviderResponseError("cut", code=ProviderResponseCode.TRUNCATED),
               ProviderResponseError("bad", code=ProviderResponseCode.INVALID_ENVELOPE), "{}"]

    def complete_json(messages, schema):
        output = outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return output

    with open_grounded_hybrid_pipeline(paths, embedder=FakeEmbedder(), repository_root=root,
                                       log_path=log, complete_json=complete_json) as handle:
        settings = handle.pipeline.settings
        assert (settings.answer_profile, settings.answer_context_bytes,
                settings.answer_candidate_depth) == ("GROUNDED_V1", 24000, 40)
        complete = handle.pipeline.answerer.complete
        with pytest.raises(RuntimeError) as cut:
            complete([{"role": "user", "content": "q"}], {"type": "object"})
        assert type(cut.value).__name__ == "LLMOutputError" and cut.value.code == "TRUNCATED"
        with pytest.raises(ProviderResponseError):  # not an output-shape code: not retried
            complete([], {})
        assert complete([], {}) == "{}"
        assert handle.expected_context([1, 2, 3]) == [1, 2]
    assert not any(name.split(".")[0] in {"standard_rag", "hybrid_rag"} for name in sys.modules)
