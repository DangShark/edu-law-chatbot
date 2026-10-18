# T104 — Full answers Hybrid/BookRAG/Adaptive trên random50

Status: MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS, 08/10/2026.
Đủ 150 raw/150 scored pairs; 15 workflow ERROR giữ nguyên. Cả ba đạt 30/45 strict
theo judge. Source review phát hiện judge false positive, chưa có bằng chứng
Adaptive vượt baseline về chất lượng câu trả lời. Hai GPU inventories bằng 0,
kiểm tra cuối 18:55 VN ngày 08/10.

User yêu cầu08/10:50random từ gold300 nhưng đủ kiểu câu. Mẫu lấy trước calls,
không lựa chọn dựa trên performance và không thay labels/runtime/source.
Đây là candidate development, chưa có human review/held-out legal accuracy.

## Mẫu và protocol

Seed20261008, proportional quotas, rejection attempt9 chỉ theo metadata;
50unique families,13DIRECT/10SYNTHESIS_COMPARISON/22SCENARIO_CALCULATION/
2CLARIFICATION/3INSUFFICIENT_EVIDENCE.45grounded/5non-grounded.11formal,
37natural,2abbreviated;PROSE45/EXCEPTION25/FORMULA1/TABLE1 (sourceforms chồng
lấp);singlepassage23/multipassage12/multidocument10/none5;years2010:18,
2014:18,2022:20 (years chồng lấp). Random có ràng buộc, không phải IID50.

SourceSHA256 `6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`.
SampleSHA256 `5d5875beb2998b1a63deb954d5a0a652422faa02ed182a376efb8646618adf41`.
Nguyên records, IDs và metadata trong `tmp/t104/sample/`;không sửa gold300.

Mỗi method chạy question với empty runtime context; gold/reference/claims chỉ
cho scorer/judge. Hybrid/Book force duy nhất retrieval branch, common domain/
clarification/router reason/generation/verifier giữ nguyên. Adaptive qua router
và production escalation thật. FUSED/supportDISABLED/evidenceRerankDISABLED/
crossEncoderDISABLED. Không nối verifier T103, không thay QLoRA2B/4B.

Qwen3.5-4B remote serving ADR0061, L4FP8/BF16KV/nativecontext262144,
deepThinkingOFF; context budget36000UTF8bytes. Output limits decision1024,
planner1024,fast8192,deep16384;timeout600s. Giữ JSON strict/citation/EOS checks.
Independent judge `deepseek-flash`,temp0/topP1/maxTokens2048, không pinned
revision; promptSHA256 `7025b82b4925677b203a493bce1ebeb76a131f10cf66d84b92968ce403107801`.

Raw phase150pairs ghi `DEFERRED_JUDGING` placeholder, không phải score0.
Dừng/verify cả hai Modal GPU sau raw; saved consistent judge ADR0055 chấm mỗi
distinct input một lần, durable receipts/bounded attempts, không gọi Qwen.

Citation/reasoning/conclusion binary và strictAND trên45grounded; no-answer0.
5non-grounded N/A các axes/retrieval, behavior type riêng trên50 và theo type;
type match chưa chứng minh lời làm rõ/từ chối đúng nghĩa. Scorer2.2 là macro
recall required-claim groups trên canonical-visible evidence, @5 và fullcontext
biến K tách riêng. Không so Recall với accuracy. Errors/failures báo riêng,
không bỏ khỏi mẫu hoặc chọn lại best answer.

Trace lưu final context/response, initial draft/first verifier/repair draft/final
verifier, route/stage timings/calltokens. Chẩn đoán cause từ trace+source review
tách khỏi point scores; full recall không đủ để kết luận generator/verifier sai.

## Verification

RED→GREEN28focused; full1134testsPASS84,76s; RuffPASS, mypy171sourcefilesPASS;
PowerShellparsePASS. Mutation đưa deferred missing scores thành0 bị test bắt,
exact-byte restorePASS và restored focusedPASS.25source/index/launcher/sample
protected hashes trước live,195runtime/eval inputs trong frozen manifest.

## Artifacts

