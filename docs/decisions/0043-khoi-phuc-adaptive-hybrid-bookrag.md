# ADR-0043 — Khôi phục LLM-routed Hybrid + Hierarchy/BookRAG

Ngày: 02/10/2026. ACCEPTED theo yêu cầu người thực hiện; T78 triển khai.
Supersede riêng policy một retriever của ADR-0042, giữ bundle/ontology/embedding.

Adaptive có hai grounded retriever: Hybrid (AITeamVN dense + BM25 + RRF) và
Hierarchy (BookRAG). LLM router JSON non-thinking, temperature=0 chọn theo nhu
cầu xử lý, không theo riêng số document/độ dài câu. List/lookup/so sánh trực tiếp
có thể dùng Hybrid xuyên văn bản. Tình huống kết hợp điều kiện/ngoại lệ/nhiều
bước chọn Hierarchy. Output Hybrid hợp lệ không bị đổi nhãn. Scope analysis vẫn
giới hạn document/cohort cho cả hai; ngoài phạm vi từ chối cố định.

JSON invalid/low confidence fallback Hierarchy có trace. Hybrid thiếu document
coverage hoặc không có evidence được nâng một lần sang Hierarchy, không chạy
BOTH thường trực. Lỗi provider/format/semantic không tự động chứng minh lỗi
retrieval. Generator/verifier/repair dùng chung, tối đa hai answer repair.

Hybrid core thuộc rag_engine; eval historical adapter tái dùng cùng core, không
import ngược eval trong runtime. Index v1.3 hash-bound được reuse nếu valid;
BookRAG và Hybrid dùng chung pinned AITeamVN encoder và lock truy cập. Không
thay tree/graph/mapping hoặc nguồn PDF. Reranker chưa bật, cần development
ablation riêng; không tune bằng benchmark/gold.

Hybrid chọn context cân bằng document có byte budget cấu hình và audit candidate/
selected; BookRAG giữ selection riêng. Verifier dùng primary evidence text thật
đã gửi khi citation trỏ chính node aggregate; citation tới descendant dùng đúng
excerpt node tương ứng, không lấy sibling làm căn cứ. Source API có thể hiển thị
Điều aggregate nhưng không mở rộng visible evidence cho BookRAG.

Triển khai và verification cập nhật tại tasks/todo.md và docs/status/current.md;
ADR là quyết định thiết kế, không tự chứng minh implementation hoàn tất.
