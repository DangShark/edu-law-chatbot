"""Independent synthetic T121B contract tests; no providers or corpus mutations."""

import copy
import json
from dataclasses import FrozenInstanceError

import pytest
from edu_law_rag.providers.diagnostics import OutputConstraintError
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.clarification_grounding import SourceBoundClarificationDecision
from edu_law_rag.workflow.contracts import ContextSlot, QuestionContext
from edu_law_rag.workflow.source_reference_models import (
    CompiledSourceBoundClarificationDecision,
    ReferenceClarificationDecision,
)
from edu_law_rag.workflow.source_references import build_source_reference_catalog
from edu_law_rag.workflow.source_witness import bind_source_quote, find_quote_span
from pydantic import ValidationError

DOC = "synthetic-document"
TEXT = "Chương trình không chấp nhận giá trị dưới 1,60."
QUESTION = "Hãy xét riêng trường hợp tôi."


def metadata(node="root", text=TEXT, **updates):
    return CitationMetadata(
        node_id=node, document_id=DOC, document_number="SYNTHETIC",
        document_title="Synthetic source", hierarchy_path=("Synthetic", node),
        excerpt=text, canonical_path="data/main_data/canonical/synthetic.pdf",
        canonical_page_start=7, canonical_page_end=7,
    ).model_copy(update=updates)


def evidence(text=TEXT, **updates):
    return Evidence(
        node_id="root", document_id=DOC, text=text, hierarchy_path=("Synthetic", "root"),
        page_start=7, page_end=7, retrieval_methods=(RetrievalMethod.TREE,), score=1,
    ).model_copy(update=updates)


class Sources:
    def __init__(self, entries=None):
        self.entries = {"root": metadata()} if entries is None else entries

    def resolve(self, node):
        return self.entries[node]


def pending():
    return ClarificationDecision(
        required=True, missing_slots=(ContextSlot.PROGRAM,),
        question="Bạn học chương trình nào?",
    )


def catalog(shown=None, sources=None, **updates):
    arguments = {
        "question": QUESTION, "context": QuestionContext(), "pending": pending(),
        "evidence": (evidence(),) if shown is None else shown,
        "sources": Sources() if sources is None else sources,
    }
    return build_source_reference_catalog(**(arguments | updates))


def wire_payload(bound, *, required=True, source_ref=None):
    reference = source_ref or bound.entries[0].source_ref
    return {
        "catalogId": bound.catalog_id,
        "required": required, "missingSlots": ["PROGRAM"] if required else [],
        "question": "Bạn học chương trình nào?" if required else None,
        "normalizedContext": {}, "answerableConditionally": False,
        "requirements": [{"slot": "PROGRAM", "sourceRef": reference,
                          "reason": "Synthetic requirement."}] if required else [],
        "release": None if required else {
            "kind": "IRRELEVANT_PENDING", "reason": "Synthetic pending is irrelevant.",
            "inputQuote": None, "evidenceRefs": [{"sourceRef": reference}],
        },
    }


def compile_wire(bound, value=None):
    wire = ReferenceClarificationDecision.model_validate(
        wire_payload(bound) if value is None else value,
    )
    return bound.materialize(wire)


def assert_guarded_entries(bound, shown, sources):
    assert bound.entries
    for entry in bound.entries:
        witness = bind_source_quote(
            entry.evidence_id, entry.node_id, entry.quote, shown, sources,
        )
        assert witness.canonical is not None
        assert witness.canonical.text == entry.quote
        assert find_quote_span(witness.presented.text, entry.quote) is not None


def test_catalog_is_deterministic_local_and_deduplicated_without_merging_sources():
    shown = (evidence(), evidence(node_id="second"))
    sources = Sources({"root": metadata(), "second": metadata("second")})
    first = catalog(shown, sources)
    second = catalog(shown, sources)
    assert first.catalog_id == second.catalog_id
    assert first.payload() == second.payload()
    assert isinstance(first.entries, tuple)
    assert [entry.source_ref for entry in first.entries] == [
        f"S{index}" for index in range(1, len(first.entries) + 1)
    ]
    identities = [(row.evidence_id, row.node_id, row.quote) for row in first.entries]
    assert len(identities) == len(set(identities))
    assert {row.evidence_id for row in first.entries} == {"E1", "E2"}
    assert {row.node_id for row in first.entries} == {"root", "second"}
    assert_guarded_entries(first, shown, sources)


