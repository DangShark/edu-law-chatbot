"""T121B public resolution boundary tests with real source/domain validation."""

import asyncio
import copy
import hashlib
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.clarification_grounding import SourceBoundClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.source_reference_models import CompiledSourceBoundClarificationDecision
from edu_law_rag.workflow.source_references import SourceReferenceCatalog, SourceReferenceReceipt

TEXT = "Synthetic source: the applicable condition depends on the program."
QUESTION = "Hãy xét điều kiện riêng cho tôi."


class Sources:
    def __init__(self, text=TEXT):
        self.metadata = CitationMetadata(
            node_id="root", document_id="synthetic", document_number="SYNTHETIC",
            document_title="Synthetic source", hierarchy_path=("Synthetic",),
            excerpt=text, canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=7, canonical_page_end=7,
        )

    def resolve(self, node):
        if node != "root":
            raise KeyError(node)
        return self.metadata


def evidence(text=TEXT):
    return (Evidence(
        node_id="root", document_id="synthetic", text=text, hierarchy_path=("Synthetic",),
        page_start=7, page_end=7, score=1, retrieval_methods=(RetrievalMethod.TREE,),
    ),)


def pending():
    return ClarificationDecision(
        required=True, missing_slots=(ContextSlot.PROGRAM,), question="Bạn học chương trình nào?",
    )


def response(payload, *, required=False):
    reference = max(payload["sourceCatalog"], key=lambda row: len(row["quote"]))["sourceRef"]
    return {
        "catalogId": payload["catalogId"], "required": required,
        "missingSlots": ["PROGRAM"] if required else [],
        "question": "Bạn học chương trình nào?" if required else None,
        "normalizedContext": {"program": "Model-invented value"},
        "answerableConditionally": False,
        "requirements": [{"slot": "PROGRAM", "sourceRef": reference,
                          "reason": "Synthetic essential requirement."}] if required else [],
        "release": None if required else {
            "kind": "IRRELEVANT_PENDING", "reason": "Synthetic irrelevant pending.",
            "inputQuote": None, "evidenceRefs": [{"sourceRef": reference}],
        },
    }


class DynamicProvider:
    model = "fake"

    def __init__(self, *responders):
        self.responders = responders or (response,)
        self.calls = []
        self.schemas = []

    async def complete_json(self, messages):
        self.calls.append(tuple(messages))
        self.schemas.append(copy.deepcopy(current_output_schema()))
        payload = json.loads(messages[-1].content)
        callback = self.responders[min(len(self.calls) - 1, len(self.responders) - 1)]
        return json.dumps(callback(payload), ensure_ascii=False)


def reference_agent(provider, *, sources=None, **updates):
    return ClarificationAgent(provider, **({
        "source_bound_release": True, "sources": Sources() if sources is None else sources,
        "source_reference_clarification": True,
    } | updates))


def test_reference_flag_constructor_accepts_approved_opt_in():
    provider = DynamicProvider()
    assert reference_agent(provider) is not None
    assert provider.calls == []


def test_long_release_materializes_full_source_and_captures_private_request_receipt():
    text = "Synthetic uncut source " + "nguyên văn điều kiện; " * 150 + "final exception."
    assert len(text) > 2000 and len(text.encode("utf-8")) < 36000
    provider = DynamicProvider()
    receipts = []
    context = QuestionContext(period="Synthetic term")
    result = asyncio.run(reference_agent(provider, sources=Sources(text)).resolve(
        QUESTION, context, evidence(text), pending(), reference_catalogs=receipts,
    ))
    assert len(provider.calls) == 1
    assert isinstance(result, CompiledSourceBoundClarificationDecision)
    assert isinstance(result, SourceBoundClarificationDecision)
    assert result.release.evidence_refs[0].quote == text
    assert result.normalized_context == context
    assert result.source_witnesses[0].canonical.text == text
    assert len(receipts) == 1 and isinstance(receipts[0], SourceReferenceReceipt)
    receipt = receipts[0]
    assert receipt.profile == "SOURCE_REFERENCE_V1"
    assert receipt.question_sha256 == hashlib.sha256(QUESTION.encode("utf-8")).hexdigest()
    assert any(row.quote == text for row in receipt.entries)
    assert SourceReferenceReceipt.model_validate_json(receipt.model_dump_json()) == receipt
    payload = json.loads(provider.calls[0][-1].content)
    assert payload["catalogId"] == receipt.catalog_id
    assert payload["evidence"][0]["text"] == text
    assert payload["evidence"][0]["evidenceId"] == "E1"
    assert provider.schemas[0]["title"] == "ReferenceClarificationDecision"
    assert "catalogId" not in result.model_dump(by_alias=True)
    assert "sourceRef" not in result.model_dump_json(by_alias=True)


