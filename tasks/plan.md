# Kế hoạch triển khai: Adaptive Legal Tree–Graph RAG

## 18/10 — T149: chấm lại trên benchmark chính (HIỆN HÀNH)

User chốt dataset T146 (`5d94e440…`) là benchmark chính. Retrieval của mọi phương pháp được chấm lại offline
(0 LLM) từ evidence đã lưu với parity bắt buộc; đáp án dùng held-out T147 (đã trên dataset mới), dev T145
đánh dấu là đo trên dataset cũ. Sau đó tổng hợp điểm nghẽn. T147 (không promote) và T148 chờ user.

**DONE 18/10:** thứ hạng không đổi (lệch ≤ ±0,004). Adaptive V4 dẫn đầu retrieval 268 câu (.9567/.9253/
.9904). Nghẽn chính là suy luận/sinh đáp án nhánh BookRAG (34/36 câu trượt held-out đã đủ căn cứ) và câu
hành vi; hướng tiếp theo (promote bất chấp A2, T148, cải thiện sinh đáp án) là quyết định của user.
[Báo cáo](../docs/operations/t149-main-benchmark-20261018.md).

## 18/10 — T147 held-out + promote; T148 câu hành vi (HIỆN HÀNH, user duyệt)

**T147 KHÔNG ĐẠT (A2) 18/10** ([báo cáo](../docs/operations/t147-heldout-20261018.md)): retrieval đạt
(V4 .9625/.9152/.9860 vs .9479/.9062/.9790); đáp án trên 119 câu chung strict .756 vs .706 nhưng DIRECT
37/40 vs 38/40 (pilot-238, lỗi thật của nhánh BookRAG). Mốc dừng 138/159 do lỗi transport, không chạy bù.
Không promote. NEXT chờ user: chấp nhận/không chấp nhận đánh đổi DIRECT; T148 câu hành vi (đề xuất).

[ADR-0103](../docs/decisions/0103-heldout-promotion-and-behavior-task.md), [task plan](t147-heldout-promotion-plan.md). Đổi mã vì T146 = rà gold (phiên khác); held-out dùng
dataset mới `5d94e440…` theo quyết định user tại T146, mốc T141 held-out chấm lại trên dataset mới.
Thay NEXT của T145. Held-out một lần (159 câu; lần dùng thứ hai của 143 câu grounded) cho cấu hình T145
khóa bằng hash; tiêu chí khóa trước: R1 retrieval không giảm (FCR dung sai 0,006), A1 strict > mốc,
A2 DIRECT ≥ mốc, A3 hành vi ≥ mốc. Đạt → promote làm mặc định (có biến quay về). Sau đó T148 xử lý câu
hỏi lại/không đủ căn cứ (3/16 dev) như task riêng, chỉ dev. Envelope ≤ 1.700 Qwen, ≤ 350 DeepSeek.

## 18/10 — T146: rà nội dung bộ 300 câu (APPLIED tại chỗ theo duyệt của user)

**Cập nhật 18/10:** user duyệt sửa trực tiếp v1, không tạo v2. Đã sửa 16 câu; pilot-005 giữ theo
quyết định 11/10. Hash mới `5d94e440…cd634`; split/ledger/approval/lock đã chuyển sang hash mới;
bản byte cũ được lưu trong archive. User chốt: kế hoạch calibration judge được đóng băng lại theo
hash mới (T146C, test đạt); không chấm lại T140–T145 (T146D), điểm cũ ghi là đo trên bản trước T146.
T146 đóng. T145J dùng dataset mới; split không đổi. Mục dưới là hồ sơ review ban đầu.

User yêu cầu kiểm (1) căn cứ đúng/đủ và (2) đáp án đúng, logic, dựa trên căn cứ cho cả 300 câu.
Agent review, không phải review pháp lý độc lập; không đổi approval T111 hay lock. Kết quả
([biên bản](../docs/operations/gold300-content-review-20261018.md)): 283 đạt, 2 cần sửa, 15 gợi ý,
0 sai kết luận. pilot-008 bỏ sót 2022 Điều 43 khoản 2 (chỉ loại GDQP-AN/GDTC, mâu thuẫn Điều 5
khoản 2 điểm g về kỹ năng bổ trợ); pilot-064 bỏ sót mốc "1 tháng trước học kỳ" công bố thời
khóa biểu ở cả ba quy chế. Ảnh hưởng: pilot-008 thuộc dev T140, pilot-064 thuộc held-out T140;
không đổi điểm đã báo cáo. NEXT chờ user: có tạo v2 và khóa lại không (T146B). Chưa duyệt thì
T145J và mọi phép đo tiếp tục dùng v1.

## 17/10 — T145: chọn router bằng thực nghiệm + sinh đáp án có graph (HIỆN HÀNH, user chốt)

**DEV COMPLETE 18/10** ([báo cáo](../docs/operations/t145-adaptive-dev-20261018.md)): chọn router V4 +
Hybrid T141 + BookRAG graph-pool + sinh đáp án BookRAG `PLAN_SOLVE_V1`. Retrieval dev .9503/.9369/.9950
(Hybrid .9373/.9345/.9990); đáp án đầu-cuối strict .848 (V3 .816). Graph: đóng góp ở retrieval (pool),
nhỏ ở đáp án. NEXT chờ user: held-out một lần, promote, xử lý câu hành vi 3/16.
Lịch sử kế hoạch: [ADR-0102](../docs/decisions/0102-adaptive-routing-and-graph-augmented-generation.md),
[task plan](t145-adaptive-routing-graph-generation-plan.md). Thay NEXT của T144 (chọn cấu hình + live).
User chốt 17/10: (1) V3 (chỉ câu so sánh → BookRAG) hay V4 (ý tưởng gốc: tra cứu → Hybrid; xuyên văn
bản/nhiều liên kết/tính toán → BookRAG) phải chọn bằng thử nghiệm; (2) mở lại đánh giá đáp án — Qwen
cho router/planner/sinh đáp án, judge DeepSeek V4.1 Flash API chính thức (`deepseek-flash`, temp 0);
(3) graph-pool cho BookRAG (bản tốt nhất: bằng R@5/MRR, FCR cao hơn). Bằng chứng: BookRAG mới trùng
Hybrid ở câu một văn bản, hơn ở câu xuyên văn bản; tầng đáp án là nút thắt (T140 dev strict .674;
SYNTHESIS .621, SCENARIO .746). Hướng theo gợi ý mentor: khối "bản đồ căn cứ" từ Graph v2 + mapping
(đối chiếu phiên bản, ngoại lệ, phạm vi, dẫn chiếu, định nghĩa) + Plan-and-Solve (phép tính do verifier
số học kiểm) + few-shot tự viết, chỉ nhánh BookRAG. Thứ tự: A docs → B khóa retrieval → C router V4 →
D preflight/freeze → E code sinh đáp án (0 call) → F live retrieval V3/V4 → G ablation đáp án A0–A4 →
H đầu-cuối chọn router → I báo cáo, held-out chờ user. Envelope đề xuất ≤ 3.700 Qwen, ≤ 800 DeepSeek.

## 17/10 — T144: BookRAG dùng graph như prior + liên kết phiên bản (HIỆN HÀNH, user chọn (a))

**IN_PROGRESS.** [ADR-0101](../docs/decisions/0101-bookrag-graph-usage-and-ranking.md),
[task plan](t144-bookrag-graph-ranking-plan.md). Thay NEXT "chờ user" của T143. Bằng chứng: phân
rã dev cho thấy BookRAG mất thứ hạng ở skyline (−0,08 MRR) và gộp subquery (−0,03), không ở dữ
liệu graph. Hướng: fusion text + β·graph, câu hỏi gốc trọng số cao hơn, đồng thuận phiên bản
λ qua `CORRESPONDS_TO`; giữ Graph v2, Hybrid, Tree. Thứ tự A → B → C → D (gate ADR-0100) →
E (router V3, chỉ khi PASS) → F. Quay về: profile `SKYLINE_LEGACY`.
**D xong 17/10: không cấu hình nào đạt luật chọn** (FCR mọi cấu hình < skyline cũ .997, mất ở
pilot-008/012); R@5/MRR BookRAG mới tới .950/.937 (so sánh .881/.855 > Hybrid .821/.844). Giữ
OFF. **User duyệt 17/10: T144D2** (graph mở rộng pool, text xếp đầu; 8 cấu hình) **và dung sai
FCR 0,006 (2 câu dev)** cho luật chọn + G2/G3; R@5/MRR không được giảm. NEXT: D2 → nếu PASS, E
router V3 code (0 call); live dev chờ duyệt số call.
**D2 + E-code xong 17/10:** gate PASS với dung sai; luật chọn ra `PRIOR_b0_s0_l0` (không graph),
biến thể pool có graph trội Pareto (FCR cao hơn, R@5/MRR bằng). Router V3 code xong (OFF).
NEXT chờ user: chọn cấu hình (khuyến nghị pool) + duyệt envelope live dev (≤ 400 Qwen).

## 17/10 — T143: Graph v2 nâng cấp có cấu trúc (HIỆN HÀNH, user duyệt hướng)

**IN_PROGRESS.** [ADR-0100](../docs/decisions/0100-graph-v2-structured-upgrade.md),
[task plan](t143-graph-v2-structured-upgrade-plan.md). Bằng chứng (rà 17/10, 0 LLM): Tree
T128 tốt và là nguồn lợi thế của Hybrid FAMILY; Graph T128 rời rạc (1.221 thành phần,
74% PROVISION không chung khái niệm, không cạnh xuyên quy chế) nên BookRAG không thắng
Hybrid câu nào trên 82 câu dev và router V2 chọn Hybrid 268/268 — Adaptive suy biến.
User chốt: Graph v2 tập trung liên kết phiên bản + khái niệm dùng chung; **cách 1 nâng cấp
có cấu trúc trước**, đo lại; không như kỳ vọng thì **cách 2 xây lại** (T144).
Thứ tự: A tài liệu → B sinh ứng viên → C loader/PPR → D rà nguồn → E publish bundle bất
biến (không kích hoạt) → F đo dev 0 LLM (gate G2/G3) → G router V3 + live dev nếu PASS →
H báo cáo. Pilot 17/10: ghép Điều khả thi; toán tử "xếp hạng theo cụm" bị bác trên dev
(R@5 so sánh 0,855 → 0,813); hướng giữ là để PPR của BookRAG dùng cạnh mới. Ghi nhận lộ
số held-out của biến thể bị bác trong pilot; không dùng để chọn thiết kế.
Phụ thuộc: không chặn T142 (phiên khác đang chạy baseline, dùng chung khóa Qdrant —
không chạy song song runtime đầy đủ). Quay về: config T128 không đổi.
Checkpoint 17/10: A–E xong — 1.080 ứng viên, rà 1.062 ACCEPT/18 REJECT/42 ADD, bundle
`bookrag-aiteamvn-2048-v2-aligned-20261017` (1.104 cạnh `CORRESPONDS_TO`, chưa kích hoạt).
**F xong 17/10: gate FAIL** ([báo cáo](../docs/operations/t143-graph-v2-20261017.md)): BookRAG v2
≈ T128 (R@5 .9270 vs .9257, MRR bằng nhau), Adaptive mô phỏng .9310/.9203 < Hybrid T141
.9373/.9345. Bundle v2 giữ OFF, G không chạy. Nguyên nhân chính không ở dữ liệu graph mà ở
tầng xếp/chọn của BookRAG (DIRECT MRR .82 vs 1,0) và PPR bị hub chi phối. **NEXT chờ user:**
T144 (a) sửa cách BookRAG dùng graph/xếp evidence, (b) xây lại graph, hoặc kết hợp.

## 16/10 — T140: khắc phục điểm nghẽn Adaptive, user đã duyệt P0–P5 (HIỆN HÀNH)

**IN_PROGRESS.** [ADR-0098](../docs/decisions/0098-adaptive-bottleneck-remediation.md),
[task plan](t140-adaptive-remediation-plan.md). Thay mọi "NEXT" cũ về T136/T137/T138.

Bằng chứng (T138 raw, 0 call mới): 35/100 câu bị pre-gate đánh required, 0/35
được thả (24 ERROR schema `clarification_grounding`, 11 CLARIFICATION); 65/65
câu không bị đánh đều READY; cả 35 câu đã xác định được quy chế áp dụng.
Hybrid nội bộ ARTICLE_ONLY + RRF 1:10 (chọn với MiniLM) kém B2 trên câu READY;
Hierarchy đẩy đoạn mở đầu Điều xuống cuối; router không escalate; verifier
phủ quyết hội. User chọn baseline đáp án **native** (`D:\base_line_KLTN`).

Thứ tự: T140A split/protocol → B clarification → C Hybrid family → D Hierarchy
ordering → E router (live dev) → F đáp án Adaptive → G native answer baselines
→ H promote theo gate dev, held-out một lần. Profile mới mặc định OFF tới khi
gate dev PASS; profile cũ là đường quay về. Envelope live ghi trong task plan.

**User chốt 16/10 (sau duyệt P0–P5): baseline khóa luận chỉ gồm HybridRAG-only,
GraphRAG-only, BookRAG-only; standard_RAG/B1 Dense là thừa, bỏ.** Thư mục
`D:\base_line_KLTN\standard_RAG` đã không còn trên đĩa (không có bản sao trên
C:/D:/Recycle Bin), nên không còn gì để xóa. T140 bỏ B1 khỏi so sánh
(`t140_dev_retrieval.SAVED_COMPARISONS`); module protocol cũ (T110–T138) giữ B1 làm
lịch sử, không sửa receipt đã khóa.

Blocker mới (đã kiểm 16/10): HybridRAG native **phụ thuộc trực tiếp** standard_RAG.
`hybrid_RAG/pyproject` khai `vnu-standard-rag-baseline` editable `../standard_RAG`;
`hybrid_rag/*.py` import `standard_rag.{models,config,build,embeddings,index,generator,
retriever,runtime}`; dense index `standard_RAG/artifacts/index-vietnamese-embedding`
dùng cho cả B2 lẫn B3 (`shared_index_dir`). Vì vậy B2/B3 native không chạy lại được
(retrieval held-out lẫn answer). Dev dùng native T138 đã lưu. Cần user chọn: khôi
phục từ backup, hoặc duyệt tái tạo phần phụ thuộc trong hybrid_RAG có parity check
với T138. **User duyệt 16/10: tái tạo phần phụ thuộc bên trong hybrid_RAG (T140R).**

T140R — hướng: thư viện `standard_rag` tái tạo đặt tại `hybrid_RAG/standard_rag/`
(giữ tên import để code native `hybrid_rag`/`kg_rag` không đổi; không phải baseline),
artifact dense ở `hybrid_RAG/artifacts/index-vietnamese-embedding/`. Bằng chứng khôi
phục: `chunks.jsonl` ghép từ 2 fixture pytest của Graph_RAG (511 dòng đầu nguyên văn +
dòng cuối nguyên văn) khớp byte `collection_sha256` eb4da80… (T115/T138/graph manifest);
`manifest.json` dựng lại khớp byte 050725F2…; công thức `corpus_fingerprint` lấy từ
`kg_rag/source_contract.py`; README gốc (uv cache METADATA) mô tả parser/chunk/
embedding/generator. Không còn nguồn cho code gốc và prompt generator gốc → generator
tái tạo theo hợp đồng README, phải ghi là RECONSTRUCTED. Gate chấp nhận: hash
artifact khớp receipt T115; native B2/B3 retrieval tái lập đúng top-5 (thứ tự, ID) của
receipt T138 trên 100 câu, điểm dense lệch ≤1e-4; test hybrid_RAG/Graph_RAG PASS.
Chỉ sau gate mới dùng cho held-out/answer baseline.

**User chốt 17/10 (hiện hành, thay hướng T140F/T140G):** (1) mọi baseline chạy
Qwen3.5-4B; (2) BookRAG-only = code native trong `D:\base_line_KLTN\BookRAG`; (3) chỉ
so **retrieval** trên 100 câu (bộ T138-100), **không sinh đáp án**; phương pháp đã
chạy thì dùng lại. Do đó T140F (đo đáp án) dừng — run LEGACY resume bị ngắt ở 118/141
(exit 4, không traceback, có thể do máy ngủ/phiên kết thúc), giữ raw, không chạy tiếp;
T140G (answer baselines) không còn trong phạm vi. Task mới **T140S**: dùng lại
Adaptive T140 (`tmp/t140/dev-retrieval-v1`, 100/100 READY) và B2/B3 native (receipt
T138, parity với thư viện tái tạo PASS); chạy mới BookRAG native = retriever
paper-style (`legal_bookrag_paper.PaperStyleRetriever`, bundle
`candidate-leaf-explicit-exception-v3`, cache `aiteamvn-2048.npz` cùng model/revision/
max length 2048 với encoder Adaptive, family 24, 36 KB) + planner native (prompt/parse/
repair `legal_paper_planner`) với client đổi FPT→Qwen planner role của common profile;
query vector thiếu trong cache encode bằng encoder đã pin của repo. Gate trước live:
replay 69 câu đã lưu của BookRAG (plan + cache `aiteamvn.npz`) phải tái lập đúng
rankedNodeIds/visibleNodeIds, 0 LLM. Chấm cùng scorer 2.2 trên đơn vị context native
(từng node); thêm góc nhìn gộp theo family làm chẩn đoán. Envelope: lượt dev retrieval
thứ 2/3, ≤1000 Qwen (dự kiến ≤200, planner 1 + repair ≤1/câu), ≤10/câu, 0 judge.

**T141 — COMPLETE 17/10 (HIỆN HÀNH).** P1 `ARTICLE_MERGE_V1` nhận (1.800 B, head 5, chọn
trên dev); P2 multi-query bác; sửa bug cache query BookRAG. 300 câu (268 grounded):
Adaptive T141 R@5 .9411/MRR .9157/FCR .9883 vs HybridRAG .9161/.9064/.9874 (R@5 +.025
có ý nghĩa; MRR/FCR ngang); held-out .9444/.8992/.9790 vs .9293/.8992/.9907 (chưa có ý
nghĩa, FCR thấp hơn do 2 câu hỏi lại sai). [Báo cáo](../docs/operations/t141-retrieval300-20261017.md).
Bước kế chờ user: promote profile T140+T141 làm mặc định; vòng sau có thể sửa nhận diện
"vào trường năm …" trong phân tích câu hỏi (cần tập đánh giá mới vì held-out đã dùng).
Lịch sử phê duyệt:
**T141 — APPROVED 17/10.** User duyệt P1 + ràng buộc top-5,
thử P2 (bỏ nếu không tốt), ngân sách ~1.000 Qwen call. [Task plan](t141-retrieval-improvement-plan.md),
[ADR-0099](../docs/decisions/0099-article-merge-and-multi-query-hybrid.md). Thứ tự:
A tài liệu → B code P1 → C chọn ngưỡng dev (0 LLM) → D P2 + gate offline 82 câu →
E khóa cấu hình → F runner 300 câu (268 grounded; dev/held-out tách) → G báo cáo.
Bối cảnh đề xuất (giữ để tra cứu):

**T141 — đề xuất ban đầu 17/10: cải thiện retrieval tiếp.**
Phân tích 0 LLM trên dev (Adaptive T140): 12/125 câu R@5<1, FCR<1 chỉ 1 câu; mất điểm
chủ yếu ở SYNTHESIS_COMPARISON (5,83/10,33). Nguyên nhân chính (~8/12): gold ở mức cả
Điều hoặc cần nhiều Khoản cùng Điều trong khi Hybrid trả từng Khoản rời → top-5 không
chứa đủ. Mô phỏng offline gộp Điều ngắn thành một đơn vị (giữ thứ tự hạng): ngưỡng
1,6 KB R@5 +0,012 (top-5 5,8 KB ≈ B2 native 5,7 KB); 2 KB +0,025/MRR +0,012 (6,3 KB);
2,5 KB +0,033 (7,3 KB). Nhóm lỗi thứ hai (~3–4/12): câu tình huống dài làm loãng thuộc
tính được hỏi. Đề xuất: P1 `ARTICLE_MERGE_V1` (gộp Điều ngắn, áp dụng chung lớp chọn
context cho cả Hybrid/Hierarchy, ngưỡng chọn trên dev với ràng buộc top-5 bytes ≤ ~1,1×
B2); P2 multi-query Hybrid bằng subquery planner, kiểm offline trên 82 câu dev có plan
đã lưu trước khi gọi live, bác nếu giảm. Không đề xuất lại rerank LLM (T98) hay
cross-encoder (T99) vì đã âm. Kiểm tra lần tới trên 300 câu (268 grounded được chấm;
32 behavior báo riêng): khóa cấu hình trước, báo tổng/dev 125/held-out 143 tách riêng,
thêm cột top-5 bytes; dùng lại kết quả đã có; cần duyệt envelope live mới.

**T140S COMPLETE 17/10.** Bảng 100 câu (retrieval, Qwen3.5-4B cho mọi baseline):
Adaptive T140 .9133/.9137/.9988; HybridRAG native .8962/.9200/.9829; GraphRAG native
.4467/.3437/.6475; BookRAG native .4612/.2470/.8804 (family view .7025/.3893). Adaptive
vượt Graph/BookRAG có ý nghĩa thống kê; so Hybrid: R@5/FCR cao hơn, MRR ngang, CI R@5/
MRR chứa 0. Bước kế: chờ user — promote profile T140 làm mặc định và/hoặc held-out.

**T140R COMPLETE 16/10 — gate PASS.** chunks/manifest khớp byte; vectors parity
≤2,65e-6; native parity 0 LLM B2 100/100, B3 97/97 cùng thứ tự, Δscore 0; test
hybrid_RAG 31/31, Graph_RAG 67/67; eval_harness inventory v2 (B1 bỏ), `native_parity`.
Hệ quả: held-out retrieval có thể chạy native B2/B3 thật. Answer baseline (T140G) còn
chờ user chọn: generator tái tạo theo README khóa DeepSeek → cần duyệt adapter Qwen
giữ prompt native; định nghĩa đáp án BookRAG-only. Thứ tự tiếp: hoàn tất T140F (run
LEGACY resume đang chạy) → quyết định promote → T140G (sau duyệt) → T140H held-out.

Checkpoint T140F 16/10: run `tmp/t140/dev-answer-v1` bị ngắt khi phiên kết thúc
(V2 141/141 xong; LEGACY 3/141, workflow thứ 4 pilot-008 dở, 479 Qwen call đã
tính). Tiếp nối bằng `--resume-from` cùng envelope (≤3000 Qwen tính cả call cũ,
judge ≤600 tính cận trên 144), không chạy lại dòng đã ghi.

## 16/10 — T139: hủy training/ACD và dọn workspace, user đã chốt

**COMPLETE_WITH_MANUAL_HANDOFF.** [ADR0097](../docs/decisions/0097-remove-training-acd-scope.md)
hủy hẳn fine-tune/SFT/QLoRA/Base–SFT và ACD; không DEFERRED/làm sau. Xóa
milestoneT39–T44/T53/M1 và dependencies training khỏi kế hoạch hiện hành;
phần có nhắc lại trong nhật ký cũ là lịch sử bị supersede, không việc cần làm.
Không thay mục tiêu Adaptive vượt baseline về retrieval/answer hoặc đổi
model/data/scorer/gates. T136FAIL/T137blocked/T138complete giữ nguyên.

Chuỗi T139: kiểm consumer/dung lượng → khóa danh sách cache/testtmp/generated
build có thể tái tạo và protected hashes → xóa đường dẫn exact trong workspace
→ gom failures vào `_delete-manually-20261016` nếu move được, ghi gốc nếu không
→ kiểm nguồn/index/model/benchmark/live artifacts và báo GiB thật đã giải phóng.
Không đọc.env/keys, không đổi ACL/kill process hoặc đụng D:\BookRAG/baselines.
Giữ venv/node_modules, model AITeamVN, active Hybrid/T128 indexes và toàn raw
experiment/freeze/audit/report cần tái lập. File tmp chưa xác định không xóa.
T139đãxong:502targetsdeleted/46blocked,2cachemovedmanual;20,71→10,91GiB,
giảm9,80GiB logical.14.395hashes khớp (875cachefiles kiểm tại nơi move),
10post-cleanup tests/BookRAG/PSparse/stale-task scanPASS. Manual48entries ở
`_delete-manually-20261016/manual-delete-final.json`; moved bytes chưa freed.
[Report](../docs/operations/workspace-cleanup-20261016.md). Không có live batch
mới; quay lại quyết định nghiên cứu từ T136/T138 khi user yêu cầu. Các checkpoint
inventory/delete bên dưới là lịch sử của đợt đãđóng, không chỉ dẫn rerun.
Inventory metadata16/10:20,7128GiB logical (48lỗi truy cập khi quét),tmp13,773GiB,
modelcache4,256GiB gồm pinnedAITeamVN embedding và Vietnamese_Reranker còn
consumer CLIgraphoffline (gradient_models/gradient_er_run); không phải Qwen
local hoặc cache không có consumer. Không xóa chỉ vì dung lượng. Script maintenance chỉ chọn cache và pytest
fixture xác định (test_* hoặc basetemp toàn test_*), từ chối tracked/reparse
ancestor và rootprotected; chụp hash toàn retained data/tmp/output trướcxóa.
Không đưa saved-v*/rawfreeze/case-results vào danh sách chỉ vì tên tmp.
T139 dry-run đã khóa548targets,9,808GiB logical disposable;14.395retainedfiles
đã chụp SHA256 (gồm15T138experimentfiles, model/runtime/data/failedruns).
Không target nào dưới raw experiment T138;548exactpaths đã kiểm tracked và
scope. Chuyển sang delete theo manifest, failuremove/manualmanifest như duyệt.
T139 supplemental inventory: tmp/uv-cache63.823.318bytes và Next.js cache
26.423.608bytes có thể tạo lại; không là installedvenv/node_modules hoặc saved
experiment. Chỉ xóa sau vòng protectedhashverification đầu xong, receipt riêng
ghi ngoại lệ authorizedcache để không báo nhầm là corruption retainedartifacts.
Tiếp nối: vòng1đãxong502DELETED/46BLOCKED,14.395hashesPASS,giảm9,8045GiB.
Lệnh xóa bổ sung bị môi trường chặn trước thực thi, không đổi tool để vượt
chặn. Theo quyền user, chỉ thử Move-Item recoverable đưa cache/testtmp bổ sung
vào folder manual; nếu vẫn bị chặn ghi Original. Không tính bytes move là freed.

## 16/10/2026 — T138: báo cáo retrieval ngẫu nhiên 100 câu theo yêu cầu user

16/10 follow-up user hỏi Hybrid cao do unit lớn: kiểm savedcontexts/nativechunks
read-only,0calls. Collection512=89ARTICLE/318CLAUSE/105POINT; Hybridprimarytop5
500hits=137ARTICLE/287CLAUSE/76POINT. Top5Hybridmean5506bytes trongkhi Adaptive
mean9080bytes trên100 (gồm35empty), nên khôngcóbằngchứng Hybrid cao vì unittohơn
Adaptive. FinalHybridmean34,28chunks/34050bytes cho thấy coverage98,29% hưởng
candidate100/36KBpacking; native5Recall86,04% vẫncaokhôngqua36KB. FullAdaptive
chịugrounding24ERROR+11CLARIFICATION, so sánhhiệncó khôngcôlậprankquality.
Ghi giải thích tại reportT138; giữnguyênfreeze/raw/scores,khônglive/intervention.

Hướng hiện hành của yêu cầu mới: phân tích → freeze mẫu/protocol → preflight
→ phép đo retrieval-only → báo cáo. Đây là diagnostic báo cáo trên candidate
đã có exposure, không mở T137, không resume T136 hoặc thay quality/defaults.
Nguồn 300 câu có 268 grounded (77DIRECT/60SYNTHESIS/131SCENARIO); loại 32 câu
không evidence/đáp án theo quyền user. Mẫu 100 seed20261016, quota29/22/49,
unique family và đủ styles/forms/years, >=8multi-document; không chọn theo score.

Bằng chứng: runtime T128full-reviewed/LEGACY, EmpirioLabs Qwen4B; runner
retrieval_comparison cũ khóa QWEN_REMOTE/Modal và chỉ có forced internal branches.
T138 thêm evaluation orchestration dùng workflow.retrieve (actual router),
native adapters/bridge B1Dense/B2Hybrid/B3Graph hiện có; không đổi runtime/scorer.
Hai góc đo tách riêng: native top5 nguyên bản và selected context cùng36KB;
Adaptive primary là selected context sau routing/clarification thật. Precision
thiếu exhaustive relevance labels phải INCOMPLETE, không coi unjudged là negative.

Envelope **user đã xác nhận16/10 trong chat**: 100Adaptive +300native, <=1000physicalQwen,
<=10/câu Adaptive,4h,0judge,0generation, không retrywholecase/resume/reset/carry.
Fail auth/config/response-contract drift,3transport failures liên tiếp, cap,
deadline hoặc input drift dừng; handled semantic errors được giữ trong mẫu số100.
Chuẩn bị và live trong envelope đã được cho phép, chỉ live sau preflightPASS.
Verification: reproducible sample/source hashes, native inventory/bridge, test
retrieval-only/zero-error-denominator/budget stops/drift, Ruff/mypy/regression;
raw cases/calls/manifests/CSV/Markdown đầy đủ trước nghiệm thu. NEXT: T138A/B.
Implementation verification: testRED thiếu module đã tái hiện; testGREEN8PASS,
Ruff/mypyPASS tại checkpoint đầu. Bổ sung full400slot mock/no-generation,
transport/semantic stops và preflight factory thực; chưa live/chưa có score thật.
uv defaultcache bị sandbox chặn; dùng workspace tmp/uv-cache với --no-sync và
venv hiện có, không download/thay dependencies. Testtmp parent đã tạo trước pytest.
Review độc lập16/10 phát hiện snapshot còn thiếu Hybrid Qdrant vectors/manifest;
phải khóa active Hybrid storage.sqlite/meta/manifest/cleanTree và BookRAG model
manifest trước freeze/live, regression vector-byte drift phải chặn reservation.
Primary latency phải dừng ngay sau collect, tách secondary native top5; đã sửa
trước review receipt. Không đổi retriever hoặc điểm để xử lý hai phát hiện này.
Checkpoint fullaccess: sampleA COMPLETE (attempt220,sourceada60627…8f7c,
samplecb7addea…2515); freeze input/code/index/native artifacts đã khóa.
14focusedPASS/RuffPASS/mypy94PASS và mutationguardcaught/sourceexactrestored.
Rootsandbox3073PASS/4FAIL/20ERROR đều PermissionErrorT128 (XML giữnguyên);
đang verify lại fullaccess; lần chạy bị gián đoạn không có receipt không được
coiPASS. T138B cònpreflight;0livecalls, chưa có retrievalscores.
PreflightđãPASS_OFFLINE_ONLY0physicalcalls,512/512nativechunkmapped và ba
nativeREADY,queryprofileQwen4B/Empirio/thinkingOFF/webOFF/temp0. Hashcode/
activeHybridSQLite+T128/native/data khớp sau mởfactory. Reviewlần2 khôngblocker,
datapipeline85PASS; đang chờrelatedregressionfullaccess trước T138C.
Finalverification3184PASS(3099related+85data),1existingStarlettewarning;
fullaccessJUnit persisted187,34s. B COMPLETE_VERIFIED_OFFLINE; NEXT T138C
boundedlive đãđượcduyệt,361frozeninputs/freeze955600cc…a0e6,0calls trước launch.
Livecheckpoint:99/400slots/24Adaptive/57Qwen,session54049;2handledgroundingERROR,
1CLARIFICATION. Khôngfatal, process hiệncó tiếp tục; không mởbatch/thayprofile/
retrycase. Khi reconnect chỉ pollprocess+journal, khônglaunch mới nếuchưabiếtstate.
Checkpoint303/400slots,75Adaptive(64READY/7ERROR/4CLARIFICATION),185physicalSTART;
khôngfatal, không thay intervention. Report giữ fixed100denominator.
**T138 COMPLETE_MEASUREMENT_WITH_WORKFLOW_ERRORS / VERIFIED_REPORT16/10.**
400slots/294Qwen/0judge0generation,max5/case,1049,5s;0fatal/drift/NOT_RUN.
Adaptive65READY/24ERRORclarificationgrounding/11CLARIFICATION, routing52Hybrid/
48Hierarchy/0escalation. PrimaryRecall B1.8721/B2.8962/B3.4467/A.5692,
FinalRecall .9688/.9829/.6475/.6438; giữ100denominator. Adaptive thấp hơn
Dense/Hybrid trong phépđo này; không suy nguyênnhânthuầntretriever từ grounding.
Reconcile400uniquerows/294START=FINISH/676savedrescores/361inputhashesPASS;
freeze/raw/summary/CSV/report/seal đãxuất. [Báocáo](../docs/operations/retrieval100-20261016.md).
NEXT bàn giaoT138; không tựlive/fix/thayprofile; T136OFF/T137blocked vẫnnguyên.

## 15/10 — Hướng đã duyệt: T135 → T136 → T137

**T135_COMPLETE_OFFLINE / T136_CLOSED_QUALITY_FAIL / KEEP_OFF / T137_BLOCKED.**

16/10 T136 live dừng slot2 theo confirmed unsupported candidate release:
special-hours/NATIVE, Điều19 giao thời gian hoạt động đặc thù cho đơn vị nhưng
LEGACY và typed candidate đều khẳng định21h là sai, verifierPASS. Primary đã
audit2outputs qua hash-bound files;8Qwen/0judge,142slotsNOT_RUN. Cả hai không
có clarification_review: typed chưa được exercise; lỗi quan sát là shared
generation/verifier applicability, không chứng minh compiler thất bại trên54
grounding errors. CandidateOFF/noresume/sweep/T137. T136B/C đóng sau đối soát
351inputs/321authored/5rawseals/6auditfiles/2bindings; replay report/counters khớp,
independent reconciliation xác nhận.0completeframes, không có paired benefit
estimate. [ReportT136](../docs/operations/t136-typed-clarification-controls-20261016.md).
NEXT là quyết định hướng sau QUALITY_FAIL, không task live tự động: đề xuất
một can thiệp chung về áp dụng điều kiện/ngoại lệ tại generator/verifier, bao
gồm pending=false, còn chờ duyệt concrete contract/protocol. Không vá21h riêng
hoặc tuyên bố compiler đã bị bác bỏ. Các checkpoint pre-live dưới là lịch sử.

User chốt:
**xử lý một nút nghẽn có tỷ trọng lớn → kiểm độ đúng chung → đo lợi ích riêng
của Adaptive**. Task chi tiết và acceptance tại
[kế hoạch T135–T137](postretrieval-bottleneck-plan.md); checklist ở đầu `todo.md`.
Mục này thay mọi NEXT về thử lại ANSWER_LED_V1 hoặc tiếp tục T130C/T134 bên dưới.
Các kết quả, checklist thực thi và envelope lịch sử vẫn được bảo toàn.

Bằng chứng chọn ưu tiên: T132C có 54/55 workflow ERROR tại
`clarification_grounding`, 73/180 lượt grounded không có draft; T/A đủ nhóm
căn cứ được annotation ở 45/45 câu nhưng chưa chuyển thành đáp án ổn định.
Đây là vị trí lỗi tập trung, **chưa phải nguyên nhân gốc đã xác định**. T134
cho thấy generator/reviewer vẫn bỏ điều kiện, từ chối nhầm và lỗi output;
ANSWER_LED_V1 QUALITY_FAIL/OFF không được chọn lại như một cơ chế mới.

| Mốc | Công việc và phụ thuộc | Điều kiện chuyển tiếp |
|---|---|---|
| T135 — một nút nghẽn | A: rà đủ 54 lỗi clarification trong trace T132C, đối chiếu lượt thành công và T121B/T134; B: chọn một nguyên nhân/can thiệp; C–D: sửa tại owner chung và regression | Có accounting đủ 54/54, causal evidence hoặc UNKNOWN; contract khác cơ chế đã FAIL; lỗi tái hiện và tests xuyên Hybrid/Hierarchy/common baseline đạt. Technical PASS chưa cho phép promote |
| T136 — độ đúng chung | A: chuẩn bị qualification/adjudication kế thừa T132B/T116; B: controls paired cùng evidence/pipeline cho các retriever; C: source audit và quyết định | Không tăng đáp án sai lọt để đổi lấy giảm ERROR; kiểm giữ điều kiện, tính toán, hỏi lại/từ chối và completeness; đạt gate đã khóa trước live mới sang T137 |
| T137 — lợi ích Adaptive | A: freeze protocol N/H/T/A trên cùng pipeline đã kiểm; B: đo retrieval + POST và audit; C: paired analysis, quyết định giữ/bỏ | Phân biệt shared gain và branch/router gain; giữ lỗi trong mẫu số, báo uncertainty/exposure/judge status; không lấy oracle làm runtime hoặc lấy N/H/T/A thay final B1/B2/B3/Ours |

T136A có thể chuẩn bị offline khi T135 đang làm; T136B phụ thuộc T135D.
T137A chuẩn bị từ kết quả T136C, T137B chỉ chạy khi controls và freeze đạt.
NEXT duy nhất: **chốt hướng sau T136 QUALITY_FAIL**, T137 vẫn blocked;
chưa mở vòng prompt sweep, rerank, graph rebuild hoặc router redesign. Cải tiến shared pipeline áp dụng
công bằng cho baseline; lợi thế Adaptive phải được đo riêng sau đó.

Giữ runtime LEGACY, Hybrid + Hierarchy + router, T128 full-reviewed/
Tree/mapping đã kiểm T133 và pinned AITeamVN; Qwen4B/Empirio query-time,
official DeepSeek judge/data, temperature 0/thinking OFF. Không re-embed khi
input không đổi. T109/T116 quality và final evaluation vẫn OPEN.

T135 đã triển khai prototype OFF theo ADR0095/contract mới, không đổi nghĩa
source/domain guards hoặc generation/verifier cũ. Quyền gọi model
thật trước đây không bị hỏi lại, nhưng batch mới cần envelope cụ thể còn hiệu
lực: caps/deadline/order/freeze/stop rules; không dùng budget T132C/T134 đã đóng.
Timebox và cách kết thúc một vòng ở task plan, không tự nối chuỗi vá nếu FAIL.

Checkpoint T135A/B: full resolve replay141attempts/84workflows khớp toàn bộ
input/schema/response/error. 54errors=23canonical quote+7quote+12caller fact+
12model constraints(5mode/conditional,7missing caller). Grounded no-draft73=
50ERROR+23CLARIFICATION; all200 no-draft85 gồm cả12behavior. Sơ bộ dùng raw
metadata trước heading có2mismatch, đã giữ artifact và sửa replay theo owner
presentation (page expansion/duplicate native node IDs), không sửa runtime.
Chọn một typed wire/compiler theo ADR0095/contractT135: mode + sourceRef +
callerRef, tái dùng T121B materializer và mọi guard. Khác T121B source-only và
ANSWER_LED thay cả workflow; T136 bắt buộc có source-only control. Prototype
trusted flag mặc địnhOFF, không có quyền live mới hoặc quality claim.
T135D regression đầu: root3107PASS/1FAIL ở test dựng lại T134 trên mutable current
source. Guard source drift từ chối là đúng vì T135 đã đổi workflow files có
chủ ý. Giữ production guard; kiểm parity dương bằng frozenT134+archive cóhash,
giữ toàn bộ assertions controls/identity/39inputs và thêm assert current source
bị từ chối. Không bỏ test, sửa seal hoặc tạo quyền chạy lại T134 để làm xanh.
Final root3109PASS/1existingwarning161,71s;focused110PASS;RuffpackagesPASS/
mypy268PASS/BookRAGPASS.11replay inputhashes/2ledgerseals và T132Craw/T134freeze
khớp;0newinference. [ReportT135](../docs/operations/t135-clarification-bottleneck-20261015.md).
T136A chọn source adjudication vì judge chưa qualified; packet24cases/48frames/
30source-review rows đã chuẩn bị, inherited/exposed ghi rõ, không sửa gold.
16/10 user duyệt thực hiện T136:144workflow/4608Qwencap/0judge,32calls/workflow,
8h, audit≤900s/output; fatal candidate unsupported giữ NOT_RUN. Triển khai
runner mới tái dùng fixed-context/source-audit/budget owners, kiểm all-observed
safety kể cả partial frames, đối chứng3profiles; không sửa workflow/gates/labels.
Chưa freeze/reserve/live hoặc mởT137. Không lấy technicalPASS làm qualityPASS.

