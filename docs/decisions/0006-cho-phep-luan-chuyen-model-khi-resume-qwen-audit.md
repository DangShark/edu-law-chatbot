# ADR-0006: Cho phép luân chuyển model khi resume Qwen audit

## Trạng thái

Đã chấp thuận.

## Ngày

2026-08-21

## Bối cảnh

Qwen audit của T12 ghi kết quả sau từng node để có thể tiếp tục khi gặp lỗi mạng
hoặc hết quota. Lần chạy bằng `qwen3.7-max` đã xử lý 307/1.513 node rồi dừng do
quota. Khi chuyển cấu hình sang `qwen3.7-plus`, workflow cũ từ chối resume vì báo
cáo chỉ cho phép một model duy nhất.

Chạy lại 307 node sẽ làm tăng chi phí mà không tăng độ phủ. Ngược lại, sửa toàn bộ
metadata cũ thành model mới sẽ làm sai provenance. Đây là lớp phát hiện ca đáng ngờ,
không phải nguồn sự thật hay phép đo so sánh model; mọi finding và mẫu bắt buộc vẫn
phải được người thực hiện đối chiếu với PDF canonical.

## Quyết định

1. Một audit report được phép dùng nhiều model khi resume, miễn candidate hash,
   manifest hash và prompt version không đổi.
2. Mỗi node report và mỗi model-output failure mới phải lưu model ID thực sự đã xử
   lý node đó. Không ghi đè metadata của kết quả đã có.
3. Trường `models` của batch lưu danh sách model theo thứ tự xuất hiện. Trường
   `model` cũ được giữ tương thích ngược và luôn bằng phần tử đầu tiên của `models`.
4. Model rotation chỉ tiếp tục trên target chưa xử lý theo thứ tự manifest; không
   gọi lại hoặc hợp nhất kết quả cho target đã hoàn tất.
5. Rotation không thay human-review gate: không finding không có nghĩa node đúng,
   finding vẫn là `UNREVIEWED`, và chỉ người duyệt mới quyết định publish.
6. Không cho resume nếu candidate, manifest, prompt hoặc danh sách node bắt buộc
   review thay đổi. Trường hợp đó phải tạo audit run mới.

## Các phương án đã cân nhắc

### Chạy lại toàn bộ bằng model mới

- Ưu điểm: một model duy nhất trong report.
- Nhược điểm: lãng phí 307 lượt đã hoàn tất và không cần thiết cho mục tiêu sàng lọc.
- Không chọn: provenance từng node và human-review gate đã đủ để giải thích kết quả.

### Sửa metadata 307 node cũ thành model mới

- Ưu điểm: tiếp tục được mà không đổi schema.
- Nhược điểm: làm sai bằng chứng tái lập và không còn biết model nào sinh finding.
- Không chọn: vi phạm yêu cầu lưu provenance của ADR-0004.

### Tạo hai report độc lập

- Ưu điểm: mỗi report chỉ có một model.
- Nhược điểm: phải bổ sung bước hợp nhất coverage, finding và human review; dễ bỏ sót
  target hoặc tạo review trùng.
- Không chọn: một report có per-node provenance đơn giản và an toàn hơn cho T12.

## Hệ quả

- Report/quality report có thêm `models`; consumer cũ vẫn đọc được trường `model`.
- Kết quả T12 có thể giải thích rõ 307 node đầu dùng `qwen3.7-max`, các node tiếp theo
  dùng `qwen3.7-plus`.
- Model rotation không được diễn giải như một thí nghiệm so sánh model vì target của
  hai model khác nhau. Thí nghiệm model chính thức vẫn tuân theo benchmark và fixed
  evidence context ở giai đoạn 5–6.
- ADR này bổ sung ADR-0004; không thay đổi vai trò LLM, ontology hoặc thứ tự dựng
  entity–relation Graph.
