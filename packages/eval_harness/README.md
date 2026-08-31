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

R2-v2 chạy trên Graph v4.1 và khóa cả redirect/selective cleanup plan trong result
signature:

```powershell
uv run edu-law-eval hierarchical-pilot `
  --hierarchical-config configs/retrieval/hierarchical-v4.yaml `
  --graph data/processed/clean-graph-v4-1.json `
  --mapping data/processed/entity-tree-mapping-v4-1.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/selective-isolate-cleanup-plan-v4-1.json `
  --output data/reports/hierarchical-rag-pilot-v4-1.json
uv run edu-law-eval compare-hierarchical-pilots
```

Hai lần chạy v4 phải giữ cùng result signature; latency được báo nhưng không thuộc
signature. Review nằm tại `docs/status/r2-v2-pilot-review.md`, còn khóa kỹ thuật
`configs/retrieval/r2-lock-v2.json` giữ trạng thái `READY_FOR_USER_APPROVAL` cho
tới khi người thực hiện phê duyệt.

## Kiểm tra

```powershell
uv run pytest packages/eval_harness/tests -q
uv run ruff check packages/eval_harness
uv run mypy packages/eval_harness/src
```
