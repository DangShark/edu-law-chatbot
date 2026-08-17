# Package - RAG Engine (GraphRAG / BookRAG)

Bộ công cụ lõi phục vụ truy xuất tri thức đồ thị, vector search, và điều phối luồng LangGraph.

## Cấu trúc thư mục:
- `graphrag/`: Engine truy vết đồ thị tri thức Neo4j Cypher Traversal.
- `vector_store/`: Integration client với Qdrant Vector DB & Embedding BGE-M3.
- `hybrid_retriever/`: Fusion retriever kết hợp BM25 + Vector + Graph Search.
- `reranker/`: Integration với mô hình BGE-Reranker-v2-m3.
- `orchestrator/`: LangGraph State Machine quản lý workflow hỏi - đáp.
