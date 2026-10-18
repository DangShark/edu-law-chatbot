# Contract remote query-time LLM v1

## Profile hiện hành: EmpirioLabs — T106, 10/10/2026

[ADR-0063](../decisions/0063-empiriolabs-small-model-evaluation-scope.md) thay
profile query-time; các mục Modal phía dưới là contract lịch sử, không cấu hình
cho EmpirioLabs. Không khởi động Modal hoặc fallback sang DeepSeek/FPT.

Nguồn đối chiếu: [model API chính thức](https://docs.empiriolabs.ai/models/qwen3-5-4b).
API công bố context 256K và output tối đa 32768, FP8 weights/KV; đây là thông số
dịch vụ, không phải phép đo chất lượng, latency hay revision weights của dự án.

| Capability | EmpirioLabs | Khác host Modal |
|---|---|---|
| Provider/model | `EMPIRIOLABS`, `qwen3-5-4b` | Không gửi HF model ID hoặc revision hash Modal |
| Auth/endpoint | Bearer API key; `https://api.empiriolabs.ai/v1/chat/completions` | Key do user đặt riêng trong `.env`, không dùng token host |
| Probe | GET `/v1/models/qwen3-5-4b`; metadata phải đúng model ID | Chỉ kiểm truy cập/catalog; không phải `/health`, GPU READY hoặc inference PASS |
| Revision | UNKNOWN: API chưa cung cấp immutable weights revision | Không gán revision Modal cho API mới |
| Decoding | `temperature=0`, `enable_thinking=false`, `web_search_linkup=false`, `stream=false` | Thinking là field top-level, không `chat_template_kwargs` |
| Output | JSON object hoặc JSON Schema theo ContextVar từng call | Không downgrade schema nếu API từ chối; validators local giữ nguyên |
| Finish | Chỉ nhận `stop`, string content chứa đúng một JSON object | `length`, rỗng, malformed, trailing tokens đều là lỗi provider |
| Usage | Lưu counters nguyên không âm nếu API trả về, thiếu thì UNKNOWN | Không tự ước lượng token hoặc suy ra accuracy từ probe |
| Transport | Không retry POST, redirect, web tools hoặc fallback; response/request giới hạn 2MB | Không dùng Modal 303 continuation |

Role budgets mặc định: decision/planner 1024, fast 8192, deep 16384, rerank 2048,
support 4096; timeout 240s (tối đa 600s), connect tối đa 10s. Các budget đều có
override `EMPIRIOLABS_<ROLE>_MAX_TOKENS`, tối đa 32768; không cắt evidence ngầm.
Role rerank/support có client không đồng nghĩa bật feature; mode DISABLED vẫn giữ.
Tất cả role config phải hợp lệ trước tạo HTTP clients hoặc tải retrieval artifacts.

HTTP 401/403/5xx là lỗi dịch vụ, 429 là rate limit, timeout/transport có lỗi miền
riêng; không biến thành INSUFFICIENT_EVIDENCE. Không đưa raw error body/key vào
exception hoặc telemetry. JSON Schema hợp lệ cú pháp không chứng minh đúng pháp lý.
Temperature 0 không bảo đảm kết quả byte-identical giữa lần gọi hoặc model revision.
DeepSeek official vẫn độc lập cho data-building/judge, temperature 0.

Live acceptance T109 còn cần user điền key và opt-in: catalog, inference/schema,
workflow và web/SSE là các cấp kiểm khác nhau. Mock PASS không thay live acceptance.

## Profile lịch sử: host Modal (không kích hoạt bởi profile hiện hành)

Ngày 2026-10-03; [ADR-0050](../decisions/0050-retire-colab-host-before-modal.md).
Đây là contract của **client hiện có**. T81 bổ sung wrapper Modal tương thích
trong `rag_engine/serving/`; đã có live deployment ngày 03/10/2026. Profile mới theo
[ADR-0051](../decisions/0051-modal-qwen-l4-fp8.md) và [runbook](../operations/modal-qwen.md).

## Client và cấu hình

`providers/remote.py` / `query_factory.py` được dùng chung bởi API/runtime/CLI.
Clarification/router/planner/generator/verifier/repair dùng Qwen3.5-4B; DeepSeek
chỉ cho data-building/judge offline. Không fallback thương mại hoặc tự giảm budget.

- Model: `Qwen/Qwen3.5-4B`; revision model/tokenizer:
  `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`.
- `WORKFLOW_LLM_PROVIDER=QWEN_REMOTE`, `REMOTE_LLM_BASE_URL=https://<host>/v1`,
  `REMOTE_LLM_TOKEN=<private bearer token>`. Không cấu hình URL/token trong frontend.
- HTTP chỉ cho loopback với `REMOTE_LLM_ALLOW_LOOPBACK=1`; URL cấu hình không chứa
  userinfo/query/fragment, model allowlist và không dùng vendor key. Chỉ ngoại lệ
  Modal HTTPS 303 result-continuation cùng origin/path có query: lấy kết quả bằng
  tối đa bốn GET, không gửi lại prompt, không forward bearer sang origin khác.
- Output budgets mặc định: decision/planner 1024, fast 8192, deep 16384.
  Timeout mặc định 240s, override `REMOTE_LLM_TIMEOUT_SECONDS` tối đa 600s, connect
  tối đa 10s; result lookup dùng thời gian còn lại của call, không reset budget.
- `temperature=0`, `stream=false`, non-thinking. Deep thinking opt-in bằng
  `REMOTE_LLM_DEEP_THINKING=1`; server phải thực sự hỗ trợ nếu bật.

## Isolation giữa các lượt gọi

Mỗi invocation có messages/output reserve/X-Request-ID riêng. Không append
history giữa clarification/router/planner/generator/verifier/repair hoặc giữa
user/turn. Profile client/endpoint/model weights có thể dùng chung; chúng không
định nghĩa một conversation context tích lũy. Budget tính sau chat template cho
riêng request đó, không cộng tokens của các role thành một context window chung.
Các bước sửa chỉ nhận draft/output/feedback liên quan có giới hạn.

Retrieval/evidence state ở RAM của workflow local; selected evidence được serialize
vào request generator/verifier riêng. Không gửi path/ID như thay thế text với kỳ
vọng Modal tự đọc ổ đĩa local. GENERAL_LLM vẫn refusal, không có inference call
riêng trong nhánh này. T81A trong [plan](../../tasks/modal-qwen-plan.md) ghi test
isolation/budget cần bổ sung; checkpoint disk chưa triển khai.

## Wire protocol

- `GET /health`, Bearer auth, bounded 5s probe và response tối đa 65536 bytes.
  Client chỉ coi READY khi JSON có `status="READY"`, đúng `model` và `revision`.
  Local API health CONFIGURED chỉ phản ánh cấu hình. Probe không chạy inference.
- `POST /v1/chat/completions`, Bearer auth và `X-Request-ID`. Body gồm model,
  `model_revision`, messages role/content, temperature, max_tokens,
  `chat_template_kwargs.enable_thinking`, `response_format.type="json_object"`
  và stream. Request/response tối đa 2000000 bytes.
- T82/ADR-0052 thêm `response_format={"type":"json_schema","json_schema":
  {"name":"workflow_output","schema":<JSON Schema>,"strict":true}}` cho các role
  đặt schema từng call. Host forward schema về vLLM để constrained decoding;
  schema đi qua ContextVar/to_thread và được reset sau call, không tích lũy role.
  Client cũ gửi json_object vẫn tương thích. Local schema/citation/semantic
  validators giữ nguyên trách nhiệm; grammar không chứng minh legal correctness.
- Response phải có đúng model, `choices[0].message.content` là JSON object
  **được encode thành string**, `finish_reason="stop"`. Usage chỉ ghi nhận số
  nguyên không âm khi có, không tự bịa token counts.
- HTTP 422 với `error.code="CONTEXT_LIMIT"` (envelope đọc tối đa 4096 bytes)
  thành `PROVIDER_CONTEXT_LIMIT`. HTTP 429 là busy/rate limit; timeout, transport,
  authentication, OOM và malformed envelope là lỗi dịch vụ, không phải legal abstention.
- JSON sai, trailing token, output rỗng hoặc `finish_reason="length"` bị từ chối.
  Schema từng vai trò và citation/semantic/arithmetic gates tiếp tục chạy local.
  Không resubmit prompt đang chờ 303 result lookup hoặc retry lỗi transport.
  Workflow chỉ correction JSON/schema có giới hạn theo ADR-0052; không trả
  draft chưa verifier qua SSE.

Protocol này có trường và health riêng; server OpenAI-compatible hoặc vLLM mặc
định chưa chắc tương thích. Task Modal phải cung cấp wrapper hoặc thay client có
test tương thích rõ ràng; không bỏ readiness/revision/JSON/truncation guards.

## Profile host Modal T81 — deployment live, acceptance theo báo cáo

FP8 W8A8 serving, BF16 residual/KV và native context tối đa 262144 là mục tiêu. Trần logic
không chứng minh GPU fit: phải đo prompt **sau chat template + toàn output reserve**,
VRAM/latency và active budget. Không cắt evidence/output âm thầm để né giới hạn.
Host phải giữ EOS/final JSON, auth/input limits, bounded concurrency/deadline;
workflow cancellation/dedup/recovery và live quality cần verification riêng.

Host Modal có implementation mới trong `serving/`, không phục hồi host Colab.
Non-thinking only; deep-thinking=true bị từ chối 422 đến acceptance riêng.
Deadline host 300s (120s/140s timeout ở endpoint full-native; Modal ASGI HTTP
303 sau 150s); native total context không chứng minh
mọi request 262K hoàn tất trong deadline. Dedup `X-Request-ID` có TTL 120s/32
responses trong một container; restart/replica không bảo đảm exactly-once.
API/web dùng base URL `https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1`.
Không dùng kết quả test HTTP mock làm bằng chứng model/GPU/pháp lý hoạt động thật.
