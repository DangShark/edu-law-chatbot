"""The clean Tree as the shared reference for every system's context and citations.

The answer judge (ADR-0119) checks that each citation is present in the retrieved evidence by
node ID. LightRAG and RAPTOR units carry no Tree IDs, so for every system alike a SOURCE unit
covers the Tree nodes whose own text appears in it (same regulation, normalized as in
``evidence_coverage``) together with their ancestors: citing the Điều of a retrieved khoản is
a citation of retrieved text.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from edu_law_eval.capability.evidence_coverage import normalize
from edu_law_eval.capability.legal_location import LegalLocation

_CITABLE = frozenset({"ARTICLE", "CLAUSE", "POINT"})
# Shorter own texts ("1. Đào tạo chính quy") occur in many places and prove nothing.
MIN_NORMALIZED_CHARS = 12
_POINT_IN_ID = {"đ": "dd"}


class TreeIndex:
    def __init__(self, tree_path: Path) -> None:
        raw = tree_path.read_bytes()
        payload = json.loads(raw.decode("utf-8"))
        if payload.get("status") != "PUBLISHED_CLEAN":
            raise ValueError("capability scoring requires the PUBLISHED_CLEAN Tree")
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self._parent: dict[str, str | None] = {}
        self._document: dict[str, str] = {}
        self._texts: dict[str, list[tuple[str, str]]] = {}
        for document in payload["documents"]:
            for node in document["nodes"]:
                node_id = node["nodeId"]
                self._parent[node_id] = node.get("parentNodeId")
                self._document[node_id] = document["documentId"]
                text = normalize(node.get("normalizedText") or "")
                if node["nodeType"] in _CITABLE and len(text) >= MIN_NORMALIZED_CHARS:
                    self._texts.setdefault(document["documentId"], []).append((node_id, text))
        self._cache: dict[tuple[str, tuple[str, ...]], frozenset[str]] = {}

    def exists(self, node_id: str) -> bool:
        return node_id in self._parent

    def document_of(self, node_id: str) -> str | None:
        return self._document.get(node_id)

    def ancestors(self, node_id: str) -> list[str]:
        result, parent = [], self._parent.get(node_id)
        while parent:
            result.append(parent)
            parent = self._parent.get(parent)
        return result

    @staticmethod
    def node_id(location: LegalLocation) -> str:
        """The Tree ID a location would have; it may not exist (a made-up Điều)."""
        node = f"node:{location.document_id}:attached_regulation:article_{location.article}"
        if location.clause is not None:
            node += f":clause_{location.clause}"
        if location.point is not None:
            node += f":point_{_POINT_IN_ID.get(location.point, location.point)}"
        return node

    def resolve(self, location: LegalLocation) -> str:
        """The deepest existing node on the location's path, so a misread or made-up khoản/điểm
        under a real Điều becomes a citation of that Điều/khoản. A made-up Điều stays made up."""
        exact = self.node_id(location)
        if self.exists(exact) or location.clause is None:
            return exact
        clause = self.node_id(LegalLocation(location.document_id, location.article,
                                            location.clause))
        if location.point is not None and self.exists(clause):
            return clause
        article = self.node_id(LegalLocation(location.document_id, location.article))
        return article if self.exists(article) else exact

    def covered(self, text: str, document_ids: tuple[str, ...]) -> frozenset[str]:
        key = (hashlib.sha256(text.encode("utf-8")).hexdigest(), document_ids)
        if key not in self._cache:
            normalized = normalize(text)
            direct = {node_id for document_id in document_ids
                      for node_id, own in self._texts.get(document_id, ()) if own in normalized}
            self._cache[key] = frozenset(
                direct | {a for node_id in direct for a in self.ancestors(node_id)})
        return self._cache[key]
