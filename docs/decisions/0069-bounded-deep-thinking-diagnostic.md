# ADR-0069 — Thử thinking giới hạn cho Qwen4B DEEP

## Trạng thái

ACCEPTED_DEVELOPMENT_ONLY — 11/10/2026; user duyệt đề xuất từ receipt T109.
Bổ sung ADR-0063/0068: cho phép diagnostic thinking, không đổi default web hoặc
protocol comparison non-thinking đã khóa. Không thay model/kiến trúc/corpus.

## Quyết định

- Opt-in Python `build_query_providers(..., development_deep_thinking=True)`
  chỉ áp dụng EmpirioLabs, chỉ DEEP. Gửi `enable_thinking=true` và
  `thinking_budget=1024`; các roles decision/FAST/planner/rerank/support vẫn tắt.
  Không thêm env flag tự bật, không sửa `.env`. Temperature 0, web search false.
- Budget1024 là cấu hình request được provider công bố, không tự chứng minh
  service thực thi trần đó. Giữ max output hiện có và kiểm usage thực tế; báo
  UNKNOWN nếu không có reasoning telemetry. Không suy thinking hoạt động từ flag.
- Parser chỉ nhận final JSON từ message.content; không nối reasoning_content,
  sửa JSON hoặc lấy reasoning làm căn cứ. Truncated/invalid output vẫn bị chặn;
  không fallback sang non-thinking hoặc model khác.
- Freeze saved inputs trước calls, paired non-thinking/thinking từng input,
  cùng prompt/evidence/schema/output cap. Tối đa16calls cho diagnostic đầu tiên,
  một call mỗi input/condition, không correction/retry chọn đáp án tốt nhất.
  Dừng transport/provider failure, giữ lỗi trong receipt; không reset run cũ.
- Controls gồm generation, correct/incorrect rule application, exact boundary,
  thiếu tiền đề và near-topic citation. Nhãn expected chỉ để source review sau
  chạy, không gửi vào model. Không gọi judge/Modal, fine-tune hoặc ACD.
- Lưu final output, hashes, safe token/latency/error metadata riêng dưới tmp;
  reasoning không đưa ra public API. Không dùng model verdict làm gold pháp lý.

## Gate và hệ quả

Diagnostic PASS không đóng T109/C1. Nếu có lợi mới confirm frozen workflows với
router thật, clarification và web; nếu promote shared decoding/generator/verifier
phải cùng policy cho baseline và version protocol trước comparison. Thinking
không sửa source loss trước generation. Nếu vẫn có falsePASS/false-abstention
thì giữ opt-in và báo kết quả âm, không nâng budget hoặc nới gate để đạt PASS.

## Receipt11/10

Initial paired16calls dừng tại provider output failure. Một pair có citation
fixture sai được giữ/exclude khỏi quality; corrected fixture v2 freeze riêng và
chạy2calls, không retry negative control lỗi. Tổng18calls/73269tokens; chưa đạt
promotion gate, default OFF. [Kết quả](../operations/t109-bounded-thinking-20261011.md).

## Nguồn

[EmpirioLabs Qwen3.5-4B](https://docs.empiriolabs.ai/models/qwen3-5-4b), kiểm
11/10/2026: enable_thinking boolean, thinking_budget1024–32768, JSON Schema.
Tài liệu là capability contract, chưa là receipt inference hay legal accuracy.
