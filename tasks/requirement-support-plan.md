# T101 — Requirements planner và kiểm support theo nhóm căn cứ

07/10/2026, COMPLETE / NEGATIVE_FRESH_OPERATIONAL; không promote.
User yêu cầu triển khai hướng tiếp sau T100.
Giữ Adaptive/router/Hybrid/BookRAG, corpus/index/scorer2.2/budget36KB/QLoRA/ACD.
Thực hiện incremental/TDD; dirty tree giữ nguyên, không commit/reset.

## Policy khóa trước scores

`BOOKRAG_SUPPORT_MODE=DISABLED` mặc định, `REQUIREMENT_SUPPORT` opt-in.
Không dùng T98/T99/T100 cùng mode mới. Planner question-only tạo1–4 yêu cầu
tìm quy định, tách khỏi tính toán/tổng hợp kết luận; mỗi requirement gắn một
anchor nguyên văn câu hỏi, query giữ dữ kiện/phạm vi; thêm vào schema planner
hiện tại qua subclass, không đổi legacy. Không benchmark ID/answer vào runtime.

Wire draft có category/entities/requirements **duy nhất**; subqueries được
derive xác định từ requirement.query sau validation. Không yêu cầu LLM xuất
hai danh sách paraphrase rồi ép equality. Saved-v1 abort do lỗi contract này,
3 completedplanner calls/1 unfinished,0support calls, chưa có quality scores.
Giữ receipts/cleanup; saved-v2 là lần đo với contract đã sửa, không best-of.

Support call riêng nhận question, requirements và toàn bộ selected evidence
trong36KB. Mỗi requirement × requested document phải có assessment SUPPORTED
hoặc MISSING; SUPPORTED cần nhóm AND evidence IDs + quotes nguyên văn, và
qualificationsChecked=true. Kiểm local ID/document/quote/duplicate/shape.
Quote tồn tại chỉ chứng minh provenance, không bảo đảm legal entailment; status
do model đề xuất, không dùng để bỏ citation verifier hoặc tuyên bố chắc chắn.

Chỉ khi tất cả assessments hợp lệ/SUPPORTED và union proofs≤5 units thì đưa
nguyên nhóm proof lên trước, theo thứ tự FUSED cũ; append toàn bộ phần còn lại.
Không relevance score, không greedy rank proxy, không truncate/bỏ evidence.
Nếu thiếu/invalid/>5/error giữ nguyên thứ tự với diagnostic. Gap được ghi lại,
**chưa gọi thêm retrieval** khi chưa kiểm chứng audit này; thiếu quote không đủ
để kết luận corpus thiếu. Đây vẫn là thay đổi thứ tự, không che giấu dưới tên mới.

## Slices / gates

1. [x] TDD schema/question anchors, dependencies AND, duplicate/unknown IDs,
   wrong document/quote, >5/gap fallback, permutation/source preservation.
2. [x] Runtime planner/support opt-in, provider SUPPORT riêng4096tokens,
   PLANNER2048 ở thí nghiệm; invalid config trước network, trace/telemetry.
3. [x] Freeze saved T97 all261 contexts, exact canonical audit. Live Qwen
   requirements question-only + support cho159Book-routed contexts; dedupe
   exact role prompts/schema/model/settings, durable START/FINISH, không
   best-of/retry theo score. Hybrid frozen102. Chấm87×3×2=522records;13N/A
   không đổi và không suy accuracy. Saved A giữ retrieval/router cũ, chưa đo
   ảnh hưởng query mới. Gold chỉ ở scorer, không input model.
4. [x] Gate: Adaptive@5 delta>0, Bookdelta>=0, zero full loss, zero physical
   errors, all261 canonical/evidence-set checks. Nếu âm giữ defaultDISABLED,
   skip fresh/gap/answer, không sửa prompt sau scores để tìm kết quả thắng.
   Nếu dương freeze fresh100×3 qua actualrouter với planner mới, rồi so
   same-trace baseline; chỉ promote khi lặp lại gain và no full loss.
5. [x] Full rag/eval/query tests/Ruff/mypy3.12, mutation guard, PSparse,
   hashes/gold/canonical audits; finally stopQwen+reranker, verifyzero.
   Report/status/README/layout/pyproject. Gold300 làdevelopment, khôngheld-out.

Saved A complete:Adaptive+0,38pp/Book+0,96pp@5,0full loss/physical error;
522canonical records/261intact sets PASS. Numeric gatePASS; CI chạm0,
6/19APPLIED unions incompletegold,32contextplanner errors vẫn cần fresh B.
Fresh B complete100×3 với13N/A, same-trace FUSED counterfactual;32runtime errors
(Book17/Adaptive15) làm gatefail, không bù bằng savedcontext.300canonical/
same-trace set audits PASS,190manifest+3sidecar hashes PASS.1.074tests/
Ruff/mypy166/PSparse PASS; Qwen+reranker inventories[] saucleanup17:42VN.
Prompts/policy giữ nguyên. Gap retrieval/answerSKIPPED_BY_GATE; defaultDISABLED.
[Kết quả và giới hạn](../docs/operations/requirement-support-20261007.md).

## Verification

```powershell
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t101/pytest -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-support.ps1 -Fresh -OutputDir tmp/t101/fresh-v1
```
