# ADR-0128: Bỏ T7/T8 khỏi mọi phép đo

Trạng thái: ACCEPTED (user 15/11/2026). Sửa phạm vi chấm của
[ADR-0121](0121-capability-benchmark-and-final-baselines.md) (capability-v1) và áp cho các lượt đo về sau.
[ADR-0124](0124-heldout-test-v1-four-axis-taxonomy.md) (test-v1) đã bỏ loại phủ toàn cục nên không đổi.

## Bối cảnh

- T7/T8 của capability-v1 là câu liệt kê/đếm toàn cục. Trên 100 câu dev (F37) cả ba hệ thống đều rất thấp ở hai loại
  này (T7 0,03–0,23; T8 0,13–0,40) và lỗi chủ yếu do thiếu căn cứ toàn cục, không phản ánh các sửa đang làm.
- Phân tích F36/F37 đã báo cáo riêng "bỏ T7/T8"; user quyết định bỏ hẳn.

## Quyết định

1. Từ 15/11/2026, mọi lượt chạy/chấm mới không chạy và không chấm câu T7/T8 (không tốn Qwen, judge). Số báo cáo chính là
   trên các câu còn lại; so sánh với lượt cũ lấy đúng các câu không phải T7/T8 của lượt đó.
2. Bộ khóa capability-v1 (sha256 `2202fbec…`), commitment và các kết quả/score đã lưu giữ nguyên; không sửa file khóa.
   Số cũ có T7/T8 chỉ còn là hồ sơ lịch sử.
3. Áp ngay cho F35.4 (chấm 81 câu không phải T7/T8 trong 96 câu đã chạy) và các lượt F38.
