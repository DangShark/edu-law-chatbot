"""Rebasing quotes and releases onto a corrected clean Tree (0 LLM)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval import tree_rebase as tr

OLD = "a) Phải có đơn đề nghị. Thủ trưởng giải quyết."
NEW = "a) Phải có đơn đề nghị Thủ trưởng giải quyết."
EDIT = tr.text_edit("n1", OLD, NEW)


def _quote(text: str) -> dict[str, object]:
    start = OLD.index(text)
    return {"nodeId": "n1", "text": text, "start": start, "end": start + len(text)}


def test_the_smallest_changed_span_is_the_removed_period() -> None:
    assert (EDIT.start, EDIT.old_end, EDIT.new_end, EDIT.delta) == (22, 23, 22, -1)


def test_quotes_before_after_and_around_the_span_move_with_the_text() -> None:
    before = tr.rebase_quote(_quote("Phải có"), EDIT, "text")
    assert before == _quote("Phải có")
    after = tr.rebase_quote(_quote("Thủ trưởng"), EDIT, "text")
    assert NEW[after["start"]:after["end"]] == "Thủ trưởng" == after["text"]
    around = tr.rebase_quote(_quote("đơn đề nghị. Thủ"), EDIT, "text")
    assert around["text"] == "đơn đề nghị Thủ" == NEW[around["start"]:around["end"]]
    bare = tr.rebase_quote({"node_id": "n1", "quote": "nghị. Thủ"}, EDIT, "quote")
    assert bare == {"node_id": "n1", "quote": "nghị Thủ"}


def test_a_quote_cutting_into_the_span_or_with_stale_offsets_is_refused() -> None:
    wide = tr.text_edit("n1", "abc XYZ def", "abc QQ def")  # span [4, 7) -> [4, 6)
    with pytest.raises(ValueError, match="cuts into"):
        tr.rebase_quote({"nodeId": "n1", "text": "YZ d", "start": 5, "end": 9}, wide, "text")
    with pytest.raises(ValueError, match="do not match"):
        tr.rebase_quote({**_quote("Phải có"), "start": 0}, EDIT, "text")


def test_rebase_json_moves_only_quotes_of_edited_nodes() -> None:
    value = {"cards": [{"statement": _quote("Thủ trưởng")},
                       {"statement": {"nodeId": "n2", "text": "x", "start": 0, "end": 1}}]}
    moved, count = tr.rebase_json(value, {"n1": EDIT})
    assert count == 1 and moved["cards"][1] == value["cards"][1]


def test_rebind_changes_only_the_binding_and_needs_one(tmp_path: Path) -> None:
    source = tmp_path / "links-v1-20261025"
    source.mkdir()
    (source / "links.json").write_text("{}", "utf-8")
    (source / "manifest.json").write_text(json.dumps(
        {"releaseId": source.name, "ruleGraph": "lrg-old", "treeSha256": "a" * 64}), "utf-8")
    target = tmp_path / "links-v1-20261026"
    manifest = tr.rebind_release(source, target, provenance={"why": "t"},
                                 tree_sha256="b" * 64, rule_graph="lrg-new")
    assert (manifest["ruleGraph"], manifest["treeSha256"]) == ("lrg-new", "b" * 64)
    assert manifest["releaseId"] == target.name
    assert manifest["rebasedFrom"]["release"] == source.name
    assert (target / "links.json").read_text("utf-8") == "{}"
    with pytest.raises(ValueError, match="immutable"):
        tr.rebind_release(source, target, provenance={})
