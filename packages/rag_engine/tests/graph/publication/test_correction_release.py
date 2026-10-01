import hashlib
import json
import shutil
from pathlib import Path

import pytest
from edu_law_rag.graph.publication.correction_release import publish_review_correction
from edu_law_rag.graph.quality.audit import build_processed_artifact_quality_report
from edu_law_rag.retrieval.content import ContentStrategy, load_content_units

ROOT = Path(__file__).resolve().parents[5]


def test_correction_release_is_reproducible_and_preserves_history(tmp_path: Path) -> None:
    paths = [
        "output/archives/legacy-processed/clean-tree.json",
        "output/archives/legacy-processed/clean-graph-v4-1.json",
        "output/archives/legacy-processed/entity-tree-mapping-v4-1.json",
        "data/graph_extraction/review-correction-v4-2.json",
        "data/interim_markdown/manifests/main-data-inventory.json",
        "data/interim_markdown/manifests/extraction-routes.json",
    ]
    paths += [
        str(p.relative_to(ROOT)) for p in (ROOT / "data/interim_markdown/documents").glob("*.md")
    ]
    for name in paths:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    before = {name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() for name in paths}
    first = publish_review_correction(tmp_path)
    assert publish_review_correction(tmp_path) == first
    assert before == {
        name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() for name in paths
    }
    processed = tmp_path / "data/processed"
    units = load_content_units(processed / "clean-tree-v1-1.json", ContentStrategy.ARTICLE_ONLY)
    article = next(
        u for u in units if u.node_id == "node:vnu_qd_3626_2022:attached_regulation:article_44"
    )
    assert article.text.index("c) Tổng số tín chỉ") < article.text.index("Tùy theo đặc điểm")
    quality = build_processed_artifact_quality_report(
        repository_root=tmp_path,
        clean_tree_path=processed / "clean-tree-v1-1.json",
        graph_path=processed / "clean-graph-v4-2.json",
        mapping_path=processed / "entity-tree-mapping-v4-2.json",
        manifest_path=processed / "review-correction-v4-2.manifest.json",
        output_path=tmp_path / "data/reports/quality.json",
    )
    assert quality.status == "PASS"
    # Canonical PDFs are not needed to test parsing/publication; source resolver
    # is checked independently against real canonical files by test_sources.
    tree = json.loads((processed / "clean-tree-v1-1.json").read_text(encoding="utf-8"))
    assert sum(len(d["nodes"]) for d in tree["documents"]) == 1513
    (processed / "clean-graph-v4-2.json").write_text("different output", encoding="utf-8")
    with pytest.raises(ValueError, match="refusing to overwrite"):
        publish_review_correction(tmp_path)
