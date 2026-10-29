"""Corrections of extraction errors in the published clean Tree (canonical scan, 0 LLM)."""

import hashlib
import json
from pathlib import Path

import pytest
from edu_law_data.source_corrections import (
    SourceCorrection,
    apply_source_corrections,
    write_corrected_tree,
)
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset

ROOT = Path(__file__).resolve().parents[3]
TREE = Path("data/processed/clean-tree-v1-1.json")
NODE = "node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_c"
FIX = SourceCorrection(node_id=NODE, find="đơn đề nghị. Thủ trưởng",
                       replace="đơn đề nghị Thủ trưởng", canonical_page=34,
                       reason="PDF canonical 2014 tr.34 không có dấu chấm sau 'đề nghị'.")


def _tree() -> PublishedCleanTreeDataset:
    return PublishedCleanTreeDataset.model_validate_json((ROOT / TREE).read_bytes())


def test_a_correction_changes_only_its_node_and_keeps_fragments_consistent() -> None:
    before = _tree()
    after, report = apply_source_corrections(before, [FIX])
    changed = [(a, b) for d0, d1 in zip(before.documents, after.documents, strict=True)
               for a, b in zip(d0.nodes, d1.nodes, strict=True) if a != b]
    assert [a.node_id for a, _ in changed] == [NODE]
    old, new = changed[0]
    assert "đơn đề nghị Thủ trưởng đơn vị đào tạo giải quyết" in new.source_text
    assert new.normalized_text.count("đề nghị.") == 0
    assert "\n".join(f.text for f in new.source_fragments).strip() == new.source_text
    assert new.provenance.source_text_sha256 == hashlib.sha256(
        new.source_text.encode("utf-8")).hexdigest() != old.provenance.source_text_sha256
    assert report[0]["canonicalPage"] == 34 and report[0]["nodeId"] == NODE


@pytest.mark.parametrize(("change", "message"), [
    ({"find": "nghỉ học tạm thời"}, "exactly once"),
    ({"canonical_page": 40}, "outside the node"),
    ({"node_id": NODE + "_x"}, "unknown nodes"),
])
def test_ambiguous_or_misplaced_corrections_are_refused(change: dict[str, object],
                                                        message: str) -> None:
    with pytest.raises(ValueError, match=message):
        apply_source_corrections(_tree(), [FIX.model_copy(update=change)])


def test_the_corrected_tree_is_a_new_file_bound_to_its_base(tmp_path: Path) -> None:
    corrections = tmp_path / "corrections.json"
    base = hashlib.sha256((ROOT / TREE).read_bytes()).hexdigest()
    corrections.write_text(json.dumps({
        "schemaVersion": "clean-tree-source-corrections/1.0", "baseTreeSha256": base,
        "corrections": [FIX.model_dump(mode="json", by_alias=True)]}, ensure_ascii=False),
        encoding="utf-8")
    tree = tmp_path / "tree.json"
    tree.write_bytes((ROOT / TREE).read_bytes())
    report = write_corrected_tree(repo_root=tmp_path, tree_path=Path("tree.json"),
                                  corrections_path=Path("corrections.json"),
                                  output_path=Path("out/tree-v2.json"),
                                  report_path=Path("out/report.json"))
    assert report["baseTree"] == {"path": "tree.json", "sha256": base}
    assert hashlib.sha256(tree.read_bytes()).hexdigest() == base  # input untouched
    assert report["output"]["sha256"] == hashlib.sha256(
        (tmp_path / "out/tree-v2.json").read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="exist"):
        write_corrected_tree(repo_root=tmp_path, tree_path=Path("tree.json"),
                             corrections_path=Path("corrections.json"),
                             output_path=Path("out/tree-v2.json"),
                             report_path=Path("out/report.json"))
