"""Synthetic source-bound clarification tests; no benchmark or live provider."""

import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.source_witness import bind_source_quote, find_quote_span

TEXT = "Chương trình không chấp nhận\r\n giá trị dưới 1,60."
QUOTE = "Chương trình không chấp nhận giá trị dưới 1,60."


def evidence(**updates):
    return Evidence(node_id="root", document_id="synthetic", text=TEXT,
                    hierarchy_path=("Synthetic",), page_start=7, page_end=7,
                    score=1, retrieval_methods=(RetrievalMethod.TREE,)).model_copy(update=updates)


class Sources:
    def __init__(self, *, text=TEXT, document="synthetic", page=7):
        self.text, self.document, self.page = text, document, page

    def resolve(self, node):
        if node == "absent":
            raise KeyError(node)
        return CitationMetadata(
            node_id=node, excerpt=self.text, document_id=self.document,
            document_number="Synthetic", document_title="Synthetic",
            hierarchy_path=("Synthetic",),
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=self.page, canonical_page_end=self.page,
        )


def payload(required, *, node="root", quote=QUOTE):
    ref = {"evidenceId": "E1", "nodeId": node, "quote": quote}
    return {"required": required, "missingSlots": ["PROGRAM"] if required else [],
            "question": "Bạn học chương trình nào?" if required else None,
            "answerableConditionally": False,
            "requirements": [ref | {"slot": "PROGRAM", "reason": "Synthetic requirement."}]
            if required else [],
            "release": None if required else {
                "kind": "IRRELEVANT_PENDING", "reason": "Synthetic irrelevant pending.",
                "inputQuote": None, "evidenceRefs": [ref]}}


def resolve(value, *, source=None, shown=None, context=None):
    provider = FakeJsonChatProvider(model="fake", responses=[json.dumps(value)] * 2)
    agent = ClarificationAgent(provider, source_bound_release=True,
                               sources=source if source is not None else Sources())
    pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PROGRAM,),
                                    question="Bạn học chương trình nào?")
    result = asyncio.run(agent.resolve("Hãy xét riêng trường hợp tôi.",
                                      context or QuestionContext(),
                                      (shown or evidence(),), pending))
    return result, provider


@pytest.mark.parametrize("required", [True, False])
def test_whitespace_quote_materializes_source_span_without_second_call(required):
    value = payload(required)
    result, provider = resolve(value)
    assert result.required is required
    assert len(provider.calls) == 1
    witness, = result.source_witnesses
    assert witness.presented.text == TEXT
    assert TEXT[witness.presented.start:witness.presented.end] == witness.presented.text
    assert witness.canonical.text == TEXT
    assert witness.node_id == "root" and witness.document_id == "synthetic"
    assert "sourceWitnesses" not in result.model_dump(by_alias=True)
    assert value == payload(required)  # Never mutate provider output/caller data.


@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize("quote", [QUOTE.replace("1,60", "1,06"),
                                    QUOTE.replace(" không", ""),
                                    QUOTE.replace("dưới", "từ"),
                                    QUOTE.lower(), " "])
def test_changed_nonwhitespace_or_blank_quote_remains_rejected(required, quote):
    with pytest.raises(ProviderResponseError):
        resolve(payload(required, quote=quote))


@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize("defect", ["sibling", "document", "page", "absent", "not_covered"])
def test_required_and_release_validate_canonical_node_not_just_family_text(required, defect):
    shown = evidence(covered_node_ids=("child", "absent"))
    source = Sources()
    node = "child"
    if defect == "sibling":
        source = Sources(text="Một sibling quy định chuyện khác.")
    elif defect == "document":
        source = Sources(document="other")
    elif defect == "page":
        source = Sources(page=8)
    elif defect == "absent":
        node = "absent"
    else:
        node = "uncovered"
    with pytest.raises(ProviderResponseError):
        resolve(payload(required, node=node, quote=TEXT), shown=shown, source=source)


@pytest.mark.parametrize("required", [True, False])
def test_same_node_cannot_escape_canonical_document_check(required):
    with pytest.raises(ProviderResponseError):
        resolve(payload(required, quote=TEXT), source=Sources(document="other"))


def test_source_quote_does_not_substitute_for_a_missing_caller_fact():
    value = payload(False, quote=TEXT)
    value["release"].update(kind="DECISIVE_FACT", inputQuote=TEXT)
    with pytest.raises(ProviderResponseError):
        resolve(value)


def test_known_slot_cannot_be_asked_again_even_when_quote_has_valid_whitespace():
    with pytest.raises(ProviderResponseError):
        resolve(payload(True), context=QuestionContext(program="Synthetic"))


@pytest.mark.parametrize("gap", [" ", "\n", "\r\n ", "\t", "\u00a0"])
def test_literal_span_preserves_original_offsets_and_regex_punctuation(gap):
    text = "prefix A+[" + gap + "1,60] suffix"
    span = find_quote_span(text, " A+[ 1,60] ")
    assert span is not None
    assert text[span.start:span.end] == span.text == "A+[" + gap + "1,60]"
    assert span.start == len("prefix ")


def test_span_does_not_join_noncontiguous_fragments_or_remove_whitespace():
    assert find_quote_span("alpha missing beta", "alpha beta") is None
    assert find_quote_span("alpha beta", "alphabeta") is None


@pytest.mark.parametrize("required", [True, False])
def test_valid_covered_child_source_is_accepted(required):
    result, provider = resolve(payload(required, node="child"),
                               shown=evidence(covered_node_ids=("child",)))
    assert result.source_witnesses[0].node_id == "child" and len(provider.calls) == 1


def test_covered_child_requires_canonical_resolver_but_own_node_can_use_presented_text():
    from edu_law_rag.providers.diagnostics import OutputConstraintError

    shown = evidence(covered_node_ids=("child",))
    with pytest.raises(OutputConstraintError, match="SOURCE_RESOLVER_REQUIRED"):
        bind_source_quote("E1", "child", QUOTE, (shown,), None)
    assert bind_source_quote("E1", "root", QUOTE, (shown,), None).canonical is None


def test_canonical_parent_can_contain_the_presented_page_range():
    class ParentSources:
        def resolve(self, node):
            return Sources().resolve(node).model_copy(update={
                "canonical_page_start": 6, "canonical_page_end": 8,
            })

    result, _ = resolve(payload(True), source=ParentSources())
    assert result.source_witnesses[0].canonical.text == TEXT


def test_own_node_page_range_can_be_inside_a_presented_family_with_heading():
    # Presentation can prepend an article heading from the preceding PDF page.
    result, _ = resolve(payload(True), shown=evidence(page_start=6, page_end=7))
    assert result.source_witnesses[0].canonical.text == TEXT


def test_oversized_model_evidence_id_is_a_bounded_source_rejection():
    value = payload(True)
    value["requirements"][0]["evidenceId"] = "E" + "9" * 5000
    with pytest.raises(ProviderResponseError):
        resolve(value)
