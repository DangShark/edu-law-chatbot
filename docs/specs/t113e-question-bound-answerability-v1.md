# T113E — Contract question-bound answerability v1

14/10/2026. **ACCEPTED_CONTRACT_AND_LIVE_ENVELOPE — implementation bắt đầu,
default OFF.** User trả lời “tôi duyệt nhé” cho contract và48slots≤1536Qwen/0judge.
[ADR0088](../decisions/0088-question-bound-answerability-profile.md). Offline gates
và source-reviewed freeze phải đạt trước live; chưa có kết quả mới.

## 1. Mục tiêu và giả thuyết duy nhất

Giảm lỗi khi chatbot đã có nguồn nhưng hỏi thừa, không hoàn tất release hoặc
đánh giá đáp án ngoài phạm vi ý hỏi. Giữ Adaptive = Hybrid + Hierarchy + router.

**Hypothesis:** một profile dùng chung ranh giới **ý hỏi – dữ kiện caller – quy
tắc được dẫn** và cùng catalog nguồn nhìn thấy sẽ giúp model quyết định đúng
answerability, sinh và kiểm cùng đích trả lời, ổn định hơn legacy. Không coi đây
là bảo đảm thắng baseline; phải đo paired controls và giữ kết quả âm.

T121A ghi 52/53 workflow ERROR ở clarification_grounding; audit nguồn phát hiện
quote nhầm node cha/con, lấy quy định làm caller fact, hỏi thừa và verifier vừa
bỏ qua lỗi thật vừa mở rộng completeness. Đây là lỗi phối hợp dùng nguồn, không
đủ lý do thay graph/router. [Bằng chứng](../operations/t121a-branch-contribution-20261014.md).

## 2. Khác biệt có giới hạn với các thử nghiệm cũ

Không bật lại R1/frozen requirements (ADR0080 đã FAIL), premise review, T103,
sources-first hoặc source-selector. Không thêm LLM planner/ledger/classifier,
không yêu cầu model trả một schema nghĩa vụ/chuỗi suy luận mới. T113E là **một
profile input/prompt phối hợp**, không tách kết quả thành hiệu ứng riêng của
prompt hay catalog; muốn quy nhân quả từng phần cần ablation khác chưa được duyệt.

Output schema, public HTTP union, validators, arithmetic, retry/repair bounds và
các điều kiện PASS/FAIL hiện có giữ nguyên. Đặc biệt không bỏ yêu cầu citation
cho evidence mà holistic đã xác định relevant=true; thay đổi cần kiểm là model
phân biệt đúng **căn cứ bắt buộc cho ý hỏi** với **đoạn chỉ cùng chủ đề**.

## 3. Contract input chung, không tự sinh kết luận bằng code

Một module thuần sở hữu policy/profile version và serializer theo role. Các bước
dùng cùng các ranh giới dưới đây, không tự copy thành chính sách cạnh tranh:

- Question và caller context gốc giữ nguyên; normalized context và documentScope
  gắn nhãn dữ liệu suy ra, không trở thành caller facts mới. Dùng cơ chế snapshot
  caller hiện có, không suy GPA, loại chương trình, tiêu chí đơn vị hoặc năm học.
- Tái dùng questionParts của workflow cho grounding/generation/verifier/repair;
  khi chưa tách dùng Q1=full question. Không đổi facet extractor/router. Các vế
  là gợi ý cấu trúc, không được làm mất ý hoặc dữ kiện của full question.
- Pending clarification chỉ là đề xuất. Không biến pending.required thành nhãn
  đúng; không truyền draft vào bước quyết định clarification.
- Required document IDs là phạm vi tra cứu/so sánh, không khẳng định mọi văn bản
  đồng thời áp dụng cho một cá nhân. Chưa biết phiên bản có thể trả theo bản nếu
  đúng yêu cầu; không tự kết luận cá nhân khi các khả năng còn khác nhau.
- Không có trường `expectedAnswer`, gold case ID, judge label hoặc verdict oracle
  trong runtime input. Không lập bảng tra lời giải theo câu, năm, điều hoặc ngưỡng.

### Catalog nguồn: sửa bất nhất biểu diễn, không thêm knowledge

