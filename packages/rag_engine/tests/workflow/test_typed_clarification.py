"""Independent T135 typed-wire tests: literal binding is not legal approval."""

from collections.abc import Iterator
from typing import Any

import pytest
from edu_law_rag.providers.diagnostics import OutputConstraintError
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.source_reference_models import CompiledSourceBoundClarificationDecision
from edu_law_rag.workflow.source_references import build_source_reference_catalog
from edu_law_rag.workflow.typed_clarification import (
    TypedClarificationDecision,
    caller_spans,
    compile_typed_decision,
    typed_schema,
)
from pydantic import ValidationError

QUESTION = "Tôi không đạt điều kiện giả lập; hãy xét riêng trường hợp của tôi."
TEXT = "Quy tắc giả lập không cho phép giá trị dưới 1,60; ngoại lệ cần xét riêng."


class Sources:
    def __init__(self, text: str = TEXT) -> None:
        self.metadata = CitationMetadata(
            node_id="root", document_id="synthetic", document_number="SYNTHETIC",
            document_title="Synthetic source", hierarchy_path=("Synthetic",),
            excerpt=text, canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=7, canonical_page_end=7,
        )

    def resolve(self, node: str) -> CitationMetadata:
        if node != "root":
            raise KeyError(node)
        return self.metadata


def catalog(question: str = QUESTION, *, sources: Sources | None = None, text: str = TEXT):
    return build_source_reference_catalog(
        question=question, context=QuestionContext(),
        pending=ClarificationDecision(
            required=True, missing_slots=(ContextSlot.PROGRAM,), question="Chương trình nào?",
        ),
        evidence=(Evidence(
            node_id="root", document_id="synthetic", text=text,
            hierarchy_path=("Synthetic",), page_start=7, page_end=7, score=1,
            retrieval_methods=(RetrievalMethod.TREE,),
        ),),
        sources=Sources(text) if sources is None else sources,
    )


def payload(bound, mode: str = "IRRELEVANT_PENDING") -> dict[str, Any]:
    ask = mode == "ASK"
    return {
        "catalogId": bound.catalog_id, "mode": mode,
        "question": "Chương trình nào?" if ask else None,
        "requirements": [{"slot": "PROGRAM", "sourceRef": bound.entries[0].source_ref,
                          "reason": "Synthetic requirement."}] if ask else [],
        "sourceRefs": [] if ask else [{"sourceRef": bound.entries[0].source_ref}],
        "callerRef": "F1" if mode == "DECISIVE_FACT" else None,
        "reason": "Synthetic explanation, not a correctness certificate.",
    }


def compile_payload(bound, value: dict[str, Any], question: str = QUESTION):
    return compile_typed_decision(
        TypedClarificationDecision.model_validate(value), catalog=bound, question=question,
    )


def test_ask_compiles_requirement_slots_and_literal_source_with_no_release() -> None:
    bound = catalog()
    result = compile_payload(bound, payload(bound, "ASK"))
    assert isinstance(result, CompiledSourceBoundClarificationDecision)
    assert result.required and result.missing_slots == (ContextSlot.PROGRAM,)
    assert result.question == "Chương trình nào?"
    assert not result.answerable_conditionally and result.release is None
    assert result.requirements[0].quote == bound.entries[0].quote
    assert result.normalized_context == QuestionContext()
    assert result.source_witnesses[0].canonical.text == bound.entries[0].quote


def test_ask_preserves_multiple_proofs_but_derives_ordered_unique_missing_slots() -> None:
    bound = catalog()
    value = payload(bound, "ASK")
    first = value["requirements"][0]
    value["requirements"] = [first, first | {"slot": "PERIOD"}, dict(first)]
    result = compile_payload(bound, value)
    assert result.missing_slots == (ContextSlot.PROGRAM, ContextSlot.PERIOD)
    assert len(result.requirements) == 3


@pytest.mark.parametrize("mode", ["IRRELEVANT_PENDING", "CONDITIONAL_CASES", "DECISIVE_FACT"])
def test_each_release_mode_has_only_its_derived_flags_and_caller_fact(mode: str) -> None:
    bound = catalog()
    result = compile_payload(bound, payload(bound, mode))
    assert not result.required and result.missing_slots == () and result.question is None
    assert result.requirements == () and result.release is not None
    assert result.release.kind == mode
    assert result.answerable_conditionally is (mode == "CONDITIONAL_CASES")
    assert result.release.input_quote == (QUESTION if mode == "DECISIVE_FACT" else None)
    assert result.release.evidence_refs[0].quote == bound.entries[0].quote
    assert result.normalized_context == QuestionContext()


