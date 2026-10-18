# Protocol development v5 — diagnostic sau T117A/T113B

13/10/2026. **PROPOSED_FOR_REVIEW / LIVE_NOT_RUN**. User yêu cầu thực hiện
kế hoạch mới; bản này cụ thể hóa T117B để review thay đổi dependency trước live.
V4 và các approvals/receipts cũ giữ nguyên. Không promote R1 verifier hoặc V3 judge.

## 1. Khác biệt có chủ đích với v4

| Nội dung | v4 đã duyệt | v5 đề xuất |
|---|---|---|
| Gate mở phép đo | T109 quality/T116 calibration PASS | Technical parity đạt; đo diagnostic cả lỗi đã biết; judge provisional |
| Shared arithmetic | Guard tại freezev4 | T113B equation parser có boundary/citation/prose support và same-claim conclusion check |
| Semantic profile | LEGACY | LEGACY; tất cả development reviewer flagsOFF |
| Judge | LEGACY đã pin | Cùng LEGACY/temp0, ghi UNCALIBRATED; source adjudication bổ sung riêng |
| Snapshot/provenance | v4 | Freezev5 mới và runtime code/config snapshot sau T113B; không sửa lockv4 |
| Kết luận được phép | Development metrics có limits | Chẩn đoán tầng lỗi/paired development results; không release hoặc held-out superiority |

Đây là **thay đổi dependency thí nghiệm**, không đóng T109/T116 tổng hoặc nới
semantic/calibration tolerance. BudgetR1 không dùng lại. Live chỉ sau approval
hash-bound riêng cho v5 và runner đủ khả năng enforce contract.

## 2. Dữ liệu, methods, metrics và common conditions

Giữ source300 SHA `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`,
same50IDs/families của v4:13DIRECT,10SYNTHESIS_COMPARISON,22SCENARIO_CALCULATION,
2CLARIFICATION,3INSUFFICIENT_EVIDENCE. Mỗi method50rows/45grounded/5behavior.
User đã duyệt300; không tái author/relabel. DEVELOPMENT_REUSED/heldOutfalse.

B1_DENSE/B2_HYBRID/B3_GRAPH dùng native512chunks; Adaptive actual LLM router
chọn Hybrid164articles hoặc Hierarchy/BookRAG726families. B3 không chuyển sang
BookRAG; forced branches chỉ là diagnostic riêng khi được định nghĩa trước run.
Giữ encoder AITeamVN revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,
1024dims/L2/max2048/no prefix; source/index/Graph/Tree/Mapping hiện hành.

Shared heading-only presentation, cap36000UTF8bytes cả heading; original text và
raw/native/presented context lưu riêng. Không equal-search-depth; units512/164/726
khác nhau được báo. Native top_k100, Adaptive retrieval settings như v4.
Recall@5 chính,MRR@5 phụ và selected-context recall/bytes/units riêng;
scorer2.2 SHA `d514c5753073b41b8ef1aa21d51337bf69b118c6b6a3e6ac57df80676b29df0d`.

EmpirioLabs `qwen3-5-4b`, revisionUNKNOWN,temp0/thinkingfalse/webfalse;
timeout240s,transport retries0. Decision1024,planner1024,FAST8192,DEEP16384,
rerank2048/support4096 nhưng cả hai featuresDISABLED. Common generation/review
DEEP_NON_THINKING cho bốn methods. Các flags source-first/premise/requirements/
rule-witness experimentsOFF; defaultLEGACY semantic verifier/repair2 giữ nguyên.
T113B chung cho mọi method. Không dùng gold/reference/judge trong workflow.

## 3. Stages và nguồn của kết luận

Lưu first draft PRE_VERIFIER với đúng context/ordering/hash đã gửi; POST_VERIFIER
là response cuối (ANSWER/CLARIFICATION/ABSTENTION/ERROR), cùng toàn attempts,
verdicts/repair drafts/contexts/usage/time. Không chọn answer tốt nhất từng ca.
Semantic PASS không là nhãn đúng; outcome và source adjudication riêng.