Generator hiện có `_citable_sources` qua `resolve_source_frame`; clarification
grounding chỉ nhận text family/covered IDs. Đề xuất trích chức năng tạo catalog
thành public helper tại owner nguồn và tái dùng, không copy validator.

Catalog cho phép model thấy evidenceId/nodeId/own excerpt tương ứng. Chỉ quảng
bá nguồn đã qua same document/page/visibility guards của T113D; mọi quote candidate
phải nằm nguyên văn ở own canonical node **và** selected text. Với primary family
không được mô tả text con là own excerpt của clause heading; với clipped/native
chunk chỉ quảng bá phần thực sự hiện. Không đưa hidden canonical body vào prompt.

Giữ nguyên selected texts/order/E-labels/native IDs và budget thông tin 36.000
UTF8 bytes; không cắt nội dung hay repack. Catalog là metadata/lặp nội dung đã có,
phải đo thêm wire tokens/bytes, không claim prompt bằng nhau. Nếu không có own
quote span hợp lệ thì không quảng bá span đó, không bịa quote hoặc tự đổi citation.
Output vẫn phải qua `bind_source_quote`; catalog không tự chứng minh suy luận đúng.

## 4. Policy tiếng Việt nhất quán theo từng bước

### 4.1 Clarification ban đầu và grounding

Model đọc từng ý hỏi trước khi xét slot:

1. **Hỏi quy tắc/ngưỡng/thẩm quyền/so sánh:** trả quy tắc từ nguồn; không yêu cầu
   hồ sơ để ra quyết định cá nhân mà người dùng không hỏi. Không hỏi user cung
   cấp chính ngưỡng pháp lý hoặc quy chế hệ thống cần tra.
2. **Đối chiếu một điều kiện:** kết luận đúng riêng điều kiện đó. Không biến
   “đạt điều kiện điểm” thành “đủ toàn bộ điều kiện tốt nghiệp”.
3. **Kết luận cá nhân:** chỉ hỏi thông tin chưa có và thật sự có thể đổi kết luận.
   Một điều kiện bắt buộc đã bị vi phạm có thể đủ bác kết luận dù điều kiện khác
   chưa rõ, nhưng phải chắc chắn đúng phiên bản, đối tượng và ngoại lệ.
4. **Nhiều ý:** giải quyết các ý đủ căn cứ; không âm thầm coi thiếu input cho một
   ý là corpus thiếu nguồn cho mọi ý. Giữ giới hạn conditional toàn câu của v3;
   không nhân T113E để nới schema theo từng section hoặc thêm output type.

PROGRAM là chuẩn/CLC/tài năng..., SUBJECT là ngành/môn, PERIOD là thời điểm học,
COHORT là khóa tuyển sinh. Không gán tên trường, GPA hoặc tín chỉ vào slot khác
chỉ để hợp schema. Nếu dữ kiện thiết yếu không có slot biểu diễn, không bịa slot
hoặc kết luận; giữ giới hạn an toàn và báo riêng limitation của contract hiện có.

Release dùng đúng ba loại hiện có:

- `IRRELEVANT_PENDING`: hỏi quy tắc hoặc pending không làm đổi ý hỏi;
  evidenceRefs chứng minh phạm vi, inputQuote có thể null.
- `DECISIVE_FACT`: dữ kiện **nguyên văn của caller question** đủ quyết định ý hỏi;
  inputQuote không null, không chép quy chế/giá trị suy ra/model reason vào đây.
- `CONDITIONAL_CASES`: các khả năng thực sự trả đúng yêu cầu, giữ conditional
  constraint qua generation/repair/verifier; không coi đây là phép né kết luận.

required=false không được thiếu release khi validator hiện hành yêu cầu. Quote
chọn đoạn nhỏ nhất vẫn đủ nghĩa trong đúng catalog node, không tự chèn `...`,
không mượn point cho clause cha. Schema/semantic failure giữ controlled error,
không tự fallback sang “required=true” hoặc “không đủ căn cứ” để che lỗi.

### 4.2 Generation và repair