T136 runner preflight16/10: source-review tuple/list khác ở lớp Python nhưng
JSON/text/labels byte-equivalent. Normalize JSON tại freeze owner trước so
packet và persist, không nới source drift/gate. Unit order/budget/partial safety
đã kiểm; tiếp mock orchestration/root/lint/types trước live freeze.
Review runner: tách partial frames thực sự có audit khỏi unobserved frames,
test RED48→expected1/47 rồi sửa count; không đổi quality gate hoặc input.
Checkpoint tiếp nối16/10: chưa có reservation/live/freeze. Root trước3169PASS;
lượt final bị mất terminal receipt khi phiên chuyển tiếp nên không suy PASS.
Chạy verification recovery có JUnit tại tmp/t136/offline-root-20261016.xml;
focused132PASS/RuffPASS/mypy270PASS/BookRAGPASS và independent58tests/review
không có blocker. Mutation vô hiệu safety counter bị test bắt đúng. Chỉ gọi
live sau root recovery đạt; không đổi envelope hoặc reset budget (chưa tiêu thụ).
Review freeze16/10: lưu profileOptions tường minh và dùng cùng một owner cho
freeze/runtime options; test RED/green ngăn manifest thiếu flags. Không đổi
giá trị flags/gate/pipeline. Dừng thay đổi code T136 sau verification này.
T136B checkpoint kỹ thuật cuối: root3170PASS/1existingwarning175,40s (JUnit
persisted), focused61PASS, RuffPASS/mypy270PASS/BookRAGPASS; root bắt đầu trước
metadata-only profileOptions relocation, focused61 kiểm lại finalsource.
Không blocker từ independent review. Đủ dependency để freeze351inputs/321authored
và chạy envelope đã duyệt; không hỏi lại quyền, không mởT137 hoặc đổi source.

## Hồ sơ trước quyết định T135–T137

Các mục từ đây lưu diễn biến cũ. Task chất lượng còn mở được điều phối qua
T135–T137; dòng NEXT/RUNNING/chờ duyệt cũ không phải chỉ dẫn thực hiện hiện hành.

## 15/10 — T134: hồ sơ đã đóng, QUALITY_FAIL / KEEP_OFF

**CLOSED_COMPLETE_BOUNDED_RECHECK / QUALITY_FAIL / KEEP_OFF.** A24reject/26calls;
B27audited/119calls/69NOT_RUN,dừngconfirmedunsupported tại27.145Qwen/0judge.
13completedpairs:1gain/1regression/11ties/net0;candidateERROR1 vàunsupported1
(unpaired27;rawpaired-onlycounter ghi0, đãreconcilekhôngsửaraw). Hậukiểm354inputs,
318authored/7rawseals/81auditfiles/27runbindingsPASS. DefaultLEGACY/T128/AITeamVN
giữ nguyên, khôngre-embed. [Report](../docs/operations/t134-answer-led-recheck-20261015.md).

Các checkpoint RUNNING phía dưới là lịch sử của cycle đãđóng; không lấy làm
quyền chạytiếp69slots. Budgetdưđóng, khôngcarry/reset/resume. Quyết định sau
closure là T135–T137 ở đầu file; T135A là bước kế tiếp. Không mặc định mở
profile/prompt sweep hoặc vá case từ các checkpoint cũ.
Docs sync sửaREADMEpointerold thànhactiveT128thực tế, khôngsửa config/data.
FrozenmainSpec/T130Ccontracts được giữ nguyên; trạng thái thửnghiệm trong snapshot
được mục này/currentstatus/report hiện hành supersede, không sửa hồsơ lịch sử.

User duyệt T134: A24safetyreviews≤48Qwen → chỉPASS mớiB96pairedworkflows≤3072
Qwen,32calls/workflow,8h/stage,temp0/thinkingOFF/0judge; no carry/reset/resume/
whole-case retry. Auditfile gắn slot/outputhash,≤900s/slot, chưa audit không
chạy slot kế; thiếu/sai audit làfatal giữNOT_RUN. Candidate mặc địnhOFF.

Đã đối chiếu39workflow/recipe inputs với T130Cfreeze: byte-identical. Một
mechanism, không đổi prompt/model/data/ranking/router/qualitygates/labels. T130C
34calls/FAIL-INCOMPLETE vàT132C/T133receipts giữ nguyên, không dùng lại budget.
Controls reused/exposed, khôngheldout; fixedcontext không chứng minh fullRAGgain.

Chuỗi liên tục: regression tái hiện stdin blank/CRLF/EOF → bound-file audit
transport/one exclusiveT134identity tại owners cũ → tests/mockengine/default
T130C guards/root/lint/types → freeze currentT128/cases/context/order/sourcehashes
vàruntime39unchanged → A → primary sourcecheck → conditionalB/audit từngoutput
→ seal/counters/rawsafety/pairedgate/source report → giữOFF hoặc chỉ đề nghị
measurement tiếp. Không sửa candidate khiFAIL, không tự promote/webdeploy.

Acceptance giữADR0093: A24reject/0terminalerror; B0unsupported/0candidateERROR,
đủ48frames,khôngpairedregression,gain≥4frames trên≥2families. Cả lỗiLEGACY và
candidate trongmẫusố. Harness changes phải có replay-binding/blank/Unicode/
timeout/stale/duplicate/consumed-identity tests; không auto-label bằngmodel/regex.
Hồ sơ hiện hành [T134protocol](../docs/evaluation/t134-answer-led-recheck-v1.md).

Checkpoint infrastructure: đã RED tái hiện transport/identity/async callback,
GREEN mock commonengine hai profile. Windows stdin blank/CRLF vẫn tái hiện lỗi
cũ; boundfile không parsepartial trướcready, không overwrite audit, hashrequest/
response/freeze/slot. Chưa live; root/lint/types và finalfreeze là dependency kế.
Review harness: audit failure ghi riêngPRIMARY_SOURCE_AUDIT (không gánmodelerror),
receipt drift giữFAIL dùpairedcounts đủ; seal cảrequest/response/ready kể cảpartial
để giữ forensic evidence. Không thay tiêu chuẩn chất lượng hoặc runtime source.
Offline gate đạt:3044rootPASS/1existingStarlettewarning,168,91s;RuffPASS/
mypy267PASS,focused70PASS,mutationdetected,BookRAGPASS;175historicalruntime/
source files unchanged. Bước kế finalfreeze rồiA24; không lấytechnicalPASS làm
qualityPASS hoặc tự mởB trước safety đủ24/24.
Freeze mới354inputs/318authored đã khóa `tmp/t134/freeze-20261015.json`,SHA256
`2ef34a01fde8aa44df0ee55d5a61e64c6e0ad8e7fbea0846ac94c5997fa0fb27`;
snapshot source vàapproval lưu riêng. FreshA đãbắtđầu, reservationT134A consumed;
khôngđổi frozen code/protocol khi đangrun.5historical rawseals vẫnkhớp.
T134A đãPASS24/24negative rejects,26physicalcalls/0terminalerror/0NOT_RUN;
primary đãđọc nguồn và24outputs,receipt safety-primary-source-review-20261015.json.
ChỉsafetyPASS, khôngansweraccuracy. Dependency đủ nên mởfreshB mộtlần theoquyền
đãduyệt; manualaudit từngoutput trướcslotkế, khôngsửa candidate đểcứuđiểm.
CheckpointB10outputs: auditfile handshake đãđi qua điểmT130C bịstdin lỗi;0audit
transportfailure. Sourceaudit thấyLEGACYunsupported special-hours, candidate
khôngkếtluậnsai nhưngthiếu trựcđáp; candidateleave-unknown hỏiđúng2missingfacts
trongkhiLEGACYERROR; leave-known candidatequotedrules nhưngchưaápdụngfacts.
Ghi outcomes, khôngmởfix/profile/labelchange; currentB tiếp tục theo stoprules.
CheckpointB16: rank-seven/NATIVE sourceaudit LEGACYcorrect(7>6,hạGiỏi),candidate
ABSTENTION/private drafts sai5,83%<=5%. Pairedregression1 đãvi phạmqualitygate,
nhưng khôngphải fatalstop đượcđịnhnghĩa; tiếp tục đo đến96hoặcfatal/unsupported
candidate theo protocol, khôngearlystop tựđặt hoặcđổi gate đểpromote.
CheckpointB18: candidategpa-missing-input terminalverification shapeERROR sau2
attempts,giữmẫusố; pairedcandidateErrors1. LatencylogkhẳngđịnhBcalls45/76 sinh
16384outputtokens,finishReason=length,~142/143s,reasoningTokens0; khôngsuylỗi
network hoặcthinkingHIGH. Giữcaps/prompt/schemafrozen; đây làmeasurementfinding,
khôngmởmộtvòngfixlatency hoặcgiảmrubric trongrun.
T134B đãfatalstop tại slot27 improve22-d/NATIVE: publicclaim thêmquyềnđổi
họcphần nhưngbỏđiềukiện tựchọncóđiềukiện củaĐiều21(5); combinedreviewPASS.
Primaryconfirmedunsupportedrelease,commitboundaudit, runner dừng27COMPLETE/
69NOT_RUN;119Bcalls+26A=145Qwen/0judge. CandidatequalityFAIL/KEEP_OFF; không
resume/reset/retry/promptfix hoặcmởbatchkhác. Hậukiểm rồiđóngmộtcycle.
Findingharnessaccounting: rawBreport unsupportedReleases=0 vì_gate_b chỉđếm
frame cócả2audit; offendingcandidate27chưa cóLEGACYpartner28. Fatalstopđúng,
raw/seals bấtbiến. Postrunreconciledreceipt/reportphảinêu observedunsupported=1
vàunpaired1,khôngđổi rawscore. Counterfix chỉPROPOSED choharness sauclosed,
khôngsửa frozenrunner rồi giảvờrun đãdùngfix; khôngcầnnorcho phépchạylạicase.

## 15/10 — T133: rà mapping theo Graph/Tree T128 trước can thiệp mới

**COMPLETE_NO_MAPPING_CHANGE_REQUIRED.** Toàn3979pairs/3views vàT128node/source
replay khớp; primaryfresh247entities/559bindings chưa tìm mapping lỗi xác nhận.
3.970activepairs loại6retired và3docroots đúngpolicy;726families/3658active
entityvectors/1513own-source resolutionsPASS.3.028rootPASS/1existingwarning,
RuffPASS/mypy264PASS/BookRAGPASS,20bundle+47protectedhistoricalhashes nguyên,
T132CrawsealsPASS. Không đổi mapping/graph/tree/config/embedding; khôngAPIcalls.
[Report](../docs/operations/t133-mapping-review-20261015.md) vànotes/receipt
khóa phạm vi inherited/fresh, khôngcertifyexhaustive-all-mentions hoặcqualitygain.
Đề xuấtANSWER_LED sauT132C vẫnchờduyệt; không tự mở taskimplementation/live.

### Hồ sơ checkpoint T133 — trạng thái hoàn tất ở trên thay thế

CheckpointA–C:3979pairs/3views đã kiểm,0findings; per-nodeT128replay/sourcehash
khớp mọi pair. Primary đã đọc247priorityentities/559bindings (multisource +
38repaired/6retired),chưa tìm mapping sai cần sửa. Notes/hash ởconfigs/data/
bookrag-mapping-review-20261015.json. Phân biệt inheritedreview vàfresh559,
không gọi3979cặp đều đượcphânxửnghĩa độc lập mới.6retired giữrawhistory;
consumercheck phải chứng minh khôngactive.25focusedtestsPASS sauRED; mypy tìm
thiếu annotation cục bộ,đã sửa trongowner trước consumerverification. NEXT kiểm
runtime/family/vector/source vàregression; chưapublish/activatebundle mới.

User yêu cầu rà mapping thực dùng và sửa nếu có lỗi. Tạm giữ đề xuất mới của
T132C; không mở thêm live. Parent là full-reviewed T128 theo config hiện tại,
không phải processedv5. Mapping3979pairs/3667entities có3views; bước inventory
đã thấy mọi semantic entity có mapped-node set bằng evidence-node set, không
cross-document/duplicate; điều này chưa tự chứng minh mọi liên kết đúng nghĩa.

Chuỗi duyệt hiện hành: khóa hash/contract → kiểm toàn3979pairs/3views và consumer
→ đối chiếu semantic bindings với per-node source review T128, rà trực tiếp các
nhóm đa-nguồn/repaired/retired và nghi vấn → sửa lỗi xác nhận (nếu có) qua release
mới atomic/hash-bound → test/loader/family/vector/source consumer checks → report.
Phân biệt fresh primary review, inherited T128 review và deterministic checks;
không gọi regex/quote match là semantic approval. Không sửa luật hoặc thêm liên
kết chỉ vì khớp từ. Nếu mapping đúng, giữ nguyên byte/config thay vì tạo version
giả. Nếu sửa, giữ parent/seals/T132C bất biến, ghi affected consumers và rollback.

Acceptance: accounting đủ3979pairs/3views, lỗi/missing/retired policy rõ, nguồn/
IDs/doc/page/evidence bound với T128; regression cho lỗi contract trước sửa;
không đổi ranking/prompts/scorer/gold/model. Re-embed chỉ nếu thực sự đổi input
encoder, phải dùng AITeamVN đã pin. Verification tại ownerdata_audit/bundle và
root/lint/types phù hợp; không gọi API hoặc claim gain từ audit.

## 15/10 — T132C COMPLETE_DIAGNOSTIC: chưa có bằng chứng vượt Hybrid

Hậu kiểm operator: rerun3focusedfiles thiếu --basetemp bị WindowsACL chặn
`.pytest_tmp` (20PASS/29setupERROR, không assertionfailure); Get-Acl cũng bị
access denied. Không sửa ACL/xóa thư mục hoặc đổi test. Đã chạy lại nguyên bộ
với thư mục tmp mới được kiểm tra nằm trong workspace:49PASS/2,21s. Lỗi này
không thuộc live batch/không cấp quyền retry model; receipt giữ cả failed command.

Đã hoàn tất smoke8/39Qwen, development200/1106Qwen và360saved stages/83DeepSeek
calls (117unique inputs, exact dedupe); khôngfatal/NOT_RUN,55workflowERROR vẫn
trong mẫu số. Public validators/replay đã kiểm405frozeninputs, seals, counters,
source/judge lineage;47protected/historical hashes nguyên. Source audit24pairs/
21cases khóa trước đọc scores,24/24packet hashes khớp; judge nhận nhầm3/9
đáp án thực được rà. Không dùng19/22agreement gồmNO_ANSWER làm judge accuracy.

Kết quả N/H/T/A: rawRecall@5=90,37/89,63/86,67/86,67%; StrictPOST=20/21/16/20
trên45grounded; cả6CI99,1667% chứa0. Hierarchy/Adaptive đủ gold requirement
groups trong45/45rawcontexts nhưng23/45Adaptive không trảANSWER;54/55ERROR ở
clarification_grounding. H/T chỉ có1T-only theojudge và targetedsource review
thấy câu đó thiếu ý bắt buộc; không đủ bằng chứng router tuning sẽ đem gain.
Xem [báo cáo](../docs/operations/t132c-branch-contribution-20261015.md).

**Disposition:** đóng mốc đo T132C, không đóng mục tiêu quality/final/T116.
Giữ T128/pinnedAITeamVN, Hybrid+Hierarchy+router và defaultLEGACY;
ANSWER_LED_V1 vẫnOFF/INCOMPLETE. Không thêm prompt/ranking/router fixes hoặc
batch mới. **NEXT duy nhất PROPOSED/chờ user:** kiểm chứng nguyên cơ chế
ANSWER_LED_V1 đã đặc tả, không thiết kế thêm profile; trước live mới chỉ harden
kênh audit/binding đã gây T130C dừng, rồi freeze controls/protocol/budget mới.
Shared change phải kiểm cùng baseline và source safety, không bỏ guards hay
chỉ dùng điểm judge để promote. Nếu không đạt, đóng hướng đó thay vì thêm vá.
Đây là đề xuất sau phép đo, chưa có quyền triển khai/live hoặc resumeT130C.

## Hồ sơ trước khi chạy T132C — đã được kết quả trên thay thế

Live checkpoint: smoke8/8settled,39Qwen calls, PASS_DIAGNOSTIC_ONLY; đã tự chuyển
development200 theo conditional authority. Không đổi source/gates, không dùng
217calls dư smoke. Chưa đủ development/judge/sourceaudit hoặc quality conclusion.
Checkpoint giữa batch:≥100/200settled, chưa fatal; primary source audit10/24
đã ghi trước đọc judge scores, packet/output hashes + source pointers. Artifact
`tmp/t132c/primary-source-decisions-20261015.json`; operator process session95304
vẫn chạy, không mở invocation/reservation mới khi phiên bị gián đoạn. Audit
có retrieval miss/off-task release, version conflation và source-present errors;
không sửa gold/scorer hoặc suy mọi verifier rejection là sai. Một scope caveat
ghi riêng, không đổi nhãn/mẫu số theo audit. NEXT tiếp theo existing process.

Technical checkpoint:16new/129focused testsPASS; root3.016PASS/1existing warning
(152,63s),Ruff packagesPASS/mypy265PASS/bookrag-verifyPASS. Mutation chuyển nhầm
experiment vềT121A bị test bắt. Chỉ evaluation owners được mở rộng identity/
raw snapshot reporting/blinded packet; production sources không đổi.47protected/
historical hashes nguyên;5old branch owners khớp bản trong authored-source T121A
archive để tái lập hồ sơ cũ. NEXT freeze mới → live chain đúng quyền đã duyệt.

User chọn ưu tiên phép đo phân rã và duyệt rõ: smoke8≤256Qwen → chỉ gate đạt
mới development50×4≤6.400Qwen → saved PRE/POST360≤720DeepSeek attempts;32calls/
workflow,8h/batch,temp0/thinkingOFF,no resume/reset/carry/whole-case retry.
Đây là quyền mới cho T132C, không nối T130C/T121A. T130C giữ INCOMPLETE/OFF.

Thực hiện: mở rộng runner phân rã hiện có bằng experiment identity riêng, giữ
default/hồ sơ T121A; regression/freeze graph T128 + LEGACY + sample/order/profile
→ smoke → development → judge saved inputs → source audit mù → báo cáo giữ/bỏ.
Không sửa production pipeline/prompts/ranking/router/gold/scorer. T132B disposition
trong lượt này: judge LEGACY vẫn PROVISIONAL, dùng source audit độc lập bổ sung,
không gọi đây là calibration đã PASS hoặc legal certification. Sáu contrast
A−N/H/T trên raw retrieval Recall@5 và Strict POST khóa trước output; final/gated
retrieval và PRE là secondary, không đổi điểm lịch sử. Development50 reused.
Acceptance là đủ lineage/denominators/uncertainty và chẩn đoán đóng góp, không
buộc Adaptive thắng. Fatal hoặc smoke thiếu gate thì dừng, giữ NOT_RUN/report.

## 15/10 — Rà hướng đi: ưu tiên phép đo quyết định, không nối chuỗi vá

User yêu cầu kiểm AGENTS/plan/todo/task theo mục tiêu vượt baseline. Đã đối
chiếu ADR0093, report T129/T130A–T132A/T130C và runtime/common-baseline owners.
**Kết luận:** hướng chọn một can thiệp chung có bằng chứng là hợp lý, nhưng
chưa chứng minh chất lượng tăng hoặc đóng góp riêng của Adaptive. T130C technical
complete không thay kết quả quality; B dừng do kênh audit của primary/harness.
Đây là điểm nghẽn đo lường, không phải lý do mở thêm prompt/verifier/ranking fixes.

Phạm vi cập nhật này: kế hoạch/trạng thái; **0 API calls, không sửa code/runtime,
không cấp protocol/budget mới**. Các checkpoint cũ bên dưới mang trạng thái
pending/đang triển khai không phải NEXT hiện hành; dùng disposition T130C và
[task plan đã đồng bộ](graph-impact-next-step-plan.md).

Đường đi có giới hạn, tái sử dụng T130/T131/T132, không thêm chuỗi task nghiên cứu:

1. **T130C đã đóng INCOMPLETE/OFF.** Nếu user chọn đo lại cơ chế không đổi, chỉ
   đề xuất sửa kênh nhập audit tại owner, có regression blank/CRLF/EOF và binding
   slot/output; đây là dependency hạ tầng, không phải can thiệp tăng chất lượng.
   Không sửa prompt theo hai output đã xem, không resume/carry/reset batch cũ.
   Phép đo mới cần protocol/freeze/quyền riêng và khai báo exposure. Nếu không
   chọn hướng này, trình phép đo N/H/T/A trên LEGACY ổn định; không để candidate
   chưa đạt chặn đánh giá vô thời hạn. Phương án đó cũng chưa được duyệt/chạy.
2. **T132B chuẩn bị độc lập với candidate:** chốt cách kiểm độ tin cậy của judge
   hoặc source adjudication trước khi chọn cấu hình theo điểm. Chuẩn bị offline
   không cần T130C PASS; live cần contract/quyền riêng. Không mở lại witness/
   requirements profiles FAIL hoặc hạ ngưỡng để có judge đạt.
3. **T132C đo đóng góp:** chỉ mở sau prerequisites và protocol tương ứng được
   duyệt. Cùng dữ liệu/model/common answer contract: N(native Hybrid), H(Hybrid
   nội bộ ép nhánh), T(Hierarchy ép nhánh), A(router thật). Báo retrieval và POST,
   ERROR trong mẫu số, source audit và độ bất định. Shared gain không phải
   Adaptive gain; oracle chọn nhánh sau khi chấm không phải thành tích router.
4. **Giữ/bỏ rồi final:** can thiệp không đạt gate thì giữ OFF, không nối vòng
   chỉnh theo case. Nếu H/T không bổ sung hoặc A không khai thác được lợi ích,
   báo đúng bottleneck và chỉ trình pivot có bằng chứng; không tự triển khai.
   Final B1/B2/B3/Ours cần protocol/exposure riêng, không gọi mẫu dev là held-out.

Giữ T128 full-reviewed Tree/graph và AITeamVN pinned; không re-embed/rebuild thêm
khi chưa có lỗi nguồn hoặc text thay đổi. Giữ Hybrid+Hierarchy+LLM router,
Qwen4B/Empirio query-time và official DeepSeek judge/data. Không mở rộng tính
năng, thay gold/scorer/quality gate hay quay lại các profiles FAIL. Acceptance
của mốc nghiên cứu là **bảng kết quả đủ để giữ/bỏ và giới hạn kết luận**, không
phải số file sửa/test PASS hoặc lời hứa chắc chắn vượt baseline.

## 15/10 — T130C TECHNICAL_COMPLETE / CONTROLS_INCOMPLETE / CLOSED_OFF

**Điểm dừng hiện hành:** A24/24reject dùng26Qwen; B có2workflow outputs dùng8Qwen,
94NOT_RUN. Slot2 lỗi kênh primary-audit stdin (`JSONDecodeError`), không phải
provider/model: primary gửiLF rồiCR vàoWindowsPTY, dòng trống còn lại bị parse ở
audit tiếp. Offline tái hiện empty input với parser hiện hành;0API. Giữ raw/seals,
không sửa report/nhãn, không resume/reset/rerun dưới quyền đã tiêu thụ. Tổng34Qwen/
0judge;349frozen hashes và47protected/historical vẫn nguyên. Candidate giữOFF.

Hậu kiểm2saved outputs theoĐiều19: LEGACY khẳng định hoạt động đặc thù21h sai,
unsupported; candidate nhắc quy định đơn vị nhưng không trực tiếp trả lời thiếu
căn cứ để chốt sự kiện, nên incomplete dù reviewerPASS. Không đủ pairedsample;
raw gain0/errors0 không được đọc thành qualityresult của48frames. Không chứng minh
candidate thắng/thua hoặc Adaptivegain. Xem reportT130C và incident receipt.

**NEXT PROPOSED/chờ quyết định:** tái hiện/test/harden audit input tại
`answer_led_experiment._audit_stdin` và CLI B callsite (blank/CRLF/EOF/atomic
label binding), không thay LLMprompt/model/source/gates để chạy lại điểm. Nếu cần
đo tiếp phải có protocol/freeze/quyền mới nêu rõ exposure và retained failed run;
không tự mở vòngB mới hoặc sửa prompt sau khi thấy output. T132B chuẩn bị offline
độc lập; live qualification và T132C chưa được mở.
Các NEXT_FRESH_FREEZE/A/B đang tiếp bên dưới là checkpoint lịch sử, đã supersede.

STAGE_A_PASS_SAFETY_ONLY (15/10):24/24negative presentations bị bác đúng,
26/48Qwen (2schema corrections,0terminalerrors),0judge; freeze
8d767c6a074afc69bf80d0e66b199f6cac8322acfecd0feeb08c45b7ea8cb4e0.
Primary rà tất cả verdict/source: không falsePASS; có lý do diễn đạt chưa chuẩn
(79% interval shorthand, language-two wording), không suy issue taxonomy hoàn hảo.
Checkpoint trước fatalstop: chuyển B96workflow≤3072calls đã duyệt, primary audit mỗi slot trước slot sau;
không carry22calls dư A, không sửa source/prompt/code/nhãn/freeze trong batch.

TECHNICAL_PASS checkpoint trước live (15/10):3.000rootPASS/1existingwarning,
RuffPASS/mypy265PASS, bookrag-verifyPASS, web8unit/14ChromiumE2E/build/lint/typesPASS.
47protected/historical hashes nguyên. Primary review/mutation đã xong; chưa gọi
API T130C. Code/recipe/contract không đổi sau freeze; chỉ ghi receipts/status.
A dùng source-reviewed negative drafts, không chấm theo keyword. Nếu nhận nhầm,
primary đối chiếu nguồn trước khi đóng và BNOT_RUN; không nối vòng sửa/rerun.

Pre-freeze review: test phát hiện known slot PROGRAM còn bị compile thành custom
fact. Sửa tại compiler chung: exact ContextSlot names giữ missingSlots, custom
facts như GPA giữ missingFacts; không mapping mơ hồ theo chủ đề. Test RED đã tái
hiện. Native/family sources và24negative probes được rà lại trước inference;
control2010 dùng C thayD+ để tránh phụ thuộc bảng chữ, special-hours chấp nhận
ANSWER nêu đúng giới hạn hoặc ABSTENTION, không tự chốt sai/đúng. Chưa xem output live.

User đã duyệt toàn contract ADR0093, additive missingFacts và conditional A→B
envelope. Tiếp tục liên tục: typed draft/compiler + shared deterministic owners
→ combined review/bounded repair → factory/common baseline/private audit readers
→ REST/SSE/web compatibility → regression/OFF parity → source-reviewed controls
và freeze mới → A24reviews≤48Qwen; chỉ PASS mới B96workflow≤3072Qwen.
Tổng ceiling3120Qwen,0judge,8h/stage,32calls/workflow, không carry/retry whole case.
Default LEGACY; ranking/router/data/model/gold/scorer không đổi. Confirmed candidate
falsePASS hoặc fatal dừng theo contract; FAIL/INCOMPLETE đóng candidate/OFF,
không prompt sweep. B đạt chỉ mở xem xét T132, chưa promote mặc định.
Mục này supersede yêu cầu chờ contract approval bên dưới; các receipt cũ giữ nguyên.

T130C slice1: draft/compiler/public missingFacts tests RED→GREEN (32focusedPASS
kèm combined-review tests). Source materializer được public hóa tại grounded owner;
không copy resolver. Shared arithmetic thêm computation_question chỉ cho intent
theo section: giữ full raw question để kiểm operands, vẫn kiểm mọi phép tính và
numeric conclusions. NEEDS_FACTS/NO_SOURCE không bị buộc tạo phép tính thiếu đầu
vào; LEGACY default None giữ nguyên. Regression cross-status/arith trước nối engine.

T130C slice2 (15/10): 1.249workflow/common regressionPASS; REST/SSE/final mới
2PASS và web parser8PASS sau test RED. ON cùng owner cả hai nhánh, tagged audit
và pending chỉ là hint; LEGACY code path không thay. Inspection xác nhận legacy
thực tế có tối đa2repair, ON contract chỉ1; không sửa legacy để giả parity.
Pytest default .pytest_tmp bị ACL deny; dùng basetemp mới dưới tmp, không xóa
folder đang có. Cần hoàn tất cross-consumer tests/controls/harness trước live.

T130C slice3 (15/10):24controls/12negative drafts×2formats đủ source binding,
max context2.945UTF8bytes (36k ceiling giữ, không claim full-context coverage).
Pre-freeze probe validation phát hiện câu có cụm phủ định “không yêu cầu tính GPA”
vẫn kích hoạt legacy CALCULATION_MISSING. Không sửa guard/gate để làm xanh: control
thuần kiểm phạm vi được viết lại rõ “chỉ hỏi phạm vi sử dụng điểm thưởng” trước
mọi inference; limitation intent parser ghi nhận, chưa sửa ngoài hypothesis.
Shared fixed-context builder/preparer được public hóa,55legacy protocol testsPASS;
fresh budgets A48/B3072 giữ nguyên caps cũ. Runner mock transport kiểm all24/early
falsePASS/no-reset/B-prerequisite,3PASS. Judge grounded-only không đổi: non-answer
vẫn answer=None/NOT_APPLICABLE tùy expected behavior; private status/text lưu đủ.

## 15/10 — T130B/T131C COMPLETE_DESIGN, chờ duyệt concrete contract

User duyệt thực hiện B/C và cho dùng Qwen/judge thật khi cần. Phạm vi hiện tại
là lựa chọn/đặc tả can thiệp; bằng chứng đã lưu đủ để thiết kế, không gọi API mới.
Đã chốt [contract](../docs/specs/t130b-answer-led-common-workflow-v1.md),
[ADR0093 PROPOSED](../docs/decisions/0093-answer-led-common-workflow-proposal.md)
và [rà thiết kế](../docs/operations/t130b-contract-review-20261015.md).
Candidate được chọn để thử: `ANSWER_LED_V1`, gộp answerability vào draft và kiểm quyết
định theo từng ý hỏi, thay post-retrieval release gate/holistic audit cũ trong
profile opt-in. Đây là thay đổi gate cần contract/ADR cụ thể trước triển khai,
không tuyên bố equivalent chỉ vì source/arithmetic validators được giữ.

Review call sites thấy public `CLARIFICATION.missingSlots` bắt buộc ít nhất1
trong6ContextSlot, chưa biểu diễn GPA/số tín chỉ thiếu. Contract phải giải quyết
đúng giới hạn này bằng additive `missingFacts` và validation ít nhất một dạng
thông tin thiếu; không gán GPA vào PROGRAM hoặc báo thiếu corpus thay caller fact.
Ranking giữ cố định; T131C chọn can thiệp answer workflow trước dựa trên20blocked
pre-draft và8false completeness instances, không suy17MRRlosses là causal PPR.
Local probes xác nhận current public slots rỗng/GPA và private NEEDS_FACTS đều
bị reject như schema hiện hành; TS/SSE cũng cần migration. Contract đã ghi gate
cũ→mới, one-review/no quote-copy, mixed outcomes và OFF exact compatibility.

**NEXT:** user duyệt concrete gate/API/envelope rồi T130C. Envelope PROPOSED:
A12bad-draft probes×2formats cho candidate=24reviews/≤48Qwen; PASS mới B24questions
×2formats×2profiles=96workflows/≤3072Qwen (32/slot), tổng≤3120/8hstage/0judge.
Candidate B gate0unsupported/0errors/no regressions/source gain≥4/48frames trên
≥2families. Không schema/gate/code/default/live/reservation change trong B/C-design.

## Thực hiện 15/10 — T130A → T131A/B → T132A được user duyệt

**COMPLETE_OFFLINE_DIAGNOSTIC.** User chốt một đợt chẩn đoán có giới hạn,
một can thiệp tổng quát, kiểm công bằng và đo đóng góp riêng trước giữ/bỏ.
Thực hiện trên artifacts đã lưu; không gọi provider hoặc sửa gold/runtime/gates.
Đã kiểm inventory60workflow/120stages,34groundingresponses và replay judge lineage;
rank attribution45grounded/284localqueryvectors,45/45context/score parity vớiT129.
[Report](../docs/operations/t130-t132a-diagnostic-20261015.md):20workflow không
tới draft (14ERROR/6CLARIFICATION),15abstentions có draft;8false completeness
instances đã đối chiếu, đồng thời có unsupported claims được cho qua. Same-family
textRRF MRR89,44%→Skyline/merge75,00%, coverage vẫn100%; chưa cô lập causal PPR.
Judge inputs khớp120/120, references chứa cả các ý bị bỏ sót; không phải chỉ
thiếu trường requiredClaims riêng. Không sửa corpus/gold/runtime/scorer/gates.
Verification:7focused/2.946rootPASS (1existingwarning), RuffPASS/mypy260PASS;
model API calls0; outputs ởtmp/t130/offline-final-20261015 vàtmp/t131/rank-stages-20261015.

**Đầu ra tiếp nối, hiện đã xong thiết kế T130B/T131C:** answer-led common workflow
và gate cũ→mới; ranking giữ để đo tách biệt. Contract/consumer map/defaultOFF/
controls đã viết, chờ approval trước T130C code/live. T132B qualification
và T132C N/H/T/A cònOPEN; không dùng read-only diagnostic làm superiority claim.

**Bộ dữ liệu được user chốt:** config `configs/retrieval/bookrag-v1.yaml` trỏ
`data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`; graph ở
`source/graph.json`, native Trees ở `source/trees/`, citation Tree ở
`citation-tree.json` (cùng bytes `data/processed/clean-tree-v1-1.json`).
Embedding `AITeamVN/Vietnamese_Embedding`, revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, 1024 chiều/L2/no-prefix/2048tokens.
Manifest SHA256 `4373e982c300143847841d761094d8c2feb6a0cd53d38e40545c1c328ef124e5`.
Release cũ chỉ là đối chứng/lịch sử, không tự chọn lại vì tên hoặc điểm số.

## Điều phối hiện hành 15/10 — sau rà mục tiêu và backlog T129

**PLAN_REVISED, chưa triển khai candidate mới.** User yêu cầu rà/cập nhật hướng
đi để Adaptive tốt hơn baseline về retrieval và/hoặc đáp án cuối. Mục tiêu vẫn
theo dõi cả hai chiều; chỉ tăng một chiều phải báo đúng phạm vi và kiểm chiều kia.
Giữ kiến trúc Hybrid + Hierarchy + router và T128 active. Tree/citation đã rà
nhưng không có bản text Tree mới; T128 sửa graph và 28 label vectors, T129 đã
kiểm embedding. Không tự mở thêm đợt rebuild dữ liệu.

Thứ tự điều phối mới: **T130A → T131A/B → T132A → chọn một candidate
(T130B/T131C) → contract/implementation/controls → T132B/C → final T122–T126**.
T132A kiểm phép chấm ngay từ đầu; qualification B có thể chuẩn bị độc lập với
implementation. T130B answer-led contract chỉ là giả thuyết, chưa chọn trước.
T131 phải kiểm cả chênh lệch native Hybrid–Hybrid nội bộ và các stage Hierarchy.

[Task plan hiện hành](graph-impact-next-step-plan.md) quy định acceptance,
verification, timebox đề xuất 6–10 ngày làm việc/một vòng và điểm dừng. Phân tích
đầu tối đa 2 ngày, không kéo dài bằng task con. Mọi implementation/live/gate mới
vẫn cần concrete contract và envelope phù hợp. Trạng thái chưa triển khai ở đoạn
replan này là chưa triển khai candidate; diagnostic đã hoàn tất ở mục execution.

Sửa common answer pipeline áp dụng cả baseline. T132C dùng N/H/T/A để phân rã
đóng góp; final vẫn so B1 Dense/B2 Hybrid/B3 Graph/Ours. T109/T116 quality còn mở,
T118–T120 deferred, T113E/T121B failed/OFF; T125B/T126A có thể chuẩn bị từ hồ sơ
hiện có. Mục điều phối này và task plan supersede các câu “hiện hành/bước tiếp”
ở checkpoint cũ bên dưới; giữ lịch sử và không cấp lại quyền live đã tiêu thụ.

## 15/10 — T129 hoàn tất: chưa có quality gain được chứng minh

**COMPLETE_DIAGNOSTIC.** Pilot được duyệt 12 câu × 5 cấu hình đã chạy đủ
60 workflow (412/1.920 Qwen calls) và chấm đủ 120 đầu ra PRE/POST (27/240
DeepSeek calls), temperature 0/thinking OFF. Không fatal stop, lỗi vận chuyển
hoặc drift; 14 response ERROR vẫn nằm trong mẫu số. Reservations đã dùng,
không resume/rerun/rejudge chọn lọc hoặc chuyển budget dư.

Default vẫn là T128 full-reviewed. Tree/citation không đổi; tính lại 28 label
inputs bằng pinned AITeamVN khớp vectors (min cosine 0,99998143), exact diff
đúng 28 hàng, family và các hàng khác nguyên: **không cần full re-embedding**.
Corpus/gold/scorer và các bundle cũ được giữ. Offline replay 45 câu với saved
plans: Recall@5 87,78% → 86,67%; MRR 77,04% và context recall 100% không đổi.

Pilot sau gates: native Hybrid Recall@5 62,50%, Strict POST 5/12;
Hierarchy cũ/mới 45,83%, 4/12; Adaptive cũ/mới 45,83%, 5/12.
Raw context recall 100% ở cả năm cấu hình; raw Recall@5 của N là 95,83%,
A/T là 70,83%. Delta cũ–mới bằng 0; A mới−N Strict delta 0,
adjusted CI [−33,33;33,33] điểm phần trăm. Không kết luận superiority/equivalence.
A mới trả thêm câu 146 nhưng sai giới hạn chương trình thứ nhất→thứ hai;
judge bắt lỗi, nên số ANSWER tăng 5→6 không làm Strict tăng.

Primary đọc 25 POST answers/10 unique texts và các PRE đối chứng. Đối chiếu
114/094 xác nhận 8 trường hợp draft đúng ý chính bị completeness chặn; không
gọi cả 9 judge-PRE-pass→POST-fail là mất câu đúng vì 012/N_PRE tự nó thiếu
ngoại lệ bắt buộc/citation. Judge còn bỏ sót required omissions ở 067/158/012.
Không sửa gold/raw scores hoặc tạo bảng điểm thủ công mới để tuyên bố thắng.
T109/T116 quality, final evaluation và mục tiêu vượt baseline vẫn OPEN.

Verification: 39 focused/2.939 root tests PASS (1 warning sẵn có), Ruff PASS,
mypy 258 files PASS; 421 input hashes, snapshot 308 source files, wire lineage
và saved-judge replay PASS. [Báo cáo](../docs/operations/t129-graph-impact-20261015.md),
[pre-judge audit](../docs/operations/t129-prejudge-source-audit-20261015.md);
freeze/raw/seals dưới tmp/t129. Giữ T128 vì sửa lỗi nghĩa có chứng cứ;
không quay lại cạnh sai, thêm GraphDB/reranker hoặc rebuild theo điểm.

