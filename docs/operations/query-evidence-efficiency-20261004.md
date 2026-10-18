# T82 — Truy vấn không chọn quy chế và hiệu quả context

**05/10 — Bộ scenario-50 v6:** [kết quả ba biến thể T85](scenario-50-retrieval-20261005.md).
Final-context recall BookRAG-only **98,67%**, Hybrid-only **98,00%**, Adaptive
qua router **64,67%**. Adaptive có 17 clarification hỏi PROGRAM và một câu
retrieval thiếu; không sửa/tuning theo bộ mới. Đủ 150 records, audit PASS,
GPU đã dừng/list `[]`. Đây là candidate retrieval, không phải answer accuracy.

**Audit hardcode/overfit:** [kết quả kiểm code và probe offline](hardcode-overfit-audit-20261004.md).
Có heuristic theo miền và nguy cơ overfit do dùng lại pilot; đã phát hiện lỗi
phủ định làm bỏ qua clarification, chưa sửa trong audit. Không coi điểm pilot
là held-out hoặc độ chính xác trả lời.

**T84: retrieval live/audit đã hoàn tất**, [nguyên nhân, luồng mới và verification](evidence-first-adaptive-improvement-20261004.md).
Đủ 181 câu mỗi biến thể, cùng scorer 2.2: **Adaptive qua router 97,91%**,
BookRAG-only 98,73%, Hybrid-only 94,77% finalContextRecall. Adaptive có 175/181
câu đủ mọi nhóm căn cứ, Hybrid 164/181; 12 câu tốt hơn Hybrid, 0 kém hơn.
Router chọn 114 Hybrid/67 BookRAG; không ép Adaptive thành Book-only. Artifact
trước được chấm lại 2.2: Hybrid 94,77%, Book 93,62%, Adaptive 92,75%. Bảng 2.1
bên dưới chỉ giữ làm lịch sử. Đây là retrieval trên pilot development chưa duyệt,
không phải tỷ lệ trả lời đúng. Generation coverage/order fix đã qua **884 tests**,
Ruff/mypy và 4/4 answer smoke PASS; B+ 30.879 total tokens/max prompt 17.041.
GPU đã dừng, container list `[]`. Còn 6 retrieval misses cần xử lý; xem báo cáo T84.

**Đính chính so sánh retrieval 04/10:** [audit Hybrid/BookRAG/Adaptive](retrieval-hybrid-gap-diagnosis-20261004.md)
phát hiện coverage wrapper T83 có substring false negatives và ngân sách hai
nhánh tính khác nhau. Cùng coverage T82, finalContextRecall lần lượt là
Hybrid-only **94,77%**, BookRAG-only **95,10%**, Adaptive **93,67%**. Các snapshot
T83 92,84% bên dưới không được so trực tiếp với bảng T82; chưa sửa runtime.

Ngày 04/10/2026. Phạm vi: sửa hai câu người dùng, giữ Adaptive Hybrid/BookRAG,
Qwen3.5-4B FP8/L4, ba văn bản, index và embedding hiện hành. ACD/QLoRA giữ nguyên
nhánh đề tài và tiếp tục deferred theo yêu cầu. [ADR-0052](../decisions/0052-query-schema-and-literal-context.md),
[plan](../../tasks/query-evidence-efficiency-plan.md).

## Bằng chứng và nguyên nhân

Hai câu với context rỗng đều trả ANSWER trong lần capture trước sửa. Vì vậy lỗi
người dùng báo chưa tái hiện ổn định; không khẳng định thiếu lựa chọn quy chế là
nguyên nhân duy nhất. T81 đã ghi nhận CLAIM_COUNT_MISMATCH và generation schema
error. Code có các điểm gây lỗi/lượt gọi thừa có thể kiểm chứng độc lập:

1. `json_object` chỉ bảo đảm JSON, không bảo đảm schema generator/verifier hoặc
   đủ một kết quả cho mỗi claim/evidence. Lỗi số claim của chính verifier bị coi
   như lỗi nội dung để generator sửa câu trả lời. Greedy generation retry lại
   cùng prompt nên không có hướng dẫn sửa cấu trúc.
2. Nhận diện regulatory lookup chưa bao phủ ký hiệu điểm/thang điểm. Câu B+
   phải qua thêm một call clarification dù có thể trả riêng theo từng quy chế.
