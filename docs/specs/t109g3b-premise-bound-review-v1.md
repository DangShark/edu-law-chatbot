  # T109G3B — kiểm chứng tiền đề gắn với nguồn

Trạng thái: **APPROVED_DEVELOPMENT_ONLY**, người dùng duyệt12/10/2026.
Thuộc G3B trong [todo](../../tasks/todo.md), không thay kế hoạch T109 và không
là bằng chứng đã triển khai hoặc đạt readiness. Implementation và live gate
được theo dõi riêng trong todo; default web chưa được promote.

**Amendment12/10 — ADR-0074, user duyệt:** full review/server acceptance dưới
đây giữ nguyên, nhưng request dùng generation grammar subset không có constructs
provider đã từ chối. Không còn khẳng định wire compiler enforce toàn bộ full
schema; hai schemas được phân biệt rõ, server kiểm mọi invariants trước sử dụng.
[Compatibility contract](t109g3b-schema-transport-compatibility-v1.md).

## Mục tiêu và bằng chứng

G3 source-first đã cải thiện tra cứu, nhưng chưa qua gate. Trong hai raw replies
của `negative-mixed-rank-boundary`, reviewer tự gán hạng từ GPA dù nguồn riêng
chỉ chứa quy tắc hạ hạng; reply sau còn đổi dấu bằng thành vượt ngưỡng. Cả hai
replies invalid schema nên không có valid verdict công khai. Không tính lỗi
output thành negative-control PASS, cũng không gọi raw reply là published falsePASS.
[Receipt G3](../operations/t109-source-first-verification-20261011.md).

Hiện `verification.py` kiểm source-index ownership nhưng không chứng minh
`sourceRequirement` diễn giải đúng. Field bounds và quan hệ ba flag/reason
cũng tạo thêm failure modes. Thêm lời nhắc đơn thuần không giải quyết được cả
hai vấn đề. Đề xuất thử contract nhỏ, bắt reviewer phân biệt **quy tắc nguồn**
với **dữ kiện được cho**, thay vì viết lại nhiều đoạn diễn giải trùng nhau.

Thành công của slice là controls đủ tiền đề được chấp nhận, thiếu/sai tiền đề
được bác đúng và không có provider/schema error; không là chứng nhận pháp lý
toàn chatbot hay cam kết vượt baseline.

## Giả định và ranh giới

- Query-time vẫn Qwen3.5-4B/EmpirioLabs, temperature0/thinkingOFF. DeepSeek
  official API tiếp tục judge/data-building; slice này không gọi judge.
- Giữ router Hybrid/Hierarchy, citation/holistic/repair gates, source selection,
  corpus, encoder/index, Tree/Graph/Mapping, gold/scorer và default web.
- Chỉ development opt-in; contract cũ và tests ADR-0072 không bị sửa để làm xanh.
  Profile mới thay thế local wire format trong thí nghiệm, không auto-fallback.
- Server sở hữu **anchors**, không sở hữu tính đúng của tiền đề do LLM đề xuất.
  Không gọi danh sách tiền đề model sinh là server-verified legal obligations.
- Không thêm bảng luật, GPA, điểm chữ, điều khoản, candidate ID hoặc đáp án vào
  runtime. Các ví dụ đã dùng debug là development, không held-out.

## Input và nguồn tiền đề

Một local review vẫn nhận đúng một claim cùng nguồn riêng của claim đó.
Không thấy nguồn của claim khác hoặc nguồn chưa dẫn để cứu citation.

Server tạo catalog có kiểu `RULE` và `FACT`, index xác định theo thứ tự input:

- `RULE`: các dòng nguyên văn không rỗng của **actual cited excerpt**, giữ
  sourceIndex, evidenceId/nodeId/documentId và offsets. Giữ toàn excerpt như
  hiện có; catalog chỉ annotation, không thay bằng excerpt bị cắt. Có thể chọn
  nhiều anchors cho quy tắc nhiều dòng hoặc header + row của bảng.
- `FACT`: các dòng câu hỏi và giá trị context đã validated. Không lấy claim
  hoặc application của bản nháp làm fact; không tự bổ sung dữ kiện. Sự có mặt
  của một dòng không chứng minh phủ định/giả định trong dòng đó đã hiểu đúng.

