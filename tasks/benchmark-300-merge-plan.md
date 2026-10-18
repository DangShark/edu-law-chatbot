# T95 — Gộp ba candidate thành 300 câu

Ngày 06/10/2026. User yêu cầu gộp pilot200 v2 → vị trí 1–200, gold50 v8 →
201–250, scenario50 v9 → 251–300, sau đó xóa ba dataset riêng. COMPLETE.

**Điều hướng hiện hành 14/10:** đây là hồ sơ T95 đã hoàn tất. User đã xác nhận
duyệt300 và T111 đã đóng theo [ADR0079](../docs/decisions/0079-user-confirmed-benchmark-approval-and-development-lock.md).
Không chạy lại merge hoặc duyệt lại dataset. Công việc tiếp nối nằm ở
[mốc T117 xuyên suốt](plan.md#milestone-t117) và [todo](todo.md);
các acceptance/kết quả ngày06/10 bên dưới giữ làm hồ sơ lịch sử.

## Acceptance

- Một file active `data/benchmarks/gold-300-candidates-v1.json`, 300 record,
  `caseId` liên tục pilot-001…pilot-300 khớp vị trí. Nội dung các trường khác
  giữ nguyên, không dedupe, không sửa gold/claim/evidence hoặc đo benchmark.
- V8 hiện có ID 251–300 và v9 201–250: đổi ID theo thứ tự user yêu cầu và lưu
  mapping đủ 300 oldPath/oldCaseId/newCaseId/position/input hashes ngoài dataset.
- Giữ schema/status; không suy approval toàn 300 từ approval của v8. Lock v8
  chuyển nguyên byte vào archive lịch sử, tham chiếu approval theo source segment.
- Viết file gộp → độc lập kiểm schema/public loader/content equality/mapping/hash
  → cập nhật CLI/launcher/README → kiểm thử → xóa đúng ba file user nêu.
- Hồ sơ lịch sử JSON không đổi nội dung. Link tài liệu tới source cũ dùng vị trí
  mới kèm provenance rõ; số liệu cũ giữ phạm vi bộ cũ, không coi là score 300.
- Không sửa corpus/index/router/retrieval/scorer, không gọi Modal/network/model.

## Verification

- Đủ 300 ID/thứ tự duy nhất, split 200/50/50; record không có thay đổi ngoài caseId.
- 268 grounded, 11 clarification, 21 insufficient; public schema/loader/claim refs;
  kiểm 268 grounded requirement groups bằng API evaluator.
- Sau xóa, tái dựng đúng SHA-256 nguồn từ các segment và mapping IDs theo original
  JSON serialization để chứng minh xóa file không mất khả năng đối chiếu nội dung.
- Test CLI default mới / rescore lịch sử; eval_harness offline, ruff và launcher
  parser, hash các file giữ. Xóa PowerShell LiteralPath sau kiểm absolute path/hash.

## Checkpoint

- [x] snapshot và gộp
- [x] kiểm nội dung/ID/schema, cập nhật consumer
- [x] test và xóa ba input, lưu lock lịch sử
- [x] report/manifest/verification/tasks/status

300 schema/loader, 3/3 source-byte reconstructions sau xóa PASS; 268 grounded,
11 clarification/21 insufficient. 153 tests, lint/PowerShell đạt; ID 100
câu v8/v9 đổi theo thứ tự yêu cầu, nội dung còn lại nguyên vẹn.
[Báo cáo và mapping](../docs/operations/gold-300-merge-20261006.md).
