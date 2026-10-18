import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator


class FakeSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id == "child-2014":
            return CitationMetadata(
                node_id="child-2014",
                document_id="doc-2014",
                document_number="5115/2014",
                document_title="Quy chế đào tạo",
                hierarchy_path=("Điều 5", "Khoản 1"),
                excerpt="Quy định cũ.",
                canonical_path="data/main_data/canonical/5115.pdf",
                canonical_page_start=7,
                canonical_page_end=7,
            )
        if node_id != "child":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id="child",
            document_id="doc-2022",
            document_number="3626/2022",
            document_title="Quy chế đào tạo",
            hierarchy_path=("Điều 5", "Khoản 2"),
            excerpt="Điều kiện được quy định tại đây.",
            canonical_path="data/main_data/canonical/3626.pdf",
            canonical_page_start=5,
            canonical_page_end=5,
        )


def evidence() -> Evidence:
    return Evidence(
        node_id="article",
        covered_node_ids=("article", "child"),
        document_id="doc-2022",
        text="Điều 5. Điều kiện được quy định tại đây.",
        hierarchy_path=("Điều 5",),
        page_start=5,
        page_end=5,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.9,
    )


def test_guided_references_bind_node_to_its_actual_evidence_label():
    captured = []

    class CaptureProvider(FakeJsonChatProvider):
        async def complete_json(self, messages):
            captured.append(current_output_schema())
            return await super().complete_json(messages)

    provider = CaptureProvider(model="fake", responses=(
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Quy định cũ.","references":[{"evidenceId":"E2",'
        '"nodeId":"child-2014"}]}],"missingInformation":null}]}',
    ))
    old = evidence().model_copy(update={
        "node_id": "article-old", "document_id": "doc-2014",
        "covered_node_ids": ("article-old", "child-2014"),
        "text": "Quy định cũ.", "page_start": 7, "page_end": 7,
    })
    draft = asyncio.run(GroundedGenerator(provider, FakeSources()).generate(
        "So sánh quy định", QuestionContext(), (evidence(), old),
    ))
    assert draft.citations[0].evidence_id == "E2"
    alternatives = captured[0]["$defs"]["ClaimReference"]["anyOf"]
    assert list(alternatives[0]["properties"]) == ["nodeId", "evidenceId"]
    # A globally valid node cannot be attached to the wrong evidence label.
    assert alternatives[0]["properties"] == {
        "evidenceId": {"type": "string", "const": "E1"},
        "nodeId": {"type": "string", "enum": ["article", "child"]},
    }
    assert alternatives[1]["properties"] == {
        "evidenceId": {"type": "string", "const": "E2"},
        "nodeId": {"type": "string", "enum": ["article-old", "child-2014"]},
    }
    assert all(a["required"] == ["evidenceId", "nodeId"] for a in alternatives)
    assert all(a["additionalProperties"] is False for a in alternatives)


def test_grounded_generator_resolves_child_citation_from_covered_node() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Điều kiện được quy định tại Điều 5.",'
            '"references":[{"evidenceId":"E1","nodeId":"child"}]}]}]}',
        ),
    )
    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "Điều kiện là gì?", QuestionContext(), (evidence(),)
        )
    )
    assert draft.answer == "Điều kiện được quy định tại Điều 5."
    assert draft.citations[0].node_id == "child"
    assert draft.citations[0].canonical_page == 5
    assert draft.citations[0].hierarchy_path == ("Điều 5", "Khoản 2")
    prompt = json.loads(provider.calls[0][1].content)
    assert prompt["evidence"][0]["citableSources"] == [
        {
            "nodeId": "child",
            "hierarchyPath": ["Điều 5", "Khoản 2"],
            "excerpt": "Điều kiện được quy định tại đây.",
        }
    ]
    assert (
        prompt["evidence"][0]["citableSources"][0]["excerpt"]
        == FakeSources().resolve("child").excerpt
    )


@pytest.mark.parametrize('excerpt', [
    'Điều kiện được quy định tại đây.', 'Khoản khác: được đề nghị, không tự động duyệt.',
])
def test_generator_receives_original_excerpt_without_pointer_inference(excerpt):
    class Sources(FakeSources):
        def resolve(self, node_id):
            return super().resolve(node_id).model_copy(update={'excerpt': excerpt})

    provider = FakeJsonChatProvider(model='fake', responses=(
        '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
        '{"text":"Điều kiện có nguồn.","references":[{"nodeId":"child",'
        '"evidenceId":"E1"}]}],"missingInformation":null}]}',
    ))
    shown = evidence().model_copy(update={'text': 'Điều 5. ' + excerpt})
    asyncio.run(GroundedGenerator(provider, Sources()).generate(
        'Điều kiện?', QuestionContext(), (shown,),
    ))
    payload = json.loads(provider.calls[0][1].content)['evidence'][0]
    assert payload['text'] == shown.text
    assert payload['citableSources'][0]['excerpt'] == excerpt
    assert 'excerptSpan' not in payload['citableSources'][0]


