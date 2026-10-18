# T100 — Chọn legal families theo các ý hỏi

07/10/2026. COMPLETE / NEGATIVE_SAVED, user cho phép triển khai và kiểm thử. Không dùng
reranker T98/T99. Giữ router Adaptive, ba corpus/index/embedding, gold/scorer2.2,
đơn vị family và budget36.000 UTF8 bytes; ACD/QLoRA không sửa.

## Giả thuyết và policy khóa trước scores

Selector hiện giữ atomic groups/document coverage rồi chọn theo fused RRF.
Thử FACET_COVERAGE tại bước packing, dùng thứ hạng per-subquery đã có. Đây là
rank-coverage proxy, không chứng minh đủ căn cứ pháp lý. Không thêm call/model
hoặc regex câu hỏi, không gold/reference/case ID vào selector.

Mỗi subquery riêng của planner là một facet; exclude original broad question
khi có ít nhất hai distinct planner subqueries. Một facet/trace thiếu thì dùng
FUSED nguyên bản. Utility family với facet =1/(rank+1) từ trace đã bounded.
Coverage tập = tổng max utility trên từng facet. Chọn nguyên family còn fit
budget có marginal gain lớn nhất; tie theo fused score/family ID. Reserve
document targets bằng logic nguồn hiện có; headings vẫn sau proof families.
Chỉ cập nhật proxy sau khi family thực sự được pack. Không ưu tiên ngắn chỉ
vì gain/bytes, không mở rộng toàn điều để đổi độ hạt @5. Không tune weights.

## Các lát cắt / acceptance / verification

1. [x] TDD selector: complementary facets, saturated gain, one-facet fallback,
   budget không split/counted deferred, duplicate/invalid rankings, headings,
   document balance/deterministic tie. Chế độ FUSED default giữ behavior.
2. [x] API chọn từ rankings dùng chung cho production và offline replay; trace
   policy/facet/query/selected gains. Runtime flag BOOKRAG_SELECTION_POLICY,
   cấu hình fail trước providers; T98/T99 không được bật cùng policy mới.
3. [x] Replay T97: canonical validate toàn261 contexts trước chạy; rebuild
   Original Book selection/evidence **exactly** từ full graph trace/planner/
   scope. Không replay từ context cuối đơn thuần. 87×3×2 records, Hybrid frozen,
   Adaptive dùng route thật T97. Code/source hashes; gold chỉ ở scorer.
   Báo @5/MRR/full, all-case complete coverage, bytes/per-case losses/paired CI.
   Gate trước scores: Adaptive @5 delta>0, Book delta>=0, zero per-case full
   coverage loss, zero reconstruction errors. Nếu gate âm: keep FUSED, không
   chạy fresh hoặc gap-retrieval để tìm một policy thắng.
4. [x] Conditional gate xử lý: **SKIPPED_BY_GATE**, không chạy fresh. Nếu gate đạt,
   freeze rồi chạy fresh100 câu201–300×3 qua router thật
   trên Modal Qwen (13N/A vẫn lưu). Counterfactual FUSED trên cùng fresh trace
   để tách selector khỏi planner/router changes. Cleanup cả hai GPU apps finally.
   Chỉ có bằng chứng lặp lại mới xem xét promotion; không gọi development là held-out.
5. [x] Full rag/eval/query pytest, Ruff, strict mypyPython3.12, PS parse,
   canonical/hash/budget audit, report/status/README/pyproject. Không commit/reset
   dirty tree của user. Cache/artifacts trong tmp/t100/. Test không network.

Gap-retrieval là phase sau, chưa triển khai đồng thời trong T100. Nếu phase1
không có lợi, phải báo kết quả âm; không giả định proxy là evidence sufficiency.

## Kết quả chốt

159 exact baseline reconstructions,522 paired records; Adaptive @5
89,85→86,97%, Book89,27→86,40%, Hybrid95,40% giữ nguyên. Full100%/100%/98,85%
không đổi, zero full loss;3 case giảm mỗi Book/Adaptive, không case tăng @5.
Tất cả evidence sets/bytes giữ nguyên,66 orders đổi. Gate FAIL, FUSED default,
không tuning theo case hay chạy fresh/gap để tìm kết quả thắng.1.050 tests,
Ruff/mypy163/PS parse PASS;187 hashes/522 canonical checks PASS. Hai GPU apps=0,
không model calls T100. [Báo cáo](../docs/operations/facet-evidence-selection-20261007.md).

## Verification commands

```powershell
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t100/pytest -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```
