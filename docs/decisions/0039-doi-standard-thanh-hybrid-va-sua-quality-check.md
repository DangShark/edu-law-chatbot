# ADR-0039: Đổi nhánh Standard thành Hybrid và sửa sai lệch quality-check

Ngày: 25/09/2026. Trạng thái: **Đã chấp nhận và triển khai**.

## Bối cảnh

Nhánh query-time từng mang tên `STANDARD_RAG`, nhưng implementation hiện hành
không phải dense RAG cổ điển: nó kết hợp Dense và BM25 bằng weighted reciprocal
rank fusion. Tên cũ vì vậy gây nhầm khi mô tả Adaptive RAG và khi so sánh với
Hybrid baseline.

Quality-check development còn phát hiện ba sai lệch độc lập: focus có thể nâng
clause khớp chữ ở Article hạng thấp rồi làm mất context đúng; deterministic judge
từ chối node con dù retriever đã khai báo node đó trong `coveredNodeIds`; và lỗi
JSON/schema của generator làm mất trace route/evidence, không có retry giới hạn.
Recall@5 cũng không mô tả đầy đủ context lớn hơn năm unit thực sự gửi LLM.

## Quyết định

1. Route công bố là `HYBRID_RAG`; strategy tương ứng là `HYBRID_ONLY`. Runtime,
   API và web chỉ serialize tên mới. Parser tiếp tục nhận `STANDARD_RAG` và
   `STANDARD_ONLY` từ model output/dataset lịch sử rồi chuẩn hóa sang tên mới.
   Không sửa byte hoặc hash của benchmark, manifest và report đã sinh.
2. Evidence focus chỉ xét unit có điểm cao nhất trong từng văn bản bắt buộc.
   Clause focus thay parent tương ứng nhưng không xóa evidence khác trong answer
   context, nên không được dùng phrase match để đảo thứ hạng retrieval.
3. Node con trong `coveredNodeIds` được coi là hiện diện về provenance trong
   aggregate evidence. Đây chỉ là kiểm tra citation có trong context; entailment,
   applicability và kết luận vẫn do judge chấm riêng.
4. Generator retry tối đa một lần cho output JSON/schema rỗng, cụt hoặc không hợp
   lệ; không retry lỗi request/timeout/rate-limit ở tầng này. Nếu vẫn lỗi, response
   giữ route và evidence trace đã hoàn thành.
5. Giữ nguyên Recall@5/MRR@5/Context Precision@5 để so sánh top-five và bổ sung
   `finalContextRecall` cho toàn bộ context thật sự đưa vào generator. Không dùng
   metric mới để thay hoặc làm tăng Recall@5.

## Tương thích và hệ quả

Tên `Standard` vẫn tồn tại ở config/index lịch sử và trong baseline Standard
Dense độc lập. Nó không còn là tên route công bố của Adaptive workflow. Alias
source-level chỉ phục vụ migration; code mới phải dùng `HYBRID_RAG` và
`HYBRID_ONLY`.

Các sửa đổi này không thay corpus, Clean Tree, Graph, mapping, embedding, gold
candidate, prompt pháp lý hoặc chính sách thinking. Cần chạy lại cùng development
sample để định lượng tác động; kết quả trước và sau phải ghi metric protocol và
không được diễn giải `finalContextRecall` như Recall@5.
