# T135 — Typed clarification wire, một can thiệp chung

15/10/2026. **SELECTED_FOR_OFFLINE_PROTOTYPE / EXPERIMENTAL_OFF.**
Theo hướng T135–T137 user đã chốt và yêu cầu thực hiện. Không promote hoặc
cấp envelope live trong contract này. Kiến trúc/provider/gold/scorer không đổi.

## Bằng chứng và hypothesis duy nhất

Replay chính `ClarificationAgent.resolve` của T132C: 200workflow,84grounding
workflows/141attempts,54terminal grounding errors trên20case IDs. Toàn bộ hash
input/schema/response/error khớp; 23SOURCE_CANONICAL_QUOTE,7SOURCE_QUOTE,
12DOMAIN_CALLER_FACT,12MODEL_CONSTRAINT (5kind/conditional mâu thuẫn,
7DECISIVE_FACT thiếu caller fact). Đây là nguyên nhân bị validator từ chối,
không phải chứng minh mọi pending hoặc draft tương ứng đúng pháp lý.

**Hypothesis:** một wire biểu diễn quyết định bằng một mode và tham chiếu tới
hai miền riêng (căn cứ canonical / đoạn nguyên văn người hỏi), rồi compile
qua contract cũ, giảm gánh nặng chép/ghép các field cho Qwen4B mà vẫn giữ source,
caller và release guards. Khả năng chọn mode/nguồn sai còn nguyên, phải kiểm
source-correct outcomes; giảm ERROR đơn thuần không đạt quality acceptance.

## Khác các cơ chế đã thử

- T121B chỉ thay evidence/node/quote bằng sourceRef; model vẫn tự sinh required,
  answerableConditionally, release.kind và inputQuote độc lập. Controls đã FAIL.
- T135 tái dùng catalog/materializer T121B, không viết lại source resolver. Phần
  mới là một mode suy ra các field phụ thuộc và callerRef chỉ trỏ về question.
  T136 phải có source-reference-only control cùng context để đo phần tăng thêm.
- T130C/T134 ANSWER_LED đổi cả draft/review/release flow. T135 chỉ đổi wire của
  post-retrieval clarification; generation/verifier/repair LEGACY giữ nguyên.
- Không rule engine, không thêm knowledge hoặc threshold pháp lý, không thêm
  model/reviewer/call loop. Typed references chỉ là witness vị trí, không phải
  semantic entailment hoặc legal certification.

## Wire và compile

`TypedClarificationDecision`: catalogId; mode; question(nullable); requirements
(slot/sourceRef/reason,≤6); sourceRefs(≤3); callerRef(nullable); reason(1–500).
Không cho model sinh normalizedContext, missingSlots, required,
answerableConditionally, release.kind hoặc inputQuote trong wire mới.

| Mode | Yêu cầu wire | Compile về contract hiện có |
|---|---|---|
| ASK | question + requirements không rỗng; sourceRefs rỗng, callerRef=null | required=true, missingSlots là các slot duy nhất theo thứ tự requirements, conditional=false, release=null |
| DECISIVE_FACT | question=null,requirements=[],1–3sourceRefs,callerRef hợp lệ | required=false,conditional=false,release.kind=DECISIVE_FACT,inputQuote lấy nguyên văn từ caller span |
| IRRELEVANT_PENDING | question=null,requirements=[],1–3sourceRefs,callerRef=null | required=false,conditional=false,release.kind=IRRELEVANT_PENDING,inputQuote=null |
| CONDITIONAL_CASES | question=null,requirements=[],1–3sourceRefs,callerRef=null | required=false,conditional=true,release.kind=CONDITIONAL_CASES,inputQuote=null |

Mode không được server sửa theo dữ liệu mâu thuẫn. Wire sai bị reject trong
hai-attempt boundary cũ. Multiple requirements cho một slot được giữ; chỉ
missingSlots được suy ra không trùng, theo invariant cũ.

