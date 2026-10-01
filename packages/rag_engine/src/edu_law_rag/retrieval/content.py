from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Any

from edu_law_data.normalization import normalize_legal_node_text
from pydantic import Field

from edu_law_rag.retrieval.contracts import ContractModel


class ContentUnit(ContractModel):
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    node_type: str = Field(min_length=1)
    text: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    canonical_path: str = Field(min_length=1)
    applicability: str = "UNKNOWN"
    covered_node_ids: tuple[str, ...] = ()


class ContentStrategy(StrEnum):
    ARTICLE_ONLY = "ARTICLE_ONLY"
    LEGAL_CONTENT = "LEGAL_CONTENT"


def load_content_units(path: Path, strategy: ContentStrategy) -> tuple[ContentUnit, ...]:
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("status") != "PUBLISHED_CLEAN":
        raise ValueError("retrieval content requires a PUBLISHED_CLEAN tree")
    units: list[ContentUnit] = []
    for document in payload.get("documents", []):
        nodes = document.get("nodes", [])
        if strategy is ContentStrategy.ARTICLE_ONLY:
            units.extend(_aggregate_articles(nodes))
            continue
        for node in nodes:
            text = node.get("normalizedText", "").strip()
            if node.get("nodeType") not in {"ARTICLE", "CLAUSE", "POINT"} or not text:
                continue
            provenance = node["provenance"]
            units.append(
                ContentUnit(
                    node_id=node["nodeId"],
                    document_id=node["documentId"],
                    node_type=node["nodeType"],
                    text=text,
                    hierarchy_path=tuple(node["hierarchyPath"]),
                    page_start=provenance["canonicalPageStart"],
                    page_end=provenance["canonicalPageEnd"],
                    canonical_path=provenance["canonicalPath"],
                )
            )
    if not units:
        raise ValueError("clean Tree contains no indexable legal content")
    return tuple(units)


def _aggregate_articles(nodes: list[dict[str, Any]]) -> list[ContentUnit]:
    """Build one retrieval unit per article, including its clauses and points."""
    by_id = {node["nodeId"]: node for node in nodes}
    descendants_by_article: dict[str, list[dict[str, Any]]] = {
        node["nodeId"]: [] for node in nodes if node.get("nodeType") == "ARTICLE"
    }
    for node in nodes:
        if node.get("nodeType") not in {"ARTICLE", "CLAUSE", "POINT"}:
            continue
        article_id = _article_ancestor_id(node, by_id)
        if article_id is not None:
            descendants_by_article[article_id].append(node)

    units: list[ContentUnit] = []
    for article_id, article_nodes in descendants_by_article.items():
        article = by_id[article_id]
        text_parts = [
            node.get("normalizedText", "").strip()
            for node in article_nodes
            if node.get("normalizedText", "").strip()
        ]
        if not text_parts:
            continue
        fragments = [
            fragment for node in article_nodes for fragment in node.get("sourceFragments", [])
        ]
        if fragments:
            if not all(node.get("sourceFragments") for node in article_nodes):
                raise ValueError("article has incomplete source fragments")
            orders = [fragment["sourceOrder"] for fragment in fragments]
            if len(orders) != len(set(orders)):
                raise ValueError("article has duplicate source fragment order")
            text_parts = [
                normalize_legal_node_text(
                    "\n".join(
                        fragment["text"]
                        for fragment in sorted(fragments, key=lambda f: f["sourceOrder"])
                    )
                )
            ]
        provenances = [node["provenance"] for node in article_nodes]
        article_provenance = article["provenance"]
        units.append(
            ContentUnit(
                node_id=article_id,
                document_id=article["documentId"],
                node_type=article["nodeType"],
                text="\n\n".join(text_parts),
                hierarchy_path=tuple(article["hierarchyPath"]),
                page_start=min(item["canonicalPageStart"] for item in provenances),
                page_end=max(item["canonicalPageEnd"] for item in provenances),
                canonical_path=article_provenance["canonicalPath"],
                covered_node_ids=tuple(node["nodeId"] for node in article_nodes),
            )
        )
    return units


def _article_ancestor_id(node: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> str | None:
    current = node
    while True:
        if current.get("nodeType") == "ARTICLE":
            return str(current["nodeId"])
        parent_id = current.get("parentNodeId")
        if parent_id is None:
            return None
        parent = by_id.get(parent_id)
        if parent is None:
            return None
        current = parent


__all__ = ["ContentStrategy", "ContentUnit", "load_content_units"]