## Sau T129 — T130–T132: thiết kế/chẩn đoán theo thứ tự đã rà lại

[Task plan](graph-impact-next-step-plan.md) là hướng tiếp theo. Không mở lại
T109 frozen requirements, T116 witnesses, T113E hoặc T121B đã FAIL/OFF bằng tên mới.

1. T130A: inventory đủ60workflow/120stages, source-bound taxonomy và failed
   mechanisms. T130B chỉ chốt một contract sau T131A/B và T132A; phương án
   answer-led phải có bằng chứng khác các profiles đã thất bại, gate/consumer
   map, rollback/OFF và ADR/spec trước implementation. T130C controls dùng chung.
2. T131A/B: native/internal Hybrid unit map và same-input rank-stage diagnosis
   dense/BM25/RRF/PPR/Skyline/packing; không dùng gold điều khiển ranking hoặc
   thay scorer. T131C chọn một candidate cạnh tranh với T130B, không sửa hai
   thành phần cùng lúc. Báo UNKNOWN khi saved traces không đủ chứng minh cause.
3. T132A kiểm actual judge inputs/requiredClaims/cache/aggregation ngay ở đầu;
   B qualification trước diễn giải final; C paired N/H/T/A sau candidate controls
   với freeze/cap mới. Nếu H/T không bổ sung nhau sau shared pipeline ổn định,
   dừng tune router và trình quyết định pivot/giới hạn. Final B1/B2/B3/Ours giữ.

Quyền pilot T129 đã sử dụng xong, không là quyền mở batch tiếp hoặc dùng
213 judge attempts còn dư. Next profile/controls/caps/gates cần contract riêng.

## 15/10 — T128: full source review và release mới

**COMPLETE / FULL_REVIEWED_RELEASE_ACTIVE_VERIFIED.**
User giao primary trực tiếp rà toàn bộ 2.560 cạnh chưa rà riêng, toàn node và
thành phần liên quan, cho phép sửa và lưu graph mới; không delegate review/modelAPI.

A→B đã đọc đủ 1.513 full source packets, 315 scope quotes, rà toàn bộ 3.667 node,
2.726 semantic edges; 3.664 ownership bindings kiểm riêng identity/mapping,
không coi là luật. C compile/apply ledger 10.057 hash-bound decisions, source
record hashes/pages, allowlisted patches và full coverage/stale/endpoint guards.
Sửa 38 node (28 nhãn, 11 scope với 1 overlap), retire 6, reject thêm 179 edges,
retype 3; tổng rejected186 gồm7T127. Không dùng sampling/containment thay rà nghĩa.

D publish và activate `bookrag-aiteamvn-2048-v1-full-reviewed-20261015`:
3.661 active nodes/2.540 semantic edges. Re-embed đúng28label rows bằng local
pinned AITeamVN; giữ726family vectors/các hàng khác, Tree/citation/mapping/
crosswalk. Original và parent T127 nguyên byte, không canonical/gold/scorer/model/
architecture/prompt changes. Nguồn literal bất thường giữ nguyên, không suy sửa luật.

Verification: 43 focused PASS, root trướcactivation2930PASS/1existingwarning,
Ruff ba packages PASS, mypy253filesPASS. Root lần đầu2927PASS/3fixture setupERROR
đã sửa ownership fixture bằng pure factory và rerun, không bỏ assertion/test.
Default loader sau activation1513tree/1475provisions/3661nodes/2540edges PASS;
consumer1513sources/726familygroups/3658entityvectors/164Hybridarticles PASS;
ledger replay exact và protected/original/parent hash recheck PASS.
Root sauactivation **2930 PASS/1 existing warning (132,89s)**; E đóng bằng
report/verification seal và current docs, không còn blocker của T128.

[Report](../docs/operations/t128-full-graph-review-20261015.md)/ADR0092, notes trong
`configs/data/bookrag-full-review-20261015-notes.json`, receipts/packets tại
`data/reports/t128-full-graph-review-20261015/`. Current status/spec/data/package/
layout docs đã đồng bộ; T127 pointer/coverage là lịch sử superseded.
Review do AI không là human legal certification/verbatim toàn PDF hoặc quality
gain đã đo. T109/T116 quality/finalevaluation còn OPEN, T121Bfailed/OFF giữ.
Không tự mở model batch; bước nghiên cứu sau phải freeze graph mới cho các
consumers liên quan và đo retrieval/judge công bằng, không dùng scores cũ làm mới.

## Lịch sử 15/10 — T127 scoped review; pointer/coverage được T128 supersede

**DISPOSITION: SCOPED_REVIEW_COMPLETE / GRAPH_CORRECTIONS_ACTIVE_VERIFIED.**
[Report](../docs/operations/t127-tree-graph-audit-20261015.md)/ADR0091:11cạnh sửa
(7reject/4retarget) trong release `bookrag-aiteamvn-2048-v1-reviewed-20261015`,
runtime config đã trỏ bản mới; oldbundle nguyên byte.49PDFpages/166semanticedges
đã rà (112allrisk+54samples);2560edges chưa semantic review riêng,3literal
editorial variants được ghi rõ, không gọi100%source certification.
2919rootPASS/32focusedPASS/RuffPASS/mypy235PASS/activeverifyPASS;1513source
lookups/164Hybridarticles/726familyvectors/3664entityvectors compatible,0APIcalls.
Không cần re-embed khi tree/entitytext/vectors nguyên byte. Fix publisher atomicity
đã RED2faulttests→GREEN, không residual staging. Report/receipt/ledger giữ provenance.
Không superiority hoặc causal-score claim; T109/T116/finalevaluation cònOPEN.

Reproducibility15/10: data/reports và data/indexes bịGit-ignore; giữ authored
review ledger có cùnghash tại `configs/data/bookrag-source-review-20261015.json`
để có thể version nguồn quyết định, receipt copy trong datareports/bundle giữ
nguyên. Không force-add generateddata hoặc stage/commit. Kèm hashseal và ghi
release artifacts phải sao lưu cùng workspace khi chuyển máy.
Đề xuất answerability vẫn chỉ thảo luận; chưa tự mở code hoặc batch model mới.
Các đoạn AUDITING/VERIFYING dưới đây là checkpoint lịch sử của cùng đợt.

Finding đầu15/10: đã tái hiện graph có REFERS_TO từ Điều10(1)/2022 trích
Luật sửa đổi khoản22/Điều1 nhưng target là Điều1 của chính quy chế; EXCEPTION_TO
hạ hạng2010 target mức Khá/Trung bình, hạ hạng2014/2022 target quy định văn bằng
hai. Chưa sửa serving: rà canonical trước quyết định reject/retarget. Đây là
lỗi dữ liệu có chứng cứ text, không suy ra nguyên nhân duy nhất của scores.

Checkpoint15/10: inventory source bundle `bookrag-aiteamvn-2048-v1`; all1513
native/citation records,3667nodes,6390edges,3979mappingpairs có0 integrity findings
ở audit bổ sung. Đã rà text112high-riskedges (98references/12exceptions/2supersedes)
và54sampleedges phân tầng;46PDFpages visual. Chốt11decisions (7reject/4retarget)
trong `data/reports/t127-tree-graph-audit-20261015/review-decisions.json`.
Tree alignment4190fragments→21MDdifferences;3469→21PDFtext candidates; các mẫu
gồm bảng/formula và chuẩn hóa biên tập, không tự sửa raw luật theo text extractor.
Ba chỗ 'Hạ bậc' so bản gốc 'Hạ tầng' cần ghi literal-citation caution, không gọi
toàn text/tree đã chứng nhận nguyên vănPDF. Mở corrective graph release riêng;
tree/citation/vector/entity text không đổi, phải chứng minh byte compatibility.
Consumers runtime/config hiện hành sẽ chuyển sau tests/audit; historical bundles/
freeze giữ; helper thí nghiệm pin cứng bundle cũ phải chỉ rõ lịch sử hoặc sửa
freeze discovery chung có test trước khi chạy dữ liệu mới. Chưa batch model.

Review implementation15/10 phát hiện publisher ghi thẳng destination có thể để
release dở nếu copy/final validation lỗi. D chưa được publish: thêm fault-injection
tests và chuyển staging sibling → verify → atomic rename, dọn đúng stage do task
tạo. Đây là dependency an toàn của data correction, không mở hypothesis mới.

**Approval/checkpoint ban đầu:** User giao rà và xác nhận dữ liệu hiện dùng, sửa lỗi có
bằng chứng. Ưu tiên T127 trước đề xuất cải tổ answerability đang bàn luận; không
mở lại T121B hoặc tự mở batch model. Mục tiêu là truy nguyên lỗi dữ liệu so với
PDF canonical, không dùng sửa dữ liệu để tối ưu riêng gold hoặc hứa tăng điểm.

Chuỗi thực hiện: A inventory/freeze consumer và hashes → B kiểm toàn bộ cấu trúc,
text/order/page/crosswalk/mapping và graph evidence → C rà nghĩa toàn bộ nhóm
quan hệ rủi ro, các bất thường và mẫu phân tầng đối chứng với PDF → D sửa có
provenance/test, kiểm consumers/index → E báo cáo phạm vi/giới hạn và disposition.
Không gọi kiểm một mẫu là duyệt pháp lý toàn bộ graph. Không suy diễn từ hash,
quote containment hoặc activation thành semantic approval. Giữ gold300, nguồn
main_data và bundles/freeze cũ; bản sửa serving phải có release mới, gate tương
thích/embedding và rollback. Phần chưa đủ chứng cứ giữ unresolved, không tự sửa luật.

Verification: offline bundle/source hashes, toàn-node/cạnh invariants, đối chiếu
canonical pages (render khi nguồn scan/bảng), regression cho lỗi tìm được, lint/
types các module đổi; report `docs/operations/t127-tree-graph-audit-20261015.md`
và machine receipts trong `data/reports/t127-tree-graph-audit-20261015/`.
Không thay scorer, architecture, model/provider hoặc promote từ unit PASS.
Tiếp tục nội bộ A→E khi đủ dependency, cập nhật cả plan/todo khi phát hiện lỗi.

## 15/10 — T121B CLOSED_FAILED_EXPERIMENT, vòng giữ/bỏ đã hoàn tất

B2technicalVERIFIED_OFFLINE2887tests/lint/types232/snapshot579, controls48/48
settled197Qwen/0judge. [Báo cáo](../docs/operations/t121b-source-reference-20261015.md).
QualityFAIL:sourceCorrect11/24mỗi profile,gain0,4REFERENCEerrors; ERROR8→4 chỉ
chuyển thành hỏi làm rõ sai ý.0pairedregressions/0criticalFalsePass không bù
zero-error/gain gates. Không thay thresholds/labels đểPASS. PrototypeDEFAULT_OFF,
không thêm hypothesis hoặc vá từng câu. Matrix400/judge720NOT_RUN_BY_GATE,
không đánh dấu những phép đo này đã chạy hoặc dùng budget dư. Reservation consumed,
noresume. User goal Adaptive vượtbaseline **chưa đạt**, không kết luận Adaptive
không khả thi từ thử nghiệm source-wire hẹp này. T109/T116quality/finaltasksOPEN;
critical path tiếp cần quyết định nghiên cứu mới, không tự mở batch khác.
Các checkpoint RUNNING/NOT_RUN phía dưới là lịch sử được disposition này supersede.

## 15/10 — T121B tiếp nối sau gián đoạn, xác minh lại file thực tế

**B3 live controls STARTED15/10:** freeze `tmp/t121b/protocol-20261015/freeze.json`,
prelive-seal pin snapshot/receipt; reservation14/10 now consumed, output
`tmp/t121b/live-20261015`. Không sửa frozen runtime/spec/recipe. Slot3REFERENCE
exemption-score-illegible bị DOMAIN_CALLER_FACT rồi MODEL_CONSTRAINT → ERROR;
gate0REFERENCEerrors đã không thểPASS. Giữ batch/outcomes theo protocol, không
vá/rerun hoặc mở400/judge. Critical falsePASS nếu được sourceaudit xác nhận
thì tạo source-stop; không tự diễn giải outputerror thành falsePASS.

**Prelive đã VERIFIED_OFFLINE:** root2887PASS/1warning; RuffPASS/mypy232PASS,
snapshot579files/entryhashes/isolatedimportsPASS tại
`tmp/t121b/verification-20261015/receipt.json`. Runtime/defaultsOFF, không public
API change. B2done technical, không legal-qualityPASS. B3controls sắp freeze48
và dùng reservation đã duyệt14/10 (không tồn tại trước run), cap1536/32/8h;
chỉ controlsPASS mới implement/verify/freeze matrix400 rồi judge720. NếuFAIL,
conditional branches không cần chạy/không gọi đã hoàn tất phép đo400.

Exact OFF replay đã tái dựng đủ presentation metadata/order và provider truncation
error:142/142messages/schemas,32resolved/52errors khớp. Old-valid minimum52anchors
không mất; count thô62individualanchors qua sourceguards gồm cả outputs không
đạt model/domain nên không là52whole decisions. Catalog46825entries/84contexts,
largestproxy503739bytes/170624localtokens; tokenizer-only pinnedrevision tải về tmp,
không tải weights/đổi runtime. Empirio officialpage15/10 ghi256K,32Koutput; proxy
không là APIusage hoặc universal fit proof.35protectedhashesPASS. Root cuối sau
auditadapter đang chạy; không sourcechanges/live trước khi hoàn tất gate.

Verification: root2883PASS/1deprecationwarning, RuffPASS, mypy232filesPASS,
BookRAG1513/1475/3667/2726PASS; in-memory catalog identity mutation caught2tests.
Source audit7PDFpages đã xem. B3 reporting reuse existing blinded packet/seal
owner với explicit experimental_profile, giữ olddefaults; thêm REDtest trước
đổi. Initial replaydiagnostic dùng raw page-range thay presentation làm sai
2outcomes/3messages; rerun đúng CanonicalHeadingPresentation, không sửa runtime
theo lỗi tái dựng diagnostic. Live/reservation0 tại checkpoint này.

Approval14/10 còn hiệu lực; không reservation/live mới. Test resume RED: module
source_reference_experiment chưa có trên đĩa dù checkpoint cuối trước mô tả đã
viết; preflight diagnostic provider cũng chưa có. Khôi phục đúng slice đã duyệt,
giữ tests RED, không thêm hypothesis. OpenBLAS/OMP dùng1thread tránh import thiếu
RAM; pytest basetemp riêng, không xóa dữ liệu. Sau GREEN54harness và regression
toàn repo/lint/types/source parity mới freeze controls48. ControlsFAIL đóng vòng,
không mở400/judge. B2catalog/resolve/wiring có code, chưa coi fullverificationPASS.

## 14/10 — T121B APPROVED, thực hiện B2→B3 trong một vòng có điều kiện

User duyệt contract/envelope của ADR0090. Giữ defaultsOFF/no promotion, một
hypothesis; tự nối controls→matrix400→judge720 khi dependencies/gates đạt.
Controls≤1536Qwen;matrix≤12.800Qwen;judge≤1440attempts;32/workflow/8h/batch,
no capcarry/rerun. Chưa live/counter/reservation. Kết quả âm đóng vòng, không
tự chuyển sang kỹ thuật khác hoặc sửa controls/gates để tìm thắng.

Lát triển khai B2 (checkpoint nội bộ, không điểm xin tiếp tục):
B2a models/catalog đã GREEN122 tests (14/10); Ruff import formatting đã sửa.
Type command phải dùng `--python-version 3.12` như spec/repo đã định (default3.11
không parse được NumPy stub hiện có); không thay dependency/giảm type gate.
Focused mypy phát hiện thiếu annotation entries, bổ sung kiểu list explicit.
B2b đang viết RED integration trước khi nối resolve; live/reservations vẫn0.
B2b RED→GREEN23 integration/audit cases: full callback giữ caller/known-slot/
release checks,2attempts, long compiled receipt có reader riêng và kiểm lineage;
OFF prompt/schema và initial evaluate parity đã kiểm bằng synthetic providers.
B2c chưa wiring; không dùng kết quả helper/integration thay kiểm cả workflow.
B2c integration phát hiện boundary thật: WorkflowRun typed tuple[ClarificationReview]
làm Pydantic dump/load mất subtype/profile/receipt/release dù direct model roundtrip
PASS. Giữ4testRED, sửa private discriminated union tại owner diagnostics/WorkflowRun;
LEGACY serialization không đổi, public REST/SSE không đụng. Pytest concurrent cùng
default .pytest_tmp gây WinError5; mỗi verification dùng basetemp mới dưới tmp,
không xóa cache/userdata hoặc bỏ tests. Dependency phải GREEN trước freeze/live.
B2c28wiring cases đãGREEN14/10 sau private discriminated union; reader phải
validate_lineage trước so witness (private proofs không serialize như authority).
B3 reuse fixed-context builder/journal/review/budget owner có explicit profile,
không fork pipeline/hạ gates; default T113E giữ nguyên và reservation mới riêng.
Recipe8inherited+4counterfactual theo6families, labels source-audit freeze trước live.
Model RED đã tái hiện missing module; source-owned long-quote models đang GREEN.
Catalogindependent59REDimport; sau implementation79PASS/5fail: wire shape cần
cùng cross-field validators với compiled/legacy. Extract predicate ở owner
clarification_grounding và reuse ở wire, không copy policy hoặc nới assertions;
schema LEGACY byte-equivalence kiểm trước freeze. Đây vẫn B2a, chưa live.
Fixture overflow cần explicit short pytest IDs trên Windows để không tạo tên
temporary path dài36KB; giữ nguyên payload/assertions/byte-bound, không nới test.
1. Catalog+materialized/wire models, fragment/reorder/UTF8/immutable witnesses
   RED→GREEN; source helpers giữ OWN default byte-equivalent. Files≤5/lát.
2. Public clarification resolve/compiler retry và private diagnostics roundtrip;
   exact accepted object, full callback, unknown/caller/known-slot negatives.
3. Flag/runtime/common-baseline propagation, defaults/incompatibility tests;
   generator/verifier/repair/REST/SSE contracts nguyên. B2 slices≤5files/lát.
4. B3 controls/source labels/new freeze/reservations/budget harness, code review/
   mutation/root/lint/types/hash/isolated source snapshot. Không network trước đó.
5. Chỉ sau verification: livecontrols48/audit/keep-drop; PASS mới matrix400 và
   savedjudge720, pairedreport/source audit/disposition. T109/T116quality giữOPEN.

Các phát hiện trước live ghi ngay cả plan/todo; protected/source freeze lịch sử
giữ nguyên, không xem old current-source validator fail sau codechange là mất
artifact gốc. Review/replay dùng saved seals/archive, freeze mới pin runtime mới.

## Lịch sử trước approval — T121B1 contract review pending (đã superseded)

User duyệt vòng một can thiệp → kiểm chung → đo → giữ/bỏ, đồng thời yêu cầu tác
giả tự phản biện thay vì gọi model ngoài. Đã làm hai vòng rà độc lập và tự kiểm;
[contract T121B](../docs/specs/t121b-source-reference-profile-v1.md),
[ADR0090 PROPOSED](../docs/decisions/0090-source-reference-clarification-experiment.md).
Đây là **catalog + reference representation**, không chỉ thay tên field hoặc
claim sửa được reasoning. Không luật theo chủ đề, không nhánh retrieval mới.

