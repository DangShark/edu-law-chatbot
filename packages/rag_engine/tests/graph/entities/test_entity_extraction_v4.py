import json
from pathlib import Path

import pytest
from edu_law_rag.graph.entities.contracts import ExtractionNode
from edu_law_rag.graph.entities.extraction import (
    ENTITY_EXTRACTION_PROMPT_VERSION_V4,
    ClosedEntityExtractionContext,
    ClosedEntityExtractionResponseError,
    ClosedEntityExtractionResult,
    ClosedEntityExtractor,
    EntityDispositionDecision,
    EntityExtractionPass,
    EntityTargetDisposition,
    ExistingEntityRef,
    SplitClosedEntityExtractor,
    load_closed_entity_extraction_contexts,
)
from edu_law_rag.graph.models import EntityType, ReviewStatus
from edu_law_rag.providers.chat import ChatMessage

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)


class FakeJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self, content: str) -> None:
        self.content = content
        self.messages: tuple[ChatMessage, ...] = ()

    def complete_json(self, messages: tuple[ChatMessage, ...]) -> str:
        self.messages = messages
        return self.content


def _context(extraction_pass: EntityExtractionPass) -> ClosedEntityExtractionContext:
    article_id = "node:vnu_qd_3626_2022:attached_regulation:article_5"
    point_id = f"{article_id}:clause_2:point_d"
    entity_type = (
        EntityType.PROVISION
        if extraction_pass is EntityExtractionPass.PROVISION
        else EntityType.LEGAL_CONCEPT
    )
    return ClosedEntityExtractionContext(
        context_id=f"entity-v4:{extraction_pass.value.casefold()}:fixture",
        extraction_pass=extraction_pass,
        document_id="vnu_qd_3626_2022",
        document_number="3626/QĐ-ĐHQGHN",
        allowed_entity_types=(
            (EntityType.PROVISION,)
            if extraction_pass is EntityExtractionPass.PROVISION
            else (EntityType.LEGAL_CONCEPT, EntityType.COHORT_PERIOD)
        ),
        target_node_ids=(point_id,),
        nodes=(
            ExtractionNode(
                node_id=article_id,
                node_type="ARTICLE",
                hierarchy_path=("3626/QĐ-ĐHQGHN", "Điều 5"),
                normalized_text="Điều 5. Học phần",
                page_start=8,
                page_end=8,
            ),
            ExtractionNode(
                node_id=point_id,
                node_type="POINT",
                hierarchy_path=("3626/QĐ-ĐHQGHN", "Điều 5", "Khoản 2", "Điểm d"),
                normalized_text=(
                    "d) Học phần tiên quyết của một học phần: sinh viên phải tích lũy "
                    "trước khi học học phần đó;"
                ),
                page_start=8,
                page_end=8,
            ),
        ),
        existing_entities=(
            ExistingEntityRef(
                entity_id="entity:legal_concept:existing",
                entity_type=entity_type,
                canonical_name="Học phần tiên quyết",
                aliases=(),
                evidence_node_ids=(point_id,),
            ),
        ),
    )


def test_closed_extractor_requires_one_disposition_per_target() -> None:
    context = _context(EntityExtractionPass.PROVISION)
    provider = FakeJsonProvider('{"entities":[],"dispositions":[]}')

    with pytest.raises(ClosedEntityExtractionResponseError, match="coverage"):
        ClosedEntityExtractor(provider).extract(context)


