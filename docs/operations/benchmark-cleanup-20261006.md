# T94 — Dọn thư mục benchmarks

Ngày 06/10/2026. **COMPLETE** theo yêu cầu người dùng. Từ 36 file ban đầu còn
11 file active: 10 file giữ nguyên và một README mới. Nội dung ba candidate
v2/v8/v9, schema và tiêu chuẩn gold không đổi.

## File giữ và lý do giữ thêm

Danh mục dễ đọc: [benchmarks README](../../data/benchmarks/README.md).

| Nhóm | File |
| --- | --- |
| Ba dataset user chọn | `gold-pilot-200-candidates-v2.json`, `gold-50-candidates-v8.json`, `gold-scenario-50-candidates-v9.json` |
| Schema và gold_pilot | `gold-pilot-candidate-v1.schema.json`, `gold-pilot-standards-v1.md` |
| Framework nên giữ | `edu-law-evaluation-framework-v1.md`: metric/protocol và điều kiện so sánh baseline. |
| Approval nên giữ | `gold-50-candidates-v8.lock.json`: chứng cứ user chốt v8 và hash; không tự duyệt v2/v9. |
| Fixture đang được dùng nên giữ | `development-v1.jsonl`, `development-v1.manifest.json`, `development-v1-1.manifest.json`: CLI, tests, R2 và các lệnh evaluation còn đọc. |
| Danh mục mới | `README.md`: giải thích bản dùng mới, lịch sử và hồ sơ chất lượng. |

“gold_pilot” được hiểu là tiêu chuẩn `gold-pilot-standards-v1.md` đang mở trong
IDE. Không xóa schema/tiêu chuẩn hoặc trộn fixture development vào ba dataset.

## Đã chuyển và xóa

24 file history chuyển nguyên byte sang
[output/archives/benchmark-history-20261006](../../output/archives/benchmark-history-20261006/README.md):
pilot200 gốc, scenario v6, pilot20 cùng change logs, manifests, review/verification
v2/v8/v9/T92 và deletion receipt v7. Những file này là nguồn của kết quả cũ/
đối chiếu sửa, nên được lưu ngoài folder active để giữ khả năng truy vết.

`data/benchmarks/plan.md` là kế hoạch lịch trình trao đổi giảng viên, chuyển nguyên
byte về [tasks/thesis-schedule-history-20260907.md](../../tasks/thesis-schedule-history-20260907.md).

Đã xóa đúng **`benchmark_results_50.json`**: output sinh tự động bị ignore,
không có consumer hiện hành; record được kiểm có lỗi `Unexpected return type`
và không xác định provenance của ba dataset đã sửa. Hash/kích thước/lý do xóa
nằm trong receipt. Không xóa corpus, model, cache, bản v8/v9/v2 hoặc output
benchmark đã khóa ở các thư mục khác.

## Consumer và lịch sử

- CLI retrieval/quality-check và launcher retrieval chuyển mặc định sang pilot v2;
  launcher answer dùng scenario v9.
- Offline `retrieval-rescore` và ba fixture tests lịch sử đọc pilot gốc trong archive,
  giữ nguyên annotation và assertion. CLI vẫn hỗ trợ `--candidates` tường minh.
- README evaluation có ví dụ output mới cho v2/v9. Không resume folder của run cũ
  bằng dataset mới; các kiểm hash vẫn giữ. Không thay router/retriever/scorer.
- 26 link Markdown của sáu báo cáo được cập nhật tới artifact đã chuyển.
  Các số liệu, manifest JSON, nội dung source-review và hash cũ giữ nguyên.

Frozen manifests ghi path/hash tại thời điểm tạo; lookup sau relocation dùng
`records.oldPath → records.newPath` trong receipt. Script QC trước T94 có thể
cần snapshot tương ứng để tái lập vì cả path và code fingerprint đã thay đổi;
không bỏ hash guard để ép chạy. Archive local/ignored phải đi cùng backup
workspace nếu cần tái lập lịch sử. Chưa có benchmark mới hoặc approval mới.

## Verification

- 10 file giữ + 25 file chuyển khớp SHA-256 trước dọn; ba dataset đủ 200/50/50,
  public loader/schema PASS cả **300 câu**. V8 approval lock vẫn khớp dataset.
- Schema, citation tree, ba Markdown và ba PDF giữ nguyên hash.
- Chỉ sáu consumer files đã dự kiến đổi trong snapshot code/config; 351 file
  code/config khác trong snapshot giữ nguyên hash. New test không hạ assertion.
- **175 tests PASS**, ruff năm file Python PASS, parser hai launcher PowerShell PASS,
  `git diff --check` PASS; kiểm các link mới/đã chuyển đạt.
- Không gọi Modal, LLM, judge hoặc network. Candidate status/human review không
  bị đổi bởi cleanup; dữ liệu cũ không được chấm lại với gold mới.

Lệnh kiểm đã chạy:

```powershell
uv run --locked --offline pytest packages/eval_harness/tests packages/rag_engine/tests/workflow/test_clarification.py -q -p no:cacheprovider --basetemp=tmp/t94/pytest-eval
uv run --locked --offline ruff check packages/eval_harness/src/edu_law_eval/cli.py packages/eval_harness/tests/test_candidate_cli_paths.py packages/eval_harness/tests/test_development_quality_check.py packages/eval_harness/tests/test_retrieval_comparison.py packages/eval_harness/tests/test_saved_retrieval_rescore.py
```

[Receipt/mapping/hash](benchmark-cleanup-20261006.manifest.json) ·
[Verification](benchmark-cleanup-20261006.verification.json).
