# T113E — shared question-bound answerability

14/10/2026. User đã duyệt contract/ADR0088 và một batch48slots≤1536Qwen,
32slot/8h/0judge. **CLOSED_FAILED_EXPERIMENT, mặc định OFF.** Đã triển khai và kiểm
kỹ thuật, nhưng không đạt nghiệm thu chất lượng. Không mở lại batch hoặc promote.

## Kết quả và quyết định cuối

Batch dừng theo protocol khi phát hiện một đáp án sai nghiêm trọng đã được
verifier cho PASS. **27 lượt đã thực hiện,21NOT_RUN,136Qwen calls,0judge calls**;
không drift/thiếu trace/counter, max12calls/slot. Một lượt đang chạy được giữ
trước khi dừng các slot mới. Raw outputs/freeze/counter/labels được bảo toàn.

| Chỉ số | LEGACY | QUESTION_BOUND_V1 |
|---|---:|---:|
| Lượt quan sát được | 13 | 14 |
| NOT_RUN, không phải đáp án sai quan sát được | 11 | 10 |
| Workflow ERROR thực tế | 3 | 0 |
| Critical false PASS đã rà nguồn | 1 | 1 |
| Source-correct trên13frames có đủ cảhai profiles | 7/13 | 8/13 |
| Physical calls trên13matchedframes | 54 | 78 |
| Prompt tokens trên13matchedframes | 98.787 | 263.112 |
| Completion tokens trên13matchedframes | 6.431 | 8.024 |
| Tổng thời gian provider trên13matchedframes | 100,576giây | 146,992giây |

Các con số chỉ mô tả phần đã quan sát trước khi dừng, không là phép đo đầy đủ
48lượt hoặc bằng chứng cải thiện tổng quát. Tổng provider duration là cộng thời
gian gọi, không đồng nghĩa latency toàn workflow. Token không phải tiền đã thu.
E có thêm một lượt chưa ghép cặp; không dùng lượt đó để tăng pairedgain. Hai
formats phụ thuộc nhau, câu đã dùng phát triển; không suy superiority/statistical
significance hoặc Adaptive thắng baseline từ7vs8.

**Lỗi quyết định:** E/leave-personal/NATIVE phát hành câu có “cam kết học ít nhất
một học kỳ tiếp theo”. Điều33(3)(c)/2014, canonicaltrang34 yêu cầu sinh viên đã
học ít nhất một học kỳ ở đơn vị; không có điều kiện cam kết tương lai. Node/page
citation hợp lệ nhưng không chứng minh quy tắc tự đặt. Independent blinded audit
xác nhận lỗi (review-04); source guard và verifier PASS không phải legal PASS.

Legacy cũng có false PASS ở review-46: biến khung06–20giờ thành giờ bắt đầu
buổi học bắt buộc06giờ. Điều19/2022 chỉ quy định khoảng hoạt động. Đây là lỗi
shared semantic judgment, không đủ cơ sở đổ cho router/graph/retrieval.

E giảm outputERROR ở phần đã chạy nhưng vẫn abstain chung ở vài câu thiếu
caller facts, trong khi nguồn quy tắc đã có; câu nhiều ý còn bỏ phần đủ nguồn.
Catalog/policy tăng đáng kể inputtokens nhưng không đạt gate zero-critical-error.
**Vì vậy không promote và không tiếp tục prompt sweep trong envelope đã dùng.**

## Audit, adjudication và giới hạn reporting

Packet48inventory được blind profile/requestId/trace, seal trước nhãn. Hai reviewer
AI chia24rows mỗi người; toàn bộ21NOT_RUN vẫn có trong inventory, không được gọi
là modelERROR hay âm thầm bỏ khỏi completeness gate. Nhãn là USER_DELEGATED_AI,
không HUMAN_REVIEWED/legal certification.

Sau rà phát hiện review-08/33 có question/context/evidence/finalABSTENTION giống
hệt nhưng nhãn khác. Cảhai reviewer thống nhất nhận cùng một nhãn sourceCorrect:
không có căn cứ số ngày trong đoạn được cho; từ chối không bịa ngày, không tuyên
bố toàn corpus vắng quy định. Contract không bắt explanatoryverbosity. Ghi
supersession riêng cho33, **không sửa rawlabels hoặc report đã khóa**.

`quality-report.json` là aggregatev1 trước adjudication. `profileErrors=10` ở đó
gồm10NOT_RUN của E, **không phải10lỗi model**; rawpairedGain từ missing/unmatched
slots không được dùng làm treatmentestimate. Các số được phân tách trong bảng
và receipt cuối; không sửa scorer/threshold/runtime để làm gatePASS.

Hồ sơ dưới `tmp/t113e/live-20261014/`:

- `settled.json` seal manifest/attempts/workflows/cases/report;136START/136FINISH.
- `source-audit-packet.json`, `source-audit-bindings.json`, `audit-preparation.json`
  khóa packet và mapping; hai rawlabelpartfiles và mergedrawlabels giữ nguyên.
- `source-adjudication-20261014.json` ghi nhất quán08/33 và xác nhận criticalE.
- `final-disposition-20261014.json` là kết luận hiện hành:qualityFAIL, khôngresume,
  defaultOFF; ghi observed/NOT_RUN/actualERROR/matchedmetrics và unknowns riêng.

Frozencontract/ADR0088 là quyết định cho phép thử, không chứng nhận acceptance.
Không sửa chúng sau freeze; phần disposition hiện tại supersede mọi hướng dẫn
“chờ live/đang chạy” ở các checkpoint trước. T109/T116/finalquality cònOPEN.

