# T154 — Sửa gold pilot-057 (19/10/2026)

User cho phép ngày 19/10/2026: "tôi cho phép bạn sửa lỗi gold mà bạn bảo Phát hiện lỗi gold: đáp án mẫu của
pilot-057 thiếu Điều 38 k7/2022 nhé". Quy trình giống T146: sửa tại chỗ, lưu bản cũ, ghi revision.

## Phát hiện

Audit mù T151 cho thấy câu hỏi "Theo Quy chế 2022, những tài liệu nào trong hồ sơ quản lý đào tạo được nêu là
phải bảo quản vĩnh viễn tại đơn vị đào tạo?" có đáp án mẫu chỉ dẫn Điều 50 khoản 2 điểm a. Quy chế 2022 còn quy
định tại **Điều 38 khoản 7** (trang PDF 40): "Bảng điểm bộ phận, danh sách thi kết thúc học phần và bảng tổng hợp
điểm của học phần (file điện tử) là tài liệu lưu trữ vĩnh viễn của đơn vị đào tạo"; cùng khoản đó, đề thi, đáp án và
bài thi chỉ phải lưu trữ ít nhất hai năm.

## Thay đổi (chỉ pilot-057; caseId, caseType không đổi)

- Thêm `ev-2` (Điều 38 khoản 7, trích nguyên văn từ Tree) và `claim-2` tương ứng.
- Đáp án mẫu nêu hai nhóm tài liệu lưu trữ vĩnh viễn và tách rõ nhóm chỉ lưu ít nhất hai năm.
- Thêm điều cấm: không được nói đề thi, đáp án, bài thi kết thúc học phần được lưu trữ vĩnh viễn.
- `sourceScope`: SINGLE_PASSAGE → MULTI_PASSAGE_ONE_DOCUMENT.

## Hồ sơ

- Hash dataset: `5d94e440…` → `e86237d4…`. Bản cũ: `output/archives/benchmark-history-20261019/gold-300-candidates-v1.pre-t154.json`.
- Cập nhật `gold-300-candidates-v1.approval.json` (revision T154), `.lock.json` (hash, bindings, revision) và
  `t140-split-v1.json` (`sourceSha256`, `sourceRevision` T154, giữ T146 trong `previousRevisions`). Dev/held-out không đổi.
- `docs/evaluation/benchmark-usage-ledger-v1.json`: chỉ thay hash (như T146); binding của ledger trong lock cập nhật.
- `benchmark-qc` có ledger: 300/300 schema, 551/551 trích dẫn, 0 blocker.
- **Chưa làm, chờ user (như T146C):** hai kế hoạch calibration (`judge-calibration-family-plan-v1.json`,
  `judge-calibration-fresh-family-plan-v1.json`) còn đóng băng hash `5d94e440…`, nên `test_calibration_pilot` có
  2 fail. pilot-057 không thuộc hai kế hoạch này; đóng băng lại theo hash mới chỉ là thủ tục, nhưng T146 đã để user
  quyết định nên lần này cũng vậy.

## Ảnh hưởng tới số liệu đã đo

- Chỉ một câu dev. Ở T151 dev, cả hai arm đều có Điều 38 khoản 7 trong context; judge chấm OFF sai (gộp đề thi vào
  nhóm vĩnh viễn — vẫn sai theo gold mới) và ON đúng (dẫn cả hai điều — khớp gold mới). Kết luận T151 không đổi.
- Các receipt/freeze cũ (T145–T153) ghi hash `5d94e440…`; lượt đo mới phải freeze lại trên `e86237d4…`.
