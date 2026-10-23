"""Legal Rule Graph v1 records (ADR-0104, INDEX-035, schema ``legal-rule-graph/1.0``).

Every semantic field carries a :class:`Quote` of the Tree node it comes from. The
models only check internal shape; agreement with the Tree text, the vocabulary and
the numbers is checked by :mod:`edu_law_rag.retrieval.rule_graph.validation`.
"""

from __future__ import annotations

import unicodedata
from enum import StrEnum

from pydantic import ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from edu_law_rag.retrieval.contracts import ContractModel

SCHEMA_VERSION = "legal-rule-graph/1.0"
# Chronological order of the locked corpus; alignments point from older to newer.
DOCUMENT_ORDER = ("vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022")
CONCEPT_ID_PATTERN = r"^[a-z0-9]+(?:_[a-z0-9]+)*$"
ANCHOR_PATTERN = r"^[A-Z]+(?:_[A-Z]+)*$"


class ConceptCategory(StrEnum):
    ACTOR = "ACTOR"
    ACADEMIC_STATUS = "ACADEMIC_STATUS"
    PROCESS = "PROCESS"
    METRIC = "METRIC"
    COURSE_TYPE = "COURSE_TYPE"
    PROGRAM = "PROGRAM"
    DOCUMENT_ARTIFACT = "DOCUMENT_ARTIFACT"
    TIME_PERIOD = "TIME_PERIOD"


class RuleType(StrEnum):
    OBLIGATION = "OBLIGATION"
    PERMISSION = "PERMISSION"
    PROHIBITION = "PROHIBITION"
    CONDITION = "CONDITION"
    THRESHOLD = "THRESHOLD"
    DEADLINE = "DEADLINE"
    PROCEDURE = "PROCEDURE"
    CONSEQUENCE = "CONSEQUENCE"
    DEFINITION = "DEFINITION"
    COMPUTATION = "COMPUTATION"
    SCOPE = "SCOPE"


class Comparator(StrEnum):
    GT = "GT"
    GTE = "GTE"
    LT = "LT"
    LTE = "LTE"
    EQ = "EQ"
    RANGE = "RANGE"


class Unit(StrEnum):
    CREDIT = "CREDIT"
    POINT_10 = "POINT_10"
    POINT_4 = "POINT_4"
    PERCENT = "PERCENT"
    SEMESTER = "SEMESTER"
    ACADEMIC_YEAR = "ACADEMIC_YEAR"
    YEAR = "YEAR"
    MONTH = "MONTH"
    WEEK = "WEEK"
    DAY = "DAY"
    WORKING_DAY = "WORKING_DAY"
    TIMES = "TIMES"
    STUDENTS = "STUDENTS"
    COUNT = "COUNT"
    PERIOD = "PERIOD"  # tiết (class period); added after audit 1
    HOUR = "HOUR"  # giờ (e.g. giờ chuẩn); added during the v2 run
    POINT = "POINT"  # a score whose scale the text does not fix; added after audit 1


class Polarity(StrEnum):
    REQUIRED = "REQUIRED"
    FORBIDDEN = "FORBIDDEN"
    ALTERNATIVE = "ALTERNATIVE"


class ReviewStatus(StrEnum):
    VALIDATED = "VALIDATED"
    AUDITED_OK = "AUDITED_OK"
    AUDITED_FIX_REJECTED = "AUDITED_FIX_REJECTED"


class ReferenceRelation(StrEnum):
    REFERS_TO = "REFERS_TO"
    EXCEPTION_TO = "EXCEPTION_TO"


class Resolution(StrEnum):
    EXPLICIT_SAME_DOCUMENT = "EXPLICIT_SAME_DOCUMENT"
    EXPLICIT_OTHER_DOCUMENT = "EXPLICIT_OTHER_DOCUMENT"
    IMPLICIT_VERIFIED = "IMPLICIT_VERIFIED"


class AlignmentLevel(StrEnum):
    ARTICLE = "ARTICLE"
    CLAUSE = "CLAUSE"
    POINT = "POINT"


