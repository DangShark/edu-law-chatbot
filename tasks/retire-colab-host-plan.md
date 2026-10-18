# T80 — Ngừng host Colab trước khi chuyển nền tảng (03/10/2026)

Yêu cầu trực tiếp: rà soát toàn repo, gỡ phần host Colab/ngrok; phần không xóa
được gom vào một thư mục. Chưa triển khai Modal trong task này.

## Dependency và ranh giới

- Đọc Intent, ADR-0049, Specification, status/todo và README rag_engine.
- Import audit: `serving/` chỉ có consumer là app/notebook và test host.
- Giữ `providers/remote.py`, `query_factory.py`, query-time wiring, JSON/context/
  truncation guards và Adaptive Hybrid/BookRAG. Không thay bằng DeepSeek.
- Không đọc/sửa `.env`, đổi corpus/index/embedding/QLoRA hoặc gọi endpoint thật.
- Lịch sử ADR và kết quả offline giữ được truy vết; live Colab bị hủy theo yêu cầu,
  không đánh dấu đạt acceptance. Các thay đổi chưa commit được backup trước gỡ.

## Plan → task → code → test → complete

1. Kiểm kê code/config/notebook/docs/test/artifact và lưu status trước thay đổi.
2. Gỡ `apps/llm_host`, `serving/` và tests tương ứng, pins Colab, notebook.
   Bản snapshot phục hồi nằm dưới một thư mục tmp đã ignore.
3. Lưu tài liệu triển khai cũ vào archive có nhãn lịch sử. Thêm ADR và contract
   remote không phụ thuộc nền tảng; sửa Intent/Spec/README/layout/status/todo.
4. Đổi thông báo context sang host remote; test lỗi và dispatch vẫn phải qua.
5. Xóa artifact Colab đã xác minh. Nếu bị chặn, move vào
   `tmp/_delete-manually-colab-20261003/`; không thay ACL hoặc kill process.
   Giữ báo cáo retrieval/token và thư viện tokenizer cần tái lập độc lập Colab.
6. Quét residual references ngoài lịch sử/quarantine; chạy focused/full pytest,
   Ruff và strict mypy. Ghi kết quả và phần còn phải xóa thủ công.

## Acceptance / verification

- Không có active import, entrypoint, notebook, dependency hoặc lệnh chạy host cũ.
- Remote client vẫn hỗ trợ đủ vai trò, thiếu config fail trước network, không
  fallback vendor; JSON/truncation/context error và hai nhánh Adaptive còn test.
- Artifact khác và source bất biến được giữ nguyên; quarantine có manifest rõ.
- `uv run --locked --offline pytest packages/rag_engine/tests/providers packages/rag_engine/tests/workflow packages/query_api/tests -q --basetemp=tmp/t80-verify/focused -p no:cacheprovider`
- `uv run --locked --offline pytest -q --basetemp=tmp/t80-verify/full -p no:cacheprovider`
- `uv run --locked --offline ruff check packages apps/api`
- `uv run --locked --offline mypy --python-version 3.12 --explicit-package-bases packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src`

Trạng thái: COMPLETED_WITH_MANUAL_DELETE_FOLDER. Focused 265/full 795 test PASS
(108,70s; một dependency warning cũ), Ruff/scoped format PASS, strict mypy 152
source files PASS. Residual audit 319 code/config files PASS; provider source
giữ nguyên so với H6, token report tái đếm sau chuyển thư viện bằng từng byte.
Xem [báo cáo](../docs/operations/colab-retirement-20261003.md). Modal chưa deploy.
