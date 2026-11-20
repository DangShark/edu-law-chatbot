"""``edu-law-rag rule-graph-*``: Legal Rule Graph v1 build steps (ADR-0104, T150)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from edu_law_rag.retrieval.rule_graph.calls import RuleGraphCaller
from edu_law_rag.retrieval.rule_graph.contracts import ConceptVocabulary
from edu_law_rag.retrieval.rule_graph.release import ALIGNMENTS_RAW, RULES_RAW
from edu_law_rag.retrieval.rule_graph.tree import TreeIndex

TREE_BUNDLE = Path("data/indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261017")
OUTPUT = Path("data/reports/t150-legal-rule-graph")
HELP = {
    "rule-graph-terms": "T150C step 1: DeepSeek term lists per Article (live API)",
    "rule-graph-cluster": "T150C step 2: group unique terms by the pinned embedding (0 LLM)",
    "rule-graph-concepts": "T150C step 3: DeepSeek canonical concepts per batch (live API)",
    "rule-graph-vocabulary": "T150C step 4: candidate vocabulary and review statistics (0 LLM)",
    "rule-graph-lock-vocabulary": "T150C step 5: apply the review and lock the vocabulary (0 LLM)",
    "rule-graph-rules": "T150D: DeepSeek rule cards per evidence family (live API)",
    "rule-graph-references": "T150E: classify explicit cross-references (live API)",
    "rule-graph-align": "T150E: cross-version alignment with structured changes (live API)",
    "rule-graph-resume": "Record the investigation that lets a stopped build continue (0 LLM)",
    "rule-graph-compile": "T150F: re-validate, degree STOP, stratified audit sample (0 LLM)",
    "rule-graph-publish": "T150F: publish an immutable release if the audit passes (0 LLM)",
}
LIVE = {"rule-graph-terms", "rule-graph-concepts", "rule-graph-rules", "rule-graph-references",
        "rule-graph-align"}
T143_CANDIDATES = Path("data/reports/t143-graph-v2-alignment/candidates.json")


def register_rule_graph_commands(subcommands: Any) -> None:
    for name, text in HELP.items():
        parser = subcommands.add_parser(name, help=text)
        parser.add_argument("--repository-root", type=Path, default=Path.cwd())
        parser.add_argument("--output-dir", type=Path, default=OUTPUT)
        if name in LIVE:
            parser.add_argument("--confirm-live-api", action="store_true")
            parser.add_argument("--limit", type=int, default=None,
                                help="Only the first N units (smoke run); resumable")
            parser.add_argument("--retry-failed", action="store_true",
                                help="Documented repair pass for units whose latest row FAILED")
        if name == "rule-graph-rules":
            parser.add_argument("--seed-from", type=Path, default=None,
                                help="Carry over valid families from a previous sink (once)")
        if name == "rule-graph-lock-vocabulary":
            parser.add_argument("--review", type=Path, required=True)
        if name == "rule-graph-publish":
            parser.add_argument("--audit-review", type=Path, required=True)
            parser.add_argument("--release", required=True)
        if name == "rule-graph-resume":
            parser.add_argument("--note", required=True,
                                help="Cause of the stop and the fix (recorded in the ledger)")


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text("utf-8").splitlines() if x]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def locked_vocabulary(vocab_dir: Path) -> ConceptVocabulary:
    lock = json.loads((vocab_dir / "concepts-v1.lock.json").read_text("utf-8"))
    path = vocab_dir / "concepts-v1.json"
    if _sha(path) != lock["sha256"]:
        raise ValueError("Locked vocabulary hash mismatch")
    return ConceptVocabulary.model_validate_json(path.read_text("utf-8"))


def _live(args: argparse.Namespace, root: Path, output: Path, tree: TreeIndex) -> None:
    from dotenv import load_dotenv

    from edu_law_rag.retrieval.rule_graph import rules, vocabulary
    from edu_law_rag.retrieval.rule_graph.calls import deepseek_caller

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    vocab_dir = output / "vocabulary"
    caller: RuleGraphCaller
    if args.command == "rule-graph-terms":
        caller = deepseek_caller(dict(os.environ), output)
        units = vocabulary.article_units(tree)[:args.limit]
        vocabulary.extract_terms(caller, units, vocab_dir / "terms.jsonl")
    elif args.command == "rule-graph-concepts":
        caller = deepseek_caller(dict(os.environ), output)
        groups = json.loads((vocab_dir / "groups.json").read_text("utf-8"))["groups"]
        vocabulary.consolidate(caller, groups[:args.limit], vocab_dir / "concepts.jsonl")
    elif args.command == "rule-graph-references":
        from edu_law_rag.retrieval.rule_graph import references

        caller = deepseek_caller(dict(os.environ), output)
        found = references.mentions(tree)[:args.limit]
        references.extract_references(caller, found, tree, output / "references" /
                                      "references-raw.jsonl")
    elif args.command == "rule-graph-align":
        import numpy as np

        from edu_law_rag.retrieval.rule_graph import alignment

        vectors = np.load(root / TREE_BUNDLE / "vectors.npz")
        family_ids = [str(i) for i in vectors["ids__families"]]
        t143 = json.loads((root / T143_CANDIDATES).read_text("utf-8"))["candidates"]
        pairs = [(c["left"], c["right"]) for c in t143 if c["kind"] in ("ARTICLE", "CLAUSE")]
        work = alignment.alignment_units(tree, family_ids, vectors["vectors__families"], pairs)
        caller = deepseek_caller(dict(os.environ), output)
        alignment.extract_alignments(caller, work[:args.limit], tree, output / ALIGNMENTS_RAW,
                                     retry_failed=args.retry_failed)
    else:
        locked = locked_vocabulary(vocab_dir)
        caller = deepseek_caller(dict(os.environ), output, max_tokens=16384)
        if args.seed_from is not None:
            print(rules.seed_from_previous(output / args.seed_from, output / RULES_RAW, tree,
                                           locked))
        families = rules.family_units(tree, locked)[:args.limit]
        rules.extract_rules(caller, families, tree, locked, output / RULES_RAW,
                            retry_failed=args.retry_failed)
    print(f"DeepSeek attempts in ledger: {caller.calls}")


def _cluster(root: Path, vocab_dir: Path, tree: TreeIndex) -> None:
    import numpy as np

    from edu_law_rag.retrieval.hierarchical_rag.bundle import HierarchicalRAGConfig
    from edu_law_rag.retrieval.hierarchical_rag.encoder import load_encoder
    from edu_law_rag.retrieval.rule_graph import vocabulary

    stats = vocabulary.term_stats(_jsonl(vocab_dir / "terms.jsonl"))
    encoder = load_encoder(root, HierarchicalRAGConfig(bundle_path=TREE_BUNDLE).model_cache_path)
    groups = vocabulary.cluster_terms(
        stats, lambda texts: np.asarray(encoder.embed_documents(texts)))
    _write_json(vocab_dir / "groups.json", {
        "treeSha256": tree.source_sha256, "terms": len(stats), "groups": groups,
        "stats": [s.__dict__ for s in stats]})
    print(f"{len(stats)} unique terms -> {len(groups)} groups")


def _candidate(vocab_dir: Path, tree: TreeIndex) -> None:
    from edu_law_rag.retrieval.rule_graph import vocabulary

    rows = [r for r in _jsonl(vocab_dir / "concepts.jsonl") if r["status"] == "OK"]
    stats_rows = json.loads((vocab_dir / "groups.json").read_text("utf-8"))["stats"]
    surfaces = {row["key"]: row["surfaces"][0] for row in stats_rows}
    candidate, concept_stats = vocabulary.build_vocabulary(rows, surfaces, tree)
    (vocab_dir / "vocabulary-candidate.json").write_text(
        candidate.model_dump_json(by_alias=True, indent=1) + "\n", encoding="utf-8")
    _write_json(vocab_dir / "vocabulary-stats.json", concept_stats)
    print(f"{len(candidate.concepts)} concepts, {sum(c.stop for c in candidate.concepts)} STOP")


def _lock(review_path: Path, vocab_dir: Path, tree: TreeIndex) -> None:
    from edu_law_rag.retrieval.rule_graph import vocabulary

    candidate_path = vocab_dir / "vocabulary-candidate.json"
    candidate = ConceptVocabulary.model_validate_json(candidate_path.read_text("utf-8"))
    locked = vocabulary.apply_review(candidate, json.loads(review_path.read_text("utf-8")))
    target = vocab_dir / "concepts-v1.json"
    if target.exists():
        raise ValueError("Vocabulary v1 is already locked; a change needs a new version")
    target.write_text(locked.model_dump_json(by_alias=True, indent=1) + "\n", encoding="utf-8")
    _write_json(vocab_dir / "concepts-v1.lock.json", {
        "sha256": _sha(target), "candidateSha256": _sha(candidate_path),
        "reviewSha256": _sha(review_path), "treeSha256": tree.source_sha256,
        "concepts": len(locked.concepts), "stop": sum(c.stop for c in locked.concepts)})
    print(f"Locked {len(locked.concepts)} concepts -> {target}")


def _release(args: argparse.Namespace, root: Path, output: Path, tree: TreeIndex) -> None:
    from edu_law_rag.retrieval.rule_graph import audit_sheet, release

    staging = release.collect(output, locked_vocabulary(output / "vocabulary"), tree)
    hubs = release.apply_degree_stop(staging)
    sample = release.audit_sample(staging)
    audit_dir = output / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    if args.command == "rule-graph-compile":
        _write_json(audit_dir / "sample.json", sample)
        (audit_dir / "sample-sheet.md").write_text(
            audit_sheet.render(staging, sample, tree), encoding="utf-8")
        _write_json(audit_dir / "staging-counts.json", {
            **staging.counts, "rules": len(staging.rules),
            "references": len(staging.references), "alignments": len(staging.alignments),
            "degreeStop": hubs})
        print(f"{len(staging.rules)} rules, {len(staging.references)} references, "
              f"{len(staging.alignments)} alignments; audit sample in {audit_dir}")
        return
    saved = json.loads((audit_dir / "sample.json").read_text("utf-8"))
    if saved != sample:
        raise ValueError("Staging changed since the audit sample was drawn; recompile and re-audit")
    review_path = args.audit_review.resolve()
    review = json.loads(review_path.read_text("utf-8"))
    destination = (root / "data/indexes" / args.release).resolve()
    if not destination.is_relative_to((root / "data/indexes").resolve()):
        raise ValueError("Releases must stay inside data/indexes")
    manifest = release.publish(staging, sample, review, destination, {
        "treeSha256": tree.source_sha256,
        "vocabularySha256": _sha(output / "vocabulary" / "concepts-v1.json"),
        "auditReviewSha256": _sha(review_path),
        "ledgerSha256": _sha(output / "ledger.jsonl"),
        "model": "deepseek-flash", "decision": "ADR-0104"})
    print(f"Published {manifest['releaseId']}: {manifest['counts']}")


def dispatch_rule_graph_command(args: argparse.Namespace, root: Path, _config: Path) -> int | None:
    if args.command not in HELP:
        return None
    output = (root / args.output_dir).resolve()
    if not output.is_relative_to((root / "data/reports").resolve()):
        raise ValueError("Rule graph build outputs must stay under data/reports")
    vocab_dir = output / "vocabulary"
    tree = TreeIndex.from_citation_tree(root / TREE_BUNDLE / "citation-tree.json")
    if args.command in LIVE:
        if not args.confirm_live_api:
            raise SystemExit("Live DeepSeek build steps require --confirm-live-api (ADR-0104)")
        _live(args, root, output, tree)
    elif args.command == "rule-graph-cluster":
        _cluster(root, vocab_dir, tree)
    elif args.command == "rule-graph-vocabulary":
        _candidate(vocab_dir, tree)
    elif args.command in ("rule-graph-compile", "rule-graph-publish"):
        _release(args, root, output, tree)
    elif args.command == "rule-graph-resume":
        from edu_law_rag.retrieval.rule_graph.calls import CallLedger

        CallLedger(output).record_resume(args.note)
        print("Resume recorded")
    else:
        _lock(args.review.resolve(), vocab_dir, tree)
    return 0
