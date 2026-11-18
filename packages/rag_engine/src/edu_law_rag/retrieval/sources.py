from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from edu_law_data.normalization import normalize_legal_node_text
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
    source_fragments: tuple[str, ...] = ()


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
        self._ordered_fragments: dict[str, tuple[tuple[int, str], ...]] = {}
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
                    source_fragments=tuple(
                        normalize_legal_node_text(fragment["text"])
                        for fragment in node.get("sourceFragments", [])
                        if fragment["text"].strip()
                    ),
                    canonical_path=canonical_path,
                    canonical_page_start=provenance["canonicalPageStart"],
                    canonical_page_end=provenance["canonicalPageEnd"],
                )
                if metadata.node_id in self._nodes:
                    raise ValueError(f"duplicate clean Tree node ID: {metadata.node_id}")
                self._nodes[metadata.node_id] = metadata
                self._ordered_fragments[metadata.node_id] = tuple(
                    (fragment["sourceOrder"], fragment["text"])
                    for fragment in node.get("sourceFragments", [])
                )

        # Preserve the literal node before article presentation aggregates children.
        # Existing resolve() consumers retain their historical representation.
        self._own_nodes = dict(self._nodes)
        units = (
            load_content_units(clean_tree_path, ContentStrategy.ARTICLE_ONLY)
            if aggregate_articles
            else ()
        )
        # Node → enclosing aggregated article, for whole-article presentation (ADR-0099).
        self._article_of: dict[str, str] = {}
        for unit in units:
            for node in unit.covered_node_ids:
                self._article_of.setdefault(node, unit.node_id)
            self._nodes[unit.node_id] = self._nodes[unit.node_id].model_copy(
                update={
                    "excerpt": unit.text,
                    "canonical_page_start": unit.page_start,
                    "canonical_page_end": unit.page_end,
                    "covered_node_ids": unit.covered_node_ids,
                    "source_fragments": tuple(
                        normalize_legal_node_text(text)
                        for _, text in sorted(
                            fragment
                            for node in unit.covered_node_ids
                            for fragment in self._ordered_fragments[node]
                        )
                    ),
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

    def resolve_group(self, root_node_id: str, node_ids: tuple[str, ...]) -> CitationMetadata:
        """Assemble only selected source nodes, in canonical fragment order."""
        root = self.resolve(root_node_id)
        if root_node_id not in node_ids:
            raise ValueError("Evidence group must contain its root")
        members = [self.resolve(node) for node in node_ids]
        if any(member.document_id != root.document_id for member in members):
            raise ValueError("Evidence group crosses document scope")
        fragments = [fragment for node in node_ids for fragment in self._ordered_fragments[node]]
        if fragments and not all(self._ordered_fragments[node] for node in node_ids):
            raise ValueError("Evidence group has incomplete source fragments")
        text = (
            normalize_legal_node_text("\n".join(text for _, text in sorted(fragments)))
            if fragments
            else "\n".join(member.excerpt for member in members)
        )
        return root.model_copy(
            update={
                "excerpt": text,
                "covered_node_ids": node_ids,
                "canonical_page_start": min(member.canonical_page_start for member in members),
                "canonical_page_end": max(member.canonical_page_end for member in members),
            }
        )

    def article_for(self, node_id: str) -> str | None:
        """The aggregated article unit containing ``node_id`` (itself for an article)."""
        return self._article_of.get(node_id)

    def resolve_own(self, node_id: str) -> CitationMetadata:
        """Return the node's own canonical text, without article aggregation."""
        return self._own_nodes[node_id]

    def subtree(self, node_id: str) -> tuple[str, ...]:
        """The node and every Tree node below it, in Tree order."""
        return tuple(n for n in self._own_nodes if n == node_id or n.startswith(f"{node_id}:"))

    def articles(self, document_id: str) -> tuple[str, ...]:
        """The regulation's own Articles (not the issuing decision's), in Tree order."""
        return tuple(
            node_id for node_id, meta in self._own_nodes.items()
            if meta.document_id == document_id and ":attached_regulation:" in node_id
            and self._article_of.get(node_id) == node_id)


__all__ = ["CitationMetadata", "SourceResolver"]