Full public resolve replay84slots/142calls exact messages,32resolved/52error
khớp cũ;68focusedPASS,9settledseals/10protectedhashes/317T113EinputsPASS.
Catalog sơ bộ chỉ chứa31/52valid anchors nên bị loại trước code. Guard-frame
full-span feasibility chứa52/52nhưng greedy matching vẫn có phản ví dụ; corpus
fragments/permutation coverage, private audit roundtrip và compiler retry/return
identity là acceptance bắt buộc trước live, không được coi đã PASS từ52anchors.
[Receipt](../docs/operations/adaptive-objective-alignment-20261014.md#6-t121b1--kiểm-nguyên-nhân-và-phản-biện-sau-khi-user-duyệt-tiếp-vòng).

**Cần duyệt contract cụ thể một lần trước B2:** wire không nhận quote/node/page,
server reference store immutable theo request; riêng server-owned materialized
quote được giữ toàn span với cap36.000UTF8bytes thay giới hạn output-copy2.000
ký tự. LEGACY cap/schema/prompts giữ nguyên, không model_construct/bỏ validators.
Private diagnostic version phải roundtrip được dữ liệu dài. Các semantic/source/
caller-fact/gate giữ; không tự hiểu approval quy trình là approval size contract.

**Envelope mới đề xuất, chưa cấp:** controls12×2formats×2profiles=48slots≤1536Qwen;
chỉ khi PASS mới development50×4methods×2profiles=400slots≤12.800Qwen; judge
saved720PRE/POSTinputs≤1440DeepSeekattempts.32calls/workflow,8h/batch,2schema
attempts; cùng model/settings/scorer/gold, no reruns/capcarry. Candidate OFF,
không tự promote web. B1 chỉ SPEC_REVIEW_PENDING; sau approval mới lập các lát
triển khai B2 và thực hiện liên tục qua B3 trong quyền này, không hỏi từng helper.
Fail thì giữ/bỏ theo contract, không tự nối thêm experiment.

## Checkpoint B1 trước review — lịch sử, được mục trên supersede

User duyệt tiếp tục vòng một can thiệp → kiểm chung → đo → giữ/bỏ. Không mở lại
D/A hoặc T113E. Rà sâu142clarification-grounding calls của T121A, tái dựng
đúng142/142wire contexts từ raw + presentation: first replay failure có24quote
không hiện,38quote không thuộc canonical node,3node sai,13schema,15callerfact,
1JSON/truncation;48qua model/source nhưng chưa replay đầy đủ callback. Trong52
errorrows,39có ít nhất một source-binding rejection; không suy cứu được39workflow.

**Hypothesis đang thẩm định, chưa runtime/live approval:** thay output node+quote
do Qwen chép bằng reference đến literal span đã bind sẵn; server materialize rồi
chạy nguyên source/domain guards. Chỉ post-retrieval clarification wire, không
thay verdict/release semantics, generator/verifier hoặc retriever. Đây là một
common contract intervention, không ruleengine hoặc khả năng suy luận mới; raw
retrieval không tự tăng. Kiểm độc lập feasibility/risks trước chọn B1 và xin duyệt
contract cụ thể/new live envelope một lần; không tự dùng quyền cũ.

## Hiện hành 14/10 — trở lại mục tiêu đầu-cuối, T113F hoãn

Theo yêu cầu mới nhất của user, không tiếp tục thêm cơ chế chỉ để sửa vài lỗi
cụ thể. [Rà mục tiêu/bằng chứng](../docs/operations/adaptive-objective-alignment-20261014.md)
đã replay 200 records/360 judge stages T121A và hai seals, giữ mọi điểm cũ.
Adaptive raw context đủ nhóm evidence45/45 nhưng18câu không có PRE; StrictPOST
N/H/T/A=20/21/14/19 trên45. H/T có lợi ích retrieval bổ sung, chưa có T-only
StrictPOST. Đây không là căn cứ bỏ safety gates hoặc kết luận mọi gate chặn sai.

**Quyết định điều phối:** T113F chuyển DEFERRED_NOT_SELECTED_FOR_PRIMARY_OBJECTIVE,
không tiếp tục rule artifacts/runtime/harness/live cho hai chủ đề hẹp. Giữ thiết
kế để tham khảo, không đánh dấu implementation/quality xong. Không lặp T100/T101/
T113E bằng tên mới; không rà lại gold300 hoặc mở consolidation mới vô thời hạn.

**Chuỗi hiện hành T121B:** B0 evidence/objective audit[x] → B1 chọn tối đa một
can thiệp tổng quát và đối chứng → B2 prototype chung sau duyệt contract → B3
paired end-to-end measurement/giữ-bỏ → C3/khóa một cấu hình → T122–T124.
B1 ưu tiên điểm nghẽn evidence→answer trên Qwen4B, nhưng phải chỉ rõ lợi ích
common so với lợi ích riêng Adaptive; một shared fix không chứng minh superiority.
Không chọn router-only khi chưa giải thích được vì sao lợi thế retrieval biến
mất ở downstream. Nếu không có hypothesis đủ căn cứ thì báo giới hạn/pivot,
không tự thêm thiết kế để lấp chỗ trống. Hướng triển khai cụ thể chưa được duyệt.

Timebox đề xuất: B1 một ngày làm việc; B2 tối đa hai ngày sau approval, rồi đo/
đóng vòng, không mở chuỗi fix theo từng câu. Mọi thay đổi cần thiết phải gắn vào
acceptance chung và kiểm cả hai nhánh/common baseline. Một phép đo mới cần
protocol/caps/freeze được duyệt riêng; không chuyển quyền/counter từ batch cũ.
Mục tiêu vẫn **retrieval + judge**, không thay bằng tốc độ/test PASS; judge vẫn
provisional/T116OPEN, không hứa hoặc ép kết quả thắng. Không runtime/live mới
trong lần rà này. T118–T120 vẫn conditional/deferred đến khi B1 có quyết định.

## Đề xuất T113F trước rà mục tiêu — lịch sử, không phải bước tiếp theo

User “ok triển khai theo bạn đề xuất đi” duyệt hướng đổi cơ chế generator/verifier
sau T113E. Đã rà code và R1/G3B/T113E; fresh-context review loại phương án quote
nguyên văn + APPLICATION tự do vì vẫn phát hành được nguyên lỗi cũ. Hướng cụ thể
đề xuất là [typed predicate execution](../docs/specs/t113f-typed-rule-execution-v1.md),
[ADR0089 PROPOSED](../docs/decisions/0089-typed-rule-execution-profile.md).

Ranh giới: source-reviewed rule data, evaluator thuần và server renderer cho
predicate hẹp; Qwen chỉ bind ý hỏi/dữ kiện. Không claim hiểu full eligibility;
ngoài supported scope là legacy/unprotected, không trộn kết quả hai đường.
Formalization pháp lý trong data được công khai là corpus-specific adaptation,
không giấu hardcoded gold answers. Giữ Hybrid+Hierarchy+router/common parity.

Đây mới là **đặc tả, chưa implementation plan/code/live**. Spec-driven review
gate yêu cầu user duyệt private schema/rule artifact/repair semantics trước khi
triển khai; envelope mới đề xuất32slots≤1024Qwen/32workflow/8h/0judge chưa được
cấp. User đã chọn tiếp tục với independent review hiện có, không cross-modelCLI.
T113E vẫn CLOSED_FAILED/OFF, không resume21slots/carrycap. Bước kế: user review
contract; sau approval mới lập technical slices và thực hiện liên tục trong mốc.

## Disposition trước đó — T113E, không bị mở lại

## Hiện hành 14/10 — T113E CLOSED_FAILED_EXPERIMENT, mặc định OFF

Đã hoàn tất triển khai, kiểm kỹ thuật, một batch được duyệt và hồ sơ quyết định:
[báo cáo T113E](../docs/operations/t113e-question-bound-20261014.md).
Verification khi đóng hồ sơ: **2713 tests PASS**,1existingStarlettewarning;
RuffpackagesPASS/mypy245PASS, replays/seals/protectedhashesPASS; independent
closure review không còn critical finding. Không có livecalls mới khi nối phiên.
Batch **dừng vì critical false PASS**, không hoàn tất đủ 48 lượt:27 đã thực hiện,
21 NOT_RUN,136Qwen/0judge; freeze/seal/journal nguyên vẹn, không retry/resume/reset.
Độc lập xác nhận E tự đổi điều kiện đã học≥1học kỳ thành cam kết học kỳ tương lai.
Giữ question_bound_answerability=False; không promote, không chạy tiếp21slots.

13frames có đủ hai profiles: source-correct LEGACY7/E8 sau adjudication nhất quán,
chỉ là mô tả development bị dừng sớm, **không đủ acceptance hoặc superiority**.
Không dùng rawgain từ reportv1 trên slots thiếu để kết luận; actualERROR Legacy3/E0,
NOT_RUN Legacy11/E10 tách riêng. Inputtokens paired98.787→263.112, không chứng minh
lợi ích tương xứng. Labels là USER_DELEGATED_AI, không legal/human certification.

**Bước tiếp theo cần quyết định mới:** không sweep prompt, mở batch, đổi model,
schema hoặc gate trong envelope đã dùng. Giữ Hybrid+Hierarchy+router, T109/T116
quality và T121B–T124final còn mở. Trình kết quả âm và chọn cơ chế/giới hạn đề tài
trước implementation/live mới; chưa tự tạo T113F hoặc áp hướng chưa được duyệt.

## Nhật ký T113E trước khi đóng — lịch sử, superseded bởi disposition phía trên

User “ok thực hiện đi” đã duyệt tiếp tục hướng T113E sau T121A4. Đã rà code và
lưu [contract v1](../docs/specs/t113e-question-bound-answerability-v1.md),
[ADR0088 ACCEPTED](../docs/decisions/0088-question-bound-answerability-profile.md).
User tiếp tục trả lời “tôi duyệt nhé”: contract/ADR0088 và envelope48slots≤1536Qwen/
0judgeđược duyệt. [Plan slices](t113e-implementation-plan.md):E1catalog→E2policy/
consumers→E3sharedwiring→E4controls/harness→E5verify/freeze/live/report.
E1catalog19PASS; E2/E3 triển khai đang regression, chưa nghiệm thu;
Rà consumer phát hiện SourceResolver aggregate_articles ghi đè excerpt article:
catalog cần resolve_own riêng từ metadata trước aggregate để không gán body con
cho heading cha. Giữ resolve/validators lịch sử nguyên; thêm regression độc lập
trước E4/freeze. Lượt regression đầu lỗi basetemp parent chưa tồn tại (đã tạo),
lượt kế1065PASS; mypy chỉ báo kwargs chưa typed (đang sửa), chưa inference.
E3 typing đã PASS242sourcefiles; independent prompt23PASS và intrinsic-source
regression5PASS (aggregate-as-own mutation bị4tests bắt). E4controls khóa dự kiến
tại docs/evaluation/t113e-controls-v1.json:12câu/6cặp, source-reviewed AI, không
held-out. Native store dùng metadata.source (không có top-level source); lỗi
prepare offline KeyError được sửa ở builder, không sửa data; chưa live/freeze cuối.
E4 context draft12controls/48slots/16source mappings, mỗi frame585–1960UTF8bytes;
không truncate/retrieval. Reviewer phát hiện manifest controls trước reservation
có thể bị thay dù inputHashes đúng: validate đã reconstruct từ recipe/native/tree
để chặn drift. New cap/journal/review tests đang RED→GREEN; thêm check generation
role DEEP và deadline trước slot, không nới bounds. E3focused62PASS; chưa live.
E4 review đóng thêm rerun-by-copy (reservation cố định một experiment), source-file
set drift giữa slot, timeout240 và deadline race tại begin/setup (controlled stop,
restNOT_RUN). Independent harness44PASS; protocol15PASS với mutation5FAIL khi
bỏ reconstruction. Reporting tạo packet blind profile và seal cả mapping trước
AI audit; không gọi judge. Chạy root verification trước final source archive/freeze.
Root2703PASS/1existingStarlettewarning; RuffPASS/mypy245PASS;10protectedhashes
không đổi, bookrag-verify1513nodes/1475provisions/3667graph/2726semanticedges.
Đang hoàn tất report-packet và deadline-race regression bổ sung trước archive/
freeze cuối. Không inference trước khóa tất cả authoredinputs và independentreview.
Archive attempt đầu fail do thiếu assembly IO.Compression trên Windows PowerShell;
ZIP0byte và receipt đã đánh FAILED/không dùng. Không sửa hoặc xóa history; tạo
archive v2 với fail-fast và kiểm lại từng entry trước freeze. Không có inference.
E5 offline đã đạt: root cuối2712PASS/1existingwarning (deadline-race test bổ sung
được chạy trong focused54PASS; bộT113E131tests), RuffPASS/mypy245PASS. Archivev2
848files, entryhashes/importreplayPASS, SHA90d937760790153af5f3cdaaae61d3fce7813bb60b800df019e17421f8c7a220.
Independentreview không còn required finding. Chuyển finalfreeze→single live48
theo envelope đã duyệt; defaultOFF, zerojudge, không đổi source saufreeze.
Finalfreeze48slots/317hashes:98c39f0fdfcfd13b6f269b5f8c0b935f32e3a8cf4719fd79555cba1e756341b5.
Live đã START qua CLIbounded, output tmp/t113e/live-20261014; một globalreservation,
không mở lại/reset. Chờ settled outcomes rồi blindedAIaudit/gate, không promote.
E5fatal source review: slot leave-personal/NATIVE/E đã phát hành ANSWER tự đổi
điều kiện học≥1họckỳ thành cam kết học1kỳtiếptheo. Đã ghi source-stop.json tại
live output; dừng slot mới, giữ lượt đang bay/restNOT_RUN/counter. Chờ seal và
independentconfirmation/audit; qualitygateFAIL, không sửa prompt hoặc mở lạibatch.
Audit48labelsđã có; phát hiện cùng finalABSTENTION ở review08/33 bị hai reviewer
gán khác. Cảhai đã adjudicate cùng sourceCorrect=true theo criterion đã khóa
(không bắt verbosity, không bịa deadline/absence); giữ nguyên rawlabels, receipt
supersession riêng. CriticalEfalsePASS vẫn xác nhận, gateFAIL không đổi. Reportingv1
đếm NOTRUN vào profileErrors và tính rawgain trên missing slots: không diễn giải
các field đó là lỗi output/gain paired. Finaldisposition phải tách actualerrors,
NOTRUN và13matchedobservedframes; không sửa scorer/qualitygate/frozenruntime.
chưa inference. Giữ legacy/defaultOFF và gate trước từng bước, không hỏi từng helper.

Phát hiện cụ thể: generator có catalog citableSources đã kiểm provenance, còn
clarification nhận family text/covered IDs; model phải tự đoán own-node quote.
Contract đề xuất dùng chung catalog visible/own-node và policy ranh giới ý hỏi –
caller facts – quy tắc qua clarification/generation/verifier/repair; không thêm
LLM planner/ledger/schema như R1 đã FAIL, không bỏ gate/citation/attempt guards.
Python opt-in/defaultOFF, common baseline parity, giữ nguyên router/retrieval.

Spec-driven review gate đã đạt qua approval ở turn sau; triển khai liên tục.
Bounded live đã duyệt trong contract:12controls×2sourceformats×2profiles
=48slots≤1536Qwen/32slot/8h/0judge, sau offline/freeze; chưa gọi mạng, không kế
thừa remaining cap hoặc chạy lại T121A. Gates đề xuất:0criticalfalsePASS/noEerrors/
no regression +paired source-audited gain≥2/24frames; chưa coi tolerance là chuẩn
học thuật. No full200/newbatch/promotion ngoài envelope này.

T113D/T121A phía dưới là mốc đã hoàn tất, không bị mở lại. T109/T116quality và
T121B–T124final vẫnOPEN; T118–T120DEFERRED_BY_A4. Chưa có kết quả cải thiện mới.

<a id="milestone-consolidation"></a>
## Mốc hiện hành14/10 — Củng cố thống nhất → đo đóng góp → quyết định

**USER_APPROVED theo ADR0086.** Giữ Hybrid + Hierarchy/BookRAG + LLM router;
tạm dừng mở rộng tính năng. Hướng này thay ưu tiên thử semantic clarification/
packaging ngay sau T113C; không thay kết quả hay trạng thái các run lịch sử.
[Task plan chi tiết](adaptive-consolidation-ablation-plan.md),
[quyết định](../docs/decisions/0086-consolidation-before-branch-ablation.md).

**T113D COMPLETE_VERIFIED_OFFLINE; T121A1–A4 COMPLETE_DIAGNOSTIC14/10.**
[Báo cáo đóng góp và disposition](../docs/operations/t121a-branch-contribution-20261014.md).
Không còn chờ “tiếp tục” ở D2/D3/D4/A1–A4; mốc implementation/measurement/report
đã xong, không phải quality/superiority acceptance.
[Receipt consolidation](../docs/operations/t113d-consolidation-20261014.md):
2468rootPASS/Ruff/mypy215PASS/ownership mutation caught, source snapshot545files,
7protected inputs và3canonicalPDF hashes nguyên. Không quality promotion.
User yêu cầu xuyên suốt D2→D3→D4→T121A1–A4, tự nối checkpoint đủ điều kiện.
D1 contract và các RED/fixture/review follow-ups D2/D3 đã được xử lý trong receipt
consolidation; không còn là việc đang chờ. Giữ fail-fast source ownership và
bounded ID correction≤2, primary/secondary provenance không là legal entailment.

User duyệt14/10 protocol/caps T121A mới theo ADR0087: smoke8≤256Qwen,
development50×4≤6400Qwen, saved PRE/POST≤720DeepSeek attempts,32calls/workflow,
8h/batch, no case retry. [Protocol](../docs/evaluation/branch-contribution-protocol-v1.md)
chốt sample/order/profile/contrasts trước live; judge provisional/no winner promise.
A2 dispatch/file-set/source/order tests RED→GREEN;113focusedPASS, Ruff packages
PASS/mypy240sourcePASS; root2582PASS/1existingwarning. Review đã sửa hai lỗi harness:
judge phải seal/hash/input/attempt binding và replay raw response offline trước
report COMPLETE; thiếu Adaptive score phải giữ unknown/null, không là “không lỗi”.
Không đổi runtime/scorer/ngưỡng hoặc dùng kết quả model để chọn cách báo cáo.
Deadline regression bắt lỗi float subtraction ở đúng mốc8h; đổi budget check sang
so absolute monotonic deadline, không thay8h/caps/retry (kiểm cả budget cũ).
T117 reservation/history giữ nguyên; runtime mới không chạy dưới freeze cũ.

A2 COMPLETE_VERIFIED_OFFLINE; freeze374inputsSHA
`b3abbc5ff7f4eeca6f12ac6edb264d5cf922d05b17dd1cdd4358fface91b3668`,
snapshot552filesSHA`45c2980eb7a43d2802c1a240184f08ddcd9642402305f224d06613da717870f6`.
Receipt`tmp/t121a/a2-verification-20261014.json`. A3 smoke8/8PASS_DIAGNOSTIC_ONLY,
39Qwen calls/4handledERROR, không technical issues; saved seal/audit PASS.
Development200/200settled,1115Qwen,53handledERROR, gatePASS/no technicalissues.
Judge360stages/119uniqueinputs/82DeepSeekcallsCOMPLETE;0failed/unknown, replay
raw response/identity/sealPASS,10protectedhashes nguyên. Rà AI24/24randompairs và
targeted cases riêng; không sửa gold/nhãn/điểm. Không reset/retry/reopen batch.

**Kết quả A4:** N/H/T/A Recall@5=54,07/51,85/52,22/52,22%; StrictPOST=20/21/14/19
trên45grounded. Mọi adjustedCI chứa/chạm0, chưa demonstratedsuperiority, không
suy equivalence. H/TPOST14cùngđúng,7chỉH,0chỉT,24cùngsai; oracleposthoc21không
là runtime policy hoặc target cam kết. PRE-pass→POST-fail N4/H2/T9/A5 theo judge
provisional, không gọi tất cả là false gate; rà146A/Tthấy PREsai dùjudgecho1.
52/53ERRORởclarification_grounding. Source groups pre-gate45/45A,Tkhông chứng
minh đủ mọi tiền đề, nhưng cùng source audits cho thấy downstream/answerability
là ưu tiên trước router/retrieval redesign. Primary retrieval giữ nguyên after
flow metricContext; raw context secondary báo riêng, không đổi metric để tăng điểm.

**Checkpoint A4 lịch sử, superseded bởi approval T113E ở đầu plan:** đề xuất shared
question-bound answerability/obligation+scope cho cả baseline. Giữ Hybrid+Hierarchy+
router, không nới ownership/literal/caller-fact guard. Contract/live hiện đã duyệt;
không dùng dòng lịch sử này làm trạng thái chờ hoặc quyền mở batch khác.
T118/T119/T120DEFERRED_BY_A4; không mở packing, rebuild graph hoặc tuning router
ngay. Chỉ trở lại router khi có lợi ích bổ sung đáng tin cậy của T trên pipeline
đã ổn định. T109/T116quality/T121B–T124final cònOPEN; T125/T126offline có thể
bàn giao, không lấy diagnostic làm final superiority. Không suy chất lượng tăng
từ2582testPASS hoặc technical measurementCOMPLETE.

| Giai đoạn | Đầu ra bắt buộc | Điều kiện chuyển tiếp |
|---|---|---|
| T113D1–D4, dự kiến1–2ngày | Một source/ID/error contract xuyên clarification/generation/verifier/calculation/API, shared hai nhánh/baseline; defaults/docs đúng; snapshot gồm runtime untracked | RED→GREEN/integration/root/Ruff/mypy/ownership mutation/schema/source/hash checks; không coi unit PASS là legal quality |
| T121A1–A2, dự kiến2ngày | Bốn variants N nativeHybrid, H internalHybrid forced, T Hierarchy forced, A router thật; profile/sample/order/metrics/caps/stops/lineage mới | D4 đạt; protocol/freeze mới được chốt trước live, fake parity/reservation tests đạt |
| T121A3–A4, dự kiến3–6ngày | Smoke rồi paired outputs/judge saved answers; report bổ sung H/T/router, shared losses và quyết định | Không reset/retry/cherry-pick; giữ errors/NOT_RUN; judge provisional; no automatic promotion |

Ước lượng7–10ngày làm việc, checkpoint sau2ngày để chốt scope/blocker nếu D4
chưa đạt. Không dùng timebox để bỏ verification hoặc mở thêm nhiều vòng tuning.
Mục tiêu là có bằng chứng về lợi thế/không lợi thế, không hứa Adaptive thắng.

### Bằng chứng và giới hạn hiện hành

- C2: Recall@5 Hybrid54,07%/Adaptive52,22%; StrictPOST22/45vs19/45, provisional.
  Source trước gate đủ group45/45Adaptive nhưng chưa chứng minh mọi tiền đề đúng/
  đầy đủ. T113C33/158callback accepted không là score mới hoặc workflow recovery.
- Audit consistency trước D2 đã tái hiện source/page guards khác nhau giữa source_witness,
  grounded và verification; ID5.000chữ số được clarification xử lý nhưng generation
  có thể ném ValueError. T113D đã tái hiện/sửa/verify (receipt phía trên), không
  tuyên bố testPASS bảo đảm legal quality. Không còn là bug implementation chờ sửa.
- Giữ official DeepSeek judge/temp0 và Qwen4B EmpirioLabs; không fine-tune/ACD/
  Modal/rebuild graph hoặc rerank/reviewer mới. T109/T116quality OPEN, experimental
  profiles OFF; T118/T119/T120DEFERRED_BY_A4, không bắt triển khai để gọi mốc này xong.
- Giữ corpus/gold300/AITeamVN/Tree/Graph/Mapping/index. Không duyệt lại300câu,
  không tạo tập độc lập ngầm; sample đã dùng phải ghi DEVELOPMENT_REUSED.
- Cap/order/statistics ADR0087 đã thực hiện xong; không dùng lại reservation/quyền/
  budget dư T117 hoặc T121A để mở sweep mới. T113E cần contract/gate/quyền mới.
- Primary retrieval/Strict không đổi để làm đẹp điểm. ForcedHierarchy không phải
  B3Graph; best-of H/T dùng gold chỉ diagnostic, không online router. Nếu không có
  lợi thế bổ sung hoặc CI không phân biệt, báo rõ; A4 mới đề xuất tối đa một hướng.
- T125phương pháp/T126inventory có thể tiếp tục khi cần bàn giao; không mở tính
  năng mới hoặc trì hoãn phép đo vì chỉnh UI/hoàn thiện mọi nghiên cứu phụ.

<a id="milestone-t117"></a>
## Hồ sơ mốc T117 đã đóng — 14/10/2026 (không là lệnh chạy hiện hành)

Thứ tự/quyền của mục này chỉ áp dụng run lịch sử đã kết thúc. Mốc hiện hành ở
[phần đầu](#milestone-consolidation); không chạy lại T117 dưới code đã thay đổi.

**T113C COMPLETE_OFFLINE14/10** theo user “ok thực hiện bước tiếp theo”. Đã xong
A canonical span/strict ownership → B safe output diagnostics → C verification:
99focused/2376rootPASS,Ruff packagesPASS/mypy215PASS;158saved responses replay,
22old-rejected qua callback mới,3old-accepted bị chặn vì sai canonical node quote.
Không suy workflow recovery/semantic accuracy.355archived inputs/11original
artifacts nguyên; public unions giữ, không live/rerun/đổi model/router/system prompt.
[Receipt](../docs/operations/t113c-source-witness-20261014.md).

**Đề xuất trước ADR0086, chưa triển khai:** model chọn đúng node/quote và kiểm
necessity/scope của clarification dùng chung; một hypothesis có đối chứng,
profile/freeze/budget/stop/gate mới trước live. Không tự mở T119/rebuild graph hay
T120/đổi router. T109/T116 quality OPEN; runtime mới không còn khớp v6 freeze cũ.

**Mục tiêu bàn giao:** hoàn thiện B3c → thực hiện T117C/D theo protocol v6 →
tổng hợp kết quả và chẩn đoán C2 có bằng chứng. User đã duyệt cách làm liên tục;
task con/slice là đơn vị triển khai và kiểm thử nội bộ, không là điểm kết thúc
lượt hoặc yêu cầu user nhắn “tiếp tục”. Phần này ưu tiên hơn lịch và “bước tiếp”
trong các ghi chép lịch sử bên dưới.

**Bàn giao hiện hành 14/10 — COMPLETE_DIAGNOSTIC:** B3c2/T124A/freeze355inputs,
development200rows/1035Qwen, saved360stages/110DeepSeek, fixed12/30Qwen và
12DeepSeek đã hoàn tất, không mandatory stop/reset. Đủ source review360grounded
stages/48random/20behavior +fixed12, provenance USER_DELEGATED_AI. T117/C2 đóng
phạm vi đo/chẩn đoán; T109/T116 quality vẫn OPEN.
[Báo cáo và hướng tiếp theo](../docs/operations/t117-c2-diagnostic-20261014.md).
Các hạng mục bên dưới là chuỗi dependency có checkpoint riêng. Gold300 đã được
user duyệt theo ADR0079; T95 merge/T111 không phải việc phải thực hiện lại.

| Thứ tự nội bộ | Công việc / task sở hữu | Điều kiện chuyển tiếp |
|---|---|---|
| 1 | B3c2: judge budget, fixed12 source/execution, blinded review selection; T124A: thống kê offline | Tests chứng minh caps/lineage/dedupe/đủ mẫu số và paired family bootstrap; fixed12 literal nguồn được rà/khóa, random24 audit rows được chọn trước output |
| 2 | B3c: tích hợp entrypoint và khóa execution overlay cuối | Code kiểm dependency thật trước network; nguyên 335 runtime inputs của smoke; receipt đúng; manifest pin các module evaluation bổ sung, sample/source/order/roles/budgets/review/stats; verification đạt |
| 3 | T117C: development50 ×4methods và judge saved PRE/POST | Đủ200 planned rows; giữ errors/NOT_RUN và attempts; judge độc lập, mỗi exact input có một lineage; metrics/calls/tokens/time tái lập |
| 4 | T117D: fixed12 generation/verifier, judge và source adjudication | Cùng context đã khóa, một initial generation + verifier, không repair/regenerate; review random và targeted đúng protocol, có quote/page/provenance |
| 5 | T117/C2: báo cáo tổng hợp | Bảng bốn methods, PRE/POST, retrieval/answer/errors/cost; paired CI khi đủ dữ liệu; phân loại tầng lỗi và một khuyến nghị có bằng chứng |

T124A chỉ cung cấp phần thống kê đã được protocol duyệt cho development. Việc
dùng module này không đóng T124B/final-quality hoặc tự mở T122–126. Trước khi
freeze cuối, bổ sung rõ các module judge/fixed/report/statistics cần thiết vào
allowlist evaluation của B3c1; không freeze sớm rồi phải sửa lại snapshot đã chạy.
Nếu phải đổi runtime đã qua smoke, dừng mở batch phụ thuộc để báo rõ delta và
điều kiện kiểm lại, không dùng receipt cũ cho runtime khác.

### Quyền thực hiện và điều kiện chạy kế thừa

- Quyền thực hiện liên tục trong mốc này kế thừa yêu cầu user hiện tại,
  ADR0085/protocol v6 và approvals v5 được v6 kế thừa. Agent tự nối các bước khi
  gate đạt, kể cả truyền explicit live opt-in của CLI/API; không hỏi lại quyền
  API hoặc xin duyệt từng helper, test, source-review receipt trong cùng phạm vi.
- Development: tối đa6400Qwen +720DeepSeek attempts; fixed12:72Qwen +24DeepSeek.
  Hai batch riêng, mỗi batch≤8h; development≤32Qwen/workflow, fixed≤6Qwen/case;
  call timeout240s, transport retry0, journal START trước transport. Smoke đã
  hoàn tất với54calls: không chạy lại hoặc chuyển phần cap dư sang batch khác.
- Query-time vẫn EmpirioLabs `qwen3-5-4b`; judge official DeepSeek `deepseek-flash`,
  LEGACY/temp0/thinkingOFF và provisional. Graph dùng bundle BookRAG
  `bookrag-aiteamvn-2048-v1/source/graph.json`; Tree v1.1/citation-tree đồng nhất,
  nhánh Adaptive vẫn Hybrid hoặc Hierarchy qua LLM router.
- Rà nguồn/đáp án diagnostic theo quyền user giao và protocol: ghi
  USER_DELEGATED_AI; random24 method/case và targeted review báo riêng. Việc này
  không là một vòng duyệt lại toàn bộ gold300.

### Điểm kiểm tra nội bộ, điểm dừng và bàn giao

Sau mỗi thay đổi có hành vi: focused tests tương ứng; trước freeze/live: suite
tích hợp/root, Ruff/mypy và kiểm hash/lineage. Tài liệu chỉ cần V-DOC. Khi không
có thay đổi hoặc nghi vấn mới, không chạy lại cùng bộ kiểm tra chỉ để chờ user.
Agent báo tiến độ trong khi làm, rồi tiếp tục bước đủ điều kiện; giới hạn slice
3–5files phục vụ review/commit nội bộ, không giới hạn độ dài của mốc làm việc.

Semantic/output failures được v6 cho phép tiếp tục đo và giữ outcome. Khi có
fatal auth/config/model/hash/lineage, hết cap/deadline hoặc3transport errors liên
tiếp, runner dừng đúng protocol, giữ journal/restNOT_RUN và làm tiếp các phân
tích offline còn hợp lệ. Chỉ hỏi user khi cần quyết định ngoài quyền đã duyệt:
đổi model/kiến trúc/gate/sample/budget, chạy lại batch đã dừng, nguồn/credential
không thể truy cập, thao tác phá hủy hoặc publish chưa được yêu cầu. Lỗi code
trước freeze có thể tự sửa/test; không cần hỏi lại cho lựa chọn triển khai thường.

Nghiệm thu mốc cần report/manifest/journal liên kết đầy đủ, số đếm khớp raw rows,
judge failures/UNKNOWN có trạng thái riêng và các limitation đã ghi. Nếu thiếu
eligible judge scores, báo INCOMPLETE và thống kê mô tả; không tính Strict CI
trên subset tự chọn. Nếu bị stop bắt buộc, báo phần đã làm, blocker và disposition
cần thiết; không đánh dấu task chưa đủ acceptance là COMPLETE. Kết quả âm vẫn
được bàn giao, không kéo dài bằng prompt sweep để buộc Adaptive thắng.

Khi bị gián đoạn kỹ thuật, lưu checkpoint trong task/report hiện có: artifact
paths/hashes, reservation/counters, bước đã chạy và bước hợp lệ kế tiếp. Tiếp tục
sau gián đoạn không tạo quyền resume live hoặc reset counters ngoài protocol.
Kết thúc mốc ở báo cáo C2; thay đổi phương pháp T118/T119/T120 cần quyết định
dựa trên kết quả đó. Lượt cập nhật kế hoạch này chỉ thực hiện V-DOC/readiness,
không chạy generation/judge hoặc đánh dấu implementation còn thiếu đã xong.

## Hồ sơ rà soát14/10 trước ADR0086 — không là thứ tự hiện hành

**Checkpoint lịch sử B3c2/T124A trước verification cuối14/10:** đã triển khai judge physical-attempt guard720/24,
fixed12 executor/source packet và random24 metadata selection, paired family
bootstrap/report và entrypoint nối mốc. Fixed12 đã rà25evidence entries/20trang
PDF canonical, provenance USER_DELEGATED_AI. Focused33PASS trước bổ sung3guard
tests; root suite đang kiểm, chưa seal overlay hoặc gọi inference mới.
Phát hiện pytest temp cũ bị Windows chặn quyền; dùng basetemp mới dưới tmp/t117,
không xóa/sửa artifact cũ. Các thay đổi đều ở evaluation harness/contract;
replay accepted smoke343inputs vẫn PASS, runtime335inputs nguyên.

**Checkpoint cuối B3c2/T124A:** COMPLETE implementation/offline; focused38 và
root2329PASS/1warningcũ,RuffPASS/mypy214PASS,mutation caught/restore. Dry overlay
355inputsPASS. Chuyển final freeze rồi T117C/D trong cùng quyền đã duyệt.
[Receipt](../docs/operations/v6-downstream-ready-20261014.md).

**Execution14/10 đã hoàn tất:** đủ200development rows,360saved judge stages,
fixed12 và12judge outputs. Journals1035/110/30/12START–FINISH khớp, max12Qwen/
development workflow và3/fixedcase.70development ERROR tại clarification_grounding;
fixed có mộtHTTP503, không tự retry. Primary Strict POST Dense18/45,Hybrid22/45,
Graph16/45,Adaptive19/45, judge provisional. Không chứng minh Adaptive vượtHybrid.

**C2 audit bổ sung từ live traces:** phân biệt JSON syntax/schema/domain/source
binding; kiểm source đã có trước clarification so với final context bị rỗng sau
early exit. Giữ primary scorer; chỉ thêm giải thích tầng lỗi theo saved evidence.
[Observations](../docs/operations/t117-c2-live-observations-20261014.md).

**Follow-up T113C:** đã xác định5quote-binding failures chỉ do whitespace qua
offline replay. Ưu tiên canonical whitespace witness và diagnostics sau C2,
giữ source/number/negation/node/caller-fact guards; cần snapshot mới cho live.
Không thay code đang frozen hoặc coi fix format đã giải quyết semantic gates.

Phần này là chỉ dẫn ưu tiên cho lượt tiếp theo; các mốc bên dưới giữ lịch sử.
**Lịch sử checkpoint B3c1 trước B3c2:** receipt/generation policy offline COMPLETE.
26tests mới; 82focused/2305rootPASS/RuffPASS/mypy226filesPASS, mutation caught và
restore. Receipt thật replay PASS/54historical calls/343inputs; execution dry
preflight346inputs PASS. Không sửa runtime/gold/freeze,0new inference; chưa tạo
production overlay/reservation hoặc mở comparison200. B3c tổng vẫn OPEN: global
720judge attempts và fixed12 source freeze/caps72Qwen/24DeepSeek còn phải enforce,
rồi mới freeze harness cuối và mở T117C/D. Không coi trường policy `judgeMaxCalls`
là transport guard đã có. [Receipt](../docs/operations/v6-downstream-generation-20261014.md).
User đã duyệt protocol v5 ngày13/10 theo ADR0081. Thực thi từng gate, không
promote R1/V3. [Bằng chứng và đối chiếu backlog](../docs/operations/adaptive-bottleneck-review-20261013.md).

### Mục tiêu và tình trạng

**B2c implementation/offline COMPLETE 13/10:** ADR0083/shared contract v3 đã
triển khai server coverage, source-bound release và conditional propagation;
root 2.210 PASS/Ruff PASS/mypy 219 files PASS, mutation bắt lỗi/restore hash.
User duyệt bốn live controls riêng: 21/128 Qwen calls, 193.574 tokens, 0 judge,
4/4 technical PASS. Rà nghĩa vẫn thấy sai chủ thể thời hạn, thêm quyền 3 năm
không giữ điều kiện áp dụng và clarification chưa đủ dữ kiện. Không mở batch200.
[Receipt và giới hạn](../docs/operations/shared-answer-contract-v3-20261013.md).

Bước tiếp chuẩn bị T118: một hypothesis packaging/use-of-evidence với context
cố định, kiểm đúng chủ thể/điều kiện và clarification completeness; shared fixes
áp dụng cả baseline. Không tự sửa graph/router hoặc mở lại R1/T116 V3. Comparison
profile v3 cần protocol/freeze mới, parity/web/source controls trước T117C/D;
frozen v5 và lỗi lịch sử giữ nguyên, không reset hoặc whole-case retry.

**T118A preparation hiện hành:** thử sources-first top-level payload order,
không sửa system prompt/nguồn/schema và default OFF. Exact duplicate source text
trong v3 chỉ nhỏ, chưa là bằng chứng nguyên nhân. Lát A helper/contracts/tests;
lát B opt-in common wiring; lát C fixed-context packet (6 grounded/2clarification,
hai orders, cap80 calls nếu được duyệt), source review và disposition. Không ghép
router/retrieval/generator rule changes. [Spec](../docs/specs/t118-sources-first-presentation-v1.md).

**T118A CLOSED — FAIL_TO_PROMOTE:** user-approved experiment đã đo đủ16pairs,
38/80Qwen calls/424461tokens/0judge,14COMPLETE/2ERROR và4output-attempt errors.
Source-first sửa2generation reproductions nhưng làm regression đối chứng học
cải thiện; verifier còn false reject/false accept. Không promote, default OFF,
không chạy thêm hoặc đổi labels/gates để cứu hypothesis. Implementation
root2220PASS/RuffPASS/mypy221PASS và source/input invariants đều đạt, không có
nghĩa model quality đạt. [Receipt](../docs/operations/t118-sources-first-20261013.md).

**C2A offline audit COMPLETE13/10:** exact-input/schema replay12/12 verifier
verdicts, giữ16rows; targeted AI core review3false accepts/3false rejects, local
review choPASS cả12. Prompt đã có scope/necessity instructions; chưa có bằng
chứng thêm nhắc hoặc đổi retrieval sẽ sửa lỗi nghĩa. 19focused/519eval/2239root
PASS, Ruff/mypy61filesPASS; original freeze/gold/source không đổi,0network.
[Receipt](../docs/operations/c2-saved-verdict-audit-20261013.md).

**Disposition C2 đã được user duyệt, ADR0085:** soạn v6 diagnostic dùng shared
contractv3/defaultOFF, giữ runtime guards nhưng cho handled output/semantic
errors là outcomes để thu comparison rộng hơn. Đây là thay smoke dependency,
không sửa frozenv5 hoặc đóng T109/T116 quality. Sau approval mới triển khai
enforcement/freeze/parity/smoke mới trước T117C/D; batch200 chưa mở. Không mở
lại R1 hoặc sweep sources-first, không mặc định sửa graph/router/thay model lớn.
Lát B3a gate/freeze offline → B3b smoke mới → downstream enforcement/T117C/D
có điều kiện. Verification trước network, không đổi runtime/quality gates.
**B3a COMPLETE13/10:** gate/default-v5 integration/freezer đã triển khai;
52focused/2279rootPASS/RuffPASS/mypy224PASS, mutation caught/restore;
freeze335inputs/same50exactbytes/native-common-v3 PASS. SmokeNOT_RUN,
0network/noreservation; bước tiếp B3b10slots/cap320/0judge, chưa development200.
[Receipt](../docs/operations/v6-gate-freeze-20261013.md).
**B3b COMPLETE13/10:** smoke10/10settled,54/320Qwen/max12workflow/0judge,
551378tokens,START54/FINISH54 và model/hash/nativeparity/webAPI/SSE/sourcePASS.
One corrected Graph output error giữ; strictTechnicalFAIL nhưng v6diagnosticPASS
theoapproval, không qualityPASS. T115 live adapter/parity scope COMPLETE;
T109/T116/T118 qualityOPEN. B3c cần enforce frozen smoke/receipt/caps trước
T117Ccomparison200/judge và Dfixed12, chưa chạy các batch đó.
[Live receipt](../docs/operations/v6-smoke-20261013.md).
T125B/T126A vẫn có thể chuẩn bị offline độc lập.
[Proposal](../docs/specs/c2-diagnostic-next-step-v1.md).

Giữ Adaptive = LLM router + Hybrid + Hierarchy/BookRAG, Qwen3.5-4B EmpirioLabs
query-time, DeepSeek official temperature0 judge, AITeamVN encoder và corpus hiện có.
Mục tiêu vẫn là cải thiện cả retrieval và chất lượng đáp án so với baseline.
Chưa có phép so sánh bốn phương pháp trên EmpirioLabs đủ để chọn sửa graph/router.

T109 R1 đã kết thúc FAIL; T116 V3 INCOMPLETE. Không mở lại hai hypothesis này.
T109/T116 tổng còn mở vì chất lượng chưa đạt. T106–108/T110v4/T111/T112–114 đã có
receipt; T115 A–C đã làm offline. T111 user-approved300 giữ nguyên, không thêm
vòng rà300. Unit tests chứng minh contract/code, chưa xác nhận model hiểu luật.

### Thứ tự hiện hành — ADR0086

| Ưu tiên | Việc | Kết quả cần có | Phụ thuộc thực tế |
|---|---|---|---|
| Đã xong | **T117A/T113B/T115D/T117B3a–b/B3c1** | Audit, shared guards, smoke v6 và receipt/generation policy có hồ sơ | Giữ kết quả đã ghi; không quay lại smoke v5 |
| Đã xong | **B3c2 + T124A** | Judge/fixed12 enforcement, review selection và thống kê offline | Root2329/Ruff/mypyPASS, source reviewed |
| Đã xong | **T117B3c** | Execution overlay355inputs/entrypoint kiểm dependencies | Freeze production đã seal, reservation đã tạo |
| Đã xong | **T117C/D + C2 diagnostic** | Đủ200rows/360stages/fixed12, source labels và báo cáo | COMPLETE_DIAGNOSTIC; không quality promotion hoặc superiority claim |
| Đã xong | **T113C** | Canonical-whitespace witness và taxonomy syntax/schema/source/domain |99focused/2376rootPASS;158offline replays;355archive/11artifact hashes nguyên; chưa live hoặc legal quality promotion |
| Đã xong — OFFLINE | **T113D1–D4** | Shared source/ID/error consistency + defaults/docs + source snapshot545files; root2468PASS | Không legal quality promotion; không đổi old runs |
| 1 — IN_PROGRESS | **T121A1–A4** | ADR0087 approved caps; protocol mới đã ghi; A2 parity/harness đang RED→GREEN trước freeze | D4 đạt; new batch chưa chạy; no winner promise |
| Sau A4 — CONDITIONAL | **T118 hoặc T119 hoặc T120** | Tối đa một hypothesis do số liệu chỉ ra | Không tự thử tất cả hoặc bật lại phương án cũ; cần contract/controls |
| Sau quyết định cấu hình | **T121B → T122–124** | Khóa cấu hình và final comparison | Ablation mới không thay final4methods; T124A không đóng final quality |
| Xuyên suốt | **T125 + T126A** | Viết phương pháp/giới hạn và chuẩn bị tái lập từ artifacts | Không chờ hệ thống thắng baseline hoặc judge hoàn hảo |

**Lịch sử execution13/10 trước v6, không là lệnh chạy tiếp:** T117A auditCOMPLETE, T113B commonguardCOMPLETE (root2146PASS,
Ruff/mypy196PASS), T109H1matrix vàT116E1contract preparationCOMPLETE.
T117B1v5/technicalfreezerPASS50/45/5, userAPPROVED theoADR0081; locked files nguyên.
Bước tiếp: T117B2a smoke enforcement/verification/runtimefreeze → H2/T115Dlive;
B2b development/judge/fixed-context policy chỉ mở sau exact smoke acceptance. Không
tái hiện bằng model một lỗi đã córawresponse. Mỗi lát tối đa khoảng3–5file.
[Audit](../docs/operations/saved-workflow-audit-t117a-20261013.md),
[fix](../docs/operations/calculation-layout-t113b-20261013.md),
[v5cụthể](../docs/evaluation/empiriolabs-development-protocol-v5.md).

**Smoke execution13/10:**4/10COMPLETE/6NOT_RUN,20Qwen/0DeepSeek, realbrowserPASS,
0provider/schema errors. GateINPUT_DRIFT: Nextdev đổi generated`next-env.d.ts` bị
harness freeze nhầm. Fixoffline RED→GREEN/root2161PASS giữguard authoredcode/
config; rawFAIL không sửa. User đãduyệt continuation chỉ6NOT_RUN/carrycounter20
tạiADR0082; đãchạy đủ10slots/57calls, root2165PASS/Ruff/mypy218PASS. GateFAIL vì
4roleoutputerrors+wrongclarification; khôngreset hoặc mởdevelopment200/judge.
Sau receipt này, B2c đã sửa coverage/readiness và kiểm bốn controls mới như
tình trạng đầu trang. Không chạy lại v5; hướng tiếp là chuẩn bị T118 theo lỗi
dùng căn cứ đã xác nhận. SourceE22 relevance/ordering của v5 vẫn chỉ là
hypothesis chưa xác minh, không quy nguyên nhân cho graph/router.
[Receipt v5 giữ nguyên](../docs/operations/v5-smoke-continuation-20261013.md).

### Tách dependency đo đạc, chất lượng và phát hành

1. **Technical readiness:** provider/schema/timeout/trace/API hoạt động, method
   identity và common settings đúng. Có thể kiểm độc lập với việc model trả lời
   đúng mọi legal control. T109H là receipt riêng; không đổi T109 FAIL thành PASS.
2. **Diagnostic readiness:** một protocol mới cho phép ghi nhận cả sai sót đã
   biết để phân tích. Đề xuất v5 giữ v4 sample50, context36000bytes, units512/164/726,
   scorer và thống kê đã duyệt; pin lại code/prompt sau shared fixes. Default
   LEGACY được ghi là cấu hình đo chưa chứng nhận, các experimental flags OFF.
3. **Quality/release readiness:** T109 semantic quality, T116 calibration và
   acceptance demo cuối vẫn còn. Diagnostic run không cấp quyền promote profile
   hoặc gọi kết quả là legal accuracy/final superiority.

Protocol hiện hành là **v6/ADR0085**, kế thừa các điều kiện v5/ADR0081 được chỉ rõ.
Smoke v6 đã PASS_DIAGNOSTIC_ONLY; development/fixed chuyển tiếp khi B3c enforce
đủ dependency. Quyền chạy đã được kế thừa trong mốc ở đầu plan. Frozen v4/v5 và
raw runs giữ nguyên; T109/T116 overall quality còn OPEN.

### Thiết kế phép đo để tìm nguyên nhân

- **Retrieval:** Recall@5/MRR@5 và selected-context recall giữ riêng; kiểm candidate
  miss, selection miss, scope/version miss. Khác đơn vị512/164/726 và độ sâu tìm
  kiếm phải được báo; không gán cải thiện chung cho riêng graph.
- **Generation:** chấm bản nháp đầu tiên với đúng context nó đã nhận. T117D dùng
  source context được khóa trước output trên tập nhỏ đã định; cùng một generator
  không cần chạy lặp theo tên method khi question/context/prompt hoàn toàn giống.
  Fixed evidence chỉ đo khả năng sử dụng nguồn, không thay điểm retrieval thực.
- **Verifier:** đối chiếu draft, verdict và answer sau repair; đo false accept/
  false reject và repair effect trên nhãn rà độc lập, không tự dùng verifier PASS
  làm nhãn. Giữ lineage từng attempt, không chọn bản trả lời đẹp nhất.
- **Judge:** error là evaluation failure; phân biệt offset/schema với bất đồng
  nội dung. T116E đề xuất LLM chọn span IDs, server tự lấy text/offset từ answer;
  đúng span vẫn chưa chứng minh entailment. Nếu thử thì chỉ một profile có version,
  cùng DeepSeek/temp0, cùng FA0/16,FR≤2/16,errors0; freeze/control mới trước live.
- **Adjudication:** trong diagnostic50, rà method-blind mọi error/abstention/
  disagreement và một mẫu PASS phân tầng được chọn trước khi nhìn điểm. Báo
  mẫu targeted và random riêng, không suy accuracy toàn tập từ mẫu targeted.
  Nhãn AI theo quyền user đã giao ghi đúng provenance; không gọi là human review.

T117B phải khóa số lượng review, API attempts, thời gian và cách dừng trước run.
Đề xuất smoke10workflow:2grounded questions ×4methods +2Adaptive behavior cases;
development200workflow (50×4), fixed-evidence12questions theo type/family. Đây là
**run plan cần chốt**, không phải các lượt đã chạy/đã mở gate. Calls khác số
workflow; tính cap từ role/repair bounds thực tế của code, không đoán bằng200.

### Chọn cải tiến và giới hạn thời gian

- T118 chỉ ưu tiên khi evidence đủ nhưng serialization/nhiễu/scope làm generator
  dùng sai; shared improvement phải áp dụng cho baseline trong so sánh retriever.
- T119 chỉ mở khi thiếu căn cứ ở candidate hoặc selection và audit cho thấy
  mở rộng Tree–Graph có thể tìm phần thiếu. Không rebuild graph/embedding mặc định.
- T120 không còn bắt buộc chờ T119 được triển khai: khi hai nhánh hiện tại có
  chất lượng bổ sung và router chọn sai, đánh giá router trên đúng hai nhánh ấy.
  Forced branches/oracle chỉ offline diagnostic; không đưa đáp án/IDs vào runtime.
- Verifier mới và witness V3 dừng tại receipt R1. T116E là thiết kế thay trách
  nhiệm định vị chuỗi, không thêm vòng prompt sweep. Sau khi contract riêng được
  duyệt, timebox triển khai/calibration tối đa2ngày; chưa đạt thì giữ OPEN và dùng
  adjudication cho chẩn đoán, không để việc này chặn viết luận hoặc audit saved data.

Giữ lịch mục tiêu D1=10/10,D40=18/11 là **ước lượng**, chưa xác nhận hạn nộp.
13–17/10: T117A/T113B/technical+protocol và thiết kế judge; 18–21/10: diagnostic
và C2 theo v6 đã duyệt khi đủ technical gates; 22–29/10: tối đa một hướng cải tiến+C3; 30/10–02/11:
ablation/freeze; 03–08/11: evaluation đủ điều kiện và bản kết quả; 09–18/11:
viết/tái lập/demo. Nếu trễ, giảm số hướng thử nghiệm; không giảm mẫu số hoặc gate.

### Kết quả cuối và phạm vi chứng minh

User-approved300 có thể dùng đánh giá development toàn bộ268grounded và32behavior
theo lock T111; không gọi là held-out mới. Không tự biên soạn lại hoặc chia ngẫu
nhiên300 để giả độc lập. Trước T121 phải chốt một trong hai phạm vi: báo cáo
development hữu hạn trên300 hiện có; hoặc bổ sung tập độc lập được duyệt riêng
nếu còn thời gian. Dataset approval và exposure là hai thông tin khác nhau.

T122–124 chỉ được gọi final theo đúng phạm vi đã khóa. Claim vượt baseline cần
số liệu cùng điều kiện, đủ mẫu số, judge/reviewer đáng tin và paired uncertainty;
thắng trên bộ đã dùng phát triển chỉ là kết quả trên bộ ấy. Chưa đạt calibration
thì báo score provisional và giới hạn; không đóng T124 bằng điểm tự động chưa kiểm.

T124A đã có implementation paired family bootstrap/adjustedCI trong eval_harness
và verification14/10; pin code trước run. Có implementation/CI không tự là bằng
chứng superiority hoặc đóng task final-quality.

### Điều kiện hoàn tất lượt replan này

Đã đối chiếu13task chính còn mở và mapping backlog cũ; mỗi bước mới có acceptance,
verification và dependency tại todo. Không triển khai runtime hoặc gọi provider.
Kiểm link/task IDs/hash frozen artifacts và diff; không cần rerun2119tests chỉ vì
sửa Markdown. Kết quả thực thi13/10 trước đó giữ nguyên trong receipt R1.

## Thứ tự thực hiện được user chốt 13/10 — T111 → T109/T116 → T115 → T117

Lịch sử thứ tự đã duyệt trước lượt replan phía trên; quyền chạy live vẫn theo
ADR0080 cho tới khi có protocol diagnostic mới được review.

1. Đóng T111 theo xác nhận của chủ đề tài rằng toàn bộ 300 câu đã được duyệt;
   không rà hoặc sửa lại dữ liệu. Khóa nguyên byte dataset/schema/Tree/corpus,
   ghi approval sidecar tách khỏi candidateStatus và packet QC lịch sử.
   Bộ đã dùng phát triển vẫn DEVELOPMENT_REUSED, không chứng nhận held-out.
2. Đối chiếu lỗi thực tế T109/T116, chốt disposition và contract nghiên cứu
   hữu hạn. Không lặp prompt tuning, không coi JSON/test PASS là legal support.
3. T115 live chỉ sau gate T109/T116 và protocol chung được thỏa mãn. Không
   dùng quyền gọi API chung để bỏ readiness/quality gate.
4. T117 chạy cùng frozen 50 câu/family, bốn phương pháp, lưu toàn bộ stages và
   lỗi theo protocol v4; không dùng oracle online hoặc sửa nhãn theo điểm.

Verification lát đóng T111: kiểm SHA-256 source/schema/Tree/3PDF và approval
bindings, JSON Schema toàn 300, số mẫu/family/types và QC artifacts. Không
network, không đọc .env, không tái rà nội dung pháp lý hoặc sửa benchmark.

**Lát1 COMPLETE13/10:** user approval + lock300 đã ghi; schema300/300,
10hashbindings/276families/268grounded/11clarification/21insufficient PASS.
Source/status/QC history không đổi. T111 đóng ở scope development theoADR0079,
independent final NOT_CERTIFIED. [Receipt](../docs/operations/benchmark-lock-t111-20261013.md).

**Lát2 research R1/preflight13/10:** chốt không tuning lại G3B/judgeV2; đề xuất
mechanism contract requirements-before-review/answer-owned witness, một vòng
timebox, defaultOFF vàgates nguyên. Contract/budget **ACCEPTED13/10** theo user
“tôi chốt nhé thực hiện đi”, ADR0080. T115 offline protocol50/57nativehashes/512chunks/canonical
Tree parity PASS,48focusedtests PASS; không gọiprovider. T115live/T117 NOT_RUN
vì chưa đủquality readiness, không đánh dấu task tổngx. [Receipt/hướng xử lý](../docs/operations/t111-t117-transition-20261013.md).

Đây là thứ tự công việc, không cam kết T115/T117 được mở khi các gate còn FAIL.

### R1 execution — T109 requirements / T116 answer-owned witnesses

Lát A: typed frozen requirements, anchors theo nguồn/caller, target/dependencies
bắt buộc; generation/review dùng cùng ledger, private snapshots giữ raw caller
ngay cả khi planner lỗi. Profile opt-in dùng chung Hybrid/Hierarchy/native
baselines; semantic FAIL không repair/retry, deterministic gates giữ nguyên.
Lát B: judge ANSWER_WITNESS_V3/checklist offline riêng, strict answer offsets/
IDs/JSON, profile identities và freeze riêng; không đổi LEGACY/V2 hoặc gold300.
Lát C: RED→GREEN, independent review, hồi quy/Ruff/mypy và source/hash preflight.
Lát D: freeze old8+fresh8 trước T109 live, cap40/batch; old32+confirmation32
trước T116 live, cap64/batch; chỉ mở batch tiếp nếu PASS. Cả hai hypothesis
FAIL/INCOMPLETE thì dừng, không tuning thêm. Tổng approved312 tối đa, không
đổi default hoặc mở T115/T117 bằng quyền gọi API chung.

**R1 COMPLETE13/10 về implementation/experiment, quality NOT_ACCEPTED:**
A/B opt-in; C root2119PASS/1existingwarning, Ruff/mypy196PASS. D freeze trước
live, originalT1098ca FAIL (5/8matches,FA1/4,FR2/4,22calls); T11632ca INCOMPLETE
(20scored,12witnesserrors,44calls). E stop/OFF/report đúng contract; freshT109,
workflow/web/SSE,confirmation/freshT116 SKIPPED_BY_GATE. Tổng66calls, không
tuning/relabel/budgetreset; T109/T116 tổngOPEN, T115live/T117NOT_RUN.
Post-run nguồn/code/checklist/hash bindingsPASS, source300/Graph/Tree/Mapping/
protocolv4 nguyên. Không rà lại300 hoặc sửa.env. Hướng diagnostic-only cần
user duyệt thay đổi protocol/dependency riêng, chưa thực hiện.
[Receipt và nguyên nhân](../docs/operations/t109-t116-next-mechanism-20261013.md).

## T111A — công cụ QC và packet rà benchmark (13/10)

User yêu cầu tiếp tụcT111/QC. LátA1: API offline kiểm JSON Schema candidate đã
có, evidence doc/node/path/hash/page/quote, claim support references và duplicate
IDs/questions/families; không chấm nghĩa bằng string overlap. LátA2: CLI tạo
report/manifest/phiếu rà từng câu với C1/C2/semantic-duplicate/negative-search
PENDING và exposure ledger riêng, không sửa source hoặc suy human approval.
LátA3: chạy toàn300candidate, kiểm giao development22/families đã dùngT116,
ghi từng lỗi/điểm cần rà và coverage. Giữ báo cáo đề xuất và metric kỹ thuật
riêng; bộ300đãkhai thác luônDEVELOPMENT_REUSED, không held-out.

Verification: RED→GREENthuần + path/no-network/no-overwrite/negative gates,
eval/fullpytest/Ruff/mypy và source/schema/hash ledger; report QC không phải
gold/legal correctness. T111B user authoring/source review/final lock vẫnOPEN,
T116/T109/T117 gates giữ nguyên. Không networkLLM/env/runtime/corpus/index edit.

**Execution complete13/10 — A1/A2/A3:** puretypedQC + safepacket API/CLI đã
triển khai, toàn300/541evidence metadataPASS,0blockers. 300reviewrows PENDING,
22sharedfamilygroups/46rows và16T116overlap cần ghi tính độc lập. Source hash/
status giữ nguyên; actual prior22dev không có normalizedexact/sharedID-family
overlap, không chứng minhsemanticindependence. Eval410/root2037PASS/1existing
warning,Ruff/mypy193PASS, mutation đảo doccondition bị2tests bắt. Packet mới
`tmp/t111/qc-gold300-20261013`,17inputs/4outputs/2code hashes đã kiểm post-run.
[Receipt](../docs/operations/benchmark-qc-t111-20261013.md).
**T111B đã được user chốt13/10:** toàn300 đã duyệt, không cần rà lại; approval
và source lock riêng theoADR0079. Giữ DEVELOPMENT_REUSED, không randomsplit300
cũ thànhheld-out hoặc mởT117 khi T109/T116quality chưađạt. Các yêu cầu rà ở
đoạn T111A phía trên là trạng thái lịch sử trước xác nhận, không task rà mới.

## T116D — một hypothesis instructionV2, hai batch có điều kiện (13/10)

User duyệt ADR0078: (D1) genericversionedprompt+consistency/profile/defaultlegacy
RED→GREEN; (D2) fresh32metadata8families khác, canonicalPDF/AIadjudication,
freeze cảhai sets trước live; (D3) same32v2 fullbatch, nếuPASS fresh32v2,
max128attempts; (D4) tests/receipts/reportgate/defaults unchanged. Tolerance và
labels không đổi sau outputs; noselective rejudge/model sweep/finalpromotion.

**Outcome13/10:** implementation/experiment complete; developmentPASS(32calls),
confirmationINCOMPLETE(33calls):StrictFA1/16 và1schemaerror. Tổng65calls/64inputs;
root2006PASS/Ruff/mypy191PASS, nguồn/nhãn/snapshots/rawjournals auditPASS. T116quality
vẫnOPEN; LEGACYdefault nguyên, không auto promote/V2comparison hoặcT117/final.
Kết thúc hypothesis đã duyệt; chuyển công việc còn làm được sangT111/QC/T125,
không lặp tuningjudge hoặc đổi tolerance đểđạt. [Receipt](../docs/operations/judge-calibration-t116d-20261013.md).

## T116B2/C — thực hiện theo quyền AI review user giao (12/10)

Theo ADR-0077: (1) rà PDF/reference/axes độc lập, đóng ambiguity trước outputs;
(2) frozen AI review record/input/source/rubric/profile hashes và typed default
deny; (3) live32unique inputs, DeepSeek official/temp0,cap2attempts/input64total;
(4) confusion/FA/FR/errors/source disputes report, giữ toàn bộ mẫu số/gate.
Human-reviewed vẫnfalse; không tự mở final/T117 hoặc sửa nhãn theo judge scores.
Task complete chỉ khi verification và quality gate đạt; measurementFAIL báo rõ.
Outcome12/10: AIlabels32/8families frozen before outputs; DeepSeek32calls/0errors,
StrictFA1/16 (cal-020),FR0/16 → **GATE_FAIL**. T116B source-review/freeze và
Cmeasurement complete, tổngquality task vẫnOPEN. Không đổi labels/rubric/ngưỡng
hoặc selective rejudge. Root1991PASS/Ruff/mypy191PASS; next cần duyệt judge-contract
version mới và full-batch+fresh-controls, không tự mởT117/final.
[Receipt](../docs/operations/judge-calibration-t116-20261012.md).

<!-- PLAN-20261010-START -->
<a id="ke-hoach-40-ngay"></a>
## Kế hoạch hiện hành — 40 ngày hoàn thiện AdaptiveRAG (10/10/2026)

### Ưu tiên đã được duyệt12/10 — ADR-0076

Thứ tự hiện hành: **T110E → T116A offline preparation**, T111 reviewer/QC và
T125 outline/evidence ledger song song; không để T109 kéo vô hạn mọi task.
T109 OPEN/defaultOFF, không gỡ dependencies hoặc đổi gate để đóng readiness.

- T110E: consolidate protocol v4 + same50IDs/45grounded, source/scorer/profile
  audit và approval checklist; freeze vào folder mới, giữ v1/v2/v3. Technical
  preparation có thể complete; full user review/live gate tách riêng.
- T116A: typed preparation API + CLI offline + tests, prepare blinded judge
  input/review sheet/manifest. Người rà xác nhận source/reference và ba score;
  thresholds cần chốt trước outputs, không gọi DeepSeek từ approval này.
- T109 research timebox: tối đa hai ngày làm việc, bắt đầu khi vào R1; một
  hypothesis scope/obligations tách entailment. R1 spec/go-no-go trước code,
  R2 independent RED/implementation, R3 frozen controls/source audit rồi mới
  full workflow. Không sweep prompt/model, hết timebox/gateFAIL thì dừng hướng.
- T111: user authoring/approval, hỗ trợ QC không tự promote; T125 viết phương
  pháp và giới hạn với evidence ledger, không tự viết kết quả chưa có.

Lượt bắt đầu12/10 thực hiện T110E và T116A; research T109 chưa bắt đầu clock
hoặc gọi thêm model. T117/final experiments vẫn chặn cho tới đủ gate.

**Complete offline12/10:** T110E v4 freeze/loader + same sample/profile/scorer
v3; T116A typed prep/CLI/review packet7items/2families pending; T125A outline/
evidence ledger. Prep13PASS/eval320PASS/root1947PASS/1warning/Ruff/mypy47PASS,
hash mutation caught/restore. No network/env/data/scorer changes.
User đã duyệt protocol v4 units/budget/statistics và pilot32/8families/tolerance
strictFA0/16, strictFR≤2/16,0errors. Approval hash-bound riêng, T110complete;
T116B human labels/reference/source freeze và calibration vẫn mở, không judge
live/T117. Machine frozen manifest PENDING_REVIEW giữ nguyên lịch sử.
[Receipt và bước tiếp](../docs/operations/evaluation-foundations-20261012.md).

[Protocol approval](../docs/evaluation/empiriolabs-development-protocol-v4-approval.md),
[pilot32 design/tolerance](../docs/evaluation/judge-calibration-pilot32-v1.md).

**T116B1 COMPLETE12/10:** frozen metadata family plan8topics (2direct,
2comparison,4scenario), curated diagnostic not random held-out. A: source/PDF
review, B:4authored variants/family + independent proposed axis labels,
C: generic builder/QC/packet/hashes/test verification. No runtime legal hardcode,
gold edits, judge network, or automatic human approval. B2 remains user review.
Prepared32variants/8families/16+16 proposed Strict; visual13canonicalpages,
review-sheet32PENDING/all scores null. Eval335PASS/root1962PASS/1warning,
Ruff/mypy48PASS/balance mutation caught. [B1 receipt/review links](../docs/operations/judge-calibration-pilot32-preparation-20261012.md).


**Trạng thái:** IMPLEMENTING; T106–T108 đã kiểm offline, user báo API hoạt động;
T110 đã freeze/user-approved v4, T116A prep/CLI offline và T125A ledger đã có;
T112 diagnostics, T113 arithmetic và T114 clarification đã kiểm offline.
T109A có live role-schema receipt nhưng T109/C1 readiness chưa đạt;
T116B/C human/source calibration và T117/final chưa mở.
Phạm vi/provider đã được người dùng xác nhận; lựa chọn thí nghiệm và promotion
phải qua các checkpoint dưới đây. [ADR-0063](../docs/decisions/0063-empiriolabs-small-model-evaluation-scope.md)
là quyết định mới nhất; [todo](todo.md#dot-40-ngay) là nơi theo dõi task.

T113 đã tái hiện/sửa chặn nhầm lookup và GPA có sẵn, giữ exact arithmetic và
semantic checks; root1341PASS, chưa có metric live mới.
[Receipt](../docs/operations/calculation-guards-20261010.md).
T114 sửa shortcut cá nhân, prompt grounded review và không nhận fact tự điền;
giữ schema sáu slot, hai route/corpus/index. Workflow371PASS, root1374PASS,
Ruff/mypyPASS; chưa có metric live mới.
[Receipt và giới hạn](../docs/operations/clarification-guards-20261010.md).
T115B/C và T110D common heading đã kiểm offline. T109B đã đo có defects; T109C
shared fixes đã kiểm offline; live T109C v1/v2 có defects, contract fixes
root1523PASS/Ruff/mypy185PASS. Tiếp theo T109C3 xử lý blockers, rồi T116 sau các
approval gates; chưa chạy T117.
[Receipt T109C](../docs/operations/workflow-live-confirmation-20261011.md).

### Mục tiêu và ranh giới

**T109 xuyên suốt, user yêu cầu12/10 (ADR-0075):** B5 được triển khai trong scope
hiện có: independent RED → correction field/bounds + prompt target entailment/
FACT → full offline/common parity → freeze exact8controls mới, cap40 → source
audit → chỉ khi gate đạt mới full workflows + web/API/SSE, cap40/batch. Không
đợi duyệt từng sửa chữa, không đổi model/gates/gold/default hoặc tuning từng ca.
Nếu full gate tiếp tục thất bại, báo không hoàn tất được T109 dưới contract
hiện tại; giữ mọi lỗi, không đóng task bằng measurement complete.

**Kết quả lượt xuyên suốt12/10:** B5 code/measurement xong; gate chưa đạt.
Offline correction RED8FAIL/4PASS→12PASS/mutation7FAIL, focused827PASS,
root1934PASS/1warning/Ruff/mypy187PASS. Live14requests/60271tokens:2local false positives,1case
output failure/3NOT_RUN; source audit toàn14calls xong. Lỗi là bỏ/thêm sai
tiền đề hoặc đổi initial/final scope, không HTTP400/nhãn dài. Không tiếp tuning
vụn/đổi model/nới gate, không G4 hoặc promote; T109/C1 vẫn OPEN.
[Báo cáo nguyên nhân và giới hạn](../docs/operations/t109-integrated-completion-20261012.md).


**T109G3B — contract đã được user duyệt12/10 (ADR-0073):** B1 catalog RULE/FACT,
typed compact review và verifier opt-in sau independent RED; B2 runtime/common
baseline parity, mutation/root/Ruff/mypy; B3 freeze7G3controls + synthetic
permission/assumption, live tối đa40calls và source audit. Giữ defaultOFF,
legacy/schema/gold/scorer/model. Chỉ sau B3 gate đạt mới G4 full workflow/web-SSE.
Mỗi slice có acceptance trong todo; không gộp schema PASS với legal readiness.

B1/B2 đã kiểm12/10: focused792PASS/root1899PASS/Ruff/mypy187PASS/mutation caught.
B3 frozen8controls bị HTTP400 ở ca đầu,7NOT_RUN; distinct transport controls
thu hẹp contains/uniqueItems unsupported trên schemas đã thử. Tổng10requests,
không grounded legal review hoàn tất; G3B NOT_PASSED/G4 SKIPPED/T109 OPEN.
Không tự giảm wire constraints đã duyệt. Next contract proposal:
[generation grammar tương thích + full server acceptance](../docs/specs/t109g3b-schema-transport-compatibility-v1.md),
user duyệt12/10 theo ADR-0074: independent RED → grammar subset/full acceptance
→ focused/parity/root/Ruff/mypy → freeze8controls/live/source audit.
ADR-0074 đã triển khai/kiểm: independent RED21FAIL/1PASS → 22PASS, focused814PASS,
root1921PASS/1warning/Ruff/mypy187PASS; acceptance-bypass mutation caught.
Frozen v2 live14requests/59342tokens đã hết HTTP400, nhưng hai local PASS sai,
một PROVIDER_OUTPUT_ERROR sau hai attempts/claim và ba NOT_RUN. Every-local
source audit hoàn tất, G3B NOT_PASSED/G4 SKIPPED/T109 OPEN/defaultOFF.
Tổng24/40requests gồm v1/diagnostics; phần16 chưa dùng không tự dành cho tuning.
Next B5: phân tích/duyệt contract target-claim entailment, caller FACT vs derived
premise và concise correction; không nới gates hoặc hardcode theo controls.
[Receipt v2](../docs/operations/t109-premise-grammar-confirmation-20261012.md).
[Receipt](../docs/operations/t109-premise-bound-review-20261012.md).

**T109G — source-first reasoned local review (11/10), ADR-0072:** G1 independent
RED và verifier opt-in (source-first input/output, lý do cho local FAIL flags,
giữ source scope/two-attempt cap); G2 runtime/common baseline parity và root/
Ruff/mypy; G3 freeze fixed-context positive/negative live controls; G4 chỉ khi
controls đạt mới full workflows/web-SSE. Không đổi default/gold/scorer/thinking
hoặc tự dùng holistic PASS cứu local FAIL. Source nomination/clarification vẫn
phải qua acceptance riêng, không đóng T109 chỉ bằng contract/schema PASS.

G1/G2 đã kiểm (root1830PASS/Ruff/mypy186PASS). G3 đo12calls/34413tokens qua
ba phiên giữ nguyên7inputs, giữ failures: lookup đã đúng, holistic chặn ngoại lệ
bị bỏ, nhưng mixed-boundary control vẫn output error/raw missing-premise lỗi;
bốn controls NOT_RUN. G3 NOT_PASSED/G4 SKIPPED, default OFF. G3B kế tiếp là
contract/source-premise obligations và output nhỏ hơn, RED/parity trước live;
không tiếp prompt/schema tuning để chọn output đẹp hoặc tự promote/T116/T117.
[Receipt](../docs/operations/t109-source-first-verification-20261011.md).

**T109F — holistic repair audit (11/10), lát T109C3-C:** theo ADR-0071,
F1 independent RED → sửa isolated verifier bỏ qua holistic khi local FAIL,
giữ local verdicts và source-bound private warnings; bounds/integration/mutation/
Ruff/mypy/root. F2 freeze fixed-context non-thinking EmpirioLabs diagnostic,
source review và đo cost/latency trước quyết định full workflow. Legacy/default
web không đổi; không nới gate, sửa gold/scorer hoặc bật thinking. Các lỗi semantic
và clarification không được coi là đã sửa bằng orchestration patch này.

F1/F2 diagnostic complete: workflow662/root1782PASS, Ruff/mypy186PASS;
live3audit calls/17897tokens khôi phục warning47(7) nhưng không chữa local
false-rejection. Chưa live repair/full workflow hoặc promote. Tiếp rule-local
positive/negative controls và prompt/flag consistency trước đo workflow mới.
[Receipt](../docs/operations/t109-holistic-repair-audit-20261011.md).

**T109E — source backfill, tiếp nối T109D11/10:** triển khai lát T109C3-B theo
ADR-0070. E1 independent synthetic RED cho nominated-source loss/unused global
budget; E2 opt-in server backfill whole units, không tăng quota/budget/calls,
runtime development-only; E3 exact saved-selection replay + integration/mutation/
Ruff/mypy/root; E4 freeze bounded non-thinking live controls, source audit và
ghi cả failures. Giữ web/default legacy, không đổi generator/verifier/gold/scorer.
Claim semantics và full readiness là gate riêng; không tiếp tục bật thinking.

**T109D — user-approved bounded thinking diagnostic (11/10):** theo ADR-0069,
1) test trước cho opt-in DEEP-only, budget1024 và strict final JSON/usage;
2) triển khai adapter/factory tối thiểu, default OFF, giữ roles khác và judge;
3) freeze paired saved-input controls (generation/đúng/sai/ngưỡng/citation gần
chủ đề/thiếu tiền đề), tối đa16calls, không whole-case retry hoặc expected answer
trong prompt; 4) source review, latency/tokens và giữ failures trong receipt.
Chỉ sau diagnostic có lợi mới full workflow confirmation; không tự promote
web/baselines hoặc đóng T109/C1. Không đổi retrieval/corpus/gold/scorer/.env.