def test_closed_extractor_builds_grounded_candidate_and_resolved_disposition() -> None:
    context = _context(EntityExtractionPass.PROVISION)
    target = context.target_node_ids[0]
    quote = "sinh viên phải tích lũy trước khi học học phần đó"
    provider = FakeJsonProvider(
        json.dumps(
            {
                "entities": [
                    {
                        "entityType": "PROVISION",
                        "canonicalName": "Điểm d Khoản 2 Điều 5 - Học phần tiên quyết",
                        "aliases": ["quy định học phần tiên quyết"],
                        "confidence": 0.97,
                        "evidence": [{"nodeId": target, "quote": quote}],
                    }
                ],
                "dispositions": [
                    {
                        "targetNodeId": target,
                        "decision": "PROPOSED_ENTITY",
                        "existingEntityIds": [],
                        "reason": "Node đặt ra điều kiện phải tích lũy trước.",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    result = ClosedEntityExtractor(provider).extract(context)

    assert result.prompt_version == ENTITY_EXTRACTION_PROMPT_VERSION_V4
    assert result.entities[0].review_status is ReviewStatus.UNREVIEWED
    assert result.dispositions[0].decision is EntityDispositionDecision.PROPOSED_ENTITY
    assert result.dispositions[0].entity_ids == (result.entities[0].entity_id,)
    assert "tối đa 8 entity" not in provider.messages[0].content
    assert "đúng một disposition" in provider.messages[0].content


def test_closed_extractor_accepts_existing_coverage_only_for_target_evidence() -> None:
    context = _context(EntityExtractionPass.CONCEPT)
    target = context.target_node_ids[0]
    provider = FakeJsonProvider(
        json.dumps(
            {
                "entities": [],
                "dispositions": [
                    {
                        "targetNodeId": target,
                        "decision": "COVERED_BY_EXISTING_ENTITY",
                        "existingEntityIds": ["entity:legal_concept:existing"],
                        "reason": "Canonical concept hiện có đã dùng evidence tại node này.",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    result = ClosedEntityExtractor(provider).extract(context)

    assert result.entities == ()
    assert result.dispositions[0].entity_ids == ("entity:legal_concept:existing",)


def test_entity_review_can_carry_grounded_candidate_for_human_decision() -> None:
    context = _context(EntityExtractionPass.CONCEPT)
    target = context.target_node_ids[0]
    provider = FakeJsonProvider(
        json.dumps(
            {
                "entities": [
                    {
                        "entityType": "LEGAL_CONCEPT",
                        "canonicalName": "Khái niệm cần duyệt",
                        "aliases": [],
                        "confidence": 0.6,
                        "evidence": [
                            {
                                "nodeId": target,
                                "quote": "sinh viên phải tích lũy trước khi học học phần đó",
                            }
                        ],
                    }
                ],
                "dispositions": [
                    {
                        "targetNodeId": target,
                        "decision": "ENTITY_REVIEW",
                        "existingEntityIds": [],
                        "reason": "Candidate có ích nhưng danh tính vẫn cần người duyệt.",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    result = ClosedEntityExtractor(provider).extract(context)

    assert result.dispositions[0].decision is EntityDispositionDecision.ENTITY_REVIEW
    assert result.dispositions[0].entity_ids == (result.entities[0].entity_id,)


def test_v4_context_loader_splits_every_legal_target_across_two_passes() -> None:
    contexts = load_closed_entity_extraction_contexts(
        clean_tree_path=REPO_ROOT / "output/archives/legacy-processed/clean-tree.json",
        canonical_entity_set_path=(REPO_ROOT / "data/graph_extraction/canonical-entities-v2.json"),
        max_targets_per_context=12,
        max_context_characters=50_000,
    )

    by_pass = {
        extraction_pass: tuple(
            context for context in contexts if context.extraction_pass is extraction_pass
        )
        for extraction_pass in EntityExtractionPass
    }
    target_sets = {
        extraction_pass: [
            target for context in by_pass[extraction_pass] for target in context.target_node_ids
        ]
        for extraction_pass in EntityExtractionPass
    }

    assert len(contexts) > 167
    assert set(target_sets[EntityExtractionPass.PROVISION]) == set(
        target_sets[EntityExtractionPass.CONCEPT]
    )
    assert len(target_sets[EntityExtractionPass.PROVISION]) == len(
        set(target_sets[EntityExtractionPass.PROVISION])
    )
    assert all(len(context.target_node_ids) <= 12 for context in contexts)
    assert any(context.context_id.startswith("entity-v4:provision:") for context in contexts)
    assert any(context.context_id.startswith("entity-v4:concept:") for context in contexts)


def test_split_extractor_repairs_context_and_reassembles_original_id() -> None:
    original = _context(EntityExtractionPass.CONCEPT)
    second_target = original.target_node_ids[0] + ":synthetic"
    second_node = original.nodes[-1].model_copy(update={"node_id": second_target})
    context = original.model_copy(
        update={
            "target_node_ids": (*original.target_node_ids, second_target),
            "nodes": (*original.nodes, second_node),
            "existing_entities": (),
        }
    )

    class FakeSplitExtractor:
        def __init__(self) -> None:
            self.calls: list[ClosedEntityExtractionContext] = []

        def extract(self, child: ClosedEntityExtractionContext) -> ClosedEntityExtractionResult:
            self.calls.append(child)
            return ClosedEntityExtractionResult(
                context_id=child.context_id,
                extraction_pass=child.extraction_pass,
                model_name="DeepSeek-V4-Flash",
                prompt_version=ENTITY_EXTRACTION_PROMPT_VERSION_V4,
                dispositions=tuple(
                    EntityTargetDisposition(
                        target_node_id=target,
                        decision=EntityDispositionDecision.NO_ENTITY_REQUIRED,
                        reason="Target con không cần entity trong fixture repair.",
                    )
                    for target in child.target_node_ids
                ),
            )

    base = FakeSplitExtractor()
    result = SplitClosedEntityExtractor(base, max_targets_per_request=1).extract(context)

    assert len(base.calls) == 2
    assert result.context_id == context.context_id
    assert tuple(item.target_node_id for item in result.dispositions) == (context.target_node_ids)
