# Sau T129 — kế hoạch cải thiện có điểm dừng

## Hướng hiện hành 15/10 — T135 → T136 → T137 đã được user chốt

**16/10: T135_COMPLETE_OFFLINE / T136_CLOSED_QUALITY_FAIL / KEEP_OFF / T137_BLOCKED.**
T1362outputs/8Qwen/0judge,142NOT_RUN; dừng candidateunsupported publicrelease,
đã primaryaudit và đối soát351inputs/321authored/5rawseals/6auditfiles/2bindings.
Typedgrounding chưa được exercise, lỗi observed ở common generation/verifier
bỏ điều kiện Điều19. [Report](../docs/operations/t136-typed-clarification-controls-20261016.md).
Không suy hiệu quả compiler hoặc Adaptive superiority; T128/T133/AITeamVN
giữ nguyên, không re-embed. NEXT là quyết định sau FAIL, chưa mở mechanism/live
mới. Các NEXT T136B dưới đây là checkpoint trước closure, không chỉ dẫn chạy.

**Xử lý một nút nghẽn có tỷ trọng lớn → kiểm độ đúng chung → đo lợi ích riêng
của Adaptive.** [Task plan chi tiết](postretrieval-bottleneck-plan.md) và mục
đầu [plan](plan.md)/[todo](todo.md) là nguồn điều phối hiện hành.

T135A đã replay đủ54errors/141attempts với0hash/error mismatch; chọn và triển
khai typed mode/sourceRef/callerRef theoADR0095, giữ guards/generator/verifier.
Root3109PASS/Ruff/mypy268/BookRAGPASS; candidateOFF,0newinference.
NEXT T136B sau envelope/freeze mới: kiểm chung với LEGACY vàsource-reference-only,
rồi chỉ khi đạt mới đo N/H/T/A ở T137. Qualification judge
kế thừa T132B/T116, không lấy điểm provisional làm chứng nhận chất lượng.
Runtime LEGACY/Hybrid+Hierarchy+router, T128/T133/pinnedAITeamVN giữ nguyên.
T135implementation offline đã xong; live/quality chưa đạt. T136A chuẩn bị24cases/
48frames/30source-review rows, adjudication thay judge chưaqualified. Envelope
144workflow/4608Qwencap/0judge đã được user duyệt16/10; T136B triển khai runner,
kiểm offline rồi freeze/live/audit và đóng C liên tục. Các envelope cũ đã đóng.

## Hồ sơ trước T135–T137 — kết quả giữ nguyên, NEXT cũ được thay thế

Các phần bên dưới bảo toàn diễn biến T129–T134. Những câu “hiện hành”, NEXT,
RUNNING hoặc đề xuất ANSWER_LED mô tả thời điểm cũ, không cấp quyền chạy tiếp.

## T134 — CLOSED / QUALITY_FAIL / KEEP_OFF

A24reject/26Qwen;B27audited/119Qwen/69NOT_RUN,confirmedunsupportedslot27.
Total145/0judge.13completedpairs:1gain/1regression/11ties/net0;candidateERROR1.
Rawcounter0bỏsótunpaired27 đượcreconcileobserved1, khôngsửaraw. Hậukiểm354input/
318authored/7rawseals/81auditfiles/27bindingsPASS. CandidateOFF. CácđoạnRUNNING
vàchuỗichờduyệtbêndưới làhistoricalcheckpoints, khôngquyềnresume/retry/carry.
[Report](../docs/operations/t134-answer-led-recheck-20261015.md). Hướng kế tiếp
đã được user chốt là T135–T137 ở đầu file; không mở graph/ranking/router hoặc
prompt/profile sweep từ hồ sơ T134. GiữT128mapping/tree/pinnedAITeamVN;khôngre-embed.

Supersedes các dòng NEXT/chờduyệt dưới đây: user đã duyệt kiểm nguyênANSWER_LED_V1
với freshA24/48calls → conditionalB96/3072calls,0judge,8hstage/audit900s,
no reset/resume/retrywholecase. Cùng recipe/context/order/labels/gates T130C,
39mechanism/recipe và175runtime/source files byte-identical. Chỉharness identity
vàfileaudit handshake thay đổi.3044root/Ruff/mypy267/BookRAGPASS trướcfreeze mới
354inputs/318authored. A đangchạy; B chưa đủdependency. GiữT130Cclosed vàcandidate
OFF; saumộtcycle báo source-correct pairedgain/regression/safety rồigiữOFF hoặc
đề nghị measurement riêng, không mở thêm prompt/profile sweep để cứuđiểm.

