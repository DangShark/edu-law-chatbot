# ADR-0026: Phân tích phạm vi quy chế và dự phòng hai retriever

## Trạng thái

Được chọn ngày 16/09/2026 cho adaptive workflow local. Quyết định này làm rõ
chính sách Clarification/Routing của ADR-0002 và không thay đổi ba route công khai,
corpus đã khóa, Graph runtime mặc định hoặc phạm vi QLoRA.

## Bối cảnh

Câu hỏi “tôi học năm 2011 thì điểm nào được học cải thiện?” từng bị yêu cầu cung
cấp chương trình và quy định của trường, mặc dù corpus đã cố định và mốc lịch sử
đủ để giới hạn nguồn năm 2010. Ngược lại, câu hỏi về quy chế không nêu thời gian
có thể bị ép làm rõ khóa tuyển sinh thay vì trình bày điều kiện theo cả ba quy chế.
Router cũng chỉ biểu diễn một route, chưa nói rõ cách xử lý khi độ tin cậy thấp và
cả hai retriever có thể cung cấp tín hiệu bổ sung.

## Quyết định

1. Chạy bộ phân tích phạm vi xác định trước và để context người dùng cung cấp thắng
   dự đoán của LLM. Năm học lịch sử 2010–2013 giới hạn nguồn về quy chế 2010 nhưng
   không được đổi thành `admissionYear`. Khóa/năm tuyển sinh rõ ràng mới chọn văn
   bản theo phạm vi áp dụng đã khóa.
2. Câu hỏi tra cứu quy chế không nêu thời gian hoặc văn bản sẽ lấy nguồn từ cả ba
   logical document và trả lời có điều kiện. Clarification chỉ hỏi sự kiện cá nhân
   thật sự cần thiết mà ngay cả câu trả lời có điều kiện cũng không xử lý được;
   không hỏi người dùng cung cấp “quy định của trường” đã có trong corpus.
3. Giữ ba route `STANDARD_RAG`, `HIERARCHICAL_RAG`, `GENERAL_LLM`. Standard dành
   cho một văn bản/ngữ cảnh trực tiếp; Hierarchical dành cho nhiều văn bản, nhiều
   điều, so sánh, ngoại lệ hoặc traversal cấu trúc.
4. Thêm `retrievalStrategy` nội bộ/trace gồm `STANDARD_ONLY`,
   `HIERARCHICAL_ONLY`, `BOTH`, `NOT_APPLICABLE`. Câu in-scope có output router
   không hợp lệ, mâu thuẫn hoặc confidence dưới ngưỡng dùng route công khai
   `HIERARCHICAL_RAG` với strategy `BOTH`. Hai danh sách evidence được hợp nhất
   xác định bằng RRF, khử trùng node và cắt về một ngân sách `topK`; generator và
   verifier chỉ chạy một lần trên evidence cuối.
5. Mọi retrieval được lọc theo tập document đã phân tích. Thiếu evidence thì
   abstain; không dùng `GENERAL_LLM` làm fallback cho câu in-scope.
6. Cập nhật 16/09 về latency: câu tra cứu quy chế rõ ràng, không phụ thuộc
   chương trình được Clarification policy xác định trực tiếp là không cần hỏi.
   Với scope nhiều văn bản đã rõ, Routing policy chọn Hierarchical trực tiếp;
   câu chưa rõ vẫn giữ router và nhánh `BOTH` khi confidence thấp. Evidence
   dạng nguyên Điều chỉ được thu hẹp xuống Khoản khi một cụm hỏi khớp duy nhất
   trong từng văn bản cần truy, Khoản đầy đủ có provenance trang và không có
   điểm con; nếu không, giữ nguyên evidence Điều. Generator/verifier vẫn kiểm
   cả ba nguồn và không bỏ bước kiểm citation.

## Hệ quả

- Không có route runtime thứ tư và không chạy hai câu trả lời để bỏ phiếu.
- Trace/API/web có thể quan sát strategy mà không lộ prompt hoặc chain-of-thought.
- Báo cáo route development 18/18 ngày 14/09/2026 là kết quả lịch sử theo policy
  cũ. Các nhãn liên quan câu không nêu thời gian/Clarification phải được người biên
  soạn rà lại ở T58A trước khi báo cáo lại; không tự sửa development hoặc gold.
- Graph v4.2 vẫn là runtime mặc định; quyết định này không phê duyệt Graph v5.
