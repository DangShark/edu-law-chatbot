# T109F — Giữ holistic audit và phản hồi nguồn sau local FAIL

Ngày11/10/2026. **Lát orchestration/diagnostic hoàn tất; T109/C1 chưa đạt
readiness.** [ADR-0071](../decisions/0071-audit-full-context-after-local-verification-failure.md).
Không promote web/comparison, không claim cải thiện accuracy hay vượt baseline.

## Phân tích → plan → implementation

T109E có ngoại lệ trong context nhưng local review FAIL khiến verifier bỏ qua
holistic audit. Repair vì thế không biết nguồn chưa dùng, đồng thời còn nhận
application sai của local reviewer. Lát này chỉ chữa early exit và feedback,
không coi model self-report là đúng pháp lý.

Trong `CitationVerifier`, profile `isolated_rule_review=True` luôn audit toàn
context sau local output hợp schema. Local issues được giữ; holistic PASS không
thay local FAIL. Nguồn không được dẫn vẫn cần được audit phân biệt relevant với
irrelevant, không ép mọi nguồn vào đáp án. Audit báo uncovered thì private
feedback mang một EId server-owned cùng cảnh báo không tin cậy; danh sách tối đa
20 EId vẫn nằm trong issues. Ghép warning vào entry đầu để không bỏ local review
khi danh sách đã đủ80entries. Giữ900characters/entry và không public leak.

Không đổi schema/prompt/model/gold/scorer/corpus/retrieval/router/`.env`.
Legacy batch giữ fail-fast; deterministic failure không gọi model; invalid local
output dừng trước audit. Invalid audit vẫn provider error sau bounded correction,
không biến thành abstention pháp lý. Existing common verifier giữ parity giữa
các phương pháp trong cùng development profile. Default web vẫn legacy.

## Verification offline

- Independent synthetic RED trước production: **12FAIL/3PASS**; không gold IDs
  hoặc đáp án thật trong fixture. Hai test bổ sung kiểm80entries/max600-character
  local application và warning đi vào actual workflow repair, không public leak.
- Focus ban đầu28PASS; workflow toàn bộ **662PASS/8,65s**.
- Mutation bỏ nhánh audit sau local FAIL **trong bộ nhớ**, không sửa file:
  **14FAIL/3PASS**; chạy production lại **17PASS/1,92s**.
- Root: **1782PASS/1warning/119,28s**. Warning Starlette/httpx có sẵn.
  Ruff rag_engine/eval_harness PASS; mypy rag_engine/eval_harness/query_api
  **186source files PASS**. Không skip/delete test hoặc nới assertions.

Lệnh đã chạy, với `UV_CACHE_DIR` dưới tmp và `PYTHONIOENCODING=utf-8`:

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow -q -p no:cacheprovider --basetemp tmp/t109f-workflow-1
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp tmp/t109f-root-1
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

## Fixed-context live diagnostic

Freeze **trước network** ba inputs từ T109E: question/context/evidence/draft và
local request/schema/reply giữ nguyên. Local verdicts được replay **không gọi
model mới**; mỗi request/schema phải khớp chính xác saved request/schema. Chỉ
holistic audit được gọi thật qua EmpirioLabs Qwen3.5-4B, temperature0/thinkingOFF;
cap6calls cho toàn lượt, không whole-case retry, judge/Modal/finetune/ACD.
Không có expected answer hay gold claim trong prompt.

Preflight v1 dùng so sánh sai abstraction: aggregate article excerpt/own node
text của resolver không bằng selected whole-unit/heading-only evidence. V1
**NOT_RUN,0livecalls**, giữ frozen artifact. V2 không sửa evidence; dùng raw
resolver `resolve_group` theo chính `covered_node_ids` để kiểm canonical text,
rồi dùng resolver production cho verifier. Exact text và local replay đều PASS
offline trước live. Đây là lỗi diagnostic assertion, không là source corruption.

| Saved input | Local reviews replay | Audit thật | Tokens | Thời gian bước audit | Kết quả đối chiếu |
|---|---:|---:|---:|---:|---|
| `pilot-017` | 1 | 1 | 2821 | 2,346s | Phát hiện E2/Điều47(7) bị bỏ sót; giữ local FAIL |
| `general-improvement-lookup` | 3 | 1 | 12377 | 4,559s | E1–E3 covered, nguồn còn lại irrelevant; local false-rejection vẫn giữ |
| `scenario-exact-five-percent` | 2 | 1 | 2699 | 1,746s | E1/Điều47(7) chưa được phản ánh; không bổ sung căn cứ hạng đầu vào bị thiếu |

