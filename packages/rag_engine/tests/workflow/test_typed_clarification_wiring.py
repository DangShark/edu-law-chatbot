"""T135 must reach the existing domain checks through the real agent boundary."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.runtime import build_workflow_runtime

TEXT = "Synthetic program requirement."


class Sources:
    def resolve(self, node):
        return CitationMetadata(
            node_id=node, document_id="synthetic", document_number="Synthetic",
            document_title="Synthetic", hierarchy_path=("Synthetic",), excerpt=TEXT,
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


class TypedProvider(FakeJsonChatProvider):
    def __init__(self, mode="IRRELEVANT_PENDING", *, bad=False):
        super().__init__(model="fake", responses=[])
        self.mode, self.bad = mode, bad
        self.payloads = []

    async def complete_json(self, messages):
        payload = json.loads(messages[1].content)
        self.payloads.append(payload)
        ref = payload["sourceCatalog"][0]["sourceRef"]
        self._responses.append(json.dumps({
            "catalogId": payload["catalogId"], "mode": self.mode,
            "question": "Program?" if self.mode == "ASK" else None,
            "requirements": [{"slot": "PROGRAM", "sourceRef": ref, "reason": "Needed."}]
            if self.mode == "ASK" else [],
            "sourceRefs": [] if self.mode == "ASK" else [{"sourceRef": ref}],
            "callerRef": "F999" if self.bad else "F1" if self.mode == "DECISIVE_FACT" else None,
            "reason": "Synthetic reason, not semantic certification.",
        }))
        return await super().complete_json(messages)


def resolve(provider, *, context=None):
    shown = Evidence(
        node_id="root", document_id="synthetic", hierarchy_path=("Synthetic",),
        text=TEXT, page_start=1, page_end=1, score=1,
        retrieval_methods=(RetrievalMethod.TREE,),
    )
    agent = ClarificationAgent(
        provider, source_bound_release=True, sources=Sources(),
        source_reference_clarification=True, typed_clarification=True,
    )
    return asyncio.run(agent.resolve(
        "Please decide my eligibility.", context or QuestionContext(), (shown,),
        ClarificationDecision(required=True, missing_slots=(ContextSlot.PROGRAM,),
                              question="Program?"),
    ))


@pytest.mark.parametrize("mode", [
    "ASK", "IRRELEVANT_PENDING", "CONDITIONAL_CASES", "DECISIVE_FACT",
])
def test_agent_uses_typed_wire_then_unchanged_source_domain_callback(mode):
    provider = TypedProvider(mode)
    result = resolve(provider)
    assert result.required == (mode == "ASK")
    assert result.answerable_conditionally == (mode == "CONDITIONAL_CASES")
    assert len(provider.calls) == 1
    assert provider.payloads[0]["wireProfile"] == "TYPED_CLARIFICATION_V1"
    assert result.normalized_context == QuestionContext()
    assert result.source_witnesses[0].canonical.text == TEXT


def test_known_slot_still_rejected_after_successful_typed_compilation():
    provider = TypedProvider("ASK")
    with pytest.raises(ProviderResponseError):
        resolve(provider, context=QuestionContext(program="Known"))
    assert len(provider.calls) == 2


def test_bad_caller_reference_stays_error_after_two_attempts():
    provider = TypedProvider("DECISIVE_FACT", bad=True)
    with pytest.raises(ProviderResponseError):
        resolve(provider)
    assert len(provider.calls) == 2


def test_typed_factory_requires_explicit_source_reference_profile_before_provider_setup(tmp_path):
    with pytest.raises(ValueError):
        build_workflow_runtime(tmp_path, {}, typed_clarification=True)


def test_agent_flag_defaults_off_and_cannot_run_without_reference_profile():
    with pytest.raises(ValueError):
        ClarificationAgent(FakeJsonChatProvider(model="fake", responses=[]),
                           typed_clarification=True, source_bound_release=True, sources=Sources())
    agent = ClarificationAgent(FakeJsonChatProvider(model="fake", responses=[]))
    assert agent._typed_clarification is False