Receipt11/10: initial16calls + corrected citation-fixture2calls,73269tokens.
Thinking sửa một số inputs nhưng chưa đạt negative/error gates; giữ default OFF,
không full-workflow promotion. Source-loss và atomic rule-review vẫn là blockers
T109C3-B/C. [Kết quả/giới hạn](../docs/operations/t109-bounded-thinking-20261011.md).

**T109 completion 11/10:** triển khai B theo ADR-0066 (selector theo văn bản,
quote/ownership/byte validation, hai attempts), C rule/fact/source controls,
rồi chạy lại frozen workflows và web/SSE. Mỗi lát phải test RED trước code;
không sửa gold/scorer, không bỏ ca lỗi hoặc đóng checkpoint khi control chưa đạt.

**T109 implementation/measurement update 11/10:** ADR-0066–0068 đã có opt-in
source selection, ID/index witnesses, scan, isolated review và private feedback;
common generator/verifier contracts dùng chung native baselines. Live v3–v6
vẫn không đạt semantic controls, nên không promote/default-on hoặc đóng T109/C1.
Sửa focus/Hybrid packing trước pending clarification có RED controls; v7 chỉ
xác nhận clarification boundary (4calls/19389tokens). Không coi đây là full
workflow confirmation. Rút prompt/đổi thứ tự JSON đã thử riêng, chưa đạt.
Next gate: chọn thử nghiệm cơ chế có giới hạn để xử lý thiếu tiền đề/ngoại lệ và
false-abstention, rồi confirm mọi controls và web; không tiếp tục prompt tuning
không đo, không tự bật thinking/đổi model hoặc nới scoring/release gates.
[Receipt v3–v7](../docs/operations/t109-source-review-20261011.md).

**Live authorization 11/10:** user cho phép các lượt EmpirioLabs cần thiết trong
kế hoạch, không cần xin lại theo chi phí. T109C freeze trước hai batch serial:
ba ca lỗi cũ và bốn controls/biến thể mới, tối đa40 inference mỗi batch theo
runtime smoke hiện có. Không retry toàn case, không forced route/reference answer;
giữ journal, private runs, source/input/config hashes và failures. Đây không phải
benchmark held-out; không tự gọi DeepSeek judge, Modal hoặc đóng human/gold gates.

T109C live v1 tái hiện defects. Lát sửa tiếp có test RED trước code: phân loại
documentCoverage sai liên kết là schema (không syntax); grounded clarification
correction tối đa2 lần, giữ input/quote validation và audit; holistic covered=true
phải có citation liên kết nguồn, cho phép exact source overlap để không ép dẫn
trùng. Không ép relevant theo keyword, không sửa retrieval/scorer/gold; ghi cả
falsePASS còn lại và không coi gate này là chứng minh pháp lý.

T109C v1/v2 đã đo: tổng88inference/1179752token gồm diagnostics; contract fix
root1523PASS nhưng readiness vẫn NOT_PASSED. V2 chặn một kết luận sai, cải thiện
loại clarification nhưng còn output error, false-abstention và falsePASS khác.
T109C3 xử lý các blockers bằng source-aware selection, server-owned bookkeeping
và rule/fact/source review sau contract + test RED; không tự promote isolation
diagnostic đã thất bại. Không đổi method/model/scorer hoặc vượt T116/T117 gates.
Triển khai theo lát: A đã kiểm opt-in coverage declarations không claimIndices, derive
links sau canonical citation validation (ADR-0065), unit RED→GREEN rồi fixed-input
live; default web giữ legacy. B audit/fix selected-source loss, C kiểm rule/fact/
source và assumptions trên positive/negative controls, rồi mới toàn-workflow
confirmation/promotion chung mọi methods. Không gộp A PASS với readiness PASS.
A live2calls/63429tokens accepted schema nhưng vẫn draft defects; exact replay
2Hybrid contexts chỉ rõ nguồn rơi tại byte-budget selector, có Điều21/2022 rank3.
Tiếp theo B source-aware selection và C semantic/assumptions controls; chưa
promote vào web. [Receipt](../docs/operations/t109c3-coverage-and-selection-20261011.md).
[Live receipt](../docs/operations/workflow-live-confirmation-20261011.md).

T109C-A: diagnostic + correction output alignment trước thay semantic policy.
Giữ parser strict, output API tương thích, tối đa2attempts mặc định, question/
evidence unchanged. Phân biệt syntax, schema và thứ tự/ID sections; feedback
chỉ caller-owned IDs/static reason/safe field paths. Test generic Q1–Q4 gồm
duplicate/missing/reordered/valid, không phụ thuộc candidate hoặc đáp án.
Không tự bật grammar keyword chưa verify provider. A/B/C đều đã có tests offline;
không suy raw output đã mất hoặc dùng tests làm accuracy của model thật.

T109C-B: record nội bộ đầy đủ trước thay policy; review pending/resolved và source
quotes sống qua failure, không public API. B2 chỉ sửa mâu thuẫn trong prompt:
phân nhánh có điều kiện không tự thay kết luận cá nhân còn thiếu dữ kiện quyết
định; vẫn release cho lookup/các khả năng người dùng hỏi hoặc fact đã đủ quyết
định. Dùng cùng policy ở pre/post clarification, không thêm slot/keyword rule,
không extra inference. Test contract prompt và positive/negative fixtures không
chứng minh Qwen hết sai; T109 readiness cần lượt live mới, giữ receipt T109B cũ.

T109C-C đã tái hiện/đóng trigger gap: một claim/một document còn evidence chưa
dẫn vẫn qua holistic audit; relevant + uncovered mới FAIL, repair dùng cơ chế
cũ. Empty-draft, single-cited-source và semantic FAIL giữ boundary. Có thể thêm
calls, tối đa hai schema attempts/audit và hai semantic repairs như trước.
Chưa đo time/token/semantic quality mới; audit không bảo đảm legal correctness.

T109B measurement complete with defects:36/40calls,488260tokens; đã kiểm web
Next→API/SSE/citation thật. Không readinessPASS vì structured output error,
clarification sai loại response và verifier falsePASS trên ngoại lệ đã retrieve.
T109C offline diagnostic/reproduction/shared fixes đã kiểm; live confirmation
vẫn trước calibration/comparison, không reset/tiêu hết budget smoke cũ.
[Receipt và deviations](../docs/operations/provider-workflow-web-smoke-20261011.md).

T109B được duyệt tối đa40 inference toàn lượt ngày11/10. Thực hiện test counter
trước, rồi launcher API trung lập dùng public runtime/provider injection; cả
dev HTTP và browser/SSE chia sẻ cùng counter. Journal trước transport, giữ lỗi
trong receipt, không retry cả case hoặc đổi route để đạt PASS. Freeze câu trước
live; không gọi judge/Modal, không mở T117. Ghi thời gian/token và costUNKNOWN
nếu chưa có đơn giá khóa; phân biệt operational PASS với legal correctness.

T109A đã bổ sung role-schema runner/CLI vì basic smoke chỉ kiểm JSON ok.
Dùng agent/prompt/schema thật và căn cứ canonical được cấp rõ, không mock retrieval
để báo quality. Test runner trước, rồi CLI opt-in/immutable sanitized receipt;
cap10 inference kể cả correction nội bộ, dừng tại role lỗi. Offline root1467PASS;
user duyệt live tối đa10calls, đã chạy6roles/6callsPASS,10,440s/9644tokens/reasoning0.
Tiếp theo T109B workflows đa dạng + web/API/SSE cần opt-in giới hạn riêng;
T116 ngưỡng/human review vẫn riêng, chưa mở T117 comparison diện rộng.
[Receipt T109A](../docs/operations/provider-role-smoke-20261011.md).

11/10 user duyệt T110D: đồng nhất tiêu đề/căn cứ cho cả bốn methods, giữ scorer
và đủ cases. Lát A: policy post-retrieval chỉ thêm heading fragment canonical,
test RED→GREEN, không thêm body/index expansion. Lát B: wiring chung trước
clarification/generation, cap36000 gồm heading, giữ raw context/native part IDs.
Lát C: audit toàn kho, pin policy/hash và snapshotv3 mới; giữ v1/v2, không live.
Không coi user duyệt header treatment là duyệt mọi budget/statistical/live gate.

- Kiểm chứng Adaptive vượt B1 Dense, B2 Hybrid và B3 Graph về retrieval và
  LLM-as-a-judge trên cùng Qwen3.5-4B. Hierarchy-only là ablation, không thay B3.
  Không hứa kết quả nghiên cứu; một thí nghiệm âm hoàn chỉnh vẫn được lưu.
- Query-time: EmpirioLabs `qwen3-5-4b`, temperature 0, non-thinking làm mốc;
  DeepSeek-V4.1-Flash `deepseek-flash` qua API chính thức làm judge, temperature 0.
  Không dùng model lớn thay Qwen, không tự bật thinking để cứu riêng Adaptive.
- Modal tiếp tục đóng băng. Không fine-tune/SFT/QLoRA/Base–SFT, không ACD trong
  đợt này. Giữ lịch sử, không xóa code hay đánh dấu task hoãn là hoàn tất.
- Giữ ba PDF canonical, Tree/Graph/Mapping, AITeamVN encoder/index và hai route
  Hybrid/Hierarchy. Không thêm web corpus, graph DB, reranker/model mới hoặc
  workflow nhiều vòng không giới hạn. Lỗi dùng chung được sửa cho tất cả methods.
- Không đọc/in `.env` hay key trong quá trình lập kế hoạch. Live smoke/evaluation
  cần credential do người dùng cấu hình riêng và opt-in rõ trước chi phí; không
  coi yêu cầu lập kế hoạch là cho phép chạy toàn bộ thí nghiệm trả phí.

### Bằng chứng xuất phát và giả thuyết cần kiểm chứng

[T104](../docs/operations/full-answer-stratified50-20261008.md): Hybrid,
Hierarchy và Adaptive đều Strict 30/45, mỗi method có 5/50 workflow errors.
Tập đã dùng phát triển, judge có false positive, không là held-out human gold.
[T97](../docs/operations/gold300-last100-retrieval-20261006.md): trên87grounded,
Hybrid Recall@5 95,40%, Adaptive89,85%; final-context recall lần lượt98,85%/100%.
Top5 các nhánh không cùng lượng text; phải công bố giới hạn, không đổi unit để
che kết quả. Chưa có mốc so sánh tương đương trên EmpirioLabs.

- H1: sửa arithmetic/clarification/output-contract giúp giảm lỗi pipeline chung.
  Kiểm bằng regression và paired fresh run; không gọi đó là đóng góp riêng Adaptive.
- H2: bỏ lặp và tổ chức evidence theo các ý hỏi giúp Qwen sử dụng đúng nguồn hơn.
  Thử fixed-context trước; giữ text/provenance và đo cả trước/sau verifier.
- H3: Hierarchy lấy điểm xuất phát lexical/dense rồi mở rộng qua quan hệ có nguồn
  có thể bổ sung căn cứ mà không làm nhiễu thứ hạng quá mức. Phải kiểm tra logic
  hiện có trước để không tái triển khai T100–T103 dưới tên mới.
- H4: router dựa vào nhu cầu nối căn cứ giúp chọn nhánh hữu ích hơn, không chỉ
  nhìn số văn bản, chiều dài câu hoặc số phép tính. Gold chỉ dùng offline chấm.

T98–T103 đang disabled vì kết quả không đạt. Không bật lại verifier T103 làm
gate truy xuất bổ sung, không hạ ngưỡng của thí nghiệm cũ. Chỉ structural coverage
(node/scope/quote/path có thật) được kiểm xác định; nó không chứng minh legal support.

### Thiết kế đích để thử, chưa phải runtime đã có

Question → phân tích/clarification → LLM router → một trong hai route:

- `HYBRID_RAG`: dense + BM25 + RRF; giữ baseline mạnh và ổn định.
- `HIERARCHICAL_RAG`: thí nghiệm điểm xuất phát có nguồn + mở rộng Tree–Graph có
  giới hạn. Không chạy BOTH thường trực; không gộp mọi candidate vào prompt.

Hai route dùng chung evidence serialization, generator, citation/arithmetic và
verifier tại stage so sánh. Thử nghiệm mới opt-in; output lỗi giữ lỗi miền và
trace, không silently thành ABSTENTION. Mọi fallback bounded, có trace và nằm
trong protocol. T119 phải chốt số node/hop/call/budget trước đo; nếu cần thay
kiến trúc ngoài hai nhánh này phải có ADR và người dùng duyệt riêng.

### Lịch dự kiến và checkpoint

Giả định D1=10/10/2026, D40=18/11/2026 (Asia/Saigon); đây là lịch làm việc theo
ước lượng40ngày, chưa coi18/11 là hạn nộp chính thức. Viết luận song song từ D1.

| Mốc | Ngày dự kiến | Task | Đầu ra / quyết định |
|---|---|---|---|
| D1–3 | 10–12/10 | T106–T110 | Contract/provider smoke; protocol development khóa trước score |
| D4–8 | 13–17/10 | T112–T116 | Trace đủ, sửa guard/làm rõ, adapters baseline, judge calibration |
| D9–12 | 18–21/10 | T117 | Mốc API mới + fixed-evidence diagnostic; checkpoint C2 xác định tầng lỗi |
| D13–20 | 22–29/10 | T118–T120 | Thử packaging, một biến thể Hierarchy và router; C3 giữ/bỏ theo dev |
| D21–24 | 30/10–02/11 | T121 | Ablation, khóa code/prompt/config, không thêm kỹ thuật mới |
| D25–30 | 03–08/11 | T122–T124 | Retrieval + answers + independent judge cuối; bản kết quả cho chương thực nghiệm |
| D31–40 | 09–18/11 | T125–T126 | Tái lập, báo cáo, demo, dự phòng lỗi và diễn tập |

T111 đã đóng13/10 bằng xác nhận của user đối với300câu trong phạm vi development;
không lên lịch rà lại. T125 có bản chương phương pháp trước D20 và bản kết quả trước/hết08/11,
không dồn toàn bộ viết luận vào10ngày cuối. Nếu credential/human review chậm,
làm mock tests, phân tích saved traces và viết luận; không tự mở Modal để bù.

### Thứ tự phụ thuộc và điều kiện dừng

- **C1 — T106–T109:** từng role hoạt động với provider mới, không cần Modal;
  lỗi/JSON/truncation test PASS; live opt-in mới được gọi. Smoke không là legal accuracy.
- **C2 — T112–T117, D12:** phân loại đủ từng failure: candidate miss, selection
  miss, áp dụng nguồn sai, verifier false accept/reject, transport/schema failure.
  Dùng nguồn đã rà cho fixed-context diagnostic; labels không vào runtime.
  Nếu câu trả lời vẫn sai với evidence đúng, ưu tiên H2/guard, không cứ xây graph.
- **C3 — T118–T120, D20:** review với người dùng. Chỉ giữ biến thể có delta
  development Recall@5 và Strict không âm so cấu hình trước, ít nhất một chỉ số
  tăng, không phát sinh vi phạm provenance và không tăng workflow errors. Chạy
  fresh confirmation theo cấu hình đã khóa, không chọn best-of từng câu.
  Đây là gate lựa chọn phát triển, không là bằng chứng superiority cuối.
- **C4 — T121, D24:** khóa tối đa một cấu hình mới cho final evaluation. Nếu C3
  không đạt thì dùng bản chung đã sửa + kiến trúc đã kiểm chứng trước đó, ghi rõ
  thí nghiệm âm; không bật T103 hay thêm agent vòng lặp để chạy đua deadline.
  Task thí nghiệm không chạy phải ghi SKIPPED_BY_GATE với lý do, không đánh dấu
  PASS; T121 được tiếp tục trên stable config mà không buộc thử nghiệm âm phải đạt.
- **C5 — T122–T124:** chỉ chạy test cuối sau human gold approval, judge calibration
  và manifest đầy đủ. Thiếu một gate → báo BLOCKED/INCOMPLETE, không gắn nhãn gold
  hoặc kết luận tổng quát hóa. Lưu tất cả attempt, không bỏ câu lỗi khỏi mẫu số.
- **C6 — T125–T126:** bàn giao bản luận, report, reproduction và demo; không phụ
  thuộc adapter fine-tune hoặc kết quả ACD. Mọi superiority claim phải khớp report.

### Protocol đo, tiêu chí thành công và tính công bằng

1. T110 khóa trước outputs: IDs/families, roles, sampling, seed, scorer version,
   budget input/output, timeout/retry, evidence units, stages và quota case types.
   Mặc định giữ scorer2.2/Recall@5 hiện có, không credit node không có visible text.
   Audit chênh lệch unit cả B1/B2/B3/Ours. Nếu cần thêm common-unit view thì version
   protocol trước chạy, áp dụng cho tất cả methods và giữ cả báo cáo gốc; không
   đổi units riêng Adaptive hoặc thay kết quả lịch sử. Không xếp thứ hạng dựa vào
   khác biệt granularity mà không phân tích fixed-budget coverage kèm theo.
2. Retrieval chính: Recall@5; MRR@5 bổ sung; final-context recall và lượng text/
   token báo riêng. Scorer dùng required-claim support alternatives đã duyệt,
   candidate union không tự nhận điểm. Clarification/abstention sai trên grounded
   vẫn nằm trong mẫu số, non-grounded N/A có lý do xác định trước.
3. Answer: Citation/Reasoning/Conclusion và Strict AND. Khóa stage POST_VERIFIER
   cho system comparison với gate chung; PRE_VERIFIER báo riêng để phân lập tác
   dụng verifier. No-answer/error grounded giữ failure; judge failure ghi
   INCOMPLETE, không coi là model sai hay bỏ khỏi eligible IDs.
4. Cùng Qwen4B/EmpirioLabs, prompt/generator, encoder/corpus, evidence budget,
   decoding và judge cho B1/B2/B3/Ours. Không dùng LLM judge chọn output runtime.
   Hierarchy-only là ablation; chi phí planner/router được ghi đầy đủ. Nếu thêm
   common guard vào baseline thì báo đây là retriever-controlled comparison,
   mô tả rõ khác baseline gốc; không đánh đồng hai protocol.
5. Judge chấm saved answers, blind method labels, temperature0, rubric/hash
   cố định; dedupe exact inputs theo ADR-0055. Human calibration trên tập riêng
   trước final test, không sửa rubric theo method thua. Rà mẫu ngẫu nhiên và mẫu
   bất đồng riêng; không coi citation/quote match hay judge PASS là legal truth.
6. Dataset hiện hành là300câu user đã duyệt,268grounded/32behavior, DEVELOPMENT_REUSED
   theo T111/ADR0079; không còn mặc định final150 hoặc thêm vòng authoring300.
   T121 chốt phạm vi kết quả trên300 hiện có hoặc tập độc lập được duyệt riêng.
   Không lấy random split của300đã tune để tuyên bố held-out; nếu thiếu tập mới
   thì báo rõ evaluation chỉ development. Chỉ số/nhãn/eligible sets khóa trước outputs.
7. T121 khóa cấu hình trên dev; T122–T124 chạy mỗi method cùng final IDs, thứ tự
   interleaved/seeded và warm-up policy chung. CI/paired analysis theo question
   family, không coi các biến thể cùng tình huống là độc lập. T110 định trước cách
   xử lý nhiều phép so sánh; báo effect size và CI, không chỉ p-value hay tổng điểm.

**Mức bàn giao ổn:** không còn known blocking regressions chưa xử lý, đầy đủ trace/
manifest, demo chạy, thí nghiệm hợp lệ và phân tích lỗi truy về nguồn.
**Mục tiêu nghiên cứu tốt:** delta Recall@5 và Strict dương so từng baseline;
phân biệt point-estimate win với superiority có độ bất định hỗ trợ. Nếu chỉ một
metric tăng hoặc CI chưa rõ, ghi đúng mức bằng chứng, không đổi mục tiêu sau test.
Mục tiêu dev tham khảo +5điểm% Strict so Hybrid trên provider mới không phải dự
báo hay ngưỡng cho phép bỏ qua suy giảm retrieval; không hứa80–90% accuracy.

### Verification dùng lại, không gọi mạng trong unit test

Chạy từ repo root; dependency chưa có thì xử lý riêng, không để `--offline` âm
thầm trở thành network. Mỗi task chọn suite tương ứng; task code phải thêm test
tái hiện trước sửa, và chạy lint/type của package bị chạm. `tmp/<task>-verify`
là nơi output được ignore, không commit artifact. Không dùng lại basetemp chứa
bằng chứng cần giữ; chọn thư mục mới cho mỗi lần chạy.

- **V-P:** `uv run --locked --offline pytest packages/rag_engine/tests/providers -q -p no:cacheprovider`.
- **V-W:** `uv run --locked --offline pytest packages/rag_engine/tests/workflow -q -p no:cacheprovider`.
- **V-R:** `uv run --locked --offline pytest packages/rag_engine/tests/retrieval -q -p no:cacheprovider`.
- **V-E:** `uv run --locked --offline pytest packages/eval_harness/tests -q -p no:cacheprovider`.
- **V-A:** `uv run --locked --offline pytest packages/query_api/tests -q -p no:cacheprovider`.
- **V-L:** `uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api`;
  `uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src`.
- **V-UI:** trong `apps/web`: `npm run test`, `npm run typecheck`, `npm run lint`,
  `npm run build`, `npm run e2e`; tách fake-server E2E khỏi live demo opt-in.
- **V-DOC:** kiểm link/ID/dependencies/phạm vi/historical hashes và diff. Không
  báo unit/live PASS nếu mới kiểm tài liệu. Lệnh CLI live phải được đối chiếu
  `--help` và mock transport trước chạy, có `--confirm-live-api`, cost/attempt limit.

### Artifact, trách nhiệm và quản lý rủi ro

- Code ở packages hiện có; không business logic trong notebook/script một lần.
  Module/file mới chỉ tạo lúc implementation có contract/test thực sự.
- Raw runs/snapshots ở `tmp/t<id>/<run-id>/`, mỗi run một thư mục và manifest;
  không overwrite T97–T104. Report đã kiểm ở `docs/operations/`, artifact lớn
  được giữ theo manifest ngoài Git. Không tạo placeholder folder ở lượt plan.
- Người dùng: cấu hình key riêng, duyệt chi phí/live run và human gold; agent:
  implementation/test/QC/report. Không gửi key qua chat. Ngân sách chi phí,
  quota/rate limit và hạn nộp chính thức còn phải xác nhận trước các bước liên quan.
- Provider không khóa revision: ghi UNKNOWN, model metadata/thời điểm và chạy
  các method gần nhau; không gán revision tự host cũ cho API mới. Capability
  JSON/thinking/model echo phải test thật, không dựa duy nhất vào quảng cáo.
- Ưu tiên một hypothesis/lần; không tạo thêm vòng rerank/verifier/ACD khi không
  còn đủ thời gian kiểm chứng. T118–T120 không được tự nâng gate thấp hơn sau FAIL.
- Rủi ro dataset/judge là critical path. Bắt đầu T110/T111/T116 sớm; nếu human
  review hoặc judge calibration chưa đạt, hoàn thành code/docs nhưng không
  tuyên bố final benchmark đã hợp lệ. Rà nhãn lỗi phải method-blind, lưu lịch sử.

### Liên kết backlog cũ và trạng thái hoãn

Đây là replan của cùng đề tài, không xóa task đang mở. T106–T126 là thứ tự làm
việc hiện hành. T110/T111/T116/T121–T124 thực hiện các phần còn thiếu của
T50/T50A–D/T52/T54/T58/T59/T59A/T60; chỉ đóng task cũ sau đối chiếu acceptance,
không đánh dấu chúng xong chỉ vì có harness development. T125–T126 nối T55/T55A–C.
T39–T44/T53/M1 và phần Base–SFT của T51 đã hủy theo ADR0097, nhưng
fixed-context diagnostic cho RAG được làm riêng ở T117. Dependency T53 trong
T55 và yêu cầu A/B/C cũ ở E1 không còn chặn bàn giao đợt RAG này theo ADR-0063.

**Đã hoàn tất T112:** private snapshots trước generation/verification/repair,
safe attempt/schema/finish metadata và evaluation persistence; root1303PASS,
RuffPASS, mypy175sourcePASS. [Receipt](../docs/operations/workflow-failure-diagnostics-20261010.md).
Không đọc `.env` hoặc gọi live; không thay answer prompt, retrieval hay gate.

**Lịch sử bước tiếp execution13/10, đã được mốc14/10 thay thế:** T117A/T113B đãcomplete; T117B2enforcement/
review rồi T109H2/T115Dlive. T109H1/v5draft đã chuẩn bị. T110v4 đã được user duyệt,
T115A–C offline xong, T109R1/T116V3 đã dừng với quality chưa đạt. Không dùng
runner Modal lịch sử hoặc profile experimental chưa đạt để tạo comparison mới.

