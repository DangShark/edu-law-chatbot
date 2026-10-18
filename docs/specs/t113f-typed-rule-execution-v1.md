# T113F — Thực thi điều kiện có kiểu dữ liệu, không giao verdict cho LLM

14/10/2026. **DEFERRED_NOT_SELECTED_FOR_PRIMARY_OBJECTIVE / NOT_IMPLEMENTED / NOT_RUN.**

Rà lại theo yêu cầu user: [hồ sơ mục tiêu](../operations/adaptive-objective-alignment-20261014.md).
Không tiếp tục triển khai hoặc yêu cầu duyệt live cho thiết kế này trong critical
path T121B. Hai nhóm predicate hẹp chưa chứng minh lợi ích retrieval hoặc lợi thế
riêng Adaptive khi baseline hưởng cùng shared pipeline. Tài liệu bên dưới được
giữ nguyên như **đề xuất để tham khảo**, không phải implementation plan hiện hành.
Muốn chọn lại cần quyết định riêng; budget32slots/1024calls chưa từng được cấp.

### Bối cảnh đề xuất trước khi hoãn

User đã duyệt hướng cải thiện cơ chế generator/verifier sau T113E. Tài liệu này
chốt thiết kế cụ thể để duyệt trước thay runtime/schema và mở live mới; không
coi approval hướng chung là approval mọi interface/budget bên dưới.

## 1. Mục tiêu và giới hạn cần nói rõ

Giảm một lớp lỗi áp dụng quy tắc: đổi quan hệ thời gian, sai dấu ngưỡng, biến
khoảng cho phép thành điểm bắt buộc, hoặc suy điều kiện riêng thành quyền tổng
thể. Giữ Adaptive = Hybrid + Hierarchy/BookRAG + LLM router. Không đổi model,
provider, corpus, embedding, retrieval, gold, scorer hoặc quality thresholds cũ.

**Hypothesis duy nhất:** với một tập predicate hẹp được formalize từ nguồn và
rà độc lập trước thử nghiệm, giao phép áp dụng/đối chiếu cho bộ thực thi xác định
và kết xuất kết quả bằng server sẽ đáng tin cậy hơn để Qwen tự viết quy tắc,
tự áp dụng rồi tự xác nhận bằng semantic verdict.

Đây là **corpus-specific decision-support adaptation**, không phải bộ hiểu luật
tổng quát. Điều kiện đầu vào quan trọng: annotation luật và binding dữ kiện/ý hỏi
phải đúng. Kiểu dữ liệu/literal witness không chứng minh hai việc đó. Không hứa
sửa toàn bộ chatbot hoặc bảo đảm Adaptive thắng baseline. Cải thiện pipeline
chung phải áp dụng công bằng cho common baselines.

## 2. Vì sao không lặp R1/G3B/T113E

- R1 để Qwen lập requirements rồi khóa ledger; ledger có thể thiếu nghĩa vụ.
  G3B để Qwen chọn premises và verdict; model vẫn tự bỏ premise/cho PASS sai.
- T113E đồng bộ prompt/catalog; vẫn có rule sai với citation hợp lệ và verifier
  PASS. [Kết quả đã đóng](../operations/t113e-question-bound-20261014.md).
- Hướng “khóa quote nhưng cho APPLICATION tự do” đã bị loại ở design review:
  phần APPLICATION vẫn có thể nói nguyên hai quy tắc sai của T113E. Đổi nhãn
  claim không giải quyết lỗi đó.
- T113F không cho Qwen sinh expression, threshold, truth value, verdict hay câu
  áp dụng của **protected predicate**. Chúng thuộc contract nguồn đã rà và
  evaluator/renderer. Không thêm LLM requirements ledger hoặc LLM reviewer mới.

## 3. Phạm vi pilot: hai chức năng, đủ ba phiên bản, không theo gold IDs

Formalize các predicate hẹp thuộc:

1. Đối chiếu **một giờ bắt đầu** với khung hoạt động chung được hỏi rõ; không
   kết luận cả buổi học hợp lệ nếu chưa biết thời lượng, loại hoạt động hoặc
   điều kiện ngoài phạm vi đã khai báo.
