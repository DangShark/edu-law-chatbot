"""Typed generation coverage for requested regulations, independent of wording."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from edu_law_rag.providers.chat import ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.diagnostics import OutputShapeError
from edu_law_rag.retrieval.contracts import ContractModel


class AnsweredDocumentCoverage(ContractModel):
    status: Literal["ANSWERED", "CONDITIONAL"]
    claim_indices: tuple[Annotated[int, Field(ge=0, strict=True)], ...] = Field(
        min_length=1, max_length=80
    )
    missing_information: None

    @model_validator(mode="after")
    def validate_status(self) -> AnsweredDocumentCoverage:
        if len(set(self.claim_indices)) != len(self.claim_indices):
            raise ValueError("document claim indices must be unique")
        return self


class InsufficientDocumentCoverage(ContractModel):
    status: Literal["INSUFFICIENT_EVIDENCE"]
    claim_indices: tuple[Annotated[int, Field(ge=0, strict=True)], ...] = Field(max_length=0)
    missing_information: str = Field(min_length=1, max_length=500)


DocumentCoverage = AnsweredDocumentCoverage | InsufficientDocumentCoverage


class AnsweredDocumentDeclaration(ContractModel):
    status: Literal["ANSWERED", "CONDITIONAL"]
    missing_information: None


class InsufficientDocumentDeclaration(ContractModel):
    status: Literal["INSUFFICIENT_EVIDENCE"]
    missing_information: str = Field(min_length=1, max_length=500)


DocumentDeclaration = AnsweredDocumentDeclaration | InsufficientDocumentDeclaration

# F65.3: the reason recorded for a document the model declared answered but no claim cites.
NO_OWN_CLAIM = "Không có nhận định nào trong câu trả lời trích văn bản này."


class DocumentDeclarationError(OutputShapeError):
    """Rejected declared status, not an invitation to fabricate missing citations."""

    def __init__(self, document_ids: Sequence[str]) -> None:
        super().__init__(field_path="documentCoverage")
        ProviderResponseError.__init__(
            self,
            "documentCoverage declarations must match requested documents and "
            "their own validated citations: " + ", ".join(document_ids),
            code=ProviderResponseCode.INVALID_JSON,
        )


class DocumentCoverageError(OutputShapeError):
    """Safe local feedback containing only caller-owned requested document IDs."""

    def __init__(self, document_ids: Sequence[str]) -> None:
        super().__init__(field_path="documentCoverage.claimIndices")
        ProviderResponseError.__init__(
            self,
            "documentCoverage must use unique existing zero-based claimIndices "
            "for each document's own valid cited claims, or explicit genuine "
            "insufficiency: " + ", ".join(document_ids),
            code=ProviderResponseCode.INVALID_JSON,
        )


def document_coverage_schema(
    document_ids: Sequence[str], *, server_owned: bool = False,
) -> dict[str, Any]:
    answered = "AnsweredDocumentDeclaration" if server_owned else "AnsweredDocumentCoverage"
    insufficient = (
        "InsufficientDocumentDeclaration" if server_owned else "InsufficientDocumentCoverage"
    )
    return {
        "type": "object",
        "properties": {
            document: {"anyOf": [
                {"$ref": f"#/$defs/{answered}"},
                {"$ref": f"#/$defs/{insufficient}"},
            ]} for document in document_ids
        },
        "required": list(document_ids),
        "additionalProperties": False,
    }


def derive_document_coverage(
    declarations: Mapping[str, DocumentDeclaration],
    document_ids: Sequence[str],
    claim_documents: Sequence[set[str]],
) -> dict[str, DocumentCoverage]:
    """Derive bookkeeping only from resolved citations, never from model indices.

    Caller must resolve citation ownership before invoking this boundary.
    A valid result is structural coverage, not semantic support or completeness.

    F65.3 (user 07/12/2026): the status of each document also follows the resolved citations.
    A document declared ANSWERED/CONDITIONAL that no claim cites becomes INSUFFICIENT_EVIDENCE;
    one declared INSUFFICIENT_EVIDENCE that a claim cites becomes ANSWERED. Before, such a
    mismatch rejected the whole draft, and a correct answer to "which regulation applies?" citing
    only the transition article of one regulation failed twice and ended as an error. No citation
    is ever added: the verifier still reports a requested document without one
    (MISSING_DOCUMENT_COVERAGE) and the repair loop asks for it.
    """
    if set(declarations) != set(document_ids):
        raise DocumentDeclarationError(document_ids)
    result: dict[str, DocumentCoverage] = {}
    for document in document_ids:
        entry = declarations[document]
        indices = tuple(i for i, owners in enumerate(claim_documents) if document in owners)
        if indices:
            status = (entry.status if isinstance(entry, AnsweredDocumentDeclaration)
                      else "ANSWERED")
            result[document] = AnsweredDocumentCoverage(
                status=status, claim_indices=indices, missing_information=None,
            )
        else:
            missing = (entry.missing_information
                       if isinstance(entry, InsufficientDocumentDeclaration)
                       else NO_OWN_CLAIM)
            result[document] = InsufficientDocumentCoverage(
                status="INSUFFICIENT_EVIDENCE", claim_indices=(), missing_information=missing,
            )
    validate_document_coverage(result, document_ids, claim_documents)
    return result


def validate_document_coverage(
    coverage: Mapping[str, DocumentCoverage],
    document_ids: Sequence[str],
    claim_documents: Sequence[set[str]],
) -> None:
    if len(document_ids) < 2:
        return
    if set(coverage) != set(document_ids):
        missing = [document for document in document_ids if document not in coverage]
        raise DocumentCoverageError(missing or document_ids)
    invalid = []
    for document in document_ids:
        entry = coverage[document]
        if entry.status == "INSUFFICIENT_EVIDENCE" and any(
            document in documents for documents in claim_documents
        ):
            invalid.append(document)
            continue
        if any(index >= len(claim_documents) or document not in claim_documents[index]
               for index in entry.claim_indices):
            invalid.append(document)
    if invalid:
        raise DocumentCoverageError(invalid)
