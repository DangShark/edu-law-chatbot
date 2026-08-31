import json

import pytest
from edu_law_rag.graph.entities.contracts import ExtractionNode
from edu_law_rag.graph.models import (
    V2_RELATION_TYPES,
    EntityGraph,
    EntityType,
    GraphEntity,
    ReviewStatus,
    SupportingEvidence,
)
from edu_law_rag.graph.relations.extraction import (
    RELATION_EXTRACTION_PROMPT_VERSION_V2,
    RELATION_EXTRACTION_PROMPT_VERSION_V3,
    RelationDispositionDecision,
    RelationEntityRef,
    RelationExtractionContext,
    RelationExtractionResponseError,
    RelationExtractor,
    build_relation_repair_contexts,
)
from edu_law_rag.providers.chat import ChatMessage


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, content: str) -> None:
        self.content = content
        self.messages: tuple[ChatMessage, ...] = ()

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.messages = messages
        return self.content


class SequenceJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, contents: tuple[str, ...]) -> None:
        self.contents = list(contents)
        self.messages: tuple[ChatMessage, ...] = ()

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.messages = messages
        return self.contents.pop(0)


def _context() -> RelationExtractionContext:
    entities = (
        RelationEntityRef(
            entity_id="entity:document:new",
            entity_type=EntityType.DOCUMENT,
            canonical_name="Quyết định 3626/2022",
        ),
        RelationEntityRef(
            entity_id="entity:document:old",
            entity_type=EntityType.DOCUMENT,
            canonical_name="Quyết định 5115/2014",
        ),
        RelationEntityRef(
            entity_id="entity:provision:local",
            entity_type=EntityType.PROVISION,
            canonical_name="Điều 51 Quyết định 3626/2022",
        ),
        RelationEntityRef(
            entity_id="entity:provision:target",
            entity_type=EntityType.PROVISION,
            canonical_name="Điều 47 Quyết định 5115/2014",
        ),
        RelationEntityRef(
            entity_id="entity:concept:local",
            entity_type=EntityType.LEGAL_CONCEPT,
            canonical_name="học cải thiện điểm",
        ),
        RelationEntityRef(
            entity_id="entity:cohort:local",
            entity_type=EntityType.COHORT_PERIOD,
            canonical_name="khóa tuyển sinh từ năm 2022",
        ),
    )
    sorted_entities = tuple(sorted(entities, key=lambda entity: entity.entity_id))
    return RelationExtractionContext(
        context_id="relation-context:vnu_qd_3626_2022:chapter_9",
        document_id="vnu_qd_3626_2022",
        document_number="3626/QĐ-ĐHQGHN",
        document_entity_id="entity:document:new",
        allowed_relation_types=V2_RELATION_TYPES,
        local_entity_ids=tuple(
            sorted(
                (
                    "entity:concept:local",
                    "entity:cohort:local",
                    "entity:provision:local",
                )
            )
        ),
        entities=sorted_entities,
        nodes=(
            ExtractionNode(
                node_id="node:vnu_qd_3626_2022:attached_regulation:article_51",
                node_type="ARTICLE",
                hierarchy_path=("3626/QĐ-ĐHQGHN", "Chương IX", "Điều 51"),
                normalized_text=(
                    "Điều 51 áp dụng cho khóa tuyển sinh từ năm 2022; khái niệm học "
                    "cải thiện điểm được quy định tại Điều này, tham chiếu Điều 47 và "
                    "Quyết định này thay thế Quyết định 5115."
                ),
                page_start=48,
                page_end=48,
            ),
        ),
    )