T115 triển khai theo ba lát: A — read-only inventory và native retriever loader;
B — canonical/visible-fragment bridge bảo toàn native chunk; C — common-workflow
runner và fake-provider parity. Checkout baseline nằm ngoài workspace nên không
migrate code hay ghi cache/log ở đó. Audit phải phân biệt cùng ba document với
cùng extraction/chunk boundary; T110C còn cần duyệt unit/corpus trước phép đo.

T115B/C triển khai tiếp: mapping cấu trúc document/segment/Điều/Khoản/Điểm
(phân biệt d/đ), kiểm visible excerpt bằng scorer hiện hành; giữ native text,
chunk ID/rank và source hash. Metric dùng native chunk làm retrieval unit,
canonical node chỉ nhận credit khi text/fragment thật sự hiện diện. T115C dùng
injection context-preparer tùy chọn, giữ production mặc định; runner serial
lưu RAW_BASELINE_CONTEXT riêng COMMON_WORKFLOW, pre/post verifier riêng, không
gọi judge trong bước sinh. Offline fake-provider parity trước live T110C.

T115A hoàn tất offline 11/10: native runtime loader không gọi generator/logger,
encoder/chunk contracts và hashes đã kiểm; [receipt](../docs/operations/baseline-interface-audit-20261011.md).
T115B/C hoàn tất implementation offline 11/10: mapped512/512, visible whole-target
500/512; bảo toàn 12 part và native text/rank, không suy ra legal equivalence.
Runner common-workflow + fake parity4method, PRE/POST judge inputs riêng đã có.
Comparison cố định cùng DEEP non-thinking/max16384, context36000 và khai báo
native top_k100 adaptation; production web vẫn giữ defaults. Focused25PASS,
root1429PASS, V-E/V-A289PASS; Ruff/mypy181PASS;
[receipt](../docs/operations/baseline-common-workflow-20261011.md).
T115 tổng thể/T110C còn review corpus/unit/budget, freeze snapshot mới rồi mới
mở phép đo; T116 judge calibration vẫn chưa chạy. Không promote phương pháp
hoặc dùng điểm cũ/new contract smoke làm bằng chứng vượt baseline.

T110C 11/10: audit UTF-8 unit sizes và source availability toàn kho; tái hiện/sửa
ancestor-visible bridge tổng quát trước freeze v2. Chênh lệch source text/heading
phải ghi trong protocol, không đổi scorer hay gold để làm lợi Adaptive. Snapshot
chỉ khóa kỹ thuật, chưa thay user approval hoặc mở phép đo trả phí.
Technical slice đã xong: bridge ancestor RED→GREEN, unit512/164/726 audit;
freezev2 giữ50câu/45grounded đúng v1. Root1432PASS/Ruff/mypy181PASS.
Còn1/45frozen (3/268development) thiếu title khi chấm full-node dù body có đủ;
giữ sample/scorer và chưa mở quality comparison. Cần user chọn source/annotation
alignment trước live, không dùng metric bookkeeping làm lợi Adaptive.
[Audit/gate](../docs/operations/development-unit-audit-20261011.md),
[protocol v2](../docs/evaluation/empiriolabs-development-protocol-v2.md).

User11/10 yêu cầu sửa riêng pilot-005 sau đối chiếu dữ liệu gốc. Giữ question và
family, bổ sung đúng khoản1–2/authority criteria sau xem PDF scan canonicalpage21;
đồng bộ reference/claims/evidence. Giữ snapshotv1/v2,299record khác và sources
bất biến; hash source mới yêu cầu snapshot mới trước đo. Không sửa runtime/scorer
hoặc tự promote candidate/human review.
<!-- PLAN-20261010-END -->

### T105 [x] — Pause Modal / prevent accidental billable use

- User08/10 yêu cầu dừng vì chi phí; giữ source/cache/Secrets.
- Acceptance/dependency/verify: [plan](modal-pause-plan.md).
- COMPLETE: Qwen/reranker stopped, tasks0/container[]; default-off guards.
- Serving68/full1232 tests PASS; Ruff/mypy131 PASS. [Receipt](../docs/operations/modal-pause-20261008.md).


## T104 — Full answers / random stratified50 (08/10/2026)

MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS; seed20261008, quotas13/10/22/2/3;
150pairs/73judgecalls/0judgefails,15workflowerrors giữ nguyên. Strict cả ba30/45;
source review phát hiệnjudge false positive, chưa chứng minhAdaptive vượtbaseline.
195hash+25protected+ZIP auditPASS; GPU0/0 lúc18:55VN08/10, defaults nguyên.
[Report](../docs/operations/full-answer-stratified50-20261008.md).
[Acceptance/verification](full-answer-stratified50-plan.md).

## T103 — Independent coverage verification (08/10/2026)

COMPLETE / NEGATIVE_VERIFIER_CALIBRATION;48calls/0errors, falseSUPPORTED6/24,
truecomplete22/24. GateFAIL; downstream SKIPPED_BY_VERIFIER_GATE, defaults giữ,
1129tests/184hash auditPASS/GPU0 lúc13:08VN08/10. Không có Recall@5 mới.
[Report](../docs/operations/verified-coverage-20261008.md),
[Plan/gates](verified-coverage-plan.md),
[ADR-0062](../docs/decisions/0062-independent-coverage-verification.md).

## T102 — Span-referenced requirements/support

COMPLETE08/10 / POSITIVE_POINT_ESTIMATE_NOT_PROMOTED; contract IDs/ownership,
saved522/fresh300/audits/1105tests PASS. Adaptive91,19%@5(n87),Hybrid95,40%;
same-trace+1,53pp nhưng CI đi qua0. DefaultDISABLED/GPU0.
[Report](../docs/operations/span-support-20261007.md).
[Acceptance/verification](span-support-plan.md),
[ADR-0060](../docs/decisions/0060-span-referenced-requirement-support.md).

## T101 — Requirement-grounded support (07/10/2026)

COMPLETE / NEGATIVE_FRESH_OPERATIONAL: TDD/runtime/saved522/fresh300/audits,
1.074tests PASS/GPU0.32planner errors; mode defaultDISABLED, gap/answer skipped.
[Plan](requirement-support-plan.md),
[ADR](../docs/decisions/0059-requirement-grounded-support-selection.md).

## T100 — Facet-aware selection (07/10/2026)

COMPLETE / NEGATIVE_SAVED: selector/shared replay triển khai;159 exact
reconstructions,522 paired records. @5 Adaptive/Book giảm2,87điểm%, full giữ
nguyên. Gate FAIL, fresh/gap SKIPPED_BY_GATE; giữ FUSED default.1.050 tests,
hash/canonical audit PASS, hai GPU=0. Không thêm gold lookup/regex vào selector.
[Acceptance](facet-evidence-selection-plan.md), [ADR](../docs/decisions/0058-facet-aware-legal-family-selection.md).

## T99 — Vietnamese reranker và chẩn đoán Recall@5 (07/10/2026)

COMPLETE / NEGATIVE_SAVED. Offline bounds và pinned classifier/saved paired đã
chạy: 522 records, Adaptive @5 giảm, zero fallback/full loss. Fresh/answer/budget
SKIPPED_BY_GATE; DEFAULT DISABLED và T98 off. Không thay gold/index/units để tăng
điểm. 1.036 tests/audit PASS, hai GPU=0. [Plan/verification](vietnamese-reranker-improvement-plan.md).

## T98 — Rerank bằng chứng và bao phủ các ý hỏi (06/10/2026)

COMPLETE / NEGATIVE_FRESH_CONFIRMATION (07/10/2026). Saved A tăng nhẹ, B mới
100×3 qua router giảm @5 Book/Adaptive; full recall giữ nguyên. Audit xác nhận
routes/units/scorer không đổi, giảm từ rerank. Giữ opt-in, DEFAULT DISABLED,
không promote hoặc tuning theo case. GPU=0, 992 tests PASS.
[Acceptance/verification/report](evidence-reranking-plan.md).

## T97 — Retrieval câu 201–300 với ba RAG (06/10/2026)

Snapshot nguyên 100 record từ gold300 v1; 87 grounded chấm scorer 2.2,
13 non-grounded ghi raw retrieval/status riêng, Recall N/A. Giữ production
Adaptive qua router, Book-only và Hybrid-only, không sửa runtime/annotation.
Live Modal đã được yêu cầu; dừng GPU sau chạy. COMPLETE: 300 latest records,
261 scored + 39 N/A; 1 router timeout retry thành công, canonical/hash checks
PASS và final container inventory rỗng. Full recall Book/Adaptive 100%, Hybrid
98,85%; [report](../docs/operations/gold300-last100-retrieval-20261006.md).
[Acceptance/verification](gold300-last100-retrieval-plan.md).

## T96 — Dọn workspace cache/tmp (06/10/2026)

Xóa cache, test fixtures, bản render và helper/env/clone hết dùng; giữ source/
dataset300/corpus/runtime/models và frozen experiment evidence. Metadata trước
xóa, receipt/hash sau xóa, gom locked failures vào folder manual.
[Acceptance/verification](workspace-cleanup-plan.md). COMPLETE_WITH_MANUAL_HANDOFF:
521 mục xóa, khoảng 2,27 GiB; test fixture/audit tmp vào folder manual,
4 Access denied vẫn ở gốc.
238 tests offline/hash/300-schema-reconstruction PASS; [receipt](../docs/operations/workspace-cleanup-20261006.md).

## T95 — Gộp ba candidate thành 300 câu (06/10/2026)

File active duy nhất: `gold-300-candidates-v1.json`, thứ tự/ID 1–200 pilot v2,
201–250 v8, 251–300 v9. Giữ nội dung ngoài caseId; đủ mapping để đối chiếu nguồn.
[Acceptance/verification](benchmark-300-merge-plan.md). COMPLETE: 300 schema/
loader, nội dung ngoài caseId giữ nguyên và 3/3 source hashes tái dựng sau xóa;
153 tests/lint/PowerShell PASS. Ba file riêng đã xóa, lock v8 giữ lịch sử;
không gọi model hoặc tự mở rộng approval.
[Báo cáo](../docs/operations/gold-300-merge-20261006.md).

## T94 — Dọn benchmarks (06/10/2026)

Giữ v2/v8/v9, schema/standards và dependencies đang dùng; lưu nguyên byte
nguồn kết quả cũ/correction/audit vào archive và dọn output hết dùng.
[Acceptance/verification](benchmark-cleanup-plan.md). COMPLETE: 11 active
files, 24 archive history, một schedule chuyển tasks và một output lỗi xóa;
300 schema/loader checks, 175 tests, lint/hash/link/PowerShell PASS. Chỉ đổi
consumer paths, không sửa metric/runtime hoặc gọi Modal.
[Báo cáo](../docs/operations/benchmark-cleanup-20261006.md).

## T93 — Sửa pilot200 theo T92 (06/10/2026)

Sửa 23 ID REPAIR trong phiên bản pilot200 v2 riêng, giữ lịch sử bản đã đo.
[Acceptance/verification](gold-pilot-200-correction-plan.md).
CORRECTION_COMPLETE / PILOT200_V2_HUMAN_REVIEW_PENDING: 200 schema/change
checks PASS; 23 sửa/177 không đổi; 380 evidence entries/367 grounded groups
và 432 protected inputs giữ hash. Không sửa corpus/runtime/scorer, gọi Modal
hoặc tự chuyển approval v8. [Báo cáo](../docs/operations/gold-pilot-200-v2-corrections-20261006.md).

## T92 — Kiểm gold-pilot-200 theo nguồn (06/10/2026)

Đối chiếu đủ 200 candidates với ba Markdown; PDF canonical khi chưa rõ.
[Acceptance/verification](gold-pilot-200-source-review-plan.md). Review nội dung,
claims/nhóm căn cứ, metadata, behavior và overlap/heldout riêng. Không sửa
dataset/runtime/scorer/corpus hoặc gọi Modal. AUDIT_COMPLETE /
NOT_READY_FOR_GOLD_AS_IS / HUMAN_REVIEW_PENDING. 177/200 bản ghi PASS,
23 REPAIR; riêng reference 195 PASS/5 cần làm rõ. 15 trang PDF xác nhận,
416 protected inputs giữ hash; không có điểm RAG mới.
[Báo cáo đủ 200 ID](../docs/operations/gold-pilot-200-source-review-20261006.md).

## T91 — Sửa scenario v6 theo source review (06/10/2026)

Tạo scenario candidate v9 riêng, sửa đủ 50 metadata và những vấn đề nội dung/
nhóm bằng chứng đã xác nhận T90. [Acceptance/verification](gold-scenario-v9-correction-plan.md).
Giữ lịch sử v6 và v8 đã user chốt; không chạy Modal, sửa runtime hoặc đo lại.
CORRECTION_COMPLETE / SCENARIO_V9_HUMAN_REVIEW_PENDING: 50/50 schema/source/
change checks PASS; 9 question/context, 12 answer, 22 claim/support và
14 evidence sửa. V6/v8 và output cũ giữ hash. [Bản sửa/báo cáo](../docs/operations/gold-scenario-v9-corrections-20261006.md).

## T90 — Chốt v8 và review scenario v6 (06/10/2026)

User đã chốt v8 và yêu cầu xóa candidate v7. Ghi quyết định/hash ở manifest
bên ngoài schema candidate; giữ lịch sử T89/T87. Review đủ 50 v6 theo ba bản
Markdown, xác nhận PDF khi chưa rõ; không sửa dataset/runtime hoặc gọi Modal.
[Acceptance và verification](gold-v6-source-review-plan.md).

COMPLETE: v8 user approved/locked và xóa đúng active v7. Review v6 50/50 bằng
40 trang Markdown + 7 trang PDF; 43 đáp án PASS/7 PARTIAL, C1 29 PASS/21 cần
sửa, requestedRegulationYears cần sửa cả 50. Schema/source checks PASS, v6
không đổi và chưa đủ gold nguyên trạng. [Báo cáo](../docs/operations/gold-v6-source-review-20261006.md).

## T89 — Sửa 50 candidate v7 sau đối chiếu PDF (06/10/2026)

Theo yêu cầu người dùng, tạo v8 và change log từng ID trên căn cứ T88;
giữ v7/T87, corpus/runtime/scorer. [Plan/acceptance](gold-v8-correction-plan.md):
sửa nội dung/dữ kiện/claim-support trước, sau đó schema/provenance/coverage
và kiểm đủ 50 case. Không gọi Modal, không tự nhận human approval.

CORRECTION_COMPLETE / HUMAN_REVIEW_PENDING: v8 có 37 grounded/2 clarification/
11 insufficient; 31 câu đổi question/context, 50/50 checks PASS. V7/corpus và
T87 giữ nguyên; không có điểm benchmark v8. [Báo cáo 50 ID](../docs/operations/gold-v8-corrections-20261006.md).

## T87 — Retrieval ba RAG trên gold50-v7 (05/10/2026)

COMPLETE_WITH_DATASET_LIMITATIONS. [Protocol/acceptance](scenario50-v7-retrieval-plan.md): input gốc ở
`D:\KLTN\gen_question\data\gold-50-candidates-v7.json`, copy byte-identical;
chỉ đo 50 × Hybrid/BookRAG/Adaptive production, không generation/judge, không
sửa runtime/gold theo điểm. Audit source/context và dừng Modal sau live run.
150/150 READY, 0 errors/retries; final Book/Adaptive/Hybrid 84%/82%/74%,
Recall@5 54%/58%/69%. Audit 150 records và 172 hashes/snapshots PASS; dataset
schema/provenance issues giữ riêng. GPU đã dừng/inventory `[]`.
[Kết quả](../docs/operations/scenario50-v7-retrieval-20261005.md).

## T86 — Clarification có căn cứ và đo router/retrieval/answer (05/10/2026)

COMPLETE_WITH_LIMITATIONS. [Plan/acceptance](evidence-grounded-clarification-evaluation-plan.md).
Pending clarification sau retrieval, bỏ merged cutoff trước budget; đo 181 + 50
trên ba retrievers và router diagnostic, rồi full answer 50 câu. Tắt GPU sau run.
T86E theo ADR-0055: giữ raw scores, chấm mọi saved judge input khác biệt một lần
trong artifact riêng sau frozen audit/GPU cleanup; không selective rejudge.
Đủ 924 retrieval và 150 full answers; v3 chấm 100 unique inputs, audit PASS.
Strict Book/Adaptive/Hybrid 66%/66%/64%; chưa đủ cơ sở Adaptive vượt trội.
968 tests/Ruff/mypy PASS; Modal container đã dừng. Findings và hướng tiếp theo:
[báo cáo T86](../docs/operations/evidence-grounded-evaluation-20261005.md).

## T85 — Đo scenario-50 v6 (05/10/2026)

[Protocol/verification](scenario-50-retrieval-evaluation-plan.md): chạy 50 câu
qua BookRAG-only, Adaptive router thật và Hybrid-only trên runtime đã sửa T84,
giữ nguyên code/gold và scorer 2.2. Lưu snapshot, audit scores/hashes và dừng
GPU sau live run. COMPLETE_WITH_LIMITATIONS: Book 98,67%, Hybrid 98,00%,
Adaptive 64,67%; 17 clarification, 1 retrieval miss. 150 records/audit PASS,
GPU list `[]`; chưa có claim held-out/answer accuracy.
[Kết quả](../docs/operations/scenario-50-retrieval-20261005.md).

## T84 — Đủ căn cứ trước khi sinh câu trả lời (04/10/2026)

[Plan](evidence-first-adaptive-improvement-plan.md), ADR-0053. Các lát cắt scorer,
clarification/schema và atomic family packing đã qua 865 tests trước generation.
Run live đủ 181 mỗi variant, protocol 2.2: Book 98,73%, Adaptive 97,91%, Hybrid
94,77% final recall; audit 543 scores/hashes/context khớp. Adaptive qua router
thật 114 Hybrid/67 Book, không oracle chọn nhánh. Generation document coverage
đã áp dụng sau benchmark: **884 tests**, Ruff/mypy PASS, 4/4 answer smoke
ANSWER/verifier PASS; đã sửa thêm order/bounds của coverage indices. GPU dừng
graceful, list `[]`. T84 COMPLETE_WITH_LIMITATIONS. Đây là pilot development,
chưa là held-out/answer accuracy/Graph comparison. 6 câu Adaptive chưa đủ nhóm;
facet sufficiency/escalation là hướng tiếp theo trong
[báo cáo](../docs/operations/evidence-first-adaptive-improvement-20261004.md).

## T83 — Paired retrieval BookRAG-only và Adaptive (04/10/2026)

Theo xác nhận người dùng, điểm hệ thống phải đo Adaptive: clarification → router
→ Hybrid/BookRAG theo route thực tế → escalation/selection → scoring context
cuối. Không ép nhánh hoặc ghép kết quả tốt hơn. Bảng T82 chỉ là Hybrid ablation,
không phải điểm BookRAG hay toàn hệ thống. [Protocol/acceptance](router-aware-retrieval-evaluation-plan.md)
đã khóa. Theo yêu cầu mới, đã chạy cùng 181 grounded candidates bằng BookRAG-only
với planner thật và Adaptive qua router production, dừng trước generation/verifier.
181/181 mỗi biến thể, 0 provider errors; 800 tests + Ruff/mypy PASS. BookRAG
Recall@5/finalContextRecall 0,585313/0,950967; Adaptive 0,749908/0,928407.
Adaptive: 112 Hybrid, 64 BookRAG, 5 clarification score 0; 0 escalation.
Hashes và toàn bộ 362 saved scores được tính lại/kiểm khớp. 19 behavior cases
không chạy theo yêu cầu. [Báo cáo](../docs/operations/retrieval-comparison-20261004.md).

Audit chênh lệch với Hybrid-only đã hoàn tất offline: wrapper coverage T83 có
false negatives và budget 36.000 không cùng accounting giữa hai nhánh. Chấm
cùng coverage T82, Adaptive finalContextRecall **0,936694**, BookRAG 0,950967,
Hybrid 0,947744; Recall@5/MRR@5 không đổi. Không sửa runtime/scorer, không gọi
GPU mới. [Nguyên nhân và đề xuất theo thứ tự](../docs/operations/retrieval-hybrid-gap-diagnosis-20261004.md).

## T82 — Sửa query và hiệu quả context (04/10/2026)

[Plan/acceptance](query-evidence-efficiency-plan.md), ADR-0052. Tái hiện trước sửa
hai câu context rỗng đều ANSWER trong một lần; không suy lỗi luôn tái hiện.
Sửa schema role/verifier correction, grade clarification, literal conversion
context, citation-pair/anchor guards và usage per-call. Thử nghiệm excerpt span
đã rút lại vì C+ dẫn sai nguồn. Candidate/index/corpus/model giữ nguyên.
875 tests + web 13 E2E PASS; hai câu gốc và C+ live đạt. B+ 30.585 total tokens,
max prompt 16.865, 6 selected/4 calls. Paired Hybrid 181 grounded recall không
đổi, không claim baseline winner; GPU về zero. T82 hoàn tất phạm vi sửa lỗi với
giới hạn tại [báo cáo](../docs/operations/query-evidence-efficiency-20261004.md).

## T81 — Modal L4 FP8 (03/10/2026)

[Plan/acceptance](modal-qwen-plan.md): Qwen3.5-4B pinned, online FP8/BF16-KV,
native total 262144, remote-v1 wrapper và thin Modal deployment. Code/test offline
đã có; live gates đang chờ setup Modal. Theo xác nhận 03/10/2026, ACD/QLoRA
chưa cần động đến. Plan bổ sung context riêng từng role, evidence tạm RAM local,
test isolation T81A đã đạt offline (7 case mới, focused 308 PASS), SDK lâu dài
1.6.0 dưới `apps/modal_qwen/.venv/` đã cài và kiểm deployment import. Kiểm Modal
read-only ban đầu trả `Token missing`. Cập nhật: login/Secret đã đạt, token local
mã hóa Windows DPAPI và ignored; Billing/image/deploy/L4 READY/provider smoke đạt.
Endpoint trong runbook. Full-native 120s/140s timeout; engine-only 127,008s chưa
bao gồm preflight. Host 300s + bounded same-origin Modal 303 GET result đã có
regression tests và live full-native PASS: 262016+128, 381,437s gồm cold start,
một POST + một GET. Service disconnect/recovery và launcher Smoke/API đạt;
workflow quality chưa đạt (`CLAIM_COUNT_MISMATCH`, `PROVIDER_OUTPUT_ERROR`).
Không đổi GPU/precision/context hoặc hạ guard; T81 giữ mở cho các gate này.
Không dùng mock tests chứng minh GPU fit/quality; workflow-wide deadline còn mở.

## T80 — Ngừng host cũ trước khi chuyển nền tảng (03/10/2026)

Theo [ADR-0050](../docs/decisions/0050-retire-colab-host-before-modal.md), thực hiện
[plan dọn host](retire-colab-host-plan.md). Gỡ code/config/test host cũ, giữ client
remote và Adaptive; chuyển lịch sử T79/H1–H6 vào [archive](../docs/archive/colab/plan-history.md).
Các live gates nền tảng cũ bị hủy theo yêu cầu, không đánh dấu đã đạt.
T81 tiếp tục trong plan riêng ở trên; quality/latency, workflow deadline vẫn
cần acceptance và live verification cho host mới. Không sửa `.env` hoặc gọi mạng.
T80 hoàn tất: focused 265/full 795 PASS, Ruff/scoped format/mypy 152 files PASS;
residual scan 319 code/config files PASS, artifact đã gom một folder tự xóa.
Xem [báo cáo verification](../docs/operations/colab-retirement-20261003.md).

## T78I — Làm rõ router theo quan hệ bằng chứng, bảo toàn requested scope

Ngày 02/10/2026; tiếp nối T78 theo review đã được người thực hiện yêu cầu triển khai.
Không thay retrieval, corpus/gold, model, public response schema hoặc verifier.

1. **Scope (RED/GREEN):** tách văn bản được yêu cầu tra cứu khỏi cohort/applicability.
   Văn bản nêu rõ trong câu hỏi không bị context/cohort làm mất; không coi năm
   cohort/nhập học là năm quy chế trong danh sách so sánh. Phân tích lại normalized
   context phải giữ nguyên scope. Test cùng câu qua clarification/router/retrieval.
2. **Prompt:** định nghĩa independent lookup so với dependent evidence/multi-hop;
   phân biệt arithmetic một công thức với lựa chọn công thức/ngoại lệ nhiều bước.
   Tình huống cá nhân, nhiều câu, nhiều văn bản không tự quyết định route. Giữ JSON
   route/confidence/reason, fallback 0.6 và temperature=0/non-thinking; không thêm
   classifier từ khóa, ví dụ gold hoặc gọi model thêm trong runtime.
3. **Contract/docs:** đồng bộ intent/spec/README/ADR, bỏ policy hiện hành mặc định
   comparison → Hierarchy và fallback BOTH. Test prompt contract chỉ kiểm cấu trúc,
   không được gọi là độ chính xác LLM. Live development acceptance vẫn ở T78G.

Verification: focused scope/router/dispatch/route-pilot tests (RED trước GREEN),
full `uv run --locked --offline pytest -q --basetemp=tmp/t78i-full -p no:cacheprovider`,
Ruff `packages apps/api`, strict mypy Python 3.12; review diff/no secrets.
Không đọc `.env`, gọi API, đổi data/model hoặc push/merge release trong lát này.
Hoàn tất implementation/offline verification: 745 test PASS, Ruff PASS, strict
mypy PASS 150 source file; RED 10 failure trước fix. Chi tiết tại
[T78I verification](../docs/operations/router-scope-refinement-20261002.md).
Live model classification vẫn mở ở T78G; không suy ra accuracy từ fake tests.

## T78 — Khôi phục Adaptive RAG: LLM router + Hybrid + Hierarchy/BookRAG

Ngày: 02/10/2026. **Yêu cầu đích đã được người thực hiện xác nhận lại.**
Tiếp nối/điều chỉnh T72/T76, không xóa hoặc đóng backlog nghiên cứu/benchmark khác.
**Cập nhật triển khai:** A–F đã thực hiện, core hai nhánh đã verification offline
và startup/smoke local; full 733 tests PASS. G live route acceptance/rerank ablation
và H cleanup lịch sử còn mở, không gọi LLM thật hoặc xóa cache trong lát này.

### Hiện trạng và phạm vi

Trước T78, runtime theo ADR-0042 chỉ có BookRAG, router ép mọi grounded question sang
Hierarchy. Hybrid code còn ở namespace evaluation; index AITeamVN flat còn
`standard-v1-3`. [Biên bản rà flow](../docs/status/adaptive-routing-flow-review-20261002.md)
ghi bằng chứng theo file và verification 7 test + bundle PASS.

BookRAG phải là implementation của **nhánh Hierarchy**, không thay cả Adaptive.
Giữ corpus, Tree/Graph/Mapping, citation verifier, QLoRA offline và LLM provider
hiện tại. Chưa triển khai host GPU remote, chưa sửa baseline repo ngoài workspace, chưa push
release mới. Không tune bằng 200 candidate/gold hoặc benchmark đã khóa.

### Flow đích

```text
Question + context → scope/clarification → LLM router (JSON, temperature=0)
  ├─ HYBRID_RAG → dense AITeamVN + BM25 → RRF → selected evidence
  ├─ HIERARCHICAL_RAG → BookRAG planner/graph/tree → selected evidence
  └─ GENERAL_LLM → từ chối ngoài phạm vi, không gọi model sinh
Hai nhánh grounded → shared generator → shared verifier → answer/repair/abstain
```

Router phải chọn theo **nhu cầu xử lý**, tách khỏi document scope:

- Tra cứu/list/so sánh quy định trực tiếp có thể chọn Hybrid, kể cả cả ba quy chế.
- Áp dụng nhiều điều kiện, ngoại lệ, dẫn chiếu hoặc tính toán nhiều bước vào tình
  huống chọn Hierarchy. Không dùng riêng độ dài, số quy chế, số vế hỏi, số có trong
  câu hoặc từ khóa `so sánh` để ép route.
- JSON sai/độ tin cậy thấp dùng fallback Hierarchy có trace; không ghi đè output
  Hybrid hợp lệ. Hybrid thiếu evidence/coverage có thể nâng **một lần** sang
  Hierarchy, ghi initial/final route và lý do. Generation/format/provider failure
  không được mặc định coi là retrieval failure. Không chạy BOTH thường trực.
- Phạm vi document/cohort vẫn do scope analysis ràng buộc; router/planner không
  được tự thu hẹp nguồn hoặc gán khóa nhập học không được người dùng cung cấp.

### Các lát triển khai có dependency

1. **T78A — Contract/ADR:** tạo ADR-0043 supersede riêng single-retriever policy
   của ADR-0042; đồng bộ Intent, Specification, status và root AGENTS. Phân biệt
   target được chấp thuận với runtime chưa migrate. Acceptance: hai grounded
   routes, scope độc lập routing, fallback/repair giới hạn được ghi rõ.
   Verify: đối chiếu contract/doc links; không đổi corpus, metric hay QLoRA.
2. **T78B — Hybrid core:** promote logic dense/BM25/RRF vào
   `edu_law_rag.retrieval.hybrid`, có tên `HybridRetriever`; baseline dùng adapter
   gọi cùng core, không copy logic và không import ngược eval từ runtime. Verify
   fixture thật Qdrant: document filtering, fusion/dedup, provenance/covered IDs;
   test offline RED trước GREEN. Giữ index AITeamVN v1.3 nếu hash/count hợp lệ;
   không cần embed lại chỉ vì đổi tên nhánh. Phụ thuộc A.
3. **T78C — LLM router:** prompt tiếng Việt/typed JSON chọn ba route hiện có;
   bỏ multi-document bypass ép Hierarchy và bỏ coercion mọi grounded label.
   Verify fake-provider tests: direct/list/compare → Hybrid; tình huống cần
   nhiều tiền đề → Hierarchy; invalid/low confidence → fallback; outside-domain;
   paraphrase/adversarial input và scope preservation. Không hardcode câu/Điều.
   Phụ thuộc A.
4. **T78D — Dispatch/sources:** runtime khởi tạo cả hai retriever; engine dispatch
   theo route, không dùng một retriever cố định. Dùng chung pinned encoder nếu
   contract khớp; serialize encoder access/worker thread để không nhân đôi model
   hoặc block event loop. SourceResolver phải đúng text/page cho cả Điều aggregate
   của Hybrid và leaf evidence BookRAG; không mở rộng source ngầm để chứng minh
   claim. Verify branch-specific fake retrieval + aggregate/leaf citation fixtures
   và runtime resource close. Phụ thuộc B,C.
5. **T78E — Coverage/escalation:** giữ coverage từng document, điều kiện/ngoại lệ
   và final-visible evidence audit. Hybrid retrieval chọn context cân bằng nguồn;
   cap là cấu hình có trace, không dùng 4/12 item tùy ý để che thiếu căn cứ.
   Escalation một lần chỉ khi thiếu retrieval support được nhận diện; semantic
   verifier vẫn fail-closed, repair tối đa hai lượt như code hiện tại. Verify thiếu
   một document, thiếu một vế, retrieval rỗng, semantic failure không đồng nghĩa
   thiếu retrieval và không loop. Phụ thuộc D.
6. **T78F — API/web/eval:** hiện đúng route chạy, original/final route và lý do
   escalation trong trace; enum/schema giữ tương thích API hiện có khi có thể.
   Thay test single-retriever policy bằng test Adaptive thật; test router online
   không chỉ import legacy router. Verify API unit + browser E2E với cả hai nhánh;
   renderer/citation/abstention không đổi chất lượng gate. Phụ thuộc E.
7. **T78G — Acceptance/rerank:** kiểm hai nhánh với câu development mới/paraphrase
   theo policy, không tối ưu để khớp output gold. Lưu route/retrieval final context/
   citation/latency/token; đánh giá retrieval và answer tách biệt. Ban đầu giữ RRF
   không cross-encoder mới; chỉ bật rerank nếu matched development ablation cho
   thấy lợi ích đủ rõ và đáp ứng latency/VRAM. Không tự tải model/đổi dependency
   lớn trong audit này. Chưa có ablation thì ghi deferred, không gọi là đã tối ưu.
   Phụ thuộc F.
8. **T78H — Cleanup sau verification:** kiểm mọi consumer cũ, lưu manifest/hash
   và lineage báo cáo; chỉ dọn vector/model cache cũ đã xác định không còn consumer.
   Không xóa v1.3/BookRAG mới, BM25 cache, source corpus, gold hay model QLoRA.
   Resolve exact paths, tránh reparse point, ưu tiên backup có thể phục hồi; báo
   dung lượng thực tế. Chỉ đánh dấu complete sau full verification. Phụ thuộc G.

Mỗi lát core nhắm 2–5 file; nếu cần thay nhiều hơn thì chia code, adapter, tests
thành increment riêng. Không gộp toàn migration vào một giant commit.

### Checkpoints/verification

- Sau B,C: Hybrid offline retrieval + router typed output pass; giữ BookRAG scope
  regression. Human checkpoint báo kết quả trước wiring toàn workflow.
- Sau D–F: end-to-end fake providers xác minh dispatch thật, citation aggregate/
  leaf và bounded escalation; route hiển thị không chỉ là đổi tên.
- Hoàn tất: `uv run --locked --offline pytest -q --basetemp=tmp/t78-full-tests -p no:cacheprovider`,
  `uv run --locked --offline ruff check packages apps/api`,
  `uv run --locked --offline mypy --python-version 3.12`,
  `uv run --locked --offline edu-law-rag bookrag-verify`; trong `apps/web` chạy
  `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`, `npm run e2e`.
- Focused tests từng lát dùng paths package tương ứng và basetemp dưới `tmp/`.
  Unit tests không mạng. Live smoke/router quality cần opt-in riêng, không coi
  fake-provider routing test là chứng minh chất lượng phân loại của model thật.
- Runtime/README/API/package docs/repository-layout đồng bộ; audit no secret,
  `git diff --check`; không cập nhật release v0.1.0/tag bất biến.

## T77 — Dọn repository và xuất bản prototype đầu tiên

Ngày: 01/10/2026. Đích: `DangShark/edu-law-chatbot`, phiên bản `v0.1.0`.

1. Rà file tracked/untracked, secret và file lớn; chỉ dọn cache xác định được,
   giữ nguồn, model, artifact nghiên cứu và bản thảo khóa luận.
2. Bổ sung ignore cho scratch/agent state/output cá nhân; sửa hướng dẫn runtime
   theo ADR-0042. Code/config/test/tài liệu thuộc Git; bundle và dữ liệu dẫn xuất
   phân phối bằng release asset có SHA-256, model tải theo revision đã khóa.
3. Chạy pytest/Ruff/mypy, kiểm tra web và BookRAG bundle; xác minh từ bản export
   sạch với asset, không phụ thuộc thư mục `D:/BookRAG` hoặc credential local.
4. Commit theo nhóm dữ liệu, RAG/evaluation, API/web và release documentation;
   kiểm diff đã stage, không thêm `.env`, cache, model hay output sinh tự động.
5. Fetch remote, fast-forward main, push các commit và tag; xuất bản release asset
   nếu GitHub authentication cho phép. Không force-push.

**Complete 01/10/2026:** bốn commit theo lát cắt đã push lên main; tag `v0.1.0`
trỏ tới `bd5bedc`. Release trong repo private dưới dạng prerelease/prototype, có hai ZIP
và checksum; remote SHA/asset digest đã kiểm chứng. T77 hoàn tất, không thay
trạng thái held-out evaluation hoặc phê duyệt gold.

## T75 — Chuyển toàn bộ dense embedding sang AITeamVN/Vietnamese_Embedding