2. Đối chiếu **điều kiện thời lượng học đã hoàn thành** khi hỏi về nghỉ học tạm
   thời cá nhân; có thể lưu các điều kiện GPA/tình trạng học vụ để nêu giới hạn,
   nhưng không cấp kết luận đủ toàn bộ điều kiện/nghiễm nhiên được duyệt đơn.

Chọn toàn bộ quy định tương ứng của cả ba quy chế trước khi chọn câu thử.
Đây là targeted adaptation lấy động cơ từ lỗi cũ, không gọi controls mới là
held-out hoặc suy thành tiến bộ trên toàn miền. Không thêm GPA/tốt nghiệp/
học cải thiện vào pilot để tránh mở rộng thành bộ luật toàn corpus.

Địa chỉ Tree đã xác định để chuẩn bị source-to-contract review (chưa phải
chứng nhận annotation hoặc rà toàn PDF):

| Chức năng | 2010 | 2014 | 2022 |
|---|---|---|---|
| Khung giờ | Điều 26, PDF25 | Điều 18, PDF17 | Điều 19, PDF17 |
| Nghỉ cá nhân | Điều 41(17)(c), PDF41 | Điều 33(3)(c), PDF34 | Điều 36(3)(d), PDF38 |

Không hợp nhất điều kiện “không bị buộc thôi học” của bản cũ với “không thuộc
trường hợp bị xem xét buộc thôi học hoặc xem xét kỷ luật” trong bản2022. Giữ
khác biệt ở data contract, không viết nhánh if/else theo năm trong evaluator.

## 4. Rule contract: kiến thức có nguồn, không phải answer lookup

Artifact dẫn xuất dự kiến `data/processed/rule-contracts-v1.json`; không sửa
data/main_data, Tree/Graph/Mapping/index. Mỗi contract phải có:

- ID ổn định, document/hash/version, scope của **một predicate có tên**, đối
  tượng, loại hoạt động và câu hỏi bị loại trừ. Không có questionId/caseId của
  benchmark, expectedAnswer, requiredClaims hoặc judge labels.
- Biến có type/dimension/unit/temporalRole: clock-time cùng ngày khác duration;
  elapsed-completed-study khác promised-future-study; semester khác academic-year.
  Boolean phải giữ phủ định, subject, modality và thời điểm.
- Expression tree allowlist, constants và literal canonical source spans chứng
  minh operator/threshold/units/phạm vi; source-to-expression mapping cụ thể.
- Dependency closure **được rà**: khoản dẫn chiếu, điều kiện áp dụng, ngoại lệ,
  scope exclusions và unresolved points. Không đặt “exception list complete”
  chỉ vì vài spans đã bind hoặc một đoạn không nhắc thêm trường hợp.
- Nghĩa của outcome: condition-met/unmet cho predicate riêng, không tự đổi sang
  eligible/ineligible toàn thủ tục; phân biệt quyền xin/xem xét với đã được duyệt.
- Renderer templates xác định và provenance từng thành phần; không cho model
  tạo diễn đạt thay quy tắc trong protected answer.
- Review record người/AI biên soạn và phản biện độc lập; trạng thái rõ
  USER_DELEGATED_AI, không HUMAN_REVIEWED/legal certification. Contract chưa rà
  hoặc còn diễn giải chưa chốt không được đưa vào executable allowlist.

Không gọi đây là “không hardcode gì”: có formalization pháp lý trong data, cần
công khai chi phí/rủi ro annotation. Điều cấm là giấu đáp án từng câu trong code
hoặc dùng gold để xây runtime rules. Evaluator phải chạy được với rule tổng hợp
khác số/đơn vị, không biết ID văn bản hoặc chủ đề pháp lý.

## 5. Evaluator thuần và logic không được đánh tráo

Không Python eval/exec hoặc code từ source/model. AST hữu hạn: ALL, ANY, NOT,
COMPARE với EQ/LT/LE/GT/GE, và CLOCK_WINDOW với endpoint policy khai báo rõ.
Không implicit unit conversion hoặc arithmetic chưa có trong contract.

