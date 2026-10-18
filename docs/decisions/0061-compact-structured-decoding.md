# ADR-0061 — Compact JSON structured decoding

07/10/2026 ACCEPTED serving bug fix; T102 chưa promote.

Exact planner request của T102 đã tái hiện ngoài benchmark: vLLM trả
finish_reason=length, dùng hết2048 completion tokens; 95,28% ký tự là whitespace
ngoài JSON strings. Gateway đúng khi từ chối INVALID_FINAL_JSON. Không tăng
output budget, chấp nhận JSON bị cắt hoặc đổi prompt theo gold.

Giữ pinned vLLM0.30.0/model/revision/precision/EOS/schema. Cấu hình toàn engine
`--structured-outputs-config {"backend":"xgrammar","disable_any_whitespace":true}`.
Giới hạn whitespace giữa JSON tokens, giữ nguyên whitespace trong string.
Không thêm uniqueItems (backend không hỗ trợ); ownership/duplicates vẫn kiểm
ở local strict parser. Áp dụng chung mọi workflow role, không riêng câu lỗi.

[Pinned config](https://raw.githubusercontent.com/vllm-project/vllm/v0.30.0/vllm/config/structured_outputs.py)
chỉ cho flag này với xgrammar/guidance;
[pinned compiler](https://raw.githubusercontent.com/vllm-project/vllm/v0.30.0/vllm/v1/structured_output/backend_xgrammar.py)
đưa any_whitespace=False vào cả JSON schema/object grammar.

TDD command profile, strict gateway/transport tests, sau deploy kiểm exact
failed request và const-string whitespace trước benchmark freeze mới.
T102 saved-v1/v2 giữ nguyên, aborted trước aggregate quality scores; v3 dùng
host policy mới cho cả saved/fresh. Chênh fresh so T97 là diagnostic do policy
host thay đổi; same-trace FUSED dùng để cô lập ordering. Default support DISABLED.
GPU stop/verify sau mỗi run. Không tuyên bố fix mọi schema/model error.

08/10 verification: exact failed request148tokens/PASS (cũ2048/length),
const-string whitespace PASS_EXACT_LITERAL; actual engine logs xác nhận
v0.30.0/xgrammar/disable_any_whitespace=True. Full1105tests PASS; saved/fresh
T102 complete/no provider-planner runtime errors. Support semantic/contract
invalids vẫn giữFUSED; T102 không promote. Hai GPU inventories0 sau fresh.
[Report](../operations/span-support-20261007.md).
