# T121B — Catalog/reference tại clarification, một prototype rồi giữ hoặc bỏ

14/10/2026. **APPROVED_CONTRACT_AND_CONDITIONAL_ENVELOPE / IMPLEMENTING / LIVE_NOT_RUN.**
User đã duyệt rõ contract và envelope B2→B3. Implementation và verification chưa
xong khi ghi approval; không suy readiness/promotion từ approval.
[ADR0090](../decisions/0090-source-reference-clarification-experiment.md).

## 1. Objective và hypothesis

Giảm lỗi model chép node/quote trong **post-retrieval clarification**, bằng cách
Qwen chọn source reference, server lấy nguyên văn từ catalog đã bind với đúng
request. Không sửa theo một câu/chủ đề/năm; không đổi retriever/router/generator/
verifier/repair semantics. Đây là một capability, không rule engine hay ledger
reasoning mới. Shared cho native Hybrid, internal Hybrid, Hierarchy, Adaptive.

Hypothesis: bundled **catalog + reference wire** làm giảm lỗi grounding và tăng
đáp án đúng được trả ra, không tăng false clarification/false release hoặc sai
pháp lý. Không giả định hypothesis đúng. Literal validity không là semantic support.

Raw retrieval không được cải thiện trực tiếp bởi can thiệp này. Primary end-to-end
retrieval có thể đổi vì khác outcome downstream; phải báo cả hai tầng. Shared
benefit không tự là Adaptive contribution. Không hứa vượt baseline; chỉ được
claim theo paired results và giới hạn judge/development data.

### Evidence đã kiểm, không phải prototype PASS

