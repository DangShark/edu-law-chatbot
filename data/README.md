# Bản đồ dữ liệu

`data/main_data/` (ba quy chế: bản scan canonical và bản text hỗ trợ trích xuất 3626/2022) là nguồn bất biến, nằm
trong Git cùng `data/benchmarks/`. Các thư mục còn lại là artifact sinh cục bộ, không có trong Git:
`interim_markdown/`, `processed/`, `indexes/`, `graph_extraction/`, `reports/`, `model_cache/`.

Danh sách dưới đây được kiểm bằng phép đo ngày 19/11/2026 (F54.1): dựng runtime phục vụ (`RESEARCH_PROFILE_ENVIRONMENT`,
code `freeze-20261118-k3` + gỡ Qdrant) với audit hook ghi mọi file được mở, và chạy cả test suite có audit. Lúc trả
lời câu hỏi, runtime không đọc thêm file nào từ đĩa.

## 1. Dữ liệu hệ thống Adaptive đang dùng

Mọi thành phần dựng trên cùng một Tree, `processed/clean-tree-v1-2.json`.

| Dữ liệu | Đường dẫn trong `data/` | Ai dùng |
| --- | --- | --- |
| Tree sạch (nguồn citation) | `processed/clean-tree-v1-2.json` | Cả hai nhánh, bộ chấm (`TreeIndex`) |
| Tree theo bundle, vector đoạn (dense) | `indexes/hierarchical-rag-aiteamvn-2048-v2-aligned-20261026/` (`citation-tree.json`, `vectors.npz`, `source/trees/…`) | Nhánh Hierarchical (HierarchicalRAG) và Hybrid `FAMILY_V1`. Profile `GRAPH_PRIOR_V1` thay `bundlePath` của `configs/retrieval/hierarchical-rag-v1.yaml` bằng bundle này (ADR-0102) |
| Graph v3 (cạnh giữa các điều khoản) | `indexes/legal-rule-graph-v3-curated-r4e-20261118/` | `ADAPTIVE_GRAPH_V3_RELEASE` (ADR-0132) |
| Graph luật (rule, khái niệm, tham chiếu) | `indexes/legal-rule-graph-v1-curated-r3-20261030/` | `ADAPTIVE_RULE_GRAPH_BUNDLE` |
| Link tree–graph | `indexes/gt-link-repair-v3-curated-r3-20261030/` | `ADAPTIVE_GT_LINK_REPAIR` |
| Alias khái niệm | `indexes/concept-aliases-v2-curated-r3-20261030/` | `ADAPTIVE_CONCEPT_ALIASES` |
| Tương đương khái niệm | `indexes/concept-equivalence-v3-curated-r3-20261030/` | `ADAPTIVE_CONCEPT_EQUIVALENCE` |
| Index Standard | `indexes/standard-v1-4/` (runtime chỉ đọc `manifest.json`; `qdrant/` chỉ mở cho Hybrid `ARTICLE_LEGACY`) | `HYBRID_CONFIG` = `configs/retrieval/standard-v1-4.yaml` |
| Model embedding | `model_cache/hierarchical-rag-aiteamvn-dea33aa1/` (2,3 GB) | Encoder dense của cả hai nhánh |
| Model BM25 | `model_cache/fastembed/` | Chỉ Hybrid `ARTICLE_LEGACY`; giữ vì `standard-v1-4.yaml` trỏ tới |
| Vector khái niệm (cache) | `model_cache/concept-embeddings/<sha256>.npy` | Tự sinh ở lần khởi động đầu (F64); xóa được, lần sau tự tính lại |

Config retrieval mà runtime nạp: `hierarchical-rag-v1.yaml`, `hierarchical-rag-ranking-v1.yaml`, `family-hybrid-v1.yaml`,
`article-merge-v1.yaml`, `standard-v1-4.yaml` trong `configs/retrieval/`.

## 2. Dữ liệu chấm điểm

| File | Vai trò |
| --- | --- |
| `benchmarks/test-v2-200.json` | Bộ test chính thức, test-v2 r3 (sha `c93dfdc4…`) |
| `benchmarks/test-v2.commitment.json` | Cam kết khóa: bộ chấm kiểm sha và số câu theo file này; mặc định của `--commitment` |
| `processed/clean-tree-v1-2.json` | `TreeIndex` của bộ chấm |

Errata của test-v2 nằm ngoài repo, ở `D:/KLTN/benchmark-test-v2/errata/`; khi chấm truyền qua `score --errata`.

## 3. Nguồn gốc của các bản đang dùng (giữ để tái lập)