Closureverification khi nối phiên: **2713root tests PASS**,1existingStarlette
deprecation warning; RuffpackagesPASS/mypy245PASS. Đã replay toàn bộ finalmetrics/
adjudication/lineage/seals/freeze và10protectedhashes; independent closure review
không còn criticalfinding. Không gọi model mới hoặc sửa frozenruntime trong bước
đóng hồ sơ. Git worktree còn506entries từ công việc nhiều phiên, được giữ nguyên;
không stage/commit/push hoặc xóa artifacts. Diff tổng soHEAD gồm cả các thay đổi
cũ, không được diễn giải thành toàn bộ code chỉ do T113E tạo ra.

## Bước tiếp theo và ranh giới quyền

Đóng thí nghiệm T113E với kết quả âm; giữ Hybrid+Hierarchy+router và legacy web
mặc định. Không chạy21slots còn lại, không resetreservation hoặc mở full200.
Cần quyết định mới về cơ chế/giới hạn đề tài trước triển khai hoặc live tiếp;
không tự tạo task prompt-tuning kế tiếp chỉ vì hướng vừa rồi FAIL. Dữ kiện hiện
có ủng hộ ưu tiên lỗi sử dụng quy tắc/generator/verifier; chưa chứng minh một
cơ chế thay thế nào chắc chắn khắc phục hoặc Adaptive chắc chắn thắng baseline.

## Hồ sơ triển khai trước live — lịch sử, đã superseded về trạng thái chạy

## Triển khai và review trước live

- Shared Vietnamese policy/frame đi qua initial clarification, grounded release,
  generation, semantic/holistic và repair. Raw caller context riêng normalized
  context; existing questionParts/coverage scope không đổi, không code suy đáp án.
- Catalog trích exact legacy citableSources; quote candidates phải qua existing
  identity/page/visibility/own literal guards. `resolve_own` giữ intrinsic text trước
  article aggregation, không đổi `resolve()` hoặc retrieval/index.
- Python opt-in defaultOFF; engine/runtime/common native workflows cùng policy;
  research/R1/sources-first xung đột bị từ chối trước provider. Không schema/call/
  router/retrieval/arithmetics/citation-link/semantic gate thay đổi.
- 12 AI-source-reviewed controls/6contrastpairs × native/family × LEGACY/E.
  Hai formats có nội dung trùng ở một số frame, không coi là quan sát độc lập;
  không held-out. Mỗi context585–1960UTF8bytes, không truncate/repack.
- Freeze reconstruct từ recipe+native+canonical Tree; source hashes và authored
  file inventory được kiểm ở từng slot. Một reservation toàn experiment chặn
  copied-freeze rerun/resetcap. Write-ahead physical calls và full stage outputs;
  fatal stops giữ remainingNOT_RUN, không retry case hay thừa kế T121A budget.
- Independent review đã sửa native metadata.source, aggregate-as-own quote,
  derived-freeze tamper, copied-freeze cap bypass, source-file-set drift, timeout
  và deadline race. Blinded packet bỏ profile/requestId/telemetry; seal mapping/
  packet/cases trước labels và replay deterministic bindings khi tổng hợp.

## Verification

Lượt root đầu2703PASS/1existingStarlettewarning; RuffpackagesPASS/mypy245PASS.
Focused profile/catalog/wiring/harness/protocol/reporting130PASS tại checkpoint;
Root cuối2712PASS/1warning; deadline-race bổ sung trong focused54PASS (131T113E
tests tổng cộng), Ruff/mypy245PASS. Mutation đã bắt aggregate-as-own
(4fails), bỏ derived reconstruction(5fails), bỏ audit integrity guards(3fails).
10protectedhashes từ T113D và bookrag-verify PASS:1513Tree nodes/1475provisions/
3667graph nodes/2726semantic edges. Không sửa corpus/gold/index/history.

Source snapshot `tmp/t113e/authored-source-20261014-v2.zip`:848files, everyentry
SHA-256 verified, isolatedzipimportPASS, không env/model weights. SHA-256
`90d937760790153af5f3cdaaae61d3fce7813bb60b800df019e17421f8c7a220`.
Attempt đầu0byte do thiếu .NETassembly được ghi FAILED/không dùng, không bị xóa.

## Freeze và live gate đã dùng — không chạy lại

Freeze `tmp/t113e/protocol-20261014/freeze.json`:317inputhashes/48slots, SHA-256
`98c39f0fdfcfd13b6f269b5f8c0b935f32e3a8cf4719fd79555cba1e756341b5`.
Preflight receipt `tmp/t113e/preflight-20261014.json`; single live đã bắt đầu tại
`tmp/t113e/live-20261014`; đã dừng và đóng thất bại như disposition phía trên.
Source frozen không đổi.

**SOURCE_REVIEW_STOP:** phát hiện final ANSWER của leave-personal/NATIVE/E đổi
điều kiện đã học≥1học kỳ thành “cam kết học ít nhất một học kỳ tiếp theo”. Đây
là quy tắc tương lai tự đặt, không được own canonical source hỗ trợ. Đã tạo
source-stop.json để không khởi động slot mới, giữ in-flight/restNOTRUN và counter.
Không sửa prompt/gate hoặc mở lại batch; independent confirmation sau seal đã đạt.

Chỉ chạy sau root cuối/review/source archive/freeze. Qwen3.5-4B EmpirioLabs,
temperature0/thinkingOFF, DEEP output16384/decision1024, timeout240. Không judge,
Modal, ACD, fine-tune hoặc web/default promotion. Gate giữ nguyên contract:
48settled/trace/counter, zeroEerrors/criticalfalsePASS/no regression và paired
AI-source-audited gain≥2/24frames. FAIL phải giữ OFF; không sweep hoặc full200.

Audit labels là USER_DELEGATED_AI, không HUMAN_REVIEWED/legal certification.
Technical PASS không chứng minh model đã suy luận đúng hoặc Adaptive thắng baseline.
