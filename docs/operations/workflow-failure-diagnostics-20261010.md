# T112 — Chẩn đoán generation/verification/repair failure

Ngày thực hiện: 10/10/2026. Phạm vi: implementation và kiểm offline. Không đọc
hoặc sửa `.env`, không gọi API trả phí, không chạy/deploy Modal. Không sửa
corpus, embedding/index, router policy, answer prompt hoặc gate pháp lý.

## Nguyên nhân mất thông tin trước đây

`VerificationAudit` chỉ được tạo sau generation và verification đầu tiên. Vì
vậy lỗi ở generation/verification làm mất context trong kết quả evaluation.
Lỗi ở repair còn có thể giữ audit cũ; `repairAttempted` được đặt sau khi repair
verification trả về nên có thể ghi false dù đã gửi repair. Schema retry bỏ mất
field path và các attempt trước; telemetry không có finish reason.

## Các lát đã triển khai

- A: private `ContextSnapshot`, snapshot trước mỗi generation/verification/repair,
  giữ cả hai repair attempt; terminal failure có stage/code/status và đặt
  `repairAttempted` trước call. `WorkflowRun` giữ snapshot độc lập với audit.
- B1: `providers/diagnostics.py` quan sát từng output-schema attempt trong
  generator và structured verifier. Giữ schema/input/response SHA-256, field
  paths và outcome; không lưu prompt/output body hoặc `str(exception)` vào trace.
- B2: EmpirioLabs giữ finish reason đã lọc; contracts/engine đưa metadata an toàn
  vào `trace.providerCalls`, `trace.outputAttempts` và `trace.failures`.
- C: `run_candidate_answer_case` lưu snapshot và dùng context thực sự của attempt
  cuối, kể cả ERROR trước khi có audit. HTTP/SSE được kiểm qua workflow thật và
  fake provider; snapshot/bản nháp vẫn không ra response công khai.

Không thêm call hoặc retry. Giữ giới hạn JSON attempts và hai vòng answer repair
hiện có. Cả hai retrieval branches đi qua cùng engine và diagnostics; baseline
chạy qua common-workflow cũng nhận thay đổi. Adapter B1/B3 riêng còn thuộc T115.

## Contract và cách đọc

Public response giữ nguyên kiểu ANSWER/ERROR/ABSTENTION và HTTP status. Trace chỉ
thêm các field có default rỗng/null:

- `failures`: terminal stage, provider-domain code, response code và HTTP status.
- `outputAttempts`: thứ tự trong từng stage, schema/input/response hashes,
  validation code, field paths, status và finish reason. Retry phục hồi thành
  công vẫn giữ attempt thất bại trước đó; nó không là semantic verdict.
- `providerCalls[].finishReason`: stop/length/content_filter/tool_calls/
  function_call; giá trị ngoài allowlist là UNKNOWN, không được echo.

`fieldPaths` chỉ chứa tên field từ schema và index. Key lạ là `*`, lỗi JSON ở
root là `$`; không chứa error message, input value hoặc validator context.
Field paths rỗng khi provider/transport không có lỗi field xác định. Finish
reason null khi không nhận được envelope hoặc fake provider không cung cấp;
không suy đoán thành stop. Response hash null nếu client không trả content.

Private `WorkflowRun.context_snapshots` chứa context chuẩn hóa, selected evidence
nguyên văn, candidate IDs, question parts, required documents và input draft.
`contextSha256` khóa JSON canonical của context/evidence/question parts/required
documents/input draft, không phải hash toàn bộ HTTP payload. `inputSha256` trong
output attempt khóa role messages, `schemaSha256` khóa schema thực sự đã gửi.
`questionSha256` khóa câu hỏi gốc; replay vẫn cần câu hỏi và bundle/source/code
manifest của run. Đây là dữ liệu chẩn đoán, chưa phải replay runner tự động.

Evaluation JSONL thêm `diagnosticsSchemaVersion=workflow-diagnostics-v1` và
`contextSnapshots`; records lịch sử không được sửa hay tự điền snapshot. Artifact
development vẫn ở thư mục output của runner dưới `tmp/`, không commit. Snapshot
có thể chứa câu hỏi/tình huống người dùng và bản nháp chưa xác minh: không log,
đưa ra frontend hoặc công bố nguyên bộ khi chưa rà dữ liệu nhạy cảm. Không chứa
API key/header/error body; không bật lưu snapshot web xuống đĩa mặc định.

Context đã retrieve được vẫn có thể có retrieval recall >0 khi generation lỗi;
đó không phải answer success. ERROR vẫn không có đáp án, behaviorMatched=false
trên grounded case và không bị loại khỏi mẫu số. Không sửa score lịch sử T104.
Lỗi lập trình bất ngờ vẫn do API chuyển thành INTERNAL_ERROR, không bị diễn giải
thành thiếu căn cứ. Instrumentation thấy exception chưa phân loại sẽ ghi
UNCLASSIFIED_FAILURE thay vì success, nhưng không tự catch toàn bộ Exception
để che bug. T112 tập trung lỗi miền provider/schema trong các stage đã nêu.

## Verification

Test mới: 19 cases, gồm bốn stage lỗi, đủ hai repair attempt, schema retry/path,
hash reproduction/input drift, request isolation, finish allowlist, evaluation
context trước audit và HTTP/SSE không lộ dữ liệu riêng tư. Test tái hiện thiếu
snapshot/attempt/finish metadata đã RED trước sửa. Mutation đổi
`repairAttempted=True` thành false bị hai test repair bắt lỗi; đã phục hồi code.

20 test focused PASS (19 mới và một test compatibility cũ). Lượt root đầu:
1302 PASS, một assertion trace cũ thiếu hai field mới; đã bổ sung assertions cho
metadata mới, giữ nguyên toàn bộ assertions cũ. Ruff PASS; strict mypy
Python3.12 PASS (175 source files). Full root regression v2: **1303 PASS**, một
warning Starlette/httpx có sẵn, 227,46giây. V-W/V-A/V-L và evaluation tests đã
đạt; T112 hoàn tất ở phạm vi implementation/offline verification.

```powershell
$env:UV_CACHE_DIR='D:\edu-law-chatbot\tmp\uv-cache'
uv run --locked --offline pytest -q --basetemp=tmp/t112/pytest-final-v2 -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Chưa có điểm accuracy/latency/cost EmpirioLabs mới; diagnostics không chứng minh
câu trả lời đúng pháp lý. T109/T110C/T115 còn mở. Sau T112 là T113 kiểm calculation
guards, tiếp theo T114 clarification; không bật T103/fine-tune/ACD.