@pytest.mark.parametrize("defect", ["unknown_reference", "stale_catalog"])
def test_invalid_reference_exhausts_exactly_two_attempts_without_legacy_fallback(defect):
    def invalid(payload):
        value = response(payload)
        if defect == "unknown_reference":
            value["release"]["evidenceRefs"][0]["sourceRef"] = "S999"
        else:
            value["catalogId"] = "0" * 64
        return value

    provider = DynamicProvider(invalid)
    receipts = []
    with pytest.raises(ProviderResponseError) as raised:
        asyncio.run(reference_agent(provider).resolve(
            QUESTION, QuestionContext(), evidence(), pending(), reference_catalogs=receipts,
        ))
    assert raised.value.code is ProviderResponseCode.INVALID_JSON
    assert len(provider.calls) == 2 and len(receipts) == 1
    assert provider.calls[0][-1] == provider.calls[1][-1]
    assert provider.calls[0][0].content != provider.calls[1][0].content
    assert provider.schemas[0] == provider.schemas[1]
    assert all(schema["title"] == "ReferenceClarificationDecision" for schema in provider.schemas)


@pytest.mark.parametrize("defect", ["caller_fact", "known_slot", "missing_release"])
def test_full_domain_callback_rejects_invalid_reference_decisions_after_two_attempts(defect):
    def invalid(payload):
        value = response(payload, required=defect == "known_slot")
        if defect == "caller_fact":
            value["release"].update(kind="DECISIVE_FACT", inputQuote=TEXT)
        elif defect == "missing_release":
            value["release"] = None
        return value

    provider = DynamicProvider(invalid)
    context = (QuestionContext(program="Known program") if defect == "known_slot"
               else QuestionContext())
    with pytest.raises(ProviderResponseError) as raised:
        asyncio.run(reference_agent(provider).resolve(QUESTION, context, evidence(), pending()))
    assert raised.value.code is ProviderResponseCode.INVALID_JSON
    assert len(provider.calls) == 2
    expected = {"caller_fact": "DOMAIN_CALLER_FACT", "known_slot": "DOMAIN_KNOWN_SLOT",
                "missing_release": "DOMAIN_MISSING_RELEASE"}[defect]
    assert expected in provider.calls[1][0].content


@pytest.mark.parametrize("first_error", ["unknown_reference", "caller_fact", "missing_release"])
def test_first_invalid_second_valid_is_accepted_with_same_catalog_and_evidence(first_error):
    def invalid(payload):
        value = response(payload)
        if first_error == "unknown_reference":
            value["release"]["evidenceRefs"][0]["sourceRef"] = "S999"
        elif first_error == "caller_fact":
            value["release"].update(kind="DECISIVE_FACT", inputQuote=TEXT)
        else:
            value["release"] = None
        return value

    provider = DynamicProvider(invalid, response)
    receipts = []
    result = asyncio.run(reference_agent(provider).resolve(
        QUESTION, QuestionContext(), evidence(), pending(), reference_catalogs=receipts,
    ))
    assert isinstance(result, CompiledSourceBoundClarificationDecision)
    assert not result.required and result.release is not None
    assert len(provider.calls) == 2 and len(receipts) == 1
    assert provider.calls[0][-1].content == provider.calls[1][-1].content
    assert provider.schemas[0] == provider.schemas[1]
    assert result.release.evidence_refs[0].quote == TEXT


def test_return_preserves_accepted_compiled_instance_witnesses_without_post_callback_recompile(
    monkeypatch,
):
    materialized = []
    validated = []
    original_materialize = SourceReferenceCatalog.materialize
    original_validate = CompiledSourceBoundClarificationDecision.validate_evidence

    def capture_materialize(self, wire):
        result = original_materialize(self, wire)
        materialized.append(result)
        return result

    def capture_validation(self, *args, **kwargs):
        original_validate(self, *args, **kwargs)
        validated.append((self, self.source_witnesses))

    monkeypatch.setattr(SourceReferenceCatalog, "materialize", capture_materialize)
    monkeypatch.setattr(CompiledSourceBoundClarificationDecision, "validate_evidence",
                        capture_validation)
    provider = DynamicProvider()
    context = QuestionContext(period="Original context")
    result = asyncio.run(reference_agent(provider).resolve(
        QUESTION, context, evidence(), pending(),
    ))
    assert len(materialized) == 1
    accepted = materialized[0]
    assert validated[-1][0] is accepted
    assert result.source_witnesses is validated[-1][1]
    assert result == accepted.model_copy(update={"normalized_context": context})
    assert result.normalized_context == context