- [Plan](../../tasks/full-answer-stratified50-plan.md).
- `tmp/t104/sample/sample.json`, `sample-manifest.json`.
- `tmp/t104/answers-v1/{manifest.json,cases.jsonl,report.json}`: raw Qwen.
- `tmp/t104/judge-v1/`: consistent independent judge.
- `tmp/t104/{answers.stdout.log,answers.stderr.log,answer-launch.json}`.
- `tmp/t104/frozen-inputs.json`, `mutation-receipt.json`.

## Kết quả

150/150 pairs; 97 distinct judge inputs, 73 physical calls, 73 START/73 FINISH,
mỗi input cần provider có 1 attempt; 0 judge errors. 24 inputs còn lại được
NO_ANSWER/N/A locally. Judge exit 0, stderr rỗng, workflowCalls=0. Raw stderr
rỗng, stdout đủ 150, process kết thúc, cleanup thành công; detached launcher
không lưu historical exit code.

Variant report giữ `runStatus=INCOMPLETE` vì mỗi phương pháp có 5 workflow errors;
`postVerifierAnswer.status=COMPLETE` vì mọi eligible record đã có score.
Task đo hoàn tất với các lỗi đã quan sát; không sửa status trong artifact.

| Metric / denominator | Hybrid | BookRAG | Adaptive |
|---|---:|---:|---:|
| Citation accuracy /45 | 33/45 (73,33%) | 32/45 (71,11%) | 33/45 (73,33%) |
| Reasoning accuracy /45 | 31/45 (68,89%) | 31/45 (68,89%) | 32/45 (71,11%) |
| Conclusion accuracy /45 | 30/45 (66,67%) | 30/45 (66,67%) | 30/45 (66,67%) |
| Strict AND ba axes /45 | 30/45 (66,67%) | 30/45 (66,67%) | 30/45 (66,67%) |
| Đúng response type /50 | 38/50 (76%) | 40/50 (80%) | 40/50 (80%) |
| Workflow ERROR /50 | 5 | 5 | 5 |

45 grounded: Hybrid 36 ANSWER/5 ABSTENTION/4 ERROR; Book và Adaptive
37 ANSWER/4 ABSTENTION/4 ERROR. Grounded no-answer nhận 0. 5 non-grounded N/A
cho ba axes, kể cả 2 Hybrid ANSWER không phù hợp; type match chưa chứng minh
nội dung đúng. CLARIFICATION: cả ba 0/2; INSUFFICIENT: Book/Adaptive 3/3, Hybrid 2/3.

| Type | n | Hybrid strict | Book strict | Adaptive strict |
|---|---:|---:|---:|---:|
| DIRECT | 13 | 13/13 | 13/13 | 13/13 |
| SYNTHESIS_COMPARISON | 10 | 5/10 | 3/10 | 4/10 |
| SCENARIO_CALCULATION | 22 | 12/22 | 14/22 | 13/22 |

| Paired strict A trừ B /45 | Thắng | Thua | Hòa | Delta | Exploratory 95%CI |
|---|---:|---:|---:|---:|---:|
| Adaptive − Hybrid | 4 | 4 | 37 | 0pp | [−11,11;+13,33]pp |
| Book − Hybrid | 5 | 5 | 35 | 0pp | [−13,33;+13,33]pp |
| Book − Adaptive | 1 | 1 | 43 | 0pp | [−6,67;+6,67]pp |

20.000 paired bootstrap resamples trong từng type, quota 13/10/22, seed20261008.
CI có điều kiện trên constrained development sample, không chứng nhận held-out
legal correctness hoặc uncertainty của judge. Adaptive được judge ghi thắng
Hybrid ở 016/068/257/299, thua 012/158/209/279. **Thắng 068 có judge false positive**:
Book/Adaptive gán bài thi đánh giá năng lực cho 2022 và chấp thuận hai trường cho
2014. PDF canonical 2022 page29 xác nhận Điều29 khoản2 điểm c yêu cầu điều kiện
trúng tuyển cùng khóa tại nơi đến; PDF2014 page27 xác nhận khoản2 không có chấp
thuận này. Online verifier PASS và independent judge cho sai 3/3. Giữ auto score,
không công bố 30/45 là số câu đúng pháp lý đã được người kiểm duyệt.

