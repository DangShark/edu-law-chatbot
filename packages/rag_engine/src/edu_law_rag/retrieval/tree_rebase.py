"""Rebase quoting artifacts onto a corrected clean Tree (clean-tree source corrections, 26/10).

``edu-law data correct-clean-tree`` fixes extraction errors in node texts and writes a new
Tree with a report (``changedNodes``). Every artifact that quotes a changed node — Legal Rule
Graph cards, alignments and evidence, HierarchicalRAG graph evidence — is moved onto the new text
here:
the smallest changed span of each node is found, and a quote

- before the span keeps its offsets,
- after the span is shifted by the length difference,
- covering the whole span gets the corrected text and end offset,
- cutting into the span is refused (it would need a new reading of the source).

A quote without offsets must still be found in the new text. Releases that only bind the Tree or
the Legal Rule Graph by hash/id are re-published with the new binding and their contents
unchanged. Every output is a new immutable directory; nothing is edited in place.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

NODE_KEYS = ("nodeId", "node_id")
TEXT_KEYS = ("text", "quote")


@dataclass(frozen=True)
class TextEdit:
    """One node's text before and after, and its smallest changed span ``[start, old_end)``."""

    node_id: str
    old: str
    new: str
    start: int
    old_end: int
    new_end: int

    @property
    def delta(self) -> int:
        return self.new_end - self.old_end


def text_edit(node_id: str, old: str, new: str) -> TextEdit:
    prefix = 0
    while prefix < min(len(old), len(new)) and old[prefix] == new[prefix]:
        prefix += 1
    suffix = 0
    while (suffix < min(len(old), len(new)) - prefix
           and old[len(old) - 1 - suffix] == new[len(new) - 1 - suffix]):
        suffix += 1
    return TextEdit(node_id, old, new, prefix, len(old) - suffix, len(new) - suffix)


def _tree_texts(path: Path) -> dict[str, str]:
    payload = json.loads(path.read_text("utf-8"))
    return {node["nodeId"]: node["normalizedText"]
            for document in payload["documents"] for node in document["nodes"]}