@pytest.mark.parametrize("kind", ["DECISIVE_FACT", "IRRELEVANT_PENDING", "CONDITIONAL_CASES"])
def test_all_legacy_release_kinds_keep_semantics_in_reference_profile(kind):
    def valid(payload):
        value = response(payload)
        value["release"].update(
            kind=kind, inputQuote="riêng cho tôi" if kind == "DECISIVE_FACT" else None,
        )
        value["answerableConditionally"] = kind == "CONDITIONAL_CASES"
        return value

    provider = DynamicProvider(valid)
    result = asyncio.run(reference_agent(provider).resolve(
        QUESTION, QuestionContext(), evidence(), pending(),
    ))
    assert result.release.kind == kind and not result.required
    assert result.answerable_conditionally is (kind == "CONDITIONAL_CASES")
    assert len(provider.calls) == 1


def legacy_response(payload):
    return {
        "required": False, "missingSlots": [], "question": None,
        "normalizedContext": {}, "answerableConditionally": False, "requirements": [],
        "release": {"kind": "IRRELEVANT_PENDING", "reason": "Synthetic irrelevant pending.",
                    "inputQuote": None,
                    "evidenceRefs": [{"evidenceId": "E1", "nodeId": "root", "quote": TEXT}]},
    }


def test_explicit_off_is_byte_equivalent_to_default_prompts_schema_and_result():
    providers = [DynamicProvider(legacy_response), DynamicProvider(legacy_response)]
    receipts = []
    results = []
    for explicit_off, provider in zip([False, True], providers, strict=True):
        options = {"source_reference_clarification": False} if explicit_off else {}
        agent = ClarificationAgent(
            provider, source_bound_release=True, sources=Sources(), **options,
        )
        results.append(asyncio.run(agent.resolve(
            QUESTION, QuestionContext(), evidence(), pending(), reference_catalogs=receipts,
        )))
    assert providers[0].calls == providers[1].calls
    assert providers[0].schemas == providers[1].schemas
    assert results[0].model_dump_json() == results[1].model_dump_json()
    assert type(results[0]) is SourceBoundClarificationDecision
    assert receipts == []
    assert providers[0].schemas[0]["title"] == "SourceBoundClarificationDecision"
    assert "catalogId" not in providers[0].calls[0][-1].content
    assert "sourceCatalog" not in providers[0].calls[0][-1].content


def test_reference_flag_does_not_change_initial_clarification_prompt_schema_or_result():
    def initial(payload):
        return {"required": True, "missingSlots": ["PROGRAM"],
                "question": "Bạn học chương trình nào?", "normalizedContext": {}}

    off = DynamicProvider(initial)
    on = DynamicProvider(initial)
    old = ClarificationAgent(off, source_bound_release=True, sources=Sources())
    new = reference_agent(on)
    old_result = asyncio.run(old.evaluate(QUESTION, QuestionContext()))
    new_result = asyncio.run(new.evaluate(QUESTION, QuestionContext()))
    assert old_result == new_result
    assert off.calls == on.calls and off.schemas == on.schemas
    assert off.schemas[0]["title"] == "ClarificationDecision"


@pytest.mark.parametrize("conflict", [
    "no_source_bound_release", "no_sources", "sources_first", "question_bound",
])
def test_incompatible_reference_configuration_rejects_before_provider_calls(conflict):
    provider = DynamicProvider()
    options = {"source_reference_clarification": True, "source_bound_release": True,
               "sources": Sources()}
    if conflict == "no_source_bound_release":
        options["source_bound_release"] = False
    elif conflict == "no_sources":
        options["sources"] = None
    elif conflict == "sources_first":
        options["sources_first_presentation"] = True
    else:
        options["question_bound_answerability"] = True
    with pytest.raises(ValueError):
        ClarificationAgent(provider, **options)
    assert provider.calls == []


def test_canonical_source_drift_between_attempts_never_rebinds_reference_to_changed_source():
    sources = Sources()

    def first(payload):
        value = response(payload)
        value["release"]["evidenceRefs"][0]["sourceRef"] = "S999"
        sources.metadata = sources.metadata.model_copy(update={"document_title": "Changed title"})
        return value

    provider = DynamicProvider(first, response)
    receipts = []
    with pytest.raises(ProviderResponseError):
        asyncio.run(reference_agent(provider, sources=sources).resolve(
            QUESTION, QuestionContext(), evidence(), pending(), reference_catalogs=receipts,
        ))
    assert len(provider.calls) == 2 and len(receipts) == 1
    first_payload = json.loads(provider.calls[0][-1].content)
    second_payload = json.loads(provider.calls[1][-1].content)
    assert first_payload["catalogId"] == second_payload["catalogId"] == receipts[0].catalog_id
    assert first_payload["sourceCatalog"] == second_payload["sourceCatalog"]
