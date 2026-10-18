# ADR-0095 — Typed wire cho clarification trong T135

15/10/2026. **SELECTED_WITHIN_APPROVED_T135 / EXPERIMENTAL_OFF / NO_LIVE_ENVELOPE.**

User đã chốt T135–T137 và yêu cầu thực hiện. Replay đủ54grounding failures
của T132C xác định lỗi biểu diễn nguồn/caller và trạng thái dư thừa; không có
bằng chứng một bug retrieval giải thích nhóm này. Chọn đúng một prototype
private wire theo [contract](../specs/t135-typed-clarification-wire-v1.md).

Dùng một mode, sourceRef và callerRef; server compile field phụ thuộc rồi chạy
nguyên source/domain/release guards cũ. Tái dùng catalog/materializer T121B,
kiểm thêm đối chứng source-reference-only để không gán lợi ích cho phần đã thử.
Không đổi generation/verifier LEGACY như ANSWER_LED_V1; các candidate FAIL giữ OFF.

Phạm vi quyền là chẩn đoán/contract/prototype/regression offline theo T135 đã
duyệt; không tự xem ADR này là quyền live hoặc promote. Runtime mặc định,
model/provider/data/gold/scorer/kiến trúc/quality bar giữ nguyên. T136 cần
controls/protocol/envelope cụ thể trước inference, T137 phụ thuộc quality PASS.
Technical validity, source witness và automated judge không là legal correctness.
