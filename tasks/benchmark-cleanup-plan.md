# T94 — Dọn thư mục benchmarks, giữ ba candidate đã chọn

Ngày 06/10/2026. User yêu cầu giữ pilot200 đã sửa, gold50 v8, scenario50 v9,
JSON Schema và gold_pilot; xem xét phần còn lại để dọn. `gold_pilot` được hiểu
là `gold-pilot-standards-v1.md` đang mở. Status: COMPLETE.

## Phân loại và acceptance

- Giữ nguyên byte/hash ba dataset v2/v8/v9, schema và tiêu chuẩn gold.
- Giữ thêm evaluation framework, v8 approval lock và bộ development-v1 (data
  cùng hai manifest) vì CLI/test/R2 đang dùng. README giải thích rõ từng file.
- Di chuyển hồ sơ correction/source-review và các dataset lịch sử nguyên byte
  sang `output/archives/benchmark-history-20261006/`; đây là lịch sử có nguồn,
  không phải cache để xóa. Có mapping oldPath/newPath/hash và receipt riêng.
- Chuyển kế hoạch trao đổi giảng viên sang `tasks/thesis-schedule-history-20260907.md`;
  không xóa công sức biên soạn. Giữ số liệu/lịch sử, chỉnh link tương đối nếu cần.
- Xóa `benchmark_results_50.json` sau đọc xác nhận output cũ không có consumer;
  ghi hash và lý do xóa, không tự gán kết quả đó cho các dataset mới.
- CLI đo mới / Modal launcher dùng v2/v9; offline rescore/test lịch sử đọc bản
  pilot gốc trong archive. Giữ logic/router/retrieval/scorer/credential nguyên vẹn.
- Cập nhật đường dẫn link Markdown tới file đã chuyển; frozen JSON/hashes không
  viết lại. README archive giải thích đường dẫn trong manifest là lịch sử.
- Không gọi Modal/network/model, không reset/commit thay đổi ngoài phạm vi.

## Verification

- Kiểm đường dẫn nguồn/đích tuyệt đối nằm trong workspace, regular file không
  reparse point; move/delete dùng PowerShell LiteralPath, không recursive delete.
- Snapshot toàn bộ benchmark, byte hash mỗi file giữ/chuyển; verification inventory
  và hash sau dọn; schema + public candidate loader đủ 200/50/50.
- Test CLI default trước sửa phải fail vì còn trỏ dataset cũ; sau sửa pass.
- Chạy eval_harness/tests và workflow clarification fixture offline; ruff file
  sửa; git diff --check. Không giảm assertion hoặc thay score để test xanh.
- Tài liệu layout/data/README/tasks/status và báo cáo cleanup khớp danh mục cuối.

## Checkpoint

- [x] kiểm kê/consumer/phân loại/plan
- [x] snapshot và test đường dẫn
- [x] move/delete, cập nhật consumer và tài liệu
- [x] verification, report/task/status

Kết quả: 11 active files; 24 history archive, một schedule chuyển tasks và
một output lỗi xóa. 300 schema/loader checks, 175 tests, ruff/PowerShell/
hash/link checks PASS. [Báo cáo](../docs/operations/benchmark-cleanup-20261006.md).