Tổng **3livecalls/17897tokens**, provider latency8,613s, reasoning0,
0provider failures, 0correction calls. Output-attempt telemetry còn ghi các
structured outputs replayed: **không** được tính chúng thành live inference.
Mọi final verification đều FAIL, không đổi thành đáp án public và **chưa chạy
live repair/full workflow/web mới**. Các thời gian này là phần audit cộng thêm,
không là tổng latency chatbot hoặc mức tăng accuracy. Giá tiền chưa đo.

## Source review và quyết định

- `pilot-017`: source E1/47(5) cho hạng đầu vào Xuất sắc tại3,70; E2/47(7)
  hạ một hạng khi học lại vượt5%. `7/120 > 5%`; đáp án saved Xuất sắc bỏ ngoại
  lệ. Audit mới đánh dấu đúng E2 relevant/not covered và warning vào private
  feedback. Nhưng local application vẫn nói học lại không ảnh hưởng. **Feedback
  được khôi phục, chưa chứng minh repair giải được xung đột này.**
- Lookup: canonical Điều28(5)/2010 nói **D trở lên**; Điều20(5)/2014 và
  Điều21(5)/2022 nói D,D+. Saved draft đúng phần được hỏi; saved local reviewer
  đọc2010thành chỉD nên false-rejection. Audit mới không đòi những nguồn dư và
  coi ba căn cứ đã covered, nhưng không được dùng holistic PASS cứu local FAIL.
  **Lỗi source interpretation/flags còn nguyên, không phải retrieval thiếu.**
- Đúng5%: source47(7) nói vượt5%, còn `6/120 = 5%`, không kích hoạt điều kiện
  học lại hạ hạng; không kỷ luật đã cho. Local review từ chối suy luận này và
  đòi source viết sẵn kết luận. Draft Giỏi còn thiếu căn cứ hạng đầu vào vì
 47(5) không selected. Audit báo47(7) chưa được phản ánh nhưng không tìm được
 47(5) ngoài context. **Tách application false-rejection, sai hạng và scan miss.**

Source review trên các đoạn canonical trong bundle được hash-bound và dữ kiện
đã cho; không là human-approved benchmark result. Không đo live local-verdict
accuracy mới vì local replies được replay. Không chạy full workflows chỉ để
thử may rủi khi positive control vẫn bị chặn sai.

## Artifacts và gate tiếp

Ignored runner `tmp/t109f-audit-diagnostic.py`; frozen v2 input
`tmp/t109f-audit-input-20261011-v2.json`, SHA256
`21e912c141930077115eecabfae556a3aed0c11fda7da57feb534b2f648ed861`.
Live records/journal/summary dưới `tmp/t109f-audit-live-20261011-v2/`;
summary SHA256 `1fc6bebc9cc284f2147de4912f85813e0c9710f9ad87fc5e9115fe0ee8948460`.
Pins của v2 source/config/saved records/gold/T109B giữ nguyên qua live/final check.
Pins source của lượt E cũ không dùng để xác nhận code mới; receipt E không sửa.

Gold300 SHA256 `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`;
T109B summary `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.
Không agent đọc/in/sửa `.env`; runner privately consumes configured credentials.
Không commit/push hoặc dọn thay đổi không liên quan.

**Tiếp T109C3-C:** freeze positive/negative rule-local controls, rà prompt/schema
để tách đọc quy tắc từ áp dụng fact và giải thích flags nhất quán; kiểm thuộc
tính khác, ngoại lệ, ngưỡng bằng và giả định đã cho trên dữ liệu tổng quát.
Không hardcode D/GPA/khoản47 hay candidate ID, ép supported=true hoặc bỏ verifier.
Nếu đổi schema/prompt, cập nhật contract và RED trước implementation; đo live
local verifier trước repair/full workflows. Scan nomination miss và clarification
vẫn blockers riêng. T109/C1/T109C3-B/C còn mở, không T116/T117 hoặc promotion.
