# Query API v1

`edu_law_api` chỉ sở hữu HTTP contract; workflow, retriever, citation verifier và
runtime nằm trong `edu_law_rag`. ASGI entrypoint mỏng: `apps/api/main.py`.

Chạy local (không mở ra mạng LAN):

```powershell
uv sync
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Runtime dùng `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính thức của
DeepSeek. Runtime kiểm cả index Hybrid v1.3 và bundle BookRAG, cùng citation Tree/
model local đã khóa revision. LLM router chọn nhánh; trace.initialRoute giữ nhánh
ban đầu và retrievalEscalationReason ghi khi Hybrid thiếu coverage nâng sang BookRAG.
Planner cần FPT key; xem [cài đặt từ release](../../docs/operations/github-release-v0.1.0.md).
Cần cấu hình
`DEEPSEEK_API_KEY`, `DEEPSEEK_API_BASE_URL=https://api.deepseek.com` và
`DEEPSEEK_MODEL=deepseek-flash` trước khi khởi động API. Cấu hình
sai hoặc artifact thiếu cho health 503. Startup không sinh token và không gọi
provider; một smoke live riêng xác nhận khả năng truy cập DeepSeek. Không đưa dịch
vụ này ra Internet: demo chưa có
authentication hoặc rate limiting.

API:

- `GET /api/v1/health`: READY hoặc NOT_READY, không trả credential.
- `POST /api/v1/answers`: body `{ "question": "...", "context": {} }`, trả union
  `ANSWER`, `CLARIFICATION`, `GENERAL_ANSWER`, `ABSTENTION`, `ERROR`.
- `POST /api/v1/answer-streams`: SSE `status`, rồi event phù hợp (`route`,
  `clarification`, `citations`, `delta`, `error`), cuối cùng `done`. `delta` hiện
  chứa **toàn bộ câu trả lời sau workflow**, chưa phải token streaming từ DeepSeek.
- `GET /api/v1/sources/{document_id}/nodes/{node_id}`: chỉ node của ba văn bản
  đã khóa, trả đoạn nguồn và trang PDF canonical; không lộ filesystem path.

Chi tiết trường và ranh giới xác minh: [API contract](../../docs/specs/adaptive-workflow-api-v1.md).

Kiểm tra offline:

```powershell
uv run pytest packages/query_api/tests -q --basetemp=tmp/query-api-tests -p no:cacheprovider
uv run ruff check packages/query_api apps/api
uv run mypy packages/query_api/src
```
