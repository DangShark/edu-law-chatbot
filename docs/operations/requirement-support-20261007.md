# T101 — Requirements planner và kiểm nhóm support

07/10/2026. **COMPLETE / NEGATIVE_FRESH_OPERATIONAL**, không promote.
Default `BOOKRAG_SUPPORT_MODE=DISABLED`,
FUSED giữ nguyên, T98/T99/T100 không bật cùng thí nghiệm mới.
[Plan](../../tasks/requirement-support-plan.md),
[ADR-0059](../decisions/0059-requirement-grounded-support-selection.md).

## Implementation

`retrieval/requirement_support.py` có typed requirements planner, support
assessment và public selector. Planner chỉ nhận question, tạo1–4 yêu cầu tìm
quy định có anchor nguyên văn; không tạo nhiệm vụ tổng hợp/tính đáp án.
Wire draft chỉ có category/entities/requirements; subqueries derive từ queries
của requirements, không bắt model sao chép hai danh sách. Legacy planner giữ nguyên.

SUPPORT dùng client/request riêng, nhận requirements, requested documents và
nguyên selected context. Mỗi requirement×document phải có assessment. SUPPORTED
cần whole AND-proof group, IDs/documents đúng, quotes20–300chars hiện trong
text và qualificationsChecked=true. Invalid/gap/>5/provider error giữ baseline.
Chỉ complete union≤5 được đưa lên đầu theo thứ tự FUSED cũ; toàn bộ evidence
còn lại giữ nguyên fields/text/pages/covered IDs. Không relevance scores/rank
proxy; **vẫn có thể đổi thứ tự evidence**, không che giấu bằng tên phương án.

BookRAG runtime flag opt-in/defaultDISABLED; incompatibility/invalid flag fail
trước providers. PLANNER2048/SUPPORT4096tokens, hai call độc lập. Diagnostics
giữ plan/support status/decision và `gapRetrievalExecuted=false`. Hybrid/router,
corpus/index/scorer2.2/36KB/ACD/QLoRA/citation verifier không sửa. Không thêm regex
câu hỏi hoặc benchmark IDs/gold answers vào runtime mới. Regex cũ vẫn tồn tại.

**Quote validation chỉ chứng minh provenance.** Model vẫn có thể nêu sai
requirements hoặc gán support sai. Support MISSING không chứng minh corpus
thiếu căn cứ; vì vậy chưa gọi gap retrieval hoặc cho assessment bỏ qua verifier.

## Protocol

Saved T97 input100positions201–300:87grounded có score,13N/A không chấm retrieval.
Canonical audit261context trước calls, giữ Adaptive actual routes nguồn72Book/
15Hybrid; Book-only87, Hybrid-only87. Paired522records FUSED/REQUIREMENT_SUPPORT,
Hybrid evidence/routes frozen. Requirements mới được sinh, **query mới chưa
được retriever chạy** ở saved A; không suy điểm này thành hiệu quả query mới.
Gold chỉ vào scorer sau selection; gold300 làdevelopment, khôngheld-out.

Gate trước scores: Adaptive@5delta>0, Bookdelta>=0, zero full loss/physical error,
intact/canonical evidence. Nếu gate âm skipfresh/gap/answer, defaultDISABLED.
Nếu gate dương mới freeze fresh100×3 qua router với planner mới và same-trace
counterfactual. Không chọn best-of hoặc sửa prompt theo gold losses để tìm thắng.

Receipts START/FINISH có identity chính xác role/model/settings/schema/messages;
input giống nhau dùng cùng output, kể cả lỗi. Interrupted START không tự retry.
Inputs/code/source có manifest hashes; source thay đổi yêu cầu output mới.
Wrapper DPAPI dùng process credentials nội bộ, cleanup hai GPU apps `finally`.

## Wire contract lỗi đã giữ lại

`tmp/t101/saved-v1/aborted.json`:3completedplanner calls,1unfinished,0support
calls, chưa có retrieval quality scores. Contract ban đầu có cả subqueries và
requirement.query rồi ép literal equality; model paraphrase làm mọi output
bị chặn. Đây là lỗi thiết kế contract, không phải ablation quality âm.
Đã dừng child process, wrapper cleanup Qwen1container/reranker0 về inventories[];
receipts giữ nguyên. Thay wire bằng một nguồn requirements duy nhất và derive
subqueries local, vẫn kiểm anchors/schema/proofs. Saved-v2 freeze mới sau fix,
không retry lựa kết quả tốt hơn hay nới yêu cầu để pass benchmark.

## Verification đã có