## T133 — Mapping review theo yêu cầu user đã hoàn tất (15/10)

Trước can thiệp mới, đã kiểm3979pairs/3views vàT128node/source reviewreplay;
primary đọc247priorityentities/559bindings. Không có mappingdefect xác nhận:
giữT128/Tree/mapping/config/vectorbytes, không tạo version giả hoặcre-embed.
Active3970pairs loại6retired và3docroot đúngpolicy. Root3028PASS/1warning,
Ruff/mypy264/BookRAG/consumerPASS;20bundle+47protectedhashes/T132Crawseals nguyên.
[T133report](../docs/operations/t133-mapping-review-20261015.md) vànotes phân biệt
fresh/inherited/automatic integrity, khônglegalcertification/all-mentionproof.
TaskT133COMPLETE, chưa có score/gain mới. Hướng T132C bên dưới giữ nguyên:
ANSWER_LED chỉPROPOSED/chờduyệt, không mở vòng graph/ranking/router mới.

## T132C hiện hành15/10 — COMPLETE_DIAGNOSTIC, chưa vượt Hybrid

Đã smoke8/39Qwen,dev200/1106Qwen,360savedstages/83DeepSeek(117unique inputs).
405inputs/seals/counters/source/judge replayPASS;321sourcefiles/47protected
hashes nguyên. Sourceaudit24pairs/21cases khóa trước scores,24hashes khớp;
3falsePASS/9actualANSWER được rà, không judgequalification. Hậu kiểm49testsPASS
với explicit freshbasetemp sau lỗiACL ởdefaulttmp, không sửa code/assertions.

N/H/T/A rawRecall@5=90,37/89,63/86,67/86,67%;StrictPOST=20/21/16/20/45;
cả6adjustedCI chứa0. A/T rawcoverage100% nhưng23/45A khôngANSWER;54/55ERROR
ởclarification_grounding. H/T bothwrong23,T-only1theojudge và targetedreview
thấy thiếu ý. Vì vậy chưa ưu tiên router/ranking tuning; source audit thấy cả
falseabstention và lọt đáp án thiếu, không bỏ guards để tăng score.
[Báo cáo](../docs/operations/t132c-branch-contribution-20261015.md).

Đóng measurementT132C, không đóng quality/T116/final. Giữ T128/AITeamVN và
AdaptiveHybrid+Hierarchy+router,LEGACYdefault/ANSWER_LED_V1OFF. **NEXT duy nhất
PROPOSED/chờ user:** kiểm nguyên ANSWER_LED_V1 sau audit-transport/binding
hardening; cần regression/control/protocol/freeze/quyền mới, không resumeT130C
hoặc thêm profile/prompt sweep. Shared candidate phải kiểm công bằng baseline
và source-correct/safety, không chỉ giảmERROR hoặc tăng provisionaljudge.

## Hồ sơ envelope T132C — đã được kết quả trên thay thế

User duyệt hướng phép đo và envelope mới: smoke8≤256Qwen → conditional200≤6400
Qwen → saved360PRE/POST≤720DeepSeek attempts,32calls/workflow/8hbatch/temp0/
thinkingOFF/no retry case/carry/resume/reset. [ADR0094](../docs/decisions/0094-current-data-branch-contribution-measurement.md)
và [protocol](../docs/evaluation/t132c-branch-contribution-v1.md) thay trạng thái
PROPOSED/chờ quyền cho phép đo LEGACY bên dưới; không mở lại T130C hoặc đổi
candidate gate. Judge vẫn provisional + source audit24random pairs mù tên method.

Technical3.016root/129focusedPASS,Ruff/mypy265/BookRAGPASS; freeze405inputsSHA256
`12fc1c241fb75a8f2f828360c69db8653eac9f7c9eeca726512bff156d230668`,
snapshot321files. Live chain đã khởi động, chưa kết quả/gain. Chỉ evaluation
owners thêm identity/raw reporting/audit packets; production không đổi. Đây là
đợt phân rã để quyết định, không vòng sửa mới. Checkpoints T130C bên dưới là hồ
sơ candidate OFF, không phải NEXT của phép đo T132C.