- T121A public resolve replay84slots/142calls, exactmessages/callcount/outcome
  khớp32resolved/52error.39error slots có ít nhất một source failure, không là
  recovery estimate. [Receipt và giới hạn](../operations/adaptive-objective-alignment-20261014.md#6-t121b1--kiểm-nguyên-nhân-và-phản-biện-sau-khi-user-duyệt-tiếp-vòng).
- Intrinsic-only catalog chứa31/52valid anchors: **loại thiết kế đó**.
- Full GUARD_FRAME feasibility chứa52/52anchors,84contexts/10.759spans,
  160span>2000characters/3.870.012quoteUTF8bytes. Không gọi universal parity hoặc
  fit/performance PASS. Greedy matching có phản ví dụ ở mục6.
- T100/T101 đổi selection/support; T113E đổi policy/catalog nhưng vẫn bắt chép
  nguồn theo schema cũ. T121B không bật các profile đó hoặc nói đã sửa reasoning.

## 2. Contract: model chọn reference, không tự tạo nguồn

Opt-in dự kiến `source_reference_clarification=False`, không env/web switch.
OFF giữ đúng prompts/schema/call order/behavior LEGACY. ON chỉ đổi grounding
clarification source representation, không initial clarification/routing prompts.
Phải yêu cầu source-bound release bật và cấm kết hợp R1/T113E/sources-first hoặc
research reviewers; cấu hình xung đột báo trước network.

### 2.1 Request-local catalog

- Cùng selected evidence texts/order/E-labels/budget36.000UTF8bytes; không repack,
  re-rank, lấy hidden body hoặc cắt evidence để nhường catalog. Metadata/source
  duplication có thật, phải đo wire tokens/bytes và giới hạn provider.
- Entry là `(evidenceId,nodeId,canonical/presented span)` qua đúng
  `resolve_source_frame` và `bind_source_quote` hiện hành. Dùng resolver frame
  như LEGACY, không tự ép intrinsic-only khiến aggregate anchors hợp lệ bị mất.
- Không bỏ/cắt span dài để hợp output-copy cap cũ. Enumeration phải xét từng
  canonical source fragment hợp lệ độc lập và các visible contiguous spans;
  không chỉ dùng greedy matching blocks. Chỉ đưa candidate qua actual guards,
  không thêm hidden fragments. Dedup exact entry, không gộp khác source identity.
- Catalog/context hash khóa question, pending, normalized context, evidence,
  canonical metadata và spans; IDs local có catalog identity bắt buộc trong wire.
  Catalog và resolver snapshot immutable qua cả hai attempts. Alias `S1` từ
  request khác không được tự bind sang nguồn mới. Không dùng IDs/gold/refanswers
  benchmark, pháp lý được annotation riêng hoặc kết luận đã chấm để tạo catalog.
- Nonempty catalog không chứng minh đủ căn cứ. Chưa có universal completeness
  proof; empirical52anchors và counterexamples/properties là minimum preflight.
  Nếu phát hiện mất capability cần cho controls/replay, không mở live và không
  bỏ test/câu để che thiếu hụt. Empty/oversize/unrepresentable là lỗi kỹ thuật
  có trace, không suy thành corpus thiếu quy định.

### 2.2 Wire và server-materialized decision

Wire chỉ thay các references, giữ các fields/constraints còn lại:

| Field | LEGACY wire | REFERENCE wire |
|---|---|---|
| Requirement | slot,evidenceId,nodeId,quote,reason | slot,sourceRef,reason |
| Release evidenceRefs | evidenceId,nodeId,quote | sourceRef |
| Identity | nguồn được kiểm sau model output | catalogId khớp immutable request catalog |
| Release | kind,reason,inputQuote,refs | cùng kind/reason/inputQuote/cardinalities |

Schema model không nhận arbitrary quote/node/doc/page. Reference phải thuộc
catalog hiện tại; unknown/stale/duplicate-invalid/mutation fail trong đúng
two-attempt validation boundary. Không model_construct, fuzzy guessing,
fallback sang LEGACY hoặc generate-answer khi grounding vẫn invalid.

**Thay đổi kỹ thuật cần duyệt rõ:** output-copy LEGACY quote cap2.000ký tự vẫn
giữ nguyên. Riêng private server-materialized source quote cho phép full span
đã bind, tối đa36.000**UTF8bytes**; đây không phải max_length characters. Không
nới caller inputQuote500ký tự/reason500/max6requirements/max3release refs.
Canonical whitespace có thể dài hơn presented whitespace: nếu vượt bound thì
preflight fail có lý do, không drop/crop hoặc tăng cap tự động.

Compiled decision phải là subtype thực của SourceBoundClarificationDecision,
normal validation với inherited requirement/release/conditional validators.
Mọi constraint khác quote-size giữ nguyên. Full `grounded_shape` callback vẫn
chạy: source ownership/visibility/pages/literal witnesses, caller fact đúng
question, known slots, missing release và conditionality. Sau đó mới trả **đúng
materialized instance đã qua callback**, rồi giữ normalized_context overwrite
hiện hành. `complete_structured` trả wire object, nên không được nhầm nó là
compiled result hoặc compile lại sau khi đã thoát retry boundary.

Original semantics/shape correction tối đa2attempts, same input/catalog qua
correction; errors vẫn errors, không đổi verdict để hợp schema. Safe diagnostics
không log quotes/IDs/keys tùy ý, không uncaught KeyError/ValueError.

### 2.3 Private audit boundary và downstream

`ClarificationReview.resolved` hiện typed GroundedClarificationDecision và có
quote cap cũ. New profile cần private version/type và validator roundtrip đúng
compiled decision/catalog witnesses; LEGACY readers không được diễn giải profile
mới như schema cũ. OFF dumps không đổi. Frozen raw/freeze cũ giữ nguyên và có
archive để tái lập; không rewrite historical receipts để đọc được source mới.

Generator/verifier/repair nhận cùng ClarificationDecision semantics và evidence
như hiện tại; không được cho sourceRef PASS thay semantic verdict. Không đổi
public REST/SSE union hoặc tiết lộ catalog/caller facts vào frontend/log.

## 3. Project structure, style và commands

Python/uv/Pydantic hiện có, không dependency/model/index mới. Source/catalog và
private materialization thuộc `packages/rag_engine/src/edu_law_rag/workflow/`;
tests trong `packages/rag_engine/tests/workflow/`. Common baseline propagation và
freeze/runner/report thuộc `packages/eval_harness/src/edu_law_eval/` và tests
của package. CLI chỉ gọi package APIs, không business logic trong one-off script.
Reuse source_witness/structured owner; không copy semantic validators giữa models.
English identifiers/schemas, Vietnamese prompts. Ví dụ interface dự kiến:

```python
# Proposed interface, not implemented by this specification.
runtime = build_workflow_runtime(
    root, environment, source_reference_clarification=True,
)
```

Commands hiện có để verification sau implementation, không phải live launch:

```powershell
$env:UV_CACHE_DIR='D:/edu-law-chatbot/tmp/uv-cache'
$env:PYTHONIOENCODING='utf-8'
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q -p no:cacheprovider
uv run --locked --offline pytest -q -p no:cacheprovider
uv run --locked --offline ruff check packages
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
uv run --locked --offline edu-law-rag bookrag-verify
```

New focused tests/CLI names chỉ chốt trong implementation plan sau approval;
không tạo placeholder hoặc quảng cáo một live command chưa tồn tại.

## 4. Envelope đã duyệt cho cả vòng, không tự mở rộng quyền

Mọi stage cần technical verification/new authored freeze trước network. Qwen3.5-4B
EmpirioLabs, temperature0/thinkingOFF/webOFF, decision/planner1024/fast8192/
deep16384 như hiện có. Không đổi model/corpus/gold/scorer hoặc bật Modal/finetune/ACD.
Selected text cap36KB chung; full prompt lớn hơn vì catalog, không claim bằng wire
tokens giữa profile/method. Nếu chưa xác minh prompt lớn nhất phù hợp provider,
không mở matrix; không tự cắt/prune catalog hay tăng role budget để qua lỗi.

1. **Controls:**12source-reviewed AI development controls, ít nhất6families,
   đủ ba quy chế, cần/không cần clarification, ba release kinds và phản ví dụ
   false release.8control kế thừa hồ sơ trước +4counterfactual mới, freeze nội
   dung/labels/order trước model calls; không sửa gold300 hoặc gọi held-out.
   Native/family hai dạng context ×LEGACY/REFERENCE =48slots;≤1536Qwen physical
   calls. Fixed contexts giữ nội dung pháp lý tương ứng và IDs đúng representation.
   Source-blind audit theo schema labels đã freeze; không judge calls ở stage này.
2. **Chỉ khi controls PASS:** cùng frozen development50 của T121A,45grounded+
   5behavior;4methods N/H/T/A ×LEGACY/REFERENCE =400fresh workflow slots;
   ≤12.800Qwen physical calls. Seed20261014, case/method/profile order interleaved
   và lưu trước live. Actual router A, forced H/T không fallback; native/common
   fairness cùng profile. Fresh analysis/planner có thể khác giữa hai runs dù
   temp0: báo raw differences, không gọi đây là fixed-analysis causal experiment.
3. **Judge saved answers:**720PRE/POST inputs trên360grounded slots, exact-input
   dedupe,≤1440DeepSeek physical attempts,≤2/unique input. Official DeepSeek
   `deepseek-flash`, temperature0/thinkingdisabled/output2048, LEGACY rubric,
   provisional. Nonanswers/errors giữ denominator như scorer hiện hành; missing
   judge giữ unknown/INCOMPLETE, không loại hoặc selective rejudge.

Mỗi workflow≤32calls; mỗi batch≤8h; caps độc lập, không chuyển dư/reset, retry
cả case, resume reservation đã dùng hoặc tự mở sweep. Provider retries0; corrections
đều tính. Fatal drift/auth/config/context/infrastructure/cap/deadline theo recipe
T121A, mọi START/FINISH và NOT_RUN giữ. Control critical false PASS là quality
stop. Matrix handled model-output/semantic failures là outcomes, không hạ gate.
Không source edits giữa freeze và run; lỗi harness cần disposition mới trước
bất kỳ run tiếp. Không tự promote API/default web từ kết quả của envelope này.

## 5. Testing và success/keep/drop criteria

**Technical prelive, chưa đạt chỉ từ spec:**

- TDD source fragments/reordered/repeated text/Unicode/whitespace/long spans;
  đặc biệt canonical `A B C X A B D`, fragments `A B C`/`X`/`A B D`, selected
  `A B D X A B C`: `A B D` guard-admitted thì phải có compatible handle. Không
  ship nguyên greedy matching. Preflight old52valid anchors không bị mất;
  property/adversarial tests phải kiểm cả candidate coverage lẫn source soundness.
- Tampered doc/node/page/body/hidden fragment/unknown/stale ref/catalog mutation
  negatives; byte cap thực; không source injection điều khiển code/network.
- Full callback/domain parity với cùng decisions, caller-fact/known-slot/release/
  conditional/cardinality negatives; two-attempt and exact accepted return tests.
- Real private capture→dump→load→audit roundtrip long decisions, profile-bound
  lineage; OFF byte-equivalence, incompatible flags, both routes và all4common
  consumers. Root/lint/types/hash/receipt/snapshot/parity đạt trước freeze.

**Controls:** giữ tolerance phát triển đã dùng:0critical false PASS,0REFERENCE
workflow errors,0paired regressions ở24frames, source-correct paired gain≥2/24.
Hai dạng context không độc lập; không gọi tolerance này là chuẩn học thuật.
FAIL→OFF/đóng hypothesis, không chạy400, không sửa cases/gates/prompt để chạy lại.

**Matrix/report:** đủ400rows/720judge stages hoặc ghi INCOMPLETE. Primary giữ
Recall@5 tại metricContext và Strict POST; raw/pre-gate Recall@5/context recall,
PRE/POST, clarification correctness, errors và cost/time tách riêng. Family paired
bootstrap10.000/seed20261010, CI95% và99,1667% cho6primary contrasts A−N/A−H/A−T
trên hai metrics ở REFERENCE profile. Within-method trước/sau là secondary
descriptive, không mở thêm confirmatory contrasts sau khi thấy điểm.

Giữ prototype như common candidate chỉ khi không có critical source-audited
false PASS mới, không method nào tăng ERROR hoặc giảm StrictPOST so LEGACY,
Adaptive tăng StrictPOST và không giảm primary retrieval/full coverage. Rà24
random workflow pairs giữa profiles bằng seed đã freeze, phân tầng đều4methods;
thêm toàn bộ targeted disagreements/claim nghi ngờ đã phát hiện. Nhãn
USER_DELEGATED_AI, không human legal certification hoặc tự đóng T116quality.

Common improvement mà không Adaptive advantage thì ghi đúng như vậy. Claim
Adaptive hơn N/H/T cần các primary contrasts hỗ trợ cả hai metrics, adjusted CI
phía dương; không lấy PRE/oracle/subgroup đẹp thay POST/cả mẫu. Development50
đã dùng nhiều lần, chưa đủ làm final superiority với mọi baseline hoặc held-out.
T122–T124 vẫn cần cấu hình/protocol/final-quality gate riêng.

FAIL/inconclusive→giữ stable/OFF hoặc giữ common candidate đúng phạm vi, báo
goal chưa đạt; **không tự mở can thiệp tiếp**. Không đổi thresholds để ép thắng.

## 6. Boundaries sau approval

- Always: immutable sources/gold/scorer, full guards và denominator, common
  fairness, one hypothesis, negative results, update plan/todo khi có phát hiện.
- Ask first: thay đổi ngoài contract-size/private audit/envelope đã duyệt ở đây;
  dependency/algorithm/model/provider/gate mới; production promotion.
- Never: source/gold-driven runtime lookup, fabricated/legal rules theo ví dụ,
  silent fallback/crop, skip failures/tests, model_construct, key exposure,
  old reservation reuse hoặc overwrite freeze/raw labels.

Hai vòng rà độc lập và tự phản biện đã ghi blocker thành acceptance; không
khẳng định những blocker đó được implementation giải quyết khi code chưa có.
User yêu cầu tác giả tự phản biện, không gọi thêm external CLI/model. B1 đã được
user duyệt concrete contract + conditional envelope ngày14/10. Lát B2 làm xuyên
suốt verification→controls→matrix/judge nếu gates đạt; không xin duyệt từng
helper/checkpoint nội bộ.
