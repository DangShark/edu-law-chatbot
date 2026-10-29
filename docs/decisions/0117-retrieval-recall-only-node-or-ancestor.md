# ADR-0117: Chấm retrieval chỉ bằng recall, khớp theo ID node hoặc node cha có text đầy đủ (T164)

Trạng thái: ACCEPTED (user 27/10/2026). Thay phần metric retrieval của Spec mục 8.6 (Recall@5 theo requirement group,
Context Precision@5) và mục "Vấn đề 2: chấp nhận F1 retrieval thấp" của T164. Không đổi cổng ADR-0115/ADR-0116 (D1) và
không viết lại receipt cũ. Task: T164 trong `tasks/todo.md`.

## Bối cảnh

- Precision/F1 retrieval (gold-reference F1 T151, P/R/F1 theo ngân sách T163F/T164) phụ thuộc đơn vị đếm: hai nhánh trả
  Khoản là chính, Hierarchical thêm ~8,5 unit cấp Điều mỗi câu (58% chỉ là tên Điều), còn 43% node gold là cấp Điểm.
  Gold là tập tối thiểu nên mọi đoạn ngoài gold bị tính là sai; muốn F1 chuẩn phải chuẩn hóa đơn vị và gắn nhãn liên
  quan, tốn công và không phục vụ câu hỏi chính của đề tài (LLM đã được đưa đủ căn cứ chưa).
- Chấm 0 LLM trên context đã lưu (Q4 dev, 27/10): so ID y hệt phạt oan gold cấp Điểm khi context chứa cả Khoản — Hybrid
  trên câu gold Hybrid trả lời đúng 59/59 nhưng recall theo ID y hệt chỉ 0,405; theo "ID hoặc cha có text đầy đủ" 1,000.

## Quyết định

1. **Chỉ chấm recall.** Không báo precision và F1 retrieval trong kết quả khóa luận; số cũ (T151 F1 42,13%, F1 @36/18/12
   KB) là hồ sơ lịch sử.
2. **Quy tắc khớp:** node gold `X` được tính là tìm thấy nếu context cuối có unit mang đúng ID `X`, hoặc unit là tổ tiên
   của `X` trong Tree (Khoản chứa Điểm, Điều chứa Khoản) **mà text gửi cho LLM chứa đầy đủ `X`**. Trong code đây là
   `coveredNodeIds` của từng unit (Điều bị thu gọn còn tên + câu dẫn chỉ phủ chính nó). Không tính: chỉ có node con
   (gold Khoản mà chỉ lấy được một Điểm), hoặc chỉ có ID trong metadata mà text đã bị cắt.
3. **Chỉ số:** **Macro Recall@k** — recall node gold của từng câu (số node tìm thấy / số node gold của câu), lấy trung bình
   theo câu — và allFound (tỷ lệ câu tìm thấy đủ mọi node gold), báo theo ALL, route gold, R1–R5, dev/held-out. Áp như
   nhau cho mọi nhánh và mọi baseline. Micro (gộp node toàn tập) không còn là chỉ số báo cáo, chỉ dùng khi chẩn đoán.
   Lý do (user 27/10): mỗi câu hỏi là một lượt dùng chatbot nên có trọng số ngang nhau; cùng đơn vị với allFound. Đo trên
   context Q4 dev, macro và micro cùng chiều thắng/thua giữa hai nhánh (`tasks/todo.md` T164, mục chẩn đoán 27/10).

4. **Điểm cắt báo cáo (user chốt 27/10):** top-5, top-10, 6 KB, 12 KB và context cuối 36 KB (cắt theo thứ tự unit
   trong context cuối; KB tính trên byte text gửi cho LLM).

## Hệ quả

- Cổng 0,95 / 0,90 của ADR-0116 D1 vốn đã chấm theo quy tắc khớp này (`t163_native_offline.score`) nhưng gộp node
  (micro); cổng và các receipt đã đo giữ nguyên làm hồ sơ, không tính lại. Kết quả mới báo Macro Recall@k.
- Scorer T50A/T151 (Recall@5 theo requirement group, Context Precision@5, gold-reference F1) không dùng cho kết quả mới.
- Quyết định chỉ về retrieval; chấm câu trả lời (strict, citation/reasoning/conclusion) không đổi.
