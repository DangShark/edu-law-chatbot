# T93 — Sửa pilot200 theo source review T92

User yêu cầu 06/10/2026: sửa các câu cần sửa/làm rõ. Status:
CORRECTION_COMPLETE / PILOT200_V2_HUMAN_REVIEW_PENDING.

## Phạm vi và acceptance

- Tạo `data/benchmarks/gold-pilot-200-candidates-v2.json`, giữ bản pilot200 đã
  đo, đủ 200 ID/thứ tự/caseType, dữ kiện và familyId trừ đổi tên họ của câu
  được làm rõ nếu cần bảo toàn nghĩa. Không tự thay runtime/scorer hoặc metric.
- Sửa đủ 23 ID REPAIR T92: question/applicability/answer/claims, đoạn chứng
  minh hậu quả/quyền/phạm vi, locator và quote không liên tục.
- Chọn câu 196 hỏi rõ tỷ lệ phần trăm ghi trực tiếp và điều chỉnh chuẩn chấm:
  giữ quyền trả lại học phí, không cấm suy luận hoàn trả chỉ vì thiếu chữ 100%.
- Dùng đoạn nguyên văn liên tục có node/page/path/hash nguồn. Thêm parent chỉ
  khi cần chứng minh ý bắt buộc; không bắt mọi ancestor. Giữ citation 2022 scan.
- Changelog đủ 200 before/after, manifest/verification/report; không tự gọi
  bản sửa là user-approved/human-reviewed gold hoặc independent heldout.
- Không sửa corpus/index/nguồn/177 record không thuộc 23 lỗi; giữ v8/v9 đã
  có và các kết quả cũ. Không gọi Modal hoặc external model/judge.

## Verification offline

- 200/200 JSON Schema; public load_candidate_cases/evidence_requirement_groups
  và SourceResolver; ID/claim/evidence/reference/quote/locator/year checks.
- Tất cả quote khớp node và vùng Markdown liên tục; fragment cuối khoản có
  locator rõ, đối chiếu parent khi index gắn xuống điểm con, không sửa index.
- Đối chiếu lại 23 sửa theo nguồn, đủ question/answer/claim/allOf; kiểm riêng
  068/125/126/149/196 và giữ các phép tính. 177 còn lại bằng nguyên bản.
- Hash input/schema/tree/Markdown/PDF/protected runtime/v8/v9/results không đổi.
- Hoàn tất chỉ sau verification, report và tasks/status. Human approval là
  bước riêng sau này, không phải điều kiện để thực hiện sửa user đã yêu cầu.

## Checkpoints

- [x] plan/task/snapshot
- [x] sửa 23 ID, 200 change records
- [x] source/schema/change/hash verification
- [x] report/task/status; correction complete, approval pending

## Kết quả verification

200 schema PASS; đúng 23 sửa/177 không đổi; 181 grounded/19 non-grounded;
380/380 evidence khớp node và quote liên tục đúng trang Markdown; 367 nhóm
grounded claim. 432 protected inputs và sáu nguồn giữ hash, không gọi model/
Modal hoặc có điểm RAG mới. [Báo cáo và thay đổi từng ID](../docs/operations/gold-pilot-200-v2-corrections-20261006.md).
