# T103 — Independent coverage verification

08/10/2026 COMPLETE / NEGATIVE_VERIFIER_CALIBRATION; không promote runtime.
[Plan](../../tasks/verified-coverage-plan.md),
[ADR-0062](../decisions/0062-independent-coverage-verification.md).

## Kết luận

Chạy đủ48physical calls/48READY, không provider/schema errors. Model báo đủ
sai6/24negative (25%); nhận đúng đủ và complete proof22/24positive (91,67%).
GateFAIL do false-support phải bằng0; không hạ threshold, tune prompt hoặc
gọi lại để chọn output tốt. Selector/gap retrieval/answer/fresh100x3
SKIPPED_BY_VERIFIER_GATE. Default FUSED/supportDISABLED giữ nguyên; serving
fix ADR-0061 giữ. Đây chưa phải một cải tiến retrieval được kiểm chứng.

| Calibration | Kết quả |
|---|---:|
| Nhóm đủ được báo đủ và proof đủ | 22/24 (91,67%) |
| Nhóm thiếu bị báo đủ sai | 6/24 (25,00%) |
| Nhóm thiếu được nhận là chưa đủ | 18/24 (75,00%) |
| Precision của quyết định SUPPORTED | 22/28 (78,57%) |
| Provider/schema errors | 0/48 |
| Model statuses | 28SUPPORTED/7PARTIAL/13UNSUPPORTED |

Wilson95%CI false-support=[12,00%;44,90%], sensitivity=[74,15%;97,68%].
Chỉ descriptive cho controlled sample;12families và nhiều quy định giữa3năm
tương quan, không coi intervals là chứng nhận khả năng tổng quát hóa.
Không báo các số này là Recall@5 hoặc answer/legal accuracy.

## Chẩn đoán từ raw outputs

Sáu false-supported đều MISSING_FIRST, nhưng không phải mọi case kiểu này
đều sai. Gồm2010improve/leave;2014improve/award-purpose/leave;2022improve.
Ở improve, bundle chỉ còn quy tắc thay điểm cũ và nghĩa vụ học lại khi điểmF;
nó không chứa ngưỡng điểm được phép học cải thiện. Model vẫn đánh dấu đã
có căn cứ cho cả hai ý và cite hai unit đang có. Đây là lẫn học lại bắt buộc
với học cải thiện và lẫn relevance với đủ support; IDs/quotes hợp lệ không
phát hiện được lỗi nội dung này.

Ở `coverage-2010-leave-missing_first`, model tự giải thích không có điều kiện
cụ thể được nêu trong evidence, chỉ có quy tắc tính thời gian và đơn đề nghị,
nhưng status vẫn SUPPORTED/missingAspects=[]. Điều kiện học kỳ/GPA/buộc thôi
học thực tế đã bị bỏ khỏi input. Việc không nhìn thấy điều kiện không chứng
minh điều kiện không tồn tại; strict parser chưa là semantic verifier.

Hai positive miss đều COMPLETE_WITH_DISTRACTOR:2010improve và2014leave.
Trường hợp2010improve model lúc đầu gọi E002 ngoài requested scope, rồi tự
thừa nhận E002 cùng documentId; cảA+B được cite mà vẫn PARTIAL.
Trường hợp2014leave model không nhận kết nối điều kiện cá nhân và quy tắc
tính thời gian, dù cả hai excerpts đã có. Những controlled excerpts không
cung cấp toàn parent paragraph; positive labels dựa trên liên kết source
cùng article, chưa human reviewed. Vì vậy ghi đây là misses theo annotation
V1 đã khóa, không kết luận human legal error chỉ từ status. Các negative thiếu
ngưỡng/điều kiện vẫn đủ để gateFAIL; không sửa labels sau xem model output.

Thí nghiệm cho thấy việc tách request nhỏ vẫn chưa đủ để tin Qwen4B làm gate
coverage theo contract này. Không suy mọi prompt/model/verifier đều thất bại.
T103 chưa đánh giá planner omission, full-context noise hoặc dependency chain
trên benchmark; nếu48controls đã không đạt thì chưa có căn cứ chi thêm cho
selector tự động/fresh benchmark dưới cùng giả thuyết.

## Tài nguyên và kiểm tra cuối

48calls,33.708prompt +6.966completion =40.674total tokens; telemetry complete.
Prompt lớn nhất810tokens/completion lớn nhất411; đây là48request độc lập,
không phải40.674tokens trong một context. Launcher started12:55:40VN08/10,
finished13:08:42; container active từ13:00:20. Timestamps UTC nguyên
vẹn lưu launch/cleanup receipts, không suy thêm số tiền từ tokens.
AuditPASS:184frozen hashes/48identities/48START+48FINISH/48records/33intact
source excerpts; messages/schema/settings/source span ownership khớp, labels
không vào prompts, chấm lại raw decisions/proof coverage/gate khớp report.
Launcher childExit0/stderr rỗng; đủ48completed, không retry/best-of.
Qwen stopped1container, reranker đã0; cleanup inventories0 lúc13:08VN08/10
(06:08:38 và06:08:42UTC), không gọi health sau stop.