15/10/2026. **T130C_TECHNICAL_COMPLETE / CONTROLS_INCOMPLETE / CANDIDATE_OFF.**
StageA24reject/26calls; B2workflowoutputs/8calls rồi primary-auditstdin lỗi
JSONDecodeError,94NOT_RUN. Tổng34Qwen/0judge; khôngprovidererrors. Candidate giữ
OFF vì chưa đủ nghiệm thu; không đổi fatalreport/resume/reset. Chưapairedgain.
**Rà hướng đi15/10 theo yêu cầu user:** không thêm can thiệp chất lượng hoặc
feature. Nếu đo tiếp cùng candidate, audit-input hardening chỉ là prerequisite
hạ tầng cần test/slot-output binding, không phải bằng chứng chất lượng. Protocol/
freeze/quyền mới cần duyệt trước live; không chỉnh prompt theo output đã thấy.
Nếu không chọn thử candidate tiếp, trình protocol N/H/T/A trên LEGACY ổn định;
không để một candidate INCOMPLETE chặn đánh giá kiến trúc vô thời hạn. Đây là
đề xuất, không thay protocol đã khóa hoặc tự mở T132C. T132B chuẩn bị offline
độc lập; qualification live vẫn cần contract/quyền. Xem plan/todo hiện hành.

ADR0093/contract/missingFacts và conditional A→B envelope đã được user duyệt;
implementation/verification/A đã xong, B dừng và đã đóng OFF. Các caps/chuỗi A→B
bên dưới mô tả lượt lịch sử, không là quyền tiếp tục. Confirmed falsePASS/fatal
giữ NOT_RUN; không retry whole case hoặc reset/carry budget.
User duyệt dùng T128, kiểm embedding và pilot12×5; phần đó đã hoàn tất. File này
cập nhật đường nghiên cứu sau kết quả, **không cấp budget mới hoặc tự duyệt đổi
contract/quality gate**. Giữ Hybrid+Hierarchy+LLM router, Qwen4B/Empirio query-time,
official DeepSeek judge/data-building, AITeamVN pinned. Không finetune/ACD/Modal.

User đã duyệt và diagnostic đã thực hiện xuyên suốt:60workflow/120stages,
34groundingresponses,45cases same-family/284localvectors với45/45parityT129,
120judgeinputs exact/replay27physicalcalls. [Báo cáo đầy đủ](../docs/operations/t130-t132a-diagnostic-20261015.md).
Đề xuất đầu tiên: đặc tả answer-led common workflow để xử lý shared failures;
giữ ranking khi đo candidate đó. Stage textRRF→Skyline/merge có giảm MRR nhưng
chưa cô lập PPR; judge đã nhận reference chứa những ý bị bỏ sót, không đủ lý
do lặp checklist/witness. **T130B/T131C design được duyệt; T130C technical đã xong,
controls chưa đủ và candidate OFF.** Chưa chứng minh gain chung hoặc riêng Adaptive.

[Contract ANSWER_LED_V1](../docs/specs/t130b-answer-led-common-workflow-v1.md),
[ADR0093](../docs/decisions/0093-answer-led-common-workflow-proposal.md)
và [primary design review](../docs/operations/t130b-contract-review-20261015.md)
chốt việc thay post-retrieval release/semantic+holistic bằng draft+one-review,
giữ deterministic sources/arithmetic, thêm public missingFacts đúng nghĩa.
Envelope lịch sử: A24reviews≤48Qwen; PASS mới B96workflows≤3072Qwen,
tổng≤3120/0judge. Đã freeze/reserve/run và dừng như trên, không còn NEXT chạy B.

## Hồ sơ mục tiêu và thứ tự trước quyết định T135–T137

Mục tiêu xuyên suốt: Adaptive tốt hơn baseline về retrieval và chất lượng đáp án
cuối. Nếu chỉ cải thiện một chiều, phải báo đúng chiều đó, kiểm chiều còn lại và
không gọi là thắng cả hai. Mức cải thiện có ý nghĩa và tolerance không suy giảm
phải được chốt trước phép đo mới; chưa tự đặt một mức phần trăm để hứa đạt.
Latency/token là chỉ số phụ, không thay mục tiêu chất lượng.