def load_edits(root: Path, report_path: Path) -> tuple[dict[str, TextEdit], dict[str, Any]]:
    """Edits of a clean-tree correction report, checked against both Trees it names."""
    report = json.loads((root / report_path).read_text("utf-8"))
    trees = {}
    for key in ("baseTree", "output"):
        path = root / report[key]["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != report[key]["sha256"]:
            raise ValueError(f"{report[key]['path']} differs from the correction report")
        trees[key] = _tree_texts(path)
    edits = {}
    for change in report["changedNodes"]:
        node = change["nodeId"]
        edits[node] = text_edit(node, trees["baseTree"][node], trees["output"][node])
    changed = {n for n in trees["output"] if trees["output"][n] != trees["baseTree"].get(n)}
    if changed != set(edits):
        raise ValueError("the corrected Tree changes nodes the report does not list")
    return edits, report


def rebase_quote(quote: Mapping[str, Any], edit: TextEdit, text_key: str) -> dict[str, Any]:
    """The quote moved onto ``edit.new``; refuses a quote that cuts into the changed span."""
    moved = dict(quote)
    text = str(quote[text_key])
    if "start" not in quote:
        if text in edit.new:
            return moved
        if edit.old.count(text) != 1:
            raise ValueError(f"{edit.node_id}: quote without offsets is not unique")
        start = edit.old.index(text)
        moved.update(start=start, end=start + len(text))
        moved = rebase_quote(moved, edit, text_key)
        del moved["start"], moved["end"]
        return moved
    start, end = int(quote["start"]), int(quote["end"])
    if edit.old[start:end] != text:
        raise ValueError(f"{edit.node_id}: quote offsets do not match the base Tree")
    if end <= edit.start:
        pass
    elif start >= edit.old_end:
        moved.update(start=start + edit.delta, end=end + edit.delta)
    elif start <= edit.start and end >= edit.old_end:
        moved.update(end=end + edit.delta)
    else:
        raise ValueError(f"{edit.node_id}: quote [{start}, {end}) cuts into the corrected span")
    moved[text_key] = edit.new[moved["start"]:moved["end"]]
    return moved


def rebase_json(value: Any, edits: Mapping[str, TextEdit]) -> tuple[Any, int]:
    """Every quote object (a node id key and a text key) on an edited node, moved; count."""
    if isinstance(value, list):
        items = [rebase_json(item, edits) for item in value]
        return [item for item, _ in items], sum(count for _, count in items)
    if not isinstance(value, dict):
        return value, 0
    node = next((value[k] for k in NODE_KEYS if k in value), None)
    text_key = next((k for k in TEXT_KEYS if isinstance(value.get(k), str)), None)
    count = 0
    if node in edits and text_key is not None:
        value = rebase_quote(value, edits[str(node)], text_key)
        count += 1
    out = {}
    for key, item in value.items():
        out[key], inner = rebase_json(item, edits)
        count += inner
    return out, count


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json_layout(raw: str) -> int | None:
    """The indent that reproduces ``raw`` (so unchanged files keep their bytes), else 1."""
    value = json.loads(raw)
    for indent in (None, 1, 2):
        if json.dumps(value, ensure_ascii=False, indent=indent) + "\n" == raw:
            return indent
    return 1


def _new_release(source: Path, destination: Path) -> None:
    if destination.exists():
        raise ValueError(f"{destination} exists; releases are immutable")
    shutil.copytree(source, destination)


def rebase_rule_graph(source: Path, destination: Path, edits: Mapping[str, TextEdit],
                      tree_sha256: str, provenance: Mapping[str, Any]) -> dict[str, Any]:
    """A Legal Rule Graph release with every quote of an edited node rebased."""
    _new_release(source, destination)
    manifest: dict[str, Any] = json.loads((source / "manifest.json").read_text("utf-8"))
    moved = 0
    for name in manifest["files"]:
        path = destination / name
        raw = path.read_text("utf-8")
        if name.endswith(".jsonl"):
            lines = []
            for line in raw.splitlines():
                value, count = rebase_json(json.loads(line), edits) if line else (None, 0)
                lines.append(json.dumps(value, ensure_ascii=False) if count else line)
                moved += count
            text = "\n".join(lines) + ("\n" if raw.endswith("\n") else "")
        else:
            value, count = rebase_json(json.loads(raw), edits)
            moved += count
            text = raw if not count else json.dumps(
                value, ensure_ascii=False, indent=_json_layout(raw)) + "\n"
        path.write_bytes(text.encode("utf-8"))
        manifest["files"][name] = _sha(path)
    manifest.update(releaseId=destination.name, treeSha256=tree_sha256,
                    vocabularySha256=manifest["files"].get("concepts.json",
                                                           manifest.get("vocabularySha256")),
                    rebasedFrom={"release": manifest["releaseId"],
                                 "treeSha256": manifest.get("treeSha256"),
                                 "quotesRebased": moved, **provenance})
    (destination / "manifest.json").write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return manifest


def rebind_release(source: Path, destination: Path, *, provenance: Mapping[str, Any],
                   tree_sha256: str | None = None, tree_path: str | None = None,
                   rule_graph: str | None = None) -> dict[str, Any]:
    """A release whose contents do not quote edited text, re-bound to the new Tree / LRG."""
    _new_release(source, destination)
    manifest: dict[str, Any] = json.loads((source / "manifest.json").read_text("utf-8"))
    rebound = copy.deepcopy(manifest)
    if tree_sha256 is not None and "treeSha256" in manifest:
        rebound["treeSha256"] = tree_sha256
    if rule_graph is not None and "ruleGraph" in manifest:
        rebound["ruleGraph"] = rule_graph
    inputs = manifest.get("staging", {}).get("inputs", {})
    trees = [path for path in inputs if path.endswith("/citation-tree.json")]
    if trees and tree_sha256 is not None and tree_path is not None:
        rebound["staging"]["inputs"] = {
            **{k: v for k, v in inputs.items() if k not in trees}, tree_path: tree_sha256}
    if rebound == manifest:
        raise ValueError(f"{source.name} binds neither the Tree nor the Legal Rule Graph")
    rebound["releaseId"] = destination.name
    rebound["rebasedFrom"] = {"release": manifest["releaseId"], **provenance}
    (destination / "manifest.json").write_bytes(
        (json.dumps(rebound, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return rebound


__all__ = ["TextEdit", "load_edits", "rebase_json", "rebase_quote", "rebase_rule_graph",
           "rebind_release", "text_edit"]
