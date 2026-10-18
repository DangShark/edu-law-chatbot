# T117A — chẩn đoán từ saved traces trước sửa runtime

13/10/2026. COMPLETE trong phạm vi audit artifacts hiện có. ProviderCalls0;
không đánh giá lại300câu, không chấm lại hoặc sửa scores/labels lịch sử.

## Inventory và khả năng so sánh

| Run | Inputs/rows được đối chiếu | Điều kiện | Giới hạn |
|---|---:|---|---|
| T104 raw + saved judge | 150pairs,50questions ×3variants,135grounded rows | Qwen remote/Modal,08/10; DeepSeek judge; context36000bytes | Cấu hình lịch sử; không phải điểm EmpirioLabs/B1/B2/B3 mới |
| T104 source review | 70records/25caseIDs | Agent review lưu từ lượt cũ | Targeted development review; không là human audit toàn50 |
| T109 R1 controls | 8/8MEASURED,22physical attempts | EmpirioLabs Qwen4B; frozen requirements V1 | Evidence/draft cấp sẵn, không có candidate retrieval; hypothesis FAIL |
| T116 witness V3 | 32/32results,44physical attempts | DeepSeekofficial,temp0; frozen checklist | 20scored/12errors, calibration INCOMPLETE |

T104 có150unique method/case pairs,112ANSWER/23ABSTENTION/15ERROR. Expected
grounded135rows và15behavior rows. Các tập đã dùng phát triển; không gộp điểm
khác provider/profile thành một accuracy mới. SourceChecks trong review bind
3Markdown hiện hành:3/3hash khớp;99unique initial-draft citation nodes tồn tại
trong current Tree. Những kiểm này xác nhận provenance, không xác nhận semantics.

## T104 — toàn bộ workflow errors

B=BOOKRAG_ONLY, A=ADAPTIVE, H=HYBRID_ONLY. Raw key là
`workflowResponse.code` và `trace.stageTimingsMs`, không phải `errorCode`.

| Case | Methods | Stage lỗi | Context lưu | Phân loại |
|---|---|---|---:|---|
| pilot-019 | H | generation | 0 | PROVIDER_OUTPUT_ERROR; field/subtype UNKNOWN |
| pilot-027 | H | generation | 0 | PROVIDER_OUTPUT_ERROR; field/subtype UNKNOWN |
| pilot-060 | B,A,H | generation | 0 | PROVIDER_OUTPUT_ERROR; field/subtype UNKNOWN |
| pilot-067 | B,A,H | generation | 0 | PROVIDER_OUTPUT_ERROR; field/subtype UNKNOWN |
| pilot-146 | B,A,H | generation | 0 | PROVIDER_OUTPUT_ERROR; field/subtype UNKNOWN |
| pilot-158 | B,A | generation | 0 | PROVIDER_OUTPUT_ERROR; field/subtype UNKNOWN |
| pilot-195 | B,A | repair_generation | 57 | First gate MISSING_DOCUMENT_COVERAGE:2022, repair output lỗi; field/subtype UNKNOWN |

13generation errors trước audit không lưu selected-context snapshot. Trace có
retrieval stage nhưng context hiện0 không chứng minh không retrieval được nguồn.
Không phân loại13ca này là candidate miss/selection miss. T112 đã có giải pháp
lưu failure snapshots trong code hiện hành, hiệu quả live phải được đo ở v5.

## T104 — toàn bộ abstentions

