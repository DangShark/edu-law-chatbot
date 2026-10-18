# T96 — Dọn cache/tmp và artifact xử lý hết dùng

Ngày 06/10/2026. **COMPLETE_WITH_MANUAL_HANDOFF**: đã dọn các mục xác định là
rác; các mục cần xử lý tiếp được bàn giao tại folder/manual list. Không gọi Modal/LLM/network.

## Kết quả

- Xóa 521 mục trong danh sách chính: cache Python/pytest/mypy/ruff/Next,
  egg-info/build metadata, test fixtures, clone release dùng để kiểm thử,
  môi trường Modal CLI thử nghiệm, probe/debug indexes, helper xử lý một lần,
  ảnh render PDF và intermediate LaTeX.
- Tổng file bytes đã đo trước khi xóa trong các mục xóa thành công:
  **2.439.613.863 bytes, khoảng 2,27 GiB**. Đây là dung lượng logic của file,
  không phải phép đo chênh lệch dung lượng trống ổ đĩa; không tính nội dung
  bị Access denied hoặc phần đã xóa trong mục phải bàn giao thủ công.
- Unlink 4.350 reparse points của test fixtures, chỉ bỏ link, không xóa target.
  61 link sinh ra khi kiểm thử sau dọn cũng được unlink trước khi xóa test tmp.
- Hồ sơ QC T88–T95 và release ZIP/backup chuyển vào
  `output/archives/workspace-artifact-history-20261006/`. File lưu giữ có
  SHA-256 trước/sau; backup giữ sáu source files, bỏ test cache bên trong.
  Manifest chứa ánh xạ đường dẫn cũ → mới; JSON lịch sử không sửa nội dung.
- Verifier bộ 300 chuyển nguyên byte sang
  `scripts/maintenance/verify_gold300_merge.py`; các link tài liệu được cập nhật.

## Mục cần xóa thủ công

[Folder và hướng dẫn](../../_delete-manually-20261006/README.md) chứa
`463/.pytest-tmp-t72-full/`, test fixture cũ gặp lỗi đường dẫn dài khi xóa.
Folder còn chứa `t96-audit/` (~17 MiB), script/inventory vừa sinh trong lần dọn.
Auto approval review chặn recursive delete thư mục này với lý do duy nhất
`blocked by policy`; thao tác chuyển nguyên folder để người dùng tự xóa đã
thành công. Receipt/hash/verification cần giữ lưu riêng trong `docs/operations/`.
Thư mục rỗng `tmp/t88` cũng được chuyển vào `empty-tmp-folders/t88/` sau khi
bước xóa thư mục rỗng bị auto review chặn. Các bucket tạo dở khi move các mục
Access denied có thể xóa, nhưng bốn mục gốc bên dưới vẫn còn.

Bốn thư mục sau báo Access denied cả khi xóa lẫn di chuyển. Chúng **vẫn tại
đường dẫn gốc**, cũng được liệt kê trong README của folder trên:

1. `tmp/pytest-retrieval-lab-runtime`
2. `tmp/pytest-retrieval-lab-tree-schema`
3. `tmp/pytest-retrieval-lab-tree-schema-red`
4. `tmp/retrieval-lab-stage/.pytest_cache`

Không đổi ACL hoặc dừng tiến trình của người dùng để cưỡng ép xóa.

## Dữ liệu và công cụ còn giữ

Giữ corpus canonical, Markdown, indexes/Graph/Mapping, dataset 300 và schema/
standards, source/uncommitted work, các virtualenv hiện hành, node_modules,
model cache và credentials. Hash guards áp dụng cho file đã inventory/hash;
các môi trường/model/credential nằm ngoài phạm vi quét nội dung và xóa.

Giữ kết quả retrieval/answer/judge, frozen evaluator và checkpoint/report còn
dùng làm bằng chứng cho luận văn tại folder `tmp/` cũ. Có thư mục tên `tmp`
nhưng chứa kết quả cần bảo toàn; không coi tên thư mục là đủ căn cứ để xóa.
Tectonic `tmp/pdfs/tectonic/bin/tectonic.exe` còn dùng để biên dịch báo cáo.

## Verification

- Bộ 300 nguyên hash; 300 schema/public loader và tái dựng bytes của ba nguồn
  trước khi gộp PASS. Không thêm approval hoặc điểm benchmark.
- Đối chiếu snapshot 9.500 file: chỉ có cập nhật tài liệu được liệt kê, file
  generated/clone đã duyệt xóa và file backup chuyển vị trí; không có thay đổi
  hash hoặc mất file ngoài danh sách. Không xóa file Git-tracked vốn tồn tại.
- 43 file kết quả lịch sử khớp hashes trong hồ sơ QC T90; 15 thư mục kết quả
  cần giữ vẫn tồn tại. Kiểm hash mọi file archive được chuyển.
- **238 tests PASS** trong 12,20 giây, offline, gồm data_pipeline và eval_harness.
  Test tmp mới đã được dọn; cache pytest/bytecode bị tắt trong lần kiểm này.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --locked --offline python scripts/maintenance/verify_gold300_merge.py
uv run --locked --offline pytest packages/data_pipeline/tests packages/eval_harness/tests -q -p no:cacheprovider --basetemp=tmp/t96/verification-tests
```

[Danh sách đã duyệt/hash baseline](workspace-cleanup-20261006.manifest.json),
[receipt thao tác](workspace-cleanup-20261006.results.json),
[dọn test tmp](workspace-cleanup-20261006.final-sweep.json),
[verification](workspace-cleanup-20261006.verification.json).
Cache có thể được tạo lại khi chạy ứng dụng/kiểm thử lần sau.