Truth values T/F/U:

| Phép | Quy tắc |
|---|---|
| ALL | Có F → F; toàn T → T; còn lại U |
| ANY | Có T → T; toàn F → F; còn lại U |
| NOT | T→F, F→T, U→U |

Các phép chỉ xử lý **predicate đã giới hạn scope và đủ điều kiện áp dụng**.
F của một necessary condition chỉ được render “điều kiện này chưa đạt”, không
render “bị cấm/không bao giờ được chấp thuận”. Không chứng minh permission không
có nghĩa chứng minh prohibition. U ngoại lệ có thể đổi outcome thì không chốt;
ngoại lệ ngoài scope đã loại rõ không tự làm hỏng phép đối chiếu hẹp.

Giờ đầu/cuối, cùng ngày/qua đêm, ngày trong tuần, loại hoạt động và “toàn buổi”
khác “giờ bắt đầu” phải tách type/scope. Endpoint interpretation chưa được rà
thì trả UNKNOWN_AT_BOUNDARY, không tự chọn inclusive để thuận tính toán.
Không mở rộng quyết định địa phương về hoạt động đặc thù thành luật đã biết.

## 6. Binding caller/intent vẫn là điểm rủi ro phải kiểm

Một bước Qwen4B chỉ đề xuất target/contract IDs và bindings tới server-owned
input anchors, không trả kết luận. Anchor chứa đủ assertion context, không chỉ
một chữ số; parser lấy giá trị literal, type/unit/temporalRole phù hợp.

Raw question/caller context và giả định tình huống được nêu rõ là nguồn facts.
Normalized context, source law, draft, model rationale hoặc planned future facts
không tự trở thành elapsed/current facts. Giữ subject/negation/modality; conflict,
giá trị mơ hồ, thiếu unit, nhiều khả năng hoặc phủ định không parse được → U.
Không sửa anchor, suy số hoặc chọn occurrence tiện lợi để vượt validation.

**Literal/type validation không xác nhận anchor thật sự thuộc đúng biến.** Một
binding sai thuộc tính nhưng có cùng số vẫn là failure trong source audit.
Không gọi các bindings là “verified facts” hoặc coi coverage flag của binder
là bằng chứng đã hiểu toàn câu. Full question giữ nguyên bên cạnh questionParts.

Tách applicability: hỏi quy tắc/so sánh phiên bản, giả định riêng một tình huống,
và facts thực của caller. Không biến năm được nhắc trong câu thành khóa tuyển
sinh của người hỏi; không tự chọn bản mới nhất. Ngoài các target hẹp khai báo rõ,
không protected verdict về full eligibility hoặc full-question completeness.

## 7. Output, fallback, clarification và verifier

- Protected path chỉ cho câu đơn/multiple sections mà **mọi yêu cầu đều thuộc
  predicate hẹp đã khai báo**, scope binding không tranh chấp; vẫn phải rà nghĩa
  của scope, không lấy section count làm proof. Không hỗ trợ mixed protected/
  free-form answer trong v1.
- Trước khi chạy protected path: mọi source dependency dùng để kết luận phải
  thật sự visible ở selected evidence và qua own-node/page/quote guards. Rule
  catalog không được chèn hidden law vào context để “cứu” retrieval.
- Missing caller fact → renderer nêu đúng dữ kiện thiếu và điều kiện hẹp; không
  báo corpus không có căn cứ. Missing rule/dependency, applicability, exception
  hoặc disputed binding có reason khác nhau, không dùng một generic conditional
  kiểu “nếu X thì đủ điều kiện” cho mọi trường hợp.
- Không tạo slot SCORE/STATUS rồi giả thành PROGRAM/SUBJECT. Dùng CONDITIONAL
  section/câu trả lời có nguồn trong union hiện có khi chưa có slot public đúng;
  không fake một clarification slot hoặc mở rộng HTTP schema ngầm.