3. Hybrid lấy candidates rộng, rồi lấp 36.000 **byte text**; giới hạn này chưa
   bao gồm metadata và bản sao excerpt con. Prompt generator B+ trước sửa dài
   93.579 ký tự/114.784 byte UTF-8. Trong 11 điều được chọn, 6 điều chứa hai bảng
   điểm ở ba quy chế; 5 điều còn lại không giúp câu đổi B+.
4. UI "Token API" cộng usage mọi request. Mỗi role vẫn có request/context riêng;
   tổng 110k token không chứng minh một call dùng 110k hoặc vượt 262.144 context.

Live biến thể C+ đã tái hiện lỗi khác: node Điều 48/2010 đúng nhưng model gắn
E1 (Điều 46) thay cho E4, nên citation validator trả PROVIDER_OUTPUT_ERROR.
Câu đăng ký học phần cũng có node Điều 23 được gắn E1 của Điều 21. Đây là
membership nhãn–node sai, không phải thiếu nguồn hay JSON syntax sai. Giữ
capture trung gian để chứng minh lỗi và thêm schema ràng buộc từng cặp hợp lệ.

Sau ràng buộc cặp, C+ vẫn có thể bị dẫn sang một node khác hợp lệ nhưng không
chứng minh kết luận; verifier LLM đã false PASS. Kiểm trực tiếp excerpt phát hiện
vấn đề này. Bổ sung thứ tự node trước nhãn và deterministic anchor gate: với
literal conversion đơn giản, claim nói ký hiệu đó thì nguồn của từng văn bản
được dẫn phải chứa chính ký hiệu. Không dùng toàn evidence để cứu citation sai.
Gate không xác nhận giá trị số; semantic verification và review độc lập vẫn cần.

## Thay đổi

- Schema riêng truyền theo ContextVar qua adapter/thread → remote client → host
  → vLLM, không sửa state dùng chung. Ràng buộc số section/claim/evidence theo
  input. Local schema/citation/semantic/arithmetic validation vẫn fail closed.
  Reference phải là cặp evidenceId–nodeId nằm trong chính evidence tương ứng;
  không chỉ là hai enum độc lập hoặc tự đổi nhãn sau khi model trả sai.
  Node được chọn trước nhãn, và literal citation thiếu anchor bị chặn trước LLM.
- Verifier sai output có một correction tại chính verifier với cùng input;
  sai tiếp là PROVIDER_OUTPUT_ERROR. Semantic FAIL thật vẫn có cơ chế sửa draft.
  Generator retry thêm hướng dẫn schema, không gửi lại nguyên prompt vô điều kiện.
- Câu tra điểm không chọn quy chế được trả theo các bản, không ép chọn bản mới.
- Hybrid FAST với câu đổi một ký hiệu điểm tường minh, ngắn và không điều kiện:
  giữ toàn điều chứa ký hiệu ở tất cả văn bản được yêu cầu. Candidates giữ cho
  audit. Câu nhiều vế/điều kiện hoặc thiếu ký hiệu ở một bản giữ context rộng.
  Không cắt giữa câu, không hardcode giá trị điểm hay referenceAnswer.
- Generator/verifier đều nhận excerpt nguyên văn của citation. Thử nghiệm span
  đã rút lại do Qwen 4B vẫn dẫn C+ sang khoản I/X/F, ngay cả khi đổi thứ tự node
  trước nhãn. Giảm lặp serialization tiếp tục là hướng nghiên cứu; không promote
  representation chưa vượt quality gate. Hiện giảm context bằng whole evidence
  selection, không cắt text hoặc yêu cầu model suy nguồn từ vị trí ký tự.
- Trace/UI tách tổng workflow, max prompt/total mỗi call và input/output từng
  call. Usage thiếu được để null, không suy token từ ký tự/byte.

