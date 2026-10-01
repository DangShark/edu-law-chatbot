from __future__ import annotations

import unicodedata

import pytest
from edu_law_eval.legacy_retrieval.hierarchical.retriever import EntityAliasResolver
from edu_law_rag.graph.models import (
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
)


def _entity(
    entity_id: str,
    phrase: str,
    *,
    documents: tuple[str, ...] = ("doc_alpha",),
    entity_type: EntityType = EntityType.LEGAL_CONCEPT,
) -> GraphEntity:
    return GraphEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        canonical_name=phrase,
        evidence=tuple(
            SupportingEvidence(
                node_id=f"node:{document_id}:regulation:article_1",
                quote=phrase,
            )
            for document_id in documents
        ),
        confidence=0.9,
        review_status=ReviewStatus.APPROVED,
        model_name="synthetic-model",
        prompt_version="synthetic-regression",
    )


def _resolver(*entities: GraphEntity) -> EntityAliasResolver:
    return EntityAliasResolver(EntityGraph(clean_tree_sha256="a" * 64, entities=entities))


@pytest.mark.parametrize(
    ("symbol", "question"),
    [
        ("I", "Sinh viên cần điều kiện gì?"),
        ("I", "Việc miễn học phần được xét thế nào?"),
        ("R", "Chuyển trường cần hồ sơ gì?"),
        ("R", "Quy trình rút học phần ra sao?"),
    ],
)
def test_single_letter_alias_does_not_match_inside_vietnamese_word(
    symbol: str, question: str
) -> None:
    resolver = _resolver(_entity("entity:symbol", symbol))

    assert resolver.resolve(question, limit=5) == ()


@pytest.mark.parametrize("question", ["Điểm chữ tính thế nào?", "Điểm cũ có được giữ lại?"])
def test_point_reference_does_not_match_prefix_of_word(question: str) -> None:
    resolver = _resolver(_entity("entity:point", "Điểm c", entity_type=EntityType.PROVISION))

    assert resolver.resolve(question, limit=5) == ()


@pytest.mark.parametrize("question", ["Học phần R có được miễn không?", "Lớp I học ở đâu?"])
def test_standalone_letter_as_identifier_is_not_grade_alias(question: str) -> None:
    resolver = _resolver(_entity("entity:r", "R"), _entity("entity:i", "I"))

    assert resolver.resolve(question, limit=5) == ()


@pytest.mark.parametrize(
    ("symbol", "question"),
    [("R", "Ký hiệu R nghĩa là gì?"), ("I", "Điểm I được xử lý thế nào?")],
)
def test_standalone_grade_symbol_with_semantic_context_matches(symbol: str, question: str) -> None:
    resolver = _resolver(_entity("entity:symbol", symbol))

    assert tuple(match.entity_id for match in resolver.resolve(question, limit=5)) == (
        "entity:symbol",
    )


@pytest.mark.parametrize("normalization", ["NFC", "NFD"])
def test_real_phrase_matches_punctuation_and_unicode_normalization(normalization: str) -> None:
    resolver = _resolver(_entity("entity:withdrawal", "Rút học phần"))
    question = unicodedata.normalize(normalization, "Quy định về (RÚT HỌC PHẦN), là gì?")

    assert tuple(match.entity_id for match in resolver.resolve(question, limit=5)) == (
        "entity:withdrawal",
    )


def test_explicit_point_reference_with_location_context_matches() -> None:
    resolver = _resolver(_entity("entity:point", "Điểm b", entity_type=EntityType.PROVISION))

    matches = resolver.resolve("Điểm b khoản 2 Điều 7 quy định gì?", limit=5)

    assert tuple(match.entity_id for match in matches) == ("entity:point",)


def test_document_scope_excludes_other_document_before_entity_limit() -> None:
    resolver = _resolver(
        _entity("entity:foreign", "Miễn học phần", documents=("doc_beta",)),
        _entity("entity:local", "Học phần", documents=("doc_alpha",)),
    )

    matches = resolver.resolve("Miễn học phần", limit=1, document_ids=("doc_alpha",))

    assert tuple(match.entity_id for match in matches) == ("entity:local",)


def test_document_scope_retains_concept_with_evidence_in_multiple_documents() -> None:
    resolver = _resolver(
        _entity("entity:shared", "Học phần", documents=("doc_beta", "doc_alpha")),
    )

    matches = resolver.resolve("Học phần", limit=1, document_ids=("doc_alpha",))

    assert tuple(match.entity_id for match in matches) == ("entity:shared",)


def test_document_scope_preserves_ambiguity_only_among_scoped_owners() -> None:
    resolver = _resolver(
        _entity("entity:a", "Tín chỉ", documents=("doc_alpha",)),
        _entity("entity:b", "Tín chỉ", documents=("doc_alpha", "doc_beta")),
        _entity("entity:c", "Tín chỉ", documents=("doc_beta",)),
    )

    matches = resolver.resolve("Tín chỉ là gì?", limit=2, document_ids=("doc_alpha",))

    assert tuple(match.entity_id for match in matches) == ("entity:a", "entity:b")
    assert all(match.ambiguity_entity_ids == ("entity:a", "entity:b") for match in matches)


def test_document_scope_leaves_single_owner_unambiguous() -> None:
    resolver = _resolver(
        _entity("entity:a", "Tín chỉ", documents=("doc_alpha",)),
        _entity("entity:b", "Tín chỉ", documents=("doc_beta",)),
    )

    matches = resolver.resolve("Tín chỉ là gì?", limit=1, document_ids=("doc_alpha",))

    assert tuple(match.entity_id for match in matches) == ("entity:a",)
    assert matches[0].ambiguity_entity_ids == ()
