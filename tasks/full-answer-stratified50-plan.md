# T104 — Full answers trên 50 câu ngẫu nhiên có phân tầng

Authorization: user 08/10/2026 yêu cầu thực hiện T104, lấy 50 random từ gold300
nhưng đủ các kiểu câu. Live Qwen Modal và judge DeepSeek đã được phép trong
workflow đánh giá; dừng cả hai Modal GPU app sau khi dùng.

## Contract trước chạy

- Source duy nhất `data/benchmarks/gold-300-candidates-v1.json`; không sửa labels.
- Seed `20261008`, quota tỷ lệ gần nhất, tối thiểu 1/type: DIRECT13,
  SYNTHESIS_COMPARISON10, SCENARIO_CALCULATION22, CLARIFICATION2,
  INSUFFICIENT_EVIDENCE3. 45 grounded + 5 hành vi non-grounded.
- Random trong mỗi type, 50 question family khác nhau; rejection sampling chỉ
  theo metadata: đủ NATURAL/FORMAL/ABBREVIATED, PROSE/TABLE/FORMULA/EXCEPTION,
  2010/2014/2022 và ít nhất 8 MULTI_DOCUMENT. Không chọn bằng kết quả/đáp án.
- Freeze nguyên record, seed/attempt/quotas/coverage/source hash/sample hash/IDs
  trước bất kỳ model call. Mẫu có ràng buộc coverage, không phải IID50.
- 50×3 cùng question, empty runtime context; reference/claims chỉ đi vào scorer
  và judge. Baseline chỉ ép retrieval route, giữ domain/clarification guards.
- Adaptive router/escalation thật; stable FUSED/support/rerank/crossencoder OFF.
  Qwen3.5-4B pinned serving ADR0061, deep thinking OFF; các budget production giữ.
- Lưu final response, initial/repair draft, verifier result, final evidence,
  router trace/tokens/latency; không sửa runtime để tăng điểm mẫu.
- Defer judging: raw journal chứa `DEFERRED_JUDGING` placeholder, không phải
  điểm lỗi thực. Sau 150 raw pairs, GPU stop; saved consistent independent
  judge chấm mọi input khác nhau một lần, receipt/retry budget theo ADR0055.
- Strict/citation/reasoning/conclusion trên 45 grounded, no-answer =0,
  non-grounded N/A; behavior đúng trên 50 và theo type. Errors/failures giữ
  riêng; không bỏ mẫu lỗi để tăng điểm. Retrieval scorer2.2/group recall
  final canonical-visible context, @5 và fullcontext riêng.
- Paired wins/losses/ties, bootstrap CI seed cố định; không kết luận vượt baseline
  từ point estimate hoặc tự coi candidate là human-reviewed held-out gold.

## Tasks và verification

- [x] Public sampler/CLI + opt-in all types + deferred/consistent judge lineage.
- [x] RED→GREEN offline tests; focused + full rag/eval/api tests, Ruff/mypy,
  PowerShell parse; guard mutation caught và exact restore.
- [x] Freeze sample/hashes; launch reproducible stdout/stderr riêng, checkpoint
  exact pair resume, không selective rerun/best-of; báo progress <=60s.
- [x] Hoàn tất 150 raw +150 scored pairs; stop Modal hai app/inventory0.
- [x] Phân loại lỗi theo stage từ trace/source: missing context, generation,
  verifier/repair; agent đối chiếu source cho các disagreement/abstention,
  đánh dấu uncertainty, không đổi judge score hay annotation.
- [x] Report kết quả/cost/limits + runtime/source hash check + final GPU inventory.

## Kết quả 08/10/2026

MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS:150pairs/97distinct judge inputs/
73physical calls/0judge errors;15workflow errors giữ nguyên, không rerun.
Strict cả ba30/45(66,67%); type matchBook/Adaptive40/50,Hybrid38/50.
Source review70records/25cases phát hiện judge false positive068, nên không gọi
điểm tự động là human legal accuracy.195+25hashes/ZIP/publicsummary auditPASS;
Qwen/reranker0/0 ởcleanup18:45 và final18:55VN. Runtime/gold/defaults nguyên.
Variant runStatusINCOMPLETE vì workflowerrors; task đo đã hoàn tất với lỗi.
Các đề xuất sửa guard/clarification/telemetry/judge calibration chưa implement.
[Report](../docs/operations/full-answer-stratified50-20261008.md).

Commands nằm README eval và `pyproject.toml` `[tool.edu-law.verification]`.
Artifacts: `tmp/t104/sample/`, `tmp/t104/answers-v1/`, `tmp/t104/judge-v1/`.
Report: `docs/operations/full-answer-stratified50-20261008.md`.
