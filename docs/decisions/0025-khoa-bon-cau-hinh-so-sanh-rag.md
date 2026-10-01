# ADR-0025: Khóa B1/B2/B3/Ours cho so sánh retrieval và câu trả lời

## Trạng thái

Người thực hiện chọn ngày 15/09/2026 cho thiết kế thí nghiệm và bản thảo khóa
luận. ADR này thay thế cặp S1/S2 làm bảng A chính trong ADR-0021; các quyết định
về phạm vi metric, QLoRA, benchmark gate và review dữ liệu vẫn giữ nguyên.

## Bối cảnh

Protocol trước dùng Standard-only, Hierarchical-only và adaptive routed để
phân tích workflow. Bộ đó chưa tách được vai trò của tín hiệu dense, lexical và
Entity Graph trong một bảng so sánh có thứ tự. Bản thảo Chương 1 và Chương 5 đã
gọi bốn phương pháp B1/B2/B3/Ours, nên contract thí nghiệm cần nói rõ từng cấu
hình trước khi triển khai B2/B3 hoặc chạy benchmark.

## Quyết định

| ID | Cấu hình đánh giá trên grounded subset | Thành phần thay đổi |
|---|---|---|
| B1 | Standard Dense RAG | Dense retrieval trên đơn vị nội dung cấp Điều; không lexical, Tree, Graph hay router |
| B2 | Hybrid RAG | Dense + lexical retrieval và fusion đã khóa; không Tree, Graph hay router |
| B3 | Knowledge-Graph RAG | Truy xuất seed và mở rộng bằng quan hệ Entity Graph có provenance về Điều; không Legal Tree hay router |
| Ours | Adaptive Legal Tree–Graph RAG | LLM Router chọn `STANDARD_RAG` hoặc `HIERARCHICAL_RAG` cho câu grounded; nhánh hierarchical dùng Legal Tree–Graph |

Bốn ID là **cấu hình thí nghiệm**, không phải route runtime. `GENERAL_LLM` và
Clarification thuộc workflow Ours nhưng không được đưa câu general/thiếu slot
vào bảng answer/retrieval grounded. Chúng được đánh giá bằng component report có
mẫu số riêng. Nhánh `STANDARD_RAG` hiện có thể dùng retrieval lai, nên B1 không
được gọi là bản sao của route đó.

Giữ cùng 130 expected-grounded question IDs đã khóa, ba logical documents,
source normalization, nội dung gốc cấp Điều, generator/revision, prompt nền,
decoding, final evidence budget, citation contract, judge/rubric và output stage.
Đo Recall@5, MRR@5 và ba Answer Accuracy/Strict Answer Success theo framework;
báo paired deltas, lỗi theo nhóm và chi phí/latency phụ. Tương quan B2−B1,
B3−B2 hoặc Ours−B3 là chênh lệch **toàn pipeline**; không tự quy nó cho một
thành phần vì B3 và Ours thay nhiều bước. Muốn kết luận riêng Tree/Graph/router
phải dùng ablation đã đăng ký trước test.

## Điều kiện trước final run

- B2/B3 phải có config, algorithm và trace xác định; đặc biệt seed retriever,
  graph relation set, hop/degree limit, dedup, rerank và evidence selection của
  B3 phải được khóa bằng T59 trước benchmark. Không chỉnh từ kết quả test.
- Cần cùng provenance của evidence và cùng chính sách verifier khi so output ở
  cùng stage. Báo `PRE_VERIFIER` và `POST_VERIFIER` riêng.
- Gold QA/review, T57, T58/T58A, T59, scorer và calibration vẫn là dependency;
  việc chọn bốn tên không xác nhận các run đã được thực hiện hoặc duyệt R2.
- Thí nghiệm B Qwen 2B/4B × Base/SFT trên fixed evidence vẫn độc lập với A.

## Hệ quả

Specification, framework, task T52/T54 và bảng trong khóa luận dùng B1/B2/B3/Ours
cho bảng A chính. Các tên S1/S2/S3 trong tài liệu cũ chỉ còn ý nghĩa lịch sử
hoặc phân tích phụ, không được trộn vào bảng kết quả chính.
