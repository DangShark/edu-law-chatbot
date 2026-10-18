# T117B3a — gate diagnostic và freeze v6

13/10/2026. **IMPLEMENTATION/OFFLINE COMPLETE; SMOKE NOT_RUN**.
User đã duyệt hướng v6 và triển khai gate/freeze theo ADR0085. Chưa dùng API,
judge, Modal, đọc `.env` hoặc mở development200 trong lát này.

## Kết quả

- Gate thuần `v6_smoke_gate.review_v6_smoke` phân biệt readiness với quality:
  giữ guarded output failures/semantic rejections/behavior mismatch như outcomes;
  không bỏ guard, xóa lỗi, đổi nhãn hoặc lấy PRE làm POST.
- Unknown/infrastructure/model/envelope/hash/lineage/parity/context/web failures
  vẫn FAIL. Cần đủ10settled slots, <=320calls/32workflow và một nonempty typed
  grounded PRE draft +selected/metric context +generation receipt mỗi method.
- Shared writer dùng additive `DiagnosticExecution` hook; mặc định gate v5 vẫn
  như cũ. Test cùng fake batch: v5 FAIL, v6 PASS_DIAGNOSTIC_ONLY, technical issues
  vẫn lưu và `qualityAcceptance=NOT_ESTABLISHED`. Đây không là live receipt.
- `v6_protocol.freeze_v6_protocol` và CLI offline pin same source/sample/scorer/
  judge, approved docs và authored runtime/data/baseline inputs trước credentials.
  `run_v6_smoke` API đã nối existing capped provider/writer và required real web
  driver; explicit live opt-in, exclusive reservation và fresh runtime validation.
  Không có execution command tự đọc key trong CLI freeze/validate.

Không sửa query-time router, Hybrid/Hierarchy, generator/verifier prompts hoặc
runtime acceptance. Không thêm mô hình/dependency. T109/T116/T118 quality OPEN;
sources-first OFF, R1 STOPPED, judge provisional. Gate v6 PASS chỉ có nghĩa
diagnostic readiness khi được chứng minh bằng live receipt, không legal accuracy.

## Freeze thực tế

Directory `tmp/t117/protocol-v6-20261013` (ignored). **335 input files** thuộc
repo chính và `D:/base_line_KLTN`; kiểm hash/source scope, không snapshot key.
Generated `apps/web/next-env.d.ts` không bị freeze; authored API/web vẫn được pin.

| Artifact | SHA-256 |
|---|---|
| protocol-manifest.json | `0e6366445e1662dcb1de30970f2be91c4dc76d175aa910708edd701af28ca7b3` |
| v6-runtime-freeze.json | `7a965cad708169ea889f5f53e7e3d1796f4a847f845ec36e4630768f2f6a1c93` |
| sample/sample.json | `3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb` |

Sample **exact byte equality** với v5-proposed-r2: same50IDs/families,
45grounded/5behavior. Common `native-common-workflow-v3`. Lock status lịch sử
PENDING_REVIEW do generic freezer không là approval; ADR0085 riêng ghi user
approval, không sửa machine lock thành human-reviewed. Actual environment/model
inference readiness chưa được kiểm bằng freeze.

`v6-smoke-reservation.json` **chưa tồn tại**; smoke NOT_RUN, physical inference0,
judge0. Không dùng counters của v5/T118 hoặc đổi output dir để retry.

## Verification

RED: missing gate/freezer modules; thêm failure trace/null wire tests bắt các
phân loại và malformed metadata lỗi trước khi sửa. GREEN: **52 focused tests**
gồm v6 +legacy v5/continuation compatibility. Final root **2279 PASS**, một
Starlette/httpx warning đã có,138,14s; Ruff packages/apps-api PASS; mypy Python3.12
bốn packages **224 source files PASS**.

Mutation đảo điều kiện missing-method draft → **6FAIL/24PASS**, restore đúng
gate module SHA `7b6ed43f072613dd932ef77e6db93a372f0d82af846147ce394eee64215104d7`.
Final root chạy sau restore; freeze tạo sau khi code đã chốt, validation PASS.
Tests không mạng, test packets/fake web không thay live API/web acceptance.

```powershell
$env:UV_CACHE_DIR='D:/edu-law-chatbot/tmp/uv-cache'
$env:PYTHONIOENCODING='utf-8'
uv run --locked --offline python -m edu_law_eval.v6_protocol validate --protocol-dir tmp/t117/protocol-v6-20261013
uv run --locked --offline pytest packages/eval_harness/tests/test_v6_protocol.py packages/eval_harness/tests/test_v6_smoke_gate.py packages/eval_harness/tests/test_diagnostic_protocol.py packages/eval_harness/tests/test_diagnostic_continuation.py -q -p no:cacheprovider --basetemp=tmp/v6-final-focused
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/v6-root-regression
```

Freeze command đã thực thi một lần, không chạy lại vào directory này:

```powershell
uv run --locked --offline python -m edu_law_eval.v6_protocol freeze --baseline-root D:/base_line_KLTN --prior tmp/t117/protocol-v5-proposed-r2 --protocol-dir tmp/t117/protocol-v6-20261013
```

Self-review: gate nằm trong eval, không copy online workflow; standalone reporting
policy không thay legacy default. Typed response/draft validation, request hash,
model and call binding/counters/web/parity checks và frozen input/source scope
tests có positive/negative controls. Không thêm dependency hoặc commit dirty tree.

## Lịch sử giữ nguyên và bước tiếp

V5 combined report vẫn SHA `cad268ab264d26acd39b78bb09e996f8a615a3dc9ffdd6dbfd98696b1cde1e56`;
T118 report vẫn SHA `c94469802b29c63581a6212c061dcd34404652fa351a52e0ba281f671cf4abd5`;
gold300 vẫn SHA `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Old freezes/manifests/raw answers không sửa. Shared eval writer có revision mới,
vì vậy phải dùng freeze v6 mới, không giả code hiện tại bằng code tại run cũ.

B3b: smoke10 mới, <=320Qwen/0judge, một slot real browser/API/SSE; giữ mọi errors,
stop và NOT_RUN. Chỉ sau exact v6 diagnostic gate đạt mới triển khai dependency
enforcement cho T117C/D; chưa có comparison200/fixed12 hoặc superiority result.
[Protocol](../evaluation/empiriolabs-development-protocol-v6.md),
[approval](../decisions/0085-approved-v6-diagnostic-gate-and-freeze.md).
