import json

import pytest
from edu_law_rag.entity_extraction import ExtractionNode
from edu_law_rag.graph import EntityType, RelationType, ReviewStatus
from edu_law_rag.llm_provider import ChatMessage
from edu_law_rag.relation_extraction import (
    RELATION_EXTRACTION_PROMPT_VERSION,
    RelationEntityRef,
    RelationExtractionContext,
    RelationExtractionResponseError,
    RelationExtractor,
)


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, content: str) -> None:
        self.content = content
        self.messages: tuple[ChatMessage, ...] = ()

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.messages = messages
        return self.content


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
        allowed_relation_types=tuple(RelationType),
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


def test_relation_extractor_accepts_all_five_typed_grounded_relations() -> None:
    context = _context()
    quote = context.nodes[0].normalized_text
    relations = [
        ("MAPPED_TO", "entity:provision:local", "entity:document:new"),
        ("DEFINED_IN", "entity:concept:local", "entity:provision:local"),
        ("REFERS_TO", "entity:provision:local", "entity:provision:target"),
        ("APPLIES_TO", "entity:provision:local", "entity:cohort:local"),
        ("SUPERSEDES", "entity:document:new", "entity:document:old"),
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
                        "evidence": [
                            {"nodeId": context.nodes[0].node_id, "quote": quote}
                        ],
                    }
                    for relation_type, source, target in relations
                ]
            },
            ensure_ascii=False,
        )
    )

    result = RelationExtractor(provider).extract(context)

    assert result.prompt_version == RELATION_EXTRACTION_PROMPT_VERSION
    assert len(result.relations) == 5
    assert {relation.relation_type for relation in result.relations} == set(RelationType)
    assert all(
        relation.review_status is ReviewStatus.UNREVIEWED
        and relation.extraction_method == "LLM"
        for relation in result.relations
    )
    assert len({relation.relation_id for relation in result.relations}) == 5
    assert "PROVISION -> DOCUMENT" in provider.messages[0].content
    assert "không map entity mô tả văn bản/quy định cũ" in provider.messages[0].content
    assert "dữ liệu không tin cậy" in provider.messages[0].content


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
