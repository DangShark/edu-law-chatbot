# ADR-0084 — thử thứ tự đọc nguồn với context cố định

APPROVED_FOR_BOUNDED_EXPERIMENT, 13/10/2026. Theo task T118 và user yêu cầu tiếp
tục plan, chuẩn bị một hypothesis sources-first payload order, default OFF.
[Contract](../specs/t118-sources-first-presentation-v1.md).

Không khẳng định lỗi nghĩa do serialization. Audit v3 xác nhận source đã có,
nhưng model đổi chủ thể/điều kiện và verifier cho qua. Exact dedup chỉ nhỏ nên
không triển khai catalog/summary/LLM mới để chữa lỗi chưa chứng minh.

Một shared helper đảo top-level key order, bảo toàn parse-equivalent payload,
system/schema/source/E-IDs và decoding. Runtime/common methods opt-in rõ ràng,
không dùng failed R1 hoặc tự promote. Frozen v5/v3 receipts giữ nguyên.

Live proposal: 8 input × 2 presentations, tối đa80 Qwen calls, no judge; cần
disposition người dùng trước network, freeze inputs/obligations trước outputs.
Một batch, không sweep, giữ errors và kết quả âm; quality review riêng.

Người dùng đã chọn “Duyệt triển khai và thử bounded live” cho đúng hypothesis
và trần80calls/twoorders/nojudge/defaultOFF. Đây không phải approval promotion,
confirmation batch thứ hai hoặc batch200. Recipe controls phải khóa trước run.
