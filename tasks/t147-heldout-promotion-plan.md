# T147 — Held-out một lần + promote; T148 — câu hành vi (task riêng)

Mã T146 đã dùng cho rà gold 300 câu (phiên khác, 18/10); task này đổi mã T147/T148.

Quyết định: [ADR-0103](../docs/decisions/0103-heldout-promotion-and-behavior-task.md). User duyệt
18/10/2026: chạy held-out một lần; promote cấu hình T145 nếu đạt; xử lý câu hỏi lại / không đủ căn cứ
như task riêng.

## T147

| Task | Nội dung | LLM | Verification |
|---|---|---|---|
| T147A | ADR-0103, plan/todo, task plan | 0 | Tài liệu |
| T147B | Runner `edu_law_eval.t147_heldout` (freeze code/cấu hình trùng dev T145 + kiểm chuỗi sửa dataset, chấm lại mốc T141 trên dataset mới có parity, chọn held-out có cờ xác nhận, chạy một lần, gate R1/A1–A3) + test | 0 | Test, ruff, mypy |
| T147C | Live held-out: retrieval V4 (143) + đáp án ứng viên/mốc (159) | Qwen + DeepSeek | Receipt `tmp/t147/heldout-v1/` |
| T147D | Nếu đạt: promote (mặc định runtime + biến quay về) + test + tài liệu; nếu không: báo cáo, giữ OFF | 0 | Test, regression |
| T147E | Báo cáo, status | 0 | Báo cáo |

Envelope: ≤ 1.700 Qwen, ≤ 350 DeepSeek (chi tiết ADR-0103).

## T148 (sau T147, chỉ dev)

| Task | Nội dung |
|---|---|
| T148A | Phân tích 16 câu hành vi dev (6 CLARIFICATION, 10 INSUFFICIENT_EVIDENCE) từ receipt T145H: hệ thống làm gì, vì sao sai (clarification APPLICABILITY_V1 fail-open, tầng đáp án không từ chối, ...) |
| T148B | Đề xuất giải pháp + ADR; chờ user duyệt nếu đổi kiến trúc/protocol |
| T148C | Triển khai profile OFF + test; đo dev (hành vi + không giảm strict grounded) |
