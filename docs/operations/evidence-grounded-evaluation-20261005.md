# T86 — Clarification có căn cứ, router diagnostic và retrieval/answer

Ngày 05/10/2026. **COMPLETE_WITH_LIMITATIONS**: retrieval, full answers và
judge-consistency đã hoàn tất/audit; container Modal đã dừng.
[Plan/protocol](../../tasks/evidence-grounded-clarification-evaluation-plan.md),
[ADR-0054](../decisions/0054-evidence-grounded-clarification-and-budgeted-union.md).

Review nguồn T90 (06/10/2026): [scenario v6 cần sửa trước khi chốt gold](gold-v6-source-review-20261006.md).
Scores/snapshots T86 dưới đây giữ nguyên theo reference/group labels cũ;
review này không sửa hoặc chấm lại output của bất kỳ phương pháp nào.

## Implementation đã kiểm

- Clarification trước retrieval chỉ tạo pending; gate sau retrieval xác nhận
  required trên quote/evidence thật, missing slot ảnh hưởng ý đang hỏi và không
  thể trả hữu ích theo điều kiện. Không evidence thì abstain. Known-slot/schema/
  grounding không hợp lệ fail closed. Không thêm phrase regex; bỏ bypass tuyệt
  đối limited-condition khi câu cũng có personal eligibility.
- BookRAG bỏ cutoff lần hai ở merged union; per-subquery ranking/số subqueries
  bounded, nguyên nhóm clause/points và budget 36.000 text bytes giữ nguyên.
- Router-only diagnostic tách riêng; production vẫn qua clarification/router.
- Full-answer fixed branches giữ domain/clarification/generator/verifier/repair;
  chỉ đổi grounded branch, giữ router reason/confidence/context và reasoning policy.
  Fixed Hybrid không escalate. Router domain call được tính vào baseline usage.

14 independent reproductions có RED→GREEN. Bộ kiểm cuối **920 tests PASS**,
Ruff PASS, mypy 147 source files PASS; `tmp/t86/verification.xml`. Không bỏ/skip
test hoặc nới citation/schema. Answer-runner tests được viết song song và lần
đầu GREEN; không gán bằng chứng RED cho phần này.

## Run đã khóa

Preflight: pilot181/scenario50, unique IDs và canonical evidence references hợp
lệ; 171 input hashes mỗi manifest, source snapshots, judge config hợp lệ.
QuestionContext rỗng; gold/reference chỉ vào scoring/judge, không chatbot.
Scorer 2.2 giữ nguyên. Paths:

- `tmp/t86/retrieval-pilot181-v2/`: 4 × 181 intended records.
- `tmp/t86/retrieval-scenario50-v2/`: 4 × 50 intended records.
- `tmp/t86/answer-scenario50-v2/`: 3 × 50 intended full-answer records.
- `tmp/t86/gpu-cleanup.json`: chỉ proof idle khi inventory cuối rỗng.

v1 dừng trong khởi động trước bản ghi benchmark đầu, sau khi phát hiện forced
answer branch cần giữ nguyên router semantics; v2 mới là run được dùng.
Book pilot-001 lần đầu v2 gặp PROVIDER_RATE_LIMIT/HTTP429 khi host vừa ready;
attempt gốc giữ trong journal, bounded retry cùng frozen source đã thành công.
Không thay code/ranking theo scores trong run. Frozen v2 đã hoàn tất và được
audit trước khi promote riêng evaluator của ADR-0055; runtime RAG không đổi.

## Retrieval hoàn tất — protocol 2.2

Đủ 4 × 181 + 4 × 50 = **924 unique records**. 925 attempts do Book pilot-001
HTTP429 được retry một lần cùng frozen inputs và thành công; attempt gốc giữ
trong journal. Tất cả variants COMPLETE, không còn latest error. Audit tính lại
924 saved scores/context, kiểm 171 input hashes mỗi manifest, budget và snapshots
đều PASS. Đây là recall của căn cứ hiện trong selected text, không phải answer
accuracy, precision đầy đủ hoặc độ đúng pháp lý.

