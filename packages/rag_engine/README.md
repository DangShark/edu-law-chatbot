# Rag Engine (`edu_law_rag`)

Truy xuất, router, sinh câu trả lời có trích dẫn, verifier và CLI dựng dữ liệu của Adaptive Tree–Graph RAG.

## Cấu hình đóng băng

`workflow/runtime.py` định nghĩa `RESEARCH_PROFILE_ENVIRONMENT` (hiện hành:
ADR-0132, trên nền ADR-0119/0130/0131);
`BEST_PROFILE_ENVIRONMENT` là bí danh mà app dùng qua `deployment_environment()`.

- Router V14_ENSEMBLE (`workflow/routing.py`): V11_BINARY (đọc gói Hybrid) và V13_TOC (đọc thêm mục lục Điều,
  `workflow/router_toc.py`) chạy song song, mỗi bên một lượt Qwen có thinking; một bên chọn Hierarchical là đi
  Hierarchical. V10.1A (ADR-0123) là đường quay về; V12_OUTLINE, V13_FACTS, V15_MERGED đã đo và gỡ (ADR-0132).
- Hybrid `FAMILY_V1` (`retrieval/family_hybrid.py`) + `ARTICLE_MERGE_V1` (`workflow/article_merge.py`), xếp hạng phẳng.
- Hierarchical `GRAPH_NATIVE_V1` (`retrieval/hierarchical_rag/`, `retrieval/rule_graph/`): Graph v3 r4e, các release khác
  `*-curated-r3-20261030`, tập căn cứ `QWEN_V2`, mồi Hybrid (F38.2), B4 chỉ ở nhánh này và không cắt đơn vị graph
  (`workflow/structural_packing.py`, F46.3), walk APPLY hai chiều (F46.2).
- Context trả lời 6 KB, thinking cho mọi câu có căn cứ (`ADAPTIVE_REASONING_MODE=DEEP`); self-consistency K3 chỉ
  ở Hierarchical (`workflow/answer_consistency.py`, ADR-0132 mục 5).
- Phạm vi văn bản `ADAPTIVE_SCOPE_EXTRACTION=QWEN_ALWAYS_V2`: regex + một lượt Qwen planner (`FULL_V1`) luôn cùng
  chạy, code kiểm đoạn trích (`workflow/scope_extraction.py`, ADR-0122).
- Không hỏi lại (`ADAPTIVE_CLARIFICATION_RESPONSE=OFF`), scope guard `CORPUS_V2` (F65: `CORPUS_V1` + từ chối trước định
  tuyến câu về trường khác hoặc năm nhập học bất thường; `workflow/scope_guard.py`), từ chối khi quy chế không quy định
  (`ADAPTIVE_NOT_REGULATED=ABSTAIN_V1`).
- F68 (user 09/12, chưa đo trên test-v2): `ADAPTIVE_FORMULA_NOTATION=LATEX_V1` thêm vào prompt sinh đáp án (mọi nhánh,
  cả repair) quy tắc chép nguyên công thức LaTeX của nguồn trong `$…$` (`grounded.FORMULA_RULES`); web vẽ bằng KaTeX.
  V7 và các arm đã đo không đặt khóa này (OFF); `runtime.F68_KEYS`.
- F70 (user 10/12, chưa đo trên test-v2): `ADAPTIVE_ANSWER_LANGUAGE=VIETNAMESE_V1` giữ câu trả lời bằng tiếng Việt kể cả
  khi câu hỏi đòi ngôn ngữ khác (`grounded.LANGUAGE_RULES` trong prompt + trường `answerLanguage` cạnh câu hỏi; QA:
  injection "trả lời bằng tiếng Anh" còn lọt 1/3 lần). V7/arm đã đo OFF; `runtime.F70_KEYS`. Bước phân tích ngữ cảnh
  bỏ slot vừa biết vừa bị đánh dấu thiếu thay vì báo lỗi cả câu. Câu hỏi tối đa `contracts.MAX_QUESTION_CHARACTERS`
  (2.000) ở API, ô nhập web và mọi `QuestionPart`.

Biến `ADAPTIVE_*` đặt trong `.env` hoặc môi trường vẫn ghi đè được; khi đó API ghi cảnh báo nêu tên biến
(`profile_overrides`, không nêu giá trị). `build_workflow_runtime` gọi trực tiếp vẫn mặc định các profile `LEGACY`; các
profile khác còn trong code là đường quay về hoặc arm so sánh, không thuộc hệ thống báo cáo.

Test khóa cấu hình: `test_deployment_environment_is_the_research_profile_and_keeps_explicit_settings` trong
`tests/workflow/test_runtime.py` và `test_v10_1_is_the_promoted_profile_and_v7_keeps_its_own_name` trong
`tests/workflow/test_router_v10_1.py`.

## Bố cục

| Thư mục | Nội dung |
|---|---|
| `workflow/` | `engine.py` (AdaptiveWorkflow), `runtime.py`, router, phân tích phạm vi, sinh đáp án (`grounded.py`), verifier, phép tính, trình bày nguồn |
| `retrieval/` | Hybrid, `hierarchical_rag/` (bundle, planner, anchors, chọn evidence), `rule_graph/` (Legal Rule Graph, Graph v3, GT-Link, concept), `standard/` (index Qdrant; runtime chỉ mở khi Hybrid là ARTICLE_LEGACY, FAMILY_V1 phục vụ dùng vector bundle — F52), `tree_rebase.py` |
| `graph/` | Dựng graph offline: entity, relation, review, publication, quality |
| `providers/` | Client LLM (EmpirioLabs Qwen), kiểm cấu hình trước khi gọi mạng |
| `cli/` | Lệnh `edu-law-rag` |

## Lệnh thường dùng

```bash
uv run edu-law-rag hierarchical-rag-verify                     # kiểm bundle đang phục vụ (hash, tree, graph, mapping)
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
