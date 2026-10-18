# T84 — Cải tiến Adaptive theo độ đầy đủ căn cứ

Ngày 04/10/2026. Người dùng yêu cầu phân tích lại và triển khai cải tiến để trả
lời đúng, có căn cứ, hướng tới vượt baseline. Không biến mục tiêu thành cam kết
điểm hoặc tune theo đáp án; pilot đã dùng debug tiếp tục là development.

## Nguyên nhân và luồng đích

[Audit T83](../docs/operations/retrieval-hybrid-gap-diagnosis-20261004.md): scorer
false negatives; clarification chặn rule lookup; độ hạt/thứ tự top-5 khác nhau;
budget BookRAG bị metadata chiếm; family bị cắt tùy ý.

Question/context → nhận biết tra cứu quy định/xét riêng điều kiện → clarification
nếu thực sự thiếu dữ kiện → LLM router → nhánh đã chọn → candidate lookup theo
question/subqueries và scope → ranking nhóm căn cứ → atomic packing với budget
text chung → structural/document checks và bounded escalation → generator →
verifier/citation. Runtime không nhận gold hoặc referenceAnswer.

## Acceptance và các lát cắt

1. [x] A: tests RED → metric `2.2-fragment-visible-context`: kiểm mọi fragment
   của covered child ở cả top-5/toàn context; thiếu fragment không credit.
   Chấm lại context T82/T83, giữ artifact gốc bất biến.
2. [x] B: tests RED → clarification theo phạm vi câu hỏi; giữ gate cho áp dụng
   toàn hồ sơ. Schema theo role và normalized fallback diagnostics.
3. [x] C: tests RED → BookRAG full-family atomic packing, không top-4 POINT/
   partial proof; budget UTF-8 text 36.000 giống Hybrid, provenance giữ riêng.
   Grouped evidence giữ nguồn; relevance trước support structure. Lexical
   candidate bổ sung trên cùng Tree/Graph, không gọi Hybrid thường trực.
4. [x] D: suite/lint/types + live question-only Hybrid-only/BookRAG-only/Adaptive
   trên 181 grounded, cùng scorer, không loại clarification/error. Capture
   plan/family ranks/selection/fallback, paired regressions, context và tokens.
   Answer/citation smoke riêng; GPU dừng/zero sau live verification.
5. [x] E: live smoke có đủ căn cứ hai văn bản nhưng generator thiếu citation
   một bản. Thêm typed document coverage trong internal wire, local validation
   và feedback cụ thể; giữ genuine insufficiency/verifier/public response.
   Thử offline trong staging, chỉ áp dụng sau khi frozen retrieval run hoàn tất.
   Đã áp dụng sau audit 543 records; phát hiện và sửa order/bounds của indices
   qua tests RED → GREEN, giữ strict uniqueness local. 4/4 smoke cuối PASS.

Giữ router hai nhánh, corpus/index/embedding/Qwen pinned, GENERAL refusal,
verifier và QLoRA/ACD deferred. Không hardcode caseId/legal threshold, không
đổi labels, không ghép kết quả tốt nhất từ hai nhánh. Nếu chưa vượt baseline,
báo trung thực. Kết luận thắng cuối cần held-out reviewed và answer evaluation.

## Verification

```powershell
New-Item -ItemType Directory -Force tmp/t84 | Out-Null
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t84/pytest -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1 -OutputDir tmp/t84/retrieval-current -IncludeHybrid
```

Status: COMPLETE_WITH_LIMITATIONS. Giữ thay đổi trước task, không commit gộp/reset. Artifact
sinh tự động chỉ ở tmp/t84; không đọc .env hoặc log credentials/raw lỗi provider.

Checkpoint: 884 tests PASS; Ruff PASS; mypy 145 files PASS. Chấm lại artifact
trước bằng 2.2 (bỏ empty source lines): BookRAG 0,936234; Adaptive 0,927486; Hybrid 0,947744
finalContextRecall. Số này thay bảng 2.1 cho so sánh trước/sau T84. Run live ba
variant đủ 181 câu: Book 0,987339, Adaptive qua router 0,979052, Hybrid 0,947744.
Audit 543 scores/context/stages, 168 hashes khớp; Hybrid context không đổi.
Artifact đã đóng: `tmp/t84/retrieval-improved-v2-20261004/`; command trên dùng
folder mới cho code hiện tại, không resume run cũ sau thay generation module.
Answer smoke cuối 4/4 ANSWER/verifier PASS, một generation call mỗi câu; cảnh
báo 2014/2022 đã có đủ citation. GPU đã dừng graceful, container list `[]`.
[Báo cáo và lỗi còn lại](../docs/operations/evidence-first-adaptive-improvement-20261004.md).
Giới hạn nghiên cứu: 6 câu Adaptive chưa đủ mọi nhóm, 4 router misses; chưa
có semantic facet sufficiency gate, held-out/Graph comparison/full answer eval.
