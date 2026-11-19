# Cấu trúc repository

Bản này mô tả repo sau khi dọn ngày 13/11/2026. Lịch sử bố cục và các module thí nghiệm đã gỡ nằm trong tag Git
`dev-history-20261113`.

## Thư mục gốc

| Đường dẫn | Nội dung |
|---|---|
| `apps/api/` | `main.py`: điểm chạy ASGI, nạp `RESEARCH_PROFILE_ENVIRONMENT`; `development_smoke.py`: smoke có xác nhận live |
| `apps/web/` | Giao diện Next.js (chat, bảng nguồn, trace); test `vitest` trong `lib/`, e2e Playwright trong `e2e/` |
| `packages/` | Bốn package Python, mỗi package có `src/` và `tests/` |
| `configs/` | `data/` (corpus, hồ sơ rà graph BookRAG), `graph/` (dựng graph), `retrieval/` (Hybrid, BookRAG, Hierarchical) |
| `data/` | `main_data/` (bất biến), `benchmarks/`; các thư mục sinh cục bộ xem [data/README.md](../../data/README.md) |
| `docs/` | Intent, ADR còn hiệu lực, specification, kiến trúc, trạng thái |
| `output/` | Sinh cục bộ, không có trong Git: `views/` (trang HTML Tree · Graph · Link và `adaptive-rag-thesis-slides.html`, bản trình chiếu khóa luận offline), `archives/` (dữ liệu cũ test còn đọc qua `legacy_paths`) |
| `tmp/` | Receipt và basetemp test, không có trong Git |

## Package

### `packages/data_pipeline` — `edu_law_data`, CLI `edu-law`

PDF → Markdown (VLM) → cây Chương/Điều/Khoản/Điểm, kiểm tra và audit cây, sửa lỗi trích xuất có provenance.

### `packages/rag_engine` — `edu_law_rag`, CLI `edu-law-rag`

| Thư mục | Trách nhiệm |
|---|---|
| `workflow/` | `engine.py` (AdaptiveWorkflow), `runtime.py` (dựng runtime, profile đóng băng), `routing.py` (router; phục vụ V14_ENSEMBLE, ADR-0132), `router_evidence.py` (danh sách Điều router đọc), `router_toc.py` (mục lục Điều cho V13_TOC), `question_scope.py`, `scope_extraction.py`, `scope_guard.py`, `grounded.py`, `verification.py`, `arithmetic.py`, `answer_consistency.py`, trình bày nguồn; ADR-0130: `retrieval_query.py` (F38.1, câu tìm kiếm bỏ cụm áp dụng), `structural_packing.py` (B4); F49: `hierarchical_pack.py` (trace gói Hier trước khi cắt). Thử nghiệm đã đo, không promote (calculator, conditional fallback, F38.5, cặp cạnh DeepSeek) nằm ở tag `dev-history-20261116` |
| `retrieval/` | `family_hybrid.py` (Hybrid), `bookrag/` (bundle, nhánh Hierarchical, graph anchors), `rule_graph/` (Legal Rule Graph, Graph v3, GT-Link; `graph_v3_extension.py` dựng release cạnh `CURATED`, CLI `rule-graph-v3-curated-publish`), `standard/`, `tree_rebase.py` |
| `graph/` | Dựng graph: entity, relation, review, publication, quality |
| `providers/` | Client LLM (`empiriolabs.py` cho Qwen, client remote, telemetry), kiểm cấu hình trước khi gọi mạng |
| `reranking/` | Contract reranker; cross-encoder ở `retrieval/cross_encoder.py`, không bật trong profile đóng băng |
| `cli/` | Lệnh dựng/kiểm dữ liệu, release graph, xem Tree · Graph · Link |

### `packages/eval_harness` — `edu_law_eval`, CLI `edu-law-eval`

| Thành phần | Trách nhiệm |
|---|---|
| `capability/` | Bộ chấm chung (capability-v1, test-v1/v2): dataset, run contract, trích dẫn, recall căn cứ, judge journal, báo cáo, adapter Adaptive (`cli run-adaptive`, `parallel`), tập con phân tầng `subset.py` (`cli subset`, `--case-ids`), ghép run `merge.py` (`cli merge-runs`), trace chẩn đoán `run_trace.py`, trả lời lại từ ngữ cảnh đã lưu `context_replay.py`, chỉ truy xuất ép Hier `retrieval_probe.py` (`cli probe-hierarchical`) cắt lại gói đã lưu `pack_replay.py` và chạy lại riêng bước chọn căn cứ `selection_replay.py` (`cli replay-evidence-set`) (F49) |
| `answer_judge.py`, `behavior_judge.py`, `judge_provider.py` | Judge DeepSeek (citation/reasoning/conclusion; câu hành vi) |
| `paired_statistics.py` | So cặp, bootstrap |
| `retrieval_scoring.py`, `retrieval_benchmark.py` | Chấm retrieval theo node hoặc node cha (ADR-0117) |
| `t140_dev_answer.py`, `t140_dev_retrieval.py` | Hàm dùng chung mà adapter capability gọi tới |
| `legacy_workflow/`, `legacy_retrieval/` | Engine/retriever đời đầu, chỉ dùng làm fixture cho test lõi |
| Module còn lại | Hạ tầng đánh giá đời trước mà CLI `edu-law-eval` và test còn dùng |

### `packages/query_api` — `edu_law_api`

`app.py`: FastAPI REST/SSE, gọi workflow qua `runtime_factory`. Contract: [API v1](../specs/adaptive-workflow-api-v1.md).

## Tài liệu

| Đường dẫn | Nội dung |
|---|---|
| `docs/intent/` | Mục tiêu và phạm vi đề tài |
| `docs/decisions/` | 22 ADR còn hiệu lực, mục lục ở [README](../decisions/README.md) |
| `docs/specs/` | Specification chính, spec bộ chấm capability-v1, contract API, schema Legal Rule Graph v1 |
| `docs/architecture/` | Tổng quan hệ thống, file này |
| `docs/status/current.md` | Trạng thái hiện tại; `r2-*-review.md` là hồ sơ mà `test_r2_lock` kiểm hash |
| `docs/operations/` | Receipt dọn repo; manifest đóng băng (`freeze-20261114*` lịch sử; hiện hành `freeze-20261116.*` hệ thống trước test-v1 và `freeze-20261116-graph.*` Tree–Graph–Link); `t164-icl-examples-approved-20261026.txt` (runtime đọc khi bật ICL) và `t160-article-pairs-20261022.csv` (CLI Graph v2 đọc) |
| `docs/licenses/` | Giấy phép Apache-2.0 của BookRAG và phạm vi áp dụng |

## Quy tắc

- Business logic nằm trong `packages/<package>/src/`; test trong `packages/<package>/tests/`. CLI chỉ gọi API công khai
  của package.
- `data/main_data/` bất biến. Artifact PDF → Markdown chỉ ghi vào `data/interim_markdown/`.
- Cache, coverage, thư mục tạm, model checkpoint và output sinh tự động không commit.
- Unit test không gọi mạng; lệnh gọi LLM thật cần cờ xác nhận.