def test_relation_extractor_accepts_all_six_typed_grounded_relations() -> None:
    context = _context()
    quote = context.nodes[0].normalized_text
    relations = [
        ("MAPPED_TO", "entity:provision:local", "entity:document:new"),
        ("DEFINED_IN", "entity:concept:local", "entity:provision:local"),
        ("REFERS_TO", "entity:provision:local", "entity:provision:target"),
        ("APPLIES_TO", "entity:provision:local", "entity:cohort:local"),
        ("SUPERSEDES", "entity:document:new", "entity:document:old"),
        ("REGULATES", "entity:provision:local", "entity:concept:local"),
    ]
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": relation_type,
                        "sourceEntityId": source,
                        "targetEntityId": target,
                        "confidence": 0.95,
                        "evidence": [{"nodeId": context.nodes[0].node_id, "quote": quote}],
                    }
                    for relation_type, source, target in relations
                ]
            },
            ensure_ascii=False,
        )
    )

    result = RelationExtractor(provider).extract(context)

    assert result.prompt_version == RELATION_EXTRACTION_PROMPT_VERSION_V2
    assert len(result.relations) == 6
    assert {relation.relation_type for relation in result.relations} == set(V2_RELATION_TYPES)
    assert all(
        relation.review_status is ReviewStatus.UNREVIEWED and relation.extraction_method == "LLM"
        for relation in result.relations
    )
    assert len({relation.relation_id for relation in result.relations}) == 6
    assert "PROVISION -> DOCUMENT" in provider.messages[0].content
    assert "không dùng redirect ID đã bị loại" in provider.messages[0].content
    assert "không tin cậy" in provider.messages[0].content


def test_relation_extractor_rejects_endpoint_types_outside_policy() -> None:
    context = _context()
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "DEFINED_IN",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:concept:local",
                        "confidence": 0.9,
                        "evidence": [
                            {
                                "nodeId": context.nodes[0].node_id,
                                "quote": "học cải thiện điểm",
                            }
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    with pytest.raises(RelationExtractionResponseError, match="endpoint policy"):
        RelationExtractor(provider).extract(context)


def test_relation_extractor_rejects_non_verbatim_evidence() -> None:
    context = _context()
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "MAPPED_TO",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:document:new",
                        "confidence": 0.9,
                        "evidence": [
                            {"nodeId": context.nodes[0].node_id, "quote": "không có thật"}
                        ],
                    }
                ]
            }
        )
    )

    with pytest.raises(RelationExtractionResponseError, match="verbatim"):
        RelationExtractor(provider).extract(context)


def test_relation_extractor_accepts_long_but_exact_legal_evidence() -> None:
    context = _context()
    quote = ("Quy định áp dụng chính xác. " * 30).strip()
    long_node = context.nodes[0].model_copy(update={"normalized_text": quote})
    context = context.model_copy(update={"nodes": (long_node,)})
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "MAPPED_TO",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:document:new",
                        "confidence": 0.9,
                        "evidence": [{"nodeId": long_node.node_id, "quote": quote}],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    result = RelationExtractor(provider).extract(context)

    assert result.relations[0].evidence[0].quote == quote


