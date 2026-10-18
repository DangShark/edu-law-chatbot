# T92 — Kiểm chất lượng toàn bộ gold-pilot-200 candidate

Ngày 06/10/2026; user yêu cầu kiểm xem đủ chất lượng làm gold chưa, cho phép
dùng ba Markdown hiện có và xác nhận PDF khi chưa chắc chắn.

Status: AUDIT_COMPLETE / NOT_READY_FOR_GOLD_AS_IS / HUMAN_REVIEW_PENDING.
Đã kiểm đủ 200 ID: 177 PASS / 23 REPAIR; riêng reference 195 PASS / 5 cần làm rõ.
15 trang PDF canonical đã kiểm trực quan; 200 schema/records/report rows và
416 protected inputs giữ hash PASS. [Báo cáo](../docs/operations/gold-pilot-200-source-review-20261006.md).
Không sửa dataset, corpus, runtime/scorer; không gọi
Modal hoặc external model/judge. Giữ approval v8 và candidate scenario v9.

## T92A — Chuẩn bị và kiểm kỹ thuật

- [x] Hash input/schema/tree/Markdown/PDF và artifact lịch sử liên quan.
- [x] Đếm actual case types/coverage, kiểm schema, ID/reference, quote,
  document/path/hash/canonical page, requested year/cohort.
- Verification: JSON Schema và API công khai load_candidate_cases,
  evidence_requirement_groups, SourceResolver; snapshot offline tmp/t92/.

## T92B — Review nguồn đủ 200 ID

- [x] Đọc question/context/referenceAnswer/claims/prohibitedClaims và từng
  allOf; đối chiếu đoạn nguồn trong Markdown, gồm phần trước/sau/ngoại lệ.
- [x] Xác nhận PDF canonical đối với bảng/con số/phạm vi còn chưa rõ; text
  support 2022 không phải document thứ tư, citation giữ trang scan.
- [x] Grounded: đủ nghĩa, đúng phiên bản/loại GPA/phép tính/điều kiện/hậu quả;
  non-grounded: cần clarification thật hay trả theo điều kiện được, và
  insufficient có kết quả rà nguồn đủ để khẳng định giới hạn.
- Verification: 200 record review riêng nội dung/claim-support/metadata,
  có lý do, source/trang và hướng sửa cụ thể; không dùng output RAG làm gold.

## T92C — Readiness, leak/coverage và đóng báo cáo

- [x] Rà exact/near duplicates, nhóm quy tắc trong bộ và cross v8/scenario-v9;
  giữ giới hạn development exposure, human review và benchmark lock.
- [x] Báo cáo bền vững 200 ID cùng records/manifest/verification. Kết luận
  sẵn sàng/cần sửa có căn cứ, không đổi candidateStatus thành human reviewed.
- [x] Verify hashes input/source/runtime/results/v8/v9 không đổi rồi cập
  nhật tasks/status; không có benchmark hoặc chi phí model mới.

Output chính: docs/operations/gold-pilot-200-source-review-20261006.md;
review records/manifest/verification bền vững tại data/benchmarks/ tên
gold-pilot-200.source-review-20261006.*.json. Scratch chỉ tại tmp/t92/.
