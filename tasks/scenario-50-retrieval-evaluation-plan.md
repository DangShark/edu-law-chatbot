# T85 — Đo retrieval ba biến thể trên scenario-50 v6

Ngày 05/10/2026. Theo yêu cầu người dùng, phụ thuộc T83/T84 và host T81.

## Protocol khóa trước live run

- Input nguyên bản `data/benchmarks/gold-scenario-50-candidates-v6.json`:
  50 SCENARIO_CALCULATION, CANDIDATE_UNREVIEWED; SHA-256
  `55372c5306080dc7db4bfaa1deb7467658b251f17fc05d60b213857e7684034c`.
- Giữ code/config/index/prompt/scorer hiện tại trong suốt run. Không sửa regex,
  retriever hoặc gold theo case mới. Lỗi phủ định từ audit T84 chưa sửa.
- Chạy public `edu-law-eval retrieval-comparison --include-hybrid`:
  BookRAG-only dùng planner thật, Adaptive dùng clarification/router/escalation
  production, Hybrid-only ép nhánh baseline; không oracle/ghép nhánh theo gold.
- Cùng protocol 2.2-fragment-visible-context, 36.000 UTF-8 text bytes.
  Question + QuestionContext rỗng như lần trước; không đưa providedFacts,
  applicability, sourceSearchPlan, referenceAnswer hoặc nhãn evidence từ gold
  vào runtime. Facts trong chính question vẫn được xử lý bình thường.
- Dừng trước generator/verifier. Clarification/general/abstention giữ denominator
  và chấm context thực tế; service errors làm INCOMPLETE. Retry lỗi dịch vụ chỉ
  khi cần, giữ tất cả attempts và hashes.
- Output riêng `tmp/t85/retrieval-scenario50-v6-20261005/`; giữ manifest,
  source snapshot, 150 records, trace/routes/context/tokens và score audit.
- Bộ candidate mới không tự trở thành held-out reviewed; không dùng kết quả để
  sửa rồi tuyên bố đó là phép đo độc lập hoặc answer/legal accuracy.

## Acceptance và verification

- [x] Preflight IDs/schema/requirement groups/canonical node references; khóa
  input hashes và snapshot nguồn trước live; focused runner/scorer tests PASS.
- [x] Live đủ 50 cases/variant với Qwen Modal; ghi errors và attempts nếu có.
- [x] Offline tính lại 150 scores từ saved selected text bằng public scorer;
  input hashes/scope/budget khớp; tổng hợp paired wins/losses và misses.
- [x] Dừng container đúng app, kiểm list không còn GPU của app này.
- [x] Báo cáo `docs/operations/scenario-50-retrieval-20261005.md`, cập nhật status.

Lệnh focused test: `uv run --locked --offline pytest
packages/eval_harness/tests/test_retrieval_comparison.py
packages/eval_harness/tests/test_three_variant_comparison.py
packages/eval_harness/tests/test_retrieval_scoring.py
packages/eval_harness/tests/test_fragment_coverage.py -q
--basetemp=tmp/t85/pytest -p no:cacheprovider`.

Lệnh public: `uv run --locked --offline edu-law-eval retrieval-comparison
--candidates data/benchmarks/gold-scenario-50-candidates-v6.json
--output-dir tmp/t85/retrieval-scenario50-v6-20261005
--include-hybrid --confirm-live-api` với environment QWEN_REMOTE và token DPAPI
do launcher operational nạp; không đọc dotenv hoặc in credential.

Trạng thái: COMPLETE_WITH_LIMITATIONS. Đây là evaluation, không có thay đổi
business logic. 39 focused tests PASS, đủ 150 records/0 errors/retries,
150 scores/context và 169 hashes/164 snapshots khớp. Book 98,67%, Hybrid 98,00%,
Adaptive 64,67%; 17 clarification, 1 retrieval miss. GPU list `[]`.
