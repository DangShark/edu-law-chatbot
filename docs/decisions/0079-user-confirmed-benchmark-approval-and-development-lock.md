# ADR-0079 — Đóng T111 bằng xác nhận của chủ đề tài, giữ exposure riêng

Trạng thái: ACCEPTED, 13/10/2026. Phạm vi quyết định chỉ là hồ sơ T111.

## Bối cảnh và quyền

Chủ đề tài xác nhận trong hội thoại: “300 câu này tôi đã duyệt nhiều lần rồi
nên bạn ko cần duyệt lại nhé”, sau đó yêu cầu “đóng hồ sơ T111 → chốt hướng
xử lý T109/T116 → kiểm live T115 và chạy T117”.

QC T111A đã hoàn tất tầng cấu trúc, nhưng không phải phê duyệt nội dung.
Bộ 300 đã được dùng phát triển. T111 ban đầu dự kiến một tập mới 150 câu;
người dùng chọn giữ bộ hiện hành và không yêu cầu biên soạn/rà lại.

## Quyết định

- Nhận xác nhận của chủ đề tài cho toàn bộ đúng phiên bản 300 câu hiện hành.
  Ghi `USER_CONFIRMED_APPROVED` trong approval sidecar, bind source SHA-256,
  số mẫu và danh tính reviewer theo vai trò `PROJECT_AUTHOR_USER`.
- Khóa nguyên byte dataset, schema, tiêu chuẩn, Tree và ba PDF. Không sửa
  question/answer/claim/evidence/family hoặc `candidateStatus` trong nguồn.
  Không chuyển PENDING của packet QC lịch sử thành agent PDF/source review.
- Đóng T111A/B và T111 trong phạm vi **phê duyệt nội dung theo xác nhận của
  user + khóa bộ đánh giá phát triển**. T111 không chứng nhận tập final độc lập;
  yêu cầu held-out chưa được đáp ứng và phải ghi là `NOT_CERTIFIED`.
- Approval không làm mất exposure: `DEVELOPMENT_REUSED`, `heldOut=false`.
  Không dựng lại lịch sử các lần người dùng duyệt hoặc biên bản tìm nguồn
  âm tính; xác nhận hiện tại là user attestation, không audit độc lập mới.
- T109/T116 quality và T115/T117 readiness vẫn giữ nguyên. Không suy từ
  approval dữ liệu rằng verifier/judge đã đạt gate hoặc Adaptive vượt baseline.

## Verification và hậu quả

Kiểm JSON Schema toàn 300, source hash, số mẫu/family/types, các binding tới
schema/Tree/standards/canonical PDFs/QC snapshot/usage ledger. Giữ artifacts
lịch sử nguyên byte; manifest QC cũ pin README tại thời điểm tạo, không ghi
đè manifest khi README mới cập nhật phê duyệt.

Các công cụ evaluation hiện tại vẫn kiểm candidate schema/status và frozen
protocol như trước; sidecar này là hồ sơ phê duyệt, không cờ runtime mở gate.
Thay đổi source/schema/Tree/corpus sau khóa cần phiên bản mới và phê duyệt mới.
Tuyên bố tổng quát hóa hoặc superiority cuối vẫn cần thiết kế/nguồn đánh giá
độc lập được duyệt riêng. Không sửa corpus/index/runtime/scorer hoặc `.env`.
