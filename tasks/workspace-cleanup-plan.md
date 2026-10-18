# T96 — Dọn cache, test tmp và artifact xử lý đã hết dùng

Ngày 06/10/2026. User yêu cầu kiểm tra và xóa rác/cache/tmp, gom mục không xóa
được vào một folder để tự xóa. COMPLETE_WITH_MANUAL_HANDOFF. Không phải xóa toàn bộ tmp/data.

## Acceptance

- Metadata inventory trước xóa, không đọc credential/.env/key hoặc theo reparse
  ra ngoài workspace. Không đổi ACL, không kill process của người dùng.
- Xóa cache Python/pytest/mypy/ruff/web, generated egg-info, test fixture temp,
  PDF render có thể tạo lại, clone/env thử nghiệm đã được thay bằng app/module
  hiện hành, helper/debug xử lý một lần. Kiểm file tracked và consumer trước xóa.
- Giữ corpus/Markdown/index/Graph/Mapping/model cache/venv/node_modules/credentials,
  dataset 300/schema/standards, source hiện hành và uncommitted work.
- Giữ kết quả live retrieval/answer/judge, snapshots/rubrics/receipts và release
  assets cần cho số liệu/khóa luận. Hồ sơ QC hữu ích được chuyển nguyên byte
  vào archive; verifier bộ 300 chuyển về scripts/maintenance, cập nhật đường dẫn.
- Native PowerShell LiteralPath, kiểm absolute target trong repo trước delete/move;
  unlink reparse point tự nó, không delete target. Không recursive delete đường
  dẫn chưa được kiểm. Mục không xóa được thử move vào `_delete-manually-20261006/`;
  nếu move cũng bị khóa ghi đường dẫn gốc trong manifest/README của folder đó.
- Receipt ghi delete/move/fail và dung lượng thực đo; không gọi Modal/LLM/network.

## Verification

- Tất cả protected file hashes và byte hashes các file chuyển khớp trước/sau;
  dataset 300 và nguồn/index nguyên vẹn; không có file tracked bị xóa.
- Offline data_pipeline + eval_harness checks sau cleanup với PYTHONDONTWRITEBYTECODE,
  no pytest cache; test tmp mới dọn tiếp sau kiểm. Không build web hoặc tải model.
- Đường dẫn verifier được chuyển chạy đúng; docs/tasks/status phản ánh nguồn gốc
  tmp/history và danh sách người dùng cần xử lý nếu có.

## Checkpoints

- [x] inventory và phân loại
- [x] archive/consumer links + verifier
- [x] delete cache/tmp và gom failures
- [x] verify/test, dọn test tmp mới, report/task/status

521 mục xóa, khoảng 2,27 GiB logical bytes; 1 test fixture và audit tmp mới
chuyển folder manual (auto review chặn xóa audit tmp: blocked by policy),
4 mục Access denied cả delete/move được ghi nguyên đường dẫn gốc trong README.
238 tests offline PASS, gold300/hash/reconstruction PASS; không xóa tracked
file hoặc thay đổi source/runtime. [Receipt/báo cáo](../docs/operations/workspace-cleanup-20261006.md).
