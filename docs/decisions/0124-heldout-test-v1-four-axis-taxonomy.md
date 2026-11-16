# ADR-0124: Bộ held-out test-v1 theo taxonomy bốn trục; capability-v1 thành bộ dev

Trạng thái: ACCEPTED (user + mentor, 15/11/2026). Thay phần "bộ đánh giá cuối" của
[ADR-0121](0121-capability-benchmark-and-final-baselines.md): capability-v1 không còn là bộ held-out. Năm hệ thống so
sánh và bộ chấm judge ADR-0119 giữ nguyên.

## Bối cảnh

- Kết quả capability-v1 (Adaptive 0,720; trên 100 câu Adaptive = ép Hybrid = 0,700) được dùng để phân tích và sửa hệ thống
  từ 15/11 (F34), nên bộ này không còn held-out.
- Một nhãn năng lực gộp độ khó truy xuất với độ khó lập luận: 12/15 câu T3 có phép tính (0,194 so với 0,667 khi không
  tính); 5/15 câu T3 có TARGET ở Điều khác, trái định nghĩa cha–con. Không tách được lỗi truy xuất và lỗi đọc.
- 47/96 câu sai đã có đủ gold trong ngữ cảnh; 49 câu thiếu gold, 27 trong đó là liệt kê/đếm toàn cục (T7/T8).

## Quyết định

1. capability-v1 (sha256 `2202fbec…`) là **bộ dev**; được dùng để phân tích và tinh chỉnh.
2. Số cuối của khóa luận lấy từ bộ held-out mới **test-v1** (~200 câu), soạn theo
   `D:/KLTN/benchmark-test-v1/AUTHORING_GUIDE.md`, khóa (sha256 + commitment) trước khi chạy; mỗi hệ thống chạy một lần.
3. Taxonomy bốn trục: A topology (A0–A6), B độ tiếp cận TARGET (LEXICAL/PARAPHRASE/HIDDEN/NA), C phép lập luận
   (READ/APPLY/OVERRIDE/COMPUTE/COMPARE/ABSTAIN), D quy chế áp dụng (NAMED/COHORT/COUNTERFACTUAL). Mỗi câu một topology;
   không có `expectedRoute` làm gold.
4. **Bỏ loại phủ toàn cục** (liệt kê/đếm mọi trường hợp, mục lục Chương).
5. NEW_SOURCE ≥ 50%; VARIANT (cùng node quyết định với dev) được phép nếu đổi cả tình huống, số liệu và cách hỏi; cấm chép.
6. Báo cáo theo ô, theo NEW_SOURCE/VARIANT, và theo giai đoạn: allFound gold trong ngữ cảnh cuối, Overall trên câu đủ
   gold, end-to-end; mỗi câu sai gắn RETRIEVAL_MISS, CALC_ERROR hoặc READER_MISS.

## Hệ quả

- Bộ chấm `edu_law_eval.capability` phải mở rộng cho schema test-v1 (`test-NNN`, `axes`, `evidence.scoring` tường minh
  thay luật ngầm F08/F10) kèm test, trước khi chạy test-v1.
- Mỗi ô 16–26 câu: khoảng tin cậy theo ô rộng; kết luận chính dựa trên so sánh gộp và so sánh cặp cùng câu.