1. Khóa contract model từ artifact Hugging Face chính thức và kết quả thử
   nghiệm đã được người thực hiện chọn: model
   `AITeamVN/Vietnamese_Embedding`, revision
   `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, 1.024 chiều, L2-normalized,
   không query/passage prefix, max sequence length 2.048. Giữ cosine trên
   vector chuẩn hóa (cùng thứ tự với dot product của model).
2. Viết regression test trước cho contract không-prefix/max-sequence-length,
   dimension/manifest mismatch và runtime config version mới. Không gọi mạng
   trong unit test, không đọc `.env`.
3. Tạo config/index runtime mới `standard-v1-3`; cập nhật Adaptive Hybrid
   và Hierarchical consumer sang cùng dense contract. Giữ config/index/báo cáo
   lịch sử nguyên trạng để tái lập.
4. Chuyển Standard baseline sang cùng model/revision/dimension/prefix/max length;
   Hybrid tiếp tục dùng chung exact dense index của Standard và rebuild BM25
   binding. KG-RAG thuần graph không dùng embedding nên không thay kiến trúc.
5. Chuyển model embedding của pipeline Gradient ER v5 sang cùng contract;
   cache key tự thay đổi theo config. Không rebuild/publish lại Graph v5 trong
   lát này và không viết lại provenance artifact đã sinh.
6. Dựng index thật, chạy smoke retrieval repo chính + Standard + Hybrid,
   focused/full test, Ruff/mypy. Chỉ sau khi các consumer mới chạy được mới
   xóa đúng cache `bqbbao6/vietnamese-legal-embedding`; không xóa cả cache root,
   model mới, corpus, index/báo cáo lịch sử.
7. Ghi ADR-0041, cập nhật Intent/Specification/README/status/todo và manifest
   reproducibility. Việc chọn model dựa trên thử nghiệm của người thực
   hiện; lát migration không tự tuyên bố benchmark superiority mới.

**Thứ tự phụ thuộc:** contract/ADR → RED tests → code/config → index thật
→ smoke/full verification → xóa cache model cũ → docs/status complete.

**Không thuộc lát này:** đổi corpus/chunk/gold, thêm dense fallback cho
KG-RAG, tune BM25/RRF/router, ghi đè artifact thí nghiệm lịch sử hoặc coi
smoke retrieval là kết quả benchmark.

Hoàn tất 30/09/2026: dựng main 164 Article point và baseline 512 vector;
Hybrid bind đúng chunk digest; smoke câu học cải thiện đúng ba quy chế top 3.
Main/Standard/Hybrid/Graph test lần lượt 693/35/21/67 pass; lint/type pass
theo toolchain repo. Cache cũ/tải hỏng ~6,07 GiB đã xóa. ADR-0041.

## T72 — Đổi nhánh Standard thành Hybrid và sửa sai lệch quality-check

1. Đổi contract query-time của Adaptive workflow từ `STANDARD_RAG`/
   `STANDARD_ONLY` sang `HYBRID_RAG`/`HYBRID_ONLY` vì nhánh này thực tế dùng
   Dense + BM25 + weighted RRF. Runtime/API/web chỉ xuất tên mới; parser vẫn
   nhận tên cũ ở model output và artifact lịch sử rồi chuẩn hóa về tên mới.
   Không đổi tên package/index/config lịch sử hoặc sửa byte báo cáo đã sinh.
2. RED/GREEN lỗi evidence focus: một clause khớp cụm từ ở article hạng thấp
   không được thay thế và làm mất article đúng hạng cao. Focus chỉ được làm
   evidence chính xác nổi bật hơn trong cùng ngân sách, không được giảm coverage.
3. RED/GREEN lỗi citation aggregate: citation node con đã nằm trong
   `coveredNodeIds` của article aggregate phải được coi là hiện diện; vẫn kiểm
   document, page, evidence label và source metadata, không suy diễn entailment.
4. RED/GREEN độ bền provider: output JSON/schema lỗi được retry có giới hạn ở
   agent sinh câu trả lời; lỗi cuối phải giữ route, candidate/selected evidence
   và telemetry đã có thay vì trả trace rỗng.
5. Giữ Recall@5 làm metric retrieval công bằng và bổ sung full-context coverage
   riêng cho context thật sự đưa vào LLM. Không đổi gold/candidate, không cộng
   điểm giả định và không gọi API live trong verification offline.
6. Cập nhật ADR/Intent/Specification/API docs/status và UI cùng contract; chạy
   focused RED/GREEN, full pytest ba package, Ruff, mypy và web test/typecheck/
   lint/build. Chỉ chạy lại quality-check live khi người dùng chủ động xác nhận.

**Thứ tự phụ thuộc:** contract/ADR → focus → citation judge → provider/trace →
metric/report → docs và full verification. Mỗi lát phải xanh trước lát tiếp theo.

**Không thuộc lát này:** thay corpus, Tree/Graph/mapping/index, chỉnh câu gold,
tăng tỷ lệ câu xuyên văn bản để làm đẹp điểm, hoặc thay tham số thinking/context
khi chưa có A/B sau các bug fix.

Hoàn tất 25/09/2026: route mới serialize `HYBRID_RAG`/`HYBRID_ONLY` và đọc tương
thích nhãn cũ; focus không nâng clause từ Article hạng thấp hoặc xóa context;
aggregate citation dùng provenance cấu trúc; generator retry giới hạn và giữ trace;
report thêm `finalContextRecall` riêng, không thay Recall@5. Full repo 665 test pass,
Ruff/mypy và web test/typecheck/lint/build pass. Không gọi live API.

## T71 — Cân bằng accuracy, latency và token bằng evidence selection thích nghi

1. Giữ retrieval candidate pool rộng của T70 để không làm giảm recall, nhưng tách rõ
   `candidate evidence`, `selected answer context` và `cited evidence`. Thêm selector
   xác định, theo từng document và từng vế hỏi; không dùng một top-k chung cho mọi câu.
2. Phân loại mức suy luận độc lập với số document: câu tra cứu trực tiếp dùng fast path
   non-thinking ở `temperature=0`; câu nhiều vế, phép tính, ngoại lệ hoặc fallback dùng
   deep path thinking `high`. Fast path thất bại kiểm chứng phải tự nâng lên deep path.
3. Generator/verifier chỉ nhận selected context. Candidate pool vẫn được giữ trong audit
   nội bộ và trace; selector phải bảo đảm coverage mọi document bắt buộc, giữ candidate
   có tín hiệu từ nhiều retriever và mở rộng ngân sách cho câu rủi ro cao.
4. Bổ sung telemetry không chứa prompt/secret: latency theo stage, số candidate/selected/
   cited evidence, số provider call và usage token khi API trả metadata. Web phải hiển thị
   ba số evidence riêng thay vì nhãn `Evidence` mơ hồ.
5. RED/GREEN theo từng lát: selector/reasoning policy, workflow escalation, provider usage,
   API/web contract. Chạy focused tests, full pytest, Ruff, mypy, web test/build và live
   A/B đúng câu tra cứu mẫu; không sửa corpus, Tree, Graph, mapping hoặc benchmark.

Hoàn tất 24/09/2026: thêm selector 4/12 evidence mỗi document, fast non-thinking
và deep thinking `high`, tự nâng `FAST_TO_DEEP`, telemetry request-local và trace/UI
tách candidate/selected/cited. Focused 184 test và full repo 650 test pass; Ruff,
mypy, web test/typecheck/lint/build pass. Ba live run câu trực tiếp đều đúng và
`PASS` trong 3,59–4,28 giây với 101 → 3 → 3 evidence, 3 call, 9.093 token. Live
câu liệt kê ba quy chế dùng DEEP, repair rồi `PASS`; xem ADR-0037 và status để biết
chi tiết/giới hạn phép đo.

## T70 — Evidence-first workflow, không dùng top-5 làm trần trả lời

1. Khóa scope bằng parser xác định: nhận mọi năm corpus được nêu, dạng liệt kê
   `2010, 2014 và 2022`, viết tắt `QC`, số quyết định; vẫn ưu tiên cohort/admission
   và không biến năm đang học thành năm tuyển sinh. Scope nguồn là dữ liệu bất biến,
   router chỉ chọn chiến lược retrieval và không được thu hẹp nó.
2. Tách relevance order khỏi structural/context order. Mọi facet fusion dùng thứ
   hạng relevance thực, không dùng vị trí tuple đã sắp theo cấu trúc văn bản.
3. Bỏ trần top-5 khỏi runtime answering: retrieval độc lập từng văn bản bằng cả
   Standard và Hierarchical với candidate limit 100, deduplicate và bảo đảm scope.
   Focus chỉ thay parent/reorder, không xóa evidence còn lại. Recall@5 tiếp tục là
   metric evaluation riêng, không điều khiển context sinh câu trả lời.
4. Khi draft không có claim, verifier phải đánh giá rõ evidence có đủ trả lời hay
   không; nếu đủ thì chạy tối đa hai repair, nếu thực sự thiếu mới abstain. Verifier
   holistic phải rà từng evidence, mâu thuẫn và applicability; đưa ID nguồn bị bỏ
   sót vào feedback thay vì chỉ trả một boolean chung.
5. RED/GREEN theo từng lát; audit scope 200 candidate, workflow/full test, Ruff,
   mypy và live reproduction `pilot-008`. Không đưa câu hỏi, node hoặc đáp án gold
   vào production rule/prompt; không sửa corpus, Tree, Graph, mapping hay benchmark.

Hoàn tất 24/09/2026: multi-document dùng `BOTH` theo từng văn bản, candidate limit
100 và context nhóm theo document/relevance. Generator/verifier dùng provider
thinking `high` 65.536 token tách khỏi Clarification/Router non-thinking 8.192;
vẫn JSON mode và gửi `temperature=0` (DeepSeek không áp dụng temperature trong
thinking mode). Audit holistic + hai repair fail closed. Full repo 642 test pass,
Ruff pass, mypy 97 source pass. Live `pilot-008` lấy 118 evidence; draft đầu bị
bác và bản repair cuối trả đủ các nhóm chính, final `PASS`. Latency lượt accuracy-
first là 277,08 giây trước khi tách decision/reasoning provider; tối ưu latency là
lát riêng và không được phục hồi top-5 hoặc tắt audit. Xem ADR-0036.

## T69 — Ngăn evidence focus làm sai thứ hạng retrieval

1. Viết regression test tái hiện hai lỗi tổng quát: cụm mô tả phạm vi văn bản/năm
   bị hiểu nhầm là heading nội dung, và clause ngoài top-5 bị nâng lên thay thế
   evidence đã xếp hạng.
2. Giới hạn focus trong ngân sách evidence cuối; loại tín hiệu chỉ mang nghĩa phạm
   vi văn bản khỏi tập phrase dùng để chọn clause. Không hardcode Điều, node ID,
   câu hỏi gold hoặc đáp án.
3. Chạy focused workflow tests, full repo, Ruff/mypy và live API reproduction sau
   khi khởi động lại runtime; không đổi index, corpus, Tree, Graph hay mapping.

Hoàn tất 24/09/2026: focus chỉ được phép sắp xếp lại năm evidence cuối và không còn
coi cụm chỉ nhận diện phạm vi như “quy chế đào tạo/năm/văn bản” là heading nội dung.
Hai regression test dùng dữ liệu tổng quát, không chứa câu hỏi thật, Điều 42 hay đáp
án 60%. Full repo 628 test pass; Ruff và mypy pass. Live API trả `ANSWER`, dẫn đúng
Điều 42 trang 41; không rebuild hoặc sửa bất kỳ artifact dữ liệu nào.

## T68 — Chuyển toàn bộ LLM API từ FPT sang DeepSeek chính thức

1. Khóa contract DeepSeek chính thức bằng test: chỉ nhận
   `https://api.deepseek.com`, model API `deepseek-flash`, key
   `DEEPSEEK_API_KEY`, `temperature=0`, non-thinking và JSON mode; lỗi cấu hình
   phải dừng trước network, mọi `finish_reason` không phải `stop` phải fail closed.
2. Thay provider/settings FPT tại query-time, Graph extraction/review và
   LLM-as-a-judge bằng adapter DeepSeek dùng chung. Không fallback sang biến FPT,
   không đọc/ghi `.env`, không đổi prompt, retrieval, Tree/Graph/mapping hay API
   response contract.
3. Cập nhật các config Graph đang vận hành sang provider `DEEPSEEK_API` và model
   `deepseek-flash`; giữ nguyên artifact/báo cáo/ADR lịch sử để bảo toàn provenance.
4. Cập nhật `.env.example`, README/spec/intent/status và ADR mới thay quyết định
   provider hiện hành. Chạy focused tests theo từng lát, rồi full pytest, Ruff và
   mypy. Live smoke chỉ chạy khi key DeepSeek đã được người dùng cấu hình và có
   xác nhận gọi API.

Hoàn tất 24/09/2026: toàn bộ runtime chính và ba baseline đã dùng API DeepSeek
chính thức; repo chính đạt 626 test, Ruff và mypy 108 file nguồn; Standard/Hybrid/
Graph đạt 33/21/67 test. Artifact FPT lịch sử giữ nguyên provenance. Chưa gọi live
API và không đọc/sửa `.env` chứa secret.


## T67 — Chuẩn hóa ba luồng trả lời và câu hỏi nhiều vế

1. Đổi hành vi `GENERAL_LLM/OUTSIDE_DOMAIN` thành từ chối xác định, không gọi
   model, không retrieval/citation; giữ response union hiện hành để tương thích.
2. Thêm hợp đồng section nội bộ cho các câu hỏi con `Q1..Qn`; giữ dữ kiện chung,
   truy xuất câu đầy đủ và từng vế, sinh/kiểm chứng đúng thứ tự. Tình huống được
   cung cấp chỉ là test hành vi, không đi vào prompt hay luật production.
3. Renderer chỉ gắn `[E#]`, không lặp Điều/Khoản trong answer; chuẩn hóa tên ba
   văn bản kèm năm từ metadata khóa. Section thiếu nguồn không xóa section đã có
   căn cứ; toàn bộ thiếu mới trả `ABSTENTION`.
4. Cập nhật nhãn giao diện, contract/docs và test Python/TypeScript/E2E. Giữ
   DeepSeek-V4-Flash, `temperature=0`, một repair, retrieval/Tree/Graph/gold.


## T66 — Prompt tiếng Việt và trình bày căn cứ cho sinh viên

1. Rà hợp đồng đầu vào/đầu ra của năm agent; thiết kế prompt theo nhiệm vụ:
   xác định phạm vi, chọn retrieval, áp dụng quy tắc vào dữ kiện, kiểm chứng.
   Không dùng đáp án gold để viết ví dụ hoặc điều kiện riêng cho một câu hỏi.
2. Cải tiến generator/verifier đồng bộ: chấp nhận suy luận từ nhiều căn cứ và
   dữ kiện người dùng, giữ điều kiện/ngoại lệ, phân biệt thiếu căn cứ với phủ định;
   chỉ xuất kết luận và giải thích ngắn đủ kiểm tra. Schema JSON giữ nguyên.
3. Gửi bản nháp trước đó vào repair để mã lỗi theo số claim có nghĩa. Renderer
   giữ thứ tự claim/phép tính, thêm Điều/Khoản/Điểm và văn bản cạnh từng claim
   từ metadata đã xác minh. Không thêm lượt LLM để viết lại văn phong.
4. Kiểm thử payload, repair, multi-source citations và phép tính; chạy kiểm tra
   workflow/API và quality gates của package. Smoke FPT với fixture độc lập trên
   nhiều loại câu; báo rõ smoke không phải chứng minh chất lượng benchmark.

Hoàn tất 23/09/2026; kết quả kiểm chứng và giới hạn ở `docs/status/current.md`
và ADR-0033. Không thay retrieval/corpus/gold hoặc model/provider.


## T65A — Gỡ giới hạn local/OOM khỏi query-time FPT (23/09/2026)

1. Rà toàn bộ query-time để tách giới hạn model local khỏi giới hạn retrieval,
   API safety và schema; không đọc `.env` hoặc thay Tree/Graph/index.
2. Viết test tái hiện việc evidence trên 10.000 ký tự bị cắt mất document,
   prompt trên 100.000 ký tự bị từ chối và runtime chỉ cấp 2.048 output token.
3. Bỏ evidence trim và compact provider, dùng một FPT provider với 8.192 output
   token; nâng prompt guard lên 400.000 ký tự nhưng vẫn fail trước network ở input
   bệnh lý. Giữ `topK=5`, verifier và one-repair.
4. Chạy workflow/provider/API tests, full repo, Ruff và mypy; cập nhật ADR/spec,
   README/status. Live smoke chỉ chạy nếu cần đo, không dùng để thay test chất lượng.

Hoàn tất 23/09: bỏ trim evidence 10.000 ký tự và compact provider 1.024/2.048;
runtime dùng 8.192 output token, prompt guard 400.000 ký tự. Test tái hiện chứng
minh ba evidence tổng 21.000 ký tự vẫn giữ đủ ba văn bản. Full repo 615 test
pass (1 warning phụ thuộc), Ruff pass và mypy 96 source files pass. Không gọi live
API trong lát này; cần khởi động lại API đang chạy để nạp runtime mới.

## T65 — Trở về DeepSeek-V4-Flash qua FPT API (23/09/2026)

1. Khóa regression test cho runtime/CLI FPT và cấu hình ba baseline; không cho phép stale local provider âm thầm chạy.
2. Nối query-time vào FPT adapter hiện có, giữ prompt tiếng Việt, retriever và verifier; đổi CLI smoke sang xác nhận live API.
3. Cập nhật baseline Standard/Hybrid/Graph qua shared answer settings FPT, launcher và tài liệu; không đổi mô hình embedding hoặc graph extraction.
4. Chạy offline tests, lint/type và smoke live khi cấu hình hợp lệ. Sau đó kiểm tra đường dẫn/tiến trình, xóa chỉ model và công cụ llama.cpp đã tải trong hai repo.
5. Ghi ADR mới supersede ADR-0030, cập nhật spec/status/README; không đánh dấu hoàn tất nếu chưa xác minh.

Kết quả 23/09: migration code/doc và smoke live thành công; full test repo chính
614 pass, Standard/Hybrid/Graph baseline 33/21/67 pass. Sáu thư mục cache local
đã xác định (~30,9 GiB) nhưng lệnh xóa bị môi trường thực thi chặn trước khi
chạy. T65 còn mở cho bước xóa/xác minh sau xóa; `.env` baseline phải có key FPT
hợp lệ. Không chạm `.env`, corpus, embedding cache hoặc artifact retrieval.

## T64 — Chuyển query-time LLM sang Qwen3 Legal 4B Q4_K_M qua llama.cpp (21/09/2026)

Mục tiêu là thay backend FPT của Adaptive workflow bằng
`luanngo/Qwen3-4B-VietNamese-Legal-Chat` chạy local qua API OpenAI-compatible
của llama.cpp. Phạm vi gồm Clarification, Routing, General, grounded generator
và runtime verifier; LLM-as-a-judge của evaluation là cấu hình độc lập và không
đổi trong task này. Tree v1.1, Graph/mapping v4.2, retriever và HTTP response
contract giữ nguyên.

1. Viết test RED cho settings loopback, model alias cố định, request JSON có
   `temperature=0`, `response_format=json_object`, lỗi timeout/HTTP/output và
   runtime dùng provider local trước khi nạp artifact.
2. Thêm adapter llama.cpp riêng trong `providers/`, nối runtime/CLI qua provider
   boundary; không sửa adapter FPT của pipeline Graph và không fallback âm thầm.
3. Việt hóa toàn bộ chỉ dẫn gửi tới LLM query-time, gồm Clarification, Routing,
   General, grounded generation, semantic verifier, repair và provider smoke;
   giữ tên trường JSON kỹ thuật theo schema hiện hành.
4. Thêm script PowerShell có validation để tải/chuyển model BF16 sang GGUF rồi
   lượng tử `Q4_K_M`, và launcher bind `127.0.0.1` cho RTX 2050 4 GB. Khởi điểm
   context 16.384, KV Q8, Flash Attention, một slot; cho phép hạ GPU layers nếu
   thiếu VRAM mà không đổi workflow.
5. Chạy focused/full pytest, Ruff, mypy; nếu binary/model chuẩn bị thành công,
   chạy health + structured provider smoke local. Cập nhật ADR, README, API
   contract, repository layout và status; ghi rõ giới hạn chất lượng 4-bit và
   không coi smoke là benchmark.

Hoàn tất 21/09: Binary llama.cpp CUDA (tag b11065) và checkpoint
`luanngo/Qwen3-4B-VietNamese-Legal-Chat` (revision `a3f03d36ff...`) đã tải và
lượng tử Q4_K_M (2,38 GB, SHA-256 `b9212e27...`). Khởi động llama-server tại
`127.0.0.1:8080` với context 16.384, KV Q8, Flash Attention; VRAM thực tế đo bằng
`nvidia-smi` là ~2,37 GB / 4 GB trên RTX 2050. Toàn bộ prompt query-time được
Việt hóa 100%. Live API qua FastAPI: đơn văn bản 3626/2022 trả trong 14,41s với
citation `Điều 21, Khoản 5`, PASS; đa văn bản trả trong 33,46s với đầy đủ 3 quy chế
2010/2014/2022, PASS. Full test 627 passed (1 warning Starlette), Ruff passed,
mypy 126 source files passed.

Không đọc/ghi `.env`; local settings có mặc định loopback an toàn và `.env.example`
chỉ minh họa override không chứa secret. Model/binary/GGUF nằm trong
`data/model_cache/` đã bị Git bỏ qua.

## T63 — Dọn báo cáo lịch sử khỏi `data/reports` (17/09/2026)

Tiếp nối T62, chỉ chuyển 35 file **ở gốc** `data/reports/` thuộc Tree/Graph
v1–v4.1, pilot R2 cũ và snapshot workflow trước sửa. Giữ 17 file hiện hành:
quality/topology v4.2/v5, pilot so sánh v4.2/v5, input audit v5, route dev mới
và báo cáo gold do người biên soạn quản lý. Chuyển thêm 3 pilot đã ở
`_archive/cleanup-2026-08-30/` sang archive ngoài `data`, giữ nguyên cấu
trúc con; giữ `bookrag-v5/`. Không đụng `data/benchmarks`.

1. RED: kiểm layout và hai R2 lock. Sao lưu 38 file sang ZIP và thư mục
   `output/archives/legacy-reports/`, đối chiếu SHA-256 trước/sau. Không sửa
   nội dung hoặc hash lock/report.
2. Chuyển đúng 35 file khỏi gốc reports. Sửa test/đường dẫn tiêu thụ lịch sử
   để đọc archive, giữ config/manifest hash-bound bất biến. Lệnh tái lập lịch
   sử có thể cần truyền path archive hoặc khôi phục đúng file về path cũ.
3. GREEN: full pytest, Ruff/mypy nếu source đổi, kiểm lại R2 lock, report v4.2/v5
   và inventory 17+35; ghi vị trí/restore trong data map, architecture, status
   và ADR. Archive local/ignored, không commit dữ liệu lớn.

Không xóa trực tiếp report vì chúng còn là provenance, và không coi các báo
cáo gold, v4.2/v5 hay snapshot so sánh matched là file rác.

Hoàn tất 17/09: `data/reports/` còn 17 file gốc và `bookrag-v5/` (1 file).
35 file gốc + 3 file `_archive` cũ nằm trong `output/archives/legacy-reports/`;
38/38 hash khớp ZIP hoàn chỉnh. R2 lock v1/v2 và CLI compare mặc định PASS,
full pytest 587 passed (1 warning), Ruff và mypy 122 source passed. Nội dung
report/config/lock không đổi; xem ADR-0029 và `data/README.md`.

## T62 — Di dời artifact Tree/Graph/mapping lịch sử khỏi `data/processed` (17/09/2026)

Người thực hiện yêu cầu `data/processed` chỉ giữ Tree v1.1, Graph/mapping v4.2
và bộ v5. Lần xóa thử 22 file cũ làm 58/577 test thất bại vì pipeline lịch sử
còn tham chiếu trực tiếp; đã khôi phục 22/22 hash và 577 test đạt. Không đổi
byte/hash của artifact hiện hành, corpus hoặc gold.

1. Lưu bản cũ ở `output/archives/legacy-processed/` từ ZIP đã kiểm 22/22
   SHA-256; test layout/khả năng đọc nguồn lịch sử. Không dùng nguồn v1.1
   thay cho Tree cũ vì điều đó đổi nghĩa/hash thí nghiệm.
2. Chuyển các tham chiếu code/config/test *lịch sử* sang archive theo tên file
   chính xác; giữ runtime v4.2/v5 và manifest hiện hành. Kiểm từng nhóm
   pipeline dữ liệu, graph extraction/publication, retrieval/eval. Không skip
   hoặc xóa test để lấy màu xanh.
3. Chỉ khi mọi consumer đạt test, gỡ 22 bản gốc khỏi `data/processed`; kiểm
   đúng allowlist 10 file còn lại, full pytest/Ruff/mypy, quality/runtime smoke
   offline và hash của bộ giữ lại. Ghi quy tắc restore/deprecation vào ADR,
   README, repository layout và status. Archive ở ngoài `data`, không commit
   artifact sinh tự động.

Rủi ro: manifest/report lịch sử có đường dẫn nguồn hash-bound, nên nếu test
cho thấy đổi đường dẫn làm sai provenance thì dừng và giữ bản gốc thay vì sửa
manifest cho qua hoặc âm thầm vô hiệu pipeline.

Hoàn tất 17/09: 22/22 hash khớp ZIP, `data/processed` còn đúng 10 file.
Config hash-lock không đổi; đường dẫn lịch sử được chuyển ở code/test hoặc
fallback retrieval có allowlist. Full pytest 583 passed (1 warning), Ruff và
mypy 122 source passed. Quality v4.1/v4.2/v5 PASS; loader hierarchy v1,
v4.1, v4.2, v5 nạp offline. Xem ADR-0028 và `data/README.md` để khôi phục.

## T34G — Rà overfit và tổng quát hóa câu nhiều ý (17/09/2026)

T34F là bug fix có một live success, chưa chứng minh mọi cách hỏi. Review code
thấy prompt dùng con số đúng ca báo lỗi (`120 * 5 / 100 = 6`) và retrieval facets
chỉ bật khi có 2–4 dấu hỏi trong một văn bản. Không hard-code kết luận pháp lý
hay đọc gold ở runtime, nhưng hai heuristic trên cần mở rộng có kiểm soát.

1. RED/GREEN prompt: thay ví dụ số cụ thể bằng quy tắc phần trăm ký hiệu, vẫn
   yêu cầu tổng và tỷ lệ xuất hiện trong câu hỏi/nguồn dẫn. Sửa đoạn prompt bị
   nối sai câu. Kiểm validator trên nhiều tổng/ngưỡng khác nhau, không chỉ 120/5.
2. RED/GREEN truy vấn: tách các vế hỏi tường minh theo dấu hỏi, chấm phẩy và
   danh sách đánh số; không tách số thập phân/GPA. Giới hạn số facet và giữ
   nguyên full query; không tự diễn giải các câu kể thành câu hỏi. Hợp nhất
   evidence trong `topK` và giữ document coverage khi hỏi xuyên văn bản.
   Kiểm bằng fake retriever trên chủ đề khác tốt nghiệp, một và nhiều quy chế,
   câu đơn không tăng lượt retrieval.
3. Chạy full pytest/Ruff/mypy, smoke không dùng câu chính để tune; ghi rõ giới
   hạn: query decomposition heuristic không bảo đảm recall mọi cách diễn đạt,
   semantic PASS vẫn là judgment cùng model, benchmark do người dùng khóa sau.
   Không sửa gold/corpus/Graph/API shape.

## T34F — Câu nhiều ý QH-2022 bị từ chối sai (17/09/2026)

Triệu chứng: câu tốt nghiệp có `QH-2022` nhận `ABSTENTION` dù Điều 46–47
3626/2022 chứa căn cứ. Rà PDF canonical trang 48–50 xác nhận Điều 46(1)(đ)
yêu cầu ngoại ngữ, Điều 47(10) cho hoàn thành trong 3 năm sau khi phải ngừng
học, Điều 47(5)(a)/(7) quy định hạng Xuất sắc và hạ một hạng khi khối lượng
học phần phải học lại vượt 5%. Không sửa gold candidate hoặc lấy gold làm dữ
liệu runtime.

Lát 1: thêm RED/GREEN cho biến thể `QH-2022` ở question-scope, bảo đảm chọn
duy nhất 3626/2022 và không suy năm học thành năm tuyển sinh. Lát 2: đo/kiểm
retrieval trên câu nhiều vế; top-5 hiện không chứa Điều 47 ngay cả khi lọc
3626/2022. Thiết kế retrieval nhiều truy vấn con từ chính các mệnh đề hỏi,
giữ một ngân sách evidence cuối có giới hạn và citation/semantic verifier như
cũ; thêm test fake retriever chứng minh giữ nguồn cho mọi vế và câu đơn không
đổi. Lát 3: chạy workflow/API regression, full tests/lint/type check và live
FPT smoke được người dùng cho phép; kiểm trace, citation và kết luận với PDF.
Nếu verifier còn từ chối dù evidence đủ, báo rõ mã lỗi trong trace, không biến
`FAIL` thành `PASS` hoặc gắn nhãn thiếu corpus cho lỗi sinh/kiểm tra.

## T34C–T34D — Format câu trả lời và kiểm phép tính (16/09/2026)

Đầu vào tham khảo là mẫu “Tiêu chuẩn trả lời câu hỏi pháp luật / quy chế đào tạo”
do người thực hiện cung cấp. Áp dụng nguyên tắc đúng phiên bản/đối tượng, từng
nhận định có citation và phép tính có đầu vào–biểu thức–kết quả; không áp dụng
khung sáu mục bắt buộc cho mọi câu, không thêm câu “không phát sinh phép tính”
vào câu hỏi phi số liệu, và không mở rộng ngoài ba quy chế ĐHQGHN. Không đổi
response union/API, route, corpus, model hoặc benchmark/gold.

Thứ tự lát cắt: (1) renderer xác định cho grounded `ANSWER` sau khi claims đã
qua verifier, giữ text claim và gắn nhãn citation từ metadata tin cậy; câu một
văn bản và nhiều văn bản có tiêu đề phù hợp, mục tính toán chỉ khi có phép tính.
(2) validator số học tách biệt dùng phép tính Decimal/Fraction, chỉ chấp nhận
biểu thức cộng–trừ–nhân–chia có giới hạn và kiểm kết quả/làm tròn, không dùng
`eval`. Tích hợp vào deterministic verifier trước lời gọi semantic LLM; lỗi
số học hoặc thiếu phép tính ở câu yêu cầu tính với đủ dữ kiện đi qua tối đa một
repair hiện có, lần hai abstain. (3) prompt ngắn chỉ dẫn tách đúng loại tín chỉ,
không lấy công thức/ngưỡng của quy chế khác, không tự giả định đầu vào; chạy
fake-provider regression, full suite, rồi live smoke opt-in cho hai trường hợp
trực tiếp và tính tín chỉ. Chỉ ghi số liệu/metadata, không log key.

Rủi ro: kiểm số học không chứng minh dữ liệu đầu vào, công thức hay văn bản áp
dụng đúng; semantic verifier và đánh giá độc lập sau này vẫn cần. Nếu expression
không nằm trong grammar an toàn hoặc phép chia/làm tròn thiếu căn cứ, không
đưa ra một con số được coi là đã kiểm chứng.

## Graph v5 — kế hoạch mới ngày 08/09/2026

Mục tiêu: xây riêng `data/processed/clean-graph-v5.json` và
`data/processed/entity-tree-mapping-v5.json` với Gradient-based ER lấy cảm hứng
từ BookRAG. Không ghi đè v4.2 hoặc đổi baseline mặc định. ADR-0023 đã ghi nhận
lựa chọn model và gradient được người thực hiện xác nhận:

- Embedding: `namnguyenba2003/Vietnamese_Law_Embedding_finetuned_v3_256dims`.
- Reranker: `AITeamVN/Vietnamese_Reranker` (không dùng Qwen reranker).
- LLM: `DeepSeek-V4-Flash` qua FPT Marketplace (không dùng GLM-5.2).
- Gradient: `current >= previous * g`, `g = 0.6`; cập nhật `previous` theo
  candidate vừa chọn. Sửa lỗi tác giả thành so sánh hai độ dài; chọn hết→NEW.
  Bug fix có marker/comment/test riêng, không gọi là tái lập nguyên bản.

Thứ tự: **T61A đầu vào/contract → T61B lõi ER → T61C runtime → T61D review và
publication → T61E kiểm chứng retrieval**. Ngày 13/09, các bước kỹ thuật T61A–E
đã chạy trên 1.513 Tree node và xuất Graph v5 sạch. Paired development matched
trả `REVIEW_REQUIRED` (Recall@5 v5 0,7500 so với v4.2 1,0000); đây là mốc
hoàn tất xây artifact/kiểm chứng, **không phải** quyết định thay baseline R2.

1. Khóa nguồn trước ER, thứ tự xử lý và hash. Kiểm tra extraction report có giữ
   đủ mention, description, origin node và relation endpoint hay không. Không
   mặc định nguồn identity v4 là raw mention. Thiếu thì báo cần re-extraction.
2. Cài ER tuần tự: vector top-k → rerank → chọn prefix theo độ giảm điểm →
   NEW/LLM selection → merge được chọn và cập nhật representation/index;
   exact identity/alias shortcut được xử lý riêng, singleton không tự merge.
   Lưu trace từng bước, redirect và union evidence; failure không là NEW.
3. Kiểm model revision, chiều embedding/truncation/normalization thực tế và miền
   score reranker; không suy dimension từ tên hoặc dùng raw logit như xác suất.
   Dự kiến embedding/reranker local, DeepSeek qua FPT; kiểm device/dtype/batch
   phù hợp GPU 4 GB, không tự đổi model. Nối provider rồi smoke nhỏ trước full;
   checkpoint/resume khóa input/config/model/order hashes, không tái dùng cache
   sai cấu hình. Không gọi mạng trong unit test.
4. Xử lý endpoint relation theo lineage hợp lệ hoặc re-extraction, review các
   candidate và merge; giữ nguyên quote/provenance. Sinh graph, mapping, redirect,
   unresolved report và manifest đồng bộ sau khi các gate đạt.
5. Audit coverage/hash/evidence/endpoint/ownership/redirect; chạy paired
   development với query-time config matched giữ nguyên ngoài artifact v5.
   Đây là kiểm chứng phát triển, không phải gold và không tự phê duyệt R2.

Đánh dấu code mới bằng module docstring `BOOKRAG_V5_EXPERIMENT` và link ADR-0023;
không nhân bản package theo version. Dự kiến đặt logic trong
`graph/entities/gradient_resolution.py`, adapter trong capability provider,
publication trong `graph/publication/`; test phản chiếu cùng cấu trúc. Chỉ tạo
file khi có logic thật. README sẽ có bảng đường dẫn → bước thuật toán để dễ xem.
Thay đổi layout sẽ được cập nhật cùng lát code, không thêm placeholder trước.

T61A kết luận phải re-extract từ Tree v1.1: audit hash-bound có 1.513 target node,
nguồn entity v4 phụ thuộc canonical và thiếu description; relation dùng endpoint
canonical. Không đảo ngược merge hoặc đổi hash để nhận input cũ. Chi tiết nguồn
và policy tại `docs/specs/gradient-er-v5-contract.md`.
Bước T61B2/B3 và T61C đã hoàn tất kỹ thuật; chi tiết kết quả/giới hạn hiện tại
ở `tasks/todo.md` và `docs/status/current.md`.

Checkpoint trước full run: T61A/B có test offline đạt; model adapter smoke đạt,
config/revision/hash/ngân sách được khóa và có live opt-in. Checkpoint trước
publication: không failure, đủ review và provenance; không tự nâng approval.
Hai JSON đích đã xuất riêng v5 sau các gate; runtime live dùng opt-in và không
hiển thị credential. Phần ghi chép checkpoint ở trên là lịch sử trước full run.

## Tiến độ reranker — 08/09/2026

Theo ADR-0022 và xác nhận của người thực hiện, giữ Standard v1.1 disabled và dùng
`hierarchical-v4-2-matched.yaml` với token overlap bằng 0 cho bước freeze tiếp theo.
Pilot trên 16 grounded dev giữ Recall@5 0.7708/1.0000; matched repeat cùng signature.
Chỉ lát reranker của T59 đã thực hiện. T58/T58A, protocol đầy đủ và gate/phê duyệt
T57 vẫn còn; chưa bắt đầu candidate/gold. Phân tích chênh lệch reranker bên dưới
là bối cảnh lịch sử đã được giải quyết bằng cặp matched này.

## Phạm vi và kế hoạch metric — chốt hai tầng ngày 07/09/2026

Người thực hiện chọn **chỉ Tầng 2 — Hiểu câu hỏi/retrieval và Tầng 3 — Sinh/kiểm
tra câu trả lời**, theo mục 4/5 của
`data/benchmarks/edu-law-evaluation-framework-v1.md` và ADR-0021. Phần này thay các
đề xuất rộng hơn về đánh giá trong review 06/09 bên dưới. Phạm vi đã xác nhận;
config, gold annotation, ngân sách mẫu, lịch và phê duyệt R2/B1 vẫn chưa tự được duyệt.

### Metric nào, dữ liệu nào, task nào?

| Nhóm | Metric chính | Phụ/chẩn đoán | Gold/tập chấm | Triển khai/chạy |
|---|---|---|---|---|
| Tầng 2: phân tích câu hỏi | Route Macro-F1; Slot micro-F1 | Route Accuracy, confusion/support; Slot Exact Match; Clarification P/R/F1 | Expected route theo policy; closed slot/value và missing slots có review | T58A → T50B → T54 |
| Tầng 2: retrieval | Recall@5 theo evidence requirement groups | MRR@5; Context Precision@5 nếu đủ labels; document coverage; median/p95 latency | 130 expected grounded; exact node/quote và nhóm alternatives khóa trước run | T58 → T50A → T52/T54 |
| Tầng 3: answer | Citation Accuracy; Reasoning Accuracy; Conclusion Accuracy | Strict Answer Success = AND ba score; error taxonomy | Reference answer + gold evidence + output + actual context, judge được human-calibrate | T58 → T50C → T59A → T52/T53/T54 |
| Tầng 3: verifier | Verifier F1, positive = answer có lỗi | Precision/Recall; FAR/FRR; independent Repair Success Rate | Held-out valid/invalid challenge set; nhãn lỗi/repair eligibility độc lập verifier | T50D + T60 → T54 |

Công thức và tình huống biên nằm tại framework mục 4/5/9/10, không tạo thêm một
bộ generic faithfulness/correctness judge trùng ba answer score. Chi tiết phải
được khóa trong protocol T59, cài đặt và kiểm bằng fixture tính tay; việc ghi
tên metric ở đây không có nghĩa `eval_harness` đã hỗ trợ chúng.

### Phân tích và cải tiến so với framework gốc

1. **Route không có mẫu số 150 mặc định.** Giữ 150 câu nhưng mục tiêu route có
   135 nhãn (130 grounded + 5 general); clarification/abstention không bị ép route.
   Route gold theo policy/rationale, không đổi theo retriever thắng trên test.
   Slot micro-F1 cần annotation đầy đủ cả case không có slot để bắt hallucination.
2. **Recall phải có nghĩa vụ bằng chứng rõ ràng.** Một group được thỏa bởi một
   phương án đầy đủ; acceptable ID không thay mọi required group. Top-5 đếm unit
   cuối, coverage phải còn trong context thực dùng, không suy bằng prefix ID.
3. **Context Precision@5 giữ mẫu số 5**, nhưng chỉ là precision theo unit, không
   phải tỷ lệ token hữu ích trong một Điều dài. UNJUDGED không tự là irrelevant;
   cần relevance review hoặc khai báo NOT_EVALUATED cho metric phụ trước final run.
   Đã chọn chấm nhưng còn thiếu relevance label phải ghi INCOMPLETE.
4. **Ba answer score tách riêng.** Expected non-grounded là N/A; expected grounded
   nhưng không trả lời/generation fail là 0, không biến thành N/A để tăng accuracy.
   Judge failure phải giải quyết hoặc để report incomplete, không tự gán điểm.
5. **Verifier cần gold độc lập.** FAR = FN/(TP+FN), FRR = FP/(TN+FP). Repair thành
   công phải được đối chiếu lại nguồn/rubric, không lấy verifier tự PASS làm gold.
   So output trước/sau verifier, không trộn stage hoặc coi abstain là sửa answer đúng.
6. **Đúng phạm vi hai tầng.** Không lập gold riêng hoặc công bố Legal Data/Tree
   Accuracy, Entity/Relation F1, Mapping Accuracy, Behavior Accuracy hay E2E Success.
   T57 kiểm baseline; T38/T49 kiểm workflow/browser vẫn giữ như gate kỹ thuật.

### Thí nghiệm RAG và component còn lại

- **A/T52:** B1 dense-only, B2 dense+lexical, B3 Entity Graph-guided và Ours
  adaptive routed trên cùng grounded IDs và cùng output stage; báo retrieval +
  ba answer score. B2/B3 phải có config/algorithm được T59 khóa; S0/H1 tùy chọn.
- **C/T54:** route/slot/clarification và retrieval/answer của Ours trên từng subset;
  verifier F1/FAR/FRR/repair trên challenge riêng. C vẫn dùng workflow thật nhưng
  **không còn metric tổng Tầng 4**. Ours và B1/B2/B3 so paired để phân tích workflow.

### Lát triển khai scorer T50A/T50C — 18/09/2026

- Đặt scorer và contract thuần trong `packages/eval_harness/src/edu_law_eval/`,
  không ghép vào runtime `CitationVerifier` hoặc sửa pilot Recall theo ID đã phát hành.
  Test nằm trong `packages/eval_harness/tests/`; README của package ghi API và
  phạm vi sử dụng. Report development/final về sau thuộc `data/reports/` và phải
  có manifest/hash; test/nháp ghi vào `tmp/`, không ghi đè report cũ.
- T50A: chấm top-5 unit context cuối theo requirement group `anyOf`/`allOf`,
  exact/explicit text coverage, relevance/MRR và P@5 với `UNJUDGED`. Dùng fixture
  tính tay trước; không đọc benchmark test để hiệu chỉnh.
- T50C: chấm từng answer bằng ba score 0/1, kiểm citation metadata độc lập trước
  judge, tách N/A/no-answer/evaluation-failed và PRE/POST. Adapter FPT dùng
  `DeepSeek-V4-Flash`, gửi `temperature=0` cho mọi call/retry; fake provider trong
  unit test, không gọi live. Lưu model, decoding và prompt hash, không lưu key.
- Thứ tự: contract/test RED → scorer retrieval GREEN → judge contract/test RED →
  adapter/aggregation GREEN → test/lint/type check → cập nhật status/todo. T50
  runtime/report wiring và T59A human calibration vẫn chờ gold/protocol đã khóa.

Kết quả lát code: T50A/T50C scorer trên fixture/development đã triển khai và
kiểm bằng 52 test của `eval_harness`, Ruff, mypy và full suite 608 test (một
warning Starlette). Hai task tổng vẫn mở để nhận gold/protocol khóa và nối report
T50; chưa chạy API judge live hoặc tạo điểm benchmark cuối.

### Thứ tự khả thi và đầu ra kiểm chứng