**Thay đổi so với bản kế hoạch đầu sau T129:** chưa chọn trước answer-led contract
làm lời giải; đưa T132A (độ tin cậy phép chấm) lên cùng đợt phân tích đầu; T131
phải kiểm cả Hybrid nội bộ, không chỉ Hierarchy. Sửa pipeline chung có thể giúp
cả baseline lẫn Adaptive, nên phải đo riêng phần lợi ích của retriever/router.

| Thứ tự | Việc cần làm | Đầu ra để quyết định | Điều kiện chuyển bước |
|---|---|---|---|
| 1 | T130A + T131A/B + T132A: đọc trace đã lưu, phân rã lỗi và phép chấm | Một bảng bằng chứng: lỗi ở bước nào, thuộc chung hay riêng Adaptive, có nguồn kiểm và giới hạn suy luận | Phân biệt được mất căn cứ, xếp hạng, lỗi trả lời/gate và lỗi judge; ghi UNKNOWN khi chưa đủ dữ liệu |
| 2 | T130B + T131C: chọn đúng một can thiệp | Contract cụ thể, cơ chế khác thử nghiệm đã thất bại, metric dự kiến chịu tác động, rủi ro và rollback | Có bằng chứng cho cơ chế; nếu đổi workflow/gate thì ADR/spec và duyệt trước triển khai |
| 3 | T130C technical đã xong; quality INCOMPLETE/OFF | Lượt A/B đã đóng và giữ hồ sơ; nếu muốn đo tiếp, quyết định mới về audit transport/protocol, không prompt tuning | Candidate không đủ controls thì không promote; không tự nối batch hoặc thêm can thiệp ranking |
| 4 | T132C COMPLETE trên LEGACY/T128 theoADR0094; T132B dùng provisional+source audit | 200workflow/360stages,24blindpairs,raw/gated/PRE/POST/errors và6pairedCI | Đã đủ measurement acceptance, chưasuperiority hoặcjudgequalification; không chạy lại |
| 5 | T121 final freeze → T122/T123/T124B → T125/T126 | So với toàn bộ baseline đã định, kết quả/giới hạn và bản demo tái lập | Khóa cấu hình, điều kiện đo và phạm vi kết luận trước final run |

Các phần phân tích ở bước 1 độc lập về dependency, có thể thực hiện nối tiếp trong
cùng mốc; không yêu cầu nhiều agent. **T130A/T131A–B/T132A vàT132C đã hoàn tất**;
T130C disposition giữOFF, T132B provisional+sourceaudit không làqualificationPASS.
NEXT của bảng lịch sử này đã được T134 kiểm và T135–T137 thay thế ở đầu file;
T131Cselection đã xong. Không bắt hoàn thiện toàn bộ lịch
sử T109/T116 hoặc mở lại các profile FAIL để bắt đầu đọc và phân tích offline.

Timebox đề xuất cho một vòng quyết định: 2 ngày làm việc cho phân tích/contract,
2–3 ngày implementation sau khi chọn, 1–2 ngày controls/qualification, 1–3 ngày
đo và kết luận (tổng 6–10 ngày làm việc, chưa phải deadline hay quyền live).
Nếu hết timebox mà chưa có cơ chế khả thi hoặc controls không đạt, giao báo cáo
nguyên nhân và lựa chọn dừng/pivot; không tự gia hạn bằng task con mới. T125B và
T126A có thể chuẩn bị từ hồ sơ hiện có, không chờ kết quả thắng baseline.

## Cách xác định đã cải thiện đúng mục tiêu

- **Retrieval:** giữ scorer chính thức; báo Recall@5/MRR@5 và coverage của context
  thực đưa cho generator, tách raw retrieval khỏi context sau gate. Phân tích
  cùng source/family unit là phép chẩn đoán bổ sung, không thay điểm lịch sử hoặc
  làm mất lợi thế/bất lợi do chunking của phương pháp. Coverage 100% chỉ tính
  theo evidence đã chú thích, không chứng minh đủ mọi điều kiện pháp lý.
