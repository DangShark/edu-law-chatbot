# T109C — sửa defects sau smoke T109B

Ngày: 11/10/2026. Trạng thái: **OFFLINE_VERIFIED; LIVE_NOT_VERIFIED**.
Giữ [receipt T109B](provider-workflow-web-smoke-20261011.md), không thay ca lỗi
bằng kết quả chạy lại. Lượt T109C này không gọi EmpirioLabs, DeepSeek judge,
Modal hoặc dịch vụ mạng khác; không đọc/sửa `.env`.

## Phân tích và thay đổi

| Lát | Nguyên nhân/khoảng trống đã kiểm | Thay đổi tổng quát |
|---|---|---|
| A — structured output | Parser dùng cùng lỗi cho JSON/schema và section IDs sai; T109B không lưu raw output nên chưa biết chính xác pilot-008 sai trường nào. | Diagnostics phân biệt syntax `INVALID_JSON`, payload/schema `INVALID_SCHEMA`, alignment `INVALID_SCHEMA` + path `sections.questionId`. Correction nêu caller-owned ordered IDs Q1–Q4, không echo output. Giữ public error/retry contract và parser strict. |
| B1 — clarification audit | Quyết định pending/resolved nằm trong retrieval diagnostics nhưng bị mất ở full WorkflowRun. Không suy ra được conditional flag/requirements của pilot-019 từ trace cũ. | `WorkflowRun.clarification_reviews` giữ pending, context, selected evidence và validated resolved, gồm conditional flag/requirements. Giữ pending/evidence nếu grounded review lỗi; không lưu output chưa validate hoặc raw exception. |
| B2 — clarification prompt | Quy tắc cuối về trả theo trường hợp dễ bị hiểu là có thể release bất kỳ câu cá nhân nào bằng việc liệt kê điều kiện. | Một policy chung cho pre/post review: các nhánh điều kiện không tự giải quyết kết luận cá nhân khi dữ kiện quyết định còn thiếu. Vẫn release cho lookup, các khả năng người dùng hỏi, hoặc dữ kiện đã đủ quyết định ý đang hỏi. Không thêm slot, keyword gate, call hay ép giữ mọi pending. |
| C — exception/coverage | Holistic audit chỉ chạy khi nhiều claims hoặc nhiều documents; single-claim/single-document bỏ qua căn cứ chưa dẫn. Saved pilot-017 có căn cứ hạ hạng trong context nhưng chỉ dẫn căn cứ xếp hạng cơ bản, verifier PASS. | Khi có claim và còn selected evidence chưa được claim nào dẫn, chạy coverage audit hiện có. Uncited không mặc định irrelevant hoặc sai: chỉ relevant + uncovered mới FAIL, đi vào bounded repair hiện có. |

Code: `providers/diagnostics.py`; `workflow/grounded.py`, `clarification.py`,
`clarification_grounding.py`, `diagnostics.py`, `engine.py`, `verification.py`.
Không thêm package/module runtime hoặc thay ranh giới kiến trúc.

## Các ranh giới được giữ

- Adaptive vẫn có LLM router, Hybrid và Hierarchy/BookRAG; không đổi retriever,
  model embedding, index, budgets, reranker/support defaults hoặc thinking.
- Common baseline workflow dùng chính `AdaptiveWorkflow`/generator/verifier,
  nên sửa pipeline chung áp dụng cho cả B1/B2/B3 và Adaptive, không sửa riêng
  phương pháp đề xuất để so với baseline cũ. Không chỉnh scorer hay gold answers.
- Generation mặc định tối đa hai schema attempts; holistic audit vẫn tối đa
  hai schema attempts, semantic repair vẫn tối đa hai vòng. Không retry toàn case.
- Bản nháp không có claim giữ semantic answerability boundary/repair hiện có;
  không kích hoạt audit mới chỉ vì không có citation. Một claim/một evidence đã
  dẫn vẫn giữ một semantic verification call nếu không có trigger cũ khác.
- Private review không có trong HTTP/SSE/public response hoặc application log.
  Artifact development có dữ liệu người dùng/source, chỉ lưu khi runner ghi
  private WorkflowRun dưới tmp; không commit hay dùng làm báo cáo công khai.
- `.env`, benchmark, corpus PDF, Tree/Graph/Mapping, vectors, protocol v1/v2/v3
  và T109B artifacts không sửa. Không fine-tune, ACD, fallback hay deploy.

## Verification

Dùng fake provider/nguồn tổng hợp cho tests, không network và không dùng
candidate IDs/đáp án làm runtime rule. Test-first giúp phân biệt kiểm cơ chế
với chứng minh Qwen trả lời đúng; mutation kiểm test thực sự phát hiện regression.

- A RED ban đầu: 4 FAIL/3 PASS; expanded regression 12 PASS: duplicate/missing/
  reordered Q1–Q4, valid four-part, persistent two-attempt cap, syntax/schema,
  privacy. Invert alignment condition: 9 FAIL/3 PASS; restored source hash.
