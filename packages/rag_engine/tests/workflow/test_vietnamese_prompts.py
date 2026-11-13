import asyncio

from edu_law_eval.legacy_workflow.engine import AdaptiveWorkflow
from edu_law_rag.providers.workflow import FakeJsonChatProvider, smoke_workflow_provider
from edu_law_rag.workflow import clarification, grounded, routing, verification


def test_all_llm_query_time_system_prompts_use_vietnamese_instructions() -> None:
    prompts = (
        clarification._SYSTEM,
        routing._SYSTEM,
        grounded._SYSTEM,
        verification._SYSTEM,
    )
    forbidden_english_directives = (
        "Return only",
        "Treat the",
        "Do not",
        "Never invent",
        "Answer this",
        "Check a draft",
        "Use the",
        "If evidence",
    )

    assert all("Chỉ trả về" in prompt for prompt in prompts)
    assert all(
        directive not in prompt
        for prompt in prompts
        for directive in forbidden_english_directives
    )


def test_repair_feedback_is_vietnamese() -> None:
    feedback = AdaptiveWorkflow._repair_feedback(
        ("UNSUPPORTED_CLAIM_2", "GRANULARITY", "CALCULATION_INVALID_RESULT")
    )

    assert "Nhận định 2" in feedback
    assert "Dẫn điều khoản" in feedback
    assert "Phép tính" in feedback
    assert "For claim" not in feedback
    assert "Cite the" not in feedback


def test_provider_smoke_prompt_is_vietnamese() -> None:
    provider = FakeJsonChatProvider(model="fake", responses=('{"ok":true}',))

    assert asyncio.run(smoke_workflow_provider(provider)) is True
    assert "Chỉ trả về JSON" in provider.calls[0][0].content
    assert "Trả về" in provider.calls[0][1].content


def test_calculation_repair_names_the_label_and_the_sources_of_its_inputs() -> None:
    missing = AdaptiveWorkflow._repair_feedback(("CALCULATION_MISSING",))
    unsourced = AdaptiveWorkflow._repair_feedback(("CALCULATION_UNSOURCED_INPUT_4",))

    assert "bắt đầu đúng bằng 'Phép tính:" in missing  # T164-R bench-284
    assert "tự trích dẫn mọi evidence chứa số đầu vào" in unsourced  # T164-R bench-299
