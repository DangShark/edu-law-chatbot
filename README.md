# Edu-Law Chatbot — Hỏi đáp quy chế đào tạo đại học ĐHQGHN

Khóa luận: **Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng**.

Hệ thống trả lời câu hỏi về ba quy chế đào tạo đại học của ĐHQGHN (3079/2010, 5115/2014, 3626/2022), có trích dẫn
Điều/Khoản/Điểm và biết chọn đúng phiên bản quy chế theo khóa học của sinh viên. Một LLM router chọn một trong hai nhánh:

- **HYBRID_RAG**: dense (AITeamVN) + BM25 + RRF cho câu tra cứu đơn giản
- **HIERARCHICAL_RAG** (BookRAG): Tree + Graph + mapping cho câu nhiều điều khoản, so sánh phiên bản, tình huống

Câu ngoài phạm vi đi nhánh **GENERAL_LLM** và được từ chối lịch sự; câu thiếu thông tin được hỏi lại (clarification).

---

## Cấu trúc dự án

```
edu-law-chatbot/
├── data/
│   ├── main_data/                 # 3 quy chế gốc (bản scan canonical + bản text hỗ trợ trích xuất), không sửa
│   ├── benchmarks/                # Bộ câu hỏi gold 360 câu, split dev/held-out, bộ câu chuỗi, fixture phiên bản
│   ├── processed/                 # Clean Tree, Graph, mapping (local, không có trong repo)
│   └── indexes/                   # Qdrant index (Hybrid) + bundle BookRAG (local, không có trong repo)
│
├── packages/
│   ├── data_pipeline/             # PDF → Markdown → cây Chương/Điều/Khoản/Điểm
│   ├── rag_engine/                # Retrieval (Hybrid, BookRAG), router, sinh câu trả lời, verifier
│   ├── eval_harness/              # Chấm retrieval/đáp án, judge, các thí nghiệm
│   └── query_api/                 # FastAPI app (API cho web)
│
├── apps/
│   ├── api/main.py                # Điểm chạy API (uvicorn)
│   └── web/                       # Giao diện Next.js
│
├── configs/                       # Cấu hình retrieval, graph, evaluation, LLM
├── docs/                          # Mục tiêu, ADR, specification, kiến trúc, báo cáo thí nghiệm
├── pyproject.toml                 # Dependency + CLI (edu-law, edu-law-rag, edu-law-eval)
├── .env.example
└── .env                           # Cấu hình (tự tạo từ .env.example, không commit)
```

---

## Cài đặt

