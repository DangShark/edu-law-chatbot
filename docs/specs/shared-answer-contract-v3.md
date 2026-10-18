# Shared answer contract v3 — T117B2c

Ngày 13/10/2026; triển khai theo ADR-0083 và yêu cầu sửa của người dùng.
Public HTTP response union không đổi; các experimental semantic reviewers vẫn OFF.

## Coverage do server quản lý

Ở runtime chuẩn, LLM chỉ khai báo `status` và `missingInformation` của từng
document. Server dùng `derive_document_coverage` để tính `claimIndices` từ
citation đã kiểm ownership với node/document canonical. Không yêu cầu model
đếm và liên kết lại chỉ số claim.

Khai báo ANSWERED nhưng không có claim dẫn document tương ứng vẫn bị từ chối.
Thiếu/thừa document, citation sai, trạng thái không khớp và thiếu căn cứ không
được bỏ qua. Coverage không chứng minh semantic support. Constructor standalone
có thể giữ legacy mode để replay; runtime web chuẩn bật policy mới.

## Giải phóng clarification phải có căn cứ

Sau retrieval, nếu pending còn thiếu dữ kiện thì `required=false` đơn lẻ không
đủ để bỏ bước làm rõ. `release` phải có:

- `kind`: DECISIVE_FACT, IRRELEVANT_PENDING hoặc CONDITIONAL_CASES.
- `reason`: vì sao dữ kiện đã quyết định ý hỏi, pending không ảnh hưởng, hoặc chỉ
  có thể trả lời theo các khả năng.
- `evidenceRefs`: 1–3 anchor có evidence ID, node ID và quote nguyên văn trong
  context. Node con phải khớp cả excerpt canonical, document và phạm vi trang;
  không được mượn quote của node anh em trong cùng family.
- `inputQuote`: DECISIVE_FACT bắt buộc dẫn dữ kiện nguyên văn từ câu hỏi;
  không lấy quy định/model output làm dữ kiện người dùng.

CONDITIONAL_CASES phải đi với `answerableConditionally=true`; các loại khác
phải là false. `required=true` không đồng thời có release. Các slot đã được
cung cấp và yêu cầu liệt kê rõ ràng mà chưa cần kết luận cá nhân không bị ép
giữ pending. Tín hiệu regex không có quyền xóa một pending chưa giải quyết.

Các kiểm tra này nằm trong hai attempts sửa cấu trúc hiện có, không thêm vòng
LLM mới. Literal/provenance đúng không chứng minh suy luận pháp lý đúng.

## Truyền điều kiện qua sinh và kiểm chứng

Conditional readiness được lưu trong private clarification receipt và truyền
qua cả generation đầu, repair generation và verifier. Schema chỉ cho section
CONDITIONAL hoặc INSUFFICIENT_EVIDENCE; parser/verifier chặn section ANSWERED
và flat legacy draft vượt guard. Prompt yêu cầu nêu điều kiện, không tự chốt
dữ kiện chưa biết. Policy hiện áp dụng toàn câu nên bảo thủ với câu nhiều vế
độc lập; không tự nới guard để tối ưu điểm.

Không hardcode GPA, năm, điều luật, câu hỏi hoặc case ID vào logic. Tra cứu
quy định không nêu năm vẫn theo cả corpus; dữ kiện đủ bác bỏ riêng một điều
kiện không bị yêu cầu thêm hồ sơ không liên quan. R1 vẫn OFF.

## Parity và verification

Runtime và cả bốn common workflows dùng cùng policy; comparison profile đổi
thành `native-common-workflow-v3`. Giữ router Hybrid/Hierarchy, model, decoding,
budgets, retrieval và gold; các protocol/receipts v5 cũ không sửa hoặc chạy lại.

Verification: independent RED → GREEN, ownership negatives, initial/repair
conditional propagation, known-slot/direct-lookup controls, parity, mutation,
root pytest, Ruff và mypy. PASS kỹ thuật không đóng T109/T116 quality.

Người dùng duyệt kiểm live riêng bốn câu: hai reproduction và hai đối chứng,
tối đa 128 Qwen calls, 32/câu, temperature 0, thinking OFF, không judge.
[Câu hỏi và tiêu chí khóa trước live](../evaluation/shared-answer-contract-v3-controls.json).
Runner mới giữ reservation/counter/raw errors, không whole-case retry hoặc tự
mở development200. Rà chất lượng từ nguồn được ghi riêng với technical gate.