| Đường dẫn | Là nguồn của |
| --- | --- |
| `processed/clean-tree-v1-1.json` + `interim_markdown/tree_audit/source-corrections-v1-2.json` | Dựng ra `clean-tree-v1-2`; báo cáo ở `reports/clean-tree-v1-2/correction-report.json` |
| `interim_markdown/` (`documents`, `pages`, `raw_text`, `vlm_results`, `manifests`, `tree_candidates`) | Chuyển PDF sang Markdown và tree ứng viên |
| `reports/f38-legal-rule-graph-pairs/curated/` | Cạnh user tự soạn, dùng cho Graph v3 r4a → r4e |
| `reports/f46-correspondence-audit/` | Hồ sơ F46 của các cạnh mới trong r4e |
| `reports/t163-legal-rule-graph-v3/link-quality-L-20261030/` (3 file biên nhận) | Bộ r3 (graph luật, link, alias, tương đương) |

Chuỗi Graph v3: r3 → r4a → r4b → r4c → r4d → r4e. Mỗi manifest ghi hash của bản trước. r3 và r4b còn trong repo
(test và profile cũ dùng); r4a, r4c, r4d nằm trong archive.

## 4. Chỉ còn giữ vì test hoặc CLI cũ đọc

Các thành phần sau không thuộc hệ thống phục vụ, nhưng test hồi quy đọc trực tiếp, nên giữ nguyên chỗ (F54.1, phương
án A, user chọn 19/11/2026):

- **`benchmarks/`:** `development-v1.*` (fixture 22 câu, CLI mặc định), `gold-pilot-candidate-v1.schema.json`,
  `test-v1.commitment.json`, `archive/v1/`.
- **`indexes/`:**
  - các bundle HierarchicalRAG đời trước: `hierarchical-rag-aiteamvn-2048-v1`, `-v1-full-reviewed-20261015`, `-20261026`, `-v2-aligned-20261017`;
  - `legal-rule-graph-v1-20261018`;
  - `legal-rule-graph-v3-curated-r3-20261030` và `-r4b-20261116`;
  - `standard-v1`.
- **`graph_extraction/`:** 10 file của pipeline Graph v4 cũ.
- **`processed/`** và 4 file cấp trên cùng của **`reports/`:** danh sách file bị `test_artifact_layout` và
  `test_report_layout` khóa.
- **`interim_markdown/tree_audit/`:** trạng thái hiện hành của CLI rà tree (`audit-manifest`, `audit-report`,
  `human-review`, `review-suggestions`).

## 5. Archive ngoài repo

Mọi thứ không thuộc ba nhóm trên đã chuyển sang `D:/KLTN/data-archive-20261119/` ngày 19/11/2026 (F54.1): 212 mục,
4.791 file, 353 MB. Đường dẫn tương đối giữ nguyên (`data/…`). `SHA256SUMS.txt` liệt kê từng file, `moved-entries.json`
liệt kê từng mục. Trả lại một mục thì chép nó về đúng đường dẫn trong `data/`.

Trong archive có:

- các bản r1/r2 và v1–v3 của graph luật, link, alias, tương đương, concept-cards;
- Graph v3 r4a/r4c/r4d;
- `standard-v1-3`;
- khoảng 80 file `graph_extraction/`;
- hồ sơ thô các task t128–t164 trong `reports/`;
- các ảnh chụp cũ của `tree_audit`;
- `capability-v1.commitment.json`, `gold-pilot-standards-v1.md`.

Ngày 19/11 cũng chuyển 10 file `configs/` không ai dùng vào `configs/` của archive (F54.1b, `SHA256SUMS-configs.txt`,
`moved-configs.json`): ba hồ sơ rà HierarchicalRAG 20261015 (bundle đã mang bản riêng) và bảy config rà/dọn graph v1/v2/v4; sau đó thêm
`hierarchical-v4`, `tree-expansion-v4`, `traversal-v4` (13 file).

CLI cũ có mặc định trỏ vào các file này (pipeline Graph v4, dựng bộ r1, so sánh standard-v1-3) cần chép lại trước khi
chạy. Dữ liệu cũ hơn nữa, mà test đọc qua `edu_law_rag.retrieval.legacy_paths`, vẫn nằm ở `output/archives/`. Trong đó
chỉ còn 4 mục test đọc: `legacy-processed/`, `legacy-reports/` (cùng zip `legacy-reports-complete-2026-09-17.zip`) và
`benchmark-history-20261006/`. 8 mục còn lại (khoảng 456 MB: `benchmark-history-20261018/-19`, zip `legacy-processed-pre-v4-2`,
`tmp-history-*.tar.gz` và tsv, `workspace-artifact-history-20261006`) chuyển sang `output/archives/` của archive F54.1
(`SHA256SUMS-output-archives.txt`). `benchmarks/archive/v1/` giữ nguyên vì test đọc và `benchmark_paths.py` trỏ tới.
