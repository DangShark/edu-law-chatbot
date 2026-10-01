import json

import pytest
from edu_law_rag.graph.entities.gradient_backend import ModelGradientBackend
from edu_law_rag.graph.entities.gradient_journal import CallJournal
from test_gradient_state import mention, seeded


class Models:
    def embed(self, texts):
        return tuple((1.0, 0.0) for _ in texts)

    def rerank(self, query, documents):
        return tuple(2.0 if i == 0 else -2.0 for i, _ in enumerate(documents))


class FarModels(Models):
    def __init__(self):
        self.rerank_calls = 0

    def embed(self, texts):
        return ((1.0, 0.0), *((0.0, 1.0) for _ in texts[1:]))

    def rerank(self, query, documents):
        self.rerank_calls += 1
        return super().rerank(query, documents)


class Provider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, wrong=False):
        self.wrong = wrong

    def complete_json(self, messages):
        candidates = json.loads(messages[1].content)["candidates"]
        return json.dumps(
            {
                "selectedEntityId": "bogus" if self.wrong else candidates[0]["entityId"],
                "canonicalName": "Merged",
                "explanation": "Fixture",
            }
        )


def test_backend_keeps_raw_logit_and_sigmoid_score_and_topk(tmp_path):
    backend = ModelGradientBackend(Models(), CallJournal(tmp_path, Provider()))
    scored = backend.score(mention("x", "New"), seeded().entities, 2)
    assert len(scored) == 2
    assert scored[0].raw_logit == 2.0
    assert scored[0].score == pytest.approx(0.880797078)
    assert scored[1].score == pytest.approx(0.119202922)


def test_backend_choice_is_schema_validated_and_bound_to_candidates(tmp_path):
    backend = ModelGradientBackend(Models(), CallJournal(tmp_path, Provider()))
    candidate = seeded().entities[:1]
    assert (
        backend.choose(mention("x", "New"), candidate).selected_entity_id == candidate[0].entity_id
    )
    bad = ModelGradientBackend(Models(), CallJournal(tmp_path / "bad", Provider(True), attempts=1))
    with pytest.raises(RuntimeError, match="exhausted"):
        bad.choose(mention("x", "New"), candidate)


def test_distance_gate_skips_expensive_reranker_without_fabricating_scores(tmp_path):
    models = FarModels()
    backend = ModelGradientBackend(models, CallJournal(tmp_path, Provider()))
    scored = backend.score(mention("x", "New"), seeded().entities, 2)
    assert models.rerank_calls == 0
    assert all(candidate.score is None for candidate in scored)
