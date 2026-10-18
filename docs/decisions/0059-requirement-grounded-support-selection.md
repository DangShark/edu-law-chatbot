# ADR-0059 — Requirement-grounded support selection

07/10/2026 ACCEPTED development experiment; chưa promote.
[T101](../../tasks/requirement-support-plan.md). T98/T99/T100 âm không đủ để
coi rank/relevance là proof coverage. Thử question-only requirements planner
và support groups AND có visible quotes, allrequested-documents assessments.
Giữ toàn evidence/context, chỉ ưu tiên nhóm chứng minh đầy đủ≤5 units, thứ tự
nội nhóm FUSED; không classifier/rank proxy. Local quote validation chỉ là
provenance, semantic assessment do Qwen4B chưa đảm bảo đúng pháp lý.

Mode defaultDISABLED; roleSUPPORT call riêng, không chat-history dùng chung,
no benchmark answers/IDs/regex mới. Giữ routes/corpus/index/units/scorer.
Saved exact context paired trước freshplanner; gaps diagnostic, chưa mở rộng
retrieval thiếu kiểm chứng. Không promote theo development score đơn thuần.

T101 complete07/10: savedA small numeric gain (Adaptive+0,38pp@5, CI chạm0),
fresh100×3 có32planner output errors, gateFAIL; không promote/defaultDISABLED.
Quote presence không đủ:6/19saved APPLIED unions incompletegold. Giữ kết quả
âm và strict contract; hướng span-reference contract cần thí nghiệm mới.
[Report](../operations/requirement-support-20261007.md).
