# Adaptive workflow API contract v1

## Cập nhật hiện hành — 10/10/2026

Profile query-time hiện hành theo ADR-0063 là EmpirioLabs Qwen3.5-4B,
temperature0/thinkingfalse/web-searchfalse; DeepSeek giữ cho offline data/judge.
Đoạn trạng thái 25/09 bên dưới là mốc lịch sử, không phải cấu hình provider/index
hiện hành; [status](../status/current.md) và ADR mới hơn ưu tiên.

T112 thêm các field có default rỗng/null trong trace, không đổi response union:
`failures` chứa stage/code/status an toàn; `outputAttempts` chứa thứ tự/schema/
input/response hashes, field paths và outcome; `providerCalls[].finishReason`
được lọc bằng allowlist. Field paths không chứa value hay key lạ từ output.
Private `WorkflowRun.context_snapshots` chỉ phục vụ evaluation, không serialize
vào HTTP/SSE và không log. Lỗi provider/schema vẫn ERROR, không thành ABSTENTION.
[Contract diagnostics / giới hạn](../operations/workflow-failure-diagnostics-20261010.md).

Trạng thái: implementation contract của demo local, cập nhật 2026-09-25. Nguồn ưu tiên là
Specification adaptive, ADR-0039, ADR-0037, ADR-0035, ADR-0033 và ADR-0026; tài liệu này không đổi kiến trúc hoặc tập
corpus. Runtime mặc định dùng Hybrid (index `standard-v1-3`,
`AITeamVN/Vietnamese_Embedding`) + Hierarchical Graph v4.2. Graph v5
chưa được bật mặc định; QLoRA 2B/4B để Giai đoạn 5. Các node LLM query-time
dùng `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính thức của DeepSeek,
chọn non-thinking hoặc thinking `high` theo ADR-0037; fast path giữ
`temperature=0`, với prompt tiếng Việt; response
union và citation contract không đổi.

## Request / response

`POST /api/v1/answers` và `POST /api/v1/answer-streams` nhận JSON:

```json
{"question":"Điểm B+ theo quy chế 2014 là bao nhiêu?","context":{"documentId":"vnu_qd_5115_2014","admissionYear":2014}}
```

`question` dài 1–4.000 ký tự. `context` tùy chọn gồm `subject`, `program`,
`documentId`, `cohortCode`, `admissionYear`, `period` (camelCase). Không mặc định
năm tuyển sinh hiện tại. Parser/response model dùng Pydantic strict extra-forbid.

Mọi response có `type`, `requestId`, `trace`. Union phân biệt:

| `type` | Trường riêng | Ranh giới |
| --- | --- | --- |
| `ANSWER` | `answerMode=GROUNDED`, `route`, `answer`, `citations[]` | Ít nhất một citation đã resolve sang node/trang canonical; verifier LLM PASS không đồng nghĩa phê duyệt pháp lý độc lập. |
| `CLARIFICATION` | `question`, `missingSlots[]`, optional `missingFacts[{name,question}]` | Ít nhất một slot hoặc fact; tối đa6facts, không sinh kết luận pháp lý. Facts rỗng được bỏ khỏi legacy wire. |
| `GENERAL_ANSWER` | `answerMode=GENERAL_KNOWLEDGE`, `route=GENERAL_LLM`, `answer`, `notice`, `citations=[]` | Lời từ chối ngoài phạm vi xác định; không retrieval hoặc provider LLM. Tên mode giữ để tương thích v1. |
| `ABSTENTION` | `answerMode=INSUFFICIENT_EVIDENCE`, `route`, `reason`, `citations=[]` | Không suy đoán từ evidence thiếu. |
| `ERROR` | `code`, `message` | Không lộ prompt/key/path; provider lỗi có code miền, lỗi bất ngờ thành `INTERNAL_ERROR`. |

`ANSWER.answer` là plain text được định dạng xác định **sau** khi claim và
citation đã qua verifier: giữ thứ tự claim/phép tính và chỉ gắn nhãn `[E#]` vào
nhận định tương ứng. Metadata Điều/Khoản/Điểm, số hiệu/năm và trang hiển thị ở
citation card, không lặp thành dòng `Căn cứ` trong thân câu trả lời.
Không tự thêm kết luận hoặc ép tiêu đề/phần tính toán ở cuối. Nhiều node cùng
evidenceId vẫn được ghi đủ. Phép tính tín chỉ/GPA phải hiển thị
đầu vào, biểu thức và kết quả; kiểm số học xác định chặn sai số hiển nhiên trước
semantic verifier. `citations[]` vẫn là metadata nguồn chuẩn, không suy metadata
từ chuỗi `[E#]`. Không đổi response union hay SSE; chi tiết ở ADR-0027/ADR-0033.
Repair nhận bản nháp trước cùng evidence và feedback, tối đa hai lượt.

`trace.normalizedContext` giữ giá trị slot được Clarification nhận diện và context
người dùng đã cung cấp; khi đã route, `routeDecision.normalizedContext` là context
sau Routing. Slot do LLM nhận diện vẫn là dự đoán, chưa phải nhãn gold T58A.
`routeDecision.retrievalStrategy` là `HYBRID_ONLY`, `HIERARCHICAL_ONLY`, `BOTH`
hoặc `NOT_APPLICABLE`. Đây là chiến lược truy xuất quan sát được, không phải route
thứ tư: `BOTH` vẫn công bố route `HIERARCHICAL_RAG`, hợp nhất hai danh sách evidence
trong một ngân sách cố định rồi chỉ sinh và kiểm chứng một đáp án.
`trace` ghi route/slot, số candidate/selected/cited evidence, chế độ suy luận,
latency theo stage, số lượt provider, token usage khi API cung cấp, verifier verdict
và trạng thái repair; không
ghi chain-of-thought, raw prompt, raw provider output hoặc credential. Internal
`VerificationAudit` giữ bản nháp và verdict trước/sau repair cho T50D, không đưa
ra HTTP. Deterministic citation check và semantic LLM judgment là hai tầng riêng.

Parser migration vẫn nhận `STANDARD_RAG`/`STANDARD_ONLY` từ payload lịch sử và
chuẩn hóa thành `HYBRID_RAG`/`HYBRID_ONLY`; response mới chỉ xuất tên mới.

## SSE / source / errors

SSE dùng POST và kết thúc bằng `done` chứa đúng response union như `/answers`.
`status` xuất trước khi workflow xử lý; `route`, `clarification`, `citations`,
`delta`, `error` chỉ xuất khi tương ứng. `delta` hiện là một event chứa answer
đầy đủ sau verifier, **không phải token-level streaming**. Client ngắt kết nối
trước khi trả lời xong sẽ không nhận event cuối.

Source endpoint chỉ nhận cặp document/node ID đã có trong Clean Tree. Server
không nhận filesystem path từ client và không trả canonical path; chỉ trả
`documentNumber`, `documentTitle`, `hierarchyPath`, `excerpt`,
`canonicalPageStart/End`, `coveredNodeIds`. 404 cho node sai hoặc doc/node không
khớp. Health 503 khi config/artifact/provider chưa sẵn sàng. Request lỗi có
`{"error":{"code":"VALIDATION_ERROR|NOT_READY|NOT_FOUND","message":"..."}}`;
runtime `ERROR` giữ union với HTTP 503/500.

Phiên bản này chỉ phục vụ loopback local. Chưa có auth/rate limit để public
Internet; không đưa web/API ra ngoài máy cho tới khi có ADR và hardening tương ứng.
