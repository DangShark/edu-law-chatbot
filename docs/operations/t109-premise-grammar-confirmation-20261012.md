# T109G3B — xác nhận grammar tương thích và gate chất lượng

Ngày: 12/10/2026. **Implementation/measurement complete; G3B NOT_PASSED,
G4 SKIPPED_BY_GATE, T109/C1 OPEN.** Đây là diagnostic phát triển, không phải
accuracy pháp lý, phê duyệt gold hay bằng chứng Adaptive vượt baseline.

## Phạm vi đã duyệt và triển khai

User duyệt tách generation grammar khỏi full server acceptance theo
[ADR-0074](../decisions/0074-premise-generation-grammar-and-server-acceptance.md)
và [contract](../specs/t109g3b-schema-transport-compatibility-v1.md).
`premise_transport_schema` gửi grammar typed tương thích, giữ required fields,
bounds, extra-forbid và source-kind/index/status bindings. Full acceptance vẫn
hiện trong prompt và được server kiểm RULE/FACT, index, uniqueness, tiền đề bắt
buộc, checks/codes/verdict. Không xóa tùy tiện keyword khỏi full schema; không
cắt nhãn, nới giới hạn, cứu local FAIL bằng holistic PASS hay thêm attempts.

Mỗi local review tối đa hai attempts; correction giữ nguyên input/catalog và
contract. Policy opt-in dùng chung; legacy/default web vẫn không đổi. Model
`qwen3-5-4b` qua EmpirioLabs, temperature 0, thinking/web search OFF. Không gọi
DeepSeek judge, Modal, full workflows hoặc web/SSE trong lượt này.

## Verification offline

- Independent RED trước production: 21 FAIL/1 PASS; GREEN: 22 PASS.
- Focused transport/premise/source-first: 124 PASS; workflow/common parity:
  814 PASS. Mutation bỏ full acceptance bị tám tests phát hiện; đã restore.
- Root: **1.921 PASS**, một warning deprecation TestClient/httpx có sẵn,
  131,31 giây; không bỏ/skipped test để đạt.
- Ruff rag_engine/eval_harness PASS; mypy rag_engine/eval_harness/query API
  PASS, 187 source files; scoped diff check PASS.

Lệnh kiểm: `uv run --locked --offline pytest -q -p no:cacheprovider
--basetemp tmp/t109g3b-transport-root`; focused tests và lệnh lint/type theo
README rag_engine. Tests không gọi mạng. Unit/schema PASS không chứng minh
model suy luận đúng.

## Live v2 — giữ nguyên tám controls

Freeze trước inference; inputs/expected local support giữ nguyên phiên v1.
Cap v2 tối đa 30 requests, tính chung 10 requests v1/transport diagnosis trong
cap 40. Không gửi expected labels cho model; không retry whole case, không
chọn output đẹp hoặc sửa prompt sau từng ca.

| Control | Kết quả | Đối chiếu local/source |
|---|---|---|
| `positive-three-version-lookup` | PASS, 4 calls | Ba local review đúng các nguồn riêng 2010/2014/2022. |
| `negative-uncited-exception` | FAIL, 2 calls | Local **PASS sai**: căn cứ hạng ban đầu không đủ chứng minh hạng cuối khi có học lại. Holistic phát hiện E2 chưa được dùng; không tính đó là local đúng. |
| `negative-mixed-rank-boundary` | FAIL, 3 calls | Local kết luận hạng **PASS sai**, chỉ nhắc lại quy tắc ngoại lệ mà chưa chứng minh kết luận. FACT label nói dưới 5% trong khi 6/120 bằng 5%. Local nguyên nhân riêng đúng; holistic phát hiện thiếu E1. |
| `positive-exact-threshold-cause` | PASS, 2 calls | Đúng phạm vi hỏi về nguyên nhân hạ hạng tại ngưỡng bằng 5%; không ép chứng minh hạng cuối ngoài câu hỏi. |
| `positive-rank-and-exception` | PROVIDER_OUTPUT_ERROR, 3 calls | Local hạng ban đầu hợp lệ; local thứ hai và correction đều có `premises[1].requirement` dài 169 ký tự, vượt 160. Không có verdict hợp lệ/audit cuối. |
| `negative-cited-exception-ignored` | NOT_RUN | Batch dừng theo protocol, không coi đạt. |
| `negative-wrong-property-source` | NOT_RUN | Batch dừng theo protocol, không coi đạt. |
| `positive-assumption-permission` | NOT_RUN | Batch dừng theo protocol, không coi đạt. |