- **Đáp án:** dùng POST làm kết quả chính, PRE để giải thích mất mát qua verifier;
  báo Citation/Reasoning/Conclusion/Strict, ERROR, hỏi thừa, từ chối sai và nhận
  nhầm đáp án thiếu/sai. Giữ lỗi trong mẫu số. Judge phải được qualification hoặc
  ghi provisional và bổ sung rà nguồn có kế hoạch; không đồng nhất score với
  pháp lý đúng, không sửa gold300 đã được user duyệt.
- **Đóng góp Adaptive:** so N (native Hybrid), H (Hybrid nội bộ ép nhánh), T
  (Hierarchy ép nhánh), A (router thật) cùng common answer contract. N–H chỉ ra
  khác biệt triển khai/đơn vị; H–T chỉ ra lợi ích nhánh; A–H/A–T kiểm router.
  Oracle chọn nhánh theo kết quả chỉ dùng ước lượng dư địa, không là router thực
  hoặc thành tích có thể công bố như kết quả hệ thống.
- **Kết luận cuối:** paired theo family và công bố độ bất định; sample12/50 đã
  dùng phát triển không được gọi held-out. Kiểm exposure của bộ đã duyệt trước
  khi chọn final split; nếu không còn phần độc lập, công bố evaluation nội bộ,
  hoặc đề xuất dữ liệu xác nhận riêng, không tự biên soạn/rà lại toàn bộ300.
  N/H/T/A là ablation, không thay final B1 Dense/B2 Hybrid/B3 Graph/Ours.

## Bằng chứng quyết định, không hứa chắc thắng

[T129](../docs/operations/t129-graph-impact-20261015.md): graph/embedding đúng và
raw evidence coverage100% nhưng Adaptive old/new cùng Strict5/12, bằng native
Hybrid; raw Recall@5A70,83% < N95,83%.14/60workflowERROR ở post-retrieval
clarification; cả năm conditions0/4Strict scenario. Có hỏi thừa, false
completeness và wrong-role claim được verifier cho qua. Judge còn bỏ sót required
claims. Sửa graph/re-embed thêm không giải quyết bằng chứng này.

Giữ T128 vì sửa lỗi nghĩa nguồn, không lấy graph sai làm mặc định chỉ vì điểm
phát triển nhỉnh hơn. T129 là diagnostic12 exposed cases; không đủ kết luận
phương pháp không khả thi, equivalence hoặc superiority. T109/T116/final cònOPEN.

## T130 — Một thiết kế contract gọn cho small model, không thêm reviewer

**Trạng thái: A COMPLETE_DIAGNOSTIC; B DESIGN_APPROVED; C TECHNICAL_COMPLETE /
QUALITY_INCOMPLETE / CLOSED_OFF.** Các mục B/C dưới đây ghi rationale/acceptance
của thiết kế đã duyệt, không là NEXT implementation hoặc approval chưa có.
Không suy thiết kế xong là cảT130đãđạt quality.
Dependency T129 đã đủ. Timebox đề xuất1–2ngày làm việc cho phân tích/contract,
không nối thêm tuần prompt tuning. Primary trực tiếp rà; không cần API mới để
đọc journals/nguồn và so các failure mechanisms cũ.

### A. Khóa taxonomy và so với các hướng đã FAIL

Đầu ra bắt buộc: inventory đủ 60 workflow T129 và các PRE/POST tương ứng, mỗi
finding có trace/source pointer; phân lớp kỹ thuật, source binding, caller facts,
answerability, claim applicability, completeness và retrieval. Tách lỗi chung
giữa các cấu hình T129 khỏi lỗi riêng nhánh; không suy nguyên nhân từ public
INVALID_JSON. T129 không có H ép nhánh: trace H ở T121A chỉ bổ sung chẩn đoán
lịch sử, không được ghép thành matched control với T129; phép đo N/H/T/A mới
thuộc T132C.
Rà toàn bộ lỗi đã lưu không đồng nghĩa chạy lại workflow hoặc duyệt lại gold.
Verification: tổng inventory khớp report, mỗi nguyên nhân được kết luận có payload/
nguồn đối chứng; phần chưa xác định ghi UNKNOWN. Phạm vi dự kiến: một báo cáo
diagnostic và bảng trace, chưa sửa runtime. Đầu ra này còn phải đối chiếu T131/T132A.