| Điều kiện | Pilot181 final recall | Đủ nhóm căn cứ | Scenario50 final recall | Đủ nhóm căn cứ |
| --- | ---: | ---: | ---: | ---: |
| BookRAG-only | 98,68785% | 178/181 | 100,00% | 50/50 |
| Adaptive production | 97,72099% | 175/181 | 100,00% | 50/50 |
| Hybrid-only | 94,77440% | 164/181 | 98,00% | 49/50 |
| Router-only diagnostic | 97,72099% | 175/181 | 100,00% | 50/50 |

Adaptive đi qua router thật: pilot 114 Hybrid/67 Book, scenario 11 Hybrid/39 Book.
Không ép nhánh hoặc dùng oracle chọn kết quả tốt hơn. Router-only bỏ clarification
để đo diagnostic riêng; không thay điểm Adaptive production.

Trên pilot, router-only so Hybrid: 11 thắng, 0 thua, 170 hòa, ròng **+2,94659
điểm phần trăm**. So Book: 1 thắng, 5 thua, 175 hòa, ròng **−0,96685 điểm phần
trăm**. Câu pilot-021 là lợi ích của Hybrid route; router còn bỏ lỡ căn cứ Book
ở pilot-008/060/072/139/143. Scenario: router-only bằng Book ở cả 50 câu, hơn
Hybrid một câu (pilot-244), ròng +2 điểm phần trăm. Không có routing gold labels
nên đây là giá trị retrieval/cost của router, không phải routing accuracy.

Adaptive và router-only có cùng final recall từng câu trên cả 231 grounded cases.
17 ca scenario từng bị hỏi PROGRAM ở T85 giờ READY với đủ căn cứ: post-gate cho
phép trả theo điều kiện thay vì hỏi dữ kiện không cần cho kết luận đang hỏi.
Điểm Adaptive scenario tăng 64,66667% → 100%; không suy ra gate vô ích ở các câu
ngoài phạm vi/cần clarification thật. Grounded union sửa pilot-244 cho Book và
Adaptive từ 1/3 → 1; Hybrid vẫn 0.

Một suy giảm được giữ nguyên: pilot-150 Book/Adaptive giảm từ 1/3 xuống 0.
Planner và rankedFamilyIds của Book giống T84; selected text tăng 22.100 →
35.872 bytes. Union rộng hơn lấp budget trước ancestor expansion, các Điều cha
bị loại và quote gold không còn hiện trong text của đúng document. Đây là mất
nội dung thật, không chỉ sai ID. Không sửa ranking/cap theo ca này giữa run;
cần đánh giá toàn bộ matrix và tác động đến answer trước quyết định tiếp theo.

So T84, Book pilot giảm ròng 0,04604 điểm phần trăm: pilot-008 tăng .375 → .625
nhưng pilot-150 giảm 1/3 → 0; Adaptive giảm 0,18416 điểm phần trăm do pilot-150.
Không tuyên bố union cải thiện mọi bộ dữ liệu. Cần selector giữ căn cứ điều cha
khi cạnh tranh budget, thiết kế/test tổng quát và run mới; không hardcode case ID.

## Chi phí retrieval và clarification

| Dataset/điều kiện | Calls (mọi attempts) | Qwen tokens quan sát | Max prompt/call | Median total stage |
| --- | ---: | ---: | ---: | ---: |
| Pilot Book | 182 | 77.604* | 380 | 9,22 s |
| Pilot Adaptive | 332 | 301.200 | 1.166 | 10,60 s |
| Pilot Hybrid | 0 | 0 | 0 | 0,21 s |
| Pilot router-only | 248 | 237.505 | 1.166 | 3,25 s |
| Scenario Book | 50 | 22.441 | 356 | 10,12 s |
| Scenario Adaptive | 128 | 338.346 | 16.157 | 13,98 s |
| Scenario Hybrid | 0 | 0 | 0 | 0,23 s |
| Scenario router-only | 89 | 75.370 | 1.146 | 12,20 s |

