# T117B3c1 — receipt-bound generation runner

14/10/2026. **IMPLEMENTATION_OFFLINE_COMPLETE**, không mở live200 hoặc judge.
T117B3c tổng vẫn OPEN: judge transport cap và fixed12 source/execution dependency
chưa triển khai xong. Đây là policy của phép đo, chưa phải cải tiến đáp án.

## Đã triển khai

- `v6_receipt.py`: pin đúng lock/freeze/sample và manifest/report/cases/journal/
  browser receipt/screenshot của smoke13/10; kiểm reservation và replay gate từ
  raw artifacts. Không nhận một nhãn PASS tự khai, profile v5 hoặc receipt khác.
- `v6_development.py`: evaluation overlay tách khỏi snapshot335inputs cũ; chỉ
  cho phép hai module evaluation mới và contract riêng. New authored runtime
  source ngoài allowlist hoặc đổi input/hash đều bị từ chối. Chưa tạo overlay
  production vì còn dependency execution phải hoàn thiện trước freeze cuối.
- Generation API tái dùng common/native runner và DiagnosticBudget: 200pairs,
  interleaved seed20261013, cap6400/32workflow/8h, không carried counter. Exclusive
  reservation ở protocol gốc, nên đổi output không reset hoặc retry whole batch.
  Kiểm lại receipt/runtime tại provider boundary và trước writer.
- Giữ đủ200rows khi stop, gồm ERROR/NOT_RUN; lưu PRE/POST, raw issues và saved
  judge inputs. Complete diagnostic không có nghĩa quality PASS; strictTechnical
  FAIL không bị xóa. Generation gọi0judge; qualification vẫn provisional.

Không sửa các module runtime/prompt/router/retriever/scorer/provider đang nằm
trong snapshot smoke. Không thay data/model, không đọc `.env` hay key, không
thêm dependency, không sửa frozen v5/v6 artifacts hoặc gold300.

## Verification thực tế

| Kiểm tra | Kết quả |
|---|---|
| TDD receipt | RED vì chưa có module → 11PASS, sau bổ sung cross-profile tổng12tests |
| TDD generation policy | RED vì chưa có module → fixture boundary được sửa → 14PASS |
| Focused v6 + legacy diagnostic/budget | **82PASS** |
| Root pytest | **2305PASS**, 1warning Starlette/httpx cũ, 157,85s |
| Ruff `packages apps/api` | PASS |
| Mypy bốn packages | PASS, **226source files** |
| Mutation đảo reservation guard | Test chống retry FAIL đúng dự kiến; restore đúng SHA |
| Receipt replay thật | PASS_DIAGNOSTIC_ONLY, đúng54smoke calls lịch sử,343bound inputs |
| Execution input dry preflight | PASS,346inputs = receipt/runtime + hai module + contract |
| `git diff --check` | PASS; chỉ có thông báo line-ending trên worktree sẵn có |

Mutation restore SHA-256 của `v6_development.py`:
`55b8a7ef8fe8b78858741c0bb54de7ef6aa7ef720fc5312a99c0acb9792c760c`.
Các test 200rows dùng fake provider/runtime boundary; không phải live comparison
200 và không phải 200 đáp án được chứng minh đúng.

Lệnh chạy: xem [README package](../../packages/eval_harness/README.md#t117b3c1--downstream-receipt-and-generation-policy).
Root verification:

```powershell
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/v6-downstream-root-20261014
uv run --locked --offline ruff check packages apps/api
uv run --locked --offline mypy --python-version 3.12 packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src
uv run --locked --offline python -m edu_law_eval.v6_development receipt
```

Gold300/Tree/Graphv5/mappingv5 giữ đúng SHA trong hồ sơ smoke: tương ứng
`ada60627…d8f7c`, `fd8e0d00…73e44`, `53faad83…6bf61`, `b938d407…f56c5`.
Toàn bộ335inputs cũ đã được validate lại; không suy quality từ hash integrity.

## Bước tiếp và ranh giới còn mở

B3c2: implement/journal global720DeepSeek attempts cho judge saved outputs,
đúng LEGACY/temperature0/blind/dedupe/PRE-POST; fixed12 source selection/review/
freeze và execution budgets72Qwen/24DeepSeek riêng. Không lấy reference/claim text
làm generation context. Không sửa gold300 hoặc chấm lại có chọn lọc theo điểm.

`judgeMaxCalls=720` hiện chỉ là policy trong overlay, **chưa là transport guard**.
Chỉ khi dependencies này kiểm xong mới seal production overlay một lần và mở
T117C/D theo protocol. CLI hiện chỉ receipt/freeze/validate offline, không live.
Lượt này **0new Qwen / 0DeepSeek**, production overlay/reservation đều chưa tạo.

[Contract](../specs/v6-downstream-execution-v1.md),
[approved protocol](../evaluation/empiriolabs-development-protocol-v6.md),
[smoke gốc](v6-smoke-20261013.md).
