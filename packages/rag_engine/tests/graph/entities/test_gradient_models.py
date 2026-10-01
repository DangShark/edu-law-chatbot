import pytest
from edu_law_rag.graph.entities.gradient_models import MODEL_CONFIG, LocalGradientModels


def test_optional_runtime_declares_sentencepiece_for_locked_reranker():
    import tomllib
    from pathlib import Path

    project = tomllib.loads((Path(__file__).parents[5] / "pyproject.toml").read_text())
    requirements = project["project"]["optional-dependencies"]["graph-v5"]
    assert any(item.startswith("sentencepiece") for item in requirements)


def test_vector_cache_resumes_without_reencoding(tmp_path):
    calls = []

    def encode(texts):
        calls.append(texts)
        return tuple((1.0, *([0.0] * 1023)) for _ in texts)

    models = LocalGradientModels(tmp_path, encoder=encode)
    result = models.embed(("one", "one", "two"))
    assert len(result) == 3
    assert calls == [("one", "two")]
    resumed = LocalGradientModels(tmp_path, encoder=lambda _: pytest.fail("cache miss"))
    assert resumed.embed(("one",)) == result[:1]


def test_new_model_contract_coexists_with_historical_cache_config(tmp_path):
    (tmp_path / "model-config.json").write_text("historical", encoding="utf-8")

    LocalGradientModels(
        tmp_path,
        encoder=lambda texts: tuple((1.0, *([0.0] * 1023)) for _ in texts),
    )

    configs = tuple((tmp_path / "model-configs").glob("*.json"))
    assert len(configs) == 1
    assert configs[0].read_bytes() != b"historical"


def test_dimension_mismatch_does_not_silently_truncate_or_pad(tmp_path):
    models = LocalGradientModels(tmp_path, encoder=lambda _: ((1.0, 0.0),))
    with pytest.raises(ValueError, match="dimension"):
        models.embed(("one",))


def test_entity_embeddings_use_locked_vietnamese_model_without_prefix(tmp_path, monkeypatch):
    captured = []

    class FakeTorch:
        float32 = object()

        @staticmethod
        def set_num_threads(_threads):
            return None

    class FakeModel:
        def __init__(self, *_args, **_kwargs):
            self.max_seq_length = None

        @staticmethod
        def get_sentence_embedding_dimension():
            return 1024

        def encode(self, texts, **_kwargs):
            captured.append(texts)
            return [(1.0, *([0.0] * 1023)) for _ in texts]

    class FakeSentenceTransformers:
        SentenceTransformer = FakeModel

    def fake_import(name):
        if name == "torch":
            return FakeTorch
        if name == "sentence_transformers":
            return FakeSentenceTransformers
        raise AssertionError(name)

    monkeypatch.setattr(
        "edu_law_rag.graph.entities.gradient_models.importlib.import_module",
        fake_import,
    )
    models = LocalGradientModels(tmp_path)
    models.embed(("Điều kiện chuyển trường",))

    assert MODEL_CONFIG["embeddingModel"] == "AITeamVN/Vietnamese_Embedding"
    assert MODEL_CONFIG["embeddingRevision"] == (
        "dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
    )
    assert MODEL_CONFIG["embeddingDimension"] == 1024
    assert MODEL_CONFIG["embeddingMaxTokens"] == 2048
    assert captured == [["Điều kiện chuyển trường"]]


def test_rerank_cache_stores_raw_logits_without_sigmoid(tmp_path):
    calls = []

    def rerank(query, documents):
        calls.append((query, documents))
        return (3.0, -3.0)

    models = LocalGradientModels(tmp_path, reranker=rerank)
    assert models.rerank("q", ("a", "b")) == (3.0, -3.0)
    assert models.rerank("q", ("a", "b")) == (3.0, -3.0)
    assert len(calls) == 1