@pytest.mark.parametrize("mode,change", [
    ("ASK", {"question": None}),
    ("ASK", {"requirements": []}),
    ("ASK", {"sourceRefs": [{"sourceRef": "S1"}]}),
    ("ASK", {"callerRef": "F1"}),
    ("ASK", {"requirements": [
        {"slot": "PROGRAM", "sourceRef": "S1", "reason": "Synthetic requirement."},
    ] * 7}),
    ("ASK", {"requirements": [
        {"slot": "GPA", "sourceRef": "S1", "reason": "Unsupported context slot."},
    ]}),
    ("IRRELEVANT_PENDING", {"question": "Ask despite release?"}),
    ("IRRELEVANT_PENDING", {"sourceRefs": []}),
    ("IRRELEVANT_PENDING", {"sourceRefs": [{"sourceRef": "S1"}] * 4}),
    ("IRRELEVANT_PENDING", {"requirements": [
        {"slot": "PROGRAM", "sourceRef": "S1", "reason": "Contradictory requirement."},
    ]}),
    ("IRRELEVANT_PENDING", {"callerRef": "F1"}),
    ("CONDITIONAL_CASES", {"callerRef": "F1"}),
    ("DECISIVE_FACT", {"callerRef": None}),
    ("DECISIVE_FACT", {"reason": " "}),
    ("DECISIVE_FACT", {"reason": "x" * 501}),
    ("UNKNOWN", {}),
])
def test_typed_wire_rejects_contradictory_shape(mode: str, change: dict[str, Any]) -> None:
    bound = catalog()
    with pytest.raises(ValidationError):
        TypedClarificationDecision.model_validate(payload(bound, mode) | change)


@pytest.mark.parametrize("field,value", [
    ("normalizedContext", {"program": "Invented program"}),
    ("inputQuote", "Invented caller fact"),
    ("answerableConditionally", True), ("required", False), ("missingSlots", []),
    ("release", None),
])
def test_typed_wire_cannot_author_facts_or_old_derived_fields(field: str, value: Any) -> None:
    bound = catalog()
    with pytest.raises(ValidationError):
        TypedClarificationDecision.model_validate(payload(bound) | {field: value})


@pytest.mark.parametrize("defect", ["catalog", "source", "caller", "stale_question"])
def test_compile_rejects_unknown_or_stale_bindings_without_substitution(defect: str) -> None:
    bound = catalog()
    value = payload(bound, "DECISIVE_FACT")
    question = QUESTION
    if defect == "catalog":
        value["catalogId"] = "0" * 64
    elif defect == "source":
        value["sourceRefs"] = [{"sourceRef": "S999"}]
    elif defect == "caller":
        value["callerRef"] = "F999"
    else:
        question = QUESTION.replace("không đạt", "đạt")
    with pytest.raises((ValueError, OutputConstraintError)):
        compile_payload(bound, value, question)


@pytest.mark.parametrize("change", [
    {"callerRef": "S1"}, {"sourceRefs": [{"sourceRef": "F1"}]},
    {"sourceRefs": [{"sourceRef": "S1", "quote": TEXT}]},
    {"sourceRefs": [{"sourceRef": "S1", "nodeId": "root"}]},
])
def test_caller_and_source_namespaces_cannot_be_mixed_or_authored(change: dict[str, Any]) -> None:
    bound = catalog()
    with pytest.raises(ValidationError):
        TypedClarificationDecision.model_validate(payload(bound, "DECISIVE_FACT") | change)


def test_compile_preserves_literal_negation_without_claiming_semantic_correctness() -> None:
    bound = catalog()
    value = payload(bound, "DECISIVE_FACT")
    value["reason"] = "Synthetic unsupported interpretation; provenance checks cannot judge it."
    result = compile_payload(bound, value)
    assert result.release.input_quote == QUESTION
    assert "không đạt" in result.release.input_quote
    assert result.release.reason == value["reason"]
    assert result.release.evidence_refs[0].quote == bound.entries[0].quote


def test_caller_spans_keep_short_question_literal_including_whitespace() -> None:
    question = "  Tôi không đạt.\nKhông giả định rằng tôi đã đạt.  "
    assert caller_spans(question) == {"F1": question}


def test_caller_spans_use_inclusive_500_character_whole_question_boundary() -> None:
    question = "Tôi không đạt " + "x" * (500 - len("Tôi không đạt "))
    assert len(question) == 500
    assert caller_spans(question) == {"F1": question}