Yêu cầu Python 3.11–3.12, [uv](https://docs.astral.sh/uv/) và Node.js (cho web).

```bash
uv sync --locked
cp .env.example .env
```

Chỉnh `.env`:

```env
# LLM lúc trả lời câu hỏi: Qwen3.5-4B qua EmpirioLabs
WORKFLOW_LLM_PROVIDER=EMPIRIOLABS
EMPIRIOLABS_API_KEY=...
EMPIRIOLABS_MODEL=qwen3-5-4b
EMPIRIOLABS_DEEP_THINKING=1

# DeepSeek: chỉ dùng offline để dựng dữ liệu/graph và làm judge
DEEPSEEK_API_KEY=...
DEEPSEEK_MODEL=deepseek-flash
```

> `data/processed/` và `data/indexes/` không nằm trong repo. Clone mới cần khôi phục bundle/model theo
> [hướng dẫn release](docs/operations/github-release-v0.1.0.md), sau đó dựng index Hybrid (bước 1 dưới đây).

---

## Sử dụng

### 1. Dựng và kiểm tra index (chạy 1 lần)

```bash
# Index Hybrid (Qdrant local, dense AITeamVN + BM25)
uv run edu-law-rag build-index --config configs/retrieval/standard-v1-4.yaml

# Kiểm tra bundle BookRAG (hash, tree, graph, mapping)
uv run edu-law-rag bookrag-verify
```

### 2. Chạy API

```bash
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

API mặc định chạy **cấu hình tốt nhất**: router V4 + Plan-and-Solve + thinking DEEP. Muốn đổi thì đặt biến `ADAPTIVE_*`
trong `.env`, ví dụ `ADAPTIVE_ROUTER_PROFILE=LEGACY` để quay về router cũ (xem bảng cấu hình ở
[system overview](docs/architecture/system-overview.md)).

### 3. Giao diện web

```bash
cd apps/web
npm ci --ignore-scripts
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`. Giao diện hiển thị câu trả lời, nguồn trích dẫn (Điều/Khoản/Điểm, trang PDF) và nhánh đã đi.

### 4. Kiểm thử

```bash
uv run pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q
uv run ruff check packages
uv run mypy
```

Unit test không gọi mạng. Các lệnh dựng dữ liệu bằng LLM hoặc chạy đánh giá live đều phải bật `--confirm-live-api`.

---

## Kiến trúc hệ thống

### Luồng xử lý một câu hỏi

```
Câu hỏi
  → Clarification: thiếu khóa học/quy chế áp dụng? → hỏi lại
  → LLM router (V4)
      ├─ tra cứu đơn giản           → HYBRID_RAG
      ├─ nhiều điều khoản / so sánh → HIERARCHICAL_RAG
      └─ ngoài phạm vi              → GENERAL_LLM (từ chối)
  → Sinh câu trả lời có trích dẫn (Qwen3.5-4B, Plan-and-Solve, thinking DEEP)
  → Citation verifier → sửa/từ chối nếu trích dẫn không khớp nguồn
  → Câu trả lời + nguồn
```

### Nhánh HYBRID_RAG

```
Câu hỏi
  → dense (AITeamVN/Vietnamese_Embedding) + BM25 trên Qdrant
  → RRF → top-k Khoản (gom theo Khoản + Điểm)
  → ngữ cảnh → LLM
```

### Nhánh HIERARCHICAL_RAG (BookRAG)

```
Câu hỏi
  → planner tách câu con, xác định quy chế áp dụng
  → text: dense + BM25 + RRF trên family (Khoản + Điểm)  → xếp hạng chính
  → graph: entity gần nhất → PPR 2 bước → mapping về family → bổ sung family text bỏ sót
  → Tree: ghép Điều/Khoản lân cận, gộp theo Điều (ARTICLE_MERGE)
  → ngữ cảnh theo phiên bản quy chế → LLM
```

### Cây văn bản

Mỗi quy chế được dựng thành cây **Chương → Điều → Khoản → Điểm**. Đơn vị truy hồi là *family* (một Khoản cùng các Điểm của
nó); citation luôn ánh xạ về bản scan canonical (trang PDF).

```
Quy chế 3626/2022
  Chương III. Tổ chức đào tạo
    Điều 21. Tổ chức đăng ký học phần
      Khoản 4.
        → Điểm a) Đối với các học phần bắt buộc, nếu bị điểm F...
        → Điểm b) Đối với học phần tự chọn có điều kiện...
```

---

## Đánh giá

- Benchmark chính: `data/benchmarks/edu-law-benchmark-v2.3.json`, 300 câu (tra cứu, tình huống tính toán, so sánh
  phiên bản, hỏi lại, thiếu căn cứ), chia dev 151 / held-out 149 theo `edu-law-benchmark-v2.3-split-v1.json`
  ([danh mục](data/benchmarks/README.md)). Bộ 360 câu cũ nằm ở `data/benchmarks/archive/v1/`.
- Retrieval: R@5, MRR@5, FCR (căn cứ đúng có trong ngữ cảnh cuối).
- Đáp án: judge `deepseek-flash` (temperature 0), strict = đúng cả trích dẫn, suy luận và kết luận.

Báo cáo từng thí nghiệm nằm trong [docs/operations](docs/operations/); trạng thái mới nhất ở
[docs/status/current.md](docs/status/current.md).

---

## Mô hình sử dụng

| Thành phần | Model | Nguồn |
|---|---|---|
| Embedding | `AITeamVN/Vietnamese_Embedding` (1024 chiều, 2048 token) | Hugging Face, revision đã khóa |
| Từ khóa | BM25 (`Qdrant/bm25`) | fastembed |
| LLM trả lời | `qwen3-5-4b` (Qwen3.5-4B) | EmpirioLabs API |
| Dựng graph, judge | `deepseek-flash` (DeepSeek V4.1 Flash) | DeepSeek API, chỉ offline |
| Vector DB | Qdrant | Local |
| Web | Next.js + FastAPI | Local |

---

## Tài liệu

1. [Mục tiêu và phạm vi](docs/intent/edu-law-chatbot.md)
2. [Các quyết định kiến trúc (ADR)](docs/decisions/)
3. [Specification](docs/specs/adaptive-legal-tree-graph-rag-spec.md)
4. [Cấu trúc repo](docs/architecture/repository-layout.md) và [tổng quan hệ thống](docs/architecture/system-overview.md)
