import asyncio
import hashlib
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.route_pilot import run_route_pilot


def _input() -> tuple[bytes, dict[str, object]]:
    rows = [
        {
            "caseId": "dev-1",
            "split": "DEVELOPMENT",
            "reviewStatus": "REVIEWED",
            "question": "Điều nào theo quy chế 2022?",
            "expectedRoute": "STANDARD_RAG",
        },
        {
            "caseId": "dev-2",
            "split": "DEVELOPMENT",
            "reviewStatus": "REVIEWED",
            "question": "Theo quy chế 2022, so sánh các điều kiện?",
            "expectedRoute": "HIERARCHICAL_RAG",
        },
        {
            "caseId": "dev-3",
            "split": "DEVELOPMENT",
            "reviewStatus": "REVIEWED",
            "question": "Khóa nào?",
            "expectedRoute": None,
        },
    ]
    data = ("\n".join(json.dumps(row) for row in rows) + "\n").encode()
    return data, {
        "dataSha256": hashlib.sha256(data).hexdigest(),
        "caseCount": 3,
        "split": "DEVELOPMENT",
        "reviewStatus": "REVIEWED",
    }


def test_route_pilot_reports_confusion_without_leaking_expected_label_to_provider() -> None:
    data, manifest = _input()
    provider = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"route":"STANDARD_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
            '{"route":"STANDARD_RAG","confidence":0.8,"reason":"DIRECT_PROVISION"}',
        ),
    )
    report = asyncio.run(run_route_pilot(data, manifest, provider))
    assert report.case_count == 2
    assert report.skipped_count == 1
    assert report.correct_count == 1
    assert report.confusion["HIERARCHICAL_RAG"]["HYBRID_RAG"] == 1
    assert report.confusion["HYBRID_RAG"]["HYBRID_RAG"] == 1
    assert report.dataset_sha256 == manifest["dataSha256"]
    assert "expectedRoute" not in provider.calls[0][-1].content
    assert "expectedRoute" not in provider.calls[1][-1].content


def test_route_pilot_rejects_manifest_mismatch_before_model_calls() -> None:
    data, manifest = _input()
    manifest["dataSha256"] = "0" * 64
    provider = FakeJsonChatProvider(model="fake", responses=())
    with pytest.raises(ValueError, match="hash"):
        asyncio.run(run_route_pilot(data, manifest, provider))
    assert provider.calls == ()


def test_route_pilot_enforces_call_ceiling_before_model_calls() -> None:
    data, manifest = _input()
    provider = FakeJsonChatProvider(model="fake", responses=())
    with pytest.raises(ValueError, match="call ceiling"):
        asyncio.run(run_route_pilot(data, manifest, provider, max_calls=1))
    assert provider.calls == ()
