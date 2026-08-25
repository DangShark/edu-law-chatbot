import json
from pathlib import Path

import httpx
import pytest
from edu_law_data.schemas import CleanDocument
from edu_law_data.suspicion_audit import (
    FindingCategory,
    FindingReviewStatus,
    QwenAuditSettings,
    QwenSuspicionAuditor,
    SuspicionAuditContext,
    SuspicionAuditRequestError,
    SuspicionAuditResponseError,
    SuspicionAuditSettingsError,
)
from pydantic import TypeAdapter

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "clean" / "golden_documents.json"


def _context() -> SuspicionAuditContext:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])
    document = documents[2]
    target = document.nodes[2]
    return SuspicionAuditContext(target_node_id=target.node_id, nodes=document.nodes[1:5])


def _settings_values() -> dict[str, str]:
    return {
        "DASHSCOPE_API_KEY": "secret",
        "QWEN_AUDIT_BASE_URL": "https://example.com/compatible-mode/v1",
        "QWEN_AUDIT_MODEL": "qwen3.7-max",
    }


def test_qwen_audit_settings_require_key_base_url_and_model_before_network() -> None:
    with pytest.raises(SuspicionAuditSettingsError, match="DASHSCOPE_API_KEY"):
        QwenAuditSettings.from_mapping({})

    with pytest.raises(SuspicionAuditSettingsError, match="QWEN_AUDIT_BASE_URL"):
        QwenAuditSettings.from_mapping({"DASHSCOPE_API_KEY": "secret"})

    with pytest.raises(SuspicionAuditSettingsError, match="QWEN_AUDIT_MODEL"):
        QwenAuditSettings.from_mapping(
            {
                "DASHSCOPE_API_KEY": "secret",
                "QWEN_AUDIT_BASE_URL": "https://example.com/compatible-mode/v1",
            }
        )


def test_qwen_auditor_can_enable_thinking_for_thinking_only_models() -> None:
    context = _context()

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["enable_thinking"] is True
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": '{"findings":[]}'},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    settings = QwenAuditSettings.from_mapping(
        {
            **_settings_values(),
            "QWEN_AUDIT_ENABLE_THINKING": "true",
        }
    )
    auditor = QwenSuspicionAuditor(
        settings,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    assert auditor.audit(context).findings == ()
    auditor.close()


def test_audit_context_requires_target_and_same_document_nodes() -> None:
    context = _context()

    with pytest.raises(ValueError, match="targetNodeId must exist"):
        SuspicionAuditContext(target_node_id="node:vnu_qd_3079_2010:missing", nodes=context.nodes)

    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    documents = TypeAdapter(tuple[CleanDocument, ...]).validate_python(payload["documents"])
    with pytest.raises(ValueError, match="same document"):
        SuspicionAuditContext(
            target_node_id=context.target_node_id,
            nodes=(context.nodes[0], documents[0].nodes[0], context.nodes[1]),
        )


def test_qwen_auditor_returns_unreviewed_evidence_grounded_findings() -> None:
    context = _context()
    target = next(node for node in context.nodes if node.node_id == context.target_node_id)
    evidence_quote = target.source_text[:20]

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert request.url.path.endswith("/chat/completions")
        assert payload["model"] == "qwen3.7-max"
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["enable_thinking"] is False
        assert payload["temperature"] == 0
        assert "JSON" in payload["messages"][0]["content"]
        assert "lời dẫn nhập" in payload["messages"][0]["content"].lower()
        assert context.target_node_id in payload["messages"][1]["content"]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "findings": [
                                        {
                                            "subjectNodeId": context.target_node_id,
                                            "category": "BOUNDARY_ERROR",
                                            "severity": "HIGH",
                                            "confidence": 0.93,
                                            "reason": "Ranh giới điều khoản có dấu hiệu sai.",
                                            "evidence": [
                                                {
                                                    "nodeId": target.node_id,
                                                    "quote": evidence_quote,
                                                }
                                            ],
                                        }
                                    ]
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    settings = QwenAuditSettings.from_mapping(_settings_values())
    auditor = QwenSuspicionAuditor(
        settings,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    report = auditor.audit(context)

    assert report.node_id == context.target_node_id
    assert report.model == "qwen3.7-max"
    assert report.findings[0].category is FindingCategory.BOUNDARY_ERROR
    assert report.findings[0].review_status is FindingReviewStatus.UNREVIEWED
    assert report.findings[0].evidence[0].quote == evidence_quote
    auditor.close()


def test_qwen_auditor_rejects_hallucinated_evidence_quote() -> None:
    context = _context()

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "findings": [
                                        {
                                            "subjectNodeId": context.target_node_id,
                                            "category": "MISSING_OR_TRUNCATED_CONTENT",
                                            "severity": "MEDIUM",
                                            "confidence": 0.8,
                                            "reason": "Có thể thiếu nội dung.",
                                            "evidence": [
                                                {
                                                    "nodeId": context.target_node_id,
                                                    "quote": "đoạn này không hề có trong nguồn",
                                                }
                                            ],
                                        }
                                    ]
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditResponseError, match="evidence quote"):
        auditor.audit(context)
    auditor.close()


def test_qwen_auditor_repairs_one_invalid_grounding_response() -> None:
    context = _context()
    target = next(node for node in context.nodes if node.node_id == context.target_node_id)
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        request_payload = json.loads(request.content)
        quote = "không tồn tại" if call_count == 1 else target.source_text[:12]
        if call_count == 2:
            assert len(request_payload["messages"]) == 4
            assert "validator" in request_payload["messages"][-1]["content"]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "findings": [
                                        {
                                            "subjectNodeId": context.target_node_id,
                                            "category": "BOUNDARY_ERROR",
                                            "severity": "MEDIUM",
                                            "confidence": 0.8,
                                            "reason": "Cần kiểm tra ranh giới node.",
                                            "evidence": [
                                                {
                                                    "nodeId": target.node_id,
                                                    "quote": quote,
                                                }
                                            ],
                                        }
                                    ]
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    report = auditor.audit(context)

    assert call_count == 2
    assert report.findings[0].evidence[0].quote == target.source_text[:12]
    auditor.close()


def test_qwen_auditor_requires_the_returned_quote_itself_to_be_verbatim() -> None:
    context = _context()
    target = next(node for node in context.nodes if node.node_id == context.target_node_id)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "findings": [
                                        {
                                            "subjectNodeId": context.target_node_id,
                                            "category": "NORMALIZATION_DRIFT",
                                            "severity": "LOW",
                                            "confidence": 0.4,
                                            "reason": "Cần đối chiếu nguyên văn.",
                                            "evidence": [
                                                {
                                                    "nodeId": target.node_id,
                                                    "quote": f"\t{target.source_text[:20]}\t",
                                                }
                                            ],
                                        }
                                    ]
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditResponseError, match="evidence quote"):
        auditor.audit(context)
    auditor.close()


