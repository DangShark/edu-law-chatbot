# T103 — Kiểm chứng coverage trước khi chọn tập căn cứ

08/10/2026 COMPLETE / NEGATIVE_VERIFIER_CALIBRATION. User yêu cầu plan rồi thực hiện sau T102.
Áp dụng planning / incremental implementation / TDD; không ghi đè task khác.

## Mục tiêu và ranh giới

Đo Qwen3.5-4B có nhận ra một nhóm căn cứ THIẾU phần cần trả lời không trước
khi thêm selector/gap retrieval. Giữ router Hybrid/BookRAG, 3 corpus logical
documents, index, scorer2.2, canonical evidence units, citation verifier,
QLoRA/ACD và default FUSED. Không model mới, không web corpus, không thêm
regex câu hỏi hoặc gold lookup. Thay đổi chỉ development, default không bật.

## Contract và gate khóa trước model output

Calibration gồm12 requirements đối chiếu Markdown nguồn (4 mỗi document),
mỗi requirement4 controlled bundles: đầy đủ, đầy đủ có distractor, thiếu một
phần, thiếu phần còn lại. Tổng48:24 positive/24 negative. Chỉ dùng nguyên văn
source excerpts với offsets/hash/page/provenance; không viết lại nội dung luật.
Câu hỏi/requirement không chứa answer key. Labels/required source IDs chỉ ở
eval, không đưa vào prompt. Các bundles là controlled ablation của excerpts,
không phải runtime evidence units hoặc một benchmark retrieval mới.
Nếu passage Markdown nghi ngờ, kiểm PDF trước khi khóa dataset.
Review state SOURCE_CHECKED_BY_AGENT / NOT_HUMAN_REVIEWED, không gọi gold.

Một request độc lập cho một requirement + bundle; không hỏi vừa chọn top5 vừa
tự xác nhận đủ. Model phải chỉ rõ span refs theo phạm vi văn bản, vấn đề cần
trả lời và điều kiện/ngoại lệ. Strict schema/ownership/duplicate/empty-proof
guards; IDs chỉ provenance, không tự chứng minh semantics. Chấm raw decision
và effective validated decision riêng. UNCERTAIN/PARTIAL không coi SUPPORTED.

Gate calibration:48/48 completed, zero provider/schema errors, zero false
SUPPORTED trên24 negatives, >=22/24 positives correctly SUPPORTED; không
tune prompt/budget hoặc retry theo kết quả. Báo confidence intervals/sample
limits; PASS chỉ cho bước thử nghiệm sau, không chứng minh reliability thực tế.
Freeze source/model/settings/code/data trước calls; START/FINISH durable receipts,
resume exact inputs only, unfinished START fail closed. Output dưới tmp/t103/.
Modal authorized; launcher finally stop/verify Qwen+reranker kể cả gateFAIL.

## Các bước / dependencies / verification

1. [x] Curate48 controlled bundles từ nguồn, provenance source-integrity preflight;
   inspect all selected excerpts, khóa labels/rationale và review status.
   Dataset docs/evaluation/coverage-calibration-v1.json;33distinct excerpts,
   3Markdown+3canonical hashes, offsets/pages/article metadata. Canonical2022
   page38 visually inspected để xác nhận điều kiện nghỉ học; OCR typo giữ nguyên.
2. [x] TDD verifier API strict spans/shape/scope/missing/unknown refs/injection
   boundaries + calibration scorer/source guard/durable resume; không network
   unit tests. CLI chỉ gọi public package API. Full RAG/eval/API tests, Ruff,
   mypy3.12 và PSparse trước live. Dependencies:1.
   1129tests/Ruff/mypy170/PSparse PASS; gate mutation CAUGHT và source bytes
   restored exact.8calibration tests PASS sau restore.24newtests tổng.
3. [x] Chạy48 calls calibration Qwen riêng; audit receipts/hash/source/outcomes,
   ghi false-support/sensitivity/cost và gate. Dependencies:1–2.
   COMPLETE48calls/48READY/0errors; falseSUPPORTED6/24 (25%), true complete
   supported22/24 (91,67%).GateFAIL;184hashes/48receipts/source auditPASS,
   40.674tokens. Không đổi prompts/labels/budget hoặc retry sau kết quả.
4. [x] SKIPPED_BY_VERIFIER_GATE. CONDITIONAL: nếu3 PASS, implement deterministic <=5-unit set selection
   từ verified AND support alternatives, full units giữ nguyên, append mọi
   units còn lại; unknown/gap giữ FUSED. Test tổ hợp/coverage/tie/bounded search.
   Đo saved + fresh100x3 theo router, cùng frozen budget/scorer, CI và per-case
   gains/losses. Nếu3 FAIL, ghi SKIPPED_BY_VERIFIER_GATE, không chi benchmark.
5. [x] SKIPPED_BY_VERIFIER_GATE. CONDITIONAL: nếu selector coverage/operational gate đạt, thử bounded
   gap retrieval trong nhánh được chọn, không ghép BOTH; scope/citation/source
   guards. Tách ablation chọn/bổ sung. Answer evaluation cùng budget/provider,
   báo citation correctness/abstention/token cost. Data300 là development;
   held-out mới cần human reviewed trước kết luận tổng quát. Nếu gate trước
   không đạt, skip rõ lý do, không hạ bar. Dependencies:4.
6. [x] Report/status/README/ADR/spec, giữ defaults và verification artifacts;
   dừng/verify2GPUapps0. Dependencies:3 và các conditional stages applicable.
   [Report](../docs/operations/verified-coverage-20261008.md); haiinventories0
   lúc13:08VN08/10. Không held-out/answer/retrieval benchmark mới.

Gate saved/fresh tiếp theo: đủ87grounded mỗi method/13N/A retained, no runtime
errors, Adaptive paired Recall@5>0 và Book>=0, zero full-context loss, intact
canonical evidence, kiểm false-support cases. Không bật production chỉ vì
mean tăng; CI/held-out/answer correctness còn phải đánh giá riêng.

## Lệnh kiểm tra

```powershell
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t103/pytest -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-coverage.ps1 -Dataset docs/evaluation/coverage-calibration-v1.json -OutputDir tmp/t103/calibration-v1
```

Rủi ro chính: planner bỏ sót requirements; same Qwen verifier lặp lại sai lầm;
controlled negatives dễ hơn runtime; lựa5 units không đủ cho mọi câu; repeated
development scores không chứng minh vượt baseline. Kiểm feasibility nhỏ trước.