def test_greedy_counterexample_retains_independently_guard_admitted_fragment():
    canonical = "A B C X A B D"
    shown = (evidence("A B D X A B C"),)
    sources = Sources({"root": metadata(
        text=canonical, source_fragments=("A B C", "X", "A B D"),
    )})
    assert bind_source_quote("E1", "root", "A B D", shown, sources).canonical is not None
    bound = catalog(shown, sources)
    for fragment in ("A B C", "X", "A B D"):
        assert any(find_quote_span(row.quote, fragment) for row in bound.entries), fragment
    assert_guarded_entries(bound, shown, sources)


@pytest.mark.parametrize("selected", ["A B C X A B D", "X A B D A B C", "A B D X A B C"])
def test_repeated_reordered_source_fragments_have_sound_visible_handles(selected):
    fragments = ("A B C", "X", "A B D")
    shown = (evidence(selected),)
    sources = Sources({"root": metadata(text="A B C X A B D", source_fragments=fragments)})
    bound = catalog(shown, sources)
    for fragment in fragments:
        assert any(find_quote_span(row.quote, fragment) for row in bound.entries), fragment
    assert_guarded_entries(bound, shown, sources)


def test_catalog_uses_legacy_aggregate_frame_not_intrinsic_only_resolver():
    class AggregatedSources(Sources):
        def resolve_own(self, node):
            return metadata(node, "Root title.")

    text = "Root title.\nSelected child rule."
    shown = (evidence(text),)
    sources = AggregatedSources({"root": metadata(
        text=text, source_fragments=("Root title.", "Selected child rule."),
    )})
    assert bind_source_quote("E1", "root", "Selected child rule.", shown, sources)
    bound = catalog(shown, sources)
    assert any(find_quote_span(row.quote, "Selected child rule.") for row in bound.entries)
    assert_guarded_entries(bound, shown, sources)


def test_hidden_canonical_neighbors_never_enter_the_catalog():
    shown = (evidence("Visible middle."),)
    sources = Sources({"root": metadata(
        text="Hidden earlier condition. Visible middle. Hidden later exception.",
        source_fragments=("Hidden earlier condition.", "Visible middle.",
                          "Hidden later exception."),
    )})
    bound = catalog(shown, sources)
    assert "Visible middle." in [row.quote for row in bound.entries]
    assert not any("Hidden" in row.quote for row in bound.entries)
    assert_guarded_entries(bound, shown, sources)


@pytest.mark.parametrize("defect", ["node", "document", "page", "hidden", "numeral", "absent"])
def test_invalid_covered_secondary_metadata_cannot_advertise_a_handle(defect):
    shown = (evidence("Root title.\nChild threshold 1,60.", covered_node_ids=("child",)),)
    child = metadata("child", "Child threshold 1,60.")
    changes = {
        "node": {"node_id": "foreign-node"},
        "document": {"document_id": "foreign-document"},
        "page": {"canonical_page_start": 8, "canonical_page_end": 8},
        "hidden": {"excerpt": "Hidden rule."},
        "numeral": {"excerpt": "Child threshold 1,06."},
    }
    sources = Sources({"root": metadata(text="Root title.\nChild threshold 1,60.")})
    if defect != "absent":
        sources.entries["child"] = child.model_copy(update=changes[defect])
    bound = catalog(shown, sources)
    assert not any(row.node_id == "child" for row in bound.entries)
    assert_guarded_entries(bound, shown, sources)


@pytest.mark.parametrize("defect", ["node", "document", "page", "numeral"])
def test_invalid_primary_source_fails_closed_without_claiming_missing_legal_rules(defect):
    updates = {
        "node": {"node_id": "foreign-node"},
        "document": {"document_id": "foreign-document"},
        "page": {"canonical_page_start": 8, "canonical_page_end": 8},
        "numeral": {"excerpt": TEXT.replace("1,60", "1,06")},
    }
    with pytest.raises(OutputConstraintError):
        catalog(sources=Sources({"root": metadata(**updates[defect])}))


def test_empty_catalog_is_a_controlled_technical_error():
    with pytest.raises(OutputConstraintError):
        catalog((), Sources({}))


@pytest.mark.parametrize("required", [True, False])
def test_full_long_span_is_materialized_without_cropping_and_legacy_cap_is_unchanged(required):
    text = "Ngưỡng giả lập " + "điều kiện nguyên văn; " * 150 + "ngoại lệ cuối cùng."
    assert len(text) > 2000 and len(text.encode("utf-8")) < 36000
    shown = (evidence(text),)
    sources = Sources({"root": metadata(text=text)})
    bound = catalog(shown, sources)
    full = next(row for row in bound.entries if row.quote == text)
    value = wire_payload(bound, required=required, source_ref=full.source_ref)
    compiled = compile_wire(bound, value)
    assert isinstance(compiled, CompiledSourceBoundClarificationDecision)
    assert isinstance(compiled, SourceBoundClarificationDecision)
    ref = compiled.requirements[0] if required else compiled.release.evidence_refs[0]
    assert ref.quote == text
    compiled.validate_evidence(shown, sources=sources)
    assert compiled.source_witnesses[0].canonical.text == text
    with pytest.raises(ValidationError):
        SourceBoundClarificationDecision.model_validate(compiled.model_dump(by_alias=True))