Grounded errors/no-answer giữ mẫu số45/method. Judge errors giữ evaluation failure,
không lấy score từ JSON bị reject; báo INCOMPLETE nếu chưa đủ eligible scores.
Non-grounded answer axes/retrievalN/A, hỏi lại/từ chối rà nội dung riêng.
No draft có statusMISSING_DRAFT, không ghi một câu rỗng như đã được model sinh.

Judge independent officialDeepSeek `deepseek-flash`,temperature0/thinkingdisabled/
max2048,LEGACY prompt identity, exact-input dedupe như ADR0055, method names blind.
V3 không chạy trong protocol này. Scores giữ ba trục0/1/StrictAND và gắn nhãn
PROVISIONAL_UNCALIBRATED; không tự đổi nhãn để khớp adjudication.

## 4. Batches và caps đề xuất

Đếm physical inference START trước transport; probe/catalog metadata riêng,
không retry POST. Một max32Qwen calls/workflow là safety ceiling trên code
LEGACY hiện hành: clarification≤2 + router≤1 + planner≤4 (hai retrieval attempts,
mỗi planner≤2) + grounded clarification≤2 + generation≤6 (initial+2repairs,
mỗi lần≤2shape attempts) + verification≤12 (3cycles ×local2+holistic2) =27.
5calls dư không cho thêm role/vòng mới; runtime vượt bound phải dừng và audit.
Không per-claim isolated review, rerank/support hoặc requirements calls.

| Batch | Workflows/outputs | Qwen cap | DeepSeek cap | Gate tiếp theo |
|---|---:|---:|---:|---|
| Technical smoke | 2grounded questions ×4methods +2Adaptive behavior =10 | 320 | 0 | Transport/schema/parity/lineage không lỗi trước development |
| Development | 50 ×4methods =200 | 6400 | 720 | Chạy đầy đủ, errors giữ rows; không reset/retry whole case |
| Fixed evidence | 12questions,1initial generation+verifier/question | 72 | 24 | Không repair/regenerate; chẩn đoán khả năng dùng source |

DeepSeek720 là worst-case360grounded stage inputs (45×4×PRE/POST) ×2attempts;
exact duplicates/no-answer giảm calls thực tế. Fixed12×2judgeattempts=24.
**Tổng tối đa6792Qwen +744DeepSeek =7536physical inference attempts**.
Đây là trần kỹ thuật, không dự báo chi phí/token/latency; đo actual calls/usage.
Không tự bật live hoặc lấy quyền budgetR1 trước đây làm approval bảng này.

Smoke grounded IDs `pilot-002` (DIRECT) và `pilot-146` (COMPARISON), lấy item hash
thấp nhất ở từng nhóm theo seed dưới đây; không đổi câu theo smoke outcome.
Hai behavior: `pilot-019` clarification từ sample và câu ngoài scope
`Thời tiết hôm nay thế nào?`. Browser/API/SSE dùng một grounded smoke request
thay cho request CLI tương ứng, không cộng thêm case hoặc tạo best-of.
PARSED technical verdictFAIL giữ như một diagnostic outcome, không ép supported.
Behavior response sai nghĩa và schema/provider ERROR không mở smoke gate.

Development methods chạy interleaved theo seeded order20261013; không cold-start
một method rồi gọi latency của riêng nó đại diện toàn bộ. Whole workflow timeout
theo bound/contract được runner khai báo và kiểm trước run; nếu chưa có cancellation
receipt thì không coi per-call240s là deadline toàn workflow. Tổng tối đa8giờ/batch,
hết giờ ghi remainingNOT_RUN/INCOMPLETE, không loại khỏi expected pairs.

Fatal config/auth/model/hash/contract drift dừng batch. Error cá biệt giữ row và
tiếp method/case kế tiếp trong bound;3transport errors liên tiếp across requests
dừng, giữ restNOT_RUN. Không có automatic resume/network reconnect generation;
nếu stop cần disposition riêng trên exact request journal, không reset attempts.

## 5. Fixed-evidence12 và source adjudication

