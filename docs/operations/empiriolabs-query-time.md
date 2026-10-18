# Kết nối Qwen3.5-4B EmpirioLabs và web demo

Ngày 10/10/2026; cập nhật role smoke 11/10. [ADR-0063](../decisions/0063-empiriolabs-small-model-evaluation-scope.md),
[contract](../specs/remote-llm-inference-v1.md). Adapter/factory kiểm offline;
role-schema smoke đã PASS qua live API (6calls); dev workflows và web/SSE chưa
được kiểm trong lượt này. T109 và checkpoint C1 **chưa hoàn tất**.

## 1. Điền cấu hình riêng

Không copy đè toàn bộ `.env` hiện có. Copy **block EmpirioLabs** từ
[`.env.example`](../../.env.example), thay `WORKFLOW_LLM_PROVIDER` cũ thay vì thêm
hai dòng cùng tên. Điền `EMPIRIOLABS_API_KEY` trong `.env` thật, không gửi qua chat.

```dotenv
WORKFLOW_LLM_PROVIDER=EMPIRIOLABS
EMPIRIOLABS_API_KEY=<điền key riêng trên máy>
EMPIRIOLABS_BASE_URL=https://api.empiriolabs.ai/v1
EMPIRIOLABS_MODEL=qwen3-5-4b
EMPIRIOLABS_TIMEOUT_SECONDS=240
EMPIRIOLABS_DECISION_MAX_TOKENS=1024
EMPIRIOLABS_PLANNER_MAX_TOKENS=1024
EMPIRIOLABS_FAST_MAX_TOKENS=8192
EMPIRIOLABS_DEEP_MAX_TOKENS=16384
EMPIRIOLABS_RERANK_MAX_TOKENS=2048
EMPIRIOLABS_SUPPORT_MAX_TOKENS=4096
BOOKRAG_EVIDENCE_RERANK_MODE=DISABLED
RETRIEVAL_RERANKER=DISABLED
BOOKRAG_SUPPORT_MODE=DISABLED
EDU_LAW_MODAL_ENABLED=0
```

Giữ `DEEPSEEK_API_KEY`, `DEEPSEEK_API_BASE_URL=https://api.deepseek.com` và
`DEEPSEEK_MODEL=deepseek-flash` cho judge/data-building. Không thay bằng key
EmpirioLabs. API pin endpoint/model nên URL tùy ý hoặc model khác bị từ chối.
Biến môi trường terminal đang có ưu tiên hơn `.env` (`override=False`); nếu
trước đó export provider/URL trong terminal, bỏ giá trị cũ rồi khởi động lại.

## 2. Smoke có opt-in, không cần GPU Modal

Tại `D:\edu-law-chatbot`, xem help trước:

```powershell
uv run edu-law-rag workflow-provider-smoke --help
uv run edu-law-rag workflow-provider-smoke --confirm-live-api
```

Command kiểm catalog rồi gửi **một request JSON smoke**. Có tính phí API;
không tự retry/fallback. PASS chỉ chứng minh basic JSON inference, **không**
chứng minh đủ schema router/planner/generator/verifier, legal accuracy hoặc
Adaptive vượt baseline. T109 còn yêu cầu role-schema smoke, dev workflow đa dạng
và một câu web/SSE có trace; không đánh dấu hoàn tất bằng basic smoke này.

Nếu lỗi: 401/403 kiểm key/quyền, 429 quota/rate limit, 5xx lỗi dịch vụ; malformed
JSON hoặc `finish_reason=length` bị chặn. Không giảm gate hoặc đổi schema sang
plain text để ép PASS. Chỉ chia sẻ mã lỗi đã sanitized, không chụp/in key.

### Role-schema smoke T109A

```powershell
uv run --locked --offline edu-law-rag workflow-role-smoke --help
uv run --locked --offline edu-law-rag workflow-role-smoke --output tmp/t109/role-smoke-v2.json --confirm-max-10-live-calls
```

Lệnh thứ hai có phí và cần opt-in riêng cho từng lượt; `--offline` chỉ áp dụng
uv dependencies, không chặn API. Không ghi đè output cũ. Lệnh gọi public agents
thật và giới hạn10 inference kể cả correction nội bộ; không retry toàn lượt,
không lưu raw prompt/output/exception. Basic smoke cũ vẫn dùng được.

11/10 user đã duyệt một lượt:6roles/6callsPASS,runner10,440s/9644tokens/reasoning0.
Không là latency toàn chatbot, retrieval score, legal correctness hoặc bằng
chứng Adaptive thắng baseline. FAST/holistic/multi-document/full grounded
clarification còn cần workflow tests. [Receipt đầy đủ](provider-role-smoke-20261011.md).
T109B đa dạng dev questions + một câu web/API/SSE và chi phí tiền còn chưa đủ
acceptance; không tự chạy thêm bằng opt-in của role smoke đã dùng.

## 3. Chạy web demo

Dừng uvicorn cũ bằng Ctrl+C để nạp config mới. Terminal backend:

```powershell
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Terminal frontend (kiểm [web README](../../apps/web/README.md) nếu chưa cài deps):

```powershell
cd D:\edu-law-chatbot\apps\web
npm run dev
```

Mở `http://127.0.0.1:3000`. Frontend gọi API local; chỉ backend dùng key.
Luồng vẫn clarification → LLM router → Hybrid hoặc Hierarchy/BookRAG →
generation → citation/arithmetic/semantic verification → trả kết quả qua SSE.
GENERAL_LLM vẫn từ chối ngoài phạm vi. Key không đi vào trình duyệt.

Không chạy launcher `apps/modal_qwen/*` để thử EmpirioLabs. Các runner comparison
Modal lịch sử không dùng để chạy API mới; T115B/C đã có common-workflow adapter
offline nhưng full unit/budget/protocol review và live gates còn mở. Không ghi
đè T104 hoặc nhận kết quả cũ là API mới.

## Verification offline — T106–T108, 10/10/2026

- RED: test module mới fail import vì adapter chưa tồn tại; sau triển khai GREEN.
- Provider suite: **126 PASS**, gồm 38 test adapter/factory/judge isolation mới.
- Full regression: **1187 PASS**, một warning Starlette/httpx đã có; không network.
- Ruff toàn rag_engine/eval_harness/query_api PASS; mypy **172 source files PASS**.
- Review mutation: tạm đảo guard `finish_reason`, 9 test phải FAIL và đã FAIL;
  khôi phục code, chạy adapter + runtime **53 PASS**, Ruff/mypy lại PASS.
- CLI `workflow-provider-smoke --help` đã đối chiếu; chưa chạy command có live flag.
- Các link mới hợp lệ, `.env.example` không có biến trùng, diff phần chạm không
  có whitespace error. Rà toàn README rag_engine còn 3 link lịch sử dùng nhầm
  `../../../docs/`; giữ nguyên trong slice migration, không báo toàn repo link PASS.
- Basetemp cần parent tồn tại; lượt đầu lỗi setup thiếu `tmp/t108`, đã tạo parent
  rồi chạy lại nguyên suite, không skip hoặc hạ assertion. Sandbox từ chối uv cache
  hệ thống, nên đặt `UV_CACHE_DIR=D:\edu-law-chatbot\tmp\uv-cache` cho verification.
  Đây chỉ là cache test, không phải thay đổi cấu hình production.

Không đọc/sửa `.env`, không gọi inference trả phí, không deploy/warm Modal, không
đổi corpus/index/dataset/answer prompts hoặc thresholds. T109/C1 vẫn pending,
T110 protocol tiếp theo; chưa có kết quả accuracy/latency/superiority API mới.
