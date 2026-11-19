# Edu-Law Chatbot — Hỏi đáp quy chế đào tạo đại học ĐHQGHN

Khóa luận: **Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng**.

Hệ thống trả lời câu hỏi về ba quy chế đào tạo đại học của ĐHQGHN (3079/2010, 5115/2014, 3626/2022), có trích dẫn
Điều/Khoản/Điểm và trang bản scan, biết chọn đúng phiên bản quy chế theo năm nhập học. Sau một lượt truy xuất Hybrid,
LLM router đọc kết quả và chọn một nhánh:

- **HYBRID_RAG**: dense (AITeamVN) + BM25 + RRF trên family Khoản/Điểm, cho câu tra cứu;
- **HIERARCHICAL_RAG**: neo căn cứ bằng Tree + Legal Rule Graph + Link, cho câu cần suy luận, tính toán, so sánh phiên
  bản hoặc nhiều Điều;
- **GENERAL_LLM**: câu ngoài phạm vi được từ chối lịch sự.

Mô tả đầy đủ: [tổng quan hệ thống](docs/architecture/system-overview.md).

---

## Cấu trúc dự án

```text
edu-law-chatbot/
├── apps/
│   ├── api/main.py          # Điểm chạy API (uvicorn), dùng cấu hình đóng băng
│   └── web/                 # Giao diện Next.js
├── packages/
│   ├── data_pipeline/       # PDF → Markdown → cây Chương/Điều/Khoản/Điểm
│   ├── rag_engine/          # Truy xuất, router, sinh câu trả lời, verifier, CLI dựng dữ liệu
│   ├── eval_harness/        # Bộ chấm chung (capability-v1, test-v1/v2), judge, thống kê
│   └── query_api/           # FastAPI app
├── configs/                 # Cấu hình corpus, graph, retrieval
├── data/
│   ├── main_data/           # 3 quy chế gốc (bất biến)
│   ├── benchmarks/          # Commitment benchmark cuối + bộ phát triển dùng trong test
│   └── processed/, indexes/ # Tree, graph, index (sinh cục bộ, không có trong Git)
├── docs/                    # Mục tiêu, ADR còn hiệu lực, specification, kiến trúc
├── pyproject.toml           # Dependency + CLI (edu-law, edu-law-rag, edu-law-eval)
└── .env.example
```

## Cài đặt

Yêu cầu Python 3.11–3.12, [uv](https://docs.astral.sh/uv/) và Node.js (cho web).

```bash
uv sync --locked
cp .env.example .env
```

Chỉnh `.env`:

```env
# LLM lúc trả lời: Qwen3.5-4B qua EmpirioLabs
WORKFLOW_LLM_PROVIDER=EMPIRIOLABS
EMPIRIOLABS_API_KEY=...
EMPIRIOLABS_MODEL=qwen3-5-4b
EMPIRIOLABS_DEEP_THINKING=1

# DeepSeek: chỉ dùng offline để dựng graph và làm judge
DEEPSEEK_API_KEY=...
DEEPSEEK_MODEL=deepseek-flash
```

> `data/processed/`, `data/indexes/` và `data/model_cache/` (Tree, bundle BookRAG, release graph, model embedding) là
> artifact sinh cục bộ, không nằm trong Git. Danh mục release đang dùng: [data/README.md](data/README.md).

## Sử dụng

### 1. Kiểm tra dữ liệu

```bash
uv run edu-law-rag bookrag-verify
```

### 2. Chạy API

```bash
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

API chạy đúng cấu hình `RESEARCH_PROFILE_ENVIRONMENT` (phạm vi regex + Qwen, router V14_ENSEMBLE, Hierarchical
`GRAPH_NATIVE_V1` trên Graph v3 r4e, context 6 KB, thinking cho mọi câu có căn cứ; ADR-0132). Nếu `.env` ghi đè một biến `ADAPTIVE_*`, API ghi cảnh báo nêu tên biến. Khởi
động nạp encoder và index, mất khoảng 4–5 phút.

### 3. Giao diện web

```bash
cd apps/web
npm ci --ignore-scripts
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`. Giao diện hiển thị câu trả lời, nguồn trích dẫn (Điều/Khoản/Điểm, trang PDF) và nhánh đã đi.

### 4. Kiểm thử

```bash
uv run pytest -q
uv run ruff check packages apps/api
uv run mypy
npm --prefix apps/web test
```

Unit test không gọi mạng. Lệnh gọi LLM thật (dựng dữ liệu, chạy đánh giá) đều cần cờ xác nhận live riêng.

## Đánh giá

- Benchmark cuối **test-v2**: 200 câu taxonomy bốn trục, khóa ngày 18/11/2026, nằm ngoài repo; repo giữ commitment
  `data/benchmarks/test-v2.commitment.json` (hash, số đếm, caseId). capability-v1 và dev-100 là bộ dev.
- So sánh Adaptive với bốn baseline: ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG, RAPTOR; tất cả chấm bằng một
  bộ chấm chung `edu_law_eval.capability` ([spec](docs/specs/capability-v1-scoring-spec.md)).
- Chỉ số chính: judge DeepSeek chấm citation/reasoning/conclusion (0/1), Overall là trung bình ba tiêu chí.

## Mô hình sử dụng

| Thành phần | Model | Nguồn |
|---|---|---|
| Embedding | `AITeamVN/Vietnamese_Embedding` (1.024 chiều, 2.048 token) | Hugging Face, revision đã khóa |
| Từ khóa | BM25 (`Qdrant/bm25`) | fastembed |
| LLM trả lời và router | `qwen3-5-4b` (Qwen3.5-4B) | EmpirioLabs API |
| Dựng graph, judge | `deepseek-flash` (DeepSeek V4.1 Flash) | DeepSeek API, chỉ offline |
| Vector | Ma trận vector trong bundle BookRAG (`vectors.npz`) cho Hybrid FAMILY_V1 và Hierarchical; Qdrant local chỉ cho Hybrid ARTICLE_LEGACY (không phục vụ, chỉ mở khi chọn profile đó) | Local |
| Web | Next.js + FastAPI | Local |

## Tài liệu

1. [Mục tiêu và phạm vi](docs/intent/edu-law-chatbot.md)
2. [Quyết định kiến trúc còn hiệu lực](docs/decisions/README.md)
3. [Specification](docs/specs/adaptive-legal-tree-graph-rag-spec.md)
4. [Tổng quan hệ thống](docs/architecture/system-overview.md) và [cấu trúc repo](docs/architecture/repository-layout.md)
5. [Trạng thái hiện tại](docs/status/current.md)

Lịch sử phát triển (các thí nghiệm, phiên bản trung gian, nhật ký đo) được lưu trong tag Git `dev-history-20261113`.
