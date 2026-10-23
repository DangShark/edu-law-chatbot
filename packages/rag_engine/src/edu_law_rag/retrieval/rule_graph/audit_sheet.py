"""Readable audit sheet for the sampled Legal Rule Graph records (T150F).

Each sampled record is printed next to the Tree text it quotes, so the reviewer can
judge field by field whether the structure states what the source says.
"""

from __future__ import annotations

from collections.abc import Mapping

from edu_law_rag.retrieval.rule_graph.contracts import (
    ConceptMention,
    ReferenceEdge,
    RuleCard,
    VersionAlignment,
)
from edu_law_rag.retrieval.rule_graph.release import Staging
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex


def _path(tree: TreeIndex, node_id: str) -> str:
    return " / ".join(tree.nodes[node_id].path[-3:])


def _mention(label: str, mention: ConceptMention | None) -> list[str]:
    if mention is None:
        return []
    return [f"  {label}: {list(mention.concept_ids)} « {mention.quote.text} »"]


def rule_entry(rule: RuleCard, tree: TreeIndex) -> list[str]:
    lines = [f"### {rule.rule_id}  [{rule.rule_type.value}]",
             f"SOURCE {_path(tree, rule.provision.node_id)}: {tree.text(rule.provision.node_id)}"]
    context = tree.context_of(rule.family_node_id)
    if context is not None:
        lines.append(f"N0 {tree.text(context)}")
    lines.append(f"  statement « {rule.statement.text} »")
    lines += _mention("subject", rule.subject)
    lines.append(f"  about {list(rule.about)}")
    lines += [f"  condition[{c.polarity.value}] {list(c.concept_ids)} « {c.quote.text} »"
              for c in rule.conditions]
    lines += [f"  threshold {t.quantity} {t.comparator.value} {t.value:g}"
              f"{'' if t.value_max is None else f'–{t.value_max:g}'} {t.unit.value} "
              f"« {t.quote.text} »" for t in rule.thresholds]
    lines += _mention("consequence", rule.consequence)
    lines += [f"  exception « {e.quote.text} »" for e in rule.exceptions]
    lines += _mention("authority", rule.authority)
    if rule.deadline is not None:
        d = rule.deadline
        lines.append(f"  deadline {d.value:g} {d.unit.value} {d.anchor} « {d.quote.text} »")
    return lines


def alignment_entry(alignment: VersionAlignment, tree: TreeIndex) -> list[str]:
    assert alignment.older is not None and alignment.newer is not None
    lines = [f"### {alignment.alignment_id}  [{alignment.change_type.value}]"]
    for label, end in (("OLD", alignment.older), ("NEW", alignment.newer)):
        members = tree.families[end.node_id].member_ids if end.node_id in tree.families \
            else (end.node_id,)
        lines.append(f"{label} {_path(tree, end.node_id)}: "
                     + " ".join(tree.text(n) for n in members))
    for change in alignment.changes:
        before = change.before.text if change.before else "—"
        after = change.after.text if change.after else "—"
        values = ""
        if change.before_value or change.after_value:
            values = (f" ({change.before_value.model_dump() if change.before_value else '—'}"
                      f" → {change.after_value.model_dump() if change.after_value else '—'})")
        lines.append(f"  {change.aspect.value}: « {before} » → « {after} »{values}")
    return lines


def reference_entry(edge: ReferenceEdge, tree: TreeIndex) -> list[str]:
    return [f"### {edge.edge_id}  [{edge.relation.value}]",
            f"SOURCE {_path(tree, edge.source.node_id)}: {tree.text(edge.source.node_id)}",
            f"TARGET {_path(tree, edge.target.node_id)}: {tree.text(edge.target.node_id)[:500]}",
            f"  quote « {edge.quote.text} »"]


def render(staging: Staging, sample: Mapping[str, list[str]], tree: TreeIndex) -> str:
    rules = {r.rule_id: r for r in staging.rules}
    alignments = {a.alignment_id: a for a in staging.alignments}
    references = {e.edge_id: e for e in staging.references}
    lines = ["# Audit sheet — judge each record OK or WRONG (all fields must match the source)"]
    lines += ["", "## rules"]
    for rule_id in sample["rules"]:
        lines += [*rule_entry(rules[rule_id], tree), ""]
    lines += ["## alignments"]
    for alignment_id in sample["alignments"]:
        lines += [*alignment_entry(alignments[alignment_id], tree), ""]
    lines += ["## references"]
    for edge_id in sample["references"]:
        lines += [*reference_entry(references[edge_id], tree), ""]
    return "\n".join(lines) + "\n"
