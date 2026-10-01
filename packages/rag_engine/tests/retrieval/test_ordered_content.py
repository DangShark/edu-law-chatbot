import json
from pathlib import Path

from edu_law_rag.retrieval.content import ContentStrategy, load_content_units
from edu_law_rag.retrieval.sources import SourceResolver

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").is_file())
TREE = ROOT / "output/archives/legacy-processed/clean-tree.json"


def test_fragments_interleave_parent_tail_with_children(tmp_path: Path) -> None:
    payload = json.loads(TREE.read_text(encoding="utf-8"))
    nodes = payload["documents"][0]["nodes"]
    article = next(n for n in nodes if n["nodeType"] == "ARTICLE")
    child = dict(
        article,
        nodeId=article["nodeId"] + ":clause_1",
        nodeType="CLAUSE",
        parentNodeId=article["nodeId"],
        normalizedText="Condition.",
    )
    article["normalizedText"] = "Heading.\nConclusion above."
    article["sourceFragments"] = [
        {"sourceOrder": 1, "text": "Heading.", "canonicalPage": 1},
        {"sourceOrder": 3, "text": "Conclusion above.", "canonicalPage": 2},
    ]
    child["sourceFragments"] = [{"sourceOrder": 2, "text": "Condition.", "canonicalPage": 2}]
    payload["documents"][0]["nodes"] = [article, child]
    payload["documents"] = payload["documents"][:1]
    path = tmp_path / "tree.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    unit = load_content_units(path, ContentStrategy.ARTICLE_ONLY)[0]
    assert unit.text.index("Condition.") < unit.text.index("Conclusion above.")
    assert unit.covered_node_ids == (article["nodeId"], child["nodeId"])


def test_article_source_matches_retrieval_scope() -> None:
    resolver = SourceResolver(clean_tree_path=TREE, repository_root=ROOT)
    for unit in load_content_units(TREE, ContentStrategy.ARTICLE_ONLY):
        source = resolver.resolve(unit.node_id)
        assert source.excerpt == unit.text
        assert (source.canonical_page_start, source.canonical_page_end) == (
            unit.page_start,
            unit.page_end,
        )