- Kết xuất protected scope hoàn toàn từ rule+facts+typed result. Không gửi thêm
  câu đó qua free-form generator để nó viết lại. Materialize thành GroundedDraft
  và citations hiện có; giữ tối đa20claims/section và2.000ký tự/claim,4sections.
  Overflow là controlled unsupported/output failure, không cắt điều kiện,
  chia nghĩa tùy tiện, tăng limit hoặc âm thầm bỏ sources.
- Existing semantic/holistic/citation/arithmetic verifier vẫn kiểm câu cuối;
  PASS không cứu một source/binding/kernel guard đã FAIL. Không auto-support
  literal quotes, không bỏ applicability/completeness hoặc đổi citation-link gate.
- Nếu verifier bác protected draft: không gọi free-form repair để ghi đè kernel.
  Giữ FAIL và abstain có diagnostic, không retry verdict để lấy PASS. Đây là
  thay đổi repair behavior **riêng profile thử**, không thay legacy bounds.
- Unsupported target được xác định trước execution → chạy **toàn bộ legacy**,
  không trộn hoặc ghép protected verdict với legacy text. Ghi private coverage
  UNPROTECTED và audit toàn answer như legacy; không hứa fallback đã được kernel
  kiểm. Khi đã vào protected path nhưng binding/source chưa đủ, không fallback
  để tìm một kết luận vô điều kiện dễ qua hơn.

Không thêm public response union/frontend requirement; private execution audit
ghi rule version, binding IDs, source hash, kết quả, coverage/reason và branch.
Rendering không thay thế mục tiêu giải quyết câu hỏi bằng dump nguyên văn luật.

## 8. Wiring, budget và rollback

Python opt-in dự kiến `typed_rule_execution=False`, không env/web switch. Giữ
Qwen3.5-4B EmpirioLabs/temp0/thinkingOFF và role budgets hiện hành; không đổi judge.
Common methods, Hybrid/Hierarchy và FAST/DEEP dùng cùng profile, cùng nguồn/cap.
Không kết hợp T113E/R1/G3B/sources-first hoặc reviewer research; conflict báo
trước network. Rollback false; old freezes/outputs giữ nguyên, không sửa ADR0088.

Binder là **bước LLM mới**, max2structured attempts, không giới thiệu như “không
thêm call”. Max32calls là trần toàn workflow bao gồm binder/router/verifier và
corrections; không thêm32calls riêng cho kernel. Reserve trước transport, hết
budget thì dừng có trace, không trả legal abstention để che cap failure. Không
retry semantic verdict. Không tự tăng context/output hoặc dùng thinking/model khác.

## 9. Vị trí code, style và verification dự kiến

Sau approval mới tạo module thực, không placeholder:

- `packages/rag_engine/src/edu_law_rag/workflow/rule_contracts.py`: typed schema,
  immutable source-to-expression loader/validator; không chứa đáp án từng câu.
- `rule_execution.py`: bounded evaluator thuần và kết quả/reason riêng.
- `rule_binding.py`: Qwen structured proposal + input-anchor validation.
- `rule_rendering.py`: deterministic protected text/draft compiler.
- Existing engine/runtime/common wiring giữ orchestration; test trong package
  test folders, rule artifact là derived data có review manifest. Eval harness
  sở hữu experiment/freeze/counter/reporting, không import ngược vào runtime.

Code/schema English, prompts Vietnamese, frozen extra-forbid models như repo.
Ví dụ giao diện cần đạt, **chưa tồn tại**:

```python
result = evaluate_rule(contract, bound_inputs)
draft = render_predicate_result(result, source_witnesses)
```

Offline acceptance bắt buộc:

1. RED tests tái hiện hai kiểu lỗi T113E cùng các contrast không theo năm/caseID;
   truth tables, unknowns, boundary, dimensions, temporal-role, negation/conflict,
   necessary-vs-sufficient và permission-vs-approval. Mutation sai operator,
   future→past, omission exception, wrong subject phải bị bắt.