| Diagnostic trên45 grounded | Hybrid | Book | Adaptive |
|---|---:|---:|---:|
| Macro required-group Recall@5 | 85,19% | 82,59% | 82,59% |
| Full final-context recall | 91,11% | 91,11% | 91,11% |
| MRR@5 | 85,37% | 72,93% | 79,33% |
| Có context snapshot | 41/45 | 41/45 | 41/45 |
| Median evidence count trong41snapshot | 11 | 42 | 29 |

4 grounded generation ERROR/method trước audit ghi context rỗng/recall0;
41 snapshot còn lại đều full-context recall1. Vì thế91,11% phản ánh cả việc
thiếu snapshot khi workflow hỏng, chưa chứng minh retriever thiếu căn cứ ở4case.
Không dùng bảng này thay retrieval-only run hoặc suy retrieval giảm soT97/T102.
K fullcontext thay đổi;@5 xét5evidence đầu, parent có thể chứa nhiều canonical
nodes. Chưa có precision được annotate.

Adaptive chọn20HYBRID/30HIERARCHICAL,0escalation qua router thật. Baseline vẫn
gọi common router rồi override retrieval branch, so tác động chọn nhánh dưới
cùng guards; chưa tối ưu baseline bằng bỏ router.

| 50workflow/method | Hybrid | Book | Adaptive |
|---|---:|---:|---:|
| Mean latency, giây | 58,94 | 98,50 | 79,86 |
| Median latency, giây | 35,44 | 46,62 | 40,11 |
| p95 latency, giây | 163,39 | 310,96 | 252,68 |
| Qwen calls | 221 | 278 | 255 |
| Prompt+completion tokens | 3.216.725 | 3.524.415 | 3.452.010 |
| Max prompt một request, tokens | 38.966 | 44.442 | 44.442 |
| Max tổng một workflow, tokens | 206.143 | 250.258 | 206.143 |

Tổng754calls/10.193.150tokens gồm mọi stage/bounded retry/repair. Workflow tổng
khác độ dài một context; prompt request lớn nhất44.442tokens. Chưa kiểm tải262K
trênL4. Fixed order Book→Adaptive→Hybrid, firstBook cold start; latency chỉ
descriptive. Judge receipt chưa lưu tokens; không suy tiền Modal/DeepSeek từ đây.
Raw launcher15:26:55VN, GPU bắt đầu15:32:11; cleanup18:45:39/18:45:44.
Judge18:46:08→18:48:04 sau GPU0; final metadata inventories18:54:59/18:55:03
vẫn0/0. Không gọi health endpoint sau stop.

Source review70targeted records/25case IDs: errors/abstentions/paired disagreements
và lỗi nội dung đã thấy; baMarkdown và PDF2022page29/2014page27,32. Canonical
PDF page1-based khác số in trong tài liệu; path/hash/page trong source-review.
Đây là agent audit, chưa human review toàn50câu. Các phát hiện bổ sung:

- 179/213: có ngưỡng1,60/D,D+ nhưng suy sai1,59không dưới1,60 hoặc điểmCđược
  cải thiện; verifier cho qua.279Book/Adaptive nhầm giấy nháp thành khiển trách25%
  thay cảnh cáo50%, nguồn2014đã kiểmMarkdown/PDF; Hybrid trả lời đúng.
- 295: GPA và hai lần cùng số25 làm predicate đòi phép tính dù premise chỉ dùng
  tiêu chíGPAhọc kỳ, không cần tính từ tín chỉF. Cả ba bịCALCULATION_MISSING.
- 195: personal graduation không được clarification; Book/Adaptive thiếucoverage
  2022bị chặn rồi repair outputERROR. Hybrid kết luận đủ2010/2014 và thiếu2022
  từGPA2,40, chưa biết program/điều kiện khác. Khác nguyên nhân shortcut019.
- 243: Book/Adaptive draft hallucinate2học kỳ nhưng bị chặn; Hybrid đổi điểm
  rèn luyện thành học lực rồiPASS. Source không hỗ trợ quy tắc đã trả lời.
