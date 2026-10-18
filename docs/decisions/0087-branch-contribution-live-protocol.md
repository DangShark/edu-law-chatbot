# ADR-0087 — Bounded branch-contribution measurement

ACCEPTED scope/budgets,14/10/2026, theo trả lời user “Duyệt protocol và các giới
hạn mới”. Tiếp nối ADR0086; không thay kiến trúc hoặc chứng nhận chất lượng.

## Quyết định

- Sau T113D4 và T121A2 technical gates, khóa protocol/sample/order/hashes mới
  rồi chạy smoke8slots≤256Qwen calls; chỉ khi smoke đủ parity/source/trace và ít
  nhất một grounded draft mỗi method mới chạy development50×4≤6400Qwen calls.
- Giữ development50 T117, ghi DEVELOPMENT_REUSED; không thay câu gold, không
  chọn câu theo kết quả và không gọi sample này là held-out.
- Bốn interventions: N native Hybrid baseline, H forced internal Hybrid,
  T forced Hierarchy/BookRAG, A actual Adaptive router/escalation. Forced methods
  vẫn chạy full shared clarification/generation/verifier/repair và cùng reasoning
  role DEEP non-thinking. Forced Hierarchy không phải baseline Graph.
- Query-time Qwen3.5-4B EmpirioLabs, temperature0/thinkingOFF,32calls/workflow;
  mỗi batch8h, no case retry/resume/reset. Drift/cap/auth/config/unsafe source/
  unexpected failure dừng theo protocol. Handled model-output/semantic errors
  được ghi đủ trace và giữ mẫu số, không tự coi mọi đáp án sai là fatal hạ tầng.
- Judge chỉ chấm saved PRE/POST, cùng official DeepSeek/temp0/LEGACY/output2048,
  tối đa720physical attempts (≤2/unique input), dedupe exact-input; provisional.
  Không dùng source/gold/reference vào router/retrieval/generator.
- Giữ scorer, Recall@5 và Strict POST là chính; contrasts/statistics/review phải
  được ghi trước freeze/live. Báo mọi error/NOT_RUN và kết quả âm; không hứa thắng.

[Protocol chi tiết](../evaluation/branch-contribution-protocol-v1.md) giữ condition,
sample/order/stops/denominators và review. Không dùng lại quyền, counter hoặc
reservation của T117; freeze/source snapshot mới và folders mới dưới tmp/t121a.

## Giới hạn

Đây là development diagnostic để chọn hướng tiếp, không là final comparison với
Dense/Hybrid/Graph/Adaptive hoặc calibration judge. T109/T116 quality OPEN;
T118–T120 vẫn paused cho tới report A4 và quyết định có bằng chứng. Shared fixes
áp dụng cả baseline, không chọn bản cũ làm baseline để tạo lợi thế giả.