def test_long_question_can_use_whole_sentence_boundaries_without_newlines() -> None:
    sentences = ["Không " + letter * 180 + "." for letter in "abc"]
    question = " ".join(sentences)
    assert len(question) > 500
    spans = caller_spans(question)
    assert set(spans.values()) == set(sentences)


def test_caller_spans_skip_oversize_sentence_instead_of_clipping_or_generating() -> None:
    oversized = "Không " + "x" * 510 + "."
    first = "Tôi không đạt điều kiện giả lập."
    last = "Tôi muốn biết quy định."
    question = first + "\n" + oversized + "\n" + last
    spans = caller_spans(question)
    assert list(spans) == [f"F{index}" for index in range(1, len(spans) + 1)]
    assert first in spans.values() and last in spans.values()
    assert all(value in question and 0 < len(value) <= 500 for value in spans.values())
    assert all("x" not in value for value in spans.values())
    assert caller_spans(oversized) == {}


def test_long_caller_fact_is_compiled_from_selected_whole_span_only() -> None:
    first = "Tôi không đạt điều kiện giả lập."
    question = first + "\n" + "x" * 510 + ".\nTôi hỏi quy định."
    bound = catalog(question)
    spans = caller_spans(question)
    reference = next(key for key, value in spans.items() if value == first)
    value = payload(bound, "DECISIVE_FACT") | {"callerRef": reference}
    assert compile_payload(bound, value, question).release.input_quote == first


def test_no_representable_caller_span_has_no_decisive_schema_or_fact_fallback() -> None:
    question = "x" * 501
    bound = catalog(question)
    assert caller_spans(question) == {}
    schema = typed_schema(bound, question)
    assert schema["properties"]["callerRef"] == {"type": "null"}
    assert "DECISIVE_FACT" not in schema["properties"]["mode"]["enum"]
    with pytest.raises((ValueError, OutputConstraintError)):
        compile_payload(bound, payload(bound, "DECISIVE_FACT"), question)
    result = compile_payload(bound, payload(bound, "CONDITIONAL_CASES"), question)
    assert result.release.input_quote is None


def test_duplicate_caller_text_is_literal_and_handles_reject_a_different_question() -> None:
    first = "Tôi không đạt điều kiện giả lập."
    question = first + "\n" + "x" * 510 + ".\n" + first
    bound = catalog(question)
    spans = caller_spans(question)
    assert list(spans.values()) == [first]
    value = payload(bound, "DECISIVE_FACT")
    assert compile_payload(bound, value, question).release.input_quote == first
    with pytest.raises((ValueError, OutputConstraintError)):
        compile_payload(bound, value, question.replace("không đạt", "đạt"))


def test_typed_compilation_keeps_source_snapshot_drift_guard() -> None:
    sources = Sources()
    bound = catalog(sources=sources)
    sources.metadata = sources.metadata.model_copy(update={"excerpt": "Changed rule."})
    with pytest.raises(OutputConstraintError):
        compile_payload(bound, payload(bound))


def test_typed_compilation_keeps_full_admitted_source_span_and_existing_byte_cap() -> None:
    text = "Synthetic full source " + "điều kiện; " * 250 + "ngoại lệ cuối cùng."
    assert len(text) > 2000 and len(text.encode("utf-8")) < 36000
    bound = catalog(text=text)
    full = next(row for row in bound.entries if row.quote == text)
    value = payload(bound) | {"sourceRefs": [{"sourceRef": full.source_ref}]}
    assert compile_payload(bound, value).release.evidence_refs[0].quote == text


def schema_nodes(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from schema_nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from schema_nodes(child)


def test_typed_schema_has_finite_request_bound_enums_without_unsupported_keywords() -> None:
    bound = catalog()
    schema = typed_schema(bound, QUESTION)
    assert schema["properties"]["catalogId"]["enum"] == [bound.catalog_id]
    nodes = list(schema_nodes(schema))
    assert all("contains" not in node and "uniqueItems" not in node for node in nodes)
    properties = [node["properties"] for node in nodes if "properties" in node]
    source_fields = [row["sourceRef"] for row in properties if "sourceRef" in row]
    assert source_fields
    assert all(field["enum"] == [entry.source_ref for entry in bound.entries]
               for field in source_fields)
    caller_nodes = list(schema_nodes(schema["properties"]["callerRef"]))
    assert any(node.get("enum") == list(caller_spans(QUESTION)) for node in caller_nodes)
    assert "normalizedContext" not in schema["properties"]


def test_typed_schema_rejects_a_question_not_bound_to_catalog() -> None:
    with pytest.raises((ValueError, OutputConstraintError)):
        typed_schema(catalog(), QUESTION + " Một câu hỏi khác.")