- 299: Hybrid cite đúng điểmđ giới hạn70% nhưng bịunsupported, sửa không đổi
  và từ chối. Agent thấy kết luận80%không phù hợp được source hỗ trợ; semantic
  rationale chi tiết ngoài issue code không được lưu.

13/15ERROR ởgeneration trướcverifier/audit;2là195Book/Adaptive ởrepair sau guard
thiếu documentcoverage. RejectedJSON/subtype không lưu nên chưa xác định field
gây lỗi; completioncounts quan sát chưa chạmcap, chưa có chứng cứ hếtVRAM/context.
Trace repairAttempted đếm9/9/7(Book/Adaptive/Hybrid), providerstages10/10/7case:
195hỏng trước cập nhậtflag. Book/Adaptive1repair→ANSWER(213)vẫn sai;Hybrid0.
Safe refusals cho insufficient cases được tính riêng.

Ưu tiên tiếp theo: sửa tổng quát arithmetic intent và personal clarification;
lưu failure payload/validation reason/context snapshot/repair flag; kiểm threshold,
applicability,citation và repair; human calibration chojudge rồi held-out mới.
Test paraphrase ngoài50câu, bảo toàn phép tính thật; không whitelist benchmark.
Chưa triển khai các sửa runtime này trongT104. Không thêmmodel/nhánh, đổiAdaptive
thànhBook hoặc sửa gold/prompt/threshold/scorer sau xem kết quả.

AuditPASS:150uniquepairs/raw fields nguyên; publicsummary tính lại khớp;
195inputhashes+25protectedhashes nguyên;ZIP196filesSHAkhớp;sample/source nguyên;
73durableattempts đầy đủ,0judgefails. Verification trướclaunch1134tests/Ruff/
mypy171/PSparse/mutationPASS. `tmp/t104/audit-analysis.json` lưu script hash;
`tmp/t104/comparison.csv` có150rows. Source review và prompt diagnostic ởtmp/t104.

## Trace/source observations và prompt diagnostic

Trace đã cho thấy hai vấn đề khác nhau: câu hỏi đối chiếu khóa tuyển sinh
`pilot-012` có đủ annotated groups trong toàn context nhưng Book/Adaptive trả
lời phạm vi đơn vị/cá nhân; `pilot-068` so sánh chuyển trường gán sai điều kiện
2022 dù verifier PASS. Đây là quan sát agent đối chiếu Markdown, không phải
human-reviewed accuracy và chưa thay thế independent judge.

Ở `pilot-090`, cả ba nhánh có draft kết luận không đủ điều kiện vì C+ dưới B,
phù hợp Điều27 khoản4 điểm a2022, nhưng deterministic verifier chặn bằng
`CALCULATION_MISSING`. Predicate arithmetic xem GPA và hai số không phải năm
là yêu cầu phép tính, dù chỉ cần xét điều kiện. `pilot-094` cũng bị chặn khi
điểm thưởng vốn không áp dụng vào hạng tốt nghiệp theo Điều32 khoản1; tuy nhiên
Book/Adaptive còn ghi3,59 thay cho input3,58 nên không gọi toàn draft là đúng.
Không sửa predicate/prompt/labels giữa run.

Lỗi generation trước khi có verification audit không lưu selected-context
snapshot: evaluator hiện ghi recall0 với context rỗng dù trace có selected
evidence. Vì thế các số retrieval của full-answer run phải kèm giới hạn này;
không coi đó là bằng chứng retriever không tìm được gì.

Offline diagnostic gọi public generator bằng capture provider, không network,
để đo prompt dựng lại từ137final-context snapshots. Excerpts trích
dẫn đều hiện diện trong Evidence.text; không có căn cứ bị giấu khỏi scorer.
Budget36000UTF8bytes chỉ bao Evidence.text; serialized citableSources và metadata
làm user prompt của012/068 khoảng95–109KB, khác số tokens. Prompt dựng lại không
phải receipt request gốc và chưa chứng minh nguyên nhân sai. Tổng workflow tokens
qua nhiều request không phải độ dài một context. Chi tiết tạm ở
`tmp/t104/{source-review,prompt-size-diagnostic}.json`.