1.067tests rag/eval/query PASS sau fix; Ruff và strict mypyPython3.12 PASS165files.
Mutation đảo guard union≤5 bị4tests bắt, restored original bytes. PowerShell
wrapper parse PASS.196frozen hashes, gold300 giữ hash
`6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`.
Saved-v2 đã hoàn tất:522records,196hashes/canonical audit PASS,261evidence sets
giữ nguyên,10orders thay đổi.157physical calls (87planner/70support),0physical
errors,784.471input/45.915output tokens. Qwen đã dừng1container, reranker0;
hai cleanup inventories[] lúc08:05UTC07/10. Fresh confirmation đã hoàn tất.

## Saved A — kết quả, chưa đủ để promote

| Method | FUSED Recall@5 | SUPPORT Recall@5 | FUSED MRR@5 | SUPPORT MRR@5 | Full recall |
|---|---:|---:|---:|---:|---:|
| BookRAG |89,27%|90,23%|84,18%|87,05%|100% →100%|
| Adaptive |89,85%|90,23%|85,61%|87,05%|100% →100%|
| Hybrid |95,40%|95,40%|89,21%|89,21%|98,85% →98,85%|

Book@5:2wins/0loss/85ties, delta+0,96pp, bootstrap95%[0;+2,49pp].
Adaptive@5:1win/0loss/86ties, delta+0,38pp, CI[0;+1,15pp]. Gate số học PASS,
nhưng CI chạm0 và Hybrid vẫn cao hơn; chưa có bằng chứng vượt baseline.

159Book-routed assessments:19APPLIED,69SUPPORT_GAP,39INVALID_SUPPORT,
32PLANNER_ERROR;102Hybrid contexts giữ nguyên. Đây là counts theo context,
không phải số unique model requests.6/19APPLIED proof unions chưa đủ gold
requirements; quote hợp lệ không chứng minh nhóm căn cứ đúng/đủ.

Post-selection diagnostics (không dùng để sửa policy):17/87unique planner calls
fail đều là ANCHOR_NOT_LITERAL, không lỗi JSON shape.21/70unique support calls
invalid:18QUOTE_NOT_LITERAL,4DUPLICATE_PROOF,1ASSESSMENT_MATRIX; reason counts
chồng lấp. Các checks literal-copy quá giòn với output Qwen4B, cần phân biệt
với thiếu căn cứ trong corpus. Raw receipts và diagnostics giữ tại saved-v2.

Chỉ hai câu Book@5 tăng:pilot-262 (+0,5) vàpilot-278 (+1/3); Adaptive chỉ
pilot-278 tăng. Riêng proof union củapilot-278 mới cover2/3gold groups; @5 lên1
vì evidence còn lại được append theo FUSED đã đưa căn cứ khác vào cửa sổ5.
Đây không chứng minh model đã nhận biết đủ toàn bộ proof. Pilot-215 quote đúng
ngưỡng/authority ởĐiều25 khoản2/3, nhưng union thiếu khoản1 về phạm vi vừa làm
vừa học; gold dùng AND group cả3khoản nên union recall=0. Không kết luận quote
về80%/D sai pháp lý chỉ vì score này; thiếu scope trong proof là vấn đề khác.

Saved A giữ baseline khi planner lỗi. **Runtime opt-in trả ERROR nếu planner
không hợp lệ**, nên điểm trên không đại diện độ ổn định end-to-end. Fresh B
phải giữ lỗi và13N/A; không dùng lại context cũ để bù lỗi. Same-trace FUSED
counterfactual khôi phục inputEvidenceIds trước SUPPORT, giữ nguyên newplanner
và retrieval/router, không gọi model lần hai để chọn baseline.

Chỉ bổ sung trace/input-order và evaluation plumbing sau savedA, không thay
prompts/schema/selection policy.4files bị bổ sung được lưu original bytes tại
`tmp/t101/saved-v2/frozen-source/`; saved audit được hoàn tất trước các thay đổi
này. Không claim196current hashes còn nguyên sau khi thêm fresh plumbing.

## Fresh B — actual router/new-planner, không promote

Đã chạy đủ100×3=300records, gồm87grounded và13N/A. Adaptive actual routes trên
100câu:81Book/19Hybrid; trên87grounded giữ72Book/15Hybrid như T97, không có
route drift. Không gọi generation/judge. Model dùng cùng prompt/schema/policy
như savedA; không gọi lại error hoặc chọn best-of. FUSED counterfactual dùng
chính input-order của cùng trace trướcSUPPORT, không gọi model thêm.

| Method | Lỗi /100 lượt | Grounded được score /87 | Recall@5 trên lượt có score | MRR@5 | Full recall trên lượt có score | Run status |
|---|---:|---:|---:|---:|---:|---|
| BookRAG |17|70|90,71%|88,81%|100%|INCOMPLETE|
| Adaptive |15|72|90,97%|89,12%|100%|INCOMPLETE|
| Hybrid |0|87|95,40%|89,21%|98,85%|COMPLETE|