def test_grounded_generator_retries_invalid_structured_output_once() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            "not-json",
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Điều kiện được quy định tại Điều 5.",'
            '"references":[{"evidenceId":"E1","nodeId":"child"}]}]}]}',
        ),
    )

    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "Điều kiện là gì?", QuestionContext(), (evidence(),)
        )
    )

    assert draft.citations[0].node_id == "child"
    assert len(provider.calls) == 2
    assert provider.calls[0] != provider.calls[1]
    assert "JSON" in provider.calls[1][0].content and "sections" in provider.calls[1][0].content
    assert provider.calls[0][1].content == provider.calls[1][1].content


def test_grounded_generator_accepts_api_sized_context_above_old_local_limit() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Điều kiện được quy định tại Điều 5.",'
            '"references":[{"evidenceId":"E1","nodeId":"child"}]}]}]}',
        ),
    )
    large_evidence = evidence().model_copy(update={
        "text": "Quy định. " * 15_000 + evidence().text,
    })

    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "Điều kiện là gì?", QuestionContext(), (large_evidence,)
        )
    )

    assert draft.answer == "Điều kiện được quy định tại Điều 5."
    assert len(provider.calls) == 1


def test_grounded_generator_accepts_context_above_previous_400k_guard() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Điều kiện được quy định tại Điều 5.",'
            '"references":[{"evidenceId":"E1","nodeId":"child"}]}]}]}',
        ),
    )
    large_evidence = evidence().model_copy(update={
        "text": "x" * 450_000 + evidence().text,
    })

    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "Điều kiện là gì?", QuestionContext(), (large_evidence,)
        )
    )

    assert draft.answer == "Điều kiện được quy định tại Điều 5."
    assert len(provider.calls) == 1


def test_grounded_generator_rejects_pathological_context_before_network() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=())
    oversized = evidence().model_copy(update={"text": "x" * 2_010_000})

    with pytest.raises(ValueError, match="context exceeds limit"):
        asyncio.run(
            GroundedGenerator(provider, FakeSources()).generate(
                "Điều kiện là gì?", QuestionContext(), (oversized,)
            )
        )

    assert provider.calls == ()


def test_grounded_prompt_explains_exact_percentage_threshold_calculation() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Phép tính: 120 * 5 / 100 = 6 tín chỉ.",'
            '"references":[{"evidenceId":"E1","nodeId":"child"}]}]}]}',
        ),
    )
    asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "7 tín chỉ học lại trên 120 tín chỉ có vượt 5% không?",
            QuestionContext(),
            (evidence(),),
        )
    )
    assert "ngưỡng tín chỉ chính xác" in provider.calls[0][0].content
    assert "Không đặt dấu % hoặc phép so sánh trong biểu thức" in provider.calls[0][0].content
    assert "120 * 5 / 100" not in provider.calls[0][0].content
    assert "tổng * tỷ lệ / 100" in provider.calls[0][0].content


def test_grounded_prompt_requires_per_document_support_and_consistency() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Mỗi văn bản có quy định riêng.",'
            '"references":[{"evidenceId":"E1","nodeId":"child"}]}]}]}',
        ),
    )

    asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "So sánh các quy chế?", QuestionContext(), (evidence(),)
        )
    )

    system_prompt = provider.calls[0][0].content
    assert "bảng sự kiện nội bộ theo từng văn bản" in system_prompt
    assert "cùng văn bản rồi mới kết luận" in system_prompt
    assert "từng văn bản được gộp" in system_prompt
    assert "Không được suy ra sự vắng mặt" in system_prompt
    assert "không tự mâu thuẫn" in system_prompt
    assert "câu hỏi liệt kê toàn bộ" in system_prompt
    assert "thỏa đúng tiêu chí được hỏi" in system_prompt


def test_grounded_generator_rejects_uncovered_child_citation() -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Một kết luận",'
            '"references":[{"evidenceId":"E1","nodeId":"other"}]}]}]}',
        ),
    )
    with pytest.raises(ProviderResponseError, match="uncovered node"):
        asyncio.run(
            GroundedGenerator(provider, FakeSources()).generate(
                "Điều kiện là gì?", QuestionContext(), (evidence(),)
            )
        )


def test_grounded_comparison_keeps_each_claim_on_its_own_document_and_page() -> None:
    earlier = Evidence(
        node_id="article-2014",
        covered_node_ids=("child-2014",),
        document_id="doc-2014",
        text="Quy định cũ.",
        hierarchy_path=("Điều 5",),
        page_start=7,
        page_end=7,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=0.8,
    )
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":['
            '{"text":"Năm 2022 áp dụng X.","references":[{"evidenceId":"E1","nodeId":"child"}]},'
            '{"text":"Năm 2014 áp dụng Y.",'
            '"references":[{"evidenceId":"E2","nodeId":"child-2014"}]}'
            ']}]}',
        ),
    )
    draft = asyncio.run(
        GroundedGenerator(provider, FakeSources()).generate(
            "So sánh hai quy chế?", QuestionContext(), (evidence(), earlier)
        )
    )
    assert draft.answer == "Năm 2022 áp dụng X.\nNăm 2014 áp dụng Y."
    assert [(item.document_id, item.canonical_page) for item in draft.citations] == [
        ("doc-2022", 5),
        ("doc-2014", 7),
    ]