Artifacts: `tmp/t103/calibration-v1/{manifest,input-dataset,provider-receipts,
cases,report,comparison,audit,qwen-cleanup,reranker-cleanup}`;
launcher metadata/logs ở `tmp/t103/calibration-v1-*`,1129tests và mutation
logs ở tmp/t103. QA audit dùng public loader/parser/gate, script hash lưu
trong audit.json. Generated outputs không commit; defaults và source nguyên vẹn.

## Giả thuyết và phạm vi

T102 có14/60applied proof unions thiếu annotated evidence dù valid span IDs.
T103 tách một requirement/source bundle thành request kiểm chứng riêng; model
phải ghi các ý đã có căn cứ, ý thiếu, điều kiện/ngoại lệ và proof span IDs.
SUPPORTED chỉ sau strict guards, quotes derive locally; IDs không chứng minh
semantics. Không joint global top5 selection ở bước feasibility này.

Không đổi router/Hybrid/BookRAG/index/corpus/scorer/canonical units/QLoRA/ACD/
defaults. Chưa nối verifier mới vào online runtime. Không model mới hoặc web
retrieval; Qwen remote existing SUPPORT4096/non-thinking/greedy/xgrammar compact.

## Source-controlled calibration

Dataset [coverage-calibration-v1.json](../evaluation/coverage-calibration-v1.json)
gồm12question/requirements (4/document),48controlled bundles:24positive và
24negative. Topics:eligibility/replacement cải thiện điểm; mục đích/giới hạn
điểm thưởng; chia điểm/cộng nhiều giải; điều kiện/cách tính thời gian nghỉ cá nhân.
Mỗi family gồm đủA+B, đủA+B+distractor, thiếuA, thiếuB; distractor cùng topic.
33unique source excerpts giữ nguyên Unicode/newlines/offsets/hash, có article/
canonical page. 3Markdown+3canonical SHA256 đã đối chiếu.2022canonical page38
đã xem scan để xác nhận điều kiện nghỉ học cá nhân; typo OCR trong excerpt vẫn
giữ nguyên, không sửa corpus hoặc tự tạo nội dung pháp lý.

Review status SOURCE_CHECKED_BY_AGENT_NOT_HUMAN_REVIEWED. Đây là controlled
diagnostic, không gold/human-reviewed/held-out, không retrieval benchmark mới.
Excerpts tách một quy định thành A/B để kiểm thiếu ý; chúng không thay units
của scorer2.2. Negatives dễ/hẹp hơn legal dependency/exception chains thực tế;
12families tương quan, ba năm có nhiều quy định tương tự. Không suy PASS48
thành reliability trên arbitrary questions hoặc proof vượt Hybrid.

Model chỉ nhận question,requirement,requestedDocuments,local evidence IDs/path/
spans. Case IDs/variant/expected labels/required source IDs/rationale không
đưa vào prompt. Không đọc gold300 để sinh labels; cùng corpus vẫn có thể trùng
chủ đề development. Các threshold/sizes trong evaluator là protocol cố định,
không runtime regex/lookup theo benchmark question hoặc câu trả lời.

## Gate đã khóa trước calls

48completed;zero provider/schema errors;zero raw falseSUPPORTED trên24negative;
>=22/24positive SUPPORTED hợp lệ và proof union chứa cảA+B. PARTIAL/UNSUPPORTED/
UNCERTAIN không coi SUPPORTED. Chấm raw claim và validated decision riêng để
guard không che lỗi model. Source IDs gold dùng audit proof SAU model call.
Wilson95%CI chỉ descriptive; correlatedfamilies không thỏa giả định independent.
GateFAIL skip selector/gap retrieval/answer/bigbenchmark; không tune rồi retry.
PASS chỉ cho phép phát triển/đo tiếp, không bật production.

## Implementation / verification

Public verifier ở `rag_engine/retrieval/coverage_verification.py`; source checks
ở `eval_harness/coverage_dataset.py`; runner/gate/resume ở coverage_calibration.py.
CLI chỉ public API; Modal launcher chỉ settings/DPAPI/cleanup. Strict schema/
duplicates/wrong owner/missing requested-document proof/inconsistentSUPPORTED
giữ fail-closed. Protected paths và source hashes kiểm trước network; trả provider
errors sanitized, không in token/exception bodies. Không network unit tests.

1129tests PASS, Ruff PASS, strict mypy3.12 PASS170sourcefiles, PSparse PASS.
Test red missing modules→green; guard mutation bỏ điều kiện falseSupport=0 bị
test bắt, restore exact bytes,8calibration tests PASS sau restore. Durable
START/FINISH reuse cùng recorded provider T101/T102, unfinishedSTART blocks
resume; completed failures không tự gọi lại. Labels tách khỏi provider identity.

Artifacts `tmp/t103/calibration-v1/`:input-dataset/manifest/source-code hashes,
full messages/schema/settings/outputs provider receipts, cases/report/CSV;
raw native process stdout/stderr/exit riêng tránh nhầm PowerShell stderr warning
thành model failure. Launcher finally stop/verify Qwen+reranker; chỉ tuyên bố
GPU0 sau đọc cleanup receipts. Không ghi output vào nguồn hoặc commit tmp.

## Kết quả

COMPLETE/GateFAIL. Selector/gap/answer/fresh100x3 SKIPPED_BY_VERIFIER_GATE;
không có Recall@5 mới của baRAG trong T103. T102/T97 scores giữ nguyên.