2. Source-to-contract review riêng với PDF canonical, đủ ba bản cho hai nhóm;
   không dùng gold. Operator/threshold đúng không chứng minh dependency closure;
   ghi rõ excluded scope và unresolved interpretations. AI review phải gắn nhãn.
3. Unknown/foreign/clipped/hidden/sourcehash/wrongscope/oversized IDs và overflow
   không vượt guard. Scope laundering và wrong-property binding dù literal hợp
   lệ phải nằm trong adversarial controls; không gọi unit PASS là đã giải nghĩa.
4. Legacy OFF byte parity; cả common methods/branches/initial+repair paths/request
   isolation; protected không bị legacy repair ghi đè. REST/SSE union/default
   nguyên. Test unsupported fallback không được dùng để né safety audit.
5. Rootpytest/Ruff/mypy/source archive/freeze/independent review; không network
   trong unit tests, không .env/key output. Không commit/push.

Các lệnh có thật hiện nay (không bịa CLI/module tương lai):

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow packages/eval_harness/tests/test_common_baseline_workflow.py -q -p no:cacheprovider --basetemp=tmp/t113f/focused-new
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/t113f/root-new
uv run --locked --offline ruff check packages
uv run --locked --offline mypy --python-version 3.12
git diff --check
```

## 10. Một live envelope mới đề nghị duyệt, chưa cấp quyền

Sau offline/annotation gates, freeze8questions/4contrastpairs ×2fixed source
formats ×2profiles = **32slots, ≤1.024Qwen physical calls,32slot,8h,0judge**.
Giữ cùng evidence/order/model/outputbudgets giữa profiles, không live retrieval
hoặc inject rule dependencies thiếu vào evidence. Bộ source contracts khóa trước
control questions; hai lỗi cũ là regression, phần còn lại có paraphrase/scope/
facts khác nhưng vẫn development, không held-out. Tối thiểu4questions ở ngoài
protected scope để phát hiện fallback laundering/false coverage.

Gate không lấy số quote/coverage làm score: đủ32slots/lineage, zero experimental
workflowERROR/criticalfalsePASS, không regression ở legacy source-correct frames,
gain source-audited≥2/16matchedframes. Tách protected/unprotected outcomes để
không lấy kết quả fallback làm thành tích evaluator. Mọi materialclaim/citation/
omission đều được rà ở **final answer**, kể cả câu do binder chọn scope sai.

Đây là tolerance phát triển mới cần duyệt, không nới các gates cũ. Dừng khi
criticalfalsePASS, drift, auth/config/model, cap/deadline hoặc3transportfailures;
restNOT_RUN/no resume/reset/case-retry. Report phân biệt NOT_RUN/actualERROR;
chỉ aggregate paired frames được quan sát đủ, không gọi rawmissinggain là hiệu
quả. FAIL→OFF/report, không sweep hoặc mở batch200. PASS cũng chưa promote web
và không đủ chứng minh superiority; cần thí nghiệm công bằng riêng về Adaptive.

## 11. Always / Ask first / Never và điểm chốt

- Always: giữ hai nhánh/router, nguồn/scorer/gold/guards, legacy history, fairness,
  raw attempts và kết quả âm; cập nhật plan/todo khi dependency/contract đổi.
- Ask first: contract cụ thể này, thêm formalized-rule artifact/private schema,
  protected repair behavior và envelope mới; mọi scope expansion/promotion sau đó.
- Never: runtime lookup gold/benchmark answers, ifcase/yearthreshold trong code,
  gọi DeepSeek query-time, restartModal/fine-tune/ACD, sửa frozen T113E hoặc dùng
  phần cap còn lại. Không khẳng định “máy tính đúng” đồng nghĩa “hiểu luật đúng”.

**Cần duyệt một lần:** đồng ý corpus-specific protected-predicate adaptation với
giới hạn không xử lý full eligibility; formalization/source review, private
binding/renderer và fallback/repair semantics; và envelope32slots mới. Nếu user
chỉ duyệt offline thì không inference. Theo skill spec-driven, dừng sau đặc tả
để user review; chưa viết implementation, chưa claim quality hoặc tăng điểm.