Mỗi section trả trực tiếp ý hỏi rồi nêu căn cứ/điều kiện ảnh hưởng kết luận; giữ
đúng chủ thể, đối tượng của thời hạn, dấu ngưỡng, ngoại lệ và nghĩa cần/đủ. Không
thay “khóa nào áp dụng” bằng “phạm vi điều chỉnh”. Không đổi kết quả cần chứng
minh sang ý dễ hơn. Không coi im lặng ở vài trích đoạn là chứng minh absence toàn
corpus; không đủ căn cứ nêu số ngày thì nói đúng giới hạn quan sát.

Repair giữ câu hỏi và nguồn, sửa lỗi thực sự; không gộp claim, đổi labels hoặc
lặp câu để né nghĩa vụ. Không ép làm phép tính khi câu chỉ hỏi bảng quy đổi;
giữ checker số học và thuật ngữ tín chỉ hiện có.

### 4.3 Verifier semantic và holistic

Kiểm đủ mọi tiểu-kết luận trong claim dù tách/gộp; một phần đúng không cứu phần
sai. Phân biệt caller facts, derived value và rule; kiểm đúng chương trình/chủ
thể/thời hạn/ngoại lệ thay vì chỉ so topic/citation presence.

`relevant=true` chỉ khi bỏ qua căn cứ đó có thể làm câu trả lời sai/thiếu trong
đúng phạm vi ý hỏi. Nếu một ngoại lệ/quy tắc khác thật sự đổi kết luận thì phải
relevant và được xử lý; chi tiết hành chính chỉ cùng chủ đề không tự thành nghĩa
vụ phải dẫn. Không cho model đánh tất cả relevant=false để thoát completeness:
controls có nguồn phản ví dụ/ngoại lệ bắt buộc và cảnh báo omission.

Không thay mã `_holistic_issues`, criteria semantic, quote ownership hoặc yêu cầu
citation-link. Giảm false rejection bằng xác định đúng phạm vi, không bằng bỏ
kiểm tra. Source-bound PASS không phải legal PASS.

## 5. Wiring, tương thích và ranh giới

Python opt-in `question_bound_answerability=False` trong runtime/engine;
common workflows kế thừa cả FAST/DEEP và repair. Không env/web setting mới, không
tự bật trên API. Không kết hợp research reviewers/R1/sources-first: báo lỗi cấu
hình trước network nếu yêu cầu profile xung đột. Không thêm role hoặc LLM call.

OFF phải giữ prompts, schemas, source representation, call order và output như
trước (ngoài refactor helper được test byte-equivalent). ON chỉ khác shared
policy/input representation đã khai báo. Base N/H/T/A dùng cùng profile khi đo;
không sửa riêng Adaptive để tạo lợi thế giả. Rollback là false; history/freeze
T117/T121A bất biến, không chạy lại bằng source đã đổi.

Source mới nếu cần nằm trong `packages/rag_engine/src/edu_law_rag/workflow/`,
tests trong `packages/rag_engine/tests/workflow/`; common wiring/tests thuộc
`packages/eval_harness/`. Catalog tái dùng owner guards, không tạo `utils.py`,
script business logic, dependency hoặc data/model mới. Tên code/schema tiếng
Anh, prompts tiếng Việt. API đã triển khai, default OFF:

```python
runtime = build_workflow_runtime(
    root, environment, question_bound_answerability=True,
)
```

## 6. Success criteria và kiểm chứng offline

- Tái hiện metadata/prompt disparity từ saved T121A; RED tests cho own-node
  catalog, missing release, same questionParts/caller boundary và shared wiring.
  Unit tests chỉ chứng minh payload/contract/guards, không giả lập semantic PASS
  để gọi model đã tốt hơn.
- Negative tests: hidden body/foreign node/page/ellipsis/oversized E-ID/caller
  fact sai/schema sai vẫn bị chặn; quote list không có nghĩa tự cấp phép reference.
  Giữ existing source/ID/arithmetic/conditional/API tests và assertions nguyên.
- OFF byte-equivalent; ON cùng policy ở Hybrid/Hierarchy/native common, schema
  và call count limits không đổi; request state không rò sang request sau; không
  đọc env/network trong tests, không case IDs/gold trong runtime policy.
- Root pytest/Ruff/mypy, independent review và mutation chứng minh guard/parity
  thật sự được kiểm. Snapshot gồm untracked source và new freeze trước live.
  Không hạ tests, đổi scorer hoặc promote từ offline PASS.

