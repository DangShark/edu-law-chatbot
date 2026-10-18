# T109A — Kiểm tra schema từng vai trò qua EmpirioLabs

Ngày 11/10/2026. User cho phép **một lượt smoke tối đa10 inference**; đã chạy
6 lượt, không gọi thêm dev/web/judge hoặc Modal. Đây là kiểm tra hoạt động với
căn cứ được cấp sẵn, **không là retrieval evaluation hoặc legal accuracy**.

## Phân tích → plan → todo → complete

Basic CLI `workflow-provider-smoke` chỉ kiểm JSON ok, chưa đủ T109. Thêm runner
public `workflow/provider_smoke.py` gọi đúng agent/prompt/parser hiện hành cho
clarification, router, planner, generation, verification và repair. CLI riêng
`workflow-role-smoke` nối factory EmpirioLabs và SourceResolver canonical;
không sửa prompt, router policy, retrieval, scorer hoặc nội dung nguồn.

Lát A: runner/test; B: CLI/test; C1: README/runbook/layout; C2: receipt/status/
plan/todo. Giữ basic smoke tương thích. T109A hoàn tất implementation và một
live role smoke; T109/C1 vẫn mở cho workflows đa dạng và web/API/SSE.

Fixture là đoạn canonical Điều42/2010 từ Tree, không là kết quả retrieval.
Clarification dùng câu cá nhân thiếu ngữ cảnh để thật sự gọi LLM, thay vì rơi
vào lookup shortcut. Repair gọi đúng repair prompt trên draft vừa sinh, kể cả
khi verifier PASS; **không chứng minh repair đã sửa một lỗi pháp lý thật**.
Schema smoke chỉ yêu cầu verifier trả verdict hợp lệ, không ép supported=true.
Verdict FAIL được lưu rõ; không đồng nhất schema PASS với legal correctness.

## Kết quả live

Command help đã kiểm trước; chạy một lần:

```powershell
uv run --locked --offline edu-law-rag workflow-role-smoke --output tmp/t109/role-smoke-20261011-v1.json --confirm-max-10-live-calls
```

`--offline` chỉ khóa dependency resolution của uv, không chặn API. Client tự
nạp credential ở live boundary; không in/đọc key vào hội thoại hoặc receipt.
Không xem, sửa hoặc ghi lại nội dung `.env` trong lượt này.

Kết quả `ROLE_SCHEMA_SMOKE_PASS`, model `qwen3-5-4b`; temperature0, thinking/
webfalse. Decision/planner max1024; generation/verifier/repair dùng DEEP max16384;
timeout240s. Chỉ kiểm semantic verifier trên draft một claim trong lượt này;
holistic/multi-document/FAST budget/full grounded-clarification còn phải kiểm
trên workflows đa dạng. Không tự bật feature phụ để đạt PASS.

| Role | Thời gian stage (giây) | Input tokens | Output tokens | Attempts |
|---|---:|---:|---:|---:|
| Clarification | 2,936 | 960 | 140 | 1 |
| Router | 1,074 | 1.089 | 37 | 1 |
| Planner | 1,284 | 303 | 57 | 1 |
| Generation | 2,501 | 2.298 | 105 | 1 |
| Verification | 1,062 | 2.020 | 23 | 1 |
| Repair | 1,582 | 2.506 | 106 | 1 |

Tổng runner **10,440giây**, input9176/output468/total9644tokens, reasoning0;
cả6calls finishReason=stop. Không tính thời gian catalog probe, khởi động CLI,
embedding/retrieval, API/SSE/browser. Đây không là latency benchmark toàn chatbot.
Verifier trả PASS ở lượt này, nhưng chưa rà output theo PDF/human hoặc judge.
Không có schema correction hay workflow retry. Chi phí tiền ghi **UNKNOWN** vì
chưa khóa đơn giá/billing receipt; không báo0 hoặc suy giá từ token mà thiếu căn cứ.

Receipt local ignored: `tmp/t109/role-smoke-20261011-v1.json`, SHA-256
`ca7f7f404f11489b03320de3d952932c4b0f7f92484e493e2163fd1f1bbd1351`.
Tree SHA `fd8e0d00d2deff68d1b02ed63f9783b2769b725d4175866477881efb5b373e44`;
dataset vẫn `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Receipt giữ input/schema/response hashes, usage/latency/finish/error; không lưu
prompt, raw output hoặc raw exception. Không ghi đè receipt đã tồn tại.

## Verification offline

- RED runner: module chưa tồn tại; RED CLI:8FAIL trước registration/wiring.
- GREEN:12 runner +8 CLI cases; focused CLI/providers/runner **168PASS**.
- Root regression **1467PASS**,1warning Starlette/httpx đã có;101,64s.
- Ruff toàn rag_engine/eval_harness/query_api PASS; mypy **183source files PASS**.
- Mutation đảo router fallback check: **9FAIL/3PASS**, restore đúng hash
  `9d40b0998156bb0bb678b809d4bc92c349c7730c4e38c613f9271c4595c74e75`.
  Sau restore root PASS; test-only formatting và tăng độ chặt existing-receipt
  fixture được kiểm lại12runner/8CLI PASS, không gọi API lại.
- Kiểm fail-fast, input/model/evidence preflight, không nhận router fallback là
  PASS, cap trước transport và worst-case local correction đủ10calls. Verifier
  FAIL vẫn chỉ là parsed verdict; invalid/empty draft không được bỏ qua verifier.
- Missing opt-in/bad output/existing receipt chặn trước credential; provider khác
  bị từ chối, probe failure có sanitized receipt và0inference. Unit tests không mạng.

Kỹ năng test trước/triển khai từng lát cắt yêu cầu RED→GREEN, mutation và giữ task
cha mở khi mới đạt role smoke. Không commit/push worktree đang có thay đổi khác.

## Bước tiếp theo

T109B: kiểm workflows dev đa dạng (tra cứu, so sánh, tình huống, làm rõ) và một
câu web/API/SSE; phải duyệt giới hạn live riêng, không dùng phần budget chưa tiêu
của role smoke để tự mở một run khác. Sau đó review C1 và full protocol T110/T115.
T116 cần human review, ngưỡng chấp nhận được user duyệt và DeepSeek live opt-in
riêng trước calibration. T117 comparison vẫn chưa mở; không có score mới hoặc
kết luận Adaptive vượt baseline từ lượt này.
