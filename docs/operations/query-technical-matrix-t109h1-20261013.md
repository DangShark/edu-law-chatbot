# T109H1 — technical readiness matrix cho diagnostic

13/10/2026. Offline preparation COMPLETE, live readiness chưa xác nhận cho
fingerprint sau T113B. ProviderCalls0, không đọc.env. Profile đề xuất v5:
LEGACY semantic + shared arithmetic T113B, không experimental reviewer flags.

| Role | Model/provider dự kiến | maxTokens / attempts | Bằng chứng hiện có / còn thiếu |
|---|---|---|---|
| Clarification/normalization | Qwen4B EmpirioLabs |1024 /≤2 | Factory+tests; role smoke11/10 có1call, grounded context schema cần full workflow |
| Router | Qwen4B EmpirioLabs |1024 /1 | Current LLMAgent+fallback, tests; role smoke1call, actual classification cần diagnostic |
| Hierarchy planner | Qwen4B EmpirioLabs |1024 /≤2 mỗi retrieval | QueryPlanner schema+correction; role smoke1call, depth/scope cần trace |
| Generator | Qwen4B EmpirioLabs |16384 DEEP /≤2shapeattempts | Common suite parity+schema, role smoke1call; scenario application chưa đạt quality |
| Citation/local+holistic verifier | Qwen4B EmpirioLabs |16384 DEEP /≤2 mỗi step | Deterministic source/arithmetic validation và semantic JSON tests; semantics có falseaccept/reject |
| Repair | Qwen4B EmpirioLabs |≤2cycles, mỗi generation/verification bounded | Engine tests, role smoke1call; repair semantic success không được suy từ schema |
| Rerank/support | Disabled |0onlinecalls | Factory có client không có nghĩa features được bật |
| Independent judge | DeepSeekofficial deepseek-flash |2048/temp0/≤2 | Calibration chưa đạt; score provisional trong proposalv5 |

Factory/query settings cố định temperature0,thinkingfalse,webfalse; timeout240s,
transport retry0; providerrevisionUNKNOWN. Đây là intended config từ code/tests,
không đọc hoặc attestation cấu hình.env thật. Lần live phải kiểm actual settings
trước call mà không ghi key/headers. Common baseline generator làDEEP;
production web vẫn có FAST8192 theo selection và không tự có common heading
callback; web smoke diagnostic phải được tạo bằng cùng composition để so sánh.

Receipt `ROLE_SCHEMA_SMOKE_PASS`11/10 (6calls) giữ nguyên, không đủ để đóng H2:
[role report](provider-role-smoke-20261011.md). R1 chỉ cấp draft/evidence rồireview,
không chứng minh full retrieval/generation/API/SSE readiness. Capped smoke runtime
cũ có max40 và protocolT109B; không dùng nó giả một run v5 max320.

Sau T113B offline: root2146PASS (1existingwarning),127focusedPASS,
RuffPASS,mypy196PASS. Four-method test đồng nhất good-equation acceptance và
bad-equation rejection/noLLMverification; same changes ở Adaptive routes qua
shared CitationVerifier. Live gate/dataset/model quality vẫn cần receipt riêng.

H2/T115D cần reviewedv5, runtime policy enforcement và actualAPI/web/SSE smoke.
Phần còn thiếu theo [protocolv5](../evaluation/empiriolabs-development-protocol-v5.md).
