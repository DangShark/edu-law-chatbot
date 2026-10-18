# T87 — Retrieval ba RAG trên gold-50-candidates-v7

Ngày 05/10/2026. COMPLETE_WITH_DATASET_LIMITATIONS. Depends: T86, Modal T81.

## Phạm vi và protocol

- Input gốc: `D:\KLTN\gen_question\data\gold-50-candidates-v7.json`.
  Copy nguyên bytes vào `tmp/t87/input/`; không sửa input/gold/nhãn/quote.
- Đúng ba variants: BOOKRAG_ONLY (planner thật), HYBRID_ONLY (dense/BM25/RRF),
  ADAPTIVE qua clarification/router/retriever production thật. Không ROUTER_ONLY.
- Chỉ retrieval: không generator, answer verifier/repair hoặc independent judge.
  Qwen query-time trên Modal; giữ nguyên runtime/prompt/config/index/corpus.
- Scorer `2.2-fragment-visible-context`: group Recall@5, MRR@5, finalContextRecall.
  Budget chung 36.000 UTF-8 text bytes; labels/reference/providedFacts không vào
  runtime. QuestionContext rỗng; câu hỏi tự chứa dữ kiện. Blocked cases giữ mẫu số.
- Input hiện là CANDIDATE_UNREVIEWED. Đo khả năng tìm căn cứ theo nhãn, không
  xác nhận legal accuracy hoặc tự gọi đây là held-out human-reviewed.
- Preflight phát hiện 67 schema errors: `evidence.legalLocation` là array thay
  vì string, 67 evidence page labels không khớp canonical và một quote không
  khớp excerpt node. Không sửa schema/input hoặc coi validation PASS. Các fields
  này không điều khiển scorer retrieval: run vẫn chấm required-claim node groups
  và canonical visible source fragments, báo COMPLETE_WITH_DATASET_LIMITATIONS.
- Lưu input SHA, source snapshots, metadata/quote issues riêng. Không sửa hệ
  thống theo điểm hoặc đổi labels giữa run. Lỗi service/schema giữ journal,
  tối đa một lượt retry errors bằng cùng frozen inputs; failures còn lại INCOMPLETE.

## Task và acceptance

- [x] Preflight: 50 unique IDs/questions, schema, groups, canonical node/document
  references, provenance/quote diagnostics, source/input snapshots và hashes.
  Retrieval scorable; full candidate schema FAIL được giữ trong `schema-audit.json`.
- [x] Chạy đúng 150 unique records trong `tmp/t87/retrieval-v7/`; 0 errors/retries.
- [x] Offline rescore saved contexts, hash/snapshot/budget/summary audit; export
  CSV, paired comparison, routes/clarification/token/miss diagnostics.
- [x] Dừng Modal trong finally, xác nhận CLI inventory rỗng; báo cáo kết quả,
  limitations và cập nhật task/status.

Audit 150 scores/contexts, 172 hashes/snapshots PASS; schema FAIL giữ riêng.
Final recall Book/Adaptive/Hybrid = 84%/82%/74%; Recall@5 = 54%/58%/69%.
Adaptive 42 Book/8 Hybrid, 0 fallback/escalation/clarification required.
Modal đã graceful-stop; `containersAfter: []`, direct CLI list `[]`.
[Báo cáo cuối](../docs/operations/scenario50-v7-retrieval-20261005.md).

## Verification

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1 -Candidates tmp/t87/input/gold-50-candidates-v7.json -OutputDir tmp/t87/retrieval-v7 -IncludeHybrid
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/stop-containers.ps1 -ReportPath tmp/t87/gpu-cleanup.json
```

Không sửa business logic. CLI gọi public evaluator hiện hành đã được kiểm tại
T86 (968 tests/Ruff/mypy); preflight/audit/export chỉ kiểm artifact, không chứa
implementation retrieval/scoring mới. Báo cáo: `docs/operations/scenario50-v7-retrieval-20261005.md`.
