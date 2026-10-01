"""Historical name for the shared dense + BM25 + RRF retriever."""

from edu_law_rag.retrieval.hybrid import HybridRetriever

StandardRetriever = HybridRetriever

__all__ = ["StandardRetriever"]
