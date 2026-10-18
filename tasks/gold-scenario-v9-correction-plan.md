# T91 — Sửa 50 scenario v6 theo source review T90

Yêu cầu 06/10/2026: “sửa ngay cho tôi”. Tạo riêng
`data/benchmarks/gold-scenario-50-candidates-v9.json`; v6 và các kết quả đo cũ
giữ nguyên để tái lập. V9 thuộc bộ scenario, độc lập với bộ v8 user đã chốt.

Status: CORRECTION_COMPLETE / SCENARIO_V9_HUMAN_REVIEW_PENDING.

## Acceptance

- Giữ đủ 50 ID/thứ tự/cohort và mục đích tình huống. Sửa các tiền đề thiếu,
  đáp án, loại GPA, ngoại lệ và nhóm AND bằng chứng theo 50 review records T90.
- requestedRegulationYears chỉ chứa năm được hỏi trực tiếp: cả 50 phải là [].
- Dùng excerpt/provenance từ SourceResolver và nguồn canonical đã đối chiếu;
  thêm parent khi cần xác lập phạm vi/hậu quả, không bắt mọi ancestor/crossref.
- Ghi riêng locator đoạn cuối khoản 3 Điều 36/2022, không sửa node index.
- Changelog before/after đủ 50 ID, manifest nguồn và review pending; đánh dấu
  họ tình huống gần trùng, không gọi bộ sửa này là heldout độc lập.
- Không sửa corpus/runtime/scorer, v8 đã khóa hoặc kết quả T85/T86/T87;
  không chạy benchmark mới, không gọi Modal/API.

## Verification offline

- JSON Schema 50/50, ID/question/claim/evidence uniqueness và liên kết support;
  API load_candidate_cases/evidence_requirement_groups tải được toàn bộ.
- Mỗi evidence khớp document/path/hash/page/quote; locator có đối chiếu rõ
  với nguồn, chỉ một override có giải thích cho đoạn cuối khoản 3 Điều 36.
- Kiểm các phép tính, thống nhất question/providedFacts/answer/claim và các
  chỉnh sửa nội dung được ghi ở T90; integrity checks không thay human review.
- Hash v6/v8/schema/tree/Markdown/PDF/runtime và 43 output cũ không thay đổi.
- Chỉ đánh dấu hoàn tất sau verification và báo cáo thay đổi từng câu.

## Checkpoints

- [x] plan/task: phạm vi và acceptance ghi trước khi sửa dataset.
- [x] data: author bản v9 và change records dựa vào nguồn.
- [x] verify: checks offline và source/integrity fingerprint.
- [x] complete: report/manifest/task/status, human approval riêng v9 còn pending.

Verification đã chạy: tmp/t91/author_corrections.py và verify_corrections.py
offline. 50/50 schema, 75 evidence entries/68 node và 118 claim groups;
9 question/context, 12 referenceAnswer, 22 requiredClaims, 14 evidence sửa.
Locator 242 và hai fragment chọn lọc có provenance rõ; mọi source fragment
khớp Markdown. V6/v8/schema/tree/PDF/Markdown không đổi, 171 frozen runtime
inputs khớp T87, 43 result files giữ hash. Không có network/model calls hoặc
benchmark mới. Chín tiền đề sửa và 50 before/after records đều được ghi.

[Bản sửa và báo cáo](../docs/operations/gold-scenario-v9-corrections-20261006.md).
Sửa dataset đã hoàn tất, không tự chuyển approval v8 sang scenario v9.
