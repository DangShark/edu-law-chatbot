"""Mechanical checks binding Legal Rule Graph records to the Tree (INDEX-035).

Each check returns readable error strings; an empty list means the record may enter
a release. A failing record is dropped, never edited to fit.
"""

from __future__ import annotations

from collections.abc import Iterable

from edu_law_rag.retrieval.rule_graph.consistency import consistency_errors
from edu_law_rag.retrieval.rule_graph.contracts import (
    AlignmentChange,
    ConceptVocabulary,
    Quote,
    ReferenceEdge,
    RuleCard,
    ValueSpec,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.numbers import contains_value
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex


def check_quote(quote: Quote, tree: TreeIndex, allowed: Iterable[str] | None = None) -> list[str]:
    if quote.node_id not in tree.nodes:
        return [f"quote node {quote.node_id} is not in the Tree"]
    if allowed is not None and quote.node_id not in set(allowed):
        return [f"quote node {quote.node_id} is outside the allowed nodes"]
    text = tree.text(quote.node_id)
    if text[quote.start:quote.end] != quote.text:
        return [f"quote does not match {quote.node_id}[{quote.start}:{quote.end}]"]
    return []


def _value_errors(label: str, value: float, value_max: float | None, quote: Quote) -> list[str]:
    errors = []
    for number in (value, value_max):
        if number is not None and not contains_value(quote.text, number):
            errors.append(f"{label} value {number:g} does not appear in its quote")
    return errors


def validate_vocabulary(vocabulary: ConceptVocabulary, tree: TreeIndex) -> list[str]:
    errors = []
    for concept in vocabulary.concepts:
        for quote in concept.definition_quotes:
            errors += [f"{concept.concept_id}: {e}" for e in check_quote(quote, tree)]
    return errors


def validate_rule(rule: RuleCard, tree: TreeIndex, vocabulary: ConceptVocabulary) -> list[str]:
    family = tree.families.get(rule.family_node_id)
    if family is None:
        return [f"family {rule.family_node_id} is not an extraction unit"]
    errors = []
    if rule.provision.node_id not in family.member_ids:
        errors.append("provision is not a member of the rule's family")
    elif rule.provision.document_id != tree.nodes[rule.provision.node_id].document_id:
        errors.append("provision documentId does not match the Tree")
    errors += check_quote(rule.statement, tree, (rule.provision.node_id,))
    for quote in rule.quotes()[1:]:
        errors += check_quote(quote, tree, tree.quotable(rule.family_node_id))
    unknown = rule.concept_ids() - vocabulary.ids()
    if unknown:
        errors.append(f"unknown conceptIds {sorted(unknown)}")
    for threshold in rule.thresholds:
        errors += _value_errors("threshold", threshold.value, threshold.value_max, threshold.quote)
    if rule.deadline is not None:
        errors += _value_errors("deadline", rule.deadline.value, None, rule.deadline.quote)
    for exception in rule.exceptions:
        missing = [n for n in exception.refers_to if n not in tree.nodes]
        if missing:
            errors.append(f"exception refers to unknown nodes {missing}")
    if not errors:
        errors += consistency_errors(rule, tree, vocabulary)
    return errors


def validate_reference(edge: ReferenceEdge, tree: TreeIndex) -> list[str]:
    errors = []
    for end in (edge.source, edge.target):
        node = tree.nodes.get(end.node_id)
        if node is None:
            errors.append(f"reference endpoint {end.node_id} is not in the Tree")
        elif node.document_id != end.document_id:
            errors.append(f"reference endpoint {end.node_id} documentId does not match")
    if not errors:
        # The stating sentence sits in the source, or in the target when a general rule
        # names its own exception ("trừ trường hợp quy định tại …").
        errors += check_quote(edge.quote, tree, (edge.source.node_id, edge.target.node_id))
    return errors


def _change_errors(change: AlignmentChange, older: str | None, newer: str | None,
                   tree: TreeIndex) -> list[str]:
    errors = []
    sides: tuple[tuple[Quote | None, ValueSpec | None, str | None, str], ...] = (
        (change.before, change.before_value, older, "before"),
        (change.after, change.after_value, newer, "after"),
    )
    for quote, value, node_id, label in sides:
        if quote is None:
            continue
        if node_id is None:
            errors.append(f"{label} quote has no provision on that side")
            continue
        family = tree.families.get(tree.family_of.get(node_id, ""))
        allowed = family.member_ids if family is not None else (node_id,)
        errors += [f"{label}: {e}" for e in check_quote(quote, tree, (*allowed, node_id))]
        if value is not None:
            errors += _value_errors(label, value.value, value.value_max, quote)
    return errors


def validate_alignment(alignment: VersionAlignment, tree: TreeIndex) -> list[str]:
    errors = []
    for end in (alignment.older, alignment.newer):
        if end is None:
            continue
        node = tree.nodes.get(end.node_id)
        if node is None:
            errors.append(f"alignment endpoint {end.node_id} is not in the Tree")
        elif node.document_id != end.document_id:
            errors.append(f"alignment endpoint {end.node_id} documentId does not match")
        elif node.node_type != alignment.level.value:
            errors.append(f"alignment endpoint {end.node_id} is not a {alignment.level.value}")
    if errors:
        return errors
    older = alignment.older.node_id if alignment.older else None
    newer = alignment.newer.node_id if alignment.newer else None
    for change in alignment.changes:
        errors += _change_errors(change, older, newer, tree)
    return errors


def validate_alignment_set(alignments: Iterable[VersionAlignment]) -> list[str]:
    """Across the set: a newer node has at most one older node per earlier document."""
    seen: dict[tuple[str, str], str] = {}
    errors = []
    for alignment in alignments:
        if alignment.older is None or alignment.newer is None:
            continue
        if alignment.change_type.value == "MERGED":
            continue
        key = (alignment.newer.node_id, alignment.older.document_id)
        previous = seen.setdefault(key, alignment.older.node_id)
        if previous != alignment.older.node_id:
            errors.append(f"{alignment.newer.node_id} aligned to two nodes of "
                          f"{alignment.older.document_id}")
    return errors