@pytest.mark.parametrize("extra_spaces", [0, 1])
def test_materialized_quote_bound_accepts_actual_utf8_bytes_up_to_36000(extra_spaces):
    canonical = "A" + "\u2003" * 11999 + " " * extra_spaces + "B"
    assert len(canonical.encode("utf-8")) == 35999 + extra_spaces
    bound = catalog((evidence("A B"),), Sources({"root": metadata(text=canonical)}))
    row = next(row for row in bound.entries if row.quote == canonical)
    compiled = compile_wire(bound, wire_payload(bound, source_ref=row.source_ref))
    assert compiled.requirements[0].quote == canonical


def test_raw_canonical_whitespace_over_utf8_bound_fails_not_drop_or_crop():
    canonical = "A" + "\u2003" * 12000 + "B"
    assert len(canonical) < 36000 < len(canonical.encode("utf-8"))
    shown = (evidence("A B"),)
    sources = Sources({"root": metadata(text=canonical)})
    assert bind_source_quote("E1", "root", "A B", shown, sources).canonical.text == canonical
    with pytest.raises(OutputConstraintError):
        catalog(shown, sources)


@pytest.mark.parametrize("gap", ["\r\n  ", "\t", "\u00a0", "\u2003"],
                         ids=["crlf", "tab", "nbsp", "em-space"])
def test_unicode_whitespace_materializes_exact_canonical_text_not_normalized_copy(gap):
    canonical = "Giá trị" + gap + "1,60; không được thay số."
    shown = (evidence("Giá trị 1,60; không được thay số."),)
    sources = Sources({"root": metadata(text=canonical)})
    bound = catalog(shown, sources)
    full = next(row for row in bound.entries if row.quote == canonical)
    compiled = compile_wire(bound, wire_payload(bound, source_ref=full.source_ref))
    assert compiled.requirements[0].quote == canonical
    assert_guarded_entries(bound, shown, sources)


@pytest.mark.parametrize("axis", ["question", "context", "pending", "evidence", "metadata"])
def test_catalog_identity_is_bound_to_every_request_and_source_axis(axis):
    text = "First rule. Second rule."
    sources = Sources({"root": metadata(text=text)})
    original = catalog((evidence("First rule."),), sources)
    updates = {}
    if axis == "question":
        updates["question"] = QUESTION + " Một yêu cầu khác."
    elif axis == "context":
        updates["context"] = QuestionContext(period="Synthetic period")
    elif axis == "pending":
        updates["pending"] = pending().model_copy(update={"question": "Câu hỏi pending khác?"})
    elif axis == "evidence":
        updates["evidence"] = (evidence("Second rule."),)
    else:
        sources = Sources({"root": metadata(text=text, document_title="Changed title")})
    changed = catalog((evidence("First rule."),), sources, **updates)
    assert changed.catalog_id != original.catalog_id
    with pytest.raises(OutputConstraintError):
        changed.materialize(ReferenceClarificationDecision.model_validate(wire_payload(original)))


@pytest.mark.parametrize("required", [True, False])
def test_unknown_source_alias_is_a_controlled_error_not_keyerror(required):
    bound = catalog()
    value = wire_payload(bound, required=required, source_ref="S999")
    with pytest.raises(OutputConstraintError):
        compile_wire(bound, value)


@pytest.mark.parametrize("axis", ["excerpt", "document_title", "canonical_page_end"])
def test_resolver_drift_is_rejected_by_snapshot_validation_and_materialization(axis):
    sources = Sources()
    bound = catalog(sources=sources)
    changes = {"excerpt": "Changed source.", "document_title": "Changed title",
               "canonical_page_end": 8}
    sources.entries["root"] = metadata(**{axis: changes[axis]})
    with pytest.raises(OutputConstraintError):
        bound.validate_sources()
    with pytest.raises(OutputConstraintError):
        compile_wire(bound)


