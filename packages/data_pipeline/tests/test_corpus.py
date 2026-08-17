from pathlib import Path

import pytest
import yaml
from edu_law_data.corpus import EXPECTED_DOCUMENT_IDS, load_corpus_config

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_locked_corpus_contains_three_canonical_documents_and_one_support_file() -> None:
    config = load_corpus_config(REPO_ROOT / "configs/data/corpus.yaml", REPO_ROOT)

    assert {document.document_id for document in config.documents} == EXPECTED_DOCUMENT_IDS
    assert sum(document.extraction_support is not None for document in config.documents) == 1

    qd_3626 = config.by_id("vnu_qd_3626_2022")
    assert qd_3626.extraction_support is not None
    assert qd_3626.extraction_support.canonical_page_offset == 1


def test_locked_corpus_rejects_an_unknown_fourth_document(tmp_path: Path) -> None:
    source = yaml.safe_load((REPO_ROOT / "configs/data/corpus.yaml").read_text("utf-8"))
    source["documents"].append(
        {
            "document_id": "unknown_document",
            "document_number": "UNKNOWN",
            "title": "Unknown",
            "canonical_path": "data/main_data/canonical/unknown.pdf",
            "raw_provenance": {"path": "data/raw/unknown.pdf"},
            "expected_pages": 1,
            "issued_date": "2026-01-01",
        }
    )
    config_path = tmp_path / "corpus.yaml"
    config_path.write_text(yaml.safe_dump(source, allow_unicode=True), encoding="utf-8")

    with pytest.raises(ValueError, match="exactly the locked document IDs"):
        load_corpus_config(config_path, REPO_ROOT, verify_files=False)
