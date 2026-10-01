"""BOOKRAG_V5_EXPERIMENT: transactional, document-scoped ER state (ADR-0023).

No filesystem/network side effects here. Backends supply model judgments; a failed
unit never changes its input state. Automatic merge results remain UNREVIEWED.
"""

from __future__ import annotations

import hashlib
from typing import Literal, Protocol

from pydantic import Field, model_validator

from edu_law_rag.graph.entities.gradient_contracts import RawEntityMention, RawSourceUnit
from edu_law_rag.graph.entities.gradient_selection import (
    DEFAULT_SELECTION_POLICY,
    GradientSelection,
    GradientSelectionPolicy,
    ScoredEntityCandidate,
    select_gradient_prefix,
)
from edu_law_rag.graph.models import EntityType, SupportingEvidence
from edu_law_rag.retrieval.contracts import ContractModel


class ResolvedEntity(ContractModel):
    entity_id: str
    document_id: str
    entity_type: EntityType
    canonical_name: str
    aliases: tuple[str, ...] = ()
    descriptions: tuple[str, ...]
    mention_ids: tuple[str, ...]
    evidence: tuple[SupportingEvidence, ...]
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)


class MergeChoice(ContractModel):
    selected_entity_id: str | None
    canonical_name: str | None = Field(default=None, min_length=1, max_length=300)
    explanation: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def validate_choice(self) -> MergeChoice:
        if (self.selected_entity_id is None) != (self.canonical_name is None):
            raise ValueError("a merge needs a name; no-match must not rename")
        if self.canonical_name is not None and not self.canonical_name.strip():
            raise ValueError("canonical name must not be blank")
        return self


class ResolutionTrace(ContractModel):
    context_id: str
    mention_id: str
    canonical_entity_id: str
    reason: str
    selection: GradientSelection | None = None
    llm_choice: MergeChoice | None = None


class GradientState(ContractModel):
    review_status: Literal["UNREVIEWED"] = "UNREVIEWED"
    entities: tuple[ResolvedEntity, ...] = ()
    mention_redirects: dict[str, str] = Field(default_factory=dict)
    completed_context_ids: tuple[str, ...] = ()
    traces: tuple[ResolutionTrace, ...] = ()

    @model_validator(mode="after")
    def validate_lineage(self) -> GradientState:
        entity_ids = [entity.entity_id for entity in self.entities]
        if len(set(entity_ids)) != len(entity_ids):
            raise ValueError("duplicate canonical entity")
        mentions = [m for entity in self.entities for m in entity.mention_ids]
        if len(set(mentions)) != len(mentions):
            raise ValueError("duplicate canonical mention ownership")
        expected = {m: e.entity_id for e in self.entities for m in e.mention_ids}
        if expected != self.mention_redirects:
            raise ValueError("mention redirect ownership mismatch")
        if len(set(self.completed_context_ids)) != len(self.completed_context_ids):
            raise ValueError("duplicate completed context")
        return self


class GradientBackend(Protocol):
    def score(
        self, incoming: RawEntityMention, candidates: tuple[ResolvedEntity, ...], top_k: int
    ) -> tuple[ScoredEntityCandidate, ...]: ...

    def choose(
        self, incoming: RawEntityMention, candidates: tuple[ResolvedEntity, ...]
    ) -> MergeChoice: ...


def _same_scope(entity: ResolvedEntity, incoming: RawEntityMention, document_id: str) -> bool:
    if entity.document_id != document_id or entity.entity_type is not incoming.entity_type:
        return False
    if incoming.entity_type in {EntityType.DOCUMENT, EntityType.PROVISION}:
        return {e.node_id for e in entity.evidence} == {e.node_id for e in incoming.evidence}
    return True


def _names(entity: ResolvedEntity) -> set[str]:
    return {name.casefold() for name in (entity.canonical_name, *entity.aliases)}


def _new_entity(incoming: RawEntityMention, document_id: str) -> ResolvedEntity:
    identity = hashlib.sha256(incoming.mention_id.encode("utf-8")).hexdigest()[:32]
    return ResolvedEntity(
        entity_id="entity:v5:" + identity,
        document_id=document_id,
        entity_type=incoming.entity_type,
        canonical_name=incoming.name,
        descriptions=(incoming.description,),
        mention_ids=(incoming.mention_id,),
        evidence=incoming.evidence,
        confidence=incoming.confidence,
    )