def test_catalog_entries_and_identity_are_immutable_and_payload_is_detached():
    bound = catalog()
    before = copy.deepcopy(bound.payload())
    immutable_errors = (FrozenInstanceError, AttributeError, TypeError, ValidationError)
    with pytest.raises(immutable_errors):
        bound.catalog_id = "tampered"
    with pytest.raises(immutable_errors):
        bound.entries[0].quote = "tampered"
    exported = bound.payload()
    exported.clear()
    assert bound.payload() == before
    assert bound.validate_sources() is None


def test_build_and_materialize_leave_canonical_legal_text_and_evidence_unchanged():
    shown = (evidence(),)
    sources = Sources()
    before_evidence = tuple(row.model_dump() for row in shown)
    before_sources = {node: row.model_dump() for node, row in sources.entries.items()}
    bound = catalog(shown, sources)
    wire = wire_payload(bound)
    before_wire = copy.deepcopy(wire)
    compile_wire(bound, wire)
    assert tuple(row.model_dump() for row in shown) == before_evidence
    assert {node: row.model_dump() for node, row in sources.entries.items()} == before_sources
    assert wire == before_wire
    assert TEXT in json.dumps(bound.payload(), ensure_ascii=False)


@pytest.mark.parametrize("field,value", [
    ("quote", TEXT), ("nodeId", "root"), ("documentId", DOC), ("canonicalPage", 7),
])
def test_wire_does_not_accept_model_owned_source_coordinates_or_quotes(field, value):
    bound = catalog()
    payload = wire_payload(bound)
    payload["requirements"][0][field] = value
    with pytest.raises(ValidationError):
        ReferenceClarificationDecision.model_validate(payload)


@pytest.mark.parametrize("defect", [
    "missing_catalog", "seven_requirements", "four_refs", "long_reason", "long_input_quote",
    "unknown_slot", "required_conditional", "required_release", "missing_requirement",
    "release_conditionality", "decisive_without_fact", "duplicate_slot",
])
def test_reference_wire_preserves_legacy_shape_cardinalities_and_release_constraints(defect):
    bound = catalog()
    payload = wire_payload(bound)
    if defect == "missing_catalog":
        del payload["catalogId"]
    elif defect == "seven_requirements":
        payload["requirements"] *= 7
    elif defect == "four_refs":
        payload = wire_payload(bound, required=False)
        payload["release"]["evidenceRefs"] *= 4
    elif defect == "long_reason":
        payload["requirements"][0]["reason"] = "x" * 501
    elif defect == "long_input_quote":
        payload = wire_payload(bound, required=False)
        payload["release"].update(kind="DECISIVE_FACT", inputQuote="x" * 501)
    elif defect == "unknown_slot":
        payload["missingSlots"] = ["GPA"]
        payload["requirements"][0]["slot"] = "GPA"
    elif defect == "required_conditional":
        payload["answerableConditionally"] = True
    elif defect == "required_release":
        payload["release"] = wire_payload(bound, required=False)["release"]
    elif defect == "missing_requirement":
        payload["requirements"] = []
    elif defect == "release_conditionality":
        payload = wire_payload(bound, required=False)
        payload["release"]["kind"] = "CONDITIONAL_CASES"
    elif defect == "decisive_without_fact":
        payload = wire_payload(bound, required=False)
        payload["release"]["kind"] = "DECISIVE_FACT"
    else:
        payload["missingSlots"] *= 2
    with pytest.raises(ValidationError):
        ReferenceClarificationDecision.model_validate(payload)


@pytest.mark.parametrize("defect", [
    "missing_requirement", "required_conditional", "required_release",
])
def test_compiled_model_runs_inherited_validators_on_normal_validation(defect):
    bound = catalog()
    compiled = compile_wire(bound)
    value = compiled.model_dump(by_alias=True)
    if defect == "missing_requirement":
        value["requirements"] = []
    elif defect == "required_conditional":
        value["answerableConditionally"] = True
    else:
        value["release"] = compile_wire(
            bound, wire_payload(bound, required=False),
        ).model_dump(by_alias=True)["release"]
    with pytest.raises(ValidationError):
        CompiledSourceBoundClarificationDecision.model_validate(value)


def test_compiled_source_binding_remains_literal_provenance_not_semantic_certification():
    bound = catalog()
    value = wire_payload(bound, required=False)
    value["release"]["reason"] = "Synthetic unsupported legal conclusion."
    compiled = compile_wire(bound, value)
    assert compiled.release.reason == value["release"]["reason"]
    assert not hasattr(compiled, "semantic_supported")
    assert "sourceWitnesses" not in compiled.model_dump(by_alias=True)
    with pytest.raises(OutputConstraintError):
        compiled.validate_evidence((evidence(TEXT.replace("1,60", "1,06")),), sources=Sources())