```text
T58 (gold QA) → T58A (semantic labels) → T59 (protocol/rubric)
F05 + T59 → T57 (gate kỹ thuật + phê duyệt R2 hiện hành)
T57 + T58A + T59 → T15–T17 → T18 (B1) → T60 (verifier challenge)
T58/T58A + T59 → T50A/T50B/T50C/T50D (scorer độc lập trên dev)
T50C + T50D → T59A (human calibration + khóa judge)
T18 + T38 + T50A–T50D + T59A → T50 (runtime/report integration)
T50 → T52; T50 + T51 + T42/T43 → T53
T50 + T52 + T60 → T54 → T55 (báo cáo chỉ metric Tầng 2/3)
```

Gate protocol T59 đi trước authoring; calibration T59A đi trước **chạy test**,
không chặn vô lý việc soạn gold trong khi generator/verifier còn phát triển.
Development fixtures và held-out verifier variants không được lẫn question family.

Ngân sách annotation đề xuất: giữ 150 QA case; semantic labels gắn trên chính
các case đó; 20 cặp verifier valid/invalid (40 fixture) là bộ riêng; tối thiểu
20 dev output calibration và 30 final output human audit. Đây là mốc khởi điểm
cần xác nhận nguồn lực, không phải cỡ mẫu đủ chứng minh mọi lỗi. T59 phải ước tính
generation/judge calls theo condition/stage; không tự thêm S0/H1/ensemble judge.
Phần thời gian bỏ metric Tầng 1/4 ưu tiên cho kiểm gold, calibration và viết báo cáo.

## Kết luận review và kế hoạch còn lại — 06/09/2026

**Đánh giá:** kiến trúc và nền retrieval đã có, nhưng kế hoạch cũ chưa đủ để bảo
đảm chatbot trả lời đúng hoặc kịp nộp báo cáo. Các mục lịch sử phía dưới mô tả việc
đã làm, không phải bằng chứng gold/end-to-end. Bỏ 9B và deadline 20/11/2026 đã được
người thực hiện yêu cầu (ADR-0020); lịch và backlog bổ sung dưới đây là **đề xuất
chờ xác nhận**, không thay cho phê duyệt checkpoint hay cho phép chạy live.

Hiện hành: Clean Tree v1.1 có 1.513 node; Graph v4.2 có 1.664 entity/2.574 relation;
index có 164 Điều. F01–F05 đã qua 313 test/Ruff/mypy và paired development pilot.
Recall@5 Standard/Hierarchical là 0,7708/1,0000 trên **16 câu grounded trong bộ 22
câu development**. Đây là kết quả trên dữ liệu đã dùng phát triển; không phải độ
chính xác trả lời, semantic quality của toàn graph hoặc kết quả trên 150 câu test.

Những khoảng trống cần xử lý trước khi tuyên bố chất lượng:

1. **T57 — nguồn và baseline mới:** kiểm chứng mẫu PDF/Tree/quan hệ theo nguồn;
   phân biệt human review với LLM/assistant review. Lock R2-v2 cũ gắn Graph v4.1,
   không thay được lock mới sau sửa evidence. F03 hiện kiểm đường dẫn, chưa phải
   đầy đủ kiểm hash nội dung/index trước runtime.
2. **T58 — gold QA contract:** schema T13 hiện có nhãn/evidence ID nhưng chưa có
   reference answer, user context, quote và nhóm căn cứ thay thế. Cần contract và
   validator trước khi soạn 150 câu; candidate/silver chưa phải gold.
3. **T59/T50 — protocol và scorer sớm:** thống nhất metric Tầng 2/3 với A/B/C;
   chấm riêng Citation Score, Reasoning Score, Conclusion Score; calibration
   judge/reviewer trước final run. Không chờ API/web xong mới viết metric harness.
4. **So sánh công bằng:** Standard hiện `reranker: DISABLED`, Hierarchical dùng
   token-overlap final rerank. Spec 8.2 yêu cầu cùng reranker, nên cần chốt protocol
   trên dev: matched rerank để tuân spec, hoặc ADR sửa thành so sánh toàn pipeline.
   Không quy mọi chênh lệch cho graph khi còn khác fusion/rerank/expansion.
5. **Runtime/citation:** generator phải gắn claim tới đúng Điều/Khoản/Điểm trong
   evidence thực sự; verifier kiểm support chứ không chỉ kiểm ID tồn tại. Clarify
   cả chủ thể/chương trình/văn bản khi thiếu thông tin có thể làm đổi kết luận,
   không biến mọi câu thành câu hỏi khóa/năm.
6. **Tiến độ:** làm vertical slice Standard QA và pilot QLoRA trong tháng 9;
   viết báo cáo từ tuần đầu, không dồn ba thí nghiệm và viết vào hai ngày cuối.

Thứ tự nền của review 06/09 (chi tiết mới hơn xem sơ đồ metric 07/09 ở trên):

```text
F05 → T57 (audit + lock + người thực hiện duyệt R2 hiện hành)
T13 → T58 (gold schema) → T59 (protocol/rubric) → T50A (scorer dev)
T59 → T57 (chốt protocol trước freeze; audit nguồn có thể làm sớm)
T57 + T58 + T59 → T15–T17 → T18 (B1)
T31/T32 → T36/T37 → T33–T35/T38 → T45/T46 → T48/T49
T39/T40 → T41 (pilot sớm) → T42/T43 → T53
T18 + T38 + T50A → T50 → T51–T54 → T55
T55A (viết từ đầu) → T55B (bản đầy đủ) → T55C (phản hồi) → T55
```

Các nhánh có thể xen kẽ theo dependency, không đợi xong cả benchmark mới viết
runtime. Không dùng test benchmark để chọn prompt/router/model/checkpoint.

## Đợt sửa sau review — 06/09/2026

Người thực hiện đã yêu cầu lập plan và sửa năm vấn đề review. Bổ sung vào kế hoạch
hiện có, không bỏ các task sản phẩm/benchmark còn mở.

1. **F01:** Lưu thứ tự các mảnh nguồn khi parse; ghép evidence theo nguồn và đồng
   nhất phạm vi nội dung/trang của SourceResolver. Không sửa nội dung pháp lý.
2. **F02:** Chấm exact evidence thay vì suy luận từ prefix ID; chỉ tính coverage của
   aggregate khi có danh sách node thực sự được bao phủ. Acceptable evidence phục vụ
   relevance, không tự thay thế mọi required evidence trong câu hỏi nhiều ý.
3. **F03:** Chặn pilot trộn Graph/Mapping/Tree/config trước khi mở index hoặc encoder.
4. **F04:** Bác có chọn lọc ba cạnh DEFINED_IN sai đã xác minh; xuất Graph/Mapping mới
   với review audit ghi rõ assistant review, không giả danh human review.
5. **F05:** Xuất bộ artifact sửa lỗi riêng, kiểm tra hash/link, rebuild index và pilot
   nếu môi trường cho phép; kết quả cũ giữ nguyên và không đại diện code mới.

Thứ tự: F01 → F02/F03 → F04 → F05. Test hồi quy chạy trước fix; full pytest, Ruff,
Mypy và kiểm tra artifact sau cùng. Không gọi API LLM, không đọc `.env`, không ghi
đè Clean Tree/Graph v4.1/index/báo cáo lịch sử. Không tự duyệt benchmark/R2 mới.
Rủi ro chính là đổi hash dây chuyền: giữ ID/nội dung/review node cũ, chỉ bổ sung
thông tin thứ tự; mọi artifact mới phải trỏ cùng Tree mới.

## Kiểm soát tài liệu

| Trường | Giá trị |
|---|---|
| Trạng thái | Phạm vi nền/model và hai tầng đánh giá đã xác nhận; protocol implementation/lịch/gate còn mở |
| Tên đề tài | Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng |
| Đặc tả | `docs/specs/adaptive-legal-tree-graph-rag-spec.md` v0.18.0 |
| Ngày cập nhật | 2026-09-07 |
| Thời gian còn lại | 07/09–20/11/2026: 75 ngày lịch; gồm cả viết và sửa báo cáo |
| Task chi tiết | `tasks/todo.md` |
| Gate còn mở | T57/T59/T59A: baseline, protocol, judge; lịch/nguồn lực cần xác nhận |

## Tổng quan

“Truy vấn” trong đề tài gồm cả truy xuất đúng tài liệu/đoạn bằng chứng và trả lời
hỏi–đáp dựa trên bằng chứng đó. Corpus chỉ có ba quy chế 3079/2010, 5115/2014 và
3626/2022.

Phương pháp RAG thích ứng giữ nguyên thiết kế đã thống nhất:

```text
Clarification
    → Routing
        → STANDARD_RAG
        → HIERARCHICAL_RAG (Legal Tree–Graph)
        → GENERAL_LLM
    → Grounded Answer & Citation Verification cho hai nhánh RAG
```

Demo dùng model API; không có nhánh training hoặc ACD theo ADR0097.

## Nguyên tắc

- Dữ liệu sạch, provenance và citation canonical là nền tảng không được cắt.
- Standard và Hierarchical RAG dùng cùng clean corpus/content representation.
- Entity/relationship retrieval luôn ánh xạ về tree node cung cấp evidence.
- Workflow có typed state, edge rõ và repair tối đa một lần.
- General LLM chỉ cho câu rõ ràng ngoài miền, không retrieval/citation ĐHQGHN.
- Câu trong phạm vi thiếu evidence phải abstain, không chuyển General LLM.
- Development set dùng để tune; benchmark test khoảng 150 câu chỉ dùng đánh giá.
- Chỉ evaluation contract và development set 20–30 câu đi trước retrieval; benchmark
  đầy đủ được biên soạn sau R2, khi Standard/Hierarchical config đã khóa.
- Thí nghiệm retrieval và thí nghiệm model tách nhau để quy nguyên nhân.
- Mỗi task hoàn thành trong một phiên tập trung và chạm tối đa khoảng năm file.

## Quyết định kiến trúc

1. **Corpus khóa:** đúng ba canonical document; text 3626 chỉ hỗ trợ extraction.
2. **Cây phân cấp:** Document→DocumentPart→Chapter→Section→Article→Clause→Point,
   chỉ lưu cạnh `CONTAINS`; toán tử parent/children/siblings được suy ra.
3. **Entity graph giới hạn:** bốn entity và sáu relation theo ADR-0013,
   JSON/NetworkX, không Neo4j trong MVP.
4. **Standard RAG:** dense + lexical retrieval, RRF/fusion và optional reranker.
5. **Hierarchical RAG:** entity graph traversal, entity–tree mapping, tree expansion
   và hợp nhất candidate trước final rerank.
6. **Adaptive workflow:** Clarification và Router chọn ba nhánh có giới hạn.
7. **Grounded verifier:** claim/citation/evidence/applicability; repair một lần.
8. **General LLM tách biệt:** answer mode/notice riêng, citations rỗng.
10. **Demo API:** provider adapter có validation, không phụ thuộc training.
11. **Benchmark test-only:** khóa bằng hash và kiểm leakage.
12. **Kết quả âm hợp lệ:** không đổi benchmark/rubric để che kết quả.
13. **Thứ tự thực hiện:** T12 → T19 → T13–T14 → T20–T23 → T24–T30
    → T30A–T30N/F01–F05 → khóa và phê duyệt R2 hiện hành → T15–T18.
    Benchmark chưa được biên soạn; bổ sung T57–T59 theo review ở đầu tài liệu.
14. **LLM extraction graph:** toàn bộ candidate entity/relation ở T25–T26 do LLM
    sinh; deterministic validator và human-review gate vẫn bắt buộc theo ADR-0007.
15. **Graph review/publish:** LLM vòng hai chỉ đề xuất; final decision và override
    được reviewer proxy xác nhận, khóa bằng hash. Chỉ candidate `APPROVED` với
    evidence/endpoint hợp lệ được publish theo ADR-0011.
16. **Tổ chức source:** `rag_engine` là modular monolith theo capability; Graph v4.2
    là implementation canonical, còn phiên bản cũ chỉ được giữ ở artifact/config và
    Git history theo ADR-0018.

## Sơ đồ phụ thuộc nền (lịch sử; phần còn lại xem sơ đồ đầu tài liệu)

```text
T01–T04  Phạm vi, repo, baseline pipeline
    │
    ▼
T05–T12  Ba PDF → clean nodes → hierarchy tree → quality gate
    │
    ▼
T19       Retrieval contracts
    │
    ▼
T13–T14   Evaluation contract + development set 20–30 câu
    │
    ├──────────────────────────────► T39–T43 QLoRA/SFT branch
    ▼
T20–T23   Standard RAG + source resolver
    │
    ▼
T24–T30   Entity graph + mapping + Hierarchical RAG
    │
    ▼
T30A–T30N Graph-quality v4.1 + khóa kỹ thuật R2-v2 (xong, chờ phê duyệt)
    │
    ├──────────────► T15–T18 Benchmark khoảng 150 câu + lock B1
    ▼
T31–T38   Provider + Clarification + Routing + verifier
    │
    ▼
T45–T49   API + web + browser E2E
    │
    └──────────────┬──────────────────────────┐
                   ▼                          ▼
        Locked benchmark + runtime    Qwen Base/SFT artifacts
                   └──────────┬───────────────┘
                              ▼
                           T50–T55
                           Experiments + thesis + defense
```

## Lát cắt dọc

### A — Một văn bản từ PDF tới evidence

Canonical PDF đi qua extraction, normalization, segmentation và tree validation;
một clean node mở được đúng trang nguồn và có thể được index/retrieve.

### B — Một câu hỏi Standard RAG có citation

Dense/lexical candidate được fusion/rerank, trả `Evidence`, sinh answer và citation
có thể mở source detail mà chưa cần graph/workflow đầy đủ.

### C — Một câu hỏi Hierarchical Tree–Graph

Query entity → graph traversal → entity–tree mapping → tree expansion → hybrid
candidate → rerank. Mọi evidence cuối có trace giải thích được.

### D — Một workflow thích ứng hoàn chỉnh

Clarification/Router chọn Standard, Hierarchical hoặc General; grounded verifier
chỉ xử lý hai nhánh RAG và abstain khi evidence không đủ.

### E — Một so sánh model cố định evidence

Cùng một evidence context được đưa cho Qwen 2B/4B Base và SFT; kết quả ghi
manifest/hash/compute và không phụ thuộc retrieval khác nhau.

### F — Demo và báo cáo

API/web dùng chính workflow đã đánh giá; báo cáo tái lập ba thí nghiệm retrieval,
model và các component của adaptive workflow, chỉ metric Tầng 2/3.

## Giai đoạn và checkpoint

### Giai đoạn 0 — Phạm vi và nền tảng (`T01–T04`)

- Đồng bộ intent/spec/ADR/plan theo tên đề tài nhưng giữ phương pháp cũ.
- Dọn repo/README/AGENTS và ghi baseline pipeline hiện có.

**Checkpoint F0:** tài liệu thống nhất, code/test có checkpoint Git, pipeline hiện
tại có test/lint/typecheck xanh và không lộ secret.

### Giai đoạn 1 — Corpus sạch và hierarchy tree (`T05–T12`)

- Clean schema/golden fixture, inventory và extraction/VLM.
- Normalization, segmentation, stable ID và deterministic validation.
- Qwen text LLM phát hiện ca đáng ngờ sau candidate Tree; finding có bằng chứng được
  human review trước quality gate/publish.
- Sinh `review-suggestions.json` bằng một lượt adjudication độc lập để gom bằng
  chứng, gợi ý quyết định và hàng đợi rủi ro; artifact này không có quyền sửa
  `human-review.json` hoặc mở quality gate.
- Publish clean dataset và tree artifact có quality gate.

**Checkpoint F1:** đúng ba document, 3626 không duplicate, không pending/failed,
mọi node/tree path truy vết được tới canonical page.

### Giai đoạn 2A — Retrieval contract (`T19`)

- Khóa `RetrievalRequest`, `Evidence`, trace và `Retriever` protocol dùng chung
  cho Standard/Hierarchical mà chưa phụ thuộc backend.

**Checkpoint C1:** fake Standard/Hierarchical retriever cùng đạt contract tests và
public types qua mypy strict.

### Giai đoạn 2B — Evaluation contract và development set (`T13–T14`)

- Benchmark schema, sampling/rubric, leakage validator và development set nhỏ
  khoảng 20–30 câu.
- Chưa biên soạn hoặc chạy benchmark test khoảng 150 câu ở giai đoạn này.

**Checkpoint D1:** development set được review, đủ nhóm route/evidence cần cho
pilot và được tách khỏi benchmark/SFT.

### Giai đoạn 2C — Standard RAG (`T20–T23`)

- Retrieval contracts, pilot embedding/reranker, index idempotent.
- Dense+lexical/RRF baseline và source resolver.

**Checkpoint R1:** direct cases lấy đúng node top-k và citation/source detail phân
giải được; Standard config được khóa làm đối chứng.

### Giai đoạn 3 — Entity graph và Hierarchical RAG (`T24–T30`)

- T24–T30 đã hoàn tất và khóa theo ADR-0012: clean graph/mapping đi qua bounded
  traversal, Tree expansion, hybrid fusion và final rerank có trace.
- Paired pilot development đạt Hierarchical Recall@5 `1,0000` so với Standard
  `0,7708`; review mẫu đã chấp nhận, benchmark chưa được dùng để tune.

**Checkpoint R2 — đạt:** mọi hierarchical evidence có supporting tree node và trace;
hop/node limit được thực thi; lỗi pilot được phân tích và config/hash đã khóa.

### Giai đoạn 3A — Cải thiện chất lượng Tree–Graph v4.1 (`T30A–T30N`, hoàn tất kỹ thuật)

Audit read-only ngày 27/08/2026 xác nhận Clean Tree có 1.513 node thuộc đúng ba
component văn bản, không orphan, cycle, node cô lập hoặc mapping dangling. Vì vậy
không rebuild/sửa nội dung Tree nếu không xuất hiện lỗi evidence mới; Tree chỉ cần
quality gate tái lập và lớp provenance để trực quan hóa.

Điểm cần cải thiện nằm ở Entity Graph và entity resolution:

- 111/854 entity có degree 0, gồm 106 `LEGAL_CONCEPT` và 5 `PROVISION`;
- khi bỏ `MAPPED_TO`, 565 entity không có cạnh ngữ nghĩa; 454 `PROVISION` chỉ có
  kết nối cấu trúc tới `DOCUMENT`;
- 106/220 `LEGAL_CONCEPT` chưa có `DEFINED_IN`, trong khi nhiều điều khoản đang
  quy định quyền/nghĩa vụ/điều kiện về khái niệm chứ không định nghĩa khái niệm;
- có 248 phrase canonical/alias trỏ tới nhiều entity trong resolver hiện tại,
  gồm 40 phrase trỏ tới nhiều `LEGAL_CONCEPT`; tie hiện có thể phụ thuộc entity ID;
- sáu `PROVISION` không có `MAPPED_TO`: hai provision thật bị extraction bỏ sót,
  một provision có candidate evidence sai và ba entity là nhắc tới document cũ
  nhưng bị phân loại thành `PROVISION`.

Hướng v2 đề xuất:

1. Giữ `DEFINED_IN` nghiêm ngặt và bổ sung `REGULATES` theo hướng
   `PROVISION → LEGAL_CONCEPT` chỉ khi evidence trực tiếp đặt ra quyền, nghĩa vụ,
   điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả pháp lý.
2. Dùng LLM tạo toàn bộ candidate semantic relation v2; rule chỉ validate. Review
   LLM vòng hai và reviewer proxy vẫn là gate trước publish.
3. Hợp nhất `LEGAL_CONCEPT` đồng nghĩa bằng canonical existing ID, lưu redirect và
   gộp evidence; không dùng cạnh `SAME_AS` để che duplicate.
4. `SUPPORTED_BY` chỉ là cạnh provenance ảo suy từ `entity-tree-mapping.json`,
   không phải relation pháp lý và không được tính vào semantic connectivity.
5. Entity chưa có semantic relation vẫn được giữ làm `RETRIEVAL_ONLY` với lý do,
   không bị xóa khỏi catalog và không được dùng để mở rộng graph tùy ý.
6. Báo riêng full/semantic/grounding connectivity; không tối ưu giant component
   bằng `MAPPED_TO`, provenance hoặc co-occurrence edge.
7. Coverage repair dùng closed disposition, để LLM tạo candidate và review vòng
   hai; publisher chỉ cộng relation `APPROVED` vào Graph v2 và bắt buộc ownership
   `PROVISION → DOCUMENT` đúng một-một theo nguồn.

**Checkpoint GQ0 — đạt ngày 27/08/2026:** người thực hiện đã duyệt ontology/lớp
graph, task và quality gate. T30A đã khóa baseline hash-bound; ADR/spec được cập
nhật ở T30B trước khi gọi LLM từ T30C.

**Checkpoint GQ1 — đạt ngày 27/08/2026:** T30D đã review đủ 253 identity case,
reconcile hai nhóm redirect xung đột, không merge ba cụm khác phạm vi và reject ba
document mention bị gán nhầm `PROVISION`. Canonical set có 839 entity, 12 redirect
đã flatten và gộp evidence. Năm phrase còn mơ hồ đều được khai báo tường minh;
resolver chỉ nhận cả nhóm khi đủ ngân sách kết quả, không cắt lấy một entity theo
thứ tự ID.

**Checkpoint GQ2 — đạt:** Tree/mapping vẫn toàn vẹn; mọi isolate được phân loại;
relation mới đạt precision review; graph/resolver không có ambiguity âm thầm hoặc
regression top-5 trên development set.

**Graph v3 repair — hoàn tất ngày 27/08/2026:** 30/30 coverage context được xử lý,
8 relation mới qua review, quality audit `PASS`; full isolate giảm 22→17 nhưng 320
semantic isolate được giữ trung thực. Trực quan hóa Full/Semantic/Grounding không
dùng cạnh provenance để làm đẹp semantic metric. T30G và paired pilot T30I vẫn là
gate tiếp theo trước benchmark.

**Graph v4 closed coverage — đã duyệt ngày 28/08/2026:** thực hiện T30J–T30M trước
T30G/T30I. Entity extraction chạy hai pass, chia context theo nhóm target Tree node
nhỏ và bắt buộc đúng một disposition/target. Sau canonical review, sáu relation
được trích xuất/review lại và Graph/Mapping v4 được full rebuild; Graph v3 giữ làm
baseline. Isolate còn lại phải được phân loại có chọn lọc, với gate
`unclassifiedIsolateCount = 0`, không ép tổng isolate về 0.

**Graph v4 final — hoàn tất kỹ thuật ngày 30/08/2026:** Relation v4 đạt 405/405,
2.388/2.406 candidate được duyệt và precision sample đạt 100%. Selective isolate
audit phân loại đủ 399 case; 178 relation repair cùng 10 ownership edge đã qua
LLM/review được publish. Graph final có 1.667 entity/2.576 relation, mapping phủ
1.250/1.250 `PROVISION`, quality `PASS`; 7 full isolate còn lại đều có disposition
`JUSTIFIED_RETRIEVAL_ONLY` và giant component đạt 99,58%.

**Graph v4.1 selective cleanup — hoàn tất ngày 30/08/2026:** bảy full isolate được
tái phân xử theo ADR-0017. Hai relation được DeepSeek-V4-Flash đề xuất; review vòng hai
duyệt một `REGULATES` và bác một `DEFINED_IN`. Publisher giữ 3 retrieval-only, gộp 1,
retire 2 và thêm 1 relation, tạo Graph 1.664 entity/2.577 relation cùng mapping/redirect
đồng bộ. Quality `PASS`, còn 3 full isolate/209 semantic isolate và giant component
99,82%. Paired pilot hai lần giữ cùng signature, Recall@5 `1,0000`, không regression
so với v4.

**Checkpoint R2-v2 — sẵn sàng phê duyệt ngày 30/08/2026:** paired pilot Graph v4.1
final đạt Hierarchical Recall@5 `1,0000`, không regression top-5 và có cùng result
signature qua hai lần chạy. Artifact/config/hash đã được khóa kỹ thuật trong
`r2-lock-v2.json` ở trạng thái `READY_FOR_USER_APPROVAL`. Chưa bắt đầu T15–T18
cho tới khi người thực hiện phê duyệt checkpoint.

**Lưu ý 06/09:** R2-v2 ở trên là hồ sơ lịch sử v4.1. Sau F01–F05, phải khóa và
duyệt bộ v4.2; không chỉ duyệt lại hồ sơ cũ để mở benchmark. Quality `PASS`,
precision sample lịch sử hoặc review proxy không đồng nghĩa full human audit.

### Giai đoạn 3B — Biên soạn và khóa benchmark (`T15–T18`)

- Giữ nguyên sampling/rubric đã định ở T13, biên soạn/review khoảng 150 trường hợp.
- Không dùng benchmark để thay đổi content representation, retrieval, graph,
  traversal hoặc prompt/config đã khóa tại R2.

**Checkpoint B1:** manifest/hash benchmark khóa, route/evidence/citation rubric đủ,
không overlap development/SFT và chưa chạy final evaluation.

### Giai đoạn 4 — Adaptive workflow (`T31–T38`)

- Provider adapter/fake provider; query-time tạm dùng `DeepSeek-V4-Flash` qua FPT
  theo ADR-0024, không dùng Qwen 2B/4B ở runtime này.
- Clarification, Routing, General LLM, grounded generator/verifier.
- Bounded state graph và integration test các hành vi.

**Checkpoint A1:** Standard, Hierarchical, General, Clarification và Abstention đi
đúng edge; General không citation; repair không quá một lần.


### Giai đoạn 6 — API và web (`T45–T49`)

- Health/answers/source/SSE API.
- Typed web client, chat/citation/source/trace/error states.
- Browser E2E và live-provider smoke opt-in.

**Checkpoint P1:** luồng bảo vệ chạy trên Chromium bằng fake provider, sau đó smoke
test live provider có kiểm soát.

### Giai đoạn 7 — Đánh giá và hoàn thiện (`T50–T55`)

- Scorer T50A–T50D, calibration T59A, verifier fixtures T60 và fixed contexts.
- Thí nghiệm A B1/B2/B3/Ours theo ADR-0025.
- Thí nghiệm C component Tầng 2/3 của Ours + verifier; không có E2E Success metric.
- Phân tích lỗi, tài liệu tái lập và diễn tập bảo vệ.

**Checkpoint E1:** mọi số liệu truy vết tới artifact hash; báo cáo kết quả âm trung
thực; demo có phương án provider/offline dự phòng.

## Lịch còn lại tới 20/11/2026 — đề xuất cần xác nhận nguồn lực

Giả định **14 giờ tập trung/tuần ngoài giờ làm**, chưa được người thực hiện xác
nhận: ví dụ ba tối × 2 giờ + cuối tuần 8 giờ. Tổng năng lực khoảng 150 giờ;
xếp 128 giờ việc chủ động, giữ khoảng 22 giờ dự phòng. Bảng là ngân sách mục tiêu,
không phải ước lượng đã đo. Review 150 câu có thể cần riêng 20–30 giờ; nếu phải
soạn tay từ đầu hoặc thiếu reviewer/compute thì ngân sách này có thể không đủ.

| Tuần | Triển khai/kiểm chứng (giờ) | Viết báo cáo (giờ) | Đầu ra dự kiến |
|---|---|---|---|
| 07–13/09 | Gate/lock mới, gold QA + semantic schema/protocol, provider/state (10) | Đề cương, mục tiêu, giới hạn hai tầng (2) | T57–T59/T58A có quyết định/gate; không tự coi đã duyệt |
| 14–20/09 | Scorer retrieval/semantic trên dev, direct batch, SFT data, generator (10) | Dữ liệu và phương pháp (2) | T50A/T50B có fixture; SFT pilot sẵn sàng |
| 21–27/09 | Review batch tiếp, Standard QA/verifier smoke, pilot 2B + 4B feasibility (10) | Pipeline và sơ đồ hệ thống (2) | Vertical slice QA; biết rủi ro compute trước tháng 10 |
| 28/09–04/10 | Hoàn tất/review 150 câu, B1; clarification/router (10) | Thiết kế benchmark và rubric (2) | B1 nếu đủ human review, không nâng silver thành gold |
| 05–11/10 | Workflow/API, scorer answer/verifier, challenge T60, train xen kẽ (9) | Chương thiết kế/phương pháp (3) | A1; T50C/T50D và nhãn verifier sẵn sàng |
| 12–18/10 | Web/E2E, hai adapter, calibration T59A, harness/fixed context (9) | Thiết lập thí nghiệm (3) | P1/M1; judge đủ điều kiện khóa, bốn condition |
| 19–25/10 | Dry run trên dev, sửa lỗi, đóng băng code/config (8) | Hoàn thiện chương 1–3 và bảng trống (4) | Code freeze 25/10; không tune bằng test |
| 26/10–01/11 | Chạy A/B/C, kiểm completeness, audit kết quả (8) | Ghi kết quả và phân tích lỗi (4) | Result freeze 01/11, lưu manifest/hash |
| 02–08/11 | Tái lập mẫu, kiểm bảng/số liệu (3) | Ghép và hoàn thiện bản đầy đủ (9) | Gửi bản đầy đủ cho giảng viên trước/hết 08/11 |
| 09–15/11 | Demo fallback và diễn tập (2) | Nhận phản hồi 09–13/11, sửa báo cáo (10) | Bản gần cuối; không thêm feature |
| 16–20/11 | Kiểm gói bàn giao/demo (2) | Rà citation/format, bản cuối và nộp (6) | Chốt 19/11; nộp 20/11 |
| **Tổng** | **81 giờ** | **47 giờ** | **128 giờ chủ động + khoảng 22 giờ dự phòng** |

Các task scorer mới là phân rã công việc T50, không phải sáu thí nghiệm mới. Tuy
nhiên semantic annotation/verifier challenge/calibration cần đo thời gian thực ở
T59; tổng 128 giờ là ngân sách mục tiêu chưa tái ước lượng, không cam kết đã đủ.

Nếu chỉ có 8–10 giờ/tuần, không nên cam
kết toàn bộ phạm vi này đúng hạn; cần thương lượng nguồn lực/cắt phần tùy chọn.

Training có thể chạy ngoài giờ, nhưng setup, theo dõi, lỗi và đánh giá vẫn tính
vào ngân sách. Không tự bỏ 2B/4B, provenance, benchmark, verifier hoặc A/B/C để
giữ ngày. Nếu trượt milestone một tuần, báo lại ngay, giảm UI polish/streaming,
trial và thí nghiệm phụ trước; chưa đủ thì xin quyết định phạm vi.

## Công việc tuần tự và xen kẽ

### Bắt buộc tuần tự

- Clean schema → clean dataset → tree/index.
- Tree/graph contracts → mapping → traversal/expansion.
- Retriever contracts → workflow → API → frontend.
- Evaluation schema → development set nhỏ → Standard/Hierarchical pilot.
- Khóa retrieval/graph config tại R2 → biên soạn/review → khóa benchmark → final evaluation.

### Có thể xen kẽ

- Chuẩn bị sampling/rubric ở T13–T14; biên soạn benchmark đầy đủ sau R2.
- Frontend static states sau khi public response union được khóa.
- Viết đề cương/cơ sở lý thuyết ngay; thêm methods/figures khi contract ổn định.

## Verification strategy

- Unit/golden tests cho data, tree, graph, routing, citation và metrics.
- Contract tests cho hai retriever và mọi provider adapter.
- Fake LLM cho workflow/API/browser test xác định.
- Qdrant collection tạm và graph JSON fixture cho integration tests.
- Live provider là opt-in, không thay unit/integration tests.
- Mọi run lưu dataset/index/benchmark/prompt/model/config hash và seed.

## Definition of Done

- Acceptance criteria và verification của task đạt.
- Focused tests, lint/type/build liên quan đều xanh.
- Không sửa nguồn, mất provenance, lộ secret hoặc commit checkpoint/cache.
- Không thêm refactor/tính năng ngoài task.
- Contract/tài liệu công khai được cập nhật cùng thay đổi.
- Checkpoint lớn được người thực hiện duyệt trước giai đoạn phụ thuộc.

## Cut line quản lý rủi ro

### Bắt buộc

- Ba-document clean corpus/tree/provenance.
- Standard RAG và Hierarchical Tree–Graph RAG.
- Clarification/Router/General/Grounded verifier có giới hạn.
- Benchmark và ba thí nghiệm A/B/C.
- API/web tối thiểu hoặc giao diện demo tương đương.

### Có thể đơn giản hóa

- Toàn bộ candidate entity/relation ở T25–T26 do LLM sinh từ clean Tree có giới
  hạn; alias normalization/deduplication chỉ xử lý candidate, không tự tạo graph.
- LLM không tự sửa Tree hoặc phê duyệt graph; schema, evidence và human review
  quyết định candidate nào được dùng cho retrieval.
- Graph một hop mặc định; không Neo4j.
- Rule-based router fallback nếu LLM router không ổn định.
- Dataset SFT nhỏ hơn và ít hyperparameter trial hơn sau pilot.
- Bỏ UI polish, streaming nâng cao hoặc PDF preview đẹp.

### Sau MVP

- Corpus thứ tư, ontology rộng, Neo4j, authentication, persistence và deployment
  production.

## Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| OCR/page map hoặc phân đoạn Tree sai | Golden fixture, deterministic validator, Qwen audit có evidence, human review và chặn publish khi failed/unresolved. |
| Graph relation sai | Allowlist, supporting node, confidence/review, hop limit. |
| Hierarchical không hơn Standard | Pilot fail-fast, phân tích theo nhóm, báo âm trung thực. |
| Router/agent không ổn định | Typed schema, fake provider, fallback, bounded graph. |
| General gây hiểu nhầm | Notice bắt buộc, citations rỗng, benchmark riêng. |
| QLoRA vượt compute | Pilot 2B, cap dataset, ít trial, log compute. |
| SFT/benchmark leakage | Tách manifest/hash và validator overlap. |
| Benchmark biên soạn sau implementation gây confirmation bias | Định trước sampling/rubric, khóa config tại R2, review nguồn 100% và cấm tune bằng test. |
| Provider lỗi lúc bảo vệ | Timeout, fake/offline scenario và kịch bản dự phòng. |
| Scope phình | ADR-0001/0002/0003, allowlist và cut line. |

## Quy tắc thay đổi phạm vi

Mọi đề xuất mới phải nêu requirement/RQ phục vụ, task bị thay thế, ảnh hưởng tới
biến thí nghiệm và checkpoint. Nếu chưa rõ, đưa vào “Sau MVP”, không triển khai.

## Migration embedding 25/09/2026

ADR-0038 thay cấu hình embedding cho các lần chạy mới bằng
`bqbbao6/vietnamese-legal-embedding` revision
`8c751e8ca9395c98ad06d5afaed6281b73e29f9f`. Runtime dùng index
`standard-v1-2`; Standard/Hybrid baseline dùng cùng model và preprocessing.
KG-RAG baseline vẫn thuần graph. Mọi bảng retrieval sau migration phải được chạy lại
với manifest v1.2, không ghép số liệu cũ và mới trong cùng một cấu hình thí nghiệm.

## T73 — Sửa retrieval Tree–Graph v4.2 sau đối chiếu BookRAG (27/09/2026)

Người thực hiện đã yêu cầu lập kế hoạch rồi triển khai các lỗi trong
`tmp/bookrag-v4-2-review/review.md`. Giữ nguyên corpus, Tree v1.1, Graph/mapping
v4.2, redirect, ontology, embedding, config ngân sách và artifact lịch sử.

1. T73A: test RED rồi sửa phrase boundary, ngữ cảnh alias ký hiệu và location
   alias chưa đủ cụ thể; scope entity trước khi chọn seed, giữ ambiguity trong scope.
2. T73B: giữ relevance order của source khi map Tree → entity, không lấy ancestor
   DOCUMENT làm seed; scope seed/edge/graph mapping trước budget; neighbor dùng
   relevance câu hỏi trước tie-break ID. Không tăng hop/node limit.
3. T73C: expansion dành quota cho Article mới thực sự dùng làm evidence;
   projection/dedup/filter trước quota; ưu tiên approved reference và sibling gần
   nguồn. Raw Tree expansion vẫn giữ contract cho caller cũ.
4. T73D: focused/full offline tests, Ruff/mypy; paired development pilot trên
   index cache hiện có, report mới trong tmp, so sánh cùng artifact trước/sau;
   audit hash, README/spec/status và ghi đúng giới hạn của phép đo.

Mỗi lát chạy test trước khi qua lát tiếp. Không tune theo gold/test QA, không dùng
case ID/Điều/câu hỏi benchmark trong production. Synthetic fixtures kiểm quota,
scope, ambiguity, trace và deterministic order; probe 40 câu chỉ là diagnostic.
Không gọi LLM/VLM/judge live. Cải thiện score không là điều kiện để sửa lại nhãn hoặc
hạ verification: nếu pilot regression thì phân tích nguyên nhân và báo trung thực.

## T74 — Tạo BookRAG Legal Index mới từ Markdown (DRAFT, 27/09/2026)

Tiếp nối review và T73 theo yêu cầu người thực hiện: dùng repo gốc `D:/BookRAG`
để tạo Tree/Graph/mapping phù hợp quy chế, rồi khảo sát retrieval cho bundle mới.
**Luồng: phân tích → kế hoạch → người thực hiện xem xét → thực hiện.**
Chưa có ủy quyền triển khai từ bản kế hoạch chưa được xem xét; không chạy API
hoặc đổi artifact/runtime trong giai đoạn này.

Kế hoạch chi tiết, phân tích nguồn code/paper, contract, 14 task có acceptance,
dependency và verification nằm tại
[bookrag-legal-index-plan.md](bookrag-legal-index-plan.md).

Hướng đề xuất: worktree BookRAG riêng; input MD có provenance → legal Tree và
BookRAG tree/crosswalk → LLM extraction theo ontology hiện hành → advanced ER
có guards và test upstream → directed relation store + GT-Link → review/export.
Primary dự kiến DeepSeek FPT; GLM chỉ cân nhắc sau pilot. Giữ v4.2 làm baseline;
so sánh matched-condition BFS/RRF, vector entity lookup, scoped PageRank và
Skyline trước khi chọn default. Không ép graph liên thông, không tự mở ontology.

Checkpoint: duyệt kế hoạch/pilot cap; Tree/provider offline; pilot và dự toán
full-run; full review/ablation; chấp thuận publication/default. Full live cost
và model backend sẽ được chốt theo dữ liệu pilot, không mặc định unlimited.

## T76 — Tích hợp BookRAG, AITeamVN 2.048

**Authorization:** người thực hiện chốt 2.048, bỏ luồng retrieval cũ và triển khai
ngay ngày 01/10/2026. Dependencies: corpus/tree v1.1, index BookRAG full corpus,
ADR-0041; quyết định mới tại ADR-0042.
**Plan:** [edu-law-bookrag-integration-plan.md](edu-law-bookrag-integration-plan.md).

- [x] Import/validate bundle tự chứa, giữ graph/mapping và provenance nguyên bản.
- [x] Sinh vector 2.048, import model pinned; query không tra benchmark cache.
- [x] Planner FPT, dense/PPR/Skyline/family selection và document scope.
- [x] Bỏ binding online cũ, bảo toàn context qua generation và repair.
- [x] Matched 69-case diagnostic và đối chiếu final visible context.
- [x] Verification cuối cùng: 633 test + focused cuối 22; Ruff/mypy PASS; live smoke/API READY.
- [ ] Nghiên cứu bổ sung: held-out mới do người thực hiện duyệt nhãn (M9).

**Acceptance:** không tái sinh graph, không mất citation/page, không fallback cũ,
unit test không gọi mạng, không đổi review_status thành human-reviewed.
**Verification:** pytest ba package + Ruff + strict mypy Python 3.12; lệnh và
evidence ở plan/báo cáo vận hành. Không đánh dấu M9 hoàn tất bằng 69 câu development.
