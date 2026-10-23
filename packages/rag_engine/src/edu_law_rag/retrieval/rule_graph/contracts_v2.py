"""Legal Rule Graph v2 records (ADR-0112, schema ``legal-rule-graph/2.0``).

v2 keeps every v1 file of its parent release and adds three layers:

- L2 :class:`ConceptRelation` — typed relations between v1 concepts.
- L3 :class:`RuleLink` — directed links between rule cards of one regulation; both ends carry a
  verbatim quote that shows the joint (the result of the source, the condition of the target).
- L4 :class:`VersionEdge` — two axes per provision pair (T161A): structure S (position) and
  normative effect N (meaning), with quoted before/after changes; Article labels aggregate
  their children (:func:`aggregate_normative`).

Models check shape only; agreement with the Tree text is checked by the layer validators.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, model_validator

from edu_law_rag.retrieval.contracts import ContractModel
from edu_law_rag.retrieval.rule_graph.contracts import (
    CONCEPT_ID_PATTERN,
    DOCUMENT_ORDER,
    AlignmentLevel,
    Provenance,
    ProvisionRef,
    Quote,
    ValueSpec,
)

SCHEMA_VERSION_V2 = "legal-rule-graph/2.0"


# ------------------------------------------------------------------------------------- L2

class ConceptRelationKind(StrEnum):
    SYNONYM = "SYNONYM"  # same concept, other wording (also across versions)
    NARROWER = "NARROWER"  # source is a kind or specific case of target
    RELATED_PROCESS = "RELATED_PROCESS"  # source is a step/act whose result is target


class ConceptRelation(ContractModel):
    relation_id: str = Field(min_length=1)
    kind: ConceptRelationKind
    source: str = Field(pattern=CONCEPT_ID_PATTERN)
    target: str = Field(pattern=CONCEPT_ID_PATTERN)
    candidate_source: str = Field(min_length=1)
    provenance: Provenance

    @model_validator(mode="after")
    def check_ends(self) -> ConceptRelation:
        if self.source == self.target:
            raise ValueError("a concept relation needs two different concepts")
        return self


# ------------------------------------------------------------------------------------- L3

class RuleLinkKind(StrEnum):
    TRIGGERS = "TRIGGERS"  # the result/obligation of the source satisfies a condition of target
    REQUIRES = "REQUIRES"  # the source applies only when the target is met
    EXCEPTION_OF = "EXCEPTION_OF"  # the source is an exception to the target
    DEFINES = "DEFINES"  # the source defines a term the target uses


class RuleLink(ContractModel):
    link_id: str = Field(min_length=1)
    kind: RuleLinkKind
    source_rule_id: str = Field(min_length=1)
    target_rule_id: str = Field(min_length=1)
    source: ProvisionRef
    target: ProvisionRef
    source_quote: Quote
    target_quote: Quote
    bridge_concepts: tuple[str, ...] = ()
    # The model's one-sentence account of the joint; shown to auditors, never used as evidence.
    rationale: str | None = Field(default=None, max_length=400)
    candidate_source: str = Field(min_length=1)
    provenance: Provenance

    @model_validator(mode="after")
    def check_link(self) -> RuleLink:
        if self.source_rule_id == self.target_rule_id:
            raise ValueError("a rule link needs two different rules")
        if self.source.document_id != self.target.document_id:
            raise ValueError("rule links stay inside one regulation")
        # That each quote lies inside its provision's subtree is checked against the Tree by
        # chains.validate_rule_link.
        return self


# ------------------------------------------------------------------------------------- L4

class StructureLabel(StrEnum):
    SAME_SLOT = "SAME_SLOT"
    RENUMBERED = "RENUMBERED"
    MOVED = "MOVED"
    SPLIT = "SPLIT"
    MERGED = "MERGED"
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    DELEGATED = "DELEGATED"


class NormativeLabel(StrEnum):
    IDENTICAL = "IDENTICAL"
    REWORDED = "REWORDED"
    AMENDED = "AMENDED"
    UNCERTAIN = "UNCERTAIN"


class RewordReason(StrEnum):
    TERMINOLOGY = "TERMINOLOGY"
    REFERENCE_RENUMBER = "REFERENCE_RENUMBER"
    LIST_FORMAT = "LIST_FORMAT"
    STYLE = "STYLE"
    ORG_NAME = "ORG_NAME"
    CLARIFICATION = "CLARIFICATION"


class ChangeAspect(StrEnum):
    SUBJECT_SCOPE = "SUBJECT_SCOPE"
    CONDITION = "CONDITION"
    THRESHOLD = "THRESHOLD"
    TIMING = "TIMING"
    CONSEQUENCE = "CONSEQUENCE"
    AUTHORITY = "AUTHORITY"
    PROCEDURE = "PROCEDURE"
    ENUMERATION = "ENUMERATION"
    DEFINITION = "DEFINITION"
    APPLICABILITY = "APPLICABILITY"


class ChangeDirection(StrEnum):
    ADDED_ITEM = "ADDED_ITEM"
    REMOVED_ITEM = "REMOVED_ITEM"
    WIDENED = "WIDENED"
    NARROWED = "NARROWED"
    STRICTER = "STRICTER"
    LOOSER = "LOOSER"
    REPLACED = "REPLACED"


class VersionChange(ContractModel):
    aspect: ChangeAspect
    direction: ChangeDirection
    before: Quote | None = None
    after: Quote | None = None
    before_value: ValueSpec | None = None
    after_value: ValueSpec | None = None

    @model_validator(mode="after")
    def check_sides(self) -> VersionChange:
        if self.before is None and self.after is None:
            raise ValueError("a change needs a quote on at least one side")
        if self.direction is ChangeDirection.ADDED_ITEM and self.after is None:
            raise ValueError("ADDED_ITEM needs the new text")
        if self.direction is ChangeDirection.REMOVED_ITEM and self.before is None:
            raise ValueError("REMOVED_ITEM needs the old text")
        if self.before_value is not None and self.before is None:
            raise ValueError("beforeValue needs a before quote")
        if self.after_value is not None and self.after is None:
            raise ValueError("afterValue needs an after quote")
        return self


UNPAIRED = (StructureLabel.ADDED, StructureLabel.REMOVED)


class VersionEdge(ContractModel):
    edge_id: str = Field(min_length=1)
    level: AlignmentLevel
    older: ProvisionRef | None = None
    newer: ProvisionRef | None = None
    structure: StructureLabel
    normative: NormativeLabel | None = None
    reword_reasons: tuple[RewordReason, ...] = ()
    changes: tuple[VersionChange, ...] = ()
    derived: bool = False  # set by code (surface rules, Point derivation, Article aggregation)
    # ADDED/REMOVED only: the regulation the provision has no counterpart in.
    counterpart_document: str | None = None
    candidate_source: str = Field(min_length=1)
    provenance: Provenance | None = None

    @model_validator(mode="after")
    def check_shape(self) -> VersionEdge:
        order = DOCUMENT_ORDER.index
        if self.structure in UNPAIRED and self.counterpart_document not in DOCUMENT_ORDER:
            raise ValueError("ADDED/REMOVED need the counterpart regulation")
        if self.structure not in UNPAIRED and self.counterpart_document is not None:
            raise ValueError("only ADDED/REMOVED name a counterpart regulation")
        if self.structure is StructureLabel.ADDED:
            if self.older is not None or self.newer is None:
                raise ValueError("ADDED has only a newer provision")
            if order(str(self.counterpart_document)) >= order(self.newer.document_id):
                raise ValueError("ADDED is relative to an earlier regulation")
        elif self.structure is StructureLabel.REMOVED:
            if self.newer is not None or self.older is None:
                raise ValueError("REMOVED has only an older provision")
            if order(str(self.counterpart_document)) <= order(self.older.document_id):
                raise ValueError("REMOVED is relative to a later regulation")
        else:
            if self.older is None or self.newer is None:
                raise ValueError("a paired edge needs both provisions")
            if order(self.older.document_id) >= order(self.newer.document_id):
                raise ValueError("older must belong to an earlier regulation than newer")
        if self.structure in UNPAIRED:
            if self.normative is not None or self.changes or self.reword_reasons:
                raise ValueError("ADDED/REMOVED carry no normative label")
            return self
        if self.normative is None:
            raise ValueError("a paired edge needs a normative label")
        if self.normative is NormativeLabel.AMENDED and not self.changes:
            raise ValueError("AMENDED needs at least one change")
        if self.normative is not NormativeLabel.AMENDED and self.changes:
            raise ValueError("only AMENDED lists changes")
        if self.normative is NormativeLabel.REWORDED and not self.reword_reasons:
            raise ValueError("REWORDED needs at least one reason")
        if self.normative is not NormativeLabel.REWORDED and self.reword_reasons:
            raise ValueError("only REWORDED lists reasons")
        if not self.derived and self.provenance is None:
            raise ValueError("a model-labelled edge needs provenance")
        return self


_STRENGTH = {NormativeLabel.IDENTICAL: 0, NormativeLabel.REWORDED: 1,
             NormativeLabel.UNCERTAIN: 2, NormativeLabel.AMENDED: 3}


def aggregate_normative(children: list[VersionEdge]) -> NormativeLabel:
    """The Article label: the strongest child; any unpaired or moved child forbids IDENTICAL.

    Fixes the v1 defect where an Article stayed UNCHANGED while its Clauses changed (T161A).
    """
    labels = [edge.normative for edge in children if edge.normative is not None]
    strongest = max(labels, key=_STRENGTH.__getitem__, default=NormativeLabel.IDENTICAL)
    disturbed = any(edge.structure in (*UNPAIRED, StructureLabel.MOVED, StructureLabel.SPLIT,
                                       StructureLabel.MERGED, StructureLabel.DELEGATED)
                    for edge in children)
    if disturbed and strongest in (NormativeLabel.IDENTICAL, NormativeLabel.REWORDED):
        # Text moved in or out of the Article: its content is not the same any more.
        return NormativeLabel.AMENDED if any(edge.structure in UNPAIRED for edge in children) \
            else NormativeLabel.REWORDED
    return strongest


__all__ = [
    "SCHEMA_VERSION_V2",
    "ChangeAspect",
    "ChangeDirection",
    "ConceptRelation",
    "ConceptRelationKind",
    "NormativeLabel",
    "RewordReason",
    "RuleLink",
    "RuleLinkKind",
    "StructureLabel",
    "VersionChange",
    "VersionEdge",
    "aggregate_normative",
]