*HTTP429 không có usage nên tổng Book pilot là lower bound. Context budget vẫn
36.000 UTF-8 text bytes. 338.346 là tổng nhiều câu/calls, không phải một context.
17 clarification-grounding calls tiêu 244.921 tokens (72,39% tổng retrieval của
Adaptive scenario); max prompt 16.157. Gate có căn cứ sửa lỗi chặn, nhưng chi phí
còn cao. Chưa đổi gate/rubric giữa frozen run; giảm context phải giữ đúng căn cứ
cho slot và đánh giá riêng. Calls của answer/generator/verifier chưa nằm bảng này.

Artifacts: `tmp/t86/retrieval-pilot181-v2/` và `retrieval-scenario50-v2/` có
manifest, source snapshot, cases journal, report, comparison.csv, analysis,
audit.json và context-change-diagnostics. Full-answer v2 đã hoàn tất;
không dùng retrieval 100% để suy ra câu trả lời đúng 100%.

## Full answers scenario50 — raw-v2

Đủ **150/150 records**, 50 mỗi variant; 0 workflow/service/judge failures.
116 ANSWER, 34 ABSTENTION; không loại abstain khỏi mẫu số. Independent judge
DeepSeek dùng `FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE`, khác runtime verifier Qwen.
Mỗi baseline full-answer vẫn qua domain/clarification guard và verifier chung;
chỉ ép grounded retriever, nên chi phí router guard vẫn được tính.

| Điều kiện | ANSWER / abstain | Citation | Reasoning | Conclusion | Strict 3/3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BookRAG-only | 38 / 12 | 66% | 66% | 66% | 66% |
| Adaptive production | 38 / 12 | 68% | 68% | 66% | 66% |
| Hybrid-only | 40 / 10 | 70% | 68% | 62% | 62% |

Đây là automated scores trên candidate development. Raw-v2 còn phương sai
judge giữa input giống nhau; không dùng chênh lệch 2 điểm phần trăm để kết luận
giá trị router. Bảng consistency-v3 được báo riêng bên dưới.

Audit trước promote evaluator: 150 contexts được tính lại, 171 frozen input
hashes và shared snapshot khớp, 146 canonical citations được kiểm, report summary
khớp saved records. Audit này kiểm provenance/metric, không xác nhận ngữ nghĩa.
Artifacts tại `tmp/t86/answer-scenario50-v2/`: cases/report/comparison/analysis,
`audit.json`, `judge-input-audit.json`, `no-answer-diagnostics.json`.

### Vì sao đủ căn cứ vẫn chưa trả lời tốt?

**Cả 34 abstain có final-context recall = 1**, đều thử repair rồi vẫn FAIL.
21 lượt còn `CALCULATION_MISSING`, 13 lượt còn `UNSUPPORTED_CLAIM_1/2`.
26/34 repaired drafts giống hệt initial draft. Không phải service error hoặc
context overflow. Book/Adaptive repair 13 ca mỗi loại, Hybrid repair 12; chỉ
1/1/2 ca tương ứng chuyển thành ANSWER sau repair.

Lỗi cụ thể trong verifier arithmetic cũ: `_needs_visible_calculation` bật khi
câu hỏi khớp `GPA/tính/tỷ lệ/...` và có ít nhất hai số ngoài năm 2000–2100.
Nó không phân biệt yêu cầu tính một giá trị với đối chiếu điều kiện/ngưỡng. Ví dụ
pilot-218 hỏi GPA 1,90 và đăng ký 20 tín chỉ có được giữ nguyên không. Draft đã
nêu điều kiện dưới 2,00 và giới hạn 18 tín chỉ, nhưng bị chặn chỉ vì thiếu claim
`Phép tính:`; repaired draft không đổi. Tương tự có câu hỏi điều kiện chương
trình thứ hai, tài năng, nghỉ tạm thời hoặc chuyển trường. **Đây là heuristic
hardcode cũ có false-positive về nhu cầu arithmetic**, không phải regex mới T86.
Trong bảy câu bị lỗi này ở cả ba variants, pilot-243 thực sự cần tính số tín chỉ;
không thể tắt kiểm arithmetic chung để tăng điểm.