def _merge(old: ResolvedEntity, incoming: RawEntityMention, name: str) -> ResolvedEntity:
    aliases: dict[str, str] = {}
    for alias in (*old.aliases, old.canonical_name, incoming.name):
        if alias.casefold() != name.casefold():
            aliases.setdefault(alias.casefold(), alias)
    evidence = {(e.node_id, e.quote): e for e in (*old.evidence, *incoming.evidence)}
    return ResolvedEntity(
        entity_id=old.entity_id,
        document_id=old.document_id,
        entity_type=old.entity_type,
        canonical_name=name,
        aliases=tuple(aliases.values()),
        descriptions=(*old.descriptions, incoming.description),
        mention_ids=(*old.mention_ids, incoming.mention_id),
        evidence=tuple(evidence.values()),
        confidence=min(old.confidence, incoming.confidence),
    )


def resolve_source_unit(
    state: GradientState,
    unit: RawSourceUnit,
    *,
    document_id: str,
    backend: GradientBackend,
    policy: GradientSelectionPolicy = DEFAULT_SELECTION_POLICY,
) -> GradientState:
    """Resolve one validated raw unit, committing only after every decision succeeds.

    Candidate pool is the prior unit's index minus entities merged in this unit.
    Exact-name/alias lookup does see staged entities. IDs remain stable on rename;
    lineage points directly to the survivor, so redirects cannot form chains/cycles.
    """
    if unit.context_id in state.completed_context_ids:
        raise ValueError("context already processed")
    mention_ids = [m.mention_id for m in unit.entities]
    if (
        len(set(mention_ids)) != len(mention_ids)
        or set(mention_ids) & state.mention_redirects.keys()
    ):
        raise ValueError("mention already processed or duplicated")
    entities = {e.entity_id: e for e in state.entities}
    redirects = dict(state.mention_redirects)
    traces = list(state.traces)
    visible = set(entities)
    bootstrap = sum(e.document_id == document_id for e in state.entities) <= 10
    for incoming in unit.entities:
        scoped = tuple(e for e in entities.values() if _same_scope(e, incoming, document_id))
        exact = tuple(e for e in scoped if incoming.name.casefold() in _names(e))
        if len(exact) > 1:
            raise ValueError("ambiguous exact name/alias")
        target: ResolvedEntity | None = exact[0] if exact else None
        selection: GradientSelection | None = None
        choice: MergeChoice | None = None
        reason = "EXACT_OR_ALIAS" if target else "BOOTSTRAP"
        name = target.canonical_name if target else incoming.name
        if target is None and not bootstrap:
            pool = tuple(e for e in scoped if e.entity_id in visible)
            scored = backend.score(incoming, pool, policy.top_k) if pool else ()
            allowed = {e.entity_id for e in pool}
            if any(c.entity_id not in allowed for c in scored):
                raise ValueError("scored candidate outside document/type/index scope")
            if len(scored) != min(policy.top_k, len(pool)):
                raise ValueError("backend omitted nearest candidates")
            selection = select_gradient_prefix(scored, policy)
            reason = selection.reason
            if selection.action == "LLM_SELECT":
                candidates = tuple(entities[i] for i in selection.selected_entity_ids)
                choice = backend.choose(incoming, candidates)
                if choice.selected_entity_id is None:
                    reason = "LLM_NO_MATCH"
                else:
                    if choice.selected_entity_id not in selection.selected_entity_ids:
                        raise ValueError("LLM choice outside selected candidates")
                    target = entities[choice.selected_entity_id]
                    assert choice.canonical_name is not None  # validated MergeChoice invariant
                    name = choice.canonical_name
                    # Legal-domain safety adaptation: do not implicitly absorb a third entity.
                    if any(
                        e.entity_id != target.entity_id and name.casefold() in _names(e)
                        for e in scoped
                    ):
                        raise ValueError("rename collision requires explicit review")
                    reason = "LLM_MERGE_PROPOSAL"
        resolved = (
            _new_entity(incoming, document_id) if target is None else _merge(target, incoming, name)
        )
        if target is not None:
            visible.discard(target.entity_id)
        entities[resolved.entity_id] = resolved
        redirects[incoming.mention_id] = resolved.entity_id
        traces.append(
            ResolutionTrace(
                context_id=unit.context_id,
                mention_id=incoming.mention_id,
                canonical_entity_id=resolved.entity_id,
                reason=reason,
                selection=selection,
                llm_choice=choice,
            )
        )
    return GradientState(
        entities=tuple(entities.values()),
        mention_redirects=redirects,
        completed_context_ids=(*state.completed_context_ids, unit.context_id),
        traces=tuple(traces),
    )
