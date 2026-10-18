import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import saved_contexts, saved_requirement_support
from edu_law_eval.saved_requirement_support import RecordedProvider
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError, ProviderTimeoutError
from edu_law_rag.providers.output_schema import output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from test_saved_evidence_reranking import Sources
from test_saved_evidence_reranking import saved as saved


def test_receipt_is_exact_prompt_role_schema_identity_and_resume_does_not_call(tmp_path):
    raw = FakeJsonChatProvider(model="fixture", responses=['{"ok":true}', '{"ok":false}'])
    receipts = tmp_path / "receipts.jsonl"
    provider = RecordedProvider(raw, receipts, role="support", settings={"maxTokens": 4096})
    messages = [ChatMessage(role="user", content="synthetic evidence")]
    with output_schema({"type": "object"}):
        assert asyncio.run(provider.complete_json(messages)) == '{"ok":true}'
        assert asyncio.run(provider.complete_json(messages)) == '{"ok":true}'
    assert len(raw.calls) == 1
    resumed = RecordedProvider(raw, receipts, role="support", settings={"maxTokens": 4096})
    with output_schema({"type": "object"}):
        assert asyncio.run(resumed.complete_json(messages)) == '{"ok":true}'
    with output_schema({"type": "boolean"}):
        assert asyncio.run(resumed.complete_json(messages)) == '{"ok":false}'
    assert len(raw.calls) == 2
    lines = [json.loads(x) for x in receipts.read_text().splitlines()]
    assert len(lines) == 4
    assert lines[1]["state"] == "FINISH"


def test_unfinished_receipt_cannot_silently_recall_provider(tmp_path):
    receipts = tmp_path / "receipts.jsonl"
    receipts.write_text(json.dumps({"state": "START", "inputKey": "unfinished"}) + "\n")
    with pytest.raises(ValueError, match="Unfinished"):
        RecordedProvider(
            FakeJsonChatProvider(model="fixture", responses=[]),
            receipts,
            role="planner",
            settings={},
        )


def test_failed_receipts_keep_normalized_failure_type_without_error_text(tmp_path):
    path = tmp_path / 'receipts.jsonl'
    raw = FakeJsonChatProvider(model='fixture', responses=[ProviderTimeoutError('private details')])
    provider = RecordedProvider(raw, path, role='planner', settings={})
    with pytest.raises(ProviderResponseError):
        asyncio.run(provider.complete_json([ChatMessage(role='user', content='question')]))
    value = json.loads(path.read_text().splitlines()[-1])
    assert value['errorType'] == 'ProviderTimeoutError'
    assert value['statusCode'] is None and value['responseCode'] is None
    assert 'private details' not in path.read_text()


@pytest.mark.parametrize("span_references", [False, True])
def test_saved_three_methods_keep_denominators_and_gold_outside_prompts(
    saved, monkeypatch, span_references
):
    host = saved.root / "apps/modal_qwen/main.py"
    host.parent.mkdir(parents=True)
    host.write_text("# synthetic deployment fixture\n")
    monkeypatch.setattr(saved_contexts, "bookrag_sources", lambda _: Sources())
    monkeypatch.setattr(saved_requirement_support, "bookrag_sources", lambda _: Sources())
    monkeypatch.setattr(
        saved_requirement_support,
        "analyze_question",
        lambda *args: SimpleNamespace(document_ids=("doc",)),
    )
    planner = FakeJsonChatProvider(
        model="fixture",
        responses=[
            json.dumps(
                {
                    "category": "SINGLE_HOP",
                    "entities": [],
                    "requirements": [{"query": "Find rule", **(
                        {"questionSpanIds": ["Q:S001"]} if span_references
                        else {"questionAnchor": "last rule"})}],
                }
            )
        ],
    )
    support = FakeJsonChatProvider(
        model="fixture",
        responses=[
            json.dumps(
                {
                    "assessments": [
                        {
                            "requirementIndex": 0,
                            "documentId": "doc",
                            "status": "MISSING",
                            "qualificationsChecked": False,
                            "proofs": [],
                        }
                    ]
                }
            )
        ],
    )
    kwargs = dict(
        repository_root=saved.root,
        candidate_path=saved.candidate,
        source_dir=saved.source,
        output_dir=saved.output,
        planner_provider=planner,
        support_provider=support,
        provider_settings={"planner": {}, "support": {}},
        span_references=span_references,
    )
    report = asyncio.run(saved_requirement_support.run_saved_requirement_support(**kwargs))
    assert report["recordCount"] == 6
    assert report["modelCalls"] == 2
    assert report["statusCounts"] == {"SUPPORT_GAP": 2, "UNCHANGED_HYBRID": 1}
    assert not report["freshGate"]["passed"]
    assert len(planner.calls) == len(support.calls) == 1
    assert "hidden-gold" not in repr(planner.calls) + repr(support.calls)
    assert "supportOptions" not in repr(planner.calls) + repr(support.calls)
    assert (
        asyncio.run(saved_requirement_support.run_saved_requirement_support(**kwargs))["variants"]
        == report["variants"]
    )
    assert len(planner.calls) == len(support.calls) == 1
    saved.candidate.write_text(saved.candidate.read_text() + " ")
    with pytest.raises(ValueError, match="Frozen|Checkpoint"):
        asyncio.run(saved_requirement_support.run_saved_requirement_support(**kwargs))
