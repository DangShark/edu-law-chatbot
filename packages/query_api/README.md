# Query API v1

CLARIFICATION supports optional `missingFacts:[{name,question}]` (at most6).
At least one missing slot or missing fact is required. Empty facts are omitted
from legacy REST/SSE/final responses; new fact-only decisions may have
`missingSlots:[]`. Clients must support this additive extension before ON demo.
Rule references/reasons and private drafts never enter public responses.
The production factory remains LEGACY; this extension does not enable T130C.

T109B dùng entrypoint opt-in riêng `apps.api.development_smoke:app`, runtime
injection/journal chung cho HTTP và SSE; không đổi entrypoint thường. Chỉ local,
single process/no reload và output mới; xem [receipt/runbook](../../docs/operations/provider-workflow-web-smoke-20261011.md).
Test preflight: `uv run --locked --offline pytest packages/query_api/tests/test_development_smoke_entrypoint.py -q -p no:cacheprovider`.

## Trace failure diagnostics — T112

HTTP/SSE chỉ thêm metadata an toàn trong `trace.failures`/`outputAttempts` và
`providerCalls[].finishReason`; ERROR/status code không đổi. Private context
snapshots, raw error và unverified drafts không serialize vào API hoặc SSE.
[Contract/receipt](../../docs/operations/workflow-failure-diagnostics-20261010.md).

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

Runtime query-time hiện hành dùng EmpirioLabs `qwen3-5-4b` cho router/planner/
generation/verification/repair theo ADR-0063; DeepSeek API chỉ dùng cho offline
data/judge, không phải fallback. Điền `EMPIRIOLABS_API_KEY` trong `.env` riêng và
chọn `WORKFLOW_LLM_PROVIDER=EMPIRIOLABS`; xem
[runbook hiện hành](../../docs/operations/empiriolabs-query-time.md).
Runtime kiểm Hybrid index và bundle BookRAG/AITeamVN/citation Tree đã khóa.
Trace giữ nhánh ban đầu và lý do escalation nếu Hybrid thiếu coverage.
Config sai/artifact thiếu cho health503; live smoke tách riêng, không coi startup
READY là kiểm accuracy. Không đưa demo ra Internet: chưa có authentication/rate
limiting. Các hướng dẫn release cũ không thay profile hiện hành.

API:

- `GET /api/v1/health`: READY hoặc NOT_READY, không trả credential.
- `POST /api/v1/answers`: body `{ "question": "...", "context": {} }`, trả union
  `ANSWER`, `CLARIFICATION`, `GENERAL_ANSWER`, `ABSTENTION`, `ERROR`.
- `POST /api/v1/answer-streams`: SSE `status`, rồi event phù hợp (`route`,
  `clarification`, `citations`, `delta`, `error`), cuối cùng `done`. `delta` hiện
  chứa **toàn bộ câu trả lời sau workflow**, chưa phải token streaming từ provider.
- `GET /api/v1/sources/{document_id}/nodes/{node_id}`: chỉ node của ba văn bản
  đã khóa, trả đoạn nguồn và trang PDF canonical; không lộ filesystem path.

Chi tiết trường và ranh giới xác minh: [API contract](../../docs/specs/adaptive-workflow-api-v1.md).

Kiểm tra offline:

```powershell
uv run pytest packages/query_api/tests -q --basetemp=tmp/query-api-tests -p no:cacheprovider
uv run ruff check packages/query_api apps/api
uv run mypy packages/query_api/src
```
