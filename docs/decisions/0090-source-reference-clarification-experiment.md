# ADR-0090 — Một thử nghiệm catalog/reference cho clarification chung

14/10/2026. **ACCEPTED_CONTRACT_AND_CONDITIONAL_ENVELOPE / IMPLEMENTING.**
User duyệt rõ contract và envelope để thực hiện B2→B3 xuyên suốt. Approval không
là technical/quality PASS hoặc default promotion. Nếu controls fail, không mở
matrix/judge; không xin lại quyền từng helper hoặc reuse reservation cũ.

## Context

T113D/T121A đã complete; T113E thất bại và T113F hoãn. User duyệt tiếp một
can thiệp tổng quát → kiểm chung baseline → đo retrieval/judge → giữ/bỏ.
Public replay142calls xác nhận52grounding errors,39error slots có source-copy/
binding failure. Đây không là39đáp án có thể cứu hoặc bằng chứng model suy luận tốt.

## Proposal

[Contract T121B](../specs/t121b-source-reference-profile-v1.md): Qwen chọn reference
đến source span đã bind; server materialize rồi chạy toàn bộ domain/source checks
trong hai attempts hiện có. Giữ Hybrid+Hierarchy+router và common fairness.
Input catalog cũng đổi, nên gọi bundled representation profile, không isolated
output serialization. Không đưa gold/case IDs/luật riêng theo chủ đề vào runtime.

Riêng server-owned strings cần private materialized quote bound36.000UTF8bytes
và audit contract tương ứng; LEGACY output cap2.000ký tự/schema/prompts không đổi.
Không mở rộng caller inputQuote, số refs/attempts hoặc semantic verdict criteria.
Không tự áp thay đổi này chỉ từ approval quy trình.

Một bounded prototype/defaultOFF; controls48≤1536Qwen, nếuPASS matrix400≤12.800,
judge720savedinputs≤1440attempts;32/workflow,8h/batch. Cap dư cũ không dùng lại.
Các giới hạn này đã được duyệt, chỉ run sau offline gates/freeze.
Không tự promote default hoặc thử phương án khác sau fail.

## Trade-offs và điều kiện

Catalog tăng input và full spans có thể làm quyết định kém chính xác hơn dù
citation hợp lệ. Không claim raw retrieval tăng hoặc Adaptive-specific gain từ
common fix. Counterexample greedy matching, exact compiled return và private
audit roundtrip là blockers phải được kiểm trước live, không phải minor TODO.
Judge vẫn provisional; final-quality/superiority tasks không được đóng từ đây.

Không supersede kiến trúc ADR0086 hoặc sửa hồ sơ T113E/T121A. Code đang triển khai,
chưa live hoặc promote.
