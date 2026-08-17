from pathlib import Path

import httpx
import pytest
from edu_law_data.vlm import (
    SYSTEM_PROMPT,
    QwenVlmClient,
    QwenVlmSettings,
    VlmConfigurationError,
    VlmRequestError,
    clean_vlm_markdown,
)
from PIL import Image


def test_qwen_vlm_requires_key_region_specific_base_url_and_model() -> None:
    with pytest.raises(VlmConfigurationError, match="DASHSCOPE_API_KEY"):
        QwenVlmSettings.from_mapping({})

    with pytest.raises(VlmConfigurationError, match="QWEN_VL_BASE_URL"):
        QwenVlmSettings.from_mapping({"DASHSCOPE_API_KEY": "secret"})

    settings = QwenVlmSettings.from_mapping(
        {
            "DASHSCOPE_API_KEY": "secret",
            "QWEN_VL_BASE_URL": "https://example.com/compatible-mode/v1",
            "QWEN_VL_MODEL": "qwen-vl-max",
        }
    )
    assert settings.model == "qwen-vl-max"


def test_qwen_vlm_accepts_legacy_environment_names_during_migration() -> None:
    settings = QwenVlmSettings.from_mapping(
        {
            "QWEN_API_KEY": "legacy-secret",
            "QWEN_API_BASE": "https://example.com/compatible-mode/v1",
            "QWEN_VL_MODEL": "qwen-vl-max",
        }
    )

    assert settings.api_key.get_secret_value() == "legacy-secret"
    assert str(settings.base_url).rstrip("/") == "https://example.com/compatible-mode/v1"


def test_vlm_markdown_removes_code_fence_but_preserves_content() -> None:
    raw = "```markdown\n### Điều 1. Phạm vi\nNội dung\n```"

    assert clean_vlm_markdown(raw) == "#### Điều 1. Phạm vi\nNội dung"


def test_vlm_markdown_normalizes_bold_article_without_changing_legal_text() -> None:
    raw = "**Điều 2.** Quyết định này có hiệu lực."

    assert clean_vlm_markdown(raw) == "#### Điều 2. Quyết định này có hiệu lực."


def test_vlm_markdown_normalizes_plain_article_but_not_table_of_contents() -> None:
    raw = "Điều 23. Đào tạo văn bằng thứ hai\nĐiều 24. Học cùng lúc…… 22"

    assert clean_vlm_markdown(raw).splitlines() == [
        "#### Điều 23. Đào tạo văn bằng thứ hai",
        "Điều 24. Học cùng lúc…… 22",
    ]


def test_legal_transcription_prompt_guards_completeness_and_vietnamese_identifiers() -> None:
    assert "dòng cuối cùng" in SYSTEM_PROMPT
    assert "QĐ-ĐHQGHN" in SYSTEM_PROMPT
    assert "#### Điều" in SYSTEM_PROMPT


def test_qwen_vlm_rejects_truncated_provider_response(tmp_path: Path) -> None:
    image_path = tmp_path / "page.png"
    Image.new("RGB", (100, 300), "white").save(image_path)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert b'"max_tokens":8192' in request.content
        assert request.content.count(b'"type":"image_url"') == 2
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": "nội dung chưa đủ"},
                        "finish_reason": "length",
                    }
                ]
            },
        )

    settings = QwenVlmSettings.from_mapping(
        {
            "DASHSCOPE_API_KEY": "secret",
            "QWEN_VL_BASE_URL": "https://example.com/compatible-mode/v1",
            "QWEN_VL_MODEL": "qwen-vl-max",
        }
    )
    client = QwenVlmClient(settings, httpx.Client(transport=httpx.MockTransport(handler)))

    with pytest.raises(VlmRequestError, match="truncated"):
        client.extract_page(image_path)
    client.close()
