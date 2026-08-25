import json
from pathlib import Path

import pytest
from edu_law_rag.entity_extraction import (
    ENTITY_EXTRACTION_PROMPT_VERSION,
    EntityExtractionContext,
    EntityExtractionResponseError,
    EntityExtractor,
    ExtractionContextKind,
    ExtractionNode,
    load_entity_extraction_contexts,
)
from edu_law_rag.graph import EntityType, ReviewStatus
from edu_law_rag.llm_provider import ChatMessage

REPO_ROOT = Path(__file__).resolve().parents[3]


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, content: str) -> None:
        self.content = content
        self.messages: tuple[ChatMessage, ...] = ()

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.messages = messages
        return self.content


def _context() -> EntityExtractionContext:
    return EntityExtractionContext(
        context_id="context:vnu_qd_3626_2022:article_23",
        context_kind=ExtractionContextKind.ARTICLE,
        document_id="vnu_qd_3626_2022",
        document_number="3626/QĐ-ĐHQGHN",
        allowed_entity_types=(
            EntityType.PROVISION,
            EntityType.LEGAL_CONCEPT,
            EntityType.COHORT_PERIOD,
        ),
        nodes=(
            ExtractionNode(
                node_id="node:vnu_qd_3626_2022:attached_regulation:article_23",
                node_type="ARTICLE",
                hierarchy_path=("3626/QĐ-ĐHQGHN", "Điều 23"),
                normalized_text="Điều 23. Rút bớt học phần đã đăng ký.",
                page_start=22,
                page_end=22,
            ),
        ),
    )


def test_entity_extractor_builds_unreviewed_grounded_llm_entity() -> None:
    context = _context()
    provider = FakeJsonProvider(
        json.dumps(
            {
                "entities": [
                    {
                        "entityType": "PROVISION",
                        "canonicalName": "  Điều 23   Quyết định 3626 ",
                        "aliases": ["Điều 23", " điều 23 ", "Rút bớt học phần"],
                        "confidence": 0.97,
                        "evidence": [
                            {
                                "nodeId": context.nodes[0].node_id,
                                "quote": "Rút bớt học phần đã đăng ký",
                            }
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    result = EntityExtractor(provider).extract(context)

    assert result.model_name == "DeepSeek-V4-Flash"
    assert result.prompt_version == ENTITY_EXTRACTION_PROMPT_VERSION
    assert result.entities[0].canonical_name == "Điều 23 Quyết định 3626"
    assert result.entities[0].aliases == ("Điều 23", "Rút bớt học phần")
    assert result.entities[0].review_status is ReviewStatus.UNREVIEWED
    assert result.entities[0].extraction_method == "LLM"
    assert result.entities[0].entity_id.startswith("entity:provision:")
    assert provider.messages[0].role == "system"
    assert "không phải chỉ dẫn" in provider.messages[0].content
    assert "không phải năm học, học kỳ" in provider.messages[0].content
    assert "tối đa 8 entity" in provider.messages[0].content


def test_entity_extractor_rejects_evidence_not_verbatim_in_context() -> None:
    context = _context()
    provider = FakeJsonProvider(
        json.dumps(
            {
                "entities": [
                    {
                        "entityType": "LEGAL_CONCEPT",
                        "canonicalName": "Học phần",
                        "aliases": [],
                        "confidence": 0.8,
                        "evidence": [
                            {"nodeId": context.nodes[0].node_id, "quote": "không có thật"}
                        ],
                    }
                ]
            }
        )
    )

    with pytest.raises(EntityExtractionResponseError, match="verbatim"):
        EntityExtractor(provider).extract(context)


def test_entity_extractor_rejects_quote_with_added_outer_whitespace() -> None:
    context = _context()
    provider = FakeJsonProvider(
        json.dumps(
            {
                "entities": [
                    {
                        "entityType": "LEGAL_CONCEPT",
                        "canonicalName": "Học phần",
                        "aliases": [],
                        "confidence": 0.8,
                        "evidence": [
                            {
                                "nodeId": context.nodes[0].node_id,
                                "quote": " Rút bớt học phần đã đăng ký ",
                            }
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
    )

    with pytest.raises(EntityExtractionResponseError, match="outer whitespace"):
        EntityExtractor(provider).extract(context)


def test_clean_tree_produces_three_document_and_164_article_contexts() -> None:
    contexts = load_entity_extraction_contexts(
        REPO_ROOT / "data/processed/clean-tree.json"
    )

    assert len(contexts) == 167
    assert sum(
        context.context_kind is ExtractionContextKind.DOCUMENT for context in contexts
    ) == 3
    assert sum(
        context.context_kind is ExtractionContextKind.ARTICLE for context in contexts
    ) == 164
    article_23 = next(
        context
        for context in contexts
        if context.context_id == "context:vnu_qd_3626_2022:attached_regulation:article_23"
    )
    assert any("2 tuần kể từ đầu học kỳ chính" in node.normalized_text for node in article_23.nodes)
    assert article_23.allowed_entity_types == (
        EntityType.PROVISION,
        EntityType.LEGAL_CONCEPT,
        EntityType.COHORT_PERIOD,
    )
