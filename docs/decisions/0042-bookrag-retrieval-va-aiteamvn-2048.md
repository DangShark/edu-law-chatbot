# ADR-0042 — BookRAG-style là retrieval chính, AITeamVN 2.048

Ngày: 01/10/2026. Trạng thái: ACCEPTED theo xác nhận của người thực hiện.
Thay policy grounded runtime của ADR-0039/0040; giữ contract embedding ADR-0041.

## Quyết định

Nhập bộ `candidate-leaf-explicit-exception-v3` của BookRAG full corpus, không
tái sinh graph/tree/mapping. Runtime sử dụng một BookRAG retriever cho mọi câu
grounded, route `HIERARCHICAL_RAG`. Hybrid/v4.2/BOTH rời runtime và được chuyển
sang evaluation offline để tái lập baseline. Không có fallback ngầm.

Planner question-only dùng DeepSeek-V4-Flash FPT; generator/verifier vẫn dùng
DeepSeek chính thức đã cấu hình. Một plan/request; repair câu trả lời tái dùng
context retrieval. Giữ Clarification, applicability scope, GENERAL_LLM và QLoRA.

Embedding AITeamVN revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,
1.024 chiều, normalized, không prefix, max length 2.048. Vector family/entity
được xây lại theo contract này; graph không thay đổi. Serving bundle không có
plan/query/vector của benchmark. Model được pin bằng revision và hash file;
runtime không cần đọc `D:/BookRAG` hoặc tải model qua mạng.

## Schema và nguồn

Schema import riêng giữ DOCUMENT, PROVISION, LEGAL_CONCEPT, APPLICABILITY_SCOPE
và REGULATES, DEFINED_IN, REFERS_TO, APPLIES_TO, SUPERSEDES, EXCEPTION_TO.
Không đổi scope thành COHORT_PERIOD. MAPPED_TO là ownership/mapping, không dùng
làm cạnh semantic PPR. JSON tree/crosswalk nguyên bản được giữ; không dùng pickle.
Schema graph cũ chỉ còn phục vụ baseline/extraction lịch sử, không diễn giải
index nhập theo ontology cũ. EXCEPTION_TO được chấp nhận trong profile import này.

Citation projection được đối chiếu 1.513/1.513 node với published Clean Tree,
kể cả toàn bộ provenance. Bản text 3626 chỉ hỗ trợ trích xuất; citation trở về
scan canonical. Evidence chỉ khai báo coveredNodeIds của text thật đã gửi;
SourceResolver không tự gom toàn Điều cho runtime mới.

Giữ review_status nguyên bản của graph. User authorization dùng release ghi
riêng trong manifest, không đồng nghĩa với semantic review từng cạnh. Hash,
endpoint-type và source-quote checks cũng không thay thế duyệt nội dung pháp lý.

## Retrieval và context

Planner → dense entity/family → graph scope/PPR → Skyline → multi-query RRF →
coverage-aware tree-family selection. Workflow document/cohort scope có quyền
ưu tiên hơn document do subquery LLM suy đoán. Khi scope hẹp, lọc cả seed,
endpoint và evidence cạnh trước PPR. Cross-document question giữ nhiều quy chế.
Giữ mọi seed như thuật toán đã đo; cap 256 giới hạn mở rộng hàng xóm, không
cắt seed khi seed ban đầu đã vượt cap. Context giới hạn 36.000 byte UTF-8.
Không chọn lại 4/12 evidence và không heading expansion ngầm sau retrieval.

## Kiểm chứng và giới hạn

Matched 69 development cases: BookRAG + AITeamVN 2.048 đạt 57 complete,
quote recall 89,6768%; 512 đạt 57 và 89,5963%. Port giữ final visible context
69/69, candidate order 68/69. Workflow-scope diagnostic đạt 59 complete,
91,2871%. Đây là development candidates tái dùng, không phải human-reviewed
gold hoặc chứng cứ held-out. M9 vẫn là nghiên cứu bổ sung chờ duyệt nhãn.

Verification và vận hành ở [báo cáo tích hợp](../operations/bookrag-integration-20261001.md).