Đọc lại T109 frozen-requirements, T116 answer-owned-witness, T113E question-bound
và T121B source-reference outcomes. Không đề xuất “thêm checklist/requirements/
witness/catalog” như ý mới: các hướng ấy đã có implementation và FAIL/OFF.
T12914contracterrors không tự chứng minh validator sai; phải đối chiếu actual
payload với source/caller-fact ownership. Không sửa theo IDs114/146/251 hoặc
đưa gold vào query-time. Phân biệt thông số luật cần tra với dữ kiện cá nhân thiếu.

### B. Rationale thiết kế đã được duyệt, không coi là fix nhỏ

Đánh giá **answer-led common contract**: giảm số quyết định semantic độc lập và
bỏ yêu cầu small model phải tạo nhiều bảng chứng minh/quote lặp trước khi được
sinh draft. Xem khả năng hợp nhất post-retrieval answerability với generation:
mỗi ý hỏi trả ANSWER/NEEDS_FACTS/NO_SOURCE, references là source IDs được server
materialize. Không thêm requirements planner/reviewer/witness-offset model role
như cơ chế đã FAIL. Nguồn, caller facts và kết quả tính phải phân biệt rõ.

Citation/ownership/arithmetic checks vẫn cần; verifier không bị tắt hoặc cho mọi
PRE đi qua. Claim support/đối tượng điều kiện cần được kiểm đúng nguồn hẹp; scope
completeness phải theo ý hỏi, không bắt nhắc mọi đoạn cùng chủ đề đã retrieved.
Phải đặc tả cách chứng minh gate tương đương/được thay cụ thể, đặc biệt trường hợp
thiếu dữ kiện thật/ngoại lệ và đổi vai trò chương trình1↔2. Đây có thể là đổi
workflow nội bộ, cần ADR/spec/contract và user approval; không giả giữ nguyên
gate trong khi thực tế bỏ một bước. Public API không nhất thiết phải đổi.

**Acceptance của design:** một contract thống nhất, call sites/consumer map,
khác biệt cụ thể với failed profiles, nguồn rủi ro/rollback/defaultOFF; không
contract rời cho mỗi ví dụ. Nếu không chứng minh được khác biệt cơ chế đáng thử
trong timebox, báo không đủ cơ sở, không mở thêm implementation để kéo dài.

### C. Acceptance của vòng đã duyệt và đóng INCOMPLETE/OFF

TDD và shared integration tests cho Hybrid/Hierarchy/native common pipeline.
Controls nguồn được rà/freeze trước live: rule queries, tình huống đủ dữ kiện,
thiếu dữ kiện thật, decisive negative, ngoại lệ, nhiều câu hỏi, calculation cần/
không cần và ngoài phạm vi. Positives/negatives phải có đối chứng mới, không chỉ
T129cases. Không chỉ kiểm schema hoặc exact quote rồi gọi đúng pháp lý.

Đề xuất24controls cân bằng positive/negative; gate dự kiến0unsupported release,
0workflowerrors, không regress controls, source-correct gain được chốt trước.
Ngưỡng/count/caps cuối phải nằm trong contract được duyệt, không tự chuyển phần
budget dư T129. Cả false-positive và false-negative đều quyết định giữ/bỏ.
FAIL thì đóng candidate/OFF, không nối prompt sweep/đổi model hoặc chọn case đẹp.

## T131 — Chẩn đoán ranking offline trước khi thay retriever

**Trạng thái: A/B COMPLETE_OFFLINE_DIAGNOSTIC; C SELECTION_COMPLETE.**
Chọn answer-led common workflow trước; ranking intervention giữ chờ phép đo riêng.
Có thể chuẩn bị sau T129, không cần gọi model/provider mới. Giữ saved plans và
query embeddings, cùng family/source units khi phân rã, scorer và36KB budget.
Truy nguyên thứ tự candidates qua dense, lexical/RRF, graph/PPR, Skyline và
packing; tách unit mismatch native-chunk/family khỏi algorithm effect. Lưu per-case
trace, candidate/source coverage và top5 losses, không tune weights theo gold.

