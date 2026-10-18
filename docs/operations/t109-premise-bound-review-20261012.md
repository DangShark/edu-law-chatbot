# T109G3B — premise-bound review và lỗi tương thích schema

Ngày12/10/2026. **B1/B2 đã kiểm; B3 measurement complete nhưng gate NOT_PASSED.
T109/C1 còn mở, G4 SKIPPED_BY_GATE; default web không đổi.**
User duyệt [contract v1](../specs/t109g3b-premise-bound-review-v1.md);
[ADR-0073](../decisions/0073-premise-bound-local-review-development.md).
Không gọi DeepSeek judge/Modal, không sửa corpus/gold/scorer/encoder/index hay
Tree/Graph/Mapping. Không suy legal accuracy hoặc Adaptive gain từ tests/smoke.

## B1 — code và independent tests

Module `workflow/premise_review.py` tạo RULE anchors từ own cited excerpt và
FACT anchors từ question/validated context; exact text/order/offsets, không từ
draft. Typed premise/status/check/code envelope và full wire/server validator
giữ missing-premise FAIL hợp lệ, source isolation, index/type/unique/bounds,
checks độc lập. Verifier map validated result về issues/private feedback hiện
có, giữ holistic audit sau valid local FAIL; holistic PASS không cứu local FAIL.

`premise_bound_rule_review=True` cần isolated server-owned review và không
được chọn cùng source-first. Runtime `development_premise_review=True` cần
`development_source_review=True`; defaultsFalse, không env tự bật. FAST/DEEP
và common native baseline workflows kế thừa cùng policy, không đổi retriever.

Test agent độc lập viết synthetic RED trước production:51FAIL/1PASS. Wiring
RED7FAIL/37PASS trước implementation. Final premise tests62PASS/2,55s; focused
workflow/common suite792PASS/8,47s. Case coverage: ownership, RULE/FACT không
dùng thay nhau, exact offsets/whole excerpt, missing/contradicted/independent
flags, strict indices, default legacy, deterministic0calls, correction tối đa2,
invalid-output không audit, valid localFAIL vẫn audit, primary selected excerpt
không được tự mở rộng bằng resolver và feedback bounds.

Mutation trong RAM bỏ kind binding: hai tests FACT-proves-RULE/RULE-proves-FACT
FAIL; restored callable và production-file SHA không đổi. Không gọi mạng trong
unit tests. Đây là proof contract/code, không chứng minh model hiểu đủ tiền đề.

## B2 — verification đầy đủ

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow packages/eval_harness/tests/test_common_answer_contracts.py -q -p no:cacheprovider --basetemp tmp/t109g3b-focused-final
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp tmp/t109g3b-root-final
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Final root **1899PASS/1warning/119,36s**, Ruff PASS, mypy187source files PASS;
scoped diff-check PASS. Warning có sẵn từ FastAPI/Starlette TestClient deprecation.
Lần root trước4FAIL/1895PASS do test mới ép representation `items=false` thay
`enum=[]`; Draft2020-12 chấp nhận enum rỗng. Independent agent sửa assertion
thành kiểm accepted/rejected behavior, giữ cả6tests mới. Không ghi giả rằng
enum rỗng invalid schema hoặc lấy lỗi assertion làm lỗi provider.

## B3 — frozen inputs và live

`tmp/t109g3b-controls-input-20261012-v1.json` giữ **exact seven G3 cases** từ
v3 và thêm một synthetic assumption/permission control (không thêm corpus doc).
Offline public-verifier preflight kiểm source text/metadata/deterministic shape;
fake semantic PASS chỉ fixture, không legal proof. Sources/control expectations
không lọt vào prompt ngoài chính question/context/draft/cited evidence.

Frozen call cap40, modelqwen3-5-4b/EmpirioLabs, temperature0/thinkingOFF,
web searchOFF, max2structured attempts, không whole-case retry.

| Control | Kết quả v1 |
|---|---|
| positive-three-version-lookup | PROVIDER_REQUEST_ERROR, HTTP400,1call, không model output |
| negative-uncited-exception | NOT_RUN |
| negative-mixed-rank-boundary | NOT_RUN |
| positive-exact-threshold-cause | NOT_RUN |
| positive-rank-and-exception | NOT_RUN |
| negative-cited-exception-ignored | NOT_RUN |
| negative-wrong-property-source | NOT_RUN |
| positive-assumption-permission | NOT_RUN |

