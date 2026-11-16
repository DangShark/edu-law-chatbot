# Bản đồ artifact dữ liệu

`data/main_data/` (ba quy chế, bản scan canonical và bản text hỗ trợ trích xuất 3626/2022) là nguồn bất biến và nằm
trong Git cùng `data/benchmarks/`. Các thư mục còn lại là artifact sinh cục bộ, không có trong Git:
`interim_markdown/`, `processed/`, `indexes/`, `graph_extraction/`, `reports/`, `model_cache/`.

## Release mà hệ thống đóng băng dùng

Mọi thành phần dựng trên cùng Tree `processed/clean-tree-v1-2.json`.

| Thành phần | Đường dẫn | Ai dùng |
| --- | --- | --- |
| Tree | `processed/clean-tree-v1-2.json` | Cả hai nhánh, bộ chấm |
| Bundle BookRAG | `indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261026` (`configs/retrieval/bookrag-v1.yaml`) | Tree, family, vector của app |
| Bundle xếp hạng | `indexes/bookrag-aiteamvn-2048-v2-aligned-20261026` (`configs/retrieval/bookrag-ranking-v1.yaml`) | Profile `GRAPH_PRIOR_V1` |
| Graph/Link nhánh Hierarchical | `indexes/legal-rule-graph-v1-curated-r3-20261030`, `legal-rule-graph-v3-curated-r4b-20261116` (ADR-0129, đóng băng), `gt-link-repair-v3-curated-r3-20261030`, `concept-aliases-v2-curated-r3-20261030`, `concept-equivalence-v3-curated-r3-20261030` | `RESEARCH_PROFILE_ENVIRONMENT` |
| Index Hybrid cũ | `indexes/standard-v1-4` (`configs/retrieval/standard-v1-4.yaml`) | Runtime `HYBRID_CONFIG` |
| Model | `model_cache/bookrag-aiteamvn-dea33aa1`, `model_cache/fastembed` | Dense + BM25 |

Graph v3 r4b = r3 + 51 cạnh `CURATED` (dựng trên `legal-rule-graph-v3-curated-r4a-20261115` = r3 + 20 cạnh, giữ làm
nguồn gốc); `legal-rule-graph-v3-curated-r3-20261030` là đường quay về và là graph của profile V7. Băm từng file:
`docs/operations/freeze-20261116-graph.json`. `reports/f38-legal-rule-graph-pairs/` giữ cạnh DeepSeek F38.4 (không
dùng) và hồ sơ review cạnh user. Release `*-curated-r2-20261028` là đường quay về của bộ r3. Mỗi release có manifest và hash; kiểm bằng
`uv run edu-law-rag bookrag-verify` và loader của từng profile.

## Artifact còn giữ cho test và CLI dựng dữ liệu

`processed/clean-tree-v1-1.json`, Graph/mapping v4.2, `indexes/standard-v1`/`-v1-3`, các bundle BookRAG và release Legal
Rule Graph đời trước, `graph_extraction/` (pipeline Graph v4) và `reports/` (provenance của release đang dùng). Test
`test_artifact_layout` và `test_report_layout` khóa danh sách file của `processed/` và `reports/`.

Dữ liệu cũ hơn mà test còn đọc qua `edu_law_rag.retrieval.legacy_paths` nằm ở `output/archives/` (cũng sinh cục bộ).
