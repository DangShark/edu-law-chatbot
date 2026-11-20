"""``edu-law-rag rule-graph-v3-*``: Legal Rule Graph v3 build steps (ADR-0114, T163B).

The model step's call cap is the user-approved envelope line (1,500 DeepSeek calls, thinking
high); ``--cap`` can only lower it. Live steps need ``--confirm-live-api``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph import (
    concept_aliases,
    concept_cards,
    concept_equivalence,
    graph_v3,
    graph_v3_extension,
    graph_v3_links,
    graph_v3_release,
    graph_v3_verify,
    gt_link_repair,
)
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

TREE_BUNDLE = Path("data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261026")
L4_BUILD = Path("data/reports/t161-legal-rule-graph-v2")
OUTPUT = Path("data/reports/t163-legal-rule-graph-v3")
LINK_CAP = 1500
# ADR-0115 B (user 25/10): concept aliases share the build line's 1,500 and take at most 150.
ALIAS_CAP = 150
ALIASES_DIR = "aliases"
ALIASES_RAW = "aliases-raw.jsonl"
# User 25/10: GT-Link repair of unannotated provisions, inside the same 1,500 build line.
GT_LINK_CAP = 30
GT_LINK_DIR = "gt-link"
GT_LINK_RAW = "gt-link-raw.jsonl"
# User 25/10 (T163F 1d): concept cards + alias verification, inside the same 1,500 build line.
CARDS_CAP = 150
CARDS_DIR = "cards"
CARDS_RAW = "cards-raw.jsonl"
ALIASES_V1 = "concept-aliases-v1-20261026"
# T164 P1 (ADR-0116, user 26/10): concept equivalence + main concepts of generic-only
# provisions, inside the same 1,500 build line.
EQUIVALENCE_CAP = 80
EQUIVALENCE_DIR = "equivalence"
EQUIVALENCE_RAW = "equivalence-raw.jsonl"
# User 26/10: v1 audit 0.7091 < 0.90 → revision v2 (same 647 candidates, batches of 5, stricter
# contract), inside the same 1,500 build line.
EQUIVALENCE_V2_CAP = 140
EQUIVALENCE_VERIFY_CAP = 20
EQUIVALENCE_VERIFY = ("equivalence-v2-verify", "equivalence-v2-verify-raw.jsonl")
EQUIVALENCE_PATHS = {"v1": (EQUIVALENCE_DIR, EQUIVALENCE_RAW, "equivalence-audit"),
                     "v2": ("equivalence-v2", "equivalence-v2-raw.jsonl", "equivalence-v2-audit")}
GT_LINK_GENERIC_DIR = "gt-link-generic"
GT_LINK_GENERIC_RAW = "gt-link-generic-raw.jsonl"
GT_LINK_V1 = "gt-link-repair-v1-20261026"
RULE_GRAPH_V1 = Path("data/indexes/legal-rule-graph-v1-20261026")
LINKS_DIR = "links"
# ADR-0129: r4a = r3 + 20 and r4b = r4a + 31 user-curated edges were published by this step (as
# ``rule-graph-v3-pairs-publish --without-pairs`` on tag dev-history-20261116).
LINKS_RAW = "links-raw.jsonl"
STAGING = "staging-edges.jsonl"
HELP = {
    "rule-graph-v3-plan": "T163B: units and prompt sizes of the model step (0 LLM)",
    "rule-graph-v3-links": "T163B: LEADS_TO/REQUIRES/PARAMETER_OF/EXCEPTION_TO edges (live API)",
    "rule-graph-v3-verify": "T163B: check model edges against full target Articles (live API)",
    "rule-graph-v3-resume": "Record the investigation that lets a stopped build continue (0 LLM)",
    "rule-graph-v3-compile": "T163B: references + L4 + model edges, audit sample + sheet (0 LLM)",
    "rule-graph-v3-publish": "T163B6: immutable release of an audited, gate-passed round (0 LLM)",
    "rule-graph-v3-aliases": "T163F B: concept aliases for the text-free branch (live API)",
    "rule-graph-v3-aliases-publish": "T163F B: immutable concept-alias release (0 LLM)",
    "rule-graph-v3-aliases-audit": "T163F B: alias audit sheet; precision once filled (0 LLM)",
    "rule-graph-v3-gt-link": "T163F: concepts for provisions GT-Link misses (live API)",
    "rule-graph-v3-gt-link-publish": "T163F: immutable GT-Link repair release (0 LLM)",
    "rule-graph-v3-cards": "T163F 1d: concept definitions + alias verification (live API)",
    "rule-graph-v3-cards-publish": "T163F 1d: immutable concept-card release (0 LLM)",
    "rule-graph-v3-cards-audit": "T163F 1d: audit sheet of kept aliases; precision (0 LLM)",
    "rule-graph-v3-equivalence": "T164 P1: judge candidate equivalent concepts (live API)",
    "rule-graph-v3-equivalence-publish": "T164 P1: immutable concept-equivalence release (0 LLM)",
    "rule-graph-v3-equivalence-audit": "T164 P1: audit sheet of SAME pairs; precision (0 LLM)",
    "rule-graph-v3-equivalence-verify": "T164 P1: re-check v2 SAME pairs on all rules (live API)",
    "rule-graph-v3-curated-publish": "ADR-0129: a release + CURATED edges as a new release (0 LLM)",
}


def register_rule_graph_v3_commands(subcommands: Any) -> None:
    for name, text in HELP.items():
        parser = subcommands.add_parser(name, help=text)
        parser.add_argument("--repository-root", type=Path, default=Path.cwd())
        parser.add_argument("--output-dir", type=Path, default=OUTPUT)
        if name == "rule-graph-v3-curated-publish":
            parser.add_argument("--base", type=Path, required=True,
                                help="Graph v3 release the edges extend (under the repository)")
            parser.add_argument("--curated", type=Path, required=True,
                                help="JSONL of CURATED edges reviewed one by one")
            parser.add_argument("--release", required=True, help="New name under data/indexes")
            parser.add_argument("--remove", type=Path,
                                help="JSONL of {edgeId, reason}: base edges reviewed as wrong")
        if name in ("rule-graph-v3-links", "rule-graph-v3-verify"):
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--cap", type=int, default=LINK_CAP,
                                help=f"Call cap (at most {LINK_CAP})")
            parser.add_argument("--pilot", type=int, default=None,
                                help="Only the N units with the lowest id hash")
            parser.add_argument("--match", default=None, help="Only units whose id contains this")
            parser.add_argument("--run", default="verify",
                                help="Verify run name: ledger <run>/, sinks <run>-raw*.jsonl")
            parser.add_argument("--rubric", choices=("strict", "taxonomy"), default="strict",
                                help="Label definitions of the verify prompt")
            parser.add_argument("--shard", default=None,
                                help="I/N: run unit indexes ≡ I mod N in a separate ledger/sink "
                                     "(verify only), so N processes can run side by side")
        if name == "rule-graph-v3-aliases":
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--cap", type=int, default=ALIAS_CAP,
                                help=f"Call cap (at most {ALIAS_CAP})")
            parser.add_argument("--pilot", type=int, default=None, help="Only the first N units")
        if name == "rule-graph-v3-gt-link":
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--cap", type=int, default=GT_LINK_CAP,
                                help=f"Call cap (at most {GT_LINK_CAP})")
        if name in ("rule-graph-v3-gt-link", "rule-graph-v3-gt-link-publish"):
            parser.add_argument("--generic", action="store_true",
                                help="T164 P1: provisions holding only generic concepts")
        if name == "rule-graph-v3-equivalence":
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--cap", type=int, default=EQUIVALENCE_CAP,
                                help=f"Call cap (at most {EQUIVALENCE_CAP}; v2 "
                                     f"{EQUIVALENCE_V2_CAP})")
        if name.startswith("rule-graph-v3-equivalence"):
            parser.add_argument("--revision", choices=("v1", "v2"), default="v1")
        if name in ("rule-graph-v3-equivalence-publish", "rule-graph-v3-equivalence-audit",
                    "rule-graph-v3-equivalence-verify"):
            parser.add_argument("--release", required=True, help="Name under data/indexes")
        if name == "rule-graph-v3-equivalence-verify":
            parser.add_argument("--confirm-live-api", action="store_true")
        if name == "rule-graph-v3-equivalence-publish":
            parser.add_argument("--verified", action="store_true",
                                help="v2: keep only the SAME pairs the verify step kept")
        if name == "rule-graph-v3-equivalence-publish":
            parser.add_argument("--decisions", type=Path, default=None,
                                help="Delegated reviewer's decisions for UNSURE pairs")
            parser.add_argument("--audit", type=Path, default=None,
                                help="Filled audit sheet; links labelled false are left out")
            parser.add_argument("--links-from", choices=("v1", "v2"), default=None,
                                help="Take the SAME pairs of this revision's judgements")
        if name == "rule-graph-v3-cards":
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--cap", type=int, default=CARDS_CAP,
                                help=f"Call cap (at most {CARDS_CAP})")
            parser.add_argument("--pilot", type=int, default=None, help="Only the first N units")
        if name in ("rule-graph-v3-aliases-publish", "rule-graph-v3-aliases-audit",
                    "rule-graph-v3-gt-link-publish", "rule-graph-v3-cards-publish",
                    "rule-graph-v3-cards-audit"):
            parser.add_argument("--release", required=True, help="Name under data/indexes")
        if name == "rule-graph-v3-resume":
            parser.add_argument("--note", required=True)
            parser.add_argument("--layer", default=LINKS_DIR,
                                help="Ledger directory: links or a verify run name")
        if name == "rule-graph-v3-publish":
            parser.add_argument("--round", type=int, required=True)
            parser.add_argument("--release", required=True, help="Name under data/indexes")
            parser.add_argument("--gate-receipt", type=Path, required=True,
                                help="Passed G-graph receipt measured on this round's staging")
        if name == "rule-graph-v3-compile":
            parser.add_argument("--round", type=int, default=2,
                                help="Audit round N >= 2 writes round-N/")
            parser.add_argument("--run", default="verify", help="Verify run whose edges to use")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _tree(root: Path) -> TreeIndex:
    return TreeIndex.from_citation_tree(root / TREE_BUNDLE / "citation-tree.json")


def _units(args: argparse.Namespace, tree: TreeIndex) -> list[graph_v3_links.LinkUnit]:
    units = graph_v3_links.link_units(tree)
    if args.pilot is not None:
        units = graph_v3_links.select_pilot(units, args.pilot)
    if args.match:
        units = [u for u in units if args.match in u.unit_id]
    return units


def _curated_publish(args: argparse.Namespace, root: Path, tree: TreeIndex) -> None:
    base = graph_v3_release.load_release(root / args.base)
    curated = [graph_v3.GraphEdge.model_validate(json.loads(line)) for line in
               (root / args.curated).read_text("utf-8").splitlines() if line.strip()]
    problems = [p for e in curated for p in graph_v3.validate_edge(e, tree)]
    if problems:
        raise SystemExit(f"invalid curated edges: {problems[:3]}")
    removed: dict[str, str] = {}
    extra = {"status": "CANDIDATE_NOT_SERVED", "decision": "ADR-0129",
             "curatedSource": args.curated.as_posix()}
    if args.remove is not None:
        for line in (root / args.remove).read_text("utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                removed[str(row["edgeId"])] = str(row["reason"])
        extra["removedSource"] = args.remove.as_posix()
    try:
        manifest = graph_v3_extension.publish_extension(
            base, root / args.base, (), None, root / "data/indexes" / args.release, extra,
            curated=curated, removed=removed)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(json.dumps({k: manifest[k] for k in ("releaseId", "edges", "curated")}
                     | {"removed": len(manifest["removed"])}, ensure_ascii=False))


def _plan(tree: TreeIndex) -> None:
    units = graph_v3_links.link_units(tree)
    sizes = sorted(sum(len(m.content) for m in graph_v3_links.link_messages(u, tree))
                   for u in units)
    print(json.dumps({"units": len(units),
                      "byDocument": Counter(u.article.split(":")[1] for u in units),
                      "promptChars": {"median": sizes[len(sizes) // 2], "max": sizes[-1]},
                      "callsAtOnePerUnit": len(units), "cap": LINK_CAP}, ensure_ascii=False))


def _live(args: argparse.Namespace, root: Path, output: Path, tree: TreeIndex) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    if args.cap > LINK_CAP:
        raise SystemExit(f"--cap may not exceed the approved {LINK_CAP} calls")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    layer = output / (LINKS_DIR if args.command == "rule-graph-v3-links" else args.run)
    shard = _shard(args.shard) if args.shard else None
    if shard is not None:
        if args.command != "rule-graph-v3-verify":
            raise SystemExit("--shard is only for rule-graph-v3-verify")
        layer = layer / f"shard-{shard[0]}-of-{shard[1]}"
    caller = deepseek_caller(dict(os.environ), layer, max_tokens=32768, reasoning_effort="high")
    # One envelope line covers every ledger of this build; a shard gets an equal share of what
    # is left so N concurrent processes cannot overrun it together.
    left = args.cap - _all_calls(output)
    cap = caller.calls + (left // shard[1] if shard else left)
    if args.command == "rule-graph-v3-links":
        graph_v3_links.extract_links(caller, _units(args, tree), tree, output / LINKS_RAW, cap=cap)
    else:
        proposals, _ = graph_v3_links.load_link_edges(output / LINKS_RAW)
        units = graph_v3_verify.verify_units(proposals, tree)
        if args.pilot is not None:
            units = units[:args.pilot]
        if args.match:
            units = [u for u in units if args.match in u.unit_id]
        sinks = _verify_sinks(output, args.run)
        sink = output / f"{args.run}-raw.jsonl"
        if shard is not None:
            units = [u for i, u in enumerate(units) if i % shard[1] == shard[0]]
            sink = output / f"{args.run}-raw.shard-{shard[0]}-of-{shard[1]}.jsonl"
        graph_v3_verify.verify_edges(caller, units, tree, sink, cap=cap, rubric=args.rubric,
                                     done_elsewhere=[s for s in sinks if s != sink])
    print(f"DeepSeek attempts: this ledger {caller.calls}, whole build {_all_calls(output)}, "
          f"cap {args.cap}")


def _shard(text: str) -> tuple[int, int]:
    index, _, count = text.partition("/")
    if not (index.isdigit() and count.isdigit() and 0 <= int(index) < int(count) <= 16):
        raise SystemExit("--shard must be I/N with 0 <= I < N <= 16")
    return int(index), int(count)


def _verify_sinks(output: Path, run: str) -> list[Path]:
    if not run.replace("-", "").isalnum():
        raise SystemExit("--run must be letters, digits and dashes")
    return sorted(output.glob(f"{run}-raw*.jsonl"))


def _all_calls(output: Path) -> int:
    """Attempts in every ledger of this build (links, verify and verify shards)."""
    return sum(1 for ledger in sorted(output.glob("**/ledger.jsonl"))
               for line in ledger.read_text("utf-8").splitlines()
               if line and json.loads(line).get("status") != "RESUME")


def staging_edges(root: Path, output: Path, tree: TreeIndex, run: str = "verify"
                  ) -> tuple[list[graph_v3.GraphEdge], dict[str, Any]]:
    from edu_law_rag.retrieval.rule_graph import release_v2

    references = graph_v3.reference_edges(tree)
    l4 = release_v2.collect(root / L4_BUILD, tree, list(tree.families))
    versions = graph_v3.version_edges(l4.edges, tree)
    model: list[graph_v3.GraphEdge] = []
    failed: Any = 0
    if _verify_sinks(output, run):
        model, failed = graph_v3_verify.load_verified(_verify_sinks(output, run))
    elif (output / LINKS_RAW).exists():
        model, failed = graph_v3_links.load_link_edges(output / LINKS_RAW)
    edges: dict[str, graph_v3.GraphEdge] = {}
    for edge in [*references, *versions, *model]:
        if not graph_v3.validate_edge(edge, tree):
            edges.setdefault(edge.edge_id, edge)
    counts = {"edges": len(edges),
              "byRelationMethod": Counter(f"{e.relation.value}/{e.method.value}"
                                          for e in edges.values()),
              "modelEdgesSource": [s.name for s in _verify_sinks(output, run)] or [LINKS_RAW],
              "modelUnitsFailed": failed}
    return list(edges.values()), counts


def render_sheet(edges: dict[str, graph_v3.GraphEdge], sample: dict[str, list[str]],
                 tree: TreeIndex) -> str:
    lines = ["# Audit Graph v3 (T163B)", "",
             "Đánh dấu true khi quan hệ đúng như văn bản thể hiện (đúng hai đầu, đúng nhãn), "
             "false nếu sai, trong `review-template.json`.", ""]
    for layer, ids in sample.items():
        lines += [f"## {layer} ({len(ids)})", ""]
        for edge_id in ids:
            edge = edges[edge_id]
            lines += [f"### {edge_id} — {edge.relation.value}",
                      f"- Nguồn `{edge.source}`: {tree.text(edge.source)[:600]}",
                      f"- Trích: «{edge.quote}»",
                      f"- Đích `{edge.target}`: {tree.text(edge.target)[:600]}"]
            if edge.note:
                lines.append(f"- Lý do model: {edge.note}")
            lines.append("")
    return "\n".join(lines) + "\n"


def _compile(root: Path, output: Path, tree: TreeIndex, round_number: int, run: str) -> None:
    if round_number < 2:
        raise SystemExit("Round 1 is audited and frozen at the top level; compile round >= 2")
    build = output
    output = build / f"round-{round_number}"
    if output.exists():
        raise SystemExit(f"{output} exists; audits are never overwritten")
    exclude = graph_v3_release.earlier_audited(build, round_number)
    edges, counts = staging_edges(root, build, tree, run)
    by_id = {e.edge_id: e for e in edges}
    sample = graph_v3.audit_sample(edges, graph_v3_release.round_seed(round_number), exclude)
    counts["auditRound"] = round_number
    counts["auditExcludedEarlier"] = len(exclude)
    _write(output / STAGING, "".join(
        json.dumps(e.model_dump(mode="json", by_alias=True), ensure_ascii=False) + "\n"
        for e in sorted(edges, key=lambda e: e.edge_id)))
    inputs = {p.as_posix(): _sha(root / p) for p in (
        TREE_BUNDLE / "citation-tree.json", L4_BUILD / "versioning" / "versions-raw.jsonl")}
    for raw in [build / LINKS_RAW, *_verify_sinks(build, run)]:
        if raw.exists():
            inputs[raw.relative_to(root).as_posix()] = _sha(raw)
    _write(output / "staging-counts.json", json.dumps(
        {**counts, "schemaVersion": graph_v3.SCHEMA_VERSION, "inputs": inputs,
         "stagingSha256": _sha(output / STAGING)}, ensure_ascii=False, indent=1) + "\n")
    audit = output / "audit"
    _write(audit / "sample.json", json.dumps(sample, ensure_ascii=False, indent=1) + "\n")
    _write(audit / "review-template.json", json.dumps(
        {layer: {i: None for i in ids} for layer, ids in sample.items()}, indent=1) + "\n")
    _write(audit / "sample-sheet.md", render_sheet(by_id, sample, tree))
    print(json.dumps(counts, ensure_ascii=False))


def _publish(args: argparse.Namespace, root: Path, output: Path) -> None:
    round_dir = output / f"round-{args.round}"
    receipt_path = (root / args.gate_receipt).resolve()
    receipt = json.loads(receipt_path.read_text("utf-8"))
    staging = (round_dir / STAGING).relative_to(root).as_posix()
    if receipt.get("passed") is not True or receipt["inputs"].get(staging) != _sha(
            round_dir / STAGING):
        raise SystemExit("The gate receipt must pass and be measured on this round's staging")
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise SystemExit("Releases must stay inside data/indexes")
    ledgers = {p.relative_to(root).as_posix(): _sha(p)
               for p in sorted(output.glob("**/ledger.jsonl"))}
    manifest = graph_v3_release.publish(round_dir, destination, {
        "decision": "ADR-0114", "model": "deepseek-flash", "reasoningEffort": "high",
        "deepseekAttempts": _all_calls(output), "callCap": LINK_CAP, "ledgers": ledgers,
        "gateReceipt": {"path": receipt_path.relative_to(root).as_posix(),
                        "sha256": _sha(receipt_path)}})
    print(json.dumps({k: manifest[k] for k in ("releaseId", "edges", "byRelationMethod",
                                               "auditPrecision", "droppedAuditFalse")},
                     ensure_ascii=False))


def _rule_graph_v1(root: Path) -> Any:
    from edu_law_rag.retrieval.rule_graph.release import load_rule_graph

    return load_rule_graph(root / RULE_GRAPH_V1)


def _aliases(args: argparse.Namespace, root: Path, output: Path) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    if args.cap > ALIAS_CAP:
        raise SystemExit(f"--cap may not exceed the approved {ALIAS_CAP} alias calls")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    graph = _rule_graph_v1(root)
    units = concept_aliases.alias_units(graph)
    if args.pilot is not None:
        units = units[:args.pilot]
    caller = deepseek_caller(dict(os.environ), output / ALIASES_DIR, max_tokens=32768,
                             reasoning_effort="high")
    # Both the alias line and the build envelope bound this run.
    cap = min(caller.calls + LINK_CAP - _all_calls(output), args.cap)
    concept_aliases.extract_aliases(caller, units, graph, output / ALIASES_RAW, cap=cap)


def _aliases_publish(args: argparse.Namespace, root: Path, output: Path) -> None:
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise SystemExit("Releases must stay inside data/indexes")
    graph = _rule_graph_v1(root)
    ledger = output / ALIASES_DIR / "ledger.jsonl"
    manifest = concept_aliases.publish(output / ALIASES_RAW, graph, destination, {
        "decision": "ADR-0115", "model": "deepseek-flash", "reasoningEffort": "high",
        "aliasCalls": sum(1 for line in ledger.read_text("utf-8").splitlines()
                          if line and json.loads(line).get("status") != "RESUME"),
        "aliasCap": ALIAS_CAP, "ledger": {"path": ledger.relative_to(root).as_posix(),
                                          "sha256": _sha(ledger)}})
    print(json.dumps({k: manifest[k] for k in ("releaseId", "concepts", "aliases", "proposed",
                                               "dropped", "failedUnits")}, ensure_ascii=False))


def _aliases_audit(args: argparse.Namespace, root: Path, output: Path,
                   folder: str = "aliases-audit") -> None:
    graph = _rule_graph_v1(root)
    release = root / "data/indexes" / args.release
    aliases = (concept_cards.load_cards(release, graph)[1] if folder == "cards-audit"
               else concept_aliases.load_aliases(release, graph))
    audit = output / folder
    sample = concept_aliases.audit_sample(aliases, graph)
    template = audit / "review-template.json"
    if not template.exists():
        recorded_sample = {"release": args.release, "seed": concept_aliases.AUDIT_SEED,
                           "aliases": sample}
        _write(audit / "sample.json", json.dumps(recorded_sample, ensure_ascii=False,
                                                 indent=1) + "\n")
        _write(audit / "sample-sheet.md", concept_aliases.audit_sheet(sample, graph))
        _write(template, json.dumps({key: None for key in sample}, ensure_ascii=False,
                                    indent=1) + "\n")
    recorded = json.loads((audit / "sample.json").read_text("utf-8"))["aliases"]
    if recorded != sample:
        raise SystemExit("Audit sample differs from the release; keep the recorded sample")
    review = json.loads(template.read_text("utf-8"))
    print(json.dumps({"sample": len(sample),
                      "precision": concept_aliases.precision(sample, review),
                      "unreviewed": sum(review.get(k) is None for k in sample)}))


def _cards(args: argparse.Namespace, root: Path, output: Path) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    if args.cap > CARDS_CAP:
        raise SystemExit(f"--cap may not exceed the approved {CARDS_CAP} card calls")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    graph = _rule_graph_v1(root)
    proposed = concept_aliases.load_aliases(root / "data/indexes" / ALIASES_V1, graph)
    units = concept_cards.card_units(graph)
    if args.pilot is not None:
        units = units[:args.pilot]
    caller = deepseek_caller(dict(os.environ), output / CARDS_DIR, max_tokens=32768,
                             reasoning_effort="high")
    cap = min(caller.calls + LINK_CAP - _all_calls(output), args.cap)
    concept_cards.extract_cards(caller, units, graph, proposed, output / CARDS_RAW, cap=cap)
    print(f"DeepSeek attempts: cards {caller.calls}, whole build {_all_calls(output)}")


def _cards_publish(args: argparse.Namespace, root: Path, output: Path) -> None:
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise SystemExit("Releases must stay inside data/indexes")
    graph = _rule_graph_v1(root)
    ledger = output / CARDS_DIR / "ledger.jsonl"
    source = root / "data/indexes" / ALIASES_V1
    manifest = concept_cards.publish(output / CARDS_RAW, graph, destination, {
        "decision": "ADR-0115", "model": "deepseek-flash", "reasoningEffort": "high",
        "cardCalls": sum(1 for line in ledger.read_text("utf-8").splitlines()
                         if line and json.loads(line).get("status") != "RESUME"),
        "cardCap": CARDS_CAP, "aliasSource": {"release": ALIASES_V1,
                                              "manifestSha256": _sha(source / "manifest.json")},
        "ledger": {"path": ledger.relative_to(root).as_posix(), "sha256": _sha(ledger)}})
    print(json.dumps({k: manifest[k] for k in ("releaseId", "concepts", "aliasesJudged",
                                               "aliasesKept", "failedUnits")},
                     ensure_ascii=False))


def _book_index(root: Path, tree: TreeIndex) -> tuple[Any, Any]:
    from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex
    from edu_law_rag.retrieval.hierarchical_rag.concept_linking import ConceptLinker

    graph = _rule_graph_v1(root)
    return BookIndex(tree, graph), ConceptLinker(graph.vocabulary.concepts)


def _generic_index(root: Path, tree: TreeIndex) -> tuple[Any, Any, list[str]]:
    """T164 P1: the index with the v1 repairs applied and its generic-only provisions."""
    index, linker = _book_index(root, tree)
    release = root / "data/indexes" / GT_LINK_V1
    gt_link_repair.apply_repairs(index, gt_link_repair.load_repairs(release, index))
    return index, linker, gt_link_repair.generic_only(index)


def _gt_link(args: argparse.Namespace, root: Path, output: Path, tree: TreeIndex) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    if args.cap > GT_LINK_CAP:
        raise SystemExit(f"--cap may not exceed the approved {GT_LINK_CAP} repair calls")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    if args.generic:
        index, linker, nodes = _generic_index(root, tree)
        units = gt_link_repair.repair_units(index, nodes, "gt-link-generic")
        folder, sink = GT_LINK_GENERIC_DIR, GT_LINK_GENERIC_RAW
        stage = gt_link_repair.STAGE_GENERIC
    else:
        index, linker = _book_index(root, tree)
        units = gt_link_repair.repair_units(index)
        folder, sink, stage = GT_LINK_DIR, GT_LINK_RAW, gt_link_repair.STAGE
    caller = deepseek_caller(dict(os.environ), output / folder, max_tokens=32768,
                             reasoning_effort="high")
    cap = min(caller.calls + LINK_CAP - _all_calls(output), args.cap)
    gt_link_repair.extract_repairs(caller, units, index, linker, output / sink, cap=cap,
                                   stage=stage)


def _gt_link_publish(args: argparse.Namespace, root: Path, output: Path,
                     tree: TreeIndex) -> None:
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise SystemExit("Releases must stay inside data/indexes")
    targets: list[str] | None = None
    inherit: Path | None = None
    folder, sink = GT_LINK_DIR, GT_LINK_RAW
    if args.generic:
        _, _, targets = _generic_index(root, tree)
        inherit = root / "data/indexes" / GT_LINK_V1
        folder, sink = GT_LINK_GENERIC_DIR, GT_LINK_GENERIC_RAW
    index, _ = _book_index(root, tree)  # links are checked against the unrepaired index
    ledger = output / folder / "ledger.jsonl"
    manifest = gt_link_repair.publish(output / sink, index, destination, {
        "decision": "ADR-0116" if args.generic else "ADR-0115", "model": "deepseek-flash",
        "reasoningEffort": "high",
        "repairCalls": sum(1 for line in ledger.read_text("utf-8").splitlines()
                           if line and json.loads(line).get("status") != "RESUME"),
        "repairCap": GT_LINK_CAP, "ledger": {"path": ledger.relative_to(root).as_posix(),
                                             "sha256": _sha(ledger)}},
        targets=targets, inherit=inherit)
    print(json.dumps({k: manifest[k] for k in ("releaseId", "gaps", "provisionsLinked", "links",
                                               "failedUnits")}, ensure_ascii=False))


def _name_encoder(root: Path) -> Any:
    from edu_law_rag.retrieval.hierarchical_rag.bundle import HierarchicalRAGConfig
    from edu_law_rag.retrieval.hierarchical_rag.encoder import load_encoder

    return load_encoder(root, HierarchicalRAGConfig(bundle_path=TREE_BUNDLE).model_cache_path)


def _equivalence(args: argparse.Namespace, root: Path, output: Path) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    limit = EQUIVALENCE_V2_CAP if args.revision == "v2" else EQUIVALENCE_CAP
    if args.cap > limit:
        raise SystemExit(f"--cap may not exceed the approved {limit} calls")
    folder, raw, _ = EQUIVALENCE_PATHS[args.revision]
    graph = _rule_graph_v1(root)
    candidates = output / EQUIVALENCE_DIR / "candidates.json"
    if args.revision == "v2":  # the same candidate set as v1, read back (no re-embedding)
        pairs = {(r["a"], r["b"]): tuple(r["sources"])
                 for r in json.loads(candidates.read_text("utf-8"))}
    else:
        encoder = _name_encoder(root)
        pairs = concept_equivalence.candidate_pairs(graph, encoder.embed_documents)
        _write(candidates, json.dumps(
            [{"a": a, "b": b, "sources": list(s)} for (a, b), s in pairs.items()],
            ensure_ascii=False, indent=1) + "\n")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    caller = deepseek_caller(dict(os.environ), output / folder, max_tokens=32768,
                             reasoning_effort="high")
    cap = min(caller.calls + LINK_CAP - _all_calls(output), args.cap)
    concept_equivalence.extract_pairs(
        caller, concept_equivalence.pair_units(pairs, args.revision), graph, output / raw,
        cap=cap, revision=args.revision)
    open_pairs = concept_equivalence.write_ambiguous(
        output / raw, graph, output / folder / "ambiguous-for-review.json")
    print(f"DeepSeek attempts: equivalence {caller.calls}, whole build {_all_calls(output)}; "
          f"{len(pairs)} pairs, {open_pairs} UNSURE for the delegated reviewer")


def _equivalence_verify(args: argparse.Namespace, root: Path, output: Path) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    graph = _rule_graph_v1(root)
    data = json.loads((root / "data/indexes" / args.release / concept_equivalence.EQUIVALENCE)
                      .read_text("utf-8"))
    if "links" not in data:
        raise SystemExit("Verification reads a v2 release (direct SAME links)")
    load_dotenv(root / ".env", override=False)  # credentials are never logged
    folder, raw = EQUIVALENCE_VERIFY
    caller = deepseek_caller(dict(os.environ), output / folder, max_tokens=32768,
                             reasoning_effort="high")
    cap = min(caller.calls + LINK_CAP - _all_calls(output), EQUIVALENCE_VERIFY_CAP)
    concept_equivalence.extract_verify(caller, concept_equivalence.verify_units(data["links"]),
                                       graph, output / raw, cap=cap)
    rejected = concept_equivalence.rejected_by_verify(output / raw)
    print(f"DeepSeek attempts: verify {caller.calls}, whole build {_all_calls(output)}; "
          f"{len(data['links'])} SAME pairs, {len(rejected)} rejected")


def _equivalence_publish(args: argparse.Namespace, root: Path, output: Path) -> None:
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise SystemExit("Releases must stay inside data/indexes")
    decisions: dict[str, str] = {}
    if args.decisions is not None:
        reviewed = json.loads((root / args.decisions).read_text("utf-8"))["pairs"]
        decisions = {row["key"]: row["decision"] for row in reviewed if row.get("decision")}
        if not set(decisions.values()) <= set(concept_equivalence.RELATIONS) - {"UNSURE"}:
            raise SystemExit("Delegated decisions must be SAME/BROADER/NARROWER/RELATED/DIFFERENT")
    graph = _rule_graph_v1(root)
    folder, raw, _ = EQUIVALENCE_PATHS[args.revision]
    ledger = output / folder / "ledger.jsonl"
    verified = output / EQUIVALENCE_VERIFY[1] if args.verified else None
    if verified is not None:
        rows = [json.loads(x) for x in verified.read_text("utf-8").splitlines() if x]
        if args.revision != "v2" or any(r["status"] != "OK" for r in rows):
            raise SystemExit("--verified needs a v2 verify sink with every unit OK")
    manifest = concept_equivalence.publish(output / raw, graph, destination, {
        "decision": "ADR-0116", "model": "deepseek-flash", "reasoningEffort": "high",
        "equivalenceCalls": sum(1 for line in ledger.read_text("utf-8").splitlines()
                                if line and json.loads(line).get("status") != "RESUME"),
        "equivalenceCap": EQUIVALENCE_V2_CAP if args.revision == "v2" else EQUIVALENCE_CAP,
        "revision": args.revision,
        "ledger": {"path": ledger.relative_to(root).as_posix(), "sha256": _sha(ledger)},
        **({"decisions": {"path": args.decisions.as_posix(),
                          "sha256": _sha(root / args.decisions)}} if args.decisions else {})},
        decisions, revision=args.revision, verified=verified,
        audit=root / args.audit if args.audit is not None else None,
        links_sink=(output / EQUIVALENCE_PATHS[args.links_from][1]
                    if args.links_from is not None else None))
    print(json.dumps({k: manifest[k] for k in ("releaseId", "pairsJudged", "relations",
                                               "classes", "aliasesRemoved", "unsureOpen",
                                               "failedUnits")}, ensure_ascii=False))


def _equivalence_audit(args: argparse.Namespace, root: Path, output: Path) -> None:
    graph = _rule_graph_v1(root)
    release = root / "data/indexes" / args.release
    data = json.loads((release / concept_equivalence.EQUIVALENCE).read_text("utf-8"))
    # A v2 release is audited on the links it serves (after verification), not on every SAME.
    judged = ([{"a": a, "b": b, "relation": "SAME"} for a, b in data["links"]]
              if "links" in data else data["pairs"])
    sample = concept_equivalence.audit_sample(judged)
    audit = output / EQUIVALENCE_PATHS[args.revision][2]
    template = audit / "review-template.json"
    if not template.exists():
        concepts = {c.concept_id: c for c in graph.vocabulary.concepts}
        lines = ["# Audit cặp khái niệm SAME (ADR-0116 P1)", "",
                 "Mỗi dòng: A và B có thật là **cùng một khái niệm** trong quy chế? Điền "
                 "`true`/`false` vào `review-template.json`.", ""]
        for number, key in enumerate(sample, 1):
            a, b = key.split("|")
            lines += [f"## E{number}. {concepts[a].label} ⇔ {concepts[b].label}",
                      f"- key: `{key}`",
                      *(f"- A: {q}" for q in concept_aliases._quotes(graph, a)),
                      *(f"- B: {q}" for q in concept_aliases._quotes(graph, b)), ""]
        _write(audit / "sample.json", json.dumps({"release": args.release,
                                                  "seed": concept_equivalence.AUDIT_SEED,
                                                  "pairs": sample}, ensure_ascii=False,
                                                 indent=1) + "\n")
        _write(audit / "sample-sheet.md", "\n".join(lines) + "\n")
        _write(template, json.dumps({key: None for key in sample}, ensure_ascii=False,
                                    indent=1) + "\n")
    recorded = json.loads((audit / "sample.json").read_text("utf-8"))["pairs"]
    if recorded != sample:
        raise SystemExit("Audit sample differs from the release; keep the recorded sample")
    review = json.loads(template.read_text("utf-8"))
    print(json.dumps({"sample": len(sample),
                      "precision": concept_aliases.precision(sample, review),
                      "unreviewed": sum(review.get(k) is None for k in sample)}))


def dispatch_rule_graph_v3_command(args: argparse.Namespace, root: Path,
                                   _config: Path) -> int | None:
    if args.command not in HELP:
        return None
    output = (root / args.output_dir).resolve()
    if not output.is_relative_to((root / "data/reports").resolve()):
        raise ValueError("Rule graph build outputs must stay under data/reports")
    if args.command == "rule-graph-v3-resume":
        from edu_law_rag.retrieval.rule_graph.calls import CallLedger

        CallLedger(output / args.layer).record_resume(args.note)
        print("Resume recorded")
        return 0
    tree = _tree(root)
    if args.command == "rule-graph-v3-plan":
        _plan(tree)
    elif args.command == "rule-graph-v3-curated-publish":
        _curated_publish(args, root, tree)
    elif args.command in ("rule-graph-v3-links", "rule-graph-v3-verify"):
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0114)")
        _live(args, root, output, tree)
    elif args.command == "rule-graph-v3-publish":
        _publish(args, root, output)
    elif args.command == "rule-graph-v3-aliases":
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0115)")
        _aliases(args, root, output)
    elif args.command == "rule-graph-v3-aliases-publish":
        _aliases_publish(args, root, output)
    elif args.command == "rule-graph-v3-aliases-audit":
        _aliases_audit(args, root, output)
    elif args.command == "rule-graph-v3-gt-link":
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0115)")
        _gt_link(args, root, output, tree)
    elif args.command == "rule-graph-v3-gt-link-publish":
        _gt_link_publish(args, root, output, tree)
    elif args.command == "rule-graph-v3-cards":
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0115)")
        _cards(args, root, output)
    elif args.command == "rule-graph-v3-cards-publish":
        _cards_publish(args, root, output)
    elif args.command == "rule-graph-v3-cards-audit":
        _aliases_audit(args, root, output, "cards-audit")
    elif args.command == "rule-graph-v3-equivalence":
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0116)")
        _equivalence(args, root, output)
    elif args.command == "rule-graph-v3-equivalence-publish":
        _equivalence_publish(args, root, output)
    elif args.command == "rule-graph-v3-equivalence-verify":
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0116)")
        _equivalence_verify(args, root, output)
    elif args.command == "rule-graph-v3-equivalence-audit":
        _equivalence_audit(args, root, output)
    else:
        _compile(root, output, tree, args.round, args.run)
    return 0


__all__ = ["LINK_CAP", "dispatch_rule_graph_v3_command", "register_rule_graph_v3_commands",
           "staging_edges"]
