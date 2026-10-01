"""Add parser source order without silently changing reviewed legal content."""

from edu_law_data.candidates import TreeCandidateDataset
from edu_law_data.schemas import CleanDocument
from edu_law_data.tree import validate_tree
from edu_law_data.tree_audit_workflow import PublishedCleanTreeDataset


def enrich_published_tree_order(
    published: PublishedCleanTreeDataset,
    candidates: TreeCandidateDataset,
) -> PublishedCleanTreeDataset:
    documents: list[CleanDocument] = []
    parsed = {document.document_id: document for document in candidates.documents}
    if set(parsed) != {document.document_id for document in published.documents}:
        raise ValueError("source order enrichment changed document set")
    for document in published.documents:
        candidate = parsed[document.document_id]
        if document.model_dump(exclude={"nodes"}) != candidate.model_dump(exclude={"nodes"}):
            raise ValueError("source order enrichment changed document metadata")
        if [n.node_id for n in document.nodes] != [n.node_id for n in candidate.nodes]:
            raise ValueError("source order enrichment changed node identity/order")
        nodes = []
        for old, new in zip(document.nodes, candidate.nodes, strict=True):
            excluded = {"source_fragments", "review_status"}
            if old.model_dump(exclude=excluded) != new.model_dump(exclude=excluded):
                raise ValueError(f"source order enrichment changed node {old.node_id}")
            nodes.append(old.model_copy(update={"source_fragments": new.source_fragments}))
        enriched = document.model_copy(update={"nodes": tuple(nodes)})
        validate_tree(enriched)
        documents.append(enriched)
    return published.model_copy(update={"documents": tuple(documents)})
