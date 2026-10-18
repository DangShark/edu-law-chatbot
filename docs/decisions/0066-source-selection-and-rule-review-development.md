# ADR-0066 — Source selection và rule-bound review cho T109

## Trạng thái

ACCEPTED_DEVELOPMENT_ONLY — 11/10/2026. Chưa đổi default web/runtime.

## Bối cảnh

T109C3 exact replay xác nhận Hybrid tìm được điều cần dùng nhưng packing toàn
điều theo rank làm mất nguồn. Verifier boolean còn nhận nhầm nguồn gần chủ đề,
và bắt kể lại điều kiện mà câu hỏi đã giả định hoàn thành.

## Quyết định

Thử hai lát độc lập, có cờ constructor mặc định tắt và receipt mới:

1. `SourceSelector` dùng provider planner hiện có để chọn trong các candidate
   của từng văn bản. Output `selections: [{nodeId, quote}]`; node phải thuộc đúng
   pool/văn bản, quote nguyên văn 8–600 ký tự, node không lặp. Giữ nguyên toàn bộ
   Evidence và citation metadata; không tạo đoạn luật, không lấy nguồn ngoài pool.
   Mỗi văn bản có phần bằng nhau của byte budget; không cắt điều, không bỏ âm thầm
   một lựa chọn khi vượt budget. Tối đa hai schema attempts/văn bản; empty output
   không được suy ra quy chế không có quy định. Không thay vector/index/RRF.
2. Verifier development buộc kết luận supported gắn với operative rule quote
   trong chính citedSources và đối chiếu fact/threshold/exception; holistic review
   phải phân biệt quy tắc quyết định với điều kiện đã giả định đáp ứng. Quote đúng
   chỉ chứng minh provenance, không tự chứng minh suy luận đúng.

Đây là sửa pipeline chung, không thay Adaptive thành BookRAG, không bật rerank,
support T103, ACD, thinking hoặc fine-tune. Generator coverage ADR-0065 được bật
trong cùng profile development; baseline phải dùng cùng generator/verifier.

## Verification và promotion

Test độc lập RED→GREEN cho ownership/quotes/bytes/attempt cap và control verifier;
freeze input trước live, lưu mọi lỗi. Chạy lại lookup, multi-version, exception,
exact boundary, given assumptions, clarification và citation gần chủ đề; cần ràng
buộc nguồn và đúng nội dung, không chỉ JSON PASS. Full workflow + web/SSE trước
default promotion. Không sửa gold/scorer để đạt gate, không coi controls là held-out.

## Hệ quả

Selection thêm tối đa hai calls/văn bản, cần đo latency/token. Có thể thiếu nguồn
ngoài candidate pool; selector không chứng minh corpus-wide absence. Nếu controls
không đạt, giữ development và ghi failure; không đóng T109/C1.
