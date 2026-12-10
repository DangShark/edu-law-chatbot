# Query API v1

CLARIFICATION supports optional `missingFacts:[{name,question}]` (at most6).
At least one missing slot or missing fact is required. Empty facts are omitted
from legacy REST/SSE/final responses; new fact-only decisions may have
`missingSlots:[]`. Clients must support this additive extension before ON demo.
Rule references/reasons and private drafts never enter public responses.
The production factory remains LEGACY; this extension does not enable T130C.

T109B dùng entrypoint opt-in riêng `apps.api.development_smoke:app`, runtime
injection/journal chung cho HTTP và SSE; không đổi entrypoint thường. Chỉ local,
single process/no reload và output mới; xem receipt/runbook.
Test preflight: `uv run --locked --offline pytest packages/query_api/tests/test_development_smoke_entrypoint.py -q -p no:cacheprovider`.

## Trace failure diagnostics — T112

HTTP/SSE chỉ thêm metadata an toàn trong `trace.failures`/`outputAttempts` và
`providerCalls[].finishReason`; ERROR/status code không đổi. Private context
snapshots, raw error và unverified drafts không serialize vào API hoặc SSE.
Contract/receipt.

```powershell
uv run --locked --offline pytest packages/query_api/tests/test_app_failure_diagnostics.py -q -p no:cacheprovider
```

`edu_law_api` chỉ sở hữu HTTP contract; workflow, retriever, citation verifier và
runtime nằm trong `edu_law_rag`. ASGI entrypoint mỏng: `apps/api/main.py`.

Chạy local (không mở ra mạng LAN):

```powershell
uv sync
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Console trực tiếp (F66): khi chạy bằng `apps/api/main.py`, terminal in từng bước xử lý mỗi câu
hỏi lên stderr, gắn 8 ký tự đầu của request id: câu hỏi, định tuyến (nhánh, lý do, độ tin cậy),
từ chối trước định tuyến, chuyển nhánh, truy xuất (số ứng viên → số đoạn gửi LLM, các Điều/Khoản),
self-consistency, mỗi lượt gọi LLM (bước, model, token, thời gian), kiểm chứng/sửa và dòng kết quả.
Không in prompt, đoạn nguồn hay bản nháp; chỉ là logging (logger `edu_law_rag.progress`), đáp án
không đổi. Eval/CLI không bật nên không in. Định dạng dòng: `edu_law_rag.workflow.progress_log`.

Runtime query-time hiện hành dùng EmpirioLabs `qwen3-5-4b` cho router/planner/
generation/verification/repair theo ADR-0063; DeepSeek API chỉ dùng cho offline
data/judge, không phải fallback. Điền `EMPIRIOLABS_API_KEY` trong `.env` riêng và
chọn `WORKFLOW_LLM_PROVIDER=EMPIRIOLABS`; xem
runbook hiện hành.
Runtime kiểm Hybrid index và bundle HierarchicalRAG/AITeamVN/citation Tree đã khóa.
Trace giữ nhánh ban đầu và lý do escalation nếu Hybrid thiếu coverage.
Config sai/artifact thiếu cho health503; live smoke tách riêng, không coi startup
READY là kiểm accuracy. Không đưa demo ra Internet: chưa có authentication/rate
limiting. Các hướng dẫn release cũ không thay profile hiện hành.

API:

- `GET /api/v1/health`: READY hoặc NOT_READY, không trả credential.
- `POST /api/v1/answers`: body `{ "question": "...", "context": {} }` (câu hỏi tối đa 2.000 ký tự,
  `MAX_QUESTION_CHARACTERS`; dài hơn trả 422 `VALIDATION_ERROR`), trả union
  `ANSWER`, `CLARIFICATION`, `GENERAL_ANSWER`, `ABSTENTION`, `ERROR`.
- `POST /api/v1/answer-streams`: SSE `status`, rồi event phù hợp (`route`,
  `clarification`, `citations`, `delta`, `error`), cuối cùng `done`. `delta` hiện
  chứa **toàn bộ câu trả lời sau workflow**, chưa phải token streaming từ provider.
- `GET /api/v1/sources/{document_id}/nodes/{node_id}`: chỉ node của ba văn bản
  đã khóa, trả đoạn nguồn và trang PDF canonical; không lộ filesystem path.

Kiểm tra offline:

```powershell
uv run pytest packages/query_api/tests -q --basetemp=tmp/query-api-tests -p no:cacheprovider
uv run ruff check packages/query_api apps/api
uv run mypy packages/query_api/src
```