Structured output dựa trên [vLLM official documentation](https://docs.vllm.ai/en/stable/features/structured_outputs/).
Schema chỉ bảo đảm cấu trúc; không thay kiểm chứng nội dung.

## Live bản cuối và verification

Captures bản cuối ở `tmp/t82/release/`, generator/verifier dùng nguyên excerpt
citation, schema ràng buộc cặp nhãn–node và anchor gate đã bật. Hai câu gốc đều context rỗng,
ANSWER, first/final verifier PASS, không repair đáp án, citation đủ ba quy chế.

| Câu hỏi | Trước sửa | Bản cuối |
| --- | --- | --- |
| Điểm nào được học cải thiện? | 35 selected / 108 candidates; 5 calls; 24.049 total tokens | 35 / 108; 5 calls; 24.086 total tokens; max prompt 10.311 |
| Điểm B+ tương ứng điểm số bao nhiêu? | 11 / 86; 5 calls; 54.588 total tokens | 6 / 86; 4 calls; 30.585 total tokens; max prompt 16.865 |

B+ giảm **43,97%** tổng token trong phép đo cùng câu. Bản cuối trả khoảng điểm
thang 10 theo cả ba bản, 3 citation canonical; trước sửa tự thêm thang 4 và 6
citation. Vì độ dài/citation câu trả lời cũng đổi, không quy toàn bộ giảm token
cho retrieval. Sáu selected articles vẫn gồm cả hai bảng điểm ở cả ba bản.
Max total thực dùng mỗi call là 17.153;
max prompt/total không phải trần cấu hình hoặc output reserve. Học cải thiện
không giảm context/token, giữ coverage rộng và thêm hướng dẫn schema.
Mẫu warm bản cuối: học cải thiện 74,815s, B+ 38,92s. Trước sửa học cải thiện
317,56s gồm cold start, B+ 63,75s warm; không dùng các mẫu này để kết luận
latency benchmark hoặc thời gian cold start đã được tối ưu.

Verification code cuối: **875 pytest PASS**, 1 StarletteDeprecationWarning;
Ruff rag_engine/apps.api/apps.modal_qwen PASS; strict mypy Python 3.12
**118 source files PASS**. Regression nhãn–node RED (KeyError thiếu anyOf) → GREEN
(10 grounded tests). Bổ sung gate anchor RED (false PASS) → GREEN; 32 focused
grounded/verifier/literal tests PASS sau assertion child excerpt. Unit tests không gọi mạng.
Web: **7 unit tests, 13 browser E2E PASS**, lint/typecheck/build PASS. Browser
dùng fake provider, không thay live smoke Qwen hoặc đánh giá pháp lý.

C+ ngoài pilot (câu hỏi thang 4) bản cuối ANSWER/first-final PASS, 4 calls,
30.479 total tokens, max prompt 16.873, 38,144s; đã đối chiếu trực tiếp các
excerpt Điều 48/2010, Điều 40/2014, Điều 43/2022 Khoản 1 đều là bảng C+ → 2,5.
Không dùng kết quả trung gian C+ false PASS làm bằng chứng chất lượng bản cuối.

Lệnh verification cuối:

```powershell
uv run --locked --offline pytest -q --basetemp=tmp/t82/explicit-excerpts-full -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine apps/api apps/modal_qwen
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src
```

`875 PASS (98,28s)` sau rút span; hai test lossless span thử nghiệm được thay
bằng hai test nguyên excerpt matched/unmatched tại generator. Không xóa test
bảo vệ production hoặc bỏ citation validation. Web chạy npm test/lint/typecheck/
build/e2e trong `apps/web`.

Kiểm vận hành cuối: `modal container list --json` trả `[]`; các port local
8000/3000/8100/3100 không còn helper lắng nghe. Giữ App/Secret/Volume và min=0;
không gọi health sau kiểm zero. Endpoint sẽ cold start lại khi người dùng hỏi.

## Protocol và artifact

Captures có question, final answer/citations/context, từng messages/output,
timing/usage; không ghi token/credential. `tmp/t82/before/` là trước sửa;
`tmp/t82/after/`, `final/`, `guard-final/`, `node-first/` là phép đo trung gian;
các thư mục này còn dùng span ở generator nên không dùng số liệu của chúng để
khẳng định bản cuối. `anchor-live/` kiểm C+ với nguyên excerpt và anchor gate;
`release/` kiểm lại hai câu gốc trên cùng code cuối.
Các artifact dưới `tmp/` ignored, không commit.

Paired offline Hybrid diagnostic chỉ score 181 câu grounded; 9 clarification và
10 insufficient-evidence không có support groups nên loại theo caseType và ghi
riêng trong manifest, không gán Recall=0/1. Dùng cùng candidates/index/encoder và cùng
36.000 byte selector trước/sau, chỉ đổi literal filter. Đây là **Hybrid forced**,
không phải full Adaptive/router hay answer accuracy; không gọi LLM/judge.
Label chỉ dùng scoring sau khi selector đã khóa, không tuning từ đáp án.
Benchmark hiện là CANDIDATE_UNREVIEWED; precision dựa trên required evidence
chưa có exhaustive relevance labels. Không tuyên bố vượt baseline từ phép đo này.

### Chẩn đoán riêng Hybrid — ép nhánh, không chạy router

**Bảng dưới chỉ đo Hybrid RAG. Không phải BookRAG-only và không phải retrieval
của Adaptive có router.** `2.1-group-recall+final-context` là phiên bản **cách
chấm metric**, không phải tên kiến trúc đã được chạy. Script T82 gọi trực tiếp
`_hybrid_retriever.retrieve`, rồi so selector trước/sau; không gọi router hay
planner BookRAG. Giữ bảng làm ablation của selector, không dùng làm điểm hệ thống.

| Metric Hybrid-only trên 181 câu grounded | Trước | Sau |
| --- | --- | --- |
| Recall@5 | 0,865562 | 0,865562 |
| MRR@5 | 0,815470 | 0,815470 |
| Final-context recall | 0,947744 | 0,947744 |
| Context precision@5 | INCOMPLETE | INCOMPLETE |

Không case nào đổi selected context trong pilot này; không diễn giải số liệu
thành cải thiện retrieval trên pilot. Hiệu quả token đo được ở câu B+ của người
dùng ngoài phép chấm này. Artifact `tmp/t82/retrieval-paired.json` giữ per-case
node IDs/scores/text bytes, excluded behavior cases và SHA-256 config/index/tree/
selector. SHA-256 benchmark:
`633ed378e2c014ad480e311983c18a1d4c0ba9475259f8a76e6f56a2b8488df8`,
kiểm lại cuối run không đổi.

### Đánh giá retrieval hệ thống — bắt buộc qua router

Theo xác nhận của người dùng ngày 04/10/2026, điểm retrieval chính phải đo
**Adaptive Hybrid + BookRAG với router thật**, theo luồng sản phẩm:

```text
question + user context
  → clarification
  → LLM router
  → Hybrid hoặc Hierarchy/BookRAG theo route thực tế
  → escalation Hybrid → Hierarchy nếu runtime yêu cầu
  → selected evidence sau scope/coverage/context budget
  → chấm retrieval trên chính selected evidence đó
```

- Mỗi câu chỉ chấm context của luồng thực sự chạy. Không ép nhánh bằng caseType,
  nhãn benchmark, số quy chế hoặc heuristic evaluator; không chạy cả hai rồi
  lấy nhánh tốt hơn. Nếu escalation xảy ra, chấm context cuối của escalation,
  đồng thời lưu initialRoute, finalRoute và lý do.
- Recall@5/MRR@5 lấy năm unit đầu của context cuối, finalContextRecall lấy toàn
  bộ context cuối như generator nhận; không chấm candidates trước selection hoặc
  tự ghép evidence từ hai nhánh. Scorer dùng cùng group anyOf/allOf và excerpt
  coverage cho cả hai nhánh.
- Chạy mọi câu qua cùng luồng. Tập 200 hiện có 181 câu expected grounded để
  chấm retrieval, 19 câu expected clarification/insufficient-evidence để báo
  behavior riêng. Nếu câu expected grounded bị router chọn GENERAL_LLM hoặc
  clarification sai và không retrieve, đó là retrieval miss trong mẫu 181,
  không được loại khỏi mẫu vì hệ thống đã chọn sai. Lỗi dịch vụ phải lưu rõ và
  khiến run chưa đủ điều kiện kết luận; không âm thầm bỏ case lỗi.
- Điểm chính là trung bình theo từng câu trên tập grounded cố định; bảng tách
  nhánh/tỷ lệ route/escalation chỉ giải thích lỗi, không thay điểm toàn hệ thống
  bằng trung bình không trọng số của hai nhánh. Route accuracy chỉ chấm khi có
  nhãn route tham chiếu được duyệt, không suy từ caseType.
- Nhãn/requiredClaims/referenceAnswer chỉ đưa vào scorer sau retrieval; không
  cấp cho router/planner hoặc dùng ép document scope. Lưu question/context,
  route trace, candidates, selected text/node IDs, latency/token và hashes để audit.

Harness `development_quality_check._run_case` hiện đã gọi public
`runtime.workflow.run(...)` và lấy `run.audit.final_evidence`, nên đi qua router
production; lệnh quality-check còn gọi generation/verifier/judge và mặc định
chỉ lấy mẫu 40. Nó **không phải script paired Hybrid T82** và chưa tạo run router
200 câu mới trong báo cáo này. Muốn đo riêng Tầng 2, cần checkpoint sau phần
retrieval dùng chung với production, không copy policy router sang evaluator.

**Cập nhật T83:** đã chạy hai biến thể trên cùng 181 grounded candidates theo
yêu cầu mới; 19 behavior cases không chạy. BookRAG-only Recall@5 0,585313,
finalContextRecall 0,950967; Adaptive qua router thật Recall@5 0,749908,
finalContextRecall snapshot wrapper substring 0,928407.
Adaptive có 112 Hybrid, 64 BookRAG, 5 clarification score 0; không lỗi dịch vụ.
[Kết quả, protocol và artifacts T83](retrieval-comparison-20261004.md).

**Đính chính sau đối chiếu Hybrid:** wrapper substring T83 trừ nhầm coverage
của khoản có source fragments xen giữa các điểm. Chấm lại cùng policy coverage
T82 trên context đã lưu: Hybrid-only 0,947744; BookRAG-only 0,950967; Adaptive
**0,936694**. Recall@5/MRR@5 không đổi; chưa sửa runtime hoặc chạy lại LLM.
112 Hybrid contexts của Adaptive giống hệt Hybrid-only. 64 lựa chọn BookRAG
đóng góp +1,6575 điểm phần trăm độ phủ, 5 clarification làm mất 2,7624 điểm.
Ngoài ra budget 36.000 của Hybrid tính text, BookRAG tính cả JSON/metadata;
BookRAG trung bình chỉ có 9.571,72 byte text trong 35.636,30 byte selected JSON.
[Chẩn đoán chi tiết và thứ tự khắc phục](retrieval-hybrid-gap-diagnosis-20261004.md).
Giữ snapshot artifact gốc; các con số này vẫn là candidate development diagnostic.

**Tại thời điểm audit T82**, chưa có run Adaptive/router 200 câu trong báo cáo này.
Không chuyển các số 0,865562/0,947744 ở bảng Hybrid thành kết quả Adaptive.
[Task đánh giá qua router](../../tasks/router-aware-retrieval-evaluation-plan.md).

## Giới hạn và hướng tiếp theo

Hierarchy cho câu học cải thiện vẫn giữ 35 evidence để bảo toàn điều kiện/ngoại
lệ; smoke ban đầu cho thấy nhiều evidence không liên quan, nên chưa thể coi
retrieval mọi loại câu đã tối ưu. Cần ablation riêng về dependency-aware packing
và stop criteria trên development set mới, giữ coverage trước khi giảm context.

Để kiểm mục tiêu so với baseline: review/khóa test set, chạy Standard/Hybrid/
Graph/Adaptive với cùng corpus, generator revision/decoding, context policy và
metric contract; báo Recall@5/MRR@5/finalContextRecall cùng answer/citation,
latency và token. Không chuyển candidate labels thành human-reviewed gold hoặc
coi LLM verifier PASS là xác nhận pháp lý độc lập.

Cold start GPU và retrieval CPU vẫn có thể chậm; không tăng min container để
đổi lấy chi phí thường trực. Host giữ min=0, max=1, idle=60s.

## Chạy lại bản mới

Khởi động lại backend đang chạy để nạp code local mới. Host schema đã deploy.
Từ repo root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Api
```

Ở terminal khác:

```powershell
cd D:\edu-law-chatbot\apps\web
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`, để trống quy chế và thử hai câu đã nêu. Xem trace
per-call để phân biệt token cộng dồn và context. Ctrl+C dừng API/web sau thử;
GPU tự scale-to-zero sau 60s không có request.