- **T131A — Consumer/unit map:** đối chiếu native Hybrid chunks, Hybrid nội bộ
  article units và Hierarchy families; ghi candidate limit, fusion, expansion,
  budget và source mapping thật. Kiểm lại runtime/factory/call sites, không lấy
  tên HYBRID_RAG làm bằng chứng hai retriever giống nhau.
- **T131B — Rank-stage attribution:** ưu tiên saved contexts/plans trên toàn45
  grounded development cases có replay T129, không chọn riêng câu thua. Kiểm
  first-loss stage: candidate chưa có, bị fusion/rank đẩy xuống, mất khi expand/
  pack hoặc bị gate bỏ. So cùng source units là diagnostic riêng; nếu cần xây
  lại units/vectors cho đối chứng thì pin artifact chẩn đoán, không ghi vào index
  phục vụ. Plan/vectors khác nhau hoặc stage chưa có log phải nêu giới hạn nhân
  quả, không gán lỗi bằng suy đoán. Không dùng gold làm query hay điều khiển ranking.
- **T131C — Quyết định candidate:** một bảng tác động dự kiến tới top-k/coverage/
  POST, chứng cứ và phản chứng. So với T130B để chọn một thay đổi đầu tiên; chỉ
  triển khai ranking nếu kết quả attribution ủng hộ. Việc shared pipeline được
  ưu tiên trước không được làm T131 biến mất khỏi kế hoạch vượt baseline.

Verification A/B: tái lập cùng input hashes, units truy về canonical, scores từ
owner hiện có, tổng cases/lỗi đầy đủ; test nếu bổ sung instrumentation. Files dự
kiến: report + module/test eval khi cần, không business logic trong script một lần.

Acceptance: xác định thành phần làm mất rank/nguồn cần thiết với đối chứng cùng
đơn vị và output tái lập; không đổi điểm T129 hoặc dùng diagnostics để tuyên bố
superiority. Chỉ chọn **một** ranking/packing intervention nếu bằng chứng chỉ ra
đúng bottleneck; chưa thêm reranker/GraphDB hoặc feature scope-aware tự động.
Không chạy implementation T130 và T131 đồng thời rồi không biết gain từ đâu.

## T132 — Measurement đã hoàn tất, qualification quality còn mở

**Trạng thái: A/C COMPLETE_DIAGNOSTIC / B QUALITY_OPEN / NO_NEW_LIVE_AUTHORITY.**
T132C đã đoLEGACY theoADR0094, không đợi candidateINCOMPLETE thànhPASS.
T132B disposition cho phép đo là provisional+24blindsourcepairs; audit đã xong,
nhưng không đủ qualification judge. Không tự mở calibration/profile mới.

- **T132A — Offline measurement audit:** kiểm saved judge inputs có thực sự gửi
  đủ requiredClaims/evidence/rubric, kiểm aggregation/cache/lineage và đọc các
  omissions đã ghi; phân biệt input/implementation bug với judge reasoning sai.
  Output là report/map và yêu cầu calibration, không sửa nhãn hay rejudge T129.
  Verification: replay scorer/lineage offline, dẫn actual payload và claim;
  không tự cho rằng phải thay prompt judge trước khi biết nguyên nhân.
- **T132B — Qualification:** dùng model/provider đã chốt; nếu cần candidate mới,
  đặc tả khác failed profiles, khóa tập control đúng/sai và ngưỡng trước live.
  Chấm và audit mù tên method, báo false accept/false reject/omissions. Nếu không
  đạt, giữ provisional và chốt phạm vi diagnostic/adjudication trước final claim;
  không mở sweep hoặc dùng score thuận lợi làm tiêu chí chọn judge.
- **T132C — COMPLETE:** fresh N/H/T/A cùngLEGACY/T128, protocol/sample/order/
  caps khóa trước output;200slots/360savedstages/24sourceauditpairs vàpaired
  family statistics. A chưa vượtH/N, không dùng baseline cũ hoặc loạiERROR.
  Đây là kết luận về cấu hìnhLEGACY, không thử nghiệm candidateANSWER_LED.

Phương ánLEGACY đã được userduyệt trước output và thực hiện xong. Không sửa
envelope/freeze cũ; nếu đo candidate tiếp phải có controls và quyền mới.

