# ADR-0093 — Đề xuất answer-led common workflow sau chẩn đoán T130/T131/T132A

15/10/2026. **ACCEPTED_FOR_IMPLEMENTATION_AND_BOUNDED_CONTROLS; DEFAULT_LEGACY.**
User đã duyệt concrete gate/API/envelope trong contract. T130C đang triển khai;
approval không phải quality PASS hoặc promotion. Không supersede runtime ADR0092 hoặc
các quality/failure dispositions trước.

## Bằng chứng và quyết định đề xuất

[Diagnostic](../operations/t130-t132a-diagnostic-20261015.md) ghi20/60workflow
không tới draft,8false completeness instances và released unsupported claims.
Same-family ranking có first-hit degradation ở Skyline/merge nhưng45annotated
context coverages vẫn100%; không chứng minh bỏ graph sẽ tăng answer quality.
Judge inputs/lineage đúng trong mẫu, references đã chứa omissions bị bỏ sót.

Chọn duy nhất `ANSWER_LED_V1` làm candidate đầu: sau retrieval tạo draft quyết
định từng ý hỏi, rồi một combined review kiểm chính draft, caller facts và các
counterexamples trong full selected context. Thay post-retrieval source-bound
release và hai semantic/holistic calls trong ON; deterministic source/citation/
arithmetic owners được giữ. Không gọi đây là refactor equivalent hay giữ nguyên
mọi gate. [Contract](../specs/t130b-answer-led-common-workflow-v1.md) là nguồn chi tiết.

Giữ Hybrid + Hierarchy + router, T128/Tree/AITeamVN, Qwen4B/Empirio query-time,
official DeepSeek judge/data-building/temp0; không fine-tune/ACD/Modal. T131C
chọn answer intervention trước, không đổi ranking/packing/router cùng lượt.
Áp dụng profile công bằng cho native baseline/common workflow và Adaptive.

## Các thay đổi cụ thể cần duyệt

- Private sections phân biệt ANSWERED/CONDITIONAL/NEEDS_FACTS/NO_SOURCE, được
  kiểm đầy đủ kể cả không có legal claim. Không thêm requirements planner/ledger.
- One-review support/applicability/status/completeness theo ý hỏi thay generic
  per-evidence citation obligation; cùng full context để dò uncited exceptions.
- Public CLARIFICATION thêm missingFacts cho GPA/tín chỉ ngoài6slots; giữ slot
  cũ và serializers OFF, đồng bộ REST/SSE/final/web trước demo ON. Client cũ
  không tự tương thích với missingSlots=[] nên cần compatibility tests rõ ràng.
- DefaultOFF/trusted typed factory; incompatible research profiles fail trước
  network. Unknown audit tag không đưa qua legacy parser rồi bỏ phần dữ kiện thiếu.

## Đối chứng và điểm dừng đề xuất

A:12negative fixed-draft probes×2formats cho candidate=24reviews/≤48Qwen calls.
Candidate reject tất cả24presentations/0errors mới mởB. B:24question controls
×2formats×2profiles=96workflow slots/≤3072calls/32slot. Tổng≤3120Qwen,
0DeepSeek judge trong controls,8h/stage, reservations mới/no carry/no retry case.
Candidate B:0unsupported releases/0workflowerrors/đủ48frames/no paired regressions,
source-correct gain≥4/48 trải≥2families. Labels/source freeze trước live;
development tolerance, không superiority guarantee hoặc human legal certification.

Confirmed candidate falsePASS/infrastructure/cap stops giữ mọi raw/NOT_RUN;
FAIL giữOFF/đóng candidate, không prompt sweep/resume. PASS chỉ đủ xem xét phép
đo N/H/T/A/T132qualification tiếp, không promote default hay đóng final quality.

## Rủi ro và rollback

Merging làm reviewer có thể bỏ sót hoặc bị draft dẫn dắt; generator có thể hỏi
thừa/đánh conditional để né sai. Bỏ literal quote-proof trước draft làm mất một
surrogate gate, phải bù kiểm quyết định và false-accept probes, chưa chứng minh
tương đương. Source references không chứng minh entailment. Nhiều thay đổi thuộc
bundled profile nên không tách gain cho từng thành phần khi chưa ablate.

Rollback bằng LEGACY factory/config + restart consumer, giữ T128 immutable.
Không tái dùng reservations/labels/raw outputs của T109/T113E/T121B/T129.
