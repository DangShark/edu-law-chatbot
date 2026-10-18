# T102 — Span references thay model sao chép nguyên văn

08/10/2026 COMPLETE / POSITIVE_POINT_ESTIMATE_NOT_PROMOTED. User đã cho phép thử nghiệm tiếp và dùng Modal;
dừng cả GPU apps sau mỗi run bằng finally. T101 âm giữ nguyên artifacts.

## Contract khóa trước scores

Thêm opt-in `BOOKRAG_SUPPORT_MODE=SPAN_SUPPORT`, default DISABLED.
Giữ T101 REQUIREMENT_SUPPORT để so sánh; không đổi router/Hybrid/index/corpus,
scorer2.2, context36KB, evidence units, citation verifier, ACD/QLoRA/gold.
Planner chỉ nhận question và deterministic spans có IDs/offsets; trả queries
và questionSpanIds, code derive anchors/subqueries. Không fuzzy matching,
không bỏ strict schema, không regex dạng câu hỏi hoặc đáp án benchmark.
Support request riêng nhận toàn evidence qua spans bảo toàn từng ký tự, trả
evidenceId/spanIds (1-8 distinct references perunit); code kiểm ownership rồi
derive toàn quotes vào resolvedSpanQuotes. Legacy AND-unit guard nhận một
literal quote representative/unit, không mất annotations còn lại. Reuse T101
AND-group/allrequested-docs/union<=5/FUSED append guard. MISSING/invalid/error
giữ thứ tự cũ; planner invalid vẫn là ERROR có mẫu số đầy đủ.
Spans chỉ annotations, không thay retrieval/citation/scoring units. Model vẫn
phải đọc điều kiện/ngoại lệ; refs chỉ provenance, không semantic entailment.

## Thực hiện / verification

1. [x] TDD partition exact Unicode/offsets, unknown/duplicate refs, wrong owner,
   injection/extra fields, matrix/gap/>5/permutation guards; test runtime config.
2. [x] Implement module độc lập + opt-in runtime/saved CLI/launcher; giữ T101.
3. [x] Full rag/eval/query tests1105, Ruff/mypy3.12(167files), PSparse; freeze hashes.
4. [x] Saved A toàn261 contexts T97/87 grounded, same scorer/order baseline;
   durable receipts/raw outputs/dedupe, no retry/best-of. Audit ID validity,
   proof union gold coverage offline. Gold không vào prompts.
   V3 COMPLETE:174calls/0provider/0planner errors,522records/198hashes PASS;
   Book/Adaptive@5+0,383pp (1win mỗi method,CI chạm0),22invalid contexts,
   14/68applied unions thiếu gold. GPU inventories0 sau run.
5. [x] Fresh B100x3/all13N/A qua actualrouter và same-trace FUSED, để đo giảm
   lỗi contract so T101 kể cả A không tăng recall. Chỉ skip nếu source/hash
   audit hoặc provider transport fail; ghi lý do, không đổi prompts sau scores.
   COMPLETE300records/87grounded mỗi method/0runtime errors; Book90,80%,
   Adaptive91,19%,Hybrid95,40%@5. Same-trace delta+1,53pp Book/Adaptive,
   CI[-0,963;+4,789]pp;3wins/1loss.550calls; GPU inventories0 lúc01:53VN08/10.
6. [x] Report đủ denominators, conditional vs operational, comparison T97/T101,
   audits/hash/default/cleanup. Không answer/gap retrieval trong thử nghiệm này.
   [Report](../docs/operations/span-support-20261007.md); saved/fresh auditsPASS,
   fresh Windows checkpoint resume giữ33completed rows/allattempt1, no best-of.

Promotion đòi đủ87 mỗi method, zero runtime/schema/provider errors, Adaptive
paired@5>0, Book>=0, zero full losses, intact canonical evidence. Development
scores không chứng minh held-out/answer accuracy; không tự bật default.

Numeric fresh gatePASS không đồng nghĩa promotion: CI đi qua0, thấp hơnHybrid,
14/60applied proof unions thiếu gold và22invalidsupport contexts giữFUSED.
Giữ SPAN_SUPPORT/REQUIREMENT_SUPPORT defaultDISABLED; serving decoder fix giữ.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t102/pytest -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-support.ps1 -SpanReferences -OutputDir tmp/t102/saved-v3
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-support.ps1 -SpanReferences -Fresh -OutputDir tmp/t102/fresh-v3
```

Saved-v1 ABORTED_CONTRACT_AND_PROVIDER_FAILURE trước xem qualityscores:
5completed calls/1provider failure/1unfinishedSTART; one-unit/single-span wire
rejects distinct valid spans. Giữ receipts/source archives/cleanupGPU0.
Sửa generic wire thành spanIds và freeze saved-v2, không sửa theo gold scores.
Saved-v2 abort cùng planner HTTP502 trước aggregate scores. Raw-engine exact
reproduction: finish=length,2048 output tokens,95,28% chars whitespace ngoài
strings. ADR-0061 cấu hình compact xgrammar giữ budget/schema/EOS; exact live
regression trước saved-v3/fresh-v3. V1/v2 artifacts không dùng làm retry/best-of.
