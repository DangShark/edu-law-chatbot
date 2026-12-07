"""Opt-in coverage bookkeeping belongs to the server, not the generator LLM."""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from edu_law_rag.providers.chat import ChatMessage, ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.telemetry import capture_workflow_telemetry
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.document_coverage import (
    AnsweredDocumentDeclaration,
    InsufficientDocumentDeclaration,
    derive_document_coverage,
)
from edu_law_rag.workflow.grounded import GroundedGenerator, QuestionPart
from edu_law_rag.workflow.verification import CitationVerifier

DOCUMENTS = ("synthetic-source-alpha", "synthetic-source-beta")


class Sources:
    def __init__(self, *, mismatched_owner: bool = False) -> None:
        self.mismatched_owner = mismatched_owner

    def resolve(self, node_id: str) -> CitationMetadata:
        index = int(node_id.removeprefix("node-"))
        document = DOCUMENTS[1 - index] if self.mismatched_owner else DOCUMENTS[index]
        return CitationMetadata(
            node_id=node_id,
            document_id=document,
            document_number=f"Synthetic-{index}",
            document_title="Synthetic source",
            hierarchy_path=("Section", "Rule"),
            excerpt=f"Synthetic rule {index}.",
            canonical_path=f"synthetic-source-{index}.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


class CaptureProvider(FakeJsonChatProvider):
    def __init__(self, responses: Sequence[str]) -> None:
        super().__init__(model="offline", responses=responses)
        self.schemas: list[dict[str, Any] | None] = []

    async def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.schemas.append(current_output_schema())
        return await super().complete_json(messages)


def evidence() -> tuple[Evidence, ...]:
    return tuple(
        Evidence(
            node_id=f"node-{index}", document_id=document,
            text=f"Synthetic rule {index}.", hierarchy_path=("Section", "Rule"),
            page_start=1, page_end=1,
            retrieval_methods=(RetrievalMethod.DENSE,), score=1,
        )
        for index, document in enumerate(DOCUMENTS)
    )


def claim(*indices: int) -> dict[str, Any]:
    return {
        "text": "A conclusion supported by the selected synthetic source.",
        "references": [
            {"evidenceId": f"E{index + 1}", "nodeId": f"node-{index}"}
            for index in indices
        ],
    }


def coverage(status: str = "ANSWERED") -> dict[str, Any]:
    return {
        "status": status,
        "missingInformation": "The requested source is absent."
        if status == "INSUFFICIENT_EVIDENCE" else None,
    }


def payload(
    claims: list[dict[str, Any]], entries: dict[str, Any] | None,
    *, sections: list[dict[str, Any]] | None = None,
) -> str:
    value: dict[str, Any] = {
        "sections": sections or [{
            "questionId": "Q1", "status": "ANSWERED", "claims": claims,
            "missingInformation": None,
        }],
    }
    if entries is not None:
        value["documentCoverage"] = entries
    return json.dumps(value)


def generate(
    provider: CaptureProvider, *, attempts: int = 1,
    document_ids: tuple[str, ...] = DOCUMENTS,
    sources: Sources | None = None,
    parts: tuple[QuestionPart, ...] = (),
):
    return asyncio.run(
        GroundedGenerator(
            provider, sources or Sources(), max_response_attempts=attempts,
            server_owned_document_coverage=True,
        ).generate(
            "Compare the requested synthetic rules.", QuestionContext(), evidence(),
            required_document_ids=document_ids, question_parts=parts,
        )
    )


def test_opt_in_schema_has_status_only_coverage_and_no_public_bookkeeping() -> None:
    provider = CaptureProvider((payload(
        [claim(0), claim(1)], {document: coverage() for document in DOCUMENTS},
    ),))

    draft = generate(provider)

    assert len(provider.calls) == 1
    schema = provider.schemas[0]
    assert schema is not None
    assert "claimIndices" not in json.dumps(schema)
    requirement = schema["properties"]["documentCoverage"]
    assert requirement["additionalProperties"] is False
    assert set(requirement["required"]) == set(DOCUMENTS)
    assert set(requirement["properties"]) == set(DOCUMENTS)
    assert {citation.document_id for citation in draft.citations} == set(DOCUMENTS)
    assert [ref.node_id for item in draft.claims for ref in item.references] == [
        "node-0", "node-1",
    ]
    serialized = draft.model_dump(mode="json", by_alias=True)
    assert "documentCoverage" not in serialized
    assert "claimIndices" not in json.dumps(serialized)
    assert current_output_schema() is None


def test_combined_claim_can_cover_both_documents_from_actual_citations() -> None:
    provider = CaptureProvider((payload(
        [claim(0, 1)], {document: coverage("CONDITIONAL") for document in DOCUMENTS},
    ),))

    draft = generate(provider)

    assert len(draft.claims) == 1
    assert {citation.document_id for citation in draft.citations} == set(DOCUMENTS)


# F65.3 (user 07/12/2026): a declared status that disagrees with the resolved citations is no
# longer a rejection (see test_declared_status_follows_the_citations); malformed declarations are.
@pytest.mark.parametrize("mutation", (
    "missing-document", "extra-document", "missing-coverage", "extra-claim-indices",
    "answered-with-missing-information", "insufficient-without-missing-information",
))
def test_status_only_coverage_is_not_an_unchecked_declaration(mutation: str) -> None:
    entries: dict[str, Any] | None = {document: coverage() for document in DOCUMENTS}
    claims = [claim(0), claim(1)]
    assert entries is not None
    if mutation == "missing-document":
        del entries[DOCUMENTS[0]]
    elif mutation == "extra-document":
        entries["unrequested-source"] = coverage()
    elif mutation == "missing-coverage":
        entries = None
    elif mutation in {
        "answered-without-own-citation", "conditional-without-own-citation",
    }:
        claims = [claim(1)]
        if mutation.startswith("conditional"):
            entries[DOCUMENTS[0]] = coverage("CONDITIONAL")
    elif mutation == "insufficient-despite-own-citation":
        entries[DOCUMENTS[0]] = coverage("INSUFFICIENT_EVIDENCE")
    elif mutation == "extra-claim-indices":
        entries[DOCUMENTS[0]]["claimIndices"] = [0]
    elif mutation == "answered-with-missing-information":
        entries[DOCUMENTS[0]]["missingInformation"] = "Not allowed for ANSWERED."
    else:
        entries[DOCUMENTS[0]] = coverage("INSUFFICIENT_EVIDENCE")
        entries[DOCUMENTS[0]]["missingInformation"] = None
        claims = [claim(1)]
    provider = CaptureProvider((payload(claims, entries),))

    with pytest.raises(ProviderResponseError):
        generate(provider)


@pytest.mark.parametrize("declared", ("ANSWERED", "CONDITIONAL"))
def test_declared_status_follows_the_citations(declared: str) -> None:
    """F65.3: a document declared answered that no claim cites is recorded as insufficient (no
    citation is added), and the verifier still reports it before any model call."""
    provider = CaptureProvider((payload([claim(1)], {
        DOCUMENTS[0]: coverage(declared), DOCUMENTS[1]: coverage(),
    }),))

    draft = generate(provider)
    verifier_provider = FakeJsonChatProvider(model="offline", responses=())
    result = asyncio.run(CitationVerifier(verifier_provider, Sources()).verify(
        "Compare the requested synthetic rules.", QuestionContext(), evidence(), draft,
        required_document_ids=DOCUMENTS,
    ))

    assert {citation.document_id for citation in draft.citations} == {DOCUMENTS[1]}
    assert result.status == "FAIL"
    assert f"MISSING_DOCUMENT_COVERAGE:{DOCUMENTS[0]}" in result.issues
    assert not verifier_provider.calls
    derived = derive_document_coverage(
        {DOCUMENTS[0]: AnsweredDocumentDeclaration(status=declared, missing_information=None),
         DOCUMENTS[1]: AnsweredDocumentDeclaration(status="ANSWERED", missing_information=None)},
        DOCUMENTS, [{DOCUMENTS[1]}])
    assert derived[DOCUMENTS[0]].status == "INSUFFICIENT_EVIDENCE"
    assert derived[DOCUMENTS[0]].claim_indices == ()
    assert derived[DOCUMENTS[1]].claim_indices == (0,)


def test_a_cited_document_declared_insufficient_is_answered() -> None:
    entries = {document: coverage() for document in DOCUMENTS}
    entries[DOCUMENTS[0]] = coverage("INSUFFICIENT_EVIDENCE")
    provider = CaptureProvider((payload([claim(0), claim(1)], entries),))

    draft = generate(provider)

    assert {citation.document_id for citation in draft.citations} == set(DOCUMENTS)
    derived = derive_document_coverage(
        {DOCUMENTS[0]: InsufficientDocumentDeclaration(
            status="INSUFFICIENT_EVIDENCE", missing_information="declared missing"),
         DOCUMENTS[1]: AnsweredDocumentDeclaration(status="ANSWERED", missing_information=None)},
        DOCUMENTS, [{DOCUMENTS[0]}, {DOCUMENTS[1]}])
    assert derived[DOCUMENTS[0]].status == "ANSWERED"
    assert derived[DOCUMENTS[0]].claim_indices == (0,)


def test_uncited_document_can_be_insufficient_without_fabricating_coverage() -> None:
    provider = CaptureProvider((payload([claim(1)], {
        DOCUMENTS[0]: coverage("INSUFFICIENT_EVIDENCE"), DOCUMENTS[1]: coverage(),
    }),))

    draft = generate(provider)
    verifier_provider = FakeJsonChatProvider(model="offline", responses=())
    result = asyncio.run(CitationVerifier(verifier_provider, Sources()).verify(
        "Compare the requested synthetic rules.", QuestionContext(), evidence(), draft,
        required_document_ids=DOCUMENTS,
    ))

    assert {citation.document_id for citation in draft.citations} == {DOCUMENTS[1]}
    assert result.status == "FAIL"
    assert f"MISSING_DOCUMENT_COVERAGE:{DOCUMENTS[0]}" in result.issues
    assert not verifier_provider.calls


def test_missing_document_correction_keeps_same_input_and_does_not_fill_it_locally() -> None:
    incomplete = payload([claim(1)], {DOCUMENTS[1]: coverage()})
    complete = payload([claim(0), claim(1)], {
        document: coverage() for document in DOCUMENTS
    })
    provider = CaptureProvider((incomplete, complete))

    draft = generate(provider, attempts=2)

    assert len(provider.calls) == 2
    assert provider.calls[0][1].content == provider.calls[1][1].content
    assert len(draft.citations) == 2
    assert "claimIndices" not in json.dumps(provider.schemas)


@pytest.mark.parametrize("invalid", ("uncovered-node", "mismatched-source-owner"))
def test_invalid_citation_fails_before_coverage_and_is_never_retried(invalid: str) -> None:
    claims = [claim(0), claim(1)]
    if invalid == "uncovered-node":
        claims[1]["references"][0]["evidenceId"] = "E1"
    provider = CaptureProvider((payload(claims, {
        document: coverage() for document in DOCUMENTS
    }),))

    with pytest.raises(ProviderResponseError, match=(
        "uncovered node" if invalid == "uncovered-node" else "mismatched source metadata"
    )):
        generate(
            provider, attempts=2,
            sources=Sources(mismatched_owner=invalid == "mismatched-source-owner"),
        )

    assert len(provider.calls) == 1


@pytest.mark.parametrize("question_ids", (("Q1", "Q2"), ("Q2", "Q1")))
def test_server_owned_links_do_not_relax_exact_question_order(
    question_ids: tuple[str, str],
) -> None:
    sections = [{
        "questionId": question_id, "status": "ANSWERED",
        "claims": [claim(index)], "missingInformation": None,
    } for index, question_id in enumerate(question_ids)]
    provider = CaptureProvider((payload([], {
        document: coverage() for document in DOCUMENTS
    }, sections=sections),))
    parts = (
        QuestionPart(question_id="Q1", question="What is the first rule?"),
        QuestionPart(question_id="Q2", question="What is the second rule?"),
    )

    if question_ids != ("Q1", "Q2"):
        with pytest.raises(ProviderResponseError):
            generate(provider, parts=parts)
    else:
        draft = generate(provider, parts=parts)
        assert tuple(section.question_id for section in draft.sections) == question_ids
        assert len(draft.claims) == len(draft.citations) == 2


def test_opt_in_single_document_preserves_existing_wire_contract() -> None:
    provider = CaptureProvider((payload([claim(0)], None),))

    draft = generate(provider, document_ids=(DOCUMENTS[0],))

    assert len(draft.claims) == 1
    schema = provider.schemas[0]
    assert schema is not None and "documentCoverage" not in schema["required"]


@pytest.mark.parametrize("explicit_disabled", (False, True))
def test_experiment_does_not_replace_default_legacy_contract(explicit_disabled: bool) -> None:
    entries = {
        document: {**coverage(), "claimIndices": [index]}
        for index, document in enumerate(DOCUMENTS)
    }
    provider = CaptureProvider((payload([claim(0), claim(1)], entries),))
    options = {"server_owned_document_coverage": False} if explicit_disabled else {}

    draft = asyncio.run(GroundedGenerator(
        provider, Sources(), max_response_attempts=1, **options,
    ).generate(
        "Compare the requested synthetic rules.", QuestionContext(), evidence(),
        required_document_ids=DOCUMENTS,
    ))

    assert len(draft.citations) == 2
    assert "claimIndices" in json.dumps(provider.schemas[0])


ABSTAINED = [{"questionId": "Q1", "status": "INSUFFICIENT_EVIDENCE", "claims": [],
              "missingInformation": "No selected source states the limit."}]


@pytest.mark.parametrize("server_owned", (True, False))
def test_an_abstaining_draft_is_not_an_error_when_coverage_says_answered(
    server_owned: bool,
) -> None:
    # T163F F8b (bench-039/043): sections abstain, documentCoverage contradicts them.
    entries = {document: coverage() if server_owned else {**coverage(), "claimIndices": [0]}
               for document in DOCUMENTS}
    provider = CaptureProvider((payload([], entries, sections=ABSTAINED),))
    draft = asyncio.run(GroundedGenerator(
        provider, Sources(), max_response_attempts=1,
        server_owned_document_coverage=server_owned,
    ).generate("Compare the requested synthetic rules.", QuestionContext(), evidence(),
               required_document_ids=DOCUMENTS))
    assert draft.claims == () and draft.citations == ()
    assert draft.sections[0].status.value == "INSUFFICIENT_EVIDENCE"


def test_an_abstaining_draft_still_names_every_requested_document() -> None:
    provider = CaptureProvider((payload([], {DOCUMENTS[0]: coverage()}, sections=ABSTAINED),))
    with pytest.raises(ProviderResponseError):
        generate(provider)


def test_derived_links_use_flattened_zero_based_claim_order_for_arbitrary_documents() -> None:
    documents = ("arbitrary-left", "arbitrary-right", "arbitrary-absent")
    declarations = {
        documents[0]: AnsweredDocumentDeclaration(status="ANSWERED", missing_information=None),
        documents[1]: AnsweredDocumentDeclaration(status="CONDITIONAL", missing_information=None),
        documents[2]: InsufficientDocumentDeclaration(
            status="INSUFFICIENT_EVIDENCE", missing_information="No selected source.",
        ),
    }
    # The server receives canonical document sets after resolving references,
    # flattened across sections. Duplicate references collapse to one owner.
    owners = [
        {documents[0]}, {documents[1]}, {documents[0], documents[1]},
        set([documents[1], documents[1]]),
    ]

    derived = derive_document_coverage(declarations, documents, owners)

    assert derived[documents[0]].claim_indices == (0, 2)
    assert derived[documents[1]].claim_indices == (1, 2, 3)
    assert derived[documents[1]].status == "CONDITIONAL"
    assert derived[documents[2]].claim_indices == ()
    assert derived[documents[2]].missing_information == "No selected source."
    assert tuple(derived) == documents


def test_all_insufficient_declarations_with_no_claims_derive_only_empty_links() -> None:
    declarations = {
        document: InsufficientDocumentDeclaration(
            status="INSUFFICIENT_EVIDENCE", missing_information="Missing source.",
        ) for document in DOCUMENTS
    }

    derived = derive_document_coverage(declarations, DOCUMENTS, [])

    assert all(entry.claim_indices == () for entry in derived.values())
    assert all(entry.status == "INSUFFICIENT_EVIDENCE" for entry in derived.values())


def test_duplicate_references_never_create_duplicate_citations_or_coverage_indices() -> None:
    repeated = claim(0, 0, 1, 1)
    provider = CaptureProvider((payload(
        [repeated], {document: coverage() for document in DOCUMENTS},
    ),))

    draft = generate(provider)
    owners = [{citation.document_id for citation in draft.citations}]
    declarations = {
        document: AnsweredDocumentDeclaration(status="ANSWERED", missing_information=None)
        for document in DOCUMENTS
    }
    derived = derive_document_coverage(declarations, DOCUMENTS, owners)

    assert len(draft.citations) == 2
    assert all(entry.claim_indices == (0,) for entry in derived.values())


def test_semantic_coverage_mismatch_is_classified_as_schema_with_static_path() -> None:
    # A declaration that leaves out a requested document (F65.3: a status mismatch no longer is).
    provider = CaptureProvider((payload(
        [claim(0), claim(1)], {DOCUMENTS[1]: coverage()},
    ),))

    with capture_workflow_telemetry() as telemetry, pytest.raises(ProviderResponseError):
        generate(provider)

    assert len(telemetry.output_attempts) == 1
    assert telemetry.output_attempts[0].error_code == "INVALID_SCHEMA"
    assert telemetry.output_attempts[0].field_paths == ("documentCoverage",)


def test_model_owned_extra_document_key_never_leaks_into_diagnostics_or_correction() -> None:
    private_marker = "UNTRUSTED-PRIVATE-DOCUMENT-KEY"
    entries = {document: coverage() for document in DOCUMENTS}
    entries[private_marker] = coverage()
    invalid = payload([claim(0), claim(1)], entries)
    provider = CaptureProvider((invalid, invalid))

    with capture_workflow_telemetry() as telemetry, pytest.raises(ProviderResponseError):
        generate(provider, attempts=2)

    assert len(provider.calls) == 2
    assert all(attempt.error_code == "INVALID_SCHEMA" for attempt in telemetry.output_attempts)
    assert all(
        attempt.field_paths == ("documentCoverage",) for attempt in telemetry.output_attempts
    )
    assert private_marker not in repr(telemetry)
    assert private_marker not in provider.calls[1][0].content
