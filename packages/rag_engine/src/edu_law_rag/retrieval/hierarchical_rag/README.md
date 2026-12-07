# HierarchicalRAG legal retrieval runtime

HierarchicalRAG is this project's Hierarchical branch. It is developed from the idea of BookRAG
(Wang et al.: a hierarchical document index combined with graph retrieval) and written for legal
documents (Legal Rule Graph, regulation versions by intake year, document-scope checks, citation
verification). It contains no BookRAG source code: on 07/12/2026 every source line of this
repository was compared with all versions of the BookRAG repository, and only trivial Python
lines (such as `if __name__ == "__main__":`) are shared.

Public runtime: `HierarchicalRAGRetriever.retrieve_prepared` selects a bounded visible
context once; `retrieve` implements the shared async Retriever contract.
`import_release` preserves original source artifacts and verifies citation-tree
identity/provenance. `load_bundle` fails closed on hashes, corpus, types, quotes
and embedding-contract mismatches. `load_encoder` uses pinned local weights.

The legal operators (`families.py`, `operators.py`, `profile.py`, `selection.py`) were first
written for legal documents as separate modules (`legal_bookrag_paper`, `legal_query_profile`,
`legal_family_retrieval`, `legal_context_selection` and a BM25 helper) in a local working copy,
then moved into this package; they are not part of the BookRAG authors' code.

Online scope validation is additional: explicitly supplied document IDs constrain
dense entity seeds, semantic edge endpoints and edge source evidence before PPR.
Global index vectors remain immutable. Source documents and graph review statuses
are never rewritten. Embedding caches contain family/entity source vectors and, since F64
(07/12/2026), the concept-index vectors in `data/model_cache/concept-embeddings/` (keyed by the
encoder identity and every concept text, so they are only reused for the same inputs);
questions are encoded online with a bounded in-memory cache.

FPT planner: `FPT_API_KEY` (or existing `FPT_LLM_API_KEY`), optional `FPT_MODEL`
defaulting to `DeepSeek-V4-Flash`. Invalid plans get at most one JSON repair.
Runtime answer/routing/verifier providers keep the existing DeepSeek settings.
Never persist keys, request headers or provider error bodies.

All unit tests are offline. Verification commands are in the package README and
`tasks/edu-law-bookrag-integration-plan.md` (historical file name).
