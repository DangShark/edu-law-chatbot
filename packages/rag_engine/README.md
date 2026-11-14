# Rag Engine (`edu_law_rag`)

Truy xuất, router, sinh câu trả lời có trích dẫn, verifier và CLI dựng dữ liệu của Adaptive Tree–Graph RAG. Mô tả hệ
thống: [system-overview](../../docs/architecture/system-overview.md).

## Cấu hình đóng băng

`workflow/runtime.py` định nghĩa `RESEARCH_PROFILE_ENVIRONMENT`
([ADR-0119](../../docs/decisions/0119-final-research-configuration-and-metrics.md),
[ADR-0120](../../docs/decisions/0120-retrieval-reading-router-v10-1.md)); `BEST_PROFILE_ENVIRONMENT` là bí danh mà app
dùng qua `deployment_environment()`.

- Router V10.1A (`workflow/routing.py`, ADR-0123): prompt V10.1 đọc câu hỏi + top 8 Điều của context Hybrid, một lượt
  Qwen có thinking; code quyết nhánh, thêm luật "không nêu Điều nào → Hierarchical". V10.2/V10.2B (thí nghiệm F29,
  tắt) đọc thêm tiêu đề Điều hạng 9–30.
- Hybrid `FAMILY_V1` (`retrieval/family_hybrid.py`) + `ARTICLE_MERGE_V1` (`workflow/article_merge.py`).
- Hierarchical `GRAPH_NATIVE_V1` (`retrieval/bookrag/`, `retrieval/rule_graph/`) trên năm release
  `*-curated-r3-20261030`, tập căn cứ `QWEN_V2`.
- Context trả lời 24 KB, thinking cho mọi câu có căn cứ (`ADAPTIVE_REASONING_MODE=DEEP`), self-consistency `USC_K3_V1`
  chỉ ở nhánh Hierarchical (`workflow/answer_consistency.py`).
- Phạm vi văn bản `ADAPTIVE_SCOPE_EXTRACTION=QWEN_ALWAYS_V2`: regex + một lượt Qwen planner (`FULL_V1`) luôn cùng
  chạy, code kiểm đoạn trích (`workflow/scope_extraction.py`, ADR-0122).
- Không hỏi lại (`ADAPTIVE_CLARIFICATION_RESPONSE=OFF`), scope guard `CORPUS_V1` (`workflow/scope_guard.py`), từ chối
  khi quy chế không quy định (`ADAPTIVE_NOT_REGULATED=ABSTAIN_V1`).

Biến `ADAPTIVE_*` đặt trong `.env` hoặc môi trường vẫn ghi đè được; khi đó API ghi cảnh báo nêu tên biến
(`profile_overrides`, không nêu giá trị). `build_workflow_runtime` gọi trực tiếp vẫn mặc định các profile `LEGACY`; các
profile khác còn trong code là đường quay về hoặc arm so sánh, không thuộc hệ thống báo cáo.

Test khóa cấu hình: `test_the_served_research_profile_is_the_measured_r3_24kb_configuration` trong
`tests/workflow/test_runtime.py`.

## Bố cục

| Thư mục | Nội dung |
|---|---|
| `workflow/` | `engine.py` (AdaptiveWorkflow), `runtime.py`, router, phân tích phạm vi, sinh đáp án (`grounded.py`), verifier, phép tính, trình bày nguồn |
| `retrieval/` | Hybrid, `bookrag/` (bundle, planner, anchors, chọn evidence), `rule_graph/` (Legal Rule Graph, Graph v3, GT-Link, concept), `standard/` (index Qdrant), `tree_rebase.py` |
| `graph/` | Dựng graph offline: entity, relation, review, publication, quality |
| `providers/` | Client LLM (EmpirioLabs Qwen), kiểm cấu hình trước khi gọi mạng |
| `cli/` | Lệnh `edu-law-rag` |

## Lệnh thường dùng

```bash
uv run edu-law-rag bookrag-verify                     # kiểm bundle đang phục vụ (hash, tree, graph, mapping)
uv run edu-law-rag build-index --config configs/retrieval/standard-v1-4.yaml
uv run edu-law-rag visualize-tree-graph-link          # trang HTML offline: output/views/tree-graph-link-r3-20261030.html
uv run edu-law-rag --help                             # lệnh dựng Graph/Legal Rule Graph/GT-Link (gọi DeepSeek, cần xác nhận live)
```

Tree đang phục vụ là `clean-tree-v1-2`; `edu-law-rag tree-rebase` phát hành lại bundle và release graph trên một Tree mới
và giữ nguyên release cũ làm hồ sơ.

## Kiểm tra

```bash
uv run pytest packages/rag_engine/tests -q
uv run ruff check packages/rag_engine
uv run mypy
```
