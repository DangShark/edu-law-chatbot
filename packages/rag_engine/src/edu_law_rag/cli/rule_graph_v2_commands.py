"""``edu-law-rag rule-graph-v2-*``: Legal Rule Graph v2 build steps (ADR-0112, T161).

Each layer has its own ledger directory, so its call cap is the user-approved envelope line
(ADR-0112 §9); ``--cap`` can only lower it. Live steps need ``--confirm-live-api``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

TREE_BUNDLE = Path("data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017")
PARENT = Path("data/indexes/legal-rule-graph-v1-20261018")
ARTICLE_MAP = Path("docs/operations/t160-article-pairs-20261022.csv")
OUTPUT = Path("data/reports/t161-legal-rule-graph-v2")
CAPS = {"rule-graph-v2-ontology": 300, "rule-graph-v2-versions": 900,
        "rule-graph-v2-chains": 1200}
LAYER_DIR = {"rule-graph-v2-ontology": "ontology", "rule-graph-v2-versions": "versioning",
             "rule-graph-v2-chains": "chains"}
HELP = {
    "rule-graph-v2-plan": "T161C: unit counts per layer and call estimates (0 LLM)",
    "rule-graph-v2-ontology": "T161E: L2 concept relations (live API)",
    "rule-graph-v2-versions": "T161E: L4 version edges (live API)",
    "rule-graph-v2-chains": "T161E: L3 rule chains, after L2 (live API)",
    "rule-graph-v2-resume": "Record the investigation that lets a stopped layer continue (0 LLM)",
    "rule-graph-v2-compile": "T161E: re-validate, assemble L4, audit sample + sheet (0 LLM)",
    "rule-graph-v2-publish": "T161E: publish an immutable v2 release if the audit passes (0 LLM)",
}


def register_rule_graph_v2_commands(subcommands: Any) -> None:
    for name, text in HELP.items():
        parser = subcommands.add_parser(name, help=text)
        parser.add_argument("--repository-root", type=Path, default=Path.cwd())
        parser.add_argument("--output-dir", type=Path, default=OUTPUT)
        if name in CAPS:
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--cap", type=int, default=CAPS[name],
                                help=f"Call cap for this layer (at most {CAPS[name]})")
            parser.add_argument("--limit", type=int, default=None, help="First N units (smoke)")
            parser.add_argument("--retry-failed", action="store_true",
                                help="Run units whose latest row FAILED again (versions only)")
            parser.add_argument("--match", default=None,
                                help="Only units whose id contains this text (targeted pilot)")
            parser.add_argument("--reasoning-effort", choices=("high", "max"), default="high",
                                help="DeepSeek thinking mode effort (same call count)")
        if name == "rule-graph-v2-resume":
            parser.add_argument("--layer", choices=sorted(set(LAYER_DIR.values())), required=True)
            parser.add_argument("--note", required=True)
        if name == "rule-graph-v2-publish":
            parser.add_argument("--audit-review", type=Path, required=True)
            parser.add_argument("--release", required=True)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


class Inputs:
    """Deterministic inputs of every layer; nothing here reads gold or benchmark data."""

    def __init__(self, root: Path) -> None:
        import numpy as np

        from edu_law_rag.retrieval.rule_graph import versioning
        from edu_law_rag.retrieval.rule_graph.release import load_rule_graph

        self.tree = TreeIndex.from_citation_tree(root / TREE_BUNDLE / "citation-tree.json")
        self.parent = load_rule_graph(root / PARENT)
        self.rules = sorted((r for cards in self.parent.rules_by_node.values() for r in cards),
                            key=lambda r: r.rule_id)
        self.stop = frozenset(c.concept_id for c in self.parent.vocabulary.concepts if c.stop)
        vectors = np.load(root / TREE_BUNDLE / "vectors.npz")
        ids = [str(i) for i in vectors["ids__families"]]
        self.family_ids = [f for f in ids if f in self.tree.families]
        rows = {f: i for i, f in enumerate(ids)}
        self.vectors = vectors["vectors__families"][[rows[f] for f in self.family_ids]]
        alignments = json.loads((root / PARENT / "alignments.json").read_text("utf-8"))
        with (root / ARTICLE_MAP).open(encoding="utf-8-sig") as stream:
            self.article_pairs = versioning.load_article_pairs(
                self.tree, list(csv.DictReader(stream)), alignments)
        self.partners: dict[tuple[str, str], list[str]] = {}
        for raw in alignments:
            if raw.get("older") and raw.get("newer"):
                key = (raw["newer"]["nodeId"], raw["older"]["documentId"])
                self.partners.setdefault(key, []).append(raw["older"]["nodeId"])
        self.input_hashes = {p.as_posix(): _sha(root / p) for p in (
            TREE_BUNDLE / "citation-tree.json", TREE_BUNDLE / "vectors.npz",
            PARENT / "manifest.json", ARTICLE_MAP)}

    def version_units(self) -> list[Any]:
        from edu_law_rag.retrieval.rule_graph import versioning

        return versioning.version_units(self.tree, self.family_ids, self.vectors,
                                        self.article_pairs, self.partners)


def _relations(output: Path) -> list[Any]:
    from edu_law_rag.retrieval.rule_graph import ontology
    from edu_law_rag.retrieval.rule_graph.contracts_v2 import ConceptRelation
    from edu_law_rag.retrieval.rule_graph.release_v2 import RELATIONS_RAW

    rows = [json.loads(x) for x in (output / RELATIONS_RAW).read_text("utf-8").splitlines() if x]
    latest = {row["batchId"]: row for row in rows}
    if any(row["status"] != "OK" for row in latest.values()):
        raise SystemExit("L2 has failed batches; repair them before building L3 chains")
    relations = [ConceptRelation.model_validate(r) for row in latest.values()
                 for r in row["relations"]]
    return ontology.drop_narrower_cycles(relations)[0]


def _plan(inputs: Inputs, output: Path) -> None:
    from edu_law_rag.retrieval.rule_graph import chains, ontology, versioning

    pairs = ontology.concept_pairs(inputs.parent.vocabulary, inputs.rules)
    units = inputs.version_units()
    surface = sum(bool(u.candidates) and versioning.surface_edge(u, inputs.tree,
                                                                 inputs.article_pairs) is not None
                  for u in units)
    chain_units, chain_stats = chains.chain_units(inputs.rules, [], inputs.stop)
    plan = {"l2Pairs": len(pairs), "l2Batches": len(ontology.batches(pairs)),
            "l4Units": len(units), "l4Surface": surface,
            "l4NoCandidate": sum(not u.candidates for u in units),
            "l4ModelUnits": len(units) - surface - sum(not u.candidates for u in units),
            "l3UnitsWithoutL2": chain_stats["units"], "articlePairs": len(inputs.article_pairs),
            "caps": CAPS, "inputs": inputs.input_hashes}
    _write_json(output / "plan.json", plan)
    print(json.dumps({k: v for k, v in plan.items() if k != "inputs"}, ensure_ascii=False))


def _select(items: list[Any], args: argparse.Namespace, key: str) -> list[Any]:
    if args.match:
        items = [item for item in items if args.match in getattr(item, key)]
    return items[:args.limit]


def _live(args: argparse.Namespace, root: Path, output: Path, inputs: Inputs) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph import chains, ontology, versioning
    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller
    from edu_law_rag.retrieval.rule_graph.release_v2 import CHAINS_RAW, RELATIONS_RAW, VERSIONS_RAW

    if args.cap > CAPS[args.command]:
        raise SystemExit(f"--cap may not exceed the approved {CAPS[args.command]} calls")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    caller = deepseek_caller(dict(os.environ), output / LAYER_DIR[args.command],
                             max_tokens=32768, reasoning_effort=args.reasoning_effort)
    if args.command == "rule-graph-v2-ontology":
        pairs = ontology.concept_pairs(inputs.parent.vocabulary, inputs.rules)
        ontology.extract_relations(caller, _select(ontology.batches(pairs), args, "batch_id"),
                                   inputs.parent.vocabulary, output / RELATIONS_RAW, cap=args.cap)
    elif args.command == "rule-graph-v2-versions":
        versioning.extract_versions(caller, _select(inputs.version_units(), args, "unit_id"),
                                    inputs.tree, inputs.article_pairs, output / VERSIONS_RAW,
                                    cap=args.cap, retry_failed=args.retry_failed)
    else:
        relations = _relations(output)
        units, stats = chains.chain_units(inputs.rules, relations, inputs.stop)
        print(f"L3 units {stats}")
        chains.extract_chains(caller, _select(units, args, "unit_id"), inputs.tree, inputs.rules,
                              relations, output / CHAINS_RAW, cap=args.cap)
    print(f"DeepSeek attempts in {LAYER_DIR[args.command]} ledger: {caller.calls}")


def _release(args: argparse.Namespace, root: Path, output: Path, inputs: Inputs) -> None:
    from edu_law_rag.retrieval.rule_graph import release_v2

    staging = release_v2.collect(output, inputs.tree, inputs.family_ids)
    sample = release_v2.audit_sample(staging)
    audit_dir = output / "audit"
    if args.command == "rule-graph-v2-compile":
        _write_json(audit_dir / "sample.json", sample)
        _write_json(audit_dir / "review-template.json",
                    {layer: {i: None for i in ids} for layer, ids in sample.items()})
        (audit_dir / "sample-sheet.md").write_text(
            render_sheet(staging, sample, inputs.tree), encoding="utf-8")
        _write_json(audit_dir / "staging-counts.json", {
            **staging.counts, "relations": len(staging.relations), "links": len(staging.links),
            "edges": len(staging.edges)})
        print(f"{len(staging.relations)} relations, {len(staging.links)} links, "
              f"{len(staging.edges)} version edges; audit sample in {audit_dir}")
        return
    saved = json.loads((audit_dir / "sample.json").read_text("utf-8"))
    if saved != sample:
        raise ValueError("Staging changed since the audit sample was drawn; recompile and re-audit")
    review_path = args.audit_review.resolve()
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise ValueError("Releases must stay inside data/indexes")
    ledgers = {layer: _sha(output / layer / "ledger.jsonl")
               for layer in LAYER_DIR.values() if (output / layer / "ledger.jsonl").exists()}
    manifest = release_v2.publish(
        staging, sample, json.loads(review_path.read_text("utf-8")), root / PARENT, destination,
        {"auditReviewSha256": _sha(review_path), "ledgerSha256": ledgers,
         "inputs": inputs.input_hashes, "model": "deepseek-flash", "decision": "ADR-0112"})
    print(f"Published {manifest['releaseId']}: {manifest['counts']}")


def render_sheet(staging: Any, sample: dict[str, list[str]], tree: TreeIndex) -> str:
    """Markdown audit sheet: every sampled record with the texts needed to judge it."""
    edges = {e.edge_id: e for e in staging.edges}
    links = {link.link_id: link for link in staging.links}
    relations = {r.relation_id: r for r in staging.relations}
    lines = ["# T161 LRG v2 — audit sample", "",
             "Ghi OK/WRONG cho từng mục vào review-template.json (khóa l2/l3/l4).", ""]
    lines += ["## L4 — cặp phiên bản", ""]
    for edge_id in sample.get("l4", []):
        e = edges[edge_id]
        assert e.older is not None and e.newer is not None
        normative = e.normative.value if e.normative else ""
        lines += [f"### {edge_id} — {e.structure.value} / {normative}"
                  f" {[r.value for r in e.reword_reasons]}",
                  f"- Cũ `{e.older.node_id}`: {tree.text(e.older.node_id)[:700]}",
                  f"- Mới `{e.newer.node_id}`: {tree.text(e.newer.node_id)[:700]}"]
        lines += [f"  - {c.aspect.value}/{c.direction.value}: "
                  f"«{c.before.text if c.before else '—'}» → «{c.after.text if c.after else '—'}»"
                  for c in e.changes]
        lines.append("")
    lines += ["## L3 — mắt nối quy tắc", ""]
    for link_id in sample.get("l3", []):
        link = links[link_id]
        lines += [f"### {link_id} — {link.kind.value}",
                  f"- Nguồn `{link.source.node_id}`: «{link.source_quote.text}»",
                  f"- Đích `{link.target.node_id}`: «{link.target_quote.text}»",
                  f"- Khái niệm nối: {list(link.bridge_concepts)}", ""]
    lines += ["## L2 — quan hệ khái niệm", ""]
    for relation_id in sample.get("l2", []):
        r = relations[relation_id]
        lines += [f"- {relation_id}: `{r.source}` —{r.kind.value}→ `{r.target}`"]
    return "\n".join(lines) + "\n"


def dispatch_rule_graph_v2_command(args: argparse.Namespace, root: Path,
                                   _config: Path) -> int | None:
    if args.command not in HELP:
        return None
    output = (root / args.output_dir).resolve()
    if not output.is_relative_to((root / "data/reports").resolve()):
        raise ValueError("Rule graph build outputs must stay under data/reports")
    if args.command == "rule-graph-v2-resume":
        from edu_law_rag.retrieval.rule_graph.calls import CallLedger

        CallLedger(output / args.layer).record_resume(args.note)
        print("Resume recorded")
        return 0
    inputs = Inputs(root)
    if args.command == "rule-graph-v2-plan":
        _plan(inputs, output)
    elif args.command in CAPS:
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0112)")
        _live(args, root, output, inputs)
    else:
        _release(args, root, output, inputs)
    return 0


__all__ = ["CAPS", "dispatch_rule_graph_v2_command", "register_rule_graph_v2_commands",
           "render_sheet"]