Các unsupported claims cần review riêng draft ↔ đúng quote/node ↔ semantic
verifier; chưa kết luận đó là lỗi sinh hay false rejection. Verifier chỉ trả
supported/complete/applicable/granular, feedback repair chủ yếu là issue code
và hướng dẫn chung, không có lý do ngữ nghĩa/đoạn nguồn giải thích lỗi. Không nới
verifier hoặc thay generation trong frozen run để lấy điểm đẹp.

### Chi phí full workflow

| Điều kiện | Qwen tokens quan sát (50 câu) | Max prompt một call | Max tổng một câu |
| --- | ---: | ---: | ---: |
| BookRAG-only | 3.396.851 | 34.975 | 139.544 |
| Adaptive production | 3.396.922 | 34.975 | 139.544 |
| Hybrid-only | 3.098.765 | 35.078 | 135.719 |

Tổng của một câu cộng router/planner/generation/verifier/repair, không phải
context dùng chung. Mỗi role là request riêng. Generator prompt ngoài selected
text còn chứa `citableSources`, covered nodes và schema; 36.000 text bytes không
đồng nghĩa 36.000 prompt tokens. Chưa có billing/token usage đầy đủ của judge.

## Kiểm soát consistency của judge — T86E hoàn tất

Raw-v2 của pilot-201: Book và Adaptive có answer, citations và full judge context
giống hệt nhau, nhưng lần chấm riêng cho C/R/K 0/0/0 và 1/1/1. Không thể quy chênh
lệch này cho router/retrieval. Audit toàn bộ 150 records xác nhận **100 input
khác biệt, 50 duplicate groups**, trong đó **5 nhóm có raw scores bất nhất**.
Giữ nguyên raw run; sau v2/source audit/GPU cleanup đã chấm mọi input khác biệt
một lần và map về đủ 150 records trong artifact v3 riêng. Không chấm lại riêng
baseline thua hoặc chọn best-of.
[ADR-0055](../decisions/0055-consistent-judge-inputs.md) quy định identity, lineage,
denominators và giữ rubric/model/context policy. Lượt này không gọi Qwen/Modal.

Bản evaluator tách biệt và bản promote hiện tại đã qua **968 rag/eval/query
tests**; 48 focused tests, Ruff PASS, mypy **148 source files** PASS, review độc
lập đã xác nhận các required findings được sửa. Tests
tái hiện receipt replay/attempt budget, cached-score binding, output link/nonregular
và mất manifest; CLI guard mutation cũng bị tests bắt. Không sửa source của v2
đang chạy. Actual prompt parity với frozen judge đã kiểm offline trên **150
saved records**, không gọi mạng. Sau v2 audit mới promote bốn evaluator modules;
runtime retrieval/generation/verifier không đổi.

| Điều kiện | Citation v3 | Reasoning v3 | Conclusion v3 | Strict 3/3 v3 | Strict raw-v2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BookRAG-only | 66% | 66% | 66% | 66% (33/50) | 66% |
| Adaptive production | 68% | 68% | 66% | 66% (33/50) | 66% |
| Hybrid-only | 70% | 70% | 64% | 64% (32/50) | 62% |

V3 COMPLETE cả ba variants, không failed judge inputs. **78 API attempts**,
tất cả một attempt mỗi input cần API; 22 local NO_ANSWER identities không gọi
judge. Map về 116 SCORED và 34 NO_ANSWER records, mẫu số vẫn 50 mỗi loại.
4 records đổi ít nhất một C/R/K score so raw-v2; không sửa answer, context,
citations, trace hoặc verification audit. Same-input/same-score, original fields,
source lineage, canonical prompt identities và report summary đều audit PASS.
`workflowCalls = 0`; không khởi Qwen/GPU trong T86E.