def test_qwen_auditor_rejects_blank_evidence_quote_as_invalid_schema() -> None:
    context = _context()

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "findings": [
                                        {
                                            "subjectNodeId": context.target_node_id,
                                            "category": "BOUNDARY_ERROR",
                                            "severity": "LOW",
                                            "confidence": 0.2,
                                            "reason": "Cần kiểm tra.",
                                            "evidence": [
                                                {
                                                    "nodeId": context.target_node_id,
                                                    "quote": "   ",
                                                }
                                            ],
                                        }
                                    ]
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditResponseError, match="invalid schema"):
        auditor.audit(context)
    auditor.close()


def test_qwen_auditor_sanitizes_provider_http_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"message": "provider detail"})

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditRequestError, match="HTTP 429"):
        auditor.audit(_context())
    auditor.close()


def test_qwen_auditor_exposes_only_safe_provider_error_code() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            json={
                "error": {
                    "code": "AllocationQuota.FreeTierOnly",
                    "message": "provider detail must remain hidden",
                }
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(
        SuspicionAuditRequestError,
        match=r"HTTP 403 \(code=AllocationQuota\.FreeTierOnly\)",
    ) as raised:
        auditor.audit(_context())
    assert "provider detail" not in str(raised.value)
    auditor.close()


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (
            {"choices": [{"message": {"content": "{}"}, "finish_reason": "length"}]},
            "truncated",
        ),
        (
            {"choices": [{"message": {"content": "not JSON"}, "finish_reason": "stop"}]},
            "invalid JSON",
        ),
        (
            {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
            "invalid schema",
        ),
    ],
)
def test_qwen_auditor_rejects_truncated_or_invalid_output(
    response: dict[str, object],
    message: str,
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=response)

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditResponseError, match=message):
        auditor.audit(_context())
    auditor.close()


def test_zero_findings_does_not_mutate_clean_node_review_status() -> None:
    context = _context()
    original_status = next(
        node.review_status for node in context.nodes if node.node_id == context.target_node_id
    )

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": '{"findings": []}'},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    report = auditor.audit(context)

    assert report.findings == ()
    assert next(
        node.review_status for node in context.nodes if node.node_id == context.target_node_id
    ) is original_status
    auditor.close()


def test_qwen_auditor_rejects_more_than_the_bounded_finding_limit() -> None:
    context = _context()
    target = next(node for node in context.nodes if node.node_id == context.target_node_id)
    finding = {
        "subjectNodeId": context.target_node_id,
        "category": "BOUNDARY_ERROR",
        "severity": "LOW",
        "confidence": 0.5,
        "reason": "Cần đối chiếu ranh giới.",
        "evidence": [{"nodeId": target.node_id, "quote": target.source_text[:10]}],
    }

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"findings": [finding] * 9}, ensure_ascii=False
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditResponseError, match="invalid schema"):
        auditor.audit(context)
    auditor.close()


def test_qwen_auditor_rejects_finding_for_a_non_target_subject() -> None:
    context = _context()
    non_target = next(node for node in context.nodes if node.node_id != context.target_node_id)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "findings": [
                                        {
                                            "subjectNodeId": non_target.node_id,
                                            "category": "BOUNDARY_ERROR",
                                            "severity": "MEDIUM",
                                            "confidence": 0.8,
                                            "reason": "Finding chỉ nói về node lân cận.",
                                            "evidence": [
                                                {
                                                    "nodeId": non_target.node_id,
                                                    "quote": non_target.source_text[:10],
                                                }
                                            ],
                                        }
                                    ]
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    auditor = QwenSuspicionAuditor(
        QwenAuditSettings.from_mapping(_settings_values()),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(SuspicionAuditResponseError, match="subject node"):
        auditor.audit(context)
    auditor.close()
