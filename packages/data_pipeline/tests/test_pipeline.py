import hashlib
from pathlib import Path

from edu_law_data.pipeline import prepare_markdown

REPO_ROOT = Path(__file__).resolve().parents[3]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_prepare_markdown_routes_the_real_locked_corpus_without_hiding_missing_vlm(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "interim"

    report = prepare_markdown(
        repo_root=REPO_ROOT,
        config_path=REPO_ROOT / "configs/data/corpus.yaml",
        output_dir=output_dir,
        render_vlm_images=False,
    )

    qd_3079 = report.by_document_id("vnu_qd_3079_2010")
    qd_5115 = report.by_document_id("vnu_qd_5115_2014")
    qd_3626 = report.by_document_id("vnu_qd_3626_2022")

    assert qd_3079.status == "complete"
    assert qd_3079.method_counts == {"PDF_TEXT": 55}
    assert qd_5115.status == "partial"
    assert qd_5115.pending_vlm_pages == tuple(range(1, 51))
    assert qd_3626.status == "partial"
    assert qd_3626.method_counts == {"PENDING_VLM": 1, "SUPPORT_TEXT": 52}
    assert qd_3626.pending_vlm_pages == (1,)

    qd_3626_markdown = (output_dir / "documents/vnu_qd_3626_2022.md").read_text("utf-8")
    assert "status: partial" in qd_3626_markdown
    assert "<!-- PAGE: 2; METHOD: SUPPORT_TEXT; SUPPORT_PAGE: 1 -->" in qd_3626_markdown
    assert "#### Điều 51." in qd_3626_markdown

    queue = report.vlm_queue
    assert len(queue) == 51
    assert {(item.document_id, item.canonical_page) for item in queue} >= {
        ("vnu_qd_5115_2014", 1),
        ("vnu_qd_3626_2022", 1),
    }


def test_prepare_markdown_is_deterministic_for_identical_inputs(tmp_path: Path) -> None:
    output_dir = tmp_path / "interim"
    kwargs = {
        "repo_root": REPO_ROOT,
        "config_path": REPO_ROOT / "configs/data/corpus.yaml",
        "output_dir": output_dir,
        "render_vlm_images": False,
    }

    prepare_markdown(**kwargs)
    first_hashes = {
        path.relative_to(output_dir).as_posix(): _sha256(path)
        for path in output_dir.rglob("*")
        if path.is_file()
    }
    prepare_markdown(**kwargs)
    second_hashes = {
        path.relative_to(output_dir).as_posix(): _sha256(path)
        for path in output_dir.rglob("*")
        if path.is_file()
    }

    assert second_hashes == first_hashes


def test_prepare_markdown_does_not_mark_uncertain_vlm_result_complete(tmp_path: Path) -> None:
    output_dir = tmp_path / "interim"
    result = output_dir / "vlm_results/vnu_qd_3626_2022/page_001.md"
    result.parent.mkdir(parents=True)
    result.write_text("[KHÔNG ĐỌC ĐƯỢC]\n", encoding="utf-8")

    report = prepare_markdown(
        repo_root=REPO_ROOT,
        config_path=REPO_ROOT / "configs/data/corpus.yaml",
        output_dir=output_dir,
        render_vlm_images=False,
    )

    document = report.by_document_id("vnu_qd_3626_2022")
    assert document.status == "partial"
    assert document.review_required_pages == (1,)
    assert document.method_counts["FAILED"] == 1
    assert ("vnu_qd_3626_2022", 1) in {
        (item.document_id, item.canonical_page) for item in report.vlm_queue
    }
