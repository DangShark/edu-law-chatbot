# ADR-0002: Giữ kiến trúc Adaptive Tree–Graph RAG trong đề tài đã đổi tên

## Trạng thái

Đã chấp thuận.

Phần kích thước QLoRA được thay thế bởi ADR-0020 ngày 06/09/2026: chỉ còn 2B/4B.
Nội dung quyết định gốc bên dưới được giữ làm lịch sử.

## Ngày

2026-08-17

## Bối cảnh

Người thực hiện đổi tên đề tài thành “Phát triển hệ thống truy vấn quy chế đào
tạo đại học dựa trên phương pháp RAG thích ứng”. Việc đổi tên chỉ thu hẹp cách
diễn đạt mục tiêu và corpus; không thay đổi phương pháp Adaptive Tree–Graph RAG
đã thống nhất. Từ “truy vấn” bao gồm cả retrieval đúng tài liệu/bằng chứng và
question answering dựa trên bằng chứng đó.

## Quyết định

Giữ nguyên các thành phần nghiên cứu:

1. Corpus đúng ba quy chế, có cây cấu trúc và provenance canonical.
2. Standard RAG dùng dense + lexical retrieval, fusion và rerank.
3. Hierarchical RAG dùng entity graph giới hạn, entity–tree mapping và tree
   expansion có giới hạn.
4. Clarification và Routing chọn `STANDARD_RAG`, `HIERARCHICAL_RAG` hoặc
   `GENERAL_LLM` trong workflow có giới hạn.
5. Grounded answer và citation verifier cho hai nhánh RAG; câu trong phạm vi thiếu
   bằng chứng phải abstain.
6. `GENERAL_LLM` trả lời câu rõ ràng ngoài miền, không retrieval/citation ĐHQGHN
   và có nhãn tổng quát.
7. QLoRA Qwen 3.5 Base 2B, 4B, 9B là nhánh thực nghiệm offline, so sánh Base/SFT
   trên fixed evidence context.
8. API và web tối giản phục vụ demo.

## Các phương án đã cân nhắc

### Loại Tree–Graph, General LLM và SFT khi đổi tên đề tài

- Ưu điểm: giảm khối lượng triển khai.
- Nhược điểm: thay đổi phương pháp nghiên cứu đã thống nhất và làm mất các thí
  nghiệm retrieval/model dự kiến.
- Không chọn: đổi tên đề tài không đồng nghĩa đổi thiết kế phương pháp.

### Chỉ làm hệ tìm kiếm, không sinh câu trả lời

- Ưu điểm: đơn giản và dễ đo retrieval.
- Nhược điểm: không đáp ứng cách hiểu “truy vấn” đã xác nhận và thiếu trải nghiệm
  hỏi–đáp end-to-end.
- Không chọn: hệ thống phải vừa retrieval vừa trả lời.

### Chỉ dùng một RAG cố định

- Ưu điểm: triển khai nhanh nhất.
- Nhược điểm: không còn biến nghiên cứu “thích ứng” trong tên đề tài.
- Không chọn: Standard RAG được giữ để làm đối chứng; hệ đề xuất là workflow thích
  ứng có Hierarchical Tree–Graph RAG.

## Hệ quả

- Đặc tả/task phải bao phủ data, Tree–Graph, workflow, General LLM, SFT, đánh giá
  và demo nhưng vẫn giữ cut line rõ cho dự án cá nhân.
- Thí nghiệm retrieval và thí nghiệm model phải tách nhau để quy nguyên nhân.
- Benchmark phải có route/evidence/citation label và không được dùng để tune.
- QLoRA checkpoint không được commit hoặc trở thành dependency demo.
- Kết quả Hierarchical RAG hoặc SFT không tốt hơn đối chứng vẫn phải báo trung thực.
