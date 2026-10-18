# ADR-0099: Gộp Điều ngắn và multi-query Hybrid (T141)

Trạng thái: ACCEPTED (user duyệt 17/10/2026), triển khai sau gate dev.
Bổ sung cho [ADR-0098](0098-adaptive-bottleneck-remediation.md).

## Bối cảnh

Phân tích 0 LLM trên dev (Adaptive T140): 12/125 câu Recall@5 < 1, Final-context recall
gần 1. Khoảng 8/12 câu trượt vì căn cứ chuẩn ở mức cả Điều hoặc cần nhiều Khoản cùng
Điều, trong khi Hybrid trả từng Khoản rời nên 5 đơn vị đầu không chứa đủ. Khoảng 3–4/12
câu là câu tình huống dài làm loãng thuộc tính được hỏi. Mô phỏng offline gộp Điều ngắn
cho R@5 +0,012 (ngưỡng 1,6 KB) đến +0,033 (2,5 KB), đổi lại top-5 dài hơn.

## Quyết định

1. **`ARTICLE_MERGE_V1`** (lớp chọn context dùng chung, cả Hybrid và Hierarchy): khi một
   đơn vị thuộc Điều có toàn văn không quá ngưỡng byte, thay bằng toàn văn Điều ở đúng
   vị trí đơn vị tốt nhất và bỏ các đơn vị anh em phía sau. Nguyên tắc giống chunker
   HybridRAG native (Điều ngắn giữ nguyên). Ngưỡng chọn trên dev với ràng buộc độ dài
   top-5 trung bình ≤ 1,1 lần HybridRAG native. Không áp dụng cho baseline native.
2. **`MULTI_QUERY_V1`** (thử nghiệm): nhánh Hybrid dùng planner hiện có tách 1–4 truy vấn
   con, xếp hạng family cho từng truy vấn rồi RRF có trọng số (câu gốc cao nhất). Chỉ
   nhận nếu gate offline trên dev không giảm R@5, MRR, FCR; nếu không thì giữ OFF.
3. Không quay lại rerank LLM (T98) hay cross-encoder (T99) vì đã có kết quả âm.

## Hệ quả

- Báo cáo thêm cột độ dài top-5 cho mọi phương pháp vì đơn vị gộp dài hơn.
- Đánh giá 300 câu tách dev/held-out; held-out chạy một lần sau khi khóa cấu hình.
- Mặc định runtime vẫn là T140/legacy cho tới khi user quyết định promote.
