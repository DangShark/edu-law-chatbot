from pathlib import Path

from edu_law_data.corpus import load_corpus_config
from edu_law_data.inventory import build_inventory

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_inventory_has_three_canonical_and_one_extraction_support_representation() -> None:
    config = load_corpus_config(REPO_ROOT / "configs/data/corpus.yaml", REPO_ROOT)

    inventory = build_inventory(config, REPO_ROOT)

    assert len(inventory.entries) == 4
    assert sum(entry.role == "IN_SCOPE_CANONICAL" for entry in inventory.entries) == 3
    assert sum(entry.role == "EXTRACTION_SUPPORT" for entry in inventory.entries) == 1
    assert all(len(entry.sha256) == 64 for entry in inventory.entries)
    assert inventory.by_document_id("vnu_qd_3626_2022")[0].logical_document_id == (
        inventory.by_document_id("vnu_qd_3626_2022")[1].logical_document_id
    )


def test_inventory_records_the_extracted_source_page_range_for_3079() -> None:
    config = load_corpus_config(REPO_ROOT / "configs/data/corpus.yaml", REPO_ROOT)

    inventory = build_inventory(config, REPO_ROOT)
    qd_3079 = inventory.by_document_id("vnu_qd_3079_2010")[0]

    assert qd_3079.raw_provenance.page_start == 49
    assert qd_3079.raw_provenance.page_end == 103
    assert qd_3079.page_count == 55
