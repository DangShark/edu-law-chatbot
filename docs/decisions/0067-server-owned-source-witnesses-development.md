# ADR-0067 — Server-owned source witnesses cho T109

## Trạng thái

ACCEPTED_DEVELOPMENT_ONLY — 11/10/2026; bổ sung ADR-0066 sau live v3 có lỗi.

## Bối cảnh và quyết định

V3 ghi nhận selector và verifier bị lỗi quote/source-label bookkeeping; fixed-stage
đã giữ raw output xác nhận việc gán sai node, lặp node và quote diễn giải. Không
thể bỏ provenance validation để cho qua. Thử contract định danh do server sở hữu:

- Selector opt-in nhận `nodeIds` duy nhất trong candidate whitelist của văn bản,
  giữ nguyên toàn Evidence. Không yêu cầu model chép quote; source text/provenance
  lấy từ node đã resolve, không phải model. Budget và hai attempts giữ nguyên.
- Verifier opt-in dùng `sourceIndices` nằm trong citedSources của CHÍNH claim;
  server cấp index và giữ full excerpt. Output thêm claimRequirement,
  sourceRequirement, ruleMatches, application; supported cần nguồn hợp lệ và
  ruleMatches. Cùng chủ đề không có nghĩa điều chỉnh cùng thuộc tính. Chỉ số đúng
  không tự chứng minh suy luận đúng; controls falsePASS/false-abstention bắt buộc.
- Cho phép parser tính toán opt-in đọc một phương trình có nhãn Phép tính giữa
  câu, vẫn kiểm AST hữu hạn, exact arithmetic, đầu vào từ nguồn và rounding.
  Không bỏ calculation gate vì lỗi format. Mặc định strict cũ giữ nguyên.

Đây không phải fallback khi schema lỗi, không auto-convert output contract cũ.
V3 receipts giữ nguyên; tạo v4 trước live. Không đổi gold/scorer/model/corpus,
không thêm RAG branch hoặc bật thí nghiệm ngoài T109. Không promote trước full
source-reviewed controls và đồng bộ generator/verifier cho baseline.
