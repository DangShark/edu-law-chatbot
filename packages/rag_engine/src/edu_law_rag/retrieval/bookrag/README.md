# BookRAG legal retrieval runtime

Public runtime: `BookRAGRetriever.retrieve_prepared` selects a bounded visible
context once; `retrieve` implements the shared async Retriever contract.
`import_release` preserves original source artifacts and verifies citation-tree
identity/provenance. `load_bundle` fails closed on hashes, corpus, types, quotes
and embedding-contract mismatches. `load_encoder` uses pinned local weights.

The legal operators are ported from the user-adapted `D:/BookRAG/Core/pipelines/`
modules `legal_bookrag_paper`, `legal_query_profile`, `legal_family_retrieval`,
`legal_context_selection` and the BM25 subset of `legal_retrieval`.
This is a legal-domain BookRAG-style implementation, not the authors' unchanged
runtime. Preserve the original repository/license when redistributing the port.
Independently authored upstream Core code is dual licensed Apache-2.0 OR
AGPL-3.0-only. This standalone operator port selects Apache-2.0 and does not
import MinerU. The upstream license scope and Apache text are preserved under
[`licenses/`](../../../../../../licenses/); original copyright: Copyright (C) 2025-2026 Shu Wang.

Online scope validation is additional: explicitly supplied document IDs constrain
dense entity seeds, semantic edge endpoints and edge source evidence before PPR.
Global index vectors remain immutable. Source documents and graph review statuses
are never rewritten. Embedding caches contain family/entity source vectors only;
questions are encoded online with a bounded in-memory cache.

FPT planner: `FPT_API_KEY` (or existing `FPT_LLM_API_KEY`), optional `FPT_MODEL`
defaulting to `DeepSeek-V4-Flash`. Invalid plans get at most one JSON repair.
Runtime answer/routing/verifier providers keep the existing DeepSeek settings.
Never persist keys, request headers or provider error bodies.

All unit tests are offline. Verification commands are in the package README and
`tasks/edu-law-bookrag-integration-plan.md`.