Giữ phân biệt primary citation dùng selected text với covered-child citation
dùng resolver theo contract hiện có. Không âm thầm lấy cả điều hoặc đoạn lân
cận chưa nằm trong cited excerpt để bổ sung tiền đề.

Catalog tổng quát, không phụ thuộc câu pháp luật nào; hash/order/offsets được
kiểm xác định. Annotation phải được tính trong prompt telemetry, không tạo
retrieval credit mới. Khi chấm retrieval, evidence nguyên bản không thay đổi.

## Wire output đề xuất

Một object, không `claims:[...]` lồng thêm cho một claim. Required fields:

| Field | Contract |
|---|---|
| `premises` | 1–16 items, mỗi item có `kind`, `requirement`, `status`, `anchorIndices` |
| `kind` | `RULE` hoặc `FACT` |
| `requirement` | nhãn tiền đề ngắn 1–160 ký tự, không chép lại source paragraph |
| `status` | `SUPPORTED`, `MISSING` hoặc `CONTRADICTED` |
| `anchorIndices` | 0–16 unique integers trong catalog riêng, không ID/quote do model chép |
| `checks` | đúng bốn keys `application`, `complete`, `applicable`, `granular`, mỗi key `PASS` hoặc `FAIL` |
| `failureCodes` | unique enum array 0–8 items từ allowlist bên dưới |

Allowlist: `MISSING_PREMISE`, `WRONG_PROPERTY`, `CONTRADICTION`,
`EXCEPTION_IGNORED`, `BOUNDARY_ERROR`, `WRONG_APPLICABILITY`,
`WRONG_GRANULARITY`, `INVALID_APPLICATION`.

Không cần `sourceRequirement`, `claimRequirement`, `application` văn xuôi,
`supported` trùng lặp hoặc ba nullable reason strings. Các checks vẫn đánh giá
độc lập; không đổi tất cả FAIL chỉ vì một lỗi. Failure codes không là legal proof.

Validation bắt buộc ở cả wire schema và server:

- `SUPPORTED` cần ít nhất một anchor đúng kind; `MISSING` cần empty anchors;
  `CONTRADICTED` cần anchors cho bằng chứng mâu thuẫn. Không lấy FACT chứng minh
  quy tắc pháp lý, không lấy claim tự chứng minh fact.
- Có ít nhất một RULE premise. Claim tổng hợp phải khai báo mọi tiền đề cần
  thiết, nhưng code không giả vờ tự chứng minh danh sách đó đã đầy đủ.
- `MISSING` không là malformed output: là review FAIL hợp lệ với
  `MISSING_PREMISE`; `CONTRADICTED` cũng là FAIL hợp lệ. Không retry để đổi FAIL.
- `checks.application=PASS` chỉ hợp lệ khi tất cả premises SUPPORTED.
  `MISSING` bắt complete FAIL; checks FAIL cần code tương ứng; mọi checks PASS
  cần failureCodes empty. Contradictory envelope là output error, không sửa verdict.
- `SUPPORTED`/anchor ownership là điều kiện cần, chưa đủ cho semantic PASS.
  Reviewer vẫn phải kiểm đúng thuộc tính, điều kiện/ngoại lệ, dấu ngưỡng, phiên
  bản và áp dụng vào facts. Bảng phân loại không chứng minh quyền đăng ký.

Server map review hợp lệ về `VerificationResult` hiện có: unsupported hoặc
application FAIL giữ `UNSUPPORTED_CLAIM_n`; các checks còn lại giữ issues tương
ứng. Source indices được derive từ RULE anchors, không tự thêm citation.
Private repair feedback dùng nhãn premise/codes trong bounds hiện có, không
public raw prompts/catalog/model responses. Không cắt strings để cứu invalid output.

## Những trường hợp phải phân biệt

- Quy tắc ngoại lệ không tự cung cấp quy tắc xác định kết quả ban đầu.
- Hỏi riêng một nguyên nhân có kích hoạt hậu quả hay không không nhất thiết
  cần biết kết quả cuối cùng. Không bắt bổ sung tiền đề ngoài phạm vi claim.