Selection thuần metadata trong50: mỗi3grounded types lấy4family có SHA256UTF8 của
`t117-fixed12-v1:20261013:<questionFamilyId>` nhỏ nhất. Có exposure từ T104, không
gọi fresh. Không chọn bằng score hay trạng thái lỗi. IDs đã tính trước live mới:

| Type | IDs |
|---|---|
| DIRECT | pilot-002, pilot-119, pilot-042, pilot-215 |
| SYNTHESIS_COMPARISON | pilot-146, pilot-142, pilot-029, pilot-073 |
| SCENARIO_CALCULATION | pilot-077, pilot-094, pilot-179, pilot-256 |

Context chỉ chứa literal canonical source text +citation metadata, bao đủ các
support groups và ngoại lệ material từ nguồn đã khóa, cap36000bytes. Source
selection/order phải được rà và freeze trước model output. Không lấy reference
answer/required claim text làm prompt trả lời. Nếu source cap không đủ ghi
CONTEXT_INCOMPLETE, không tự tăng cap hoặc bỏ case. Fixed context không thay score
actual-router retrieval và không tạo đáp án oracle để runtime chọn.

Review random set24method/case rows được chọn trước outputs: mỗi3types ×4methods
×2families nhỏ nhất theo SHA256 `t117-audit-v5:20261013:<method>:<familyId>`;
review PRE+POST khi códraft. Đây là random audit48stage slots, không chọn theoPASS.
Thêm mọiworkflow ERROR/ABSTENTION, behavior mismatch, judge error, PRE/POST
disagreement và paired-method disagreement; target tối đa400stage slots của
development, dedupe theo exact question/context/answer/citation input. Hai nhóm
random/targeted báo riêng. Adjudication chỉ đọc blinded answers + source, không
đưa tênmethod/judge/verifierverdict vào bước gán nhãn ban đầu.

Reviewer ghi C/R/K và lý do/quote/page cho từngmaterialclaim, missing information
và validity của gate, reviewer kind/time/hash. AI theo quyền user đã giao ghi
USER_DELEGATED_AI, không HUMAN_REVIEWED. UNKNOWN/PENDING giữ rõ; không tự suy
human full-corpus approval. Không sửa gold300 hoặc raw automated scores theo nhãn.

## 6. Thống kê và điều kiện kết luận

Giữ paired family bootstrap10000/seed20261010,CI95%,6primary contrasts
(3baselines ×Recall@5/Strict), adjusted CI99,1667% như v4 approval. Code T124A còn
cần implement/test. Judge failures không bị drop để tạo completepaired Strict;
có thiếu thì chỉ descriptive counts/INCOMPLETE, không tính CI trên subset tùy ý.
Adjudication output và automated output là hai biến có labels/provenance riêng.

C2 chọn tầng sửa theo traces: candidate/selection/scope miss, generation
application/omission, deterministic rejection, semantic falseaccept/reject,
judge interface/semantic errors. Một shared improvement làm cảbaseline tốt lên
không tự là contribution riêng Adaptive. Không có mục tiêu cam kết Adaptive thắng.

## 7. Freeze và implementation còn cần trước live

Public `protocol-freeze` hiện chỉ freeze sample/protocol/scorer/common-profile;
không đủ enforce budgets/adjudication/control dependencies mới. T117B2 cần
run policy typed với tests, runtime code/config snapshot có arithmetic/verifier
fingerprint, capped provider journals và stage/context mapping; API smoke dùng
cùng common profile, không lấy max40 của runner T109B cũ để giả cap320.
Mỗi slice≤5files. Không chạy CLI `baseline-comparison --protocol-reviewed` chỉ
vì đã tạo manifestv5. Technical freeze có machinePENDING_REVIEW không thay approval.

Current fingerprints sau T113B:
arithmetic `3e4a320bb39097fe55ac0e92b1ecbde342e18f839f4874e57ac5beec3bb5f5a2`;
verifier `afb9b0cadceb8ea7e65ad3b2d11d482aa47ef6580b2064ff7aafc6757459d0ac`;
common runner `df3b4e6c4bd9c26cd909ef371f9f1d07db10b6ae29a420723566f30a639d7991`.
Code drift trước run cần freeze mới; v4/R1 unchanged immutable history.
