"""T164-R: the shorter answer prompt for Qwen 4B is opt-in and keeps the answer contract."""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderResponseError, ProviderSettingsError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow import grounded
from edu_law_rag.workflow.answer_prompt_4b import compact_4b_prompt
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import GroundedGenerator
from edu_law_rag.workflow.runtime import build_workflow_runtime
from test_grounded import FakeSources, evidence

ANSWER = ('{"sections":[{"questionId":"Q1","status":"ANSWERED","claims":[{"text":"Có.",'
          '"references":[{"evidenceId":"E1","nodeId":"child"}]}],"missingInformation":null}]}')


def system_prompt(profile: str, documents: tuple[str, ...] = ()) -> str:
    provider = FakeJsonChatProvider(model="fake", responses=(ANSWER,))
    # A multi-document answer needs documentCoverage; only the prompt sent matters here.
    with pytest.raises(ProviderResponseError) if len(documents) > 1 else nullcontext():
        asyncio.run(GroundedGenerator(provider, FakeSources(), prompt_profile=profile).generate(
            "Điều kiện là gì?", QuestionContext(), (evidence(),),
            required_document_ids=documents))
    return provider.calls[0][0].content


def test_the_default_prompt_is_unchanged_and_the_compact_one_replaces_it_on_every_path() -> None:
    assert system_prompt("DEFAULT") == grounded._SYSTEM
    compact = compact_4b_prompt(starts_with_children=False)
    assert system_prompt("COMPACT_4B_V1") == compact
    multi = system_prompt("COMPACT_4B_V1", ("doc-2022", "doc-2014"))
    assert multi.startswith(compact) and "DOCUMENT COVERAGE" in multi
    assert system_prompt("DEFAULT", ("doc-2022", "doc-2014")).startswith(grounded._SYSTEM)


def test_the_compact_prompt_is_shorter_and_keeps_the_answer_contract() -> None:
    compact = compact_4b_prompt(starts_with_children=True)
    assert len(compact) < len(grounded._SYSTEM) / 2
    for kept in ('"sections"', "INSUFFICIENT_EVIDENCE", "CONDITIONAL", "requiredDocumentIds",
                 "coveredNodeIds", "Phép tính:", ">=", "repairFeedback", "documentDisplayName",
                 "startsWith"):
        assert kept in compact, kept
    assert "{child_rule}" not in compact and "startsWith" not in compact_4b_prompt(
        starts_with_children=False)


def test_the_prompt_flag_is_validated(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_ANSWER_PROMPT"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_ANSWER_PROMPT": "SHORT"})