- Facts/giả định được cho được dùng trực tiếp; không đòi pháp luật viết sẵn
  tình huống, nhưng không coi đạt điều kiện chính là đã loại mọi ngoại lệ.
- Đúng ngay ngưỡng khác vượt ngưỡng. Exact arithmetic hiện có vẫn chạy trước
  local review; đúng phép tính không chứng minh dùng đúng mẫu số/điều kiện.
- Tra cứu so sánh chung không thiếu khóa cá nhân; thiếu fact quyết định cho
  kết luận cá nhân phải đi clarification theo contract riêng, không tự điền.

## Bounds và lỗi

Giữ một local call/claim, tối đa hai structured attempts; correction giữ nguyên
claim/context/source/catalog và chính effective schema. Không thêm planner,
source extraction call hoặc vòng agent. Không tăng max output/thinking.

Giữ holistic audit sau local FAIL hợp schema như ADR-0071; audit PASS không cứu
local FAIL. Invalid output/deterministic/provider failures vẫn dừng trước audit.
Premise semantics sai dù schema hợp lệ phải được source audit tính là lỗi;
không dùng enum/anchor PASS làm chứng nhận pháp lý.

Rủi ro: model vẫn có thể bỏ một premise hoặc chọn anchor cùng chủ đề nhưng sai
thuộc tính; index annotation có thể tăng prompt tokens; claims nhiều tiền đề
có thể vượt bounded schema. Các lỗi đó giữ trong denominator và chặn promotion,
không nâng bounds/bỏ ca sau khi thấy kết quả. Nếu controls thất bại, cần review
thiết kế tiếp, không chọn output tốt bằng retries.

## Vị trí code dự kiến và quy ước

`packages/rag_engine/src/edu_law_rag/workflow/` giữ business logic; module
`premise_review.py` chỉ được tạo khi triển khai catalog/models/validator thật
có tests. `verification.py` giữ deterministic/local/holistic orchestration.
Runtime/common baseline wiring riêng sau contract tests; API/SSE response không
đổi. Cập nhật repository-layout khi thực sự tạo module, không placeholder.

Code/schema English, camelCase wire, frozen/extra-forbid ContractModel theo repo;
prompt Vietnamese. Kiểu ví dụ dự kiến: `PremiseStatus.SUPPORTED`,
`build_premise_catalog(cited_sources, question, context)`; không phải API đã có.

## Acceptance và verification trước G4

Independent RED tests synthetic trước production: source ownership/type/offsets,
missing-premise FAIL hợp lệ, false-positive bounds/exception/property checks,
facts/assumptions, direct cause không đòi final classification, malformed outputs,
two-attempt bounds/legacy và local FAIL không được holistic cứu.

Sau focused GREEN: runtime/common FAST/DEEP parity, mutation bỏ binding/type gate
phải bị test bắt, root/Ruff/mypy. Các sửa answer policy dùng chung mọi methods;
không thay native retriever hoặc lấy Adaptive selector cấp cho baseline.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow packages/eval_harness/tests/test_common_answer_contracts.py -q -p no:cacheprovider
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp tmp/t109g3b-root
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Sau offline mới freeze live inputs/hashes/schema/code/call budget. Giữ cả bảy
G3 controls, gồm bốn NOT_RUN cũ, cộng synthetic assumptions/permissions control.
Expected labels không đưa vào prompt. Tối đa40 calls cho fixed-context gate;
không whole-case retry, giữ journal/token/latency và NOT_RUN khi provider lỗi.
Gate yêu cầu **mọi positive/negative control đúng verdict và local claim checks,
không output/provider error**, nguồn audited; không chỉ overall FAIL nhờ holistic.

G4 full workflow/web-SSE chỉ sau gate đạt; source nomination, repair và grounded
clarification vẫn có acceptance riêng. Không đóng T109/C1 bằng slice này.

## Quyết định đã duyệt

Người dùng duyệt thử contract premise-bound development-only thay local
source-first wire format trong thí nghiệm; không thay default. ADR-0073 ghi
quyết định; các slices B1/B2/B3 trong todo tách implementation khỏi readiness.