Paired Strict: Adaptive so Book **1 thắng / 1 thua / 48 hòa**, delta 0; so Hybrid
**4 thắng / 3 thua / 43 hòa**, delta +2 điểm phần trăm. Chỉ hơn một câu ròng trên
50 development cases, chưa đủ kết luận Adaptive vượt trội hoặc thắng có ý nghĩa
thống kê. Dedupe kiểm soát bất nhất input giống nhau; không chứng minh judge
đúng ngữ nghĩa hoặc ổn định giữa các lần chạy khác nhau.

Artifacts v3: `tmp/t86/answer-scenario50-consistent-judge-v3/` có
`manifest.json`, `groups.jsonl`, `judge-attempts.jsonl`, `cases.jsonl`,
`report.json`, `comparison.csv`, `analysis.json`, `audit.json`.
Kiểm tra root suite tại `tmp/t86/verification-consistent.xml` (968 PASS,
0 failures/errors/skips; một Starlette deprecation warning có sẵn).

## Hướng tiếp theo từ kết quả

1. **Sửa contract arithmetic và repair trước khi mở rộng retrieval.** Phân biệt
   tính giá trị mới với đối chiếu ngưỡng đã cho; dùng synthetic tests cho GPA,
   tỷ lệ và dữ kiện số, giữ validation phép tính thật. Không whitelist câu/ID
   hoặc xóa `CALCULATION_MISSING` chung. Review draft bị semantic reject, rồi
   bổ sung feedback có quote/node và lý do có cấu trúc khi có căn cứ.
2. **Giữ đủ căn cứ khi chọn context.** Union hiện tăng recall scenario nhưng có
   regression pilot-150; cần bảo vệ parent/exception/applicability dependency
   trong budget bằng contract chung, đồng thời giảm đoạn không liên quan. Không
   tăng context để che vấn đề; đo lại retrieval và full answers trên run mới.
3. **Giảm chi phí clarification-grounding và kiểm giá trị router.** Chọn context
   phục vụ slot cần xác nhận, giữ quote/provenance; router hiện hơn Hybrid về
   coverage nhưng chưa hơn Book trên pilot, thêm nhiều calls. Chưa có cơ sở bỏ
   router hoặc tuyên bố Adaptive vượt mọi baseline từ phép đo này.
4. **Kiểm chứng ngoài development.** Human review draft/answer và annotation
   mới, tách held-out khỏi hai bộ đã debug; Graph baseline cần matched corpus,
   budget và judge riêng. ACD/QLoRA chưa thay đổi, chưa được dùng để giải thích
   hoặc cải thiện số liệu T86.

Đây là thứ tự đề xuất cho lượt tiếp theo, chưa triển khai trong frozen T86.

## Vận hành kết thúc

Container `ta-01M46444J8E20PMV38J9BD2ZXR` được graceful-stop lúc **20:52:23
05/10/2026 (Asia/Saigon)** sau Qwen run; inventory sau đó rỗng. T86E chỉ gọi
independent judge. Cleanup cuối lúc **20:58:05** xác nhận `containersAfter: []`:
`tmp/t86/postprocess-gpu-cleanup.json`. App vẫn deployed và có thể tự khởi khi
người dùng gửi request mới; báo cáo này xác nhận không còn GPU container chạy.

## Giới hạn

Cả hai bộ là CANDIDATE_UNREVIEWED/development. Independent automated judge khác
runtime verifier PASS và human-reviewed legal correctness. Precision chưa đủ
nhãn relevance; không claim thắng Graph baseline hoặc held-out generalization.
Expanded union có thể thêm nhiễu; full-answer evaluation kiểm tác động này.
Existing intent regex vẫn là tín hiệu pre-gate; không tuyên bố loại mọi hardcode.
Token telemetry chỉ gồm Qwen runtime; adapter independent judge chưa lưu đầy đủ
usage token. Latency của lượt tuần tự với cache dùng chung và audit offline chạy
cùng máy không phải benchmark tải/concurrency có kiểm soát.
ACD và QLoRA không đổi trong T86.