def test_relation_extractor_restores_unique_source_whitespace_verbatim() -> None:
    context = _context()
    source_quote = "Học phần được tổ chức giảng dạy trọn\n\nvẹn trong một học kỳ."
    proposed_quote = "Học phần được tổ chức giảng dạy trọn vẹn trong một học kỳ."
    context = context.model_copy(
        update={"nodes": (context.nodes[0].model_copy(update={"normalized_text": source_quote}),)}
    )
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "MAPPED_TO",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:document:new",
                        "confidence": 0.9,
                        "evidence": [
                            {
                                "nodeId": context.nodes[0].node_id,
                                "quote": proposed_quote,
                            }
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    result = RelationExtractor(provider).extract(context)

    assert result.relations[0].evidence[0].quote == source_quote


def test_relation_extractor_v2_accepts_grounded_regulates_relation() -> None:
    context = _context().model_copy(update={"allowed_relation_types": V2_RELATION_TYPES})
    quote = (
        "Sinh viên chỉ được đăng ký học cải thiện điểm khi học phần đã đạt "
        "và phải tuân thủ giới hạn đăng ký của học kỳ."
    )
    context = context.model_copy(
        update={"nodes": (context.nodes[0].model_copy(update={"normalized_text": quote}),)}
    )
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "REGULATES",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:concept:local",
                        "confidence": 0.97,
                        "evidence": [{"nodeId": context.nodes[0].node_id, "quote": quote}],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    result = RelationExtractor(
        provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V2
    ).extract(context)

    assert result.prompt_version == RELATION_EXTRACTION_PROMPT_VERSION_V2
    assert result.relations[0].relation_type.value == "REGULATES"
    assert "normative effect trực tiếp" in provider.messages[0].content


def test_relation_extractor_v2_rejects_short_regulates_evidence() -> None:
    context = _context().model_copy(update={"allowed_relation_types": V2_RELATION_TYPES})
    context = context.model_copy(
        update={"nodes": (context.nodes[0].model_copy(update={"normalized_text": "được học lại"}),)}
    )
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "REGULATES",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:concept:local",
                        "confidence": 0.9,
                        "evidence": [
                            {
                                "nodeId": context.nodes[0].node_id,
                                "quote": "được học lại",
                            }
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    with pytest.raises(RelationExtractionResponseError, match="too short"):
        RelationExtractor(provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V2).extract(
            context
        )


def test_relation_repair_v3_requires_exact_audit_entity_dispositions() -> None:
    context = _context().model_copy(
        update={
            "allowed_relation_types": V2_RELATION_TYPES,
            "audit_entity_ids": ("entity:concept:local",),
        }
    )
    provider = FakeJsonProvider(json.dumps({"relations": [], "dispositions": []}))

    with pytest.raises(RelationExtractionResponseError, match="coverage"):
        RelationExtractor(provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3).extract(
            context
        )


def test_relation_repair_v3_accepts_relation_and_complete_disposition() -> None:
    context = _context().model_copy(
        update={
            "allowed_relation_types": V2_RELATION_TYPES,
            "audit_entity_ids": ("entity:concept:local",),
        }
    )
    quote = context.nodes[0].normalized_text
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "DEFINED_IN",
                        "sourceEntityId": "entity:concept:local",
                        "targetEntityId": "entity:provision:local",
                        "confidence": 0.95,
                        "evidence": [{"nodeId": context.nodes[0].node_id, "quote": quote}],
                    }
                ],
                "dispositions": [
                    {
                        "entityId": "entity:concept:local",
                        "decision": "PROPOSED_RELATION",
                        "reason": "Evidence trực tiếp giải thích khái niệm.",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    result = RelationExtractor(
        provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3
    ).extract(context)

    assert result.dispositions[0].entity_id == "entity:concept:local"
    assert result.dispositions[0].decision is RelationDispositionDecision.PROPOSED_RELATION
    assert "dispositions" in provider.messages[0].content
    assert '"evidence":[{' in provider.messages[0].content


def test_relation_repair_v3_rejects_provision_without_mapped_to() -> None:
    context = _context().model_copy(
        update={
            "allowed_relation_types": V2_RELATION_TYPES,
            "audit_entity_ids": ("entity:provision:local",),
        }
    )
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [],
                "dispositions": [
                    {
                        "entityId": "entity:provision:local",
                        "decision": "NO_VALID_RELATION",
                        "reason": "Không tìm thấy quan hệ.",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    with pytest.raises(RelationExtractionResponseError, match="MAPPED_TO"):
        RelationExtractor(provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3).extract(
            context
        )


def test_relation_repair_v3_rejects_relation_outside_audit_entities() -> None:
    context = _context().model_copy(
        update={
            "allowed_relation_types": V2_RELATION_TYPES,
            "audit_entity_ids": ("entity:concept:local",),
        }
    )
    provider = FakeJsonProvider(
        json.dumps(
            {
                "relations": [
                    {
                        "relationType": "MAPPED_TO",
                        "sourceEntityId": "entity:provision:local",
                        "targetEntityId": "entity:document:new",
                        "confidence": 0.95,
                        "evidence": [
                            {
                                "nodeId": context.nodes[0].node_id,
                                "quote": context.nodes[0].normalized_text,
                            }
                        ],
                    }
                ],
                "dispositions": [
                    {
                        "entityId": "entity:concept:local",
                        "decision": "NO_VALID_RELATION",
                        "reason": "Concept chỉ được nhắc đến, không có tác động trực tiếp.",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    with pytest.raises(RelationExtractionResponseError, match="outside audit"):
        RelationExtractor(provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3).extract(
            context
        )


def test_relation_repair_v3_retry_explains_missing_local_provision_endpoint() -> None:
    context = _context().model_copy(
        update={
            "allowed_relation_types": V2_RELATION_TYPES,
            "local_entity_ids": ("entity:concept:local",),
            "audit_entity_ids": ("entity:concept:local",),
        }
    )
    provider = SequenceJsonProvider(
        (
            json.dumps(
                {
                    "relations": [
                        {
                            "relationType": "DEFINED_IN",
                            "sourceEntityId": "entity:concept:local",
                            "targetEntityId": "entity:provision:not-in-catalog",
                            "confidence": 0.9,
                            "evidence": [
                                {
                                    "nodeId": context.nodes[0].node_id,
                                    "quote": context.nodes[0].normalized_text,
                                }
                            ],
                        }
                    ],
                    "dispositions": [
                        {
                            "entityId": "entity:concept:local",
                            "decision": "PROPOSED_RELATION",
                            "reason": "Khái niệm có định nghĩa trực tiếp trong node.",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            json.dumps(
                {
                    "relations": [],
                    "dispositions": [
                        {
                            "entityId": "entity:concept:local",
                            "decision": "ENTITY_REVIEW",
                            "reason": "Context chưa có PROVISION cục bộ hợp lệ để làm endpoint.",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
        )
    )

    result = RelationExtractor(
        provider, prompt_version=RELATION_EXTRACTION_PROMPT_VERSION_V3
    ).extract(context)

    assert result.dispositions[0].decision is RelationDispositionDecision.ENTITY_REVIEW
    assert "không có PROVISION cục bộ" in provider.messages[-1].content


def test_build_relation_repair_contexts_targets_missing_ownership_and_isolate() -> None:
    context = _context().model_copy(update={"allowed_relation_types": V2_RELATION_TYPES})
    node_id = context.nodes[0].node_id

    def entity(entity_id: str, entity_type: EntityType, name: str) -> GraphEntity:
        return GraphEntity(
            entity_id=entity_id,
            entity_type=entity_type,
            canonical_name=name,
            evidence=(SupportingEvidence(node_id=node_id, quote="Điều 51"),),
            confidence=1,
            review_status=ReviewStatus.APPROVED,
            model_name="fixture-model",
            prompt_version="fixture-v1",
        )

    graph = EntityGraph(
        clean_tree_sha256="a" * 64,
        entities=(
            entity("entity:document:new", EntityType.DOCUMENT, "Quyết định 3626"),
            entity("entity:provision:local", EntityType.PROVISION, "Điều 51"),
            entity("entity:concept:local", EntityType.LEGAL_CONCEPT, "Học cải thiện"),
        ),
        relations=(),
    )

    repair_contexts = build_relation_repair_contexts(graph=graph, source_contexts=(context,))

    assert len(repair_contexts) == 2
    by_target = {repair.audit_entity_ids[0]: repair for repair in repair_contexts}
    provision_repair = by_target["entity:provision:local"]
    concept_repair = by_target["entity:concept:local"]
    assert provision_repair.local_entity_ids == ("entity:provision:local",)
    assert concept_repair.local_entity_ids == (
        "entity:concept:local",
        "entity:provision:local",
    )
    assert provision_repair.context_id != context.context_id
    assert concept_repair.nodes == context.nodes
