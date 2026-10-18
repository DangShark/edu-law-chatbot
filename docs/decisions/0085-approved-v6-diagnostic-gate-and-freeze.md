# ADR-0085 — gate và freeze diagnostic v6

ACCEPTED, 13/10/2026. User chọn “Duyệt hướng v6, triển khai gate và freeze mới”
cho [disposition C2](../specs/c2-diagnostic-next-step-v1.md). Đây là approval
thay dependency thí nghiệm sau audit C2A, không giảm runtime/legal quality bar.

[Protocol v6](../evaluation/empiriolabs-development-protocol-v6.md) kế thừa sample,
scorer, models/temp0, budgets/statistics/review policy v5, pin shared contract v3.
Handled output errors và semantic mistakes được giữ trong diagnostic denominator;
smoke cần đủ10settled rows, valid lineage/parity/source/API-web-SSE và ít nhất
một grounded draft/method. Infra/config/auth/hash/model/unknown errors vẫn FAIL.

V5 original/continuation FAIL, T118A FAIL_TO_PROMOTE, R1 STOPPED giữ bất biến.
Không đổi router/Hybrid/Hierarchy, gold300, corpus/index hoặc judge calibration
tolerance. Sources-first OFF; T109/T116/T118 quality chưa đạt. Không fine-tune,
ACD, Modal hoặc larger-model fallback.

Triển khai offline gate/freeze trước smoke mới; không coi unit PASS là live PASS,
không tự mở development200 chỉ vì đã tạo freeze. Mọi phép đo dùng receipt/cap
mới, không dùng lại attempts còn dư, whole-case retry hoặc sửa labels theo score.