T116 vẫn là dependency chất lượng. Current LEGACY judge bỏ sót claim bắt buộc,
nên không được chase5/12 bằng prompt sinh đáp án hoặc sửa nhãn cho dễ chấm.
Nếu cần judge profile mới, phải giải thích khác biệt với required-claim/witness
profile đã FAIL, có calibration nguồn/labels khóa trước, authority/cap mới.
Nếu chưa đạt, mọi bảng điểm vẫn provisional, cần adjudication ngoài automatic
score; không giả temperature0 là đủ. Không rejudge chọn lọc T129.

Nếu chọn candidate ở lượt mới, controls phải đạt trước matrix mới; N/H/T/A
cùng common contract và phải cóH để tách implementation/unit khỏi router/T.
Giữ raw/final retrieval,PRE/POST,ERROR vàpairedfamily; không lấyLEGACY run
này làm treatment của candidate chưa đạt.
Final comparison với các baseline đã định và dữ liệu ít exposure hơn phải có
protocol/budget riêng; không lấy12cases hoặc sample50 đã tuning làm held-out.

**Pivot criterion:** nếu shared pipeline đã ổn định mà T vẫn không có lợi ích
bổ sung đáng tin cậy so H, không tiếp tục chỉnh router với hy vọng điểm tự tăng.
Khi đó mới trình một cải tổ controller/độ sâu truy xuất trong hai nhánh hiện có,
hoặc báo giới hạn/negative result trung thực. Không đổi mục tiêu thành chỉ
nhanh/rẻ hơn và không bảo đảm Adaptive chắc chắn vượt baseline.

## Chuỗi và bằng chứng hoàn tất — cập nhật sau T134

Đã làm: T129 → T130A/T131A–B/T132A → T130B/T131C → T130Ctechnical/
controlsINCOMPLETE/OFF → ADR0094/T132CLEGACYmeasurement + provisionalsourceaudit
→ T133 mapping COMPLETE → T134 kiểm nguyên ANSWER_LED, QUALITY_FAIL/OFF.
NEXT đã duyệt: T135A diagnostic → một can thiệp chung → T136 controls →
chỉ khi đạt mới T137 đo đóng góp Adaptive → chọn cấu hình/finalfreeze/T122–T126.
Không resume old. Checkpoint nhỏ là nội bộ; chỉ dừng khi hết mốc hoặc cần
quyết định/authority thật. Mọi đổi version/bug/research finding cập nhật cả
plan/todo trước consumer tiếp theo. Không dùng kế hoạch làm bằng chứng đã code.

## Backlog kế thừa và các hướng tạm giữ

| Nhóm task | Quyết định sau rà plan ngày15/10 |
|---|---|
| T127/T128/T129 | Đã hoàn tất đúng phạm vi audit/release/diagnostic; không mở vòng graph rebuild tiếp khi chưa có lỗi nguồn mới |
| T109 quality | Còn mở; T135 xử lý bottleneck chung, T136 kiểm độ đúng và demo khi đủ điều kiện; không nối lại mọi thử nghiệm cũ |
| T116 quality | Còn mở; T136A kế thừa T132B/qualification hoặc adjudication; không tự hồi sinh witness/requirements profile đã thất bại |
| T113E/T121B và các research profiles FAIL | Giữ OFF và hồ sơ âm; không rename rồi coi là hypothesis mới |
| T118/T119/T120 | Vẫn deferred; T131 chỉ chẩn đoán offline. Router redesign chỉ xét sau bằng chứng H/T có tính bổ sung |
| T121 final freeze, T122/T123/T124B | Sau chọn cấu hình và qualification/protocol; giữ baseline B1/B2/B3, không thay bằng mỗi N/H/T/A |
| T125B/T126A | Có thể làm từ evidence hiện có: viết phương pháp và chuẩn bị tái lập; không ghi kết quả thắng chưa đo |
| Fine-tune/ACD/Modal/model migration | Ngoài vòng hiện tại theo quyết định đã chốt |

Đây là cập nhật kế hoạch, không thay protocol/seal T129. Hash của các tài liệu
kế hoạch đang sống có thể đổi sau seal; dùng snapshot/seal cũ để tái lập T129,
không ghi lại seal lịch sử để làm như kế hoạch này đã tồn tại trước pilot.
