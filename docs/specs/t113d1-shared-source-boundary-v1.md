# T113D1 — Shared source/reference boundary v1

14/10/2026. **CONTRACT_REVIEW_COMPLETE; NOT_IMPLEMENTED.** Contract cho D2/D3 theo
[ADR0086](../decisions/0086-consolidation-before-branch-ablation.md) và
[task plan](../../tasks/adaptive-consolidation-ablation-plan.md). D1 chốt thiết kế
và tái hiện code hiện tại, không sửa runtime hoặc chấm lại benchmark. Contract
này không tự mở live, thay legal gates/model/router hoặc công nhận chất lượng.

## 1. Consumer matrix — hành vi hiện tại và phần cần đồng nhất

Line anchors chỉ checkout14/10; tên hàm và source hashes trong receipt để tái lập.

| Consumer | Hành vi hiện tại | Disposition D2/D3 |
|---|---|---|
| [Evidence schema](../../packages/rag_engine/src/edu_law_rag/retrieval/contracts.py:49) | Kiểm pageStart≤pageEnd, không chứng minh coveredNodeIds/text thuộc canonical | Giữ schema; consumers phải kiểm ownership, không tin ID chỉ vì hợp schema |
| [SourceResolver](../../packages/rag_engine/src/edu_law_rag/retrieval/sources.py:28) | Load PUBLISHED_CLEAN, locked canonical paths; resolve metadata; resolve_group chỉ ghép selected members theo sourceOrder | Nguồn metadata bất biến; không lấy toàn bộ article để mở rộng context. Không migrate dữ liệu ở D1–D3 |
| [BookRAG evidence_for_result](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/retriever.py:52) | Selected family có root/members, text từ resolve_group, page range của family | Phân biệt primary group frame với excerpt của từng member; không coi root/group text là quote riêng của child |
| [CanonicalChunkBridge](../../packages/eval_harness/src/edu_law_eval/canonical_chunk_bridge.py:119) | Native text giữ nguyên; covered nodes gồm cả descendants/ancestors có canonical fragments visible | Covered không mặc định là child; dùng cùng source boundary, không rewrite native chunks để qua gate |
| [Heading presentation](../../packages/eval_harness/src/edu_law_eval/common_evidence_presentation.py:32) | Thêm canonical article heading, có thể mở rộng pageStart, tính byte cap | Khác biệt presentation có chủ ý; heading không cấp quyền thêm body/ngoại lệ |
| [Clarification validate_evidence](../../packages/rag_engine/src/edu_law_rag/workflow/clarification_grounding.py:47) và [release](../../packages/rag_engine/src/edu_law_rag/workflow/clarification_grounding.py:96) | Cùng bind_source_quote; bounded index; node/doc/pages; quote literal whitespace-tolerant trong shown+own canonical excerpt | Giữ literal quote/caller facts; tái dùng reference boundary mới. Thêm covered-frame visibility check, không chỉ nhìn quote ngắn |
| [Clarification callback](../../packages/rag_engine/src/edu_law_rag/workflow/clarification.py:159) | Missing release/known slot/exact caller inputQuote được kiểm riêng | Giữ riêng nghiệp vụ này, không biến source helper thành luật quyết định hỏi lại |
| [Generator citableSources](../../packages/rag_engine/src/edu_law_rag/workflow/grounded.py:529) | Covered membership/doc/canonical start page; đưa full source.excerpt, chưa kiểm end page hoặc đủ fragments visible | Lọc bằng shared boundary trước khi gửi model; không quảng bá canonical body chưa hiện trong selected evidence |
| [Generator resolve_reference](../../packages/rag_engine/src/edu_law_rag/workflow/grounded.py:551) | int(E#), node/doc/start page; clipped own-source có thể bị chặn; full covered range chưa kiểm | Shared bounded index + ownership/page/visible-frame policy; typed rejection thay uncaught ValueError |
| [Verifier verify](../../packages/rag_engine/src/edu_law_rag/workflow/verification.py:307) | Primary citation dùng item.text; secondary dùng full source.excerpt; có index trực tiếp tại dòng355 | Giữ primary actual selected text; secondary dùng cùng validated frame với generator, không thêm hidden canonical material |
| [Verifier deterministic](../../packages/rag_engine/src/edu_law_rag/workflow/verification.py:801) | Tính toán chạy trước vòng kiểm citation; metadata chỉ start page, index trực tiếp tại dòng848 | Preflight references trước indexing/calculation; kiểm cùng page/visibility policy. FAIL có issues, không throw lỗi chuyển integer |
| [Arithmetic _cited_evidence](../../packages/rag_engine/src/edu_law_rag/workflow/arithmetic.py:76) | int trực tiếp; out-of-range có thể bị bỏ qua; operands lấy question+whole cited evidence | Bounded reference handling, invalid không bị âm thầm bỏ qua; giữ phép tính/rounding semantics hiện hành |
| [Repair](../../packages/rag_engine/src/edu_law_rag/workflow/engine.py:945) | Reuse selected evidence và cùng generator/verifier, tối đa2answer repairs | Cùng helper/profile, không branch-specific validation hoặc tự thêm retrieval |
| [Structured attempts](../../packages/rag_engine/src/edu_law_rag/workflow/structured.py:22) / [diagnostics](../../packages/rag_engine/src/edu_law_rag/providers/diagnostics.py:174) | Max2schema attempts, safe category/reason/hash; public final code giữ tương thích | Tái dùng adapters, không tăng attempts hoặc xuất raw quote/ID qua lỗi |
| [API _safe_answer](../../packages/query_api/src/edu_law_api/app.py:81) | Unexpected exception→INTERNAL_ERROR; REST500, SSE error/done sau HTTP200 | Giữ safety net; predictable malformed model IDs phải được workflow xử lý trước, không che bằng catch-all mới |
| [Common methods](../../packages/eval_harness/src/edu_law_eval/common_baseline_workflow.py:132) | Dùng cùng AdaptiveWorkflow/answer profile, forced native retrieval | Shared fix áp dụng đồng thời; không nối legacy_workflow vào runtime/API |

Research reviewer flags/answer_requirements/premise_review giữ OFF. Các mode đó
có sourceIndex/span/premise contracts riêng, không mở rộng hoặc promote trong
D2/D3; mọi đường dùng GroundedClaim/Citation/grounded verifier chung vẫn phải
được bảo vệ bởi boundary này. Retrieval scorer chỉ đọc evidence offline, không
được sửa metric để trùng helper runtime hoặc tăng điểm.

## 2. Shared reference contract phải triển khai ở D2/D3

### B1 — Bounded ID trước mọi indexing

- Chỉ nhận ASCII `E[1-9][0-9]*`, không E0/leading-zero/sign/decimal/Unicode digits.
  Với N evidence: chỉ E1..EN. N=0 không có reference hợp lệ. Kiểm grammar/độ dài
  theo N và range trước integer conversion; không dùng Python integer limit như
  control flow, không đổi global int limit, không cắt ID thành một ID khác.
- Một hàm thuần sở hữu index mapping, callers không tự viết lại `int(id[1:])-1`.
  Kiểm cả claim references lẫn Citation khi verifier nhận một draft có kiểu dữ liệu;
  không chỉ tin generator đã làm đúng. Không bỏ invalid reference để tính tiếp.

### B2 — Canonical identity và membership

Resolver trả đúng requested node ID, cùng document với evidence; reference trỏ
primary node hoặc member được khai báo trong coveredNodeIds của chính evidence.
Unknown node, khác doc hoặc sibling không được covered phải reject. Covered ID
chỉ là membership claim, không tự chứng minh text/page/semantic support.

Runtime chuẩn phải có canonical resolver. Legacy Python caller không resolver
chỉ kiểm được own-node presented text; không được chứng nhận canonical/covered
node hoặc dùng compatibility mode thay production source validation.

### B3 — Page ranges và citation anchor

Gọi E là presented evidence range, S là canonical node range, đều hợp lệ và
inclusive. Quy tắc này phải giống nhau ở source binding, generator và verifier:

- **Primary:** chấp nhận S chứa E (clipped excerpt) hoặc E chứa S (selected family/
  heading); vẫn cần identity và visible-frame proof, không chỉ page overlap.
  Ranges rời nhau hoặc overlap không lồng nhau bị reject trong contract hiện tại;
  không đoán thêm page provenance chưa có.
- **Secondary/covered:** toàn S phải nằm trong E, kiểm cả start và end. Heading
  page được thêm không cấp quyền cho covered node có phần body ra ngoài E.
- `Citation.canonicalPage` vẫn là canonical start của **node được dẫn**, cùng
  documentNumber/hierarchyPath từ resolver; không sửa metadata thành pageStart
  evidence để qua guard. Với primary clipped excerpt, anchor đầu node có thể ở
  ngoài E: đó là địa chỉ đầu node, không là bằng chứng quote nằm chính trang đó.
  Không claim quote-level page accuracy khi chưa có fragment-page mapping; Source
  API hiển thị full canonical range như hiện có, không thêm public fields ở D2.

Đây đồng nhất support mode đã có của T113C, không chấp nhận source sai hoặc dùng
page containment thay literal/fragment proof. Case clipped chỉ được nhận khi có
thể chứng minh selected frame thuộc nguồn; nếu thiếu chứng cứ phải reject an toàn.

### B4 — Visible frames, không mở rộng nội dung ngầm

- **Primary claim frame:** đúng text đã chọn/gửi, không thay bằng full canonical
  article. Selected family có nhiều member vẫn giữ members và provenance; phần
  body dùng làm nguồn phải truy được về canonical primary/selected covered
  fragments, không fetch thêm sibling. Không bắt toàn canonical article phải
  hiện trong một clipped primary excerpt.
- **Secondary citable frame:** chỉ công bố canonical excerpt khi full excerpt
  hoặc **tất cả nonblank canonical sourceFragments** của node hiện nguyên văn
  trong chính selected evidence, cho phép khác whitespace. Nếu không có fragment
  metadata thì dùng full excerpt. Một fragment không đủ, không tự cắt bỏ fragment
  thiếu để giữ node như một full-source citation. Node không đủ proof không được
  quảng bá trong citableSources; model vẫn dẫn node đó thì typed reject.
- Các fragment có thể bị ngăn bởi nested points: không buộc joined excerpt là
  một substring liên tục. Nhưng không ghép qua phần thiếu để tạo **quote** giả;
  giữ association node/fragment, không union qua evidence/doc khác để cứu ref.
- Visibility runtime case-sensitive, whitespace-only như T113C; không fuzzy,
  casefold, đổi dấu/số/phủ định hoặc tóm tắt mất ngoại lệ. Scorer offline hiện
  casefold/fragment union có mục đích đo khác; giữ scorer nguyên, không import
  eval_harness vào rag_engine để dùng nó làm legal/provenance guard.

Source frame chung phải được generator và verifier dùng đồng nhất. Body thêm
ở citableSources cũng là context thật model thấy: phải được trace/hash và kiểm
không thêm nội dung ngoài selected evidence, không chỉ đo top-level text.

### B5 — Literal quote là lớp bổ sung, không áp vào claim diễn giải

Requirement/release quote phải là contiguous span trong presented text và own
canonical node excerpt; chỉ whitespace được khác, giữ source substrings/offsets.
Covered references phải qua B1–B4 trước; một quote ngắn đúng không chứng minh
toàn secondary frame đã truy xuất. Root selected-family text không cho phép gán
quote thuộc child sang canonical root excerpt nếu root không sở hữu quote đó.

Claim được diễn giải/tính toán từ sources và caller facts; không bắt claim là
source substring. Primary group frame và literal own-node quote là hai nghĩa
khác nhau có chủ ý, không sửa chúng thành một phép `quote in text` chung.
InputQuote của caller vẫn exact trong question; không lấy source làm caller fact.

### B6 — Arithmetic, repair và output errors

- Arithmetic giữ finite expression/source operands/rounding/unit checks; tập số
  có trong question+cited evidence là necessary check, không chứng minh chọn đúng
  công thức/ngoại lệ. Không đổi semantic rules hoặc lấy giá trị mới từ metadata.
  Reference invalid phải được nhận diện trước calculation, không làm crash/skip.
- Boundary trả lỗi nội bộ có reason/path allowlisted, không raw model values.
  Model-output malformed/out-of-range evidence label ở generator/clarification
  đi qua schema correction hiện hành (tối đa2attempts), rồi provider output ERROR
  nếu vẫn invalid. Generation giữ fail-fast `INVALID_ENVELOPE` cho node/document/
  page/visibility ownership violations như trước; không thêm retry cho nhóm đó.
  Clarification giữ callback correction budget riêng hiện có. Không ABSTENTION
  giả do “corpus thiếu”. Verifier deterministic invalid draft trả FAIL/issues,
  không semantic PASS, không gọi LLM để cứu reference không tồn tại.
- Structured attempts tối đa2; answer repair tối đa2 theo ADR0043, giữ policy
  transport/timeout. Không tăng retry, thêm retrieval hoặc dùng same-model verdict
  làm proof thay deterministic binding. Các public response/error unions giữ.
- API giữ REST503 cho controlled provider failure, REST500 cho unexpected bug;
  SSE sau bắt đầu stream vẫn HTTP200 và error/done có code tương ứng. Predictable
  ID/page errors không được thoát thành INTERNAL_ERROR; safety net vẫn cần.
- Startup artifact/config corruption là lỗi readiness, không ngụy trang thành
  model-output error để retry. General refusal và source404 không đi qua guard
  chọn answer. Raw prompt/quote/caller facts không xuất trong log/error công khai.

## 3. Ownership cho implementation, không thêm tầng policy cạnh tranh

`workflow/source_witness.py` là owner của shared bounded reference/page/visible
binding và wrapper quote-span; tái dùng module thay tạo một helper khác cho mỗi
consumer. Exact naming/type helper chốt khi viết tests D2, không là API công khai
mới. Caller adapters trong grounded/verification/arithmetic/clarification giữ
error semantics của từng tầng. SourceResolver chỉ cung cấp canonical metadata,
không đọc question/gold, không quyết định missing slot hoặc verdict pháp lý.

Boundary này dùng cùng cho Hybrid/Hierarchy/repair/common baseline. Legacy và
experimental modes giữ nhãn/profile riêng; không được bẻ defaults để test PASS.
Không thay schema/source IDs/data hay public API trong D2/D3 nếu không cần thiết.

## 4. Reproduction hiện tại — expected bugs, không phải bản fix

Receipt ignored: `tmp/consolidation/t113d1-20261014/reproduction.json`, audit
driver `reproduce.py` chỉ dùng synthetic fixtures, FakeJsonChatProvider và
TestClient in-process; không API key/provider thật, không đọc `.env`.

| Synthetic case | Clarification hiện tại | Generation reference | Deterministic verifier |
|---|---|---|---|
| plain / own_heading | Nhận | Nhận | Không issues |
| own_clipped_article | Nhận | Reject | CITATION_METADATA_MISMATCH |
| covered_page_end_outside | SOURCE_PAGE | Nhận / quảng bá child | Không issues |
| source_wrong_document | SOURCE_DOCUMENT | Reject | CITATION_METADATA_MISMATCH |
| uncovered_sibling | SOURCE_NODE | Reject | UNCOVERED_NODE |
| canonical_absent | SOURCE_CANONICAL_NODE | Reject | UNKNOWN_SOURCE_NODE |
| canonical_hidden_child | SOURCE_CANONICAL_QUOTE | Nhận / quảng bá child | Không issues |
| source_fragments_interleaved | Nhận quote một fragment | Nhận | Không issues |
| joined_quote_across_fragments | SOURCE_QUOTE | Nhận claim | Không issues về metadata; không chứng minh claim đúng |
| source_fragment_missing | Nhận quote ngắn | Nhận / quảng bá full child | Không issues |

11source cases;4literal matcher controls;4ID consumers;1public workflow và2API
requests. IDs5.000digits: clarification có SOURCE_EVIDENCE; generation/arithmetic/
verifier có ValueError. Full workflow ném ValueError; REST500/INTERNAL_ERROR;
SSE200 có error/done INTERNAL_ERROR. “Không issues” ở bảng chỉ metadata/arithmetic
deterministic, **không phải semantic verifier hoặc legal PASS**. Case joined
quote khác claim là intentional distinction; missing full fragment là gap D2.

```powershell
uv run --locked --offline python tmp/consolidation/t113d1-20261014/reproduce.py
git diff --check
```

Đây là read-only reproduction của lỗi trước sửa, không phải regression suite mới
PASS và không đo accuracy. Tests RED→GREEN tương ứng sẽ được đưa vào package
tests trong D2/D3, không để business logic ở audit driver.

## 5. Acceptance D1 và chuyển bước

D1 được đóng khi matrix/code references, policy intentional-vs-bug, synthetic
reproduction assertions và hash preservation đều được kiểm. Source snapshot
224files trước review gồm production/eval/API Python và protected inputs; không
sửa runtime/gold/corpus/archive/attempts trong D1. Verification receipt có hashes,
case counts và scope, không chứa secret. Chỉ V-DOC/reproduction, không chạy root
suite lại để ghi một số PASS không liên quan đến thay đổi tài liệu.

D2 phải thêm negative/positive tests cho B1–B5, đặc biệt wrong end page, hidden/
missing fragment, primary clipped/heading và quote không ghép qua nested text.
D3 xử lý toàn5integer-conversion sites cùng full workflow/API/SSE error cases.
D4 mới nghiệm thu runtime profile; D1COMPLETE không đồng nghĩa D2/D3 đã sửa lỗi,
T113Dcomplete, qualitypromotion hoặc được mở ablation live.

Clarification14/10 trong D2/D3: B6 làm rõ distinction correction-vs-fail-fast theo
existing caller policies; không tăng retry budget hoặc thay controlled error union.
Hash contract trong D1 receipt là bản trước clarification này, không phải current
contract hash; D1 reproduction/raw receipt vẫn giữ nguyên và không chạy lại để sửa lịch sử.
