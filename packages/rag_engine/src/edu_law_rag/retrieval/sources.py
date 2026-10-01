from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import Field

from edu_law_rag.retrieval.content import ContentStrategy, load_content_units
from edu_law_rag.retrieval.contracts import ContractModel


class CitationMetadata(ContractModel):
    node_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_number: str = Field(min_length=1)
    document_title: str = Field(min_length=1)
    hierarchy_path: tuple[str, ...] = Field(min_length=1)
    excerpt: str = Field(min_length=1)
    canonical_path: str = Field(min_length=1)
    canonical_page_start: int = Field(ge=1)
    canonical_page_end: int = Field(ge=1)
    covered_node_ids: tuple[str, ...] = ()


class SourceResolver:
    def __init__(
        self, *, clean_tree_path: Path, repository_root: Path, aggregate_articles: bool = True
    ) -> None:
        payload: dict[str, Any] = json.loads(clean_tree_path.read_text(encoding="utf-8"))
        if payload.get("status") != "PUBLISHED_CLEAN":
            raise ValueError("source resolution requires a PUBLISHED_CLEAN tree")
        self._repository_root = repository_root.resolve()
        self._canonical_root = (repository_root / "data/main_data/canonical").resolve()
        self._nodes: dict[str, CitationMetadata] = {}
        for document in payload.get("documents", []):
            document_path = str(document["canonicalPath"])
            self._validate_canonical_path(document_path)
            roots = [
                node for node in document.get("nodes", []) if node.get("nodeType") == "DOCUMENT"
            ]
            if len(roots) != 1:
                raise ValueError("each clean Tree document must have one DOCUMENT root")
            for node in document.get("nodes", []):
                provenance = node["provenance"]
                canonical_path = str(provenance["canonicalPath"])
                if canonical_path != document_path:
                    raise ValueError("node canonical path differs from its locked document path")
                metadata = CitationMetadata(
                    node_id=node["nodeId"],
                    document_id=document["documentId"],
                    document_number=document["documentNumber"],
                    document_title=roots[0]["normalizedText"],
                    hierarchy_path=tuple(node["hierarchyPath"]),
                    excerpt=node["normalizedText"],
                    canonical_path=canonical_path,
                    canonical_page_start=provenance["canonicalPageStart"],
                    canonical_page_end=provenance["canonicalPageEnd"],
                )
                if metadata.node_id in self._nodes:
                    raise ValueError(f"duplicate clean Tree node ID: {metadata.node_id}")
                self._nodes[metadata.node_id] = metadata

        units = (
            load_content_units(clean_tree_path, ContentStrategy.ARTICLE_ONLY)
            if aggregate_articles
            else ()
        )
        for unit in units:
            self._nodes[unit.node_id] = self._nodes[unit.node_id].model_copy(
                update={
                    "excerpt": unit.text,
                    "canonical_page_start": unit.page_start,
                    "canonical_page_end": unit.page_end,
                    "covered_node_ids": unit.covered_node_ids,
                }
            )

    def _validate_canonical_path(self, candidate: str) -> None:
        resolved = (self._repository_root / candidate).resolve()
        if not resolved.is_relative_to(self._canonical_root):
            raise ValueError("canonical source path is outside the locked corpus")
        if not resolved.is_file():
            raise ValueError(f"canonical source file does not exist: {candidate}")

    def resolve(self, node_id: str) -> CitationMetadata:
        try:
            return self._nodes[node_id]
        except KeyError as error:
            raise KeyError(f"unknown clean Tree node ID: {node_id}") from error


__all__ = ["CitationMetadata", "SourceResolver"]