class ChangeType(StrEnum):
    UNCHANGED = "UNCHANGED"
    MODIFIED = "MODIFIED"
    SPLIT = "SPLIT"
    MERGED = "MERGED"
    ADDED = "ADDED"
    REMOVED = "REMOVED"


class Aspect(StrEnum):
    THRESHOLD = "THRESHOLD"
    CONDITION = "CONDITION"
    ACTOR = "ACTOR"
    AUTHORITY = "AUTHORITY"
    DEADLINE = "DEADLINE"
    SCOPE = "SCOPE"
    PROCEDURE = "PROCEDURE"
    CONSEQUENCE = "CONSEQUENCE"
    OTHER = "OTHER"


def normalize_term(text: str) -> str:
    """Case- and space-insensitive key used for alias uniqueness."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


class Quote(ContractModel):
    """Exact span ``normalizedText[start:end]`` of one Tree node."""

    # Quotes are compared byte for byte with the Tree text, so nothing is stripped.
    model_config = ConfigDict(alias_generator=to_camel, extra="forbid", frozen=True,
                              populate_by_name=True, str_strip_whitespace=False)

    node_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)

    @model_validator(mode="after")
    def check_span(self) -> Quote:
        if self.end - self.start != len(self.text):
            raise ValueError("quote span length must equal the quote text length")
        if self.text != self.text.strip():
            raise ValueError("quote text must not start or end with whitespace")
        return self


class ProvisionRef(ContractModel):
    node_id: str = Field(min_length=1)
    document_id: str

    @model_validator(mode="after")
    def check_document(self) -> ProvisionRef:
        if self.document_id not in DOCUMENT_ORDER:
            raise ValueError("documentId is outside the locked corpus")
        return self


class Provenance(ContractModel):
    model: str = Field(min_length=1)
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ledger_id: str = Field(min_length=1)


class Concept(ContractModel):
    concept_id: str = Field(pattern=CONCEPT_ID_PATTERN, max_length=64)
    label: str = Field(min_length=1, max_length=120)
    aliases: tuple[str, ...] = ()
    category: ConceptCategory
    stop: bool = False
    definition_quotes: tuple[Quote, ...] = ()
    documents: tuple[str, ...] = ()

    @model_validator(mode="after")
    def check_documents(self) -> Concept:
        if any(item not in DOCUMENT_ORDER for item in self.documents):
            raise ValueError("concept document is outside the locked corpus")
        return self


class ConceptVocabulary(ContractModel):
    schema_version: str = SCHEMA_VERSION
    concepts: tuple[Concept, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_unique(self) -> ConceptVocabulary:
        ids = [concept.concept_id for concept in self.concepts]
        if len(ids) != len(set(ids)):
            raise ValueError("conceptId must be unique")
        owner: dict[str, str] = {}
        for concept in self.concepts:
            for term in {normalize_term(concept.label), *map(normalize_term, concept.aliases)}:
                if owner.setdefault(term, concept.concept_id) != concept.concept_id:
                    raise ValueError(f"term {term!r} belongs to two concepts")
        return self

    def ids(self) -> frozenset[str]:
        return frozenset(concept.concept_id for concept in self.concepts)


class ConceptMention(ContractModel):
    concept_ids: tuple[str, ...] = ()
    quote: Quote


class Condition(ContractModel):
    quote: Quote
    concept_ids: tuple[str, ...] = ()
    polarity: Polarity = Polarity.REQUIRED


class Threshold(ContractModel):
    quantity: str = Field(pattern=CONCEPT_ID_PATTERN)
    comparator: Comparator
    value: float
    value_max: float | None = None
    unit: Unit
    quote: Quote

    @model_validator(mode="after")
    def check_range(self) -> Threshold:
        if self.comparator is Comparator.RANGE:
            if self.value_max is None or self.value_max < self.value:
                raise ValueError("RANGE needs valueMax >= value")
        elif self.value_max is not None:
            raise ValueError("valueMax is only allowed for RANGE")
        return self


class Deadline(ContractModel):
    value: float = Field(gt=0)
    unit: Unit
    anchor: str = Field(pattern=ANCHOR_PATTERN, max_length=40)
    quote: Quote


class RuleException(ContractModel):
    quote: Quote
    refers_to: tuple[str, ...] = ()


class RuleCard(ContractModel):
    rule_id: str = Field(min_length=1)
    provision: ProvisionRef
    family_node_id: str = Field(min_length=1)
    rule_type: RuleType
    subject: ConceptMention | None = None
    statement: Quote
    about: tuple[str, ...] = ()
    conditions: tuple[Condition, ...] = ()
    thresholds: tuple[Threshold, ...] = ()
    consequence: ConceptMention | None = None
    exceptions: tuple[RuleException, ...] = ()
    authority: ConceptMention | None = None
    deadline: Deadline | None = None
    review_status: ReviewStatus = ReviewStatus.VALIDATED
    provenance: Provenance

    def quotes(self) -> tuple[Quote, ...]:
        mentions = (self.subject, self.consequence, self.authority)
        return (
            self.statement,
            *(m.quote for m in mentions if m is not None),
            *(c.quote for c in self.conditions),
            *(t.quote for t in self.thresholds),
            *(e.quote for e in self.exceptions),
            *((self.deadline.quote,) if self.deadline is not None else ()),
        )

    def concept_ids(self) -> frozenset[str]:
        mentions = (self.subject, self.consequence, self.authority)
        return frozenset((
            *self.about,
            *(i for m in mentions if m is not None for i in m.concept_ids),
            *(i for c in self.conditions for i in c.concept_ids),
            *(t.quantity for t in self.thresholds),
        ))


class ReferenceEdge(ContractModel):
    edge_id: str = Field(min_length=1)
    relation: ReferenceRelation
    source: ProvisionRef
    target: ProvisionRef
    quote: Quote
    resolution: Resolution
    provenance: Provenance

    @model_validator(mode="after")
    def check_endpoints(self) -> ReferenceEdge:
        if self.source.node_id == self.target.node_id:
            raise ValueError("reference must link two different nodes")
        same = self.source.document_id == self.target.document_id
        expected = {Resolution.EXPLICIT_SAME_DOCUMENT: True,
                    Resolution.EXPLICIT_OTHER_DOCUMENT: False}.get(self.resolution, same)
        if same != expected:
            raise ValueError("resolution does not match the endpoint documents")
        return self


class ValueSpec(ContractModel):
    comparator: Comparator
    value: float
    value_max: float | None = None
    unit: Unit


class AlignmentChange(ContractModel):
    aspect: Aspect
    before: Quote | None = None
    after: Quote | None = None
    before_value: ValueSpec | None = None
    after_value: ValueSpec | None = None

    @model_validator(mode="after")
    def check_sides(self) -> AlignmentChange:
        if self.before is None and self.after is None:
            raise ValueError("a change needs a quote on at least one side")
        if self.before_value is not None and self.before is None:
            raise ValueError("beforeValue needs a before quote")
        if self.after_value is not None and self.after is None:
            raise ValueError("afterValue needs an after quote")
        return self


class VersionAlignment(ContractModel):
    alignment_id: str = Field(min_length=1)
    level: AlignmentLevel
    older: ProvisionRef | None = None
    newer: ProvisionRef | None = None
    change_type: ChangeType
    changes: tuple[AlignmentChange, ...] = ()
    candidate_source: str = Field(min_length=1)
    provenance: Provenance

    @model_validator(mode="after")
    def check_shape(self) -> VersionAlignment:
        if self.change_type is ChangeType.ADDED:
            if self.older is not None or self.newer is None:
                raise ValueError("ADDED has only a newer provision")
        elif self.change_type is ChangeType.REMOVED:
            if self.newer is not None or self.older is None:
                raise ValueError("REMOVED has only an older provision")
        else:
            if self.older is None or self.newer is None:
                raise ValueError("a matched alignment needs both provisions")
            order = DOCUMENT_ORDER.index
            if order(self.older.document_id) >= order(self.newer.document_id):
                raise ValueError("older must belong to an earlier document than newer")
        if self.change_type is ChangeType.MODIFIED and not self.changes:
            raise ValueError("MODIFIED needs at least one change")
        if self.change_type is ChangeType.UNCHANGED and self.changes:
            raise ValueError("UNCHANGED must not list changes")
        return self