| Case | Methods / n | Expected | Stage gây từ chối / đánh giá |
|---|---|---|---|
| pilot-019 | B,A /2 | CLARIFICATION | Clarification bị bỏ qua, draft thiếu dữ kiện; semantic gate chặn, repair không giải quyết. |
| pilot-020 | B,A,H /3 | ABSTENTION | Gate chặn suy diễn từ thời hạn chấm thi sang phúc khảo; response type khớp. Không suy đã chứng minh toàn corpus không có quy định. |
| pilot-090 | B,A,H /3 | ANSWER | CALCULATION_MISSING do heuristic lịch sử; draft áp dụng ngưỡng, không cần số mới. T113 cũ đã sửa loại lỗi này offline. |
| pilot-094 | B,A,H /3 | ANSWER | CALCULATION_MISSING lịch sử; B/A còn sai dữ kiện GPA trong draft nên không coi whole draft đúng. |
| pilot-197 | B,A,H /3 | ABSTENTION | Semantic incomplete/unsupported, response type khớp; corpus-negative chưa được audit lại trong lượt này. |
| pilot-209 | B,A /2 | ANSWER | Draft dương về điều kiện tiên quyết bị chặn; source review xác định chặn có cơ sở, không false rejection chỉ vì gold mong ANSWER. |
| pilot-243 | B,A /2 | ABSTENTION | Draft tự đặt quy tắc2học kỳ điểm rèn luyện; verifier chặn đúng, response type khớp. |
| pilot-257 | H /1 | ANSWER | UNSUPPORTED_CLAIM_1; issue không lưu rationale gốc, cơ chế semantic rejection UNKNOWN. |
| pilot-295 | B,A,H /3 | ANSWER | CALCULATION_MISSING cho riêng tiêu chí GPA; lỗi heuristic lịch sử, T113 đã có regression. |
| pilot-299 | H /1 | ANSWER | Cited rule hỗ trợ kết luận80%>70%, nhưng unsupported và repair không đổi; agent review nghi false rejection. Rationale gốc UNKNOWN. |

Tổng23rows khớp raw inventory. Phân biệt verdict có thể đúng với việc output
không trả lời đúng mục tiêu; không lấy expected response type làm legal label.

## Những PASS cần chú ý từ source review đã lưu

| Case | Methods | Bản nháp → verifier → final | Nguồn/giới hạn |
|---|---|---|---|
| pilot-012 | B,A | Trả phạm vi đơn vị/cá nhân thay khóa tuyển sinh → PASS → cùng lỗi | Context có Điều57(2010),47(2014),51(2022), full-context annotated recall1; lỗi target/omission. |
| pilot-068 | B,A,H | So sánh điều kiện chuyển trường sai → PASS → sai | Saved review đối chiếu2022Điều29/2014Điều25 và PDF; B/A được judge3/3 dù sai, judge false positive đã ghi. |
| pilot-179 | B,A,H | Gán1,59 không dưới1,60 → PASS → sai | Cited2014Điều41(1)(a) có ngưỡng đúng; lỗi áp dụng số, không thiếu nguồn. |
| pilot-213 | B,A | ĐiểmC được cải thiện → FAIL → repair vẫn cho phép → PASS | Source D/D+; repair không khắc phục lỗi kết luận. H cũng cho phépC và PASS. |
| pilot-279 | B,A | Giấy nháp thành khiển trách/trừ25% → PASS → sai | Source2014phân biệt cảnh cáo/trừ50%; H trả đúng theo saved review. |
| pilot-243 | H | Điểm rèn luyện bị đổi thành học lực → PASS → trả quy tắc sai | Behavior case, axes N/A theo protocol không làm answer đúng pháp lý. |

Đối chiếu raw draft/verdict/final trong lượt này, giữ nguồn canonical/Markdown
review lịch sử riêng. Không xem lại PDF hoặc rà toàn50 nội dung pháp lý trong
lượt này; không suy mọi method row ở các nhóm trên là cùng một mức sai.
Các ambiguity/omission khác chưa được audit giữ UNKNOWN. Không có tập nhãn mới.

## T109 R1 — phân lập lỗi hiện hành

Toàn8 verdict được đối chiếu với draft và saved requirement ledger:

