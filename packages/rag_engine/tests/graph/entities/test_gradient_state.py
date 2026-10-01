from __future__ import annotations

import pytest
from edu_law_rag.graph.entities.gradient_contracts import RawEntityMention, RawSourceUnit
from edu_law_rag.graph.entities.gradient_selection import ScoredEntityCandidate
from edu_law_rag.graph.entities.gradient_state import (
    GradientState,
    MergeChoice,
    resolve_source_unit,
)
from edu_law_rag.graph.models import EntityType, SupportingEvidence


def mention(i: str, name: str, node: str = "n", kind: str = "LEGAL_CONCEPT") -> RawEntityMention:
    return RawEntityMention(
        mention_id=i,
        name=name,
        description="Description " + i,
        entity_type=EntityType(kind),
        confidence=0.9,
        evidence=(SupportingEvidence(node_id=node, quote="Evidence " + i),),
    )


def unit(i: str, *items: RawEntityMention) -> RawSourceUnit:
    return RawSourceUnit(
        context_id=i,
        source_node_id=items[0].evidence[0].node_id if items else "n",
        response_sha256="a" * 64,
        entity_disposition="EXTRACTED" if items else "NO_ENTITY_REQUIRED",
        relation_disposition="NO_RELATION_REQUIRED",
        reason="Fixture",
        entities=items,
    )


class Backend:
    def __init__(self) -> None:
        self.pools: list[tuple[str, ...]] = []
        self.choices: list[tuple[str, ...]] = []
        self.invalid = False
        self.no_match = False

    def score(self, incoming, candidates, top_k):
        self.pools.append(tuple(c.entity_id for c in candidates))
        return tuple(
            ScoredEntityCandidate(
                entity_id=c.entity_id, cosine_distance=0.1, score=0.9 if i == 0 else 0.1
            )
            for i, c in enumerate(candidates[:top_k])
        )

    def choose(self, incoming, candidates):
        self.choices.append(tuple(c.entity_id for c in candidates))
        return MergeChoice(
            selected_entity_id=(
                None if self.no_match else "invalid" if self.invalid else candidates[0].entity_id
            ),
            canonical_name=("Renamed" if len(self.choices) == 1 else "Renamed second")
            if not self.no_match
            else None,
            explanation="Fixture decision",
        )


def seeded() -> GradientState:
    return resolve_source_unit(
        GradientState(),
        unit("seed", *(mention(str(i), f"Name {i}") for i in range(11))),
        document_id="doc",
        backend=Backend(),
    )


def test_bootstrap_does_not_call_similarity_and_keeps_origin_mentions():
    backend = Backend()
    state = resolve_source_unit(
        GradientState(), unit("s", mention("1", "A")), document_id="doc", backend=backend
    )
    assert backend.pools == []
    assert state.entities[0].mention_ids == ("1",)
    assert state.traces[0].reason == "BOOTSTRAP"
    assert state.review_status == "UNREVIEWED"


def test_exact_merge_unions_evidence_without_similarity():
    backend = Backend()
    state = resolve_source_unit(
        seeded(), unit("s", mention("x", "Name 0", "other")), document_id="doc", backend=backend
    )
    assert len(state.entities) == 11
    assert backend.pools == []
    assert state.entities[0].mention_ids == ("0", "x")
    assert len(state.entities[0].evidence) == 2
    assert state.mention_redirects["x"] == state.mention_redirects["0"]


@pytest.mark.parametrize("kind", ["DOCUMENT", "PROVISION"])
def test_identity_scope_prevents_merging_distinct_origins(kind):
    backend = Backend()
    state = resolve_source_unit(
        seeded(), unit("s", mention("x", "Same", "one", kind)), document_id="doc", backend=backend
    )
    state = resolve_source_unit(
        state, unit("t", mention("y", "Same", "two", kind)), document_id="doc", backend=backend
    )
    assert state.mention_redirects["x"] != state.mention_redirects["y"]


def test_document_partition_never_offers_cross_document_candidates():
    backend = Backend()
    state = resolve_source_unit(
        seeded(), unit("s", mention("x", "Name 0")), document_id="another-doc", backend=backend
    )
    assert len(state.entities) == 12
    assert backend.pools == []


def test_singleton_gradient_prefix_uses_llm_and_preserves_alias_redirect():
    backend = Backend()
    state = resolve_source_unit(
        seeded(), unit("s", mention("x", "Different")), document_id="doc", backend=backend
    )
    assert len(backend.choices[0]) == 1
    assert state.entities[0].canonical_name == "Renamed"
    assert state.mention_redirects["x"] == state.mention_redirects["0"]
    state = resolve_source_unit(
        state, unit("t", mention("y", "Different")), document_id="doc", backend=backend
    )
    assert len(backend.choices) == 1
    assert state.mention_redirects["y"] == state.mention_redirects["0"]


def test_staged_new_and_merged_entities_are_absent_from_same_unit_vector_pool():
    backend = Backend()
    before = seeded()
    state = resolve_source_unit(
        before,
        unit("s", mention("x", "First"), mention("y", "Second")),
        document_id="doc",
        backend=backend,
    )
    assert before.entities[0].entity_id not in backend.pools[1]
    assert state.mention_redirects["x"] != state.mention_redirects["y"]
    assert len(before.mention_redirects) == 11


def test_invalid_llm_choice_does_not_mutate_committed_state():
    backend = Backend()
    backend.invalid = True
    before = seeded()
    snapshot = before.model_dump_json()
    with pytest.raises(ValueError, match="outside selected"):
        resolve_source_unit(
            before, unit("s", mention("x", "Other")), document_id="doc", backend=backend
        )
    assert before.model_dump_json() == snapshot


def test_explicit_no_match_is_new():
    backend = Backend()
    backend.no_match = True
    state = resolve_source_unit(
        seeded(), unit("s", mention("x", "Other")), document_id="doc", backend=backend
    )
    assert len(state.entities) == 12
    assert state.traces[-1].reason == "LLM_NO_MATCH"


def test_repeated_context_and_mention_fail_closed():
    before = seeded()
    with pytest.raises(ValueError, match="context"):
        resolve_source_unit(
            before, unit("seed", mention("x", "X")), document_id="doc", backend=Backend()
        )
    with pytest.raises(ValueError, match="mention"):
        resolve_source_unit(
            before, unit("s", mention("0", "X")), document_id="doc", backend=Backend()
        )


def test_rename_collision_fails_instead_of_implicitly_merging_third_entity():
    before = seeded()

    class CollisionBackend(Backend):
        def choose(self, incoming, candidates):
            return MergeChoice(
                selected_entity_id=candidates[0].entity_id,
                canonical_name="Name 1",
                explanation="Collision",
            )

    with pytest.raises(ValueError, match="rename collision"):
        resolve_source_unit(
            before, unit("s", mention("x", "Other")), document_id="doc", backend=CollisionBackend()
        )