**Không so trực tiếp90,71%/90,97% với T97 đủ87câu như một gain tổng thể.**
Các lỗi đều ở grounded cases, mãPROVIDER_OUTPUT_ERROR; last provider stage
requirement_planning. Fresh giữ score=None cho lỗi, không lấy context cũ bù.
Raw response planner lỗi ở fresh không được lưu như saved receipts; không
khẳng định mọi lỗi fresh có cùng nguyên nhân chi tiết chỉ dựa trên error code.
SavedA đã xác nhận17anchor-copy errors là nguyên nhân contract cụ thể.

Same-trace paired trên các lượt thành công:Book@5 +0,48pp (1win/0loss/69ties),
Adaptive +0,46pp (1win/0loss/71ties); cả hai CI chạm0. Full-context recall giữa
hai orders giữ nguyên từng case. Trước/sauSUPPORT:Book90,24%→90,71%, Adaptive
90,51%→90,97%. MRR tương ứng85,36%→88,81% và87,73%→89,12%. Đây là hiệu quả
đổi order có điều kiện, không phải xác nhận toàn hệ thống chạy tốt.

Gate freshFAIL:allGroundedScored=false,32runtime errors.149Book executions
đã qua planner có74SUPPORT_GAP/49INVALID_SUPPORT/26APPLIED;10orders đổi.
119Hybrid executions và32planner errors không gọiSUPPORT. Không mở gap
retrieval/answer benchmark, không bật mode mặc định. Hybrid pilot-294 full
recall0 giốngT97; không lấy trường hợp có lợi đó để che lỗi của mode mới.

### Chẩn đoán vận hành, lỗi được tính0

Để thấy ảnh hưởng mất cả retrieval, audit bổ sung mean coverage trên đủ87câu
với lỗi=0. **Đây là diagnostic, không sửa canonical scorer hay điền score
cho lỗi trong journal.** Book@5=72,99%, Adaptive=75,29%, Hybrid=95,40%; full
coverage tương ứng80,46%/82,76%/98,85%. So vớiT97, delta@5 Book−16,28pp,
Adaptive−14,56pp; full coverage giảm do17/15lượt lỗi, không do SUPPORT bỏ
evidence trong các lượt thành công. Vì vậy kết quả end-to-end này không đạt
mục tiêu vượt baseline.

### Audit và tài nguyên

Fresh auditPASS:300canonical records,300same-trace intact evidence sets,
190manifest hashes +3sidecar hashes; gold300 hash giữ nguyên, snapshot đúng
positions201–300.4superseded saved-source files có original-byte archives.
1.074tests/Ruff/strict mypyPython3.12(166files)/PowerShell parsePASS; mutation
guard đã bị test bắt. Không thêm regex câu hỏi/benchmark lookup vào runtime;
regex cũ vẫn tồn tại. Gold300 development/candidate, chưa phải held-out/human
legal accuracy; quote presence/coverage score không thay semantic review.

Fresh thực hiện500provider calls (Book183/Adaptive317/Hybrid0), tổng usage
API báo2.268.846tokens, usage completeness=true. Max prompt Book12.520tokens,
Adaptive16.442tokens; đây là peak request thực tế, không phải test262K trênL4.
Qwen stopped1container, reranker0; inventories[] verified10:42UTC07/10
(17:42giờViệtNam). Saucleanup không gọi endpoint lại.

Artifacts:`tmp/t101/fresh-v1/{manifest,run-inputs,report,audit}.json`,
`cases.jsonl`, `comparison.csv`, hai cleanup receipts. Saved raw receipts và
planner/support diagnostics ởsaved-v2. Không commit generated artifacts.

## Hướng tiếp sau phép đo

Ưu tiên sửa contract sao chép bằng refs/IDs tới spans có sẵn của question và
evidence, derive text local; giữ schema/provenance strict, không nới quote
matching hay thêm regex theo câu benchmark. Sau đó kiểm độc lập requirement
coverage và applicability/exception proofs, thay vì tin qualificationsChecked
do model tự gán. Phải freeze một thí nghiệm mới, giữ kết quả âm này, dùng bộ
held-out và review support semantics trước gap retrieval hoặc promotion.
**Chưa triển khai thay đổi contract tiếp theo** trong T101; không đổi prompt
sau scores để kiếm gain. ACD/QLoRA và kiến trúc Adaptive/router giữ nguyên.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-support.ps1 -OutputDir tmp/t101/saved-v2
```

Artifacts không commit: `tmp/t101/saved-v1/` lỗi wire giữ lịch sử,
`tmp/t101/saved-v2/` phép đo hiện hành. Verification trong plan/pyproject và
[eval README](../../packages/eval_harness/README.md).