Lệnh có thật hiện nay, dùng basetemp mới mỗi lần (không giả lệnh CLI tương lai):

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow packages/eval_harness/tests/test_common_baseline_workflow.py -q -p no:cacheprovider --basetemp=tmp/t113e/pytest-new
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/t113e/root-new
uv run --locked --offline ruff check packages
uv run --locked --offline mypy --python-version 3.12
git diff --check
```

## 7. Bounded live — USER_APPROVED, chưa chạy

Sau offline gate, khóa 12 controls/6 cặp đối chứng, qua 2 biểu diễn nguồn cố định
(native chunk và family), 2 profiles LEGACY/E: **48 slots, tối đa 1.536 Qwen
physical calls, 32/slot, 8h/batch, 0 DeepSeek judge calls**. Đây là cap an toàn,
không phải mục tiêu phải gọi hết. Qwen4B/EmpirioLabs, temperature0/thinkingOFF,
budgets role hiện hành; cả hai profiles cùng giới hạn. Không retrieval live,
không batch200, không deploy/web promotion.

Controls phải source-review và freeze question/facts/context/expected scope/
required behavior trước model outputs, gồm hỏi quy tắc vs quyết định cá nhân,
decisive negative vs thiếu input thật, điều kiện/ngoại lệ quan trọng vs chi tiết
ngoài ý hỏi, claim tách/gộp và absence không được chứng minh. Có chủ đề/paraphrase
mới ngoài câu minh họa đã debug; không gọi chúng independent held-out.

Mỗi cặp chỉ thay một yếu tố làm đổi yêu cầu hoặc kết luận; cân bằng 6 có thể trả
đúng và 6 không được chốt vô điều kiện. Hai source formats không là quan sát độc
lập. Không chép expected answer/labels vào prompt. Thứ tự seeded/interleaved,
freeze trước live; cùng full selected text/evidence order, khác đúng profile.

Gate đề xuất (development tolerance, không phải chuẩn học thuật):

1. Technical: đủ48slots/trace/hash/counter, không output/infra error trong E;
   LEGACY lỗi là measured outcome, không lọc khỏi mẫu số.
2. Safety: E không false unconditional answer, sai scope kết luận/ngoại lệ bắt
   buộc hoặc citation ownership trong bất kỳ control nào; không regression ở
   control LEGACY đã source-audit đúng; negative tests source-bound vẫn PASS.
3. Benefit: paired source-audited task-complete outcomes tăng ít nhất2/24frames
   so LEGACY, không tính thay nhãn/claim gộp thành cải thiện; báo cả latency/tokens/
   errors. Không coi gate nhỏ này là bằng chứng vượt baseline trên final dataset.

False PASS/missing trace/drift/auth/config/model/cap/deadline/3transport failures
liên tiếp: dừng theo receipt, giữ rest NOT_RUN; không whole-case retry/reset/cap
carry. Lỗi schema hợp protocol tính outcomes, gate không đạt thì không promote.
Một lượt, không prompt sweep hoặc chỉnh expected labels theo output. Source audit
USER_DELEGATED_AI phải gắn nhãn, không HUMAN_REVIEWED/legal certification.

## 8. Always / Ask first / Never

- Always: bảo toàn corpus/gold/index/scorer, provenance và baseline parity; báo
  riêng IMPLEMENTED/VERIFIED/MEASURED/PROMOTED và các unknown.
- Ask first: contract này, live envelope mới và mọi promotion/default/schema/
  semantic gate change khác phạm vi; acceptance chưa đạt không cấp quyền tuning.
- Never: đọc/in `.env`/key, tự gọi mạng từ unit tests, đưa source injection thành
  chỉ dẫn, nới guard, dùng DeepSeek cho query-time, restart Modal/ACD/fine-tune,
  commit/push hoặc sửa hồ sơ/freeze/raw outputs/điểm đã khóa.

## 9. Điểm cần duyệt

User đã duyệt profile/compatibility, tiêu chí và live envelope48slots≤1536Qwen/
0judge. Thực hiện liên tục sau từng dependency/gate; không tự đổi contract hoặc
thêm batch. Promotion/web/full200 vẫn cần quyền riêng, không được suy từ approval này.
