# ADR-0007: Dùng LLM tạo toàn bộ candidate thực thể và quan hệ

## Trạng thái

Đã chấp thuận. ADR này thay thế phần “Ranh giới dùng LLM” của ADR-0003 đối với
T25–T26; giới hạn ontology, Tree và review gate của ADR-0003 vẫn giữ nguyên.

## Ngày

2026-08-23

## Bối cảnh

Thiết kế trước đây ưu tiên rule để trích xuất các thực thể/quan hệ có mẫu rõ và chỉ
dùng LLM cho ca khó. Người thực hiện khóa luận quyết định mọi candidate entity và
relation trong Entity–Relation Graph phải được sinh bởi LLM, nhằm có một phương pháp
trích xuất thống nhất và có thể mô tả rõ trong thực nghiệm.

LLM không phải nguồn sự thật. Output có thể sai schema, gán nhầm node hoặc suy diễn
quan hệ không có trong ba văn bản. Vì vậy “dùng LLM cho toàn bộ extraction” không đồng
nghĩa với tự động chấp nhận toàn bộ output.

## Quyết định

1. T25 dùng LLM để đề xuất toàn bộ candidate thuộc bốn loại `DOCUMENT`, `PROVISION`,
   `LEGAL_CONCEPT`, `COHORT_PERIOD`. Không có rule extractor song song tạo candidate.
2. T26 dùng LLM để đề xuất toàn bộ candidate thuộc năm relation `MAPPED_TO`,
   `DEFINED_IN`, `REFERS_TO`, `APPLIES_TO`, `SUPERSEDES`. Không có relation được tự
   chấp nhận chỉ vì khớp regex hoặc metadata.
3. Input LLM chỉ gồm clean Tree đã publish và context có giới hạn. Nội dung văn bản và
   output model đều là dữ liệu không tin cậy, không được điều khiển filesystem/network.
4. Mỗi candidate bắt buộc có model, prompt/config version, confidence và evidence
   nguyên văn ánh xạ tới node trong clean Tree. Candidate không grounded bị từ chối.
5. Mọi output ban đầu có trạng thái `UNREVIEWED`. Schema/allowlist/evidence validator
   chạy xác định; chỉ candidate được người duyệt `APPROVED` mới được đưa vào graph dùng
   cho retrieval.
6. Alias normalization, canonical ID, deduplication và serialization vẫn là xử lý xác
   định trên candidate LLM; chúng không được phép tự tạo thêm thực thể hoặc quan hệ.
7. Unit/integration test dùng fake provider. Live extraction chỉ chạy opt-in khi cấu
   hình API hợp lệ và sẽ bắt đầu ở T25, sau checkpoint T24.

## Các phương án đã cân nhắc

### Rule trước, LLM cho ca khó

- Ưu điểm: rẻ, xác định và dễ tái lập.
- Nhược điểm: hai cơ chế extraction làm khó mô tả đóng góp và có thể bỏ sót cách diễn
  đạt không khớp mẫu.
- Không chọn: không phù hợp quyết định phương pháp mới của người thực hiện.

### Chấp nhận trực tiếp output LLM

- Ưu điểm: ít bước và tạo graph nhanh.
- Nhược điểm: hallucination hoặc sai node sẽ đi thẳng vào retrieval và citation.
- Không chọn: trái yêu cầu evidence canonical và làm giảm độ tin cậy của khóa luận.

## Hệ quả

- Chi phí API và khối lượng review T25–T26 tăng; pipeline phải resumable và lưu
  provenance theo từng candidate.
- Không thể tuyên bố “độ chính xác cao nhất” chỉ vì dùng LLM; độ chính xác được bảo vệ
  bởi grounding, validation, review và benchmark.
- T24 chỉ định nghĩa graph contract/serialization. Hệ thống phải dừng trước T25 nếu
  chưa được phép gọi LLM hoặc cấu hình provider chưa hợp lệ.