Preserve first failure +7NOT_RUN; không chấm 0/0 thành PASS hoặc loại errors
khỏi denominator. Gate dùng1request/985,689ms provider latency, usage không được
trả về; không gán unknown tokens=0. Không inference output để source-audit local
semantics, nên source audit live **NOT_AVAILABLE**, không pending verdict PASS.
Historical canonical visual source audit được pin, không dùng nó thay model audit.

## Chẩn đoán lỗi transport, không thử lại whole case

9requests bổ sung chỉ diagnosis/parameter controls, tính chung cap40; không
legal evaluation, không generator/router/repair/full workflow. Một replay request
để lấy allowlisted diagnostic markers vẫn HTTP400 (không raw body/credentials).
Control mới schema đơn giản HTTP200; full G3B schema + benign short input HTTP400,
redacted provider message: “The model service rejected the request parameters”.

Fixed six-keyword transport matrix:

| Construct trong schema nhỏ | HTTP |
|---|---:|
| if/then | 200 |
| contains | 400 |
| uniqueItems | 400 |
| allOf | 200 |
| not | 200 |
| anyOf | 200 |

Root cause đã thu hẹp ở **generation-schema compatibility**, không key/network
hoặc câu pháp luật dài. Độc lập `contains`/`uniqueItems` bị từ chối trên schemas
đã thử; không khẳng định mọi schema dùng bốn constructs còn lại luôn được nhận.
Official model docs chỉ nói JSON Schema support, không ghi full keyword subset;
error docs nói HTTP400 là request rejected trước generation và không retry mù.
[Model](https://docs.empiriolabs.ai/models/qwen3-5-4b),
[Errors](https://docs.empiriolabs.ai/errors).

Tổng **10requests:5HTTP200 transport controls +5HTTP400**, không một grounded
legal review hoàn tất. Năm responses200 báo418tokens (372input/46output),
reasoning0 và costUSD0,0000181 theo usage provider. Năm400 không usage: không
gán chi phí/token0 từ suy đoán. Cost/time này không phải chi phí chatbot thực tế;
transport control PASS không là semantic/schema-v1 readiness.

## Artifacts / provenance / quyết định

Ignored runner `tmp/t109g3b-controls.py`; raw schema/prompts (không credentials),
telemetry/journal ở `tmp/t109g3b-controls-live-20261012-v1/`.
Input SHA256 `ffbff915047dbfe4c5e71928e85e3a7e0029395df0292a28139fb00a5d165036`;
summary SHA256 `1558881b01164c9920b19719e1c6338dff862a3e69078b19added9067377af80`.
Diagnostic receipts:

- schema-diagnostic-v1: `b6f29a934e838a94593c2ff781127a8d0e993fff9b27520dc2d4eb4f0814d33f`.
- simple-transport-v1: `5e154b9b32203fc34536bde0a00dc7ca7ae083d5c1426a5af1a03a1f278f8905`.
- full-schema-control-v1: `6dbc2bd8c77fe532c54e320df8d73566d89470fe3b8cc4f56e5f64a68446c12e`.
- keyword-controls-v1: `15c5c03921d4ec73123fc2a8e2d624924f0dcf6f9973a85168a09829d9acd371`.

Gold300 SHA remains `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`;
T109B summary `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.
Frozen source/config/gold/history pins intact at end. Historical source pins
do not certify newer implementation. Runtime privately consumed credentials;
agent không đọc/in/sửa `.env`, raw errors không log secrets. Không commit/push
hoặc xóa/ghi đè dirty changes ngoài phạm vi.

**G3B gate NOT_PASSED, G4 SKIPPED_BY_GATE, T109/C1 OPEN/defaultOFF.**
Chưa silently bỏ keywords vì contract user duyệt yêu cầu wire/server cùng
enforce. [Đề xuất tương thích transport](../specs/t109g3b-schema-transport-compatibility-v1.md)
tách generation grammar khỏi full acceptance ở server, giữ mọi quality gate,
nhưng thay mức ràng buộc lúc sinh nên đang chờ duyệt. Remaining cap30requests
cho version tiếp sau khi duyệt; không dùng phần dư để retry hoặc chọn output đẹp.

**Cập nhật sau quyết định này, 12/10:** user đã duyệt amendment ADR-0074;
grammar/server separation được triển khai và kiểm live v2. HTTP400 đã hết,
nhưng semantic/output gate vẫn NOT_PASSED. Phần lịch sử v1 ở trên giữ nguyên;
remaining30 là trạng thái trước v2, không phải budget hiện tại. Xem
[receipt v2](t109-premise-grammar-confirmation-20261012.md): tổng24/40requests,
hai local PASS sai, một output error và ba NOT_RUN; T109/C1 vẫn mở/defaultOFF.