- C RED sau sửa fixture metadata: 9 FAIL/2 PASS, đúng gap single-claim audit.
  Control empty-draft RED: 1 FAIL; fix giữ boundary cũ. Direct controls 12 PASS.
  Integration 4 PASS: cả hai routes và forced common-workflow boundary đều
  đưa uncovered E2 vào FAIL/repair, giữ nguyên evidence, sáu scripted calls.
  Bỏ trigger uncited: 13 FAIL/3 PASS; restored source hash.
- B1 RED: 9 FAIL vì chưa có private review; GREEN 9 PASS. Giữ exact typed
  fields qua TypeAdapter serialization, hai routes, clarify/release, failure,
  isolation và public privacy. Bỏ attachment: 9 FAIL; restored source hash.
- B2 prompt-contract RED: 2 FAIL; clarification-focused 90 PASS. Các fake
  verdict chỉ kiểm wiring/contract, **không** là điểm classification của model.
- Regression rộng đầu tiên: 4 FAIL/1414 PASS. Đã xử lý empty-draft trigger,
  giữ thông báo alignment tương thích và bổ sung holistic response vào fixture
  nhiều evidence. Không skip/xóa test hay đổi expected legal outcome.
- Root cuối: **1515 PASS, 1 warning, 93,50 giây**. Warning hiện có của
  FastAPI/Starlette TestClient với httpx; không đổi dependency trong lượt này.
- Ruff rag/eval/query_api PASS; mypy Python3.12 PASS trên **185 source files**.
- `bookrag-verify` PASS: 1513 Tree nodes, 1475 provisions, 3667 graph nodes,
  2726 semantic edges. Lệnh chỉ kiểm bundle, không rebuild/model inference.
- `git diff --check` toàn worktree còn báo blank EOF đã có ở
  `packages/eval_harness/README.md`; không chỉnh file ngoài lát này. Diff của
  các tracked files T109C được kiểm riêng.

Lệnh tái lập offline:

```powershell
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp tmp/t109c-review-new
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
uv run --locked --offline edu-law-rag bookrag-verify
```

`--offline` chỉ kiểm uv dependency resolution, không tự chặn mạng. Tests ở trên
dùng fake/MockTransport; không dùng lệnh inference/smoke có phí trong lượt này.

Dataset SHA256 vẫn
`ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Summary T109B vẫn
`4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.

Source hashes sau sửa (SHA256):

| File trong `edu_law_rag/` | SHA256 |
|---|---|
| `providers/diagnostics.py` | `de9af2adbe2e0419c35f16b9ea4db45d4f5a3bd7d9b392e7260e826fdcc66487` |
| `workflow/grounded.py` | `1ad2cf12c56412c98f05212deb36576971160bac350c2139a0036e8735df3872` |
| `workflow/verification.py` | `b1d1681bc33f6e6e04c1ad850901c34fa0a743209e78b32cea9b82bc114172c7` |
| `workflow/engine.py` | `3cdf83b55626c134a63ba9dd110063afb188180dba7706476f2b255fc63aaffc` |
| `workflow/diagnostics.py` | `d68ed0ea0e9004d030a175d84ba8ee402c9bca50ae5914f29aee4b1b2b66e42a` |
| `workflow/clarification.py` | `ea2f6ffcc9682e4a684ddf0a5632d2f354b53e84f01325176d397e0986a5ce14` |
| `workflow/clarification_grounding.py` | `12fe6165f59640af3b44da2448c1e85261df77cca7ee4b74b3480823e2cefddf` |

## Giới hạn và bước tiếp theo

**Không kết luận pilot-008/017/019 đã được model thật sửa thành công.** A chưa
khôi phục raw output đã mất; B chỉ sửa prompt/observability, chưa có release
justification source-bound cho mọi required=false. C chỉ đóng gap trigger:
model vẫn có thể đánh sai relevant/covered, hoặc bỏ một ngoại lệ trong evidence
đã được dẫn. Coverage audit không phải chứng minh legal correctness; human
source review/calibration vẫn cần thiết.

Audit mới có thể thêm một call ở mỗi verifier invocation đủ điều kiện (tối đa
hai attempts nếu schema sai). Với initial + hai repairs, riêng phần này có thể
thêm tối đa sáu inference; không có vòng không giới hạn. Thời gian/token thực
tế sau sửa chưa đo; không hứa nhanh hơn hoặc tiết kiệm hơn. Không dùng keyword
điểm/tín chỉ để ép phép tính và tái tạo lỗi chặn nhầm T113.

Tiếp theo: freeze questions/config/shared source hashes cho một lượt live
confirmation mới; user duyệt cap trước inference. Ghi cả failures và reviews,
đối chiếu nguồn trên các ca cũ cùng các biến thể chưa dùng để sửa, không thay
T109B scores. Đo thêm calls/token/latency để quyết định trade-off; không tự
tiêu bốn calls còn lại của lượt cũ. T109/C1 vẫn mở, chưa chạy T116/T117 và chưa
có bằng chứng Adaptive vượt baseline. Protocol v3 cũ giữ immutable; lượt
comparison tương lai phải khóa code/prompt mới cho tất cả methods.