Source refs S1... dùng catalog request-bound hiện có. Không auto đổi parent ID
thành child, fuzzy-match quote, nhập body chưa được chọn hoặc truy xuất bổ sung.
`catalog.materialize` và callback `grounded_shape` cũ phải chạy, bao gồm snapshot
source drift, canonical/document/page/quote, known slot, caller fact và release.
Giữ giới hạn server-materialized source spans của T121B, không nới thêm.

Caller spans F1... chỉ là chuỗi con nguyên văn của question hiện tại: toàn câu
nếu≤500ký tự; câu/đoạn hoàn chỉnh≤500 khi question dài. Không cắt một đoạn dài
thành fact giả, không paraphrase hoặc lấy text evidence làm caller data. Spans
dài không biểu diễn được sẽ không có handle; không tự tạo fallback dữ kiện.
Giữ toàn question trong payload để model đọc phủ định/giả định/nhiều người.
Sự hiện diện của span không chứng minh nó là một fact khẳng định hoặc quyết định.
Question hash phải khớp catalog trước compile; F/S không tráo miền.
Tương thích contract cũ: `ContractModel` có thể bỏ whitespace ngoài cùng khi
materialize inputQuote; phần còn lại vẫn là chuỗi con nguyên văn của question,
không sửa phủ định/nội dung. Caller catalog giữ nguyên bytes span trước bước đó.

Schema gửi provider dùng enum hữu hạn cho mode/catalogId/sourceRef/callerRef,
không dùng contains/uniqueItems. Cross-field checks và full guards vẫn ở server.
Prompt tiếng Việt, giữ policy đích trả lời hiện có: chỉ hỏi dữ kiện thực sự
ảnh hưởng ý đang hỏi; không bắt kê toàn bộ hồ sơ hoặc bỏ pending tùy tiện.

## Ownership, wiring và compatibility

Module `workflow/typed_clarification.py` sở hữu wire/caller spans/compiler và
adapter trong hai-attempt boundary hiện có. Tái dùng source_reference_models,
source_references, clarification_grounding và complete_structured.

Trusted Python option `typed_clarification=False` mặc định tại factory/engine/
ClarificationAgent; ON yêu cầu source_reference_clarification/source_bound_release
ON và canonical sources, kế thừa exclusivity checks của profile đó. Không env,
HTTP hoặc question field bật được. Native common baselines sao chép cùng flag.
SourceReferenceReceipt vẫn mô tả source catalog, không phải một semantic verdict;
wire profile/schema trong trace xác định T135. Không sửa cách đọc receipt lịch sử.

Initial analysis/pending/router/retrieval và public response không đổi. ON chỉ
thay private wire của resolve; kết quả compile vẫn qua existing release/semantic/
holistic/citation/arithmetic checks và bounded repair. OFF giữ literal path cũ.
Rollback tắt trusted flag; không xóa các profile/snapshot cũ để đổi kết quả.

## Verification và decision boundary

T135C/D: tests độc lập RED trước code; compile ASK/direct/conditional/fact,
reject contradictions/wrong refs/stale question/known slot/source drift;
test negation/multiple caller spans/source-vs-fact separation và optional OFF.
Kiểm engine/factory/common baseline parity và API không expose switch; regression,
Ruff/mypy/root theo impact. Không network trong unit tests.

T136 live chưa có envelope cụ thể. Trước live phải khóa source-reviewed controls,
LEGACY/source-reference-only/typed comparison, schema/code/source hashes, order,
caps/deadline và quality gates. Không dùng T134 safety PASS thay kiểm wire mới;
không lấy proof compilation PASS làm source-correct PASS. Confirmed unsupported
candidate release dừng theo protocol; FAIL giữ OFF, không nối profile/prompt sweep.
Chỉ khi T136 đạt mới đo lợi ích riêng Adaptive ở T137. Không cam kết thắng baseline.
