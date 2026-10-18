# ADR-0062 — Independent requirement coverage feasibility gate

08/10/2026 ACCEPTED development experiment theo user sau T102.
T102 refs/parser hợp lệ nhưng14/60applied unions thiếu annotated evidence.
T103 kiểm chứng riêng một requirement và source bundle bằng Qwen hiện có,
strict span refs/scope/gap/uncertain contract; không joint global top5 decision.
Trước selector/gap retrieval, khóa48source-checked controlled bundles và gate
false-support=0/24, sensitivity>=22/24, zero provider/schema failures.
Đây là agent-reviewed diagnostic, không human gold/held-out/legal accuracy.
Không đọc labels trong runtime; giữ defaults/router/corpus/index/scorer/units/
ACD/QLoRA. Conditional selector/bounded corrective retrieval chỉ sau gatePASS;
FAIL thì skip downstream và báo kết quả âm. Không thêm model hoặc web corpus.
[Plan](../../tasks/verified-coverage-plan.md).

Lấy cảm hứng evaluation-triggered correction từ
[CRAG](https://arxiv.org/abs/2401.15884); không triển khai nguyên bản training/
web search hoặc suy đảm bảo hiệu quả cho corpus pháp lý này.

08/10 outcome:COMPLETE/NEGATIVE_VERIFIER_CALIBRATION.48calls/0errors,
falseSUPPORTED6/24, truecomplete22/24; gateFAIL do yêu cầu false-support=0.
Selector/gap/answer/fresh100x3 SKIPPED_BY_VERIFIER_GATE.1129tests/audit184hashes
PASS; hai GPUinventories0 lúc13:08VN08/10. Không sửa thresholds/labels sau
outputs, không kết luận mọi verifier/model đều thất bại.
[Report](../operations/verified-coverage-20261008.md).
