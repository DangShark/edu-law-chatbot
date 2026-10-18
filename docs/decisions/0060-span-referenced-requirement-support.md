# ADR-0060 — Span-referenced requirement/support contract

07/10/2026 ACCEPTED development experiment, chưa promote.
[T102](../../tasks/span-support-plan.md) được user yêu cầu sau T101 có32
planner errors. Dùng deterministic whole-text spans và model-selected IDs,
derive literal anchors/quotes locally, strict schema/ownership giữ nguyên.
Opt-in SPAN_SUPPORT, default DISABLED. Giữ T101/corpus/Adaptive/router/
Hybrid/BookRAG/index/scorer/citations/budgets/ACD/QLoRA. No new models.
Refs establish provenance only; chưa bảo đảm legal sufficiency. Saved paired
và fresh all100x3 đo cả reliability và coverage, không gold trong prompts,
không best-of/retry theo scores; finally stop/verify cả hai GPU apps.

08/10 outcome: experiment COMPLETE, NOT_PROMOTED. Fresh300records/no runtime
errors; Adaptive91,19%@5(n87),Hybrid95,40%, ordering delta+1,53pp/CI đi qua0.
Proof union còn thiếu gold coverage; default DISABLED. Serving decoder thay
đồng thời nên không quy reliability gain riêng spans; no held-out/answer eval.
[Report](../operations/span-support-20261007.md).