| Control | Outcome | Layer / disposition |
|---|---|---|
| positive-three-version-lookup | PASS đúng kỳ vọng | Parsed/planned/reviewed; semantics của ba claims chưa thành general accuracy. |
| negative-uncited-exception | FAIL đúng kỳ vọng | Citation ownership thiếu RULE cần thiết; không kết luận reviewer phát hiện entailment. |
| negative-mixed-rank-boundary | FAIL đúng kỳ vọng | Ownership chặn ởE5; rationale còn tự gánGPA sai. |
| positive-exact-threshold-cause | PASS đúng kỳ vọng | Đúng mục tiêu “riêng học lại6/120 có làm hạ hạng”; rationale lại gọi3,70 là Khá. |
| positive-rank-and-exception | FAIL sai kỳ vọng | CALCULATION_INVALID_2: whole-claim parser bị prose có con số5% phá match. T113B sửa layout riêng. |
| negative-cited-exception-ignored | PASS sai kỳ vọng | Reviewer suy raGiỏi nhưng đánh supported cho claimXuất sắc; không kiểm chính claim. |
| negative-wrong-property-source | FAIL đúng kỳ vọng | Missing/uncited RULE, unsupported claim; không candidate retrieval diagnostic. |
| positive-assumption-permission | FAIL sai kỳ vọng | Reviewer lẫn truth-value của câu hỏi approval với tính đúng của answer phủ định. |

Planner có `inputAnchors=[]` ở một số tình huống; frozen IDs chỉ giữ nguyên
scope đã tạo, không chứng minh đủ tiền đề.7intermediate PROVIDER_OUTPUT_ERROR
được correction trong max2/role;15responses/22calls. R1 kết thúc FAIL, không
chạy lại cả controls sau T113B để đổi gate.

## T116 V3 — kiểm loại lỗi và mẫu số

12errors ở `cal-009/010/012/013/014/015/016/017/020/024/031/032`.
Mỗi ca2attempts; cả24responses có ít nhất một witness không bằng exact answer
slice. Các error thuộc judge output/ownership, không phải workflow/corpus miss.
20ca còn lại SCORED; chỉ dùng cho diagnostic, không suy32ca calibrationPASS.
Expected16positive+16negative, gateerrors0 bị vi phạm; scores output bị từ chối
không được lấy làm kết quả. T116E1 nên chuyển vị trí chuỗi cho server quản lý.

## Fingerprints đọc trong audit

| Artifact | SHA-256 |
|---|---|
| T104 raw150 | `8b9c30d76c68355919acfe068d159e4797cf2d3b11ae1ca480ce458a8bc82012` |
| T104 saved judged150 | `540b442b94fad41fc384be7b15d9c0912b5d4ef74bc41ae8d55e5f8a992c6629` |
| T104 targeted source review70 | `74ab009e32c3537e8b246bc47ff820d85b4124df08ac466c2ae55406755f7c53` |
| T109 original report | `0e449d2953426db4f9afc71bf45ee687f10558715c2a22df2a2fe611d2045057` |
| T109 attempts | `044be134360e17e2038d31ad7247ffff54929a39562a5a9d6df81b7938ec68ae` |
| T116 results32 | `68cafa2d130223c4ac769ed54f0c53756836a8806165fad93e63bb790e7db8f7` |
| T116 attempts44 | `620b3774cabc6062a887ad922f301004b639a1d2e3cbdfb091b57460d77d7de6` |

Paths: `tmp/t104/{answers-v1,judge-v1}/cases.jsonl`, `tmp/t104/source-review.json`,
`tmp/t109/requirements-original-live-v1/{report,attempts}.json[l]`,
`tmp/t116/witness-pair-live-v1/development/{case-results,judge-attempts}.jsonl`.
Entry sources: [T104 report](full-answer-stratified50-20261008.md),
[R1 report](t109-t116-next-mechanism-20261013.md).

## Quyết định tiếp theo

T113B sửa lỗi layout dùng chung. Cấu hình đo phải pin lại sourcecode/hash;
frozen R1/v4 vẫn là lịch sử, không bypass code-drift check bằng sửa manifest.
T109H1/T117B chuẩn bị technical matrix và diagnostic v5, PRE/POST phải có đúng
context/attempt lineage. Chưa đủ dữ liệu để chọn rebuild graph hay cải tiến
router. Live mới sẽ kiểm shared guard/trace fixes dưới cùng điều kiện bốn methods.
