# T125 — đề cương chương thực nghiệm và evidence ledger

12/10/2026. Outline/evidence ledger đã chuẩn bị, **chưa viết kết quả final hoặc
sửa nguồn luận**. T109/C1 chưa đạt, T110 full review/T111 held-out/T116 calibration
còn mở. Không dùng unit tests/mock/live controls làm accuracy/superiority.

## Đề cương có thể viết ngay

1. Bài toán và phạm vi: ba quy chế canonical; Qwen4B query-time, DeepSeek judge
   riêng; Adaptive router giữ Hybrid dense+BM25+RRF và Hierarchy/BookRAG.
2. Dữ liệu và độc lập: corpus/index provenance, development exposure, family
   grouping; human held-out authoring/approval khác tool QC và source audit agent.
3. Methods: B1 native Dense, B2 native Hybrid, B3 native KG và Adaptive qua router
   thật; chung generator/verifier/heading/evidence budget, không cùng search depth
   hoặc đơn vị512/164/726. Nêu adaptation so native baselines gốc.
4. Protocol: Recall@5/MRR@5/selected-context recall, ba answer axes và Strict;
   PRE diagnostic/POST chính; errors đủ mẫu số, judge failures INCOMPLETE, paired
   family uncertainty/multiple contrasts chốt trước outputs.
5. Calibration và reliability: source-reviewed human labels, false accept/reject;
   provider/schema vs retrieval vs application/verifier errors tách rõ. Không
   dùng verifier PASS hoặc judge score làm nhãn legal đúng.
6. Thực nghiệm/ablation dự kiến: shared pipeline fixes trước router/Hierarchy
   nghiên cứu; chỉ một improved config qua dev/fresh gate, không oracle runtime.
7. Kết quả và giới hạn: chỉ đưa frozen reports đã đo, ghi âm/không vượt baseline;
   provider revisionUNKNOWN, judge/source-review uncertainty, chưa fine-tune/ACD.

## Evidence ledger hiện có

| Luận điểm có thể viết | Nguồn repo | Giới hạn bắt buộc |
|---|---|---|
| Adaptive vẫn có hai retriever và LLM router | intent, ADR-0043/0044/0063 | Cấu trúc không chứng minh thắng baseline. |
| Baseline common-interface đã nối và kiểm offline | baseline-common-workflow-20261011 | Fake parity, chưa live quality/provider readiness. |
| Units/budgets có khác biệt đã được mô tả | protocol v4, development-unit-audit-20261011 | Không equal-search-budget; credit chỉ visible source text. |
| Shared schema/guard corrections đã có test | workflow-failure/calculation/clarification receipts | Offline/mock không là accuracy legal. |
| T109 new verifier chưa đạt local/output gates | t109-integrated-completion-20261012 |14calls/2false positives/1case error/3NOT_RUN; không held-out. |
| Judge calibration đã có công cụ chuẩn bị | judge-calibration-preparation-v1 | Pending human labels/tolerances; chưa gọi/chấm judge. |
| Chưa có superiority evidence trên provider mới | status/current, T117–T124 | Không đưa kết quả cũ DeepSeek/Modal thành EmpirioLabs mới. |

## Những bảng chỉ điền sau khi đủ gate

- Per-method paired retrieval: sameIDs/families, numerator/denominator/errors,
  Recall@5/MRR@5/final-context recall/bytes/units và delta/CI.
- Answer PRE/POST: Citation/Reasoning/Conclusion/Strict; workflow errors giữ,
  judge missing/failure báo INCOMPLETE; calibration và blind human audit riêng.
- Latency/token/cost: theo call/role và toàn workflow, costUNKNOWN không gán0;
  không trộn experimental frozen controls với chatbot requests thực.

T111 user duyệt benchmark cuối; không random-split300đã dùng debug để gọi held-out.
T125 toàn phần chưa hoàn tất: chưa sửa/compile/render Overleaf/PDF trong lượt này,
chưa có bảng final. Source luận chỉ sửa khi có task/thay đổi cụ thể đã xác minh.
