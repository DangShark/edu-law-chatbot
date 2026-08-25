# Evaluation Harness

Package định nghĩa schema development/benchmark/SFT và kiểm tra leakage giữa các
split. Development set được phép dùng để chọn cấu hình; benchmark sau khi khóa chỉ
được dùng cho final evaluation.

T20 dùng pilot so sánh chunk/dense/lexical/fusion trên development set. T22 chạy
direct retrieval report trên Qdrant index đã khóa; cả hai report dẫn xuất nằm trong
`data/reports/` và không được dùng benchmark test.

T30 chạy paired pilot Standard–Hierarchical và chỉ chấp nhận split `DEVELOPMENT`:

```powershell
uv run edu-law-eval hierarchical-pilot
```

Report tách Recall@K, relevance MRR và structural-context MRR; mỗi evidence giữ
node/trang/retrieval trace. Result signature khóa config, graph/mapping, index
manifest, dependency và implementation nhưng loại latency để rerun có thể so sánh.
Review mẫu R2 nằm tại `docs/status/r2-pilot-review.md`.

## Kiểm tra

```powershell
uv run pytest packages/eval_harness/tests -q
uv run ruff check packages/eval_harness
uv run mypy packages/eval_harness/src
```