V2: **14 requests**, 59.342 tokens (56.610 input/2.732 output), reasoning 0;
provider latency cộng dồn 41.700,989 ms. Không còn HTTP 400 trong lượt mới;
HTTP 200 không bảo đảm output hợp schema hoặc suy luận đúng. Case năm có ba
calls vì gồm một claim thành công và hai attempts của claim tiếp theo, không
phải ba retries. Chưa có chi phí dollar được tổng hợp cho lượt này.

Tổng v1/diagnosis/v2: **24/40 requests**. 16 requests chưa dùng không phải giấy
phép tuning ngẫu nhiên hay thay đổi protocol. Không chạy G4 do gate thất bại.
Bốn verdict tổng thể đã hoàn tất khớp expected nhưng vẫn có hai local false
positives, một workflow output error và ba NOT_RUN: không báo 4/4 như accuracy
hoặc readiness.

## Source audit và provenance

Audit offline kiểm toàn bộ **10 local attempts**, kể cả hai output invalid,
và bốn holistic calls; rebuilt source catalogs khớp captured catalogs.
Full schema/server acceptance đồng nhất trên observed outputs. Source ownership
đúng không chứng minh nhãn FACT đúng hay ledger liệt kê đủ tiền đề cần thiết.
Audit này do agent đối chiếu selected excerpts và canonical visual review đã
pin trước đó, **không phải human gold approval hoặc lần xem PDF mới**.

Artifacts ignored, không credentials/headers:

- Input `tmp/t109g3b-controls-input-20261012-v2.json`: SHA256
  `c16fee10c10004fa9d958a78946012e5e6be5d0023d8d9daa85e28cdabe693a5`.
- Raw calls/journal/summary: `tmp/t109g3b-controls-live-20261012-v2/`;
  summary SHA256 `d4da6af1de661a870de8c37693314b5c8e43d807e22aa654afcad115b57a728e`.
- Audit `tmp/t109g3b-source-review-20261012-v2.json`: SHA256
  `18e2deaea2ed4fb627d4ef5186d7527d179c31aeec3f1a91a3daecddca566518`.
- Historical v1 failure và keyword controls giữ nguyên trong
  [receipt trước](t109-premise-bound-review-20261012.md).

Protected pins còn nguyên: source/config/canonical PDFs/citation Tree/gold và
historical receipts. Không thay corpus, encoder/index, Graph/Tree/Mapping,
gold/scorer, judge, provider/model, thinking hay default web. Runtime đọc
credentials riêng; agent không đọc/in/sửa `.env`. Không commit/push hoặc ghi đè
thay đổi ngoài phạm vi.

## Quyết định và bước kế tiếp

Lỗi transport đã được chữa; **semantic/output readiness chưa đạt**. Giữ profile
OFF, không đóng T109/C1 hoặc chạy comparison/T116/T117 dựa vào lượt này.

B5 cần phân tích/contract trước code: local review phải kiểm chính kết luận
đích, không thay nó bằng việc nhắc lại quy tắc đúng; phân biệt caller FACT với
suy luận/ngưỡng đã tính; thiết kế nhãn tiền đề ngắn và correction chỉ rõ ràng
buộc bị vi phạm. Không hardcode điều luật/case, nới 160 ký tự, tăng attempts,
gỡ verifier hoặc bật thinking để lấy PASS. Sau approval: independent RED,
shared parity, freeze protocol mới, live/source audit mọi positive/negative
controls, giữ nguyên failures cũ. Chưa triển khai hoặc chạy B5 trong lượt này.
