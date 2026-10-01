import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.sources import SourceResolver

REPO_ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file()
)
CLEAN_TREE = REPO_ROOT / "output/archives/legacy-processed/clean-tree.json"


def test_source_resolver_opens_locked_canonical_sources_for_all_documents() -> None:
    resolver = SourceResolver(clean_tree_path=CLEAN_TREE, repository_root=REPO_ROOT)

    for document_id in (
        "vnu_qd_3079_2010",
        "vnu_qd_5115_2014",
        "vnu_qd_3626_2022",
    ):
        metadata = resolver.resolve(f"node:{document_id}")
        assert (REPO_ROOT / metadata.canonical_path).is_file()
        assert metadata.document_number
        assert metadata.excerpt

    scan = resolver.resolve("node:vnu_qd_3626_2022")
    assert scan.canonical_path.endswith("3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf")


def test_source_resolver_rejects_an_arbitrary_path(tmp_path: Path) -> None:
    payload = json.loads(CLEAN_TREE.read_text(encoding="utf-8"))
    payload["documents"][0]["nodes"][0]["provenance"]["canonicalPath"] = ".env"
    modified = tmp_path / "unsafe-tree.json"
    modified.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="differs from its locked document path"):
        SourceResolver(clean_tree_path=modified, repository_root=REPO_ROOT)


def test_source_resolver_rejects_unknown_node() -> None:
    resolver = SourceResolver(clean_tree_path=CLEAN_TREE, repository_root=REPO_ROOT)

    with pytest.raises(KeyError, match="unknown clean Tree node ID"):
        resolver.resolve("node:missing")
