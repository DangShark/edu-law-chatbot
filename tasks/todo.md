# Backlog: Adaptive Legal Tree–Graph RAG

## 18/10 — T149: chấm lại trên benchmark chính (dataset T146 `5d94e440…`, user chốt) — DONE

User chốt bản `gold-300-candidates-v1.json` sửa sáng 18/10 là benchmark chính. Cần bảng thống nhất.
- [x] **T149A — retrieval 268 câu, 0 LLM:** chỉ 4 câu đổi nhóm căn cứ (dev 008, 014; held-out 064, 204);
  replay 4 câu cho mọi phương pháp với parity (evidence + điểm trên dataset cũ) — đạt hết; natives 0 call.
  Module `edu_law_eval.t149_benchmark_rescore` + test (2), receipt `tmp/t149/benchmark-rescore-v1/`.
  Kết quả 268 câu: V4 .9567/.9253/.9904; T141 .9429/.9194/.9884; B2 .9179/.9101/.9871; B3 .4945/.4059/
  .6727; BookRAG native .4736/.2501/.8921 (family .6899/.3699). Verify: ruff, mypy, pytest t149+t147 7 PASS.
- [x] **T149B — đáp án:** held-out V4 strict .748 (143), 119 câu chung .756 vs .706; dev .848 (dataset cũ;
  bỏ 4 câu grounded đã sửa .851/121). Không gọi judge mới; chấm lại dev cần user duyệt call DeepSeek.
- [x] **T149C — điểm nghẽn:** 34/36 câu trượt held-out đã đủ căn cứ (FCR=1) → nghẽn ở suy luận/sinh;
  câu hành vi 2/16; DIRECT sang BookRAG (pilot-238); gap dev→held-out ~0,10; graph đóng góp nhỏ.
  [Báo cáo](../docs/operations/t149-main-benchmark-20261018.md). Bước kế: chờ user (promote/T148/hướng
  cải thiện sinh đáp án nhánh BookRAG).

## 18/10 — T147: held-out một lần + promote; T148: câu hành vi (HIỆN HÀNH, user duyệt)

Đổi mã từ T146/T147 vì T146 đã là task rà gold 300 câu (phiên khác). Held-out dùng dataset mới
`5d94e440…` theo quyết định user tại T146; mốc T141 held-out chấm lại trên dataset mới.

Quyết định [ADR-0103](../docs/decisions/0103-heldout-promotion-and-behavior-task.md); [task plan](t147-heldout-promotion-plan.md).

- [x] **T147A — tài liệu:** ADR-0103 (tiêu chí R1/A1–A3 khóa trước khi chạy), task plan, plan/todo.
- [x] **T147B — runner `edu_law_eval.t147_heldout`** (freeze phải trùng freeze dev T145; cờ
  `--confirm-heldout-once`; thư mục mới bắt buộc → không chạy lần hai; gate R1/A1–A3). Lần chạy
  đầu 18/10 dừng ở freeze (0 call) do dataset đã đổi bởi T146 → sửa: kiểm chuỗi sửa dataset (lock +
  split.sourceRevision + archive); mốc T141 chấm lại bằng replay offline đúng pipeline T141 (cách dựng
  theo ID bị bác: lệch 23/143). Parity replay 143/143 (gold cũ = .9444/.8992/.9790 như báo cáo T141);
  mốc trên gold mới .9479/.9062/.9790. 5 test; ruff, mypy PASS.
- [x] **T147C — live held-out: KHÔNG ĐẠT (A2)** `tmp/t147/heldout-v1/` (≤ 1.700 Qwen, ≤ 350 DeepSeek): retrieval V4 143 câu; đáp án ứng viên vs
  mốc T141+COMPACT_V2 trên 159 câu. Lần dùng thứ hai của 143 câu grounded.
  Kết quả: R1 ĐẠT (V4 .9625/.9152/.9860 vs T141 chấm lại .9479/.9062/.9790). Đáp án: mốc dừng 138/159
  (TRANSPORT_STREAK; 24 câu thiếu đều là tình huống, không chạy bù). Trên 119 câu chung: strict .756 vs
  .706 (14W/8L); DIRECT 37/40 vs 38/40 → A2 KHÔNG ĐẠT, cố định (pilot-238: V4→BookRAG kết luận sai 50/50
  đúng quy chế). Hành vi 2 vs 0. 243 + 1.135 Qwen, 255 DeepSeek. Báo cáo `docs/operations/t147-heldout-20261018.md`.
- [-] **T147D — promote: KHÔNG thực hiện** (held-out không đạt theo ADR-0103); chờ user quyết định.
- [x] **T147E — báo cáo/status.**
- [ ] **T148 — câu hành vi (sau T147, chỉ dev):** A phân tích (xong sơ bộ: 9/10 câu không đủ căn cứ trả
  ANSWER thay vì status INSUFFICIENT_EVIDENCE — 5–6 câu nội dung đã đúng "không quy định", 2 câu bịa
  (pilot-243, 244); câu cần hỏi lại: APPLICABILITY_V1 chỉ kiểm quy chế/khóa, bỏ sót dữ kiện cá nhân;
  pilot-019 lỗi workflow) A phân tích 16 câu dev → B giải pháp + ADR → C profile
  OFF + đo dev (hành vi tăng, strict grounded không giảm).

## 18/10 — T146: rà nội dung bộ 300 câu theo yêu cầu user (APPLIED tại chỗ, user duyệt)

[Biên bản](../docs/operations/gold300-content-review-20261018.md).

- [x] **T146A — rà căn cứ và đáp án 300 câu:** kiểm cơ học 541/541 evidence 0 lỗi; trang khớp PDF
  2010/2022, 2014 (scan) kiểm mẫu ảnh. Kết quả 283 đạt, 2 cần sửa (pilot-008 dev, pilot-064
  held-out), 15 gợi ý nhỏ, 0 sai kết luận; mọi phép tính tính lại đúng.
- [x] **T146B — áp dụng (user duyệt sửa tại chỗ, không tạo v2):** sửa 16 câu trong
  `gold-300-candidates-v1.json`; pilot-005 giữ nguyên theo quyết định 11/10 (test khóa). Hash →
  `5d94e440…cd634`, 550 evidence; split/ledger/approval/lock chuyển sang hash mới và ghi hash trước;
  bản byte cũ ở `output/archives/benchmark-history-20261018/`. QC 0 blocker; split dựng lại cho
  đúng dev/held-out cũ.
- [x] **T146C — user chọn (b), đóng băng lại theo hash mới:** hai file
  `docs/evaluation/judge-calibration-{family,fresh-family}-plan-v1.json` chuyển `sourceSha256` sang
  `5d94e440…` và thêm `sourceRevision` (ghi hash cũ). File authored giữ nguyên; không sinh lại hay
  chấm lại calibration. `pytest packages/eval_harness/tests`: 1023 pass; 2 fail và 20 error còn lại
  trùng với kết quả chạy trên bản gốc (thiếu index ngoài repo `D:\base_line_KLTN`).
- [x] **T146D — user quyết định không chấm lại T140–T145.** Điểm đã báo cáo giữ nguyên, ghi rõ là đo
  trên bản dataset trước T146 (`ada60627…`).

## 17/10 — T145: chọn router bằng thực nghiệm + sinh đáp án có graph (HIỆN HÀNH)

Quyết định [ADR-0102](../docs/decisions/0102-adaptive-routing-and-graph-augmented-generation.md); [task plan](t145-adaptive-routing-graph-generation-plan.md).
Thay hai mục chờ của T144 (chọn cấu hình → graph-pool; live dev → T145F–H).

- [x] **T145A — tài liệu:** ADR-0102, task plan, plan/todo, Specification.
- [x] **T145B — khóa retrieval:** `configs/retrieval/bookrag-ranking-v1.yaml` (graph-pool + bundlePath
  Graph v2); env `ADAPTIVE_BOOKRAG_RANKING_PROFILE=GRAPH_PRIOR_V1` tự trỏ bundle. Replay offline 125/125
  khớp receipt T144D2. 2 test mới.
- [x] **T145C — router V4 (OFF)** (`RouterProfile.V4`, fallback Hybrid). 2 test mới.
- [x] **T145D — freeze** `tmp/t145/dev-v1/freeze.json` (16 input); preflight cấu hình PASS (Qwen
  EmpirioLabs temp 0/thinking OFF; judge `deepseek-flash` temp 0, prompt 7025b82b…). 0 call.
- [x] **T145E — sinh đáp án nhánh BookRAG:** `workflow/answer_augmentation.py` (`BookRAGAnswerProfile`
  LEGACY/GRAPH_CONTEXT_V1/PLAN_SOLVE_V1/FEW_SHOT_V1/FULL_V1; evidence map tất định; plan trong schema,
  bỏ trước khi parse), generator/engine/runtime (env `ADAPTIVE_BOOKRAG_ANSWER_PROFILE`); chỉ route
  HIERARCHICAL_RAG. Runner `edu_law_eval.t145_adaptive_dev` (memo router/planner cho G). 7 + 3 test
  mới; rag_engine 2.145 PASS; ruff, mypy PASS.
- [x] **T145F — live dev retrieval V3 vs V4** (`tmp/t145/dev-v1/`, 360 Qwen ≤ 600, 0 stop, 125/125
  READY mỗi router). Cả hai .9503/.9369/.9950 vs Hybrid T141 .9373/.9345/.9990 (no-loss với dung sai).
  V3 gửi BookRAG 29/125 (đúng 29 câu so sánh); V4 gửi 77/125 (29 so sánh + 44/59 tình huống + 4/37
  tra cứu). Retrieval hòa → chọn router theo đáp án (G/H).
- [x] **T145G — ablation đáp án** (`tmp/t145/dev-v1/answers*`, 77 câu V4→BookRAG, 1.015 Qwen ≤ 1.800,
  376 DeepSeek ≤ 500, memo 316/308, 0 stop). Strict: A0 .675, A1 graph .714 (7W/4L), A2 plan-solve
  .805 (12W/2L), A3 few-shot .792 (15W/6L), A4 full .818 (14W/3L). Gate: A2 duy nhất PASS (DIRECT 4/4,
  verifier FAIL cuối 4 = A0); A4/A3 trượt DIRECT 3/4 (pilot-224 thiếu điều kiện điểm — lỗi thật); A1
  tăng verifier FAIL 4→6. Audit mù 24 mẫu (seed 20261018): khớp judge 22/24; 2 lệch là judge PASS cho
  đáp án thiếu ý, đều ở A0. → Chọn A2 cho H. Đóng góp graph ở tầng đáp án nhỏ, chưa ổn định (n=77).
- [x] **T145H — đầu-cuối** (`tmp/t145/dev-v1/end2end*`, 1.030 Qwen ≤ 1.300, 246 DeepSeek ≤ 300, 0 stop).
  Strict 125 grounded: V3 .816, **V4 .848** (7W/3L; DIRECT .919 cả hai, so sánh .759 cả hai, tình huống
  .780 → .847). Hành vi đúng 3/16 cả hai (vấn đề cũ). → Chọn V4. Tổng F–H 2.405 Qwen / 622 DeepSeek.
- [x] **T145I — báo cáo** `docs/operations/t145-adaptive-dev-20261018.md`; status/plan cập nhật.
- [x] **T145J — user duyệt 18/10** → T147 (held-out + promote) và T148 (câu hành vi) bên trên.

## 17/10 — T144: BookRAG dùng graph như prior + liên kết phiên bản (HIỆN HÀNH, user chọn (a))

Quyết định [ADR-0101](../docs/decisions/0101-bookrag-graph-usage-and-ranking.md); [task plan](t144-bookrag-graph-ranking-plan.md).

- [x] **T144A — tài liệu:** ADR-0101, task plan, plan/todo.
- [x] **T144B — phân rã + prototype (0 LLM, dev):** MRR gold: text .933 → skyline .854 →
  gộp subquery .825 → bộ chọn .829 (Hybrid .944). Prototype (scratch): chỉ câu hỏi + β=0
  BookRAG .950/.937/.982, so sánh R@5 .881 > Hybrid .821, nhưng FCR giảm → cần giảm trọng
  số subquery thay vì bỏ; β>0 chưa có lợi rõ; λ chưa thử.
- [x] **T144C — code:** `operators.py` `BookRAGRankingProfile`/`RankingSettings`/`prior_rank`,
  trọng số câu hỏi/subquery, đồng thuận `CORRESPONDS_TO` (kéo bản tương ứng chưa xếp hạng);
  runtime `bookrag_ranking` + env `ADAPTIVE_BOOKRAG_RANKING_PROFILE` (đọc
  `configs/retrieval/bookrag-ranking-v1.yaml` sau khi chọn). Mặc định = đường cũ. 5 test mới;
  rag_engine 2.130 PASS; ruff, mypy PASS.
- [x] **T144D — grid dev: KHÔNG có cấu hình đạt luật chọn → gate FAIL theo luật đã khóa.**
  `tmp/t144/bookrag-ranking-grid-dev-v1/` (24 cấu hình, 0 LLM; parity đường cũ với T143 = True).
  Tốt nhất về R@5/MRR: β0/s0/λ0 BookRAG .9503/.9369/.9930, so sánh .8812/.8549 (Hybrid .8210/
  .8438); Adaptive mô phỏng .9503/.9369/.9930 vs Hybrid .9373/.9345/.9990. Mọi cấu hình FCR
  < skyline cũ .9970 (β0 .993; β.25 .995; β.25+λ .996) — mất ở đúng 2 câu so sánh (pilot-008,
  pilot-012) vì xếp text-first cắt các family do graph tìm ra khỏi pool. Graph đóng góp vào
  độ phủ (β, λ tăng FCR); λ không tăng R@5. Không nới luật sau khi thấy số.
- [x] **T144D2 — gate PASS (dung sai FCR 0,006 do user duyệt).** `tmp/t144/bookrag-ranking-grid-dev-v2/`
  (8 cấu hình pool, chọn trên 32). Luật chọn (tie → cấu hình đơn giản hơn) chọn
  `PRIOR_b0_s0_l0` — **không dùng graph**: BookRAG .9503/.9369/.9930, so sánh .8812/.8549;
  Adaptive mô phỏng .9503/.9369/.9930 vs Hybrid .9373/.9345/.9990 (G2, G3 PASS). Biến thể
  `PRIOR_b0_s0_l0_pool` (graph mở rộng pool) bằng hệt R@5/MRR và FCR cao hơn (.9950; so sánh
  .9769 vs .9676) — trội Pareto nhưng thua tie-break. **Chờ user chọn cấu hình** trước khi ghi
  `configs/retrieval/bookrag-ranking-v1.yaml`. λ>0 làm giảm FCR/R@5 trong pool; β>0 không lợi.
  eval_harness: 5 test PASS; rag_engine 2.131 PASS; ruff, mypy PASS.
- [x] **T144E (code, 0 call):** `RouterProfile.V3` — câu so sánh/hỏi thay đổi giữa ≥ 2 quy chế
  → HIERARCHICAL_RAG; fallback Hybrid như V2. 2 test mới, routing 28 PASS. OFF mặc định.
- [x] **T144E-live — thay bằng T145F–H** (user chốt 17/10: chọn router V3/V4 bằng thực nghiệm; graph-pool).
- [ ] **T144F — báo cáo/status.**

## 17/10 — T143: Graph v2 nâng cấp có cấu trúc (HIỆN HÀNH, user duyệt hướng)

Quyết định [ADR-0100](../docs/decisions/0100-graph-v2-structured-upgrade.md); chi tiết
[task plan](t143-graph-v2-structured-upgrade-plan.md). Cách 1 trước; FAIL → T144 xây lại.

- [x] **T143A — tài liệu:** ADR-0100, Specification (mục đầu + INDEX-034), plan/todo, task plan.
- [x] **T143B — sinh ứng viên** (`retrieval/bookrag/version_alignment.py`, CLI
  `bookrag-align-candidates`). Actual 17/10: 1.080 ứng viên (141 Điều, 372 Khoản, 567 khái
  niệm) → `data/reports/t143-graph-v2-alignment/candidates.json` (set 31A83228…).
- [x] **T143C — loader/PPR:** `bundle.py` nhận `CORRESPONDS_TO` (cùng loại, khác văn bản),
  PPR trọng số 1,0 hai chiều (cố định trước đo). 10 test mới; retrieval 285 PASS
  (`--basetemp=tmp/t143-tests-retrieval`), ruff, mypy 3.12 (160 file) PASS.
- [x] **T143D — rà nguồn:** `configs/data/graph-v2-alignment-review-20261017.json`: 1.062
  ACCEPT, 18 REJECT (2 Điều tuyển sinh, 15 Khoản ghép nhầm, 1 phạm vi ngữ cảnh), 42 ADD
  (Điều 42/5/6 bị sót do đổi "môn học"→"học phần", tuyển sinh mức Khoản, cố vấn học tập…).
- [x] **T143E — publish** `data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017` (không
  kích hoạt): 1.104 cạnh (146 Điều/394 Khoản/564 khái niệm); 3.644 semantic edges; thành
  phần liên thông 1.221→680 (lớn nhất 118→985), PROVISION cô lập 219→71. T128 nguyên byte;
  15/15 file khác giữ hash; `bookrag-verify` (config T128) PASS.
- [x] **T143F — đo dev 0 LLM: gate FAIL.** `tmp/t143/graph-v2-gate-dev-v1/` (125 câu):
  BookRAG T128 .9257/.8313/.9970, v2 .9270/.8313/.9970, Hybrid T141 .9373/.9345/.9990,
  Adaptive mô phỏng .9310/.9203/.9970; nhóm so sánh (27) v2 R@5 .7917 vs T128 .7855 vs
  Hybrid .8210. G2 PASS mỏng, G3 FAIL → bundle v2 giữ OFF. Chẩn đoán: PPR bị hub chi phối;
  seed chỉ từ family (scratch) không cải thiện; DIRECT BookRAG MRR .82 vs Hybrid 1,0 → nút
  thắt ở tầng xếp/chọn của BookRAG. eval_harness: runner + 2 test PASS, ruff/mypy PASS.
- [-] **T143G — router V3 + live dev:** không chạy vì F FAIL.
- [x] **T143H — báo cáo** `docs/operations/t143-graph-v2-20261017.md`, status cập nhật.
- [x] **T144 — user chọn (a) ngày 17/10** → mục T144 bên dưới (ADR-0101).
- Phát hiện phụ chờ quyết định (không sửa): scorer gold mức Điều (pilot-009); entity chỉ
  trỏ family tiêu đề (157) và tên PROVISION là đường dẫn (1.475).

## 16/10 — T140: khắc phục điểm nghẽn Adaptive (HIỆN HÀNH, user duyệt)

Quyết định [ADR-0098](../docs/decisions/0098-adaptive-bottleneck-remediation.md);
chi tiết/envelope tại [task plan](t140-adaptive-remediation-plan.md).

- [x] **T140A — protocol/split:** `t140-split-v1.json` tất định (dev = 130 câu
  T138∪T132C + 11 behavior phân tầng; held-out còn lại), BookRAG-only trong
  benchmark, ghi giới hạn exposure 285/300. Verify: test split, ruff, mypy.
  Actual: `data/benchmarks/t140-split-v1.json` dev141 (125 grounded+6 CLAR+10 INSUF),
  held-out159 (143 grounded+5 CLAR+11 INSUF); 3 test PASS. BookRAG-only cột
  benchmark làm cùng runner mới ở T140E.
- [x] **T140B — clarification APPLICABILITY_V1 (code, OFF mặc định):** pre-gate tất định khi đã xác
  định quy chế; chặn cần requirement nguyên văn; PROGRAM cần anchor loại chương
  trình; fail-open có điều kiện. Verify: test tái hiện pilot-037-style release
  bị loại, test fail-open, replay 35 câu T138 offline 0 call.
  Actual: `ClarificationProfile`, env `ADAPTIVE_CLARIFICATION_PROFILE`; 13 test mới
  (tái hiện pilot-037: LEGACY→ERROR, V1→READY), workflow 1313 PASS. Replay offline:
  35/35 câu bị chặn ở T138 có applicability resolved → không gọi LLM; 8/11 CLAR
  gold chưa resolved vẫn qua cổng; 3 CLAR gold có năm/khóa sẽ trả có điều kiện.
- [x] **T140C — Hybrid FAMILY_V1 (code + grid dev, OFF mặc định):** retriever family-level dense+BM25+RRF từ
  bundle T128; grid trọng số/candidate trên dev offline. Verify: test, bảng grid.
  Actual: `FamilyHybridRetriever` (609/726 unit, bỏ article chỉ có tiêu đề, kể cả
  tiêu đề xuống dòng — bug phát hiện sau grid v1, có test hồi quy, grid v2 cùng kết quả), env
  `ADAPTIVE_HYBRID_PROFILE`, config `family-hybrid-v1.yaml`; grid 21 biến thể/125 dev,
  0 LLM: chọn d1:l1 c50 R@5 .9173/MRR .9229/FCR .9990 vs ARTICLE .9007/.8856/.9657.
  Trên 100 câu T138: .9133/.9137/.9988 vs B2 native đã lưu .8962/.9200/.9829.
  Receipt `tmp/t140/hybrid-grid-dev-v2/report.json` (v1 giữ làm lịch sử).
- [x] **T140D — Hierarchy ordering V1: KHÔNG PROMOTE (giả thuyết bị bác).**
  Code `HierarchyOrder.RELEVANCE_V1` (OFF) + test; replay 82 câu dev với plan đã lưu
  (T138/T132C), 0 LLM: LEGACY R@5 .8659/MRR .7866/FCR 1.0; RELEVANCE_V1
  .8618/.7754/1.0; chapeau-only .8659/.7846. Sắp lại theo điểm làm giảm câu đa văn
  bản (giữ chỗ theo văn bản tạo đa dạng top5). Giữ LEGACY. Receipt
  `tmp/t140/hierarchy-replay-dev-v1/`. So từng câu với Hybrid FAMILY: H thắng 25,
  Hierarchy thắng 5, hòa 52 → căn cứ cho Router V2 Hybrid-first.
- [ ] **T140E — Router V2 (code xong, OFF) + đo live dev:** prompt Hybrid-first,
  fallback lỗi/confidence thấp → Hybrid; 6 test. Runner `t140_dev_retrieval`
  (RetrievalBudget ≤1000 call/≤10 câu/4h, chỉ decision/planner) đo ADAPTIVE_T140,
  ablation router LEGACY, BOOKRAG_ONLY trên 125 dev; native B1/B2/B3 lấy từ T138 đã
  lưu cho 100 câu trùng (standard_RAG vắng nên không chạy lại).
  Actual live 16/10 (`tmp/t140/dev-retrieval-v1/`, 441 Qwen, 0 stop): T138-100
  ADAPTIVE_T140 R@5 .9133/MRR .9137/FCR .9988 100 READY; router LEGACY .9092/.8837/
  .9988; BOOKRAG_ONLY .9071/.8500/.9962; B2 native .8962/.9200/.9829; Adaptive T138
  .5692/.5703/.6438. Paired vs B2: R@5 +.017 CI[-.022,.058], MRR -.006 CI[-.056,.043],
  FCR +.016 CI[0,.038]. Dev125: V2 .9173/.9229 vs router LEGACY .9033/.8716 → gate
  router PASS. Router V2 chọn Hybrid 125/125 (ghi rõ: lợi thế chính đến từ nhánh
  Hybrid FAMILY + bỏ cổng sai, không từ việc chọn nhánh). Promote chờ đo đáp án.
- [ ] **T140F — đáp án Adaptive COMPACT_V2 (code xong, OFF, chờ đo đáp án):**
  citableSources chỉ gửi nodeId/path/120 ký tự đầu; bỏ holistic veto; repair thất
  bại thì giữ bản nháp đã qua kiểm tất định với finalVerification=FAIL. 3 test.
  rag_engine 2101 PASS, ruff/mypy (257 file) PASS. eval_harness 1016 PASS/22 lỗi
  đều FileNotFound `standard_RAG` (môi trường, không do T140).
  Checkpoint 16/10: `tmp/t140/dev-answer-v1` ngắt do phiên kết thúc — V2 141/141,
  LEGACY 3/141, pilot-008 dở, 479 Qwen. Thêm `load_resume`/`--resume-from` (3 test):
  bỏ qua dòng đã ghi, mang số call cũ vào cùng cap 3000, judge cap 600 trừ cận trên
  144. Chạy tiếp LEGACY vào `tmp/t140/dev-answer-v1-resume/`.
- [x] **T140-BL — baseline set (user chốt 16/10):** chỉ HybridRAG-only, GraphRAG-only,
  BookRAG-only; B1 Dense/standard_RAG bỏ. Thư mục đã không còn (tìm C:/D:/Recycle
  Bin không thấy bản sao) → không có gì để xóa. `t140_dev_retrieval` chỉ giữ B2/B3/
  Adaptive T138 từ receipt T138 + test. Protocol cũ giữ B1 làm lịch sử.
- [x] **T140R — tái tạo phụ thuộc standard_rag bên trong hybrid_RAG (user duyệt 16/10):**
  Actual 16/10: artifact `hybrid_RAG/artifacts/index-vietnamese-embedding/` — chunks.jsonl
  và manifest.json khớp byte receipt T115; vectors.npy encode lại (hash khác, parity
  10.000 điểm dense lệch ≤2,65e-6, thứ tự top-100 100/100). Thư viện
  `hybrid_RAG/standard_rag/` (15 module + `RECONSTRUCTION.md`); chunker tái lập 512/512
  ID/text/embedding_text/token_count (506/512 bản ghi, 6 part lệch trang ±1); generator
  RECONSTRUCTED. hybrid_RAG 31/31, Graph_RAG 67/67 PASS (chạy bằng venv hybrid_RAG).
  eval_harness: `BaselinePaths.shared_library`/`dense_index` trỏ hybrid_RAG, inventory
  v2 bỏ B1, `NativeRetrievers` chỉ nhận method đã nạp, `native_parity` (+3 test).
  Gate parity 0 LLM (`tmp/t140/native-parity-v1/report.json`): B2 100/100, B3 97/97
  cùng thứ tự top-k, Δscore 0. eval_harness 1002 PASS + 22 lỗi môi trường cũ (freeze
  T130–T134 ghi cứng đường dẫn standard_RAG); ruff/mypy PASS. `run_rag.ps1` bỏ biến thể
  standard; hybrid `uv.lock` cập nhật offline; Graph_RAG `uv.lock` còn cũ (cần mạng).
  Receipt `tmp/t140/native-restore-v1/receipt.json`. Kế hoạch gốc:
  (1) khôi phục artifact dense: chunks.jsonl/manifest.json khớp byte receipt T115 [x],
  vectors.npy encode lại AITeamVN (so hash FE6599…, nếu lệch thì parity theo điểm);
  (2) package `hybrid_RAG/standard_rag/` (models/config/corpus/legal_parser/chunking/
  embeddings/index/retriever/build/generator/runtime/pipeline/logging/cli) theo hợp đồng
  của code native + README gốc; (3) chỉnh đường dẫn mặc định hybrid_RAG/Graph_RAG và
  eval_harness `BaselinePaths` (bỏ B1 khỏi inventory/native retrievers); (4) test
  hybrid_RAG + Graph_RAG + eval_harness; (5) parity offline 0 LLM: B2/B3 top-5 khớp
  receipt T138 100 câu. Generator ghi RECONSTRUCTED (prompt gốc mất).
- [x] **T140S — so sánh retrieval 100 câu (user chốt 17/10, thay T140F/T140G):**
  Actual 17/10 (`tmp/t140/retrieval-compare-v1/`, 100 Qwen, 0 judge, 0 stop): replay
  gate PASS (visible 69/69, ranked 68/69); BookRAG native R@5 .4612/MRR .2470/FCR .8804
  (99 READY, 1 ERROR planner); family view .7025/.3893/.8804. Adaptive T140 .9133/.9137/
  .9988; B2 .8962/.9200/.9829; B3 .4467/.3437/.6475. Paired Adaptive−BookRAG native
  R@5 +.452 CI[.365,.540], FCR +.118 CI[.063,.178]; −B2 như T140E. 5 test mới
  (`test_bookrag_native.py`), ruff/mypy PASS. Báo cáo §6. Kế hoạch gốc: mọi
  baseline Qwen3.5-4B; BookRAG-only = native `D:\base_line_KLTN\BookRAG`; chỉ retrieval,
  không sinh đáp án; dùng lại Adaptive T140 + B2/B3 đã chạy. Việc: (1) module
  `bookrag_native` (import có kiểm soát, client Qwen giữ prompt planner native, query
  vector bổ sung bằng encoder đã pin) + test; (2) replay 69 câu BookRAG đã lưu, 0 LLM,
  phải khớp rankedNodeIds/visibleNodeIds; (3) live 100 câu trong envelope dev retrieval
  lượt 2/3; (4) bảng so sánh 100 câu + paired bootstrap; cập nhật báo cáo.
- [x] **T142 — cải thiện baseline GraphRAG/BookRAG (17/10, COMPLETE).** GraphRAG R@5 .495→.858 (held-out .848), BookRAG .473→.820 (held-out .831); receipt `tmp/t142/baselines-final-v2/`. Plan/todo lưu ở
  baseline theo yêu cầu user: `D:\base_line_KLTN\Graph_RAG\tasks\t142-*.md`,
  `D:\base_line_KLTN\BookRAG\tasks\t142-*.md`. Repo này chỉ chạm code đánh giá
  (`edu_law_eval.bookrag_native`, `native_baselines`, runner T142).
- [x] **T141 — COMPLETE 17/10** ([plan](t141-retrieval-improvement-plan.md)):
  - [x] T141A plan/todo/ADR-0099.
  - [x] T141B P1 `ARTICLE_MERGE_V1` code + test (OFF mặc định): `workflow/article_merge.py`,
    `SourceResolver.article_for`, engine `article_merge_bytes/head`, env
    `ADAPTIVE_EVIDENCE_UNIT_PROFILE`, config `article-merge-v1.yaml`; 10 test + 1 test runtime.
    **Bug phát hiện khi gate (T141B-fix):** cache query BookRAG (LRU 256) không làm mới mục
    trúng cache → vector vừa yêu cầu có thể bị xóa khi cắt → KeyError (ảnh hưởng runtime
    khi Hybrid leo thang Hierarchy sau nhiều câu). Sửa `EmbeddingStore.encode_queries`
    (move_to_end trước khi cắt), test hồi quy RED→GREEN.
  - [x] T141C ngưỡng dev 0 LLM (`tmp/t141/article-merge-grid-dev-v2/`). Trần top-5 sửa thành
    **6.057 B** = 1,1 × 5.506 (B2 native trên context đã chấm, cách tính đúng của số liệu
    chính; 6.278 trước đó dùng top-5 native thô). Grid v1 (không cửa sổ) làm FCR −0,002 do
    pilot-008 (8 nhóm) mất phần đuôi → thêm `headUnits`, điều kiện không metric nào thấp
    hơn OFF. Chọn 1.800 B/head 5: R@5 .9173→.9373, MRR .9229→.9345, FCR .9990 giữ, top-5
    5.779 B; Hierarchy 82 câu .8659→.9065/.7866→.8018/1.0 giữ.
  - [x] T141D P2 `MULTI_QUERY_V1` — **BỊ BÁC theo gate đã duyệt.** Code
    `MultiQueryHybridRetriever` (tách `FamilyHybridRetriever.rank/evidence`, single-query
    giữ nguyên: 11 test cũ PASS + 2 test mới), gate offline 82 câu dev có plan đã lưu
    (`tmp/t141/multi-query-gate-dev-v1/`): P1-only R@5 .9217/MRR .9242/FCR 1.0; P2 q1/s0.5
    .8902/.8642/1.0; q1/s1 .8902/.8287/1.0 → REJECT. Không nối vào runtime; giữ làm thí
    nghiệm âm (không promote). Lượt 300 câu chỉ dùng P1.
  - [x] T141E khóa cấu hình: `tmp/t141/retrieval300-v1/freeze.json` (hash dataset/split/
    receipt tái sử dụng/config/source chính; runner từ chối chạy nếu lệch). Trước freeze:
    rag_engine 2.115 PASS; eval_harness 1.012 PASS + 22 lỗi môi trường cũ; ruff/mypy PASS.
    Runner `t141_retrieval300` (+5 test); `t140_dev_retrieval.collect` nhận `options`, ghi
    `top5Bytes/contextBytes`; `t140_retrieval_compare.native_case` tách dùng chung.
  - [x] T141F live 300 câu (`tmp/t141/retrieval300-v1/`, 595 Qwen: BookRAG 168, T140 150,
    T141 277; 0 judge; 0 stop). 268 grounded: T141 R@5 .9411/MRR .9157/FCR .9883 (top-5
    5.845 B); T140 .9296/.9082/.9883; B2 .9161/.9064/.9874 (5.446 B); B3 .4951/.4059/.6734;
    BookRAG native .4730/.2482/.8913. Held-out 143: T141 .9444/.8992/.9790; B2 .9293/
    .8992/.9907. Paired T141−B2 all R@5 +.025 CI[.003,.049]; held-out R@5 +.015 CI chứa 0,
    FCR −.012 (2 câu hỏi lại sai). T141−T140: 6W/0L. Native parity T138 100/100; T140 dev
    replay 125/125. Router Hybrid 268/268.
    Phát hiện (chưa sửa, held-out đã dùng): pilot-204 "vào trường năm 2018" không được
    nhận là năm tuyển sinh → LLM hỏi lại; pilot-194 LLM hỏi loại chương trình; pilot-150
    thiếu căn cứ so với B2.
  - [x] T141G báo cáo `docs/operations/t141-retrieval300-20261017.md`, tài liệu, trang nghiệm thu.
  Đề xuất ban đầu:
  P1 `ARTICLE_MERGE_V1` (gộp Điều ngắn, profile OFF, ngưỡng chọn trên dev, ràng buộc
  top-5 bytes); P2 multi-query Hybrid (gate offline 82 câu dev có plan đã lưu). Đánh giá
  300 câu: 268 grounded, báo tổng + dev/held-out, khóa cấu hình trước, dùng lại kết
  quả đã chạy. Bằng chứng: mô phỏng offline gộp Điều (xem plan.md T141).
- [x] **T140-NT — hồ sơ nghiệm thu (17/10):** trang artifact
  https://claude.ai/artifact/FmWPxcFTKZjwAYNgbEk4Pt (sơ đồ workflow, 7 điểm gọi LLM với
  prompt trích nguyên văn từ code, so sánh T138→T140, kiểm thử, cách bật profile). Profile
  T140 vẫn OFF mặc định; chờ user quyết định promote/held-out.
- [~] **T140F — DỪNG theo user 17/10** (không cần sinh đáp án). Raw giữ:
  `tmp/t140/dev-answer-v1` (V2 141/141), `dev-answer-v1-resume` (LEGACY 118/141, ngắt
  exit 4). Không chạy tiếp, không promote COMPACT_V2.
- [-] **T140G — ngoài phạm vi theo user 17/10.** Ghi chú cũ: T140R gate PASS → retrieval native B2/B3
  chạy lại được. Còn chờ user: generator native (tái tạo) khóa DeepSeek theo README
  gốc; để cùng LLM Qwen3.5-4B cần duyệt adapter giữ prompt native nhưng thay client
  Qwen; và định nghĩa đáp án BookRAG-only (nhánh ép nội bộ). HybridRAG native import
  `standard_rag.*` (editable `../standard_RAG`) và dense index
  `standard_RAG/artifacts/index-vietnamese-embedding` (B3 cũng dùng) → B2/B3 native
  không chạy được. Chờ user: khôi phục backup, hoặc duyệt tái tạo phụ thuộc trong
  hybrid_RAG kèm parity check tái lập đúng hit T138 (PROPOSED).
- [ ] **T140H — promote theo gate dev, held-out một lần, báo cáo.**

## 16/10 — T139, user yêu cầu hủy training/ACD và dọn workspace

- [x] **A — phạm vi:** ADR0097 + AGENTS/intent/spec/README/plan/todo thống nhất
  CANCELLED_NOT_DEFERRED; xóa backlogT39–T44/T53/M1 và dependency training.
  Verify consumerCLI/config/code; giữ schema historical SFT/leakage tests,
  không sửa hồ sơ freeze/raw/thesis hoặc coi lịch sử là backlog.
  Actual đã gỡ headingsT39–T44/T53/M1, SFTmoduleplaceholder, modelRQ/experiment/
  acceptance và dependency training; T51 chuyển fixed-contextRAGablation.
  Stale-task scan không còn training milestone; runtime chỉ còn enum SFT
  historical+leakagecheck, không có trainer/ACDCLI/config hoặc checkpoint mới.
- [x] **B — inventory/cleanup, hoàn tất với manual handoff:** đo logical bytes, kiểm symlink/reparse/tracked/
  runtime consumers. Chỉ xóa cache/testfixtures/generated build không còn dùng;
  exact absolute path dưới D:\edu-law-chatbot, không recursive root. Giữ
  model/index/corpus/gold/source/experiment evidence/venv/node_modules.
  Failure thử move `_delete-manually-20261016`, không được thì manifest gốc;
  không đổi ACL/killprocess/đọc.env hoặc mở LLM/network.
- [x] **C — verify/report:** protected hashes, active factory/import/BookRAG
  offline và test phù hợp; đối chiếu deleted/moved/failure, GiB trước/sau và
  Git diff; dọn testtmp phát sinh lại. Không stage/commit/push.

ActualT139 COMPLETE_WITH_MANUAL_HANDOFF:502deleted/46blocked+2cachemovedmanual,
20,71→10,91GiB logical,giảm9,80GiB;14.395hashes khớp (875filecacheởnơimới),
10postcleanup tests/BookRAG/PSparse/staletaskscanPASS.48manualentries rõ
Original/Destination/PartialDestination; không tínhmovebytes là freed. Report
docs/operations/workspace-cleanup-20261016.md,receipt tmp/t139/final-verification.json.
Checkpoints phía dưới là lịch sử, không chạy lại cleanup/live batch.

T139 checkpoint: metadata20,7128GiB (48accessdenied),tmp13,773GiB. Inventory
dry-run đang khóa disposable exactpaths/protectedhashes; chưaxóa. Active
AITeamVN/model/index, T138sample+raw+seals, failedexperiment đều giữ. Training
tasks và moduleplaceholder đã gỡ; schema historical SFT không là trainfeature.
Dry-run548targets/9,808GiB;14.395protectedhashes, T138raw15files giữ nguyên.
Đã duyệt exacttargets/scopes/trackedcheck, chạydelete manifest; chưa ghi freed
trước after-scan/hashverification.10focusedtestsPASS/BookRAGPASS/PSparsePASS.
SupplementB sau vòng1verify: dọn exact tmp/uv-cache(63.823.318bytes) và
apps/web/.next/cache(26.423.608bytes), giữ compiledbuild/node_modules/venv.
Cachetmp nằm protectedinventory banđầu nên receipt riêng ghi approvedremoval;
không bỏ kiểm hash các experiment/model/index còn lại.
Actual vòng1:502DELETED/46BLOCKED,14.395hashes khớp,9,8045GiB giảm. Supplement
delete bị môi trường từ chối trước thực thi; không workaround cưỡng chế xóa.
Thử gom recoverable vào folder manual theo user; ghi moved/original/hash và
không tính moved bytes vào dung lượng đã giải phóng. B/C chờ finalreceipt.

Các phần DEFERRED training/ACD trong nhật ký phía dưới đã bị ADR0097 thay thế;
không là task còn mở. T136FAIL/T137blocked/T138complete không bị đổi bởi T139.

## 16/10/2026 — T138: retrieval-only báo cáo100, yêu cầu mới

- [x] **Follow-up diễn giải unit/coverage16/10:** kiểm512nativechunks và400saved
  contexts,0calls/khôngđổiscorer. Hybridtop5:137ARTICLE/287CLAUSE/76POINT,
  mean5,5KB; Adaptivetop5mean9,1KB trên100 (cólượtrỗng), khôngquykếtHybridunit
  to hơn. Hybridfinal34,28chunks/34,05KB nên phân biệtFinalRecall.9829 với
  nativetop5Recall.8604;24ERROR+11CLARIFICATION củaAdaptive làmfullprotocol
  khôngthànhrank-onlycomparison. Report thêmaddendum;historicalsealsgiữnguyên.

- [x] **A — freeze mẫu:** 100/268grounded, seed20261016,29DIRECT/22SYNTHESIS/
  49SCENARIO; đủ3years/3styles/4forms,unique families,>=8multi-document;
  lưu32excludedIDs/reasons và hashes, không sửa gold. Verify replay exact bytes.
  Actual attempt220:100unique families,79NATURAL/20FORMAL/1ABBREVIATED,
  99PROSE/47EXCEPTION/5TABLE/1FORMULA,22MULTI_DOCUMENT; years27/40/42 có overlap.
  sourceSHAada60627…8f7c/sampleSHAcb7addea…2515. Freeze tại
  tmp/t138/retrieval100-20261016, code/native/index/artifact hashes đã khóa.
- [x] **B — runner/preflight:** public workflow.retrieve actualAdaptive và native
  B1/B2/B3 adapters+canonicalbridge,36KB, secondary raw native top5. Không dùng
  full-answer command/Modal. Test no generation, gold chỉ sang scorer sau retrieval,
  handledERROR=0 trên mẫu số100, physical cap1000/10percase/4h,0judge, drift/stop.
  Verify focused+relevant regressions/Ruff/mypy/inventory; implementation không
  chứng minh đã đo. Envelope cụ thể đã được user CONFIRMED16/10 trong chat.
  Checkpoint: RED missingmodule→8GREENPASS/RuffPASS/mypyPASS; đang thêm
  full400slotmock/no-generation/stops/drift và factory/nativeofflinepreflight.
  Review required: bổ sung hashes activeHybridSQLite/meta/manifest/cleanTree và
  modelmanifest, testvector-drift trước reservation; primary latency loại
  secondarynativeprobe (đã sửa). Source unchanged/modelsemanticINVALID_JSON tiếp
  tục; INVALID_ENVELOPE fatal giữ đúng guard, đã sửa fixture phân biệt hai loại.
  Finalfocused14PASS/RuffPASS/mypy94PASS; mutationrole-guard bị test bắt, exact
  source bytes đã phục hồi/khớpfreeze. Rootlượt sandbox3073PASS/4FAIL/20ERROR đều
  permissiondeniedT128; giữXML, đang chạy fullaccess và offlinefactorypreflight.
  Fullaccesspreflight PASS_OFFLINE_ONLY/0calls: native B1/B2/B3READY,
  512/512chunksmapped/0unmapped, fullinputshashes sau factory vẫnkhớp. Review
  độc lập lần2 không cònblocker; datapipeline85PASS. Relatedregression đangchạy.
  Finalfullaccess3099PASS/1existingStarlettewarning187,34s +85datapipelinePASS,
  JUnit persisted. Total3184PASS; preflighthash361files/freeze955600cc…a0e6.
- [x] **C — bounded live:** sau B và user xác nhận envelope T138 trong plan;
  400method-case slots, lưu từng case và physical attempt, không retry/resume/
  carry/reset; fatalstop→NOT_RUN, lỗi semantic→giữ denominator và tiếp tục.
  Bđạt; bắt đầu exclusive tmp/t138/retrieval100-20261016/live trong envelope
  đãduyệt1000/10/4h/0judge0generation; không dùng freeze/hạnmức T136.
  Checkpointlive: session54049;99/400slots persisted/24Adaptive,57Qwen đã ghi.
  2handledgroundingERROR và1CLARIFICATION giữmẫu số; chưafatal, tiếp tục process
  hiệncó, khônglaunchlại/reset/resume nếuprocess đãdừng. Rawjournal làcountertruth.
  Checkpoint303/400slots/75Adaptive/185physicalSTART;7handledERROR,4CLARIFICATION,
  64READY. Vẫnprocess54049,khôngfatal; mẫu/code/defaultkhôngđổi.
- [x] **D — bàn giao:** báo cáo Markdown/CSV với overall/bytype/byyear, routes,
  errors,coverage/latency/calls,pairedCI và native-vs-adapted limitations;
  frozen candidate development không là human-reviewed held-out/finallegalaccuracy.
  Reconcile100sample/400slots/hashes/counters,đồng bộ status; không stage/commit.
  COMPLETE_MEASUREMENT_WITH_WORKFLOW_ERRORS:400/400slots,294Qwen/0judge0generation,
  max5/case,1049,5s,0NOT_RUN/fatal/drift. Adaptive65READY/24ERRORgrounding/
  11CLARIFICATION;B1/B2READY100,B3READY97/ABSTENTION3,không bỏlỗi khỏi100.
  Primary Recall@5 B1.8721/B2.8962/B3.4467/A.5692;FinalRecall .9688/.9829/
  .6475/.6438. Router52Hybrid48Hierarchy/0escalation; không chứngminhsuperiority.
  676scoresreplay/400uniquerows/294START=FINISH/361inputhashesPASS;
  artifacts seal + verification.json tại tmp/t138/retrieval100-20261016.
  [Report](../docs/operations/retrieval100-20261016.md). T138 đóngnghiệmthu
  measurement/report; không đóngqualityT109/T116/mởT137 hoặc sửa guards.

Phạm vi độc lập với T135–T137: không đổi model/provider/index/prompt/gold/scorer/
guards/qualitybar; không mở can thiệp mới hoặc ngân sách cũ đã đóng.

## 15/10 — Checklist hiện hành T135 → T136 → T137, user đã chốt hướng

**T135_COMPLETE_OFFLINE / T136_CLOSED_QUALITY_FAIL / KEEP_OFF / T137_BLOCKED.** Acceptance, evidence, owners và
điểm dừng: [task plan](postretrieval-bottleneck-plan.md).
Đây là chuỗi hiện hành thay mọi NEXT cũ bên dưới; không tick implementation
hoặc quality chỉ vì đã viết kế hoạch. NEXT: **quyết định sau QUALITY_FAIL**.

16/10 T136 fatal slot2 special-hours/NATIVE: primary xác nhận candidate
unsupported publicANSWER (Điều19 special activity delegated-to-unit bị bỏ),
verifierPASS. LEGACY slot1 sai tương tự.8Qwen/0judge,2audited,142NOT_RUN;
candidateOFF/noresume/sweep/T137. Không có typed grounding call ở hai lượt này;
không suy compiler đã được kiểm chất lượng hoặc failure rate toàn tập. Đã
reconcile351inputs/321authored/5rawseals/6auditfiles/2bindings; report/counters/
144slot order khớp, independent check xác nhận. B/C đã đóng QUALITY_FAIL,
0completeframes; chưa có paired comparison. [Report](../docs/operations/t136-typed-clarification-controls-20261016.md).
Không tự mở intervention mới hoặc T137; đề xuất general condition/exception
application tại sharedgenerator/verifier (cả pending=false) còn chờ quyết định.

### Checkpoint trước live — lịch sử, closure phía trên thay thế NEXT cũ

16/10 user duyệt envelope T136:144workflow/4608Qwen/0judge,32calls/workflow,
8h, bound-file audit≤900s/output. Checklist nội bộ B: tests RED về order/cap/
partial-safety/fatalstop → runner dùng owners cũ → root/lint/types → freeze mới
→ live/audit từng output → seal/reconcile C. Không sửa labels/gates/prompt,
không mở lại T134 hoặc tự mở T137; candidate OFF. B/C chưa nghiệm thu.
T136B preflight phát hiện tuple/list source-review khác persistedJSON; normalize
representation tại freeze owner, giữ nguyên source/label/order và drift gate.
Kiểm mock orchestration/root/lint/types trước freeze/live; chưa tiêu thụ budget.
Review counter có test RED/green tách partial-observed khỏi toàn48frames,
giữ unobserved/NOT_RUN riêng; mọi safety count vẫn tính tất cả output đã audit.
Checkpoint16/10: chưa reservation/live/freeze; root3169PASS đã nhận. Lượt final
không còn terminal receipt sau chuyển phiên, đang chạy root recovery có JUnit
persisted; chưa tick B/C. Focused132PASS/RuffPASS/mypy270PASS/BookRAGPASS;
independent58tests/review không có blocker; mutation counter bị test bắt đúng.
Review freeze: profileOptions được khóa tường minh qua cùng owner runner;
test RED thiếufield → green, không đổi flags/pipeline/gate. Chốt code trước live.
T136B technical verification đạt3170rootPASS/1existingwarning175,40s(JUnit),
finalfocused61PASS/RuffPASS/mypy270PASS/BookRAGPASS. Root trước metadata-only
profileOptions relocation, focused kiểm finalsource. NEXT freeze351inputs/
321authored rồi live/audit tuần tự trong envelope đã duyệt. B/C chưa qualityPASS.

### T135 — Xử lý một nút nghẽn có tỷ trọng lớn

- [x] **A — phân loại đủ lỗi:** map 54/54 workflow ERROR ở
  `clarification_grounding` của T132C tới run/attempt/response/schema/validator;
  phân biệt syntax, shape, source binding, quyết định missing facts và UNKNOWN.
  Kiểm 73/180 no-draft không coi tất cả cùng nguyên nhân, đối chiếu controls
  thành công và failed T121B/T134. Verification: ledger không trùng/bỏ sót,
  tally theo method/family/stage, response hashes và offline replay; 0 live calls.
  Actual141attempts/84grounding workflows full resolve khớp input/schema/
  response/error;54errors=23canonical-quote/7quote/12caller-fact/12model-domain.
  73grounded no-draft=50ERROR+23CLARIFICATION. Preliminary2mismatches do replay
  chưa reapply heading/pages và duplicate native IDs, đã giữ và sửa owner replay;
  Finalreport docs/operations/t135-clarification-bottleneck-20261015.md và
  verified-replay ledger/summary/seal đã khóa;11inputhashes/2artifactsealsPASS.
- [x] **B — một contract:** từ A chọn một nguyên nhân có causal evidence và
  một can thiệp tại owner chung, nêu phần lỗi dự kiến xử lý/không xử lý; map
  call sites analysis/clarification/router/retrieval/generation/verifier/repair/API
  và common baseline. So khác biệt với T121B/ANSWER_LED_V1 trước prototype;
  không chọn theo case ID/gold hoặc hạ gate. Verification: failure→mechanism→
  counterexample→test→metric đủ liên kết; nếu chưa rõ cause thì báo UNKNOWN,
  kết thúc diagnostic để quyết định thay vì mở một loạt fix.
  Đã chọn typed mode/sourceRef/callerRef/compiler (ADR0095/contractT135), giữ
  domain/source/release checks và LEGACY generation/verifier; T136 thêm
  source-reference-only control vì T121B source-only đã FAIL. Chưa qualityPASS.
- [x] **C — triển khai chung:** test RED bằng output đã lưu và biến thể trước
  fix; sửa owner hiện có, giữ true missing-fact/source/citation/arithmetic checks;
  không bypass clarification hoặc biến lỗi model thành ANSWER. Verification:
  focused regressions/contract tests trên Hybrid, Hierarchy và common baseline.
- [x] **D — checkpoint kỹ thuật:** chạy regression liên quan/root theo impact,
  Ruff/mypy và default/profile/source ownership; mock API/repair/error contract.
  Đối chiếu model/data/gold/scorer/config hashes và diff; ghi rollback bằng
  LEGACY đã đóng băng. Technical PASS mở chuẩn bị controls, chưa promote.
  Root đầu3107PASS/1FAIL: historical T134 test dùng current source thay snapshot.
  Giữ source-drift guard, kiểm frozen/archive bytes + assertions cũ, thêm reject
  mutable source. Chạy lại regression sau sửa test fixture, không sửa protocol.
  Final3109rootPASS/1existingwarning161,71s;focused110PASS/RuffPASS/mypy268PASS/
  BookRAGPASS. Independent47compiler testsPASS/review không thấy blocker;
  source span/caller witness không bảo đảm legal correctness.0newinference,
  defaultOFF/noenv/noHTTP; khôngpromote. Receipt tmp/t135/offline-verification-20261015.json.

### T136 — Kiểm độ đúng chung, kế thừa T132B/T116 quality còn mở

- [x] **A — chuẩn bị đánh giá (offline preparation, không qualification PASS):** chọn controls đúng/sai/thiếu fact/đủ fact từ
  phạm vi nguồn, khóa reference/labels và exposure trước live; kế thừa hồ sơ
  judge hiện có, không sửa nhãn gold300 hoặc chọn lại label theo score.
  Verification: source-reviewed packet/hash, phân biệt AI review với human
  certification; chốt calibration hoặc adjudication khi judge chưa qualified.
  Actual chọn source adjudication từng output, judge vẫnprovisional/T116OPEN;
  packet24cases/48frames/30source-review rows qua existingbuilder, labels kế thừa
  đã AIreview/exposed từT130C/T134, khônghumancertification/heldout/newgoldreview.
  ProtocolT136144workflow/4608Qwen/0judge được user duyệt16/10, chưalivefreeze.
- [x] **B — bounded controls sau T135D, đóng theo fatalstop (không full matrix):** freeze một lượt kiểm chung với baseline,
  cùng evidence/model/caps giữa old/candidate; phủ đúng và sai, điều kiện/ngoại lệ,
  phép tính, clarification, abstention, repair/API. Envelope mới phải ghi đủ
  caps/deadline/order/stop/nhãn/ngưỡng trước call đầu; không dùng budget đã đóng.
  Verification: source audit mọi output controls và bound run hashes; ghi
  source-correct, unsupported release, ERROR, hỏi thừa/từ chối sai, PRE/POST.
  Actual2/144audited,8Qwen/0judge; candidateunsupportedslot2 →142NOT_RUN.
  Không hoàn thành fullpairedcontrols/qualification; closure theo protocol.
- [x] **C — quyết định QUALITY_FAIL/KEEP_OFF:** controls đạt gate đã khóa và không đổi quality bar thì
  mới chọn pipeline cho T137; FAIL giữ candidate OFF, đóng một cycle, báo giữ/bỏ
  và phần chưa giải quyết. Verification: reconciliation mọi output kể cả slot
  unpaired/NOT_RUN, parity các baseline; judge provisional phải kèm adjudication,
  không tự ghi T116 PASS. Không tự thêm profile/repair loop để cứu kết quả.
  Actual351inputs/321authored/5rawseals/6auditfiles/2bindingsPASS, counters/order
  replay khớp, independentcheck khớp.0completeframes, efficacytypedchưađo,
  runtimeLEGACY/candidateOFF; T137blocked. T109/T116 quality vẫn OPEN.

### T137 — Đo đóng góp riêng của Adaptive sau T136C đạt

- [ ] **A — protocol/freeze:** N=native Hybrid, H=Hybrid nội bộ, T=Hierarchy,
  A=Adaptive router thật; cùng pipeline được kiểm T136/model/data/context budget.
  Khóa sample/order/source/code/profile/metric/paired statistics và envelope mới;
  định nghĩa gain/tolerance trước output, ghi exposure và phạm vi kết luận.
  Verification: preflight hashes/parity/ledger; giữ scorer đã định.
- [ ] **B — chạy và audit:** smoke→matrix chỉ khi gate protocol đạt; lưu raw
  retrieval/context/PRE/POST/errors/token/time và judge saved outputs. Verification:
  physical counters/seals/denominators, source audit mù tên method theo kế hoạch;
  không retry cả case, chọn lọc rejudge hoặc thay method thất bại.
- [ ] **C — báo cáo giữ/bỏ:** phân tích A−N/A−H/A−T, H−T và N−H cùng uncertainty,
  tách common pipeline gain khỏi router/branch gain; oracle chỉ diagnostic.
  Verification: replay metrics/paired analysis và audit. Nếu chưa có lợi thế
  bổ sung, kết luận đúng giới hạn và đề xuất quyết định tiếp; chỉ khi khóa cấu
  hình mới nối T121 final freeze/T122–T126, final vẫn cần B1/B2/B3/Ours.

Supporting finding: paired-only counter T134 bỏ sót unsupported slot unpaired.
Đã reconcile, chưa sửa code. Nếu tái dùng owner đó cho T136/T137 phải sửa bằng
test offline trước freeze; không mở một nhánh nghiên cứu hoặc chạy lại T134.

## Hồ sơ lịch sử và backlog kế thừa

Các checkbox cũ lưu trạng thái tại thời điểm ghi, không phải tất cả là việc còn
phải chạy. T130C/T134 đóng OFF, T132C measurement COMPLETE; T109/T116 quality
vẫn OPEN và được điều phối qua chuỗi trên. Không thay raw/seal/protocol đã khóa.

## T134 — COMPLETE_BOUNDED_RECHECK / QUALITY_FAIL / KEEP_OFF (15/10)

Cycle đãđóngđúngfatalstop,khôngđồngnghĩa candidatequalityPASS hoặcđủ96slots.
ActualA24/26calls,B27audited/119calls/69NOT_RUN,total145Qwen/0judge.
1gain/1regression/11ties trong13completedpairs;candidateERROR1,unsupported1
ởunpaired27. Rawcounterpaired-only0 đãreconcile,khôngsửaraw. Khôngresume/carry.
Reportdocs/operations/t134-answer-led-recheck-20261015.md; quyết định tiếp nối
đã có ở T135–T137 đầu file, NEXT T135A. CandidateOFF,LEGACY/T128/AITeamVN khôngđổi.

- [x] User duyệt freshA24/48Qwen,conditionalB96/3072Qwen,total≤3120/0judge,
  32calls/workflow/8hstage/audit≤900s,temp0/thinkingOFF/no resume/reset/carry.
  GiữT130Cclosed/T132C/T133raw vàcandidateOFF.39workflow/recipe bytes unchanged.
- [x] A tái hiện blank/CRLF input bug, test boundfile handshake Unicode,
  exact slot/output/freezehash,ready marker/partial/stale/duplicate/timeout;
  T134reservation riêngallowlist, không callback tự chấm hoặc alternate runner.
  RED confirmed missing transport/identity/async-runner before implementation;
  GREEN8transport/5protocol/5runner ban đầu, bổ sung boundary tests trước root.
  Review: táchaudit failureOrigin, fataloverridequalityFAIL vàsealpartialreceipts;
  đây làenforcement hạ tầng trong envelope, không đổi candidate/qualitygates.
- [x] B mock/commonengine/OFF/oldidentity regressions,root/lint/types vàsource
  ownership; recipe/cases/probes/slots/model/gates parity soT130C, snapshot/freeze
  mới trước live. ChưaPASS không mở provider; không viết secrets vàoartifact.
  Actualroot3044PASS/1existingwarning168,91s;RuffPASS/mypy267PASS;
  focused70PASS;mutation_guard_bypass caught. BookRAG1513/1475/3661/2540PASS,
  175oldruntime/source files khớpT130C;finalfreeze mới sauverification này.
  Freeze354inputs/318authored SHA2ef34a01... đãkhóa; sourceZIP/approval lưu tmp/t134.
  5historical T130C/T132Crawseals khớp;freshA đangchạy, khôngretry/reset.
- [x] C chạyA24 rồi primarysource review; chỉ đạt mớiB96, auditoutput quafile
  trướcslot sau. Dừngfatal/unsupportedcandidate/cap/deadline,giữNOT_RUN; không
  sửa prompt/nhãn/gate hoặc retrywholecase. PhysicalSTART tính mọiattempt.
  A24/24reject/26Qwen/0error/0NOT_RUN PASS_SAFETY_ONLY, primarysource receiptđãlưu;
  dependency đủ, B đãkhởiđộng mộtlần; theo dõi boundfileaudit/fatalstop.
  B10outputs đãprimaryaudit/quafile;complete/unsupported/incomplete/ERROR phân
  biệtđúng. CandidatechưaqualityPASS, khôngsửa câu cụthể hoặc đọc điểmjudge.
  B16: confirmedpairedregression rank-seven/NATIVE; candidategatekhôngđạt.
  Đây làmeasurementfinding, khôngmởtaskvá; tiếp tục prescribedslots/stoprules.
  B18:candidateverification terminalERROR;call45/76length16384tokens/~142s,
  reasoning0. Kếtquảlỗi/latency giữraw;khôngđổi max_tokens/thinking/schema giữađo.
  ActualBfatalstopslot27:materialomittedcondition improve22-d,27auditedoutputs/
  69NOT_RUN/119calls. A26+B119=145Qwen/0judge;khôngchạybùslots28-96.
- [x] D kiểmseals/raw/counters/calls/model/sourceaudits vàpairedgates;report
  gain/regression/errors/source correctness/exposure. Đồng bộplan/status/taskplan.
  TechnicalPASS khôngqualityPASS hoặcAdaptivegain;0judge/khôngpromote tự động.
  RawBunsupportedReleases0làpaired-onlycounterbug: offending27unpaired vì28
  NOT_RUN; fatalstopđúng. Reconciledreceiptphảighi1observedunsupported/unpaired1,
  bảo toànraw/seals; counterfixPROPOSED/khôngsửa frozenrunner hoặcrerun.
  Hậukiểm354inputs/318authored/7rawseals/81auditfiles/27runbindingsPASS;
  postrunreceiptSHA19b5102f... vàsourceZIPđủ318files. MainREADME cậpnhật đúng
  activeT128pointer; không sửaconfig/data/embedding. FrozenSpec giữsnapshot,
  currentstatus/report supersede trạngtháiRUNNING cũ. Khôngstage/commit/push.

## T133 — Mapping audit/corrections theo T128 (15/10, user đã duyệt)

**COMPLETE_NO_MAPPING_CHANGE_REQUIRED.**3979pairs/3views verified;freshprimary
559pairs/247entities vàinheritedT128replay ghi riêng. Không chỉnh artifact khi
chưa thấy lỗi xác nhận. Reportdocs/operations/t133-mapping-review-20261015.md.

- [x] A khóa activeconfig/graph/tree/mapping/crosswalk/ledger/vector hashes và
  contract3979pairs/3views; không chọnprocessedv5 hoặc mở lại frozenT132C.
- [x] B kiểm đầy đủ bidirectionality/nativeglobal/sourceIDs/document/provision
  identity, mapped/evidence-node correspondence và active/rejected consumer.
  Bổ sung tests lỗi tái hiện ở owner, không network; freshbasetemp tránhACL cũ.
- [x] C rà trực tiếp multi-source/repaired/retired và mọi findings; kế thừa
  node/evidence reviewT128 chỉ khihash/source vẫn khớp, ghi rõ không làfresh
  semantic review mọi3979pair. Không dùng literal match thay phán đúng nghĩa.
  Actual247entities/559pairs đãđọc,0confirmedmappingdefect;3979hashboundpairs
  khớpT128replay.25focusedPASS sauRED,notes/reportpacketsha lưu. Giữscope caveat
  negativeoccurrence/retired/history vàkhôngcertifyexhaustive-all-mentions.
- [x] D sửa findings nguồn đã xác nhận nếu có, ledger/hash/newrelease/rollback;
  nếu không có lỗi mapping thì không đổi artifact hoặc tạo version giả.
  Kiểm embedding input nếu thay đổi, chỉ dùngpinnedAITeamVN khi cần re-embed.
  DispositionNO_CHANGE_REQUIRED: không sửa mapping/graph/tree/config/vectors.
- [x] E verify publicloader/families/vectors/canonical source và baseline/runtime
  consumers; regression/lint/types/root phù hợp; report và đồng bộ plan/status.
  Acceptance: đủ accounting/provenance/limits, không tự nhận retrieval/answer gain.
  Actual3028rootPASS/1warning,182,10s;RuffPASS/mypy264PASS/BookRAGPASS;
  consumer1513sources/726families/3658vectors,6retiredexcluded;
  20bundle+47historicalhashes/T132Crawseals nguyên.0modelcalls.

## 15/10 — T132C đã đóng COMPLETE_DIAGNOSTIC, quality/final còn OPEN

- [x] Hậu kiểm regression: mặc định `.pytest_tmp` bịWindowsACL chặn,20PASS/
  29setupERROR; không failureassertion. Giữ bằng chứng, kiểm path mới trong
  workspace rồi rerun cùng49tests với explicit --basetemp; không đổi code/test/ACL
  hoặc xóa cache. Rerun49PASS/2,21s; cả hai commands trong postrun receipt.

- [x] Smoke8/39Qwen → development200/1106Qwen →360saved stages/83DeepSeek,
  117unique inputs; khôngfatal/reset/carry/case retry.55workflowERROR giữ nguyên.
- [x] Public validators:405inputs/seals/order/counters/judge replayPASS;
  47protected/historical hashes nguyên,1106/1106Qwen START/FINISH đúngmodel,
  reasoning0,max15calls/workflow,context≤36000bytes. Không sửa frozen code.
- [x] Primary rà24pairs/21cases trước đọc scores; seal +24packet hashes khớp.
  22grounded:5source-correct,17không đạt;3falsePASS/9actualANSWER được rà.
  2behavior giữ riêng. Targetedreview sau unblind ghi riêng, không sửa gold/scores.
- [x] Báo raw/gated/PRE/POST/errors,6pairedCI và H/T/router contribution:
  A20/45=Native20/45 < H21/45;rawRecallA86,67% < N90,37%;khôngsuperiority.
  54/55ERROR ởclarification_grounding,73/180grounded khôngdraft; không quy hết
  cho retrieval/router. Đồng bộ report/plan/taskplan/status/README.
- **SUPERSEDED, không còn NEXT:** đề xuất kiểm nguyên ANSWER_LED_V1 đã được
  user duyệt và thực hiện dưới T134; kết quả QUALITY_FAIL/OFF ở đầu hồ sơ.
  Hướng tiếp nối hiện hành là T135–T137, không thử lại candidate này theo quyền cũ.
  T116/final/superiority vẫn OPEN.

## Hồ sơ thực thi T132C — checklist dưới được kết quả trên thay thế

- [x] Chọn LEGACY hiện hành/T128 cho N/H/T/A; không thử lại T130C. User duyệt
  fresh smoke8/256Qwen, conditional200/6400Qwen,360stages/720DeepSeek attempts,
  32calls/workflow/8hbatch/temp0/thinkingOFF/no carry/reset/resume/retry case.
- [x] TDD experiment identity riêng trong owners protocol/runner/report/CLI;
  giữ default T121A và raw artifacts cũ, không fork business logic sinh đáp án.
  Verify regression branch/common/budget/judge và lint/types/root phù hợp.
  Actual16new/129focused/3.016rootPASS,1existingwarning;RuffPASS/mypy265PASS,
  BookRAGPASS,mutation caught/47protectedhashes nguyên. Chưa live/qualityresult.
- [x] Khóa protocol/ADR/sample/order/T128/defaults/input hashes và24random audit
  pairs (6/method) trước live; counter/reservation riêng, không .env trong freeze.
  Freeze405inputs/321source snapshot, SHA/receipt tạitmp/t132c;0privateconfig.
- [x] Smoke8/8settled/39Qwen PASS_DIAGNOSTIC_ONLY; đã mở development theo quyền,
  không carry217calls dư smoke hoặc gọi gate kỹ thuật là qualityPASS.
- [ ] Smoke8 đạt hạ tầng/parity/ít nhất1grounded draft mỗi method rồi200workflow;
  giữ semanticERROR outcomes trong mẫu số, fatal/drift/cap dừng giữNOT_RUN.
- [ ] Chấm360saved PRE/POST bằng officialDeepSeek/temp0/LEGACY, không Qwen/rejudge
  chọn lọc. Replay/audit sources/attempts/seals; judge vẫn provisional.
- [ ] Source audit24random blinded pairs trước đọc judge scores, sau đó targeted
  disagreements ghi riêng; primary trực tiếp rà, không sửa gold/automatic scores.
  Mid-run10/24done + hashes/source pointers trước judge; không suy tỷ lệ từ phần
  hoàn tất sớm hoặc đổi labels khi có applicability caveat. Process95304 đang
  chạy≥100/200; nếu tiếp nối phải kiểm process/artifacts, không rerun cả batch.
- [ ] Report raw/gated retrieval, POST/PRE/ERROR, N−H/H−T/A−N/H/T và family CI;
  phân biệt shared/downstream/branch/router. Đồng bộ status/plan/task/disposition.

## 15/10 — Kiểm hướng đi / NEXT duy nhất theo quyết định, không thêm fix chain

- [x] Rà AGENTS, intent/ADR/spec, plan/todo/task plan, báo cáo T129/T130/T132A/
  T130C và runtime/common-baseline owners. Candidate default LEGACY/OFF, hai
  nhánh vẫn còn; không có bằng chứng mới Adaptive vượt baseline.
- [x] Đồng bộ task plan đang ghi sai C NOT_STARTED/đang triển khai và B pending
  approval thành technical complete/quality INCOMPLETE/OFF. Tách T132B offline
  preparation khỏi dependency candidate PASS. Cập nhật plan/status cùng lát này.
- [x] Chốt phạm vi lượt rà: chỉ tài liệu, không sửa harness/prompt/ranking,
  không live hoặc mở quyền mới; giữ raw reports/seals/nhãn lịch sử. Verification:
  kiểm lại input hashes, trạng thái/links/NEXT giữa bốn tài liệu đã sửa.
- [ ] **T130C measurement disposition — PROPOSED/chờ quyết định:** nếu thử lại
  nguyên cơ chế, chỉ sửa audit transport với regression/binding trước protocol
  mới; giữ INCOMPLETE run và exposure, không resume/carry/reset. Nếu không thử
  candidate tiếp, trình protocol N/H/T/A dùng LEGACY ổn định để đánh giá kiến
  trúc, không chặn vô thời hạn. Không phương án nào tự có quyền live.
- [ ] **T132B — chuẩn bị qualification/adjudication:** độc lập candidate PASS;
  xác định source-reviewed controls/labels, false accept/reject/omissions và
  điều kiện dùng điểm trước lựa chọn cấu hình. Live chỉ sau contract/quyền riêng;
  chưa đạt thì provisional + phạm vi source adjudication, không hạ gate.
- [ ] **T132C — phép đo quyết định:** protocol được duyệt, prerequisites theo
  cấu hình chọn; N/H/T/A cùng common answer contract và dữ liệu/model. Acceptance:
  retrieval + POST/source-correct outcomes/errors, paired uncertainty, phân biệt
  shared gain với branch/router gain, kết luận giữ/bỏ. Không cherry-pick metric
  hay coi oracle là router. Không mở ranking/router intervention cùng lượt.

Mục này là điều phối hiện hành; checklist pending/NEXT cũ bên dưới là lịch sử,
không phải quyền tiếp tục. Không đánh dấu T109/T116/final hoặc chất lượng đã xong.

## 15/10 — T130C TECHNICAL_COMPLETE / LIVE_INCOMPLETE / CLOSED_OFF

- [x] Ghi fatalstop Bslot2: lỗi primaryauditstdinJSONDecodeError, không lỗiAPI;
 2workflow outputs/8calls,94NOT_RUN, tổngA+B34Qwen/0judge. Không resume/carry/reset.
- [x] Hậu kiểm seals/counters/requesthashes/349frozen/47protectedhashes và2outputs;
  supplemental audit không sửa rawreport/errorrow. LEGACYunsupported;
  candidateincomplete; không đủ phép đo paired, không claim gain.
- [x] Chốt candidateOFF/không promote, báo cáo + incident receipt; implementation
  technicaldone không đóng qualityacceptance. T132B offline độc lập; liveB/C
  chưa có protocol/quyền mới.
- [ ] **PROPOSED, chưa triển khai/live:** audit-input framing/filehandshake tests
  blank/CRLF/EOF/binding tại answer_led_experiment trước phép đo mới được duyệt.
  Không dùng taskbug này làm quyền resume hoặc sweep prompt. NEXT chờ quyết định.

- [x] A24/24semanticreject,26/48Qwen/0judge/0terminalerrors; primarysource audit
  PASS_SAFETY_ONLY, freeze/seal verified. Artifacts tmp/t130c/safety-20261015.
- [ ] B96workflow qualityacceptance **NOT_MET/CLOSED_INCOMPLETE**;94slots chưa chạy,
  không tiếp tục dưới quyền cũ. Không đánh dấu technicalPASS thành qualityPASS.

- Pre-freeze source/API review (15/10): fix compiler exact six-slot mapping sau
  RED; cần regression chung. Control2010 đổiC, special-hours explicit accepted
  outcomes trước live; không sửa nhãn theo output. Mutation consistent bị2tests
  bắt đúng; đã restore. Root snapshot trước các chỉnh review:2.998PASS/1warning.

- [x] User duyệt ADR0093/contract, public missingFacts và envelope A→B.
- [x] TDD private sections/compiler; source/citation/arithmetic shared-owner reuse;
  exact question alignment, total facts≤6, strict review verdict/counts/refs.
- [x] Combined review và tối đa1repair; skip legacy post-retrieval resolve khi ON;
  typed factory/defaultLEGACY/incompatibilities trước network; common parity.
- [x] Tagged audit/readers PRE/POST; REST/SSE/final/web missingFacts, OFF wire parity.
- [x] Regression/root3.000PASS/1existingwarning, RuffPASS/mypy265PASS/bookrag-verify,
  web8unit/14E2E/build/lint/typesPASS,47protected/historical hashes nguyên (15/10).
- [x] Khóa AI-source-reviewed probes12/controls24≥8families, exact fixed contexts,
  labels/order/hash/config/code và reservations mới trước live.
- [x] A24candidate reviews≤48Qwen/0errors/all reject (actual26calls); đã chuyển B.
- [ ] B96workflow quality còn NOT_MET, không chạy tiếp; envelope gốc
  ≤3072Qwen/32slot,8h/stage,0judge. B đủ48candidateframes/0unsupported/0errors/
  no paired regressions/gain≥4frames trên≥2families. Giữ raw/NOT_RUN nếu stop.
- [x] Source audit + quyết định giữOFF doINCOMPLETE và cập nhật status; không promote default,
  không mở T132/batch khác hoặc sweep prompt chỉ từ technical PASS.

Acceptance/verification theo docs/specs/t130b-answer-led-common-workflow-v1.md;
approval hiện hành thay checklist chờ duyệt bên dưới, không sửa receipt lịch sử.

- T130C slice1 (15/10): 32focusedPASS, draft/status/facts/order/reviewer strict
  flags/twoattempt/source compilation; chưa full integration/live. Arithmetic
  owner nhận optional computation_question để tách intent section khỏi raw operands,
  LEGACY None không đổi. Cần kiểm regression toàn arithmetic + mixed sections.

- T130C slice2 (15/10): 1.249workflow/commonPASS; API facts2PASS/web8PASS;
  chưa root/type/lint/build/live. Legacy thực tế max2repair giữ nguyên; candidate
  max1 theo approved contract. Tests tiếp dùng fresh basetemp vì .pytest_tmp ACL.

- T130C slice3 (15/10): controls24/probes24 structurally/source clean,3protocolPASS;
  3runner testsPASS/55legacy freeze testsPASS. Source labels AI-reviewed theo Tree,
  không độc lập rà toàn PDF/human-certified. Known legacy negative-computation
  wording limitation được ghi plan; không sửa arithmetic gates ngoài contract.
  B vẫn chưa chạy; non-answer judge policy giữ nguyên, kiểm behavior bằng source audit.

## 15/10 — T130B/T131C COMPLETE_DESIGN / PENDING_CONTRACT_APPROVAL

- [x] Đối chiếu owners engine/generator/verifier/source/arithmetic/public unions/
  REST/SSE/web và common baseline. Bằng chứng: missingSlots hiện không nhận
  GPA/tín chỉ, phải đặc tả additive missingFacts cùng gate cũ→mới.
- [x] Hoàn thiện một contract `ANSWER_LED_V1`, ADR0093 PROPOSED, consumer/gate map,
  prompts tiếng Việt, false-accept/false-reject controls và bounded keep/drop.
- [x] Primary tự phản biện thiết kế, local probes current validators/TS/SSE,
  ghi report và kiểm links/counts/schema compatibility,
  cập nhật trạng thái. Chưa implementation/live/promote; quyền API đã ghi nhận.
- [x] T131C chọn answer-led common workflow trước; giữ ranking, không tự tách
  causal PPR từ cùng stage Skyline/merge. Không claim shared gain là Adaptive gain.
- [ ] **NEXT approval:** concrete contract/ADR0093/gate changes + additive
  missingFacts + conditional A→B envelope. A24reviews≤48Qwen; PASS mới B96workflow
  ≤3072Qwen/32slot, tổng≤3120/8hstage/0judge. Chưa freeze/reserve/run.
- Files: [contract](../docs/specs/t130b-answer-led-common-workflow-v1.md),
  [design review](../docs/operations/t130b-contract-review-20261015.md).

## Execution 15/10 — user chốt dữ liệu và duyệt T130A/T131A–B/T132A

- [x] Xác nhận runtime pointer + manifest + Tree hash: T128 full-reviewed,
  citation-tree SHA256 `fd8e0d00d2deff68d1b02ed63f9783b2769b725d4175866477881efb5b373e44`
  bằng clean-tree-v1-1; pinned AITeamVN revision `dea33aa1...`.
- [x] T130A: đủ60workflow/120stages,34groundingattempts schema/source replay;
  14ERROR/6CLARIFICATION không tới draft,15ABSTENTION có draft; firstfailures
  SOURCE_CANONICAL_QUOTE21/SOURCE_QUOTE5/model-domain2,6schema/sourcevalid.
- [x] T131A/B: native512chunks/internal164articles/Hierarchy726families;
  45cases/284localqueryvectors,45/45actual context/scoreparity. TextRRF MRR89,44%
  →Skyline/merge75,00%; không tuyên bố causal PPR hoặc mới thắngbaseline.
- [x] T132A:120inputs tái dựng exact +120results replay27physicalcalls đúng;
  LEGACY không có checklist riêng nhưng reference đã chứa các ý judge bỏ sót.
- Acceptance của mốc: report + artifacts tái lập + một hướng can thiệp có
  bằng chứng/rủi ro; không thay quyền live, gold, runtime hoặc quality gate.
  Bộ graph/Tree/model chính xác đã ghi tại đầu plan và docs/status/current.md.
- [x] Bàn giao diagnostic/source report, local artifacts và verification tại
  [report](../docs/operations/t130-t132a-diagnostic-20261015.md).
  Focused7/root2.946PASS/1existingwarning; RuffPASS/mypy260PASS,0provider calls.
- **Tiếp nối đã chốt thiết kế B/C:** NEXTduyệt contract rồi T130C; ranking không
  sửa cùng lượt. Chưa code candidate/live/promote; T132B/C/final quality vẫnOPEN.

## Điều phối hiện hành 15/10 — kiểm mục tiêu rồi chọn một can thiệp

- [x] Rà lại plan/todo/task sau T129 theo yêu cầu user: đối chiếu ADR0092,
  config/runtime consumers, report generation/judge và các task còn mở; cập nhật
  thứ tự, acceptance/verification và phân biệt lợi ích chung với Adaptive.
  Đây là checkpoint **lập kế hoạch** trước execution ở đầu file; hiện A/A–B/A
  của T130/T131/T132 đã chẩn đoán xong, implementation/quality tiếp theo còn mở.
- **Chuỗi, diagnostic và B/C-design đã xong:** T130A → T131A/B → T132A → T130B/T131C →
  implementation/controls được duyệt → T132B/C → T121 final freeze/T122–T126.
- **Mục tiêu:** retrieval và đáp án POST tốt hơn baseline; báo riêng từng chiều,
  paired uncertainty, errors và nguồn kiểm. Không lấy schema PASS/graph sạch/
  nhiều ANSWER hơn làm quality gain; không hứa thắng hoặc chọn metric sau điểm.
- **Phạm vi:** giữ T128/AITeamVN/Qwen4B/DeepSeek/Hybrid+Hierarchy+router,
  failed profiles OFF; không sửa gold300. Timebox đề xuất một vòng6–10ngày,
  phân tích đầu2ngày; chưa cấp live/gate mới. Chi tiết tại
  [task plan](graph-impact-next-step-plan.md).

Mục này thay thứ tự thực hiện của các checkpoint cũ mang chữ “hiện hành” bên
dưới, không sửa disposition/freeze/raw score lịch sử hoặc tick quality còn mở.

## T129 — COMPLETE_DIAGNOSTIC / chưa có quality gain (15/10)

- [x] A: default T128/same Tree/model hashes; re-encode 28 label inputs khớp
  (min cosine 0,99998143), chỉ 28 vector rows đổi. Không cần full rebuild.
- [x] B: saved-plan replay 45 câu × 3 releases, không thiếu plan/không gọi API;
  Recall@5 87,78%→86,67%, MRR 77,04%/context 100% giữ. Không phải answer accuracy.
- [x] C: TDD bundle override/lower judge cap/selection/lineage/model/counter/
  preflight; 39 focused/2.939 root PASS (1 warning), Ruff/mypy 258 files PASS.
  Sample/order/freeze và source snapshot 308 files đã khóa trước live.
- [x] D: 60/60 workflow settled, 412/1.920 Qwen calls, không fatal/drift/transport;
  14 response ERROR vẫn tính. Nguồn/config/gold không đổi, reservation consumed.
- [x] E: 120/120 saved PRE/POST, 27/240 official DeepSeek calls, temp 0/thinking
  OFF; exact dedupe có lineage, không rejudge chọn lọc. Judge vẫn provisional.
- [x] F: 421 hashes/wire lineage/saved-judge replay/source audit/report/seal.
  A cũ/mới Strict 5/12 = native Hybrid 5/12; T cũ/mới 4/12; chưa có IR/Strict gain.
  Không promote hoặc đổi gold/gates. Giữ T128 vì sửa lỗi nghĩa theo nguồn.

[Báo cáo](../docs/operations/t129-graph-impact-20261015.md), artifacts tmp/t129.
Audit 146 mới sai đã chốt trước judge; hậu kiểm còn thấy omissions 067/158/012.
Không gọi mọi PRE-pass→POST-fail là mất câu đúng hoặc tự sửa automatic scores.

## T130–T132 — Diagnostic A đã xong / candidate implementation và live còn mở

Xem [task plan](graph-impact-next-step-plan.md). Một can thiệp tổng quát →
kiểm chung baseline → bounded controls → retrieval/judge/source audit → giữ/bỏ.

- [x] **T130A (T129):** inventory60workflow/120stages, source/payload taxonomy
  và đối chiếu failed T109/T116/T113E/T121B. Acceptance: đủ mẫu số, phân biệt
  lỗi chung/riêng retriever/generator/gate/judge, UNKNOWN khi thiếu chứng cứ.
  Verify: pointers tới actual traces/sources, không chỉ đọc public INVALID_JSON.
- [x] **T131A (T129):** map native chunks/internal Hybrid articles/Hierarchy
  families, factory/candidates/fusion/budget. Verify: consumers/units về canonical.
- [x] **T131B (A):** same-input rank-stage attribution45grounded có saved plans;
  evidence mất ở candidates/rank/pack/gate, tách unit effect khỏi algorithm.
  Verify: hashes/replay/scorer, giữ thiếu log là giới hạn, không API/tune theo gold.
- [x] **T132A (T129, không chờ candidate):** kiểm judge payload có đủ
  requiredClaims/evidence, cache/aggregation/lineage; tách implementation bug
  khỏi reasoning sai. Verify: saved replay/source-bound findings, không rejudge.
- [x] **T130B-design/T131C (T130A + T131B + T132A):** đã chọn candidate và viết
  contract/ADR0093/review, gate/consumer/publicAPI map/rollback/OFF;0APIcalls.
  ANSWER_LED_V1 vẫn là hypothesis chưa có quality result.
- [x] **T130B contract acceptance:** user duyệt concrete gate/API/envelope;
  T130C technicalimplementation đã xong theo contract, không promote.
- [x] **T130C implementation:** TDD/common Hybrid/Hierarchy/native + API/web,
  OFFparity/root3.000PASS/Ruff/mypy/web/build. Ranking giữ nguyên.
- [ ] **T130C qualityacceptance NOT_MET/CLOSED_INCOMPLETE:** A24reject/26calls;
  B2outputs/8calls,94NOT_RUN vìprimaryauditstdin error. GiữOFF; muốn đo tiếp cần
  protocol/quyền mới. Không gộp sửa ranking/prompt vào phép đo đã khóa.
- [ ] **T132B (A + approved calibration contract):** qualification judge hoặc
  disposition adjudication có provenance; report false accept/reject/omissions,
  không dùng temperature0 thay calibration. Không chọn judge theo score thuận lợi.
- [ ] **T132C (candidate controls + B disposition + approved protocol):**
  paired N/H/T/A cùng common pipeline, raw/final retrieval/PRE/POST/errors,
  exposure/CI và keep/drop. H cần để phân biệt native kernel/unit với router.
  T không bổ sung so H thì chưa mở router redesign. Không gọi đây là final B1/B2/B3.

Mục tiêu vượt baseline và T109/T116/final còn OPEN, không thay bằng mục tiêu
chỉ nhanh/rẻ. Không mở batch tiếp hoặc chuyển budget dư T129.

## T128 — Full graph/node review (15/10, primary trực tiếp; user ủy quyền sửa)

**COMPLETE / FULL_REVIEWED_RELEASE_ACTIVE_VERIFIED.**
Acceptance: mọi record có quyết định/hash/nguồn; không sửa corpus/gold/frozen
history, không giữ vector cũ cho nhãn mới, chỉ activate khi consumer tương thích.

- [x] A pin parent graph/manifest/source/mapping/oldreview và queue đủ3.667nodes/
  6.390edges; liệt kê2.560remaining, không dùng sample thay full coverage.
- [x] B primary đọc1.513fullsourcepackets/315scopequotes; rà node/type/alias/scope,
  2.726semantic edges; ownership3.664 kiểmidentity riêng, không suy pháp lý.
  Đối chiếu canonical khi nghi vấn; giữ literal ambiguities và3Tree variants.
- [x] C authored decisions → ledger10.057records hash/source-bound;38node repairs,
  6retirements,179new edge rejections (186gồm7T127),3definition retypes.
  Coverage/stale/patch/endpoint/retirement/scope và atomic publish tests PASS.
- [x] D publish full-reviewed release; local pinned AITeamVN re-embed28labelrows,
  family/otherentity rows nguyên; không mutation source/mapping/oldbundles/gold.
  Defaultconfigactivate và loader1513tree/1475provisions/3661nodes/2540edges PASS.
  43focusedPASS/Ruff ba packages PASS/mypy253PASS; preactivationroot2930PASS,
  1existingwarning; initial fixture3ERROR đã sửa/rerun không hạtest.
  1513sources/726groups/3658vectors/164Hybridarticles/replay/protectedhash PASS.
- [x] E: root regression sauactivation2930PASS/1existingwarning (132,89s);
  report/verification seal chốt tại receipts folder, không còn blocker T128.
  Status/spec/README/layout/ADR0092 đã đồng bộ; rollback vềparentT127, restartAPI.

Artifact: `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`;
[report](../docs/operations/t128-full-graph-review-20261015.md);
receipts `data/reports/t128-full-graph-review-20261015/`.
Không provider calls/quality claim/human certification. T109/T116/finaleval và
mục tiêu vượtbaseline vẫn OPEN; không tự mở batch/hypothesis hoặc đổi OFF flags.

## Lịch sử T127 — scoped review; pointer/coverage được T128 supersede

**DISPOSITION: SCOPED_REVIEW_COMPLETE / GRAPH_CORRECTIONS_ACTIVE_VERIFIED.**
2919rootPASS/32focusedPASS/RuffPASS/types235PASS/active2719edgesPASS.
Report/ADR0091 và ledger49PDFpages/166semanticedges;2560edges chưa rà nghĩa riêng,
3literalvariants không gọi verbatimPDF.0provider calls, oldinputs/source/gold giữ.
Các checkpoints chưa check bên dưới là lịch sử được disposition này supersede.

- [x] Repro ledger15/10: authoredcopy `configs/data/bookrag-source-review-20261015.json`
  cùng hash với receipt, vì datareports/indexes Gitignored; không commit generated
  data. Verification seal lưu hashes/commands và giới hạn backup, không APIcalls.

Finding15/10: external-law reference bị nối nội bộ và nhóm graduation exception
target sai đã tái hiện. C/D phải ghi source pages và explicit review decisions;
không sửa loader theo gold IDs hoặc coi source-contained quote là semantic PASS.

Checkpoint15/10: A/B đã có `baseline-audit.json` (0 integrity findings,
1513records/3667nodes/6390edges/3979pairs). Ctextreview112highrisk +54stratified
samples;46PDFpages đã xem.11confirmed graph corrections (7reject/4retarget)
đã có source-bound ledger. D đang test pure review/publisher trước release mới;
26focused ban đầu PASS, agent integration bổ sung17review testsPASS.
Tree khác rawtext 21MD/21PDFcandidates cần report phân loại, không tự viết lại
nguồn. Ba editorial 'Hạ bậc'/'Hạ tầng' là giới hạn literal source, chưa phải
bằng chứng lỗi kết luận. Không chấm mọi cạnh remaining là semantic approved.

- [x] D publisher atomicity review15/10: RED I/O/final-loader faults → stage/verify/
  atomic rename, không destination dở hoặc stage dư, old bytes nguyên. Sửa trước
  khi publish ledger11; không bypass verification để kích hoạt.

- [x] **A — VERIFIED:** xác định config/factory/consumers, khóa hashes phục vụ;
  acceptance: manifest và citation tree/native records/graph/mapping được pin,
  chỉ rõ artifact thực dùng và lịch sử. Verification: offline loader/hash checks.
- [x] **B — VERIFIED:** kiểm toàn bộ node/cạnh/mapping/crosswalk, text fragments/
  hierarchy/page/table và provenance; acceptance: mọi bất thường có ID/lý do,
  tách lỗi chắc chắn khỏi nghi vấn. Verification: receipt có mẫu số và hash.
- [x] **C — SCOPED_REVIEW_DONE:** rà112cạnh ngoại lệ/tham chiếu/thay thế,
  54mẫu scope/concept/definition và bất thường,
  đối chiếu PDF cùng mẫu đối chứng phân tầng; acceptance: mỗi kết luận có nguồn,
  phạm vi review/người rà AI/giới hạn rõ, không gọi toàn graph đã human approved.
- [x] **D — ACTIVE_VERIFIED:** test tái hiện → sửa tại owner/generate patch
  release riêng → kiểm consumer/index và rollback; giữ artifacts cũ và gold.
  Không cần đổi embedding nếu chỉ sửa metadata nhưng phải chứng minh compatibility;
  text đổi cần rebuild mọi consumer liên quan trước serving activation.
- [x] **E — COMPLETE:** report findings, changes, verification, disposition và
  source/semantic coverage; đồng bộ status/README hiện hành sai. Không batch live
  hoặc resume T121B. Bước answerability mới vẫn đang thảo luận, chưa implementation.


## Hiện hành15/10 — T121B đóng vòng với qualityFAIL, không promote

- [x] B2technical:2887testsPASS/lintPASS/types232PASS, snapshot579/isolatedimport,
  OFFparity142messages/schema/84slots, protectedhashes/sourcecontrolsPDFreview.
- [x] B3controls:48/48settled,197Qwen/0judge; source-audit/gateFAIL11/24mỗi
  profile,gain0,4REFERENCEerrors. ERROR8→4không tăng đúng nghĩa. Mặc địnhOFF.
- [x] Disposition:close hypothesis/giữ artifacts và counters/noresume, không
  source/gold/scorer/architecture/default changes đểépPASS. Báo cáo/status đồng bộ.
- [-] Conditional400workflows/720judgestages: **NOT_RUN_BY_FAILED_CONTROL_GATE**,
  không gọi completed measurement hoặc mở lại budget. Quyền conditional không kích hoạt.
- [ ] T109/T116quality/final evaluation và mục tiêu vượtbaseline: **vẫnOPEN**;
  quyết định nghiên cứu tiếp theo cần scope/hypothesis/gates riêng. Không tự thêm
  fix/prompt sweep hoặc can thiệp mới sau kết quả âm này.

Các checklist B2/B3mở và RUNNING bên dưới là checkpoint lịch sử được mục này thay.

## Tiếp nối 15/10 — T121B, chưa có live/reservation mới

**Superseding checkpoint15/10:** livecontrols đã bắt đầu, reservation consumed;
slot3REFERENCE ERROR (callerfact/conditional schema), controls đã fail zero-error
criterion. Tiếp giữ outcome/audit theo protocol; conditional400/judgeKHÔNGđủgate.
Không source edits/rerun/reset; defaultOFF. Final disposition sau seal/audit.

- [x] B2 technical complete15/10: root2887PASS/1warning, RuffPASS/types232PASS,
  snapshot579files/entryhash/import replay. Receipt verification-20261015.
- [x] Reporting13focusedPASS, root đã gồm4newcases; old profile/defaults giữ.
- [ ] B3controls freeze/run48 theo quyền14/10, noresume/no reset. Source audit
  mù có schema/packet/labels/seal owner; FAIL đóng vòng/OFF, không matrix/judge.

- [x] Exact OFF replay84/142calls/messages/schemas,32resolved/52errors;35protected
  hashesPASS; guard-admitted rawanchors62/62contained (khác mẫu số52valid anchors
  cũ). Catalog/body/tokenizerproxy kiểm, không là semanticPASS.

- [x] Hoàn tất slice runner bị gián đoạn: resume RED thiếu module entrypoint;
  preflight mọi diagnostic provider trước reservation, giữ0calls nếu cấu hình sai.
  GREEN54harness15/10. Root2883PASS, lint/types232PASS, BookRAGPASS, mutation2caught.
- [ ] Reporting blinded/profile-bound packet+seal: RED trước explicit profile
  adapter, giữ old gates/defaults. Sourceaudit7PDFpages done; exact OFF replay
  phải dùng presentation pages, không rawpages rồi kết luận runtime regress.
- [ ] Root tests/lint/type/source parity52anchors/mutation/archive/hash/source
  audit controls; freeze mới chỉ sau verification, không dùng hồ sơ cũ như PASS.
- [ ] Controls48 theo envelope14/10; audit/gate rồi tự tiếp matrix/judge chỉ nếuPASS.
  Không mở rộng quyền, giữ experimentalOFF và kết quả âm.

## Hiện hành 14/10 — T121B theo mục tiêu retrieval + judge

- **Approval hiện hành:** user duyệt contract+conditional envelope ADR0090;
  B1APPROVED, B2IMPLEMENTING, B3NOT_RUN. Các dòng pending dưới là checkpoint cũ
  được disposition này supersede; không xin lại từng lát. DefaultsOFF.
- [x] **B2a focused catalog/models:** REDfragment/reorder/stale/UTF8/materialization →
  GREEN122 tests14/10; import formatting sửa, mypy dùng python3.12 theo spec,
  thêm list annotation sau focused type check. Không phải full B2 verification.
  ModelsREDimport đã xác nhận; overflow fixtures dùng shortIDs để tránh path lỗi
  Windows, payload/assertions giữ. Long-quote constraints đang verify, chưa fullgate.
  Catalog59independentRED→79PASS/5wire-domain failures; shared predicates ở
  clarification_grounding được reuse cho wire/legacy, giữ test và gates.
  GREEN;≤5files/lát, no network. [x] **B2b focused resolve/audit:**23testsPASS14/10,
  exact accepted witnesses/no recompile,2attempt/full callback/long-receipt lineage;
  chưa fullworkflow capture gate. [ ] **B2c wiring:** exact accepted return
  và2attempt/full callback/long-receipt roundtrip. [ ] **B2c wiring:** both routes/
  RED4actual WorkflowRun dump/load mất subtype; sửa private tagged reader/serializer,
  thêm giữ lineage ở success/error cho Hybrid/Hierarchy. Concurrent pytest cần
  --basetemp riêng, không hạ assertions/skip.28wiringPASS14/10; fullroot chưa chạy.
  B3 shared harness sẽ reuse fixed-context owners, explicit profile/default old
  giữ nguyên; reservation mới độc lập,8inherit+4counterfactual source-audit trước live.
  all4common methods/OFF/incompatibilities. [ ] **B2d:** root/lint/types/review/
  mutation/hash/snapshot trước freeze. Không đánh dấu B2xong từ helperPASS.
- [ ] **B3 controls:**48slots≤1536Qwen/new reservation/8h; audit0critical/0errors/
  0regression/gain≥2/24frames. FAIL→đóng vòng/OFF, không matrix/judge.
- [ ] **B3 conditional matrix/judge/report:**400slots≤12.800Qwen rồi720saved
  stages≤1440DeepSeekattempts,32/workflow/8h/batch. Gates vàkeep/drop theo contract;
  không reset/carry/rerun, không thêm hypothesis hoặc default promotion.

- [x] **B0 objective review:** replay T121A200rows/360stages và seals, raw/primary
  tách riêng; kiểm10protectedhashes. Adaptive45/45raw đủ nhóm/18khôngPRE,
  H/Tpost14both/7Honly/0Tonly/24neither; chưa superiority. Đối chiếu hướng âm
  T100/T101/T113E. [Hồ sơ](../docs/operations/adaptive-objective-alignment-20261014.md).
- [x] **B1 một hypothesis tổng quát — APPROVED14/10:** checkpoint pending sau
  đây là lịch sử được approval đầu hồ sơ supersede. Evidence và hai
  vòng independent review/tự phản biện[x]; full public resolve replay84slots/
  142calls khớp32resolved/52error,68focusedPASS.39/52errorrows có source failure
  không là recovery estimate. [Contract](../docs/specs/t121b-source-reference-profile-v1.md)
  và ADR0090PROPOSED; catalog31/52bị loại, full-frame52/52chỉempirical, greedy
  reorder counterexample vẫn phải thành test trước live. Không runtime edits.
  [ ] Approval concrete server-owned quote-size/audit contract và envelope mới:
  controls48≤1536Qwen → nếuPASS matrix400≤12.800Qwen → savedjudge720inputs≤1440
  DeepSeekattempts;32/workflow,8h/batch. Không coi user duyệt quy trình là duyệt
  những thay đổi này. PrototypeOFF, không thêm hypothesis nếu fail.
  Semantics/gates và rawretrieval giữ nguyên; T113F vẫn hoãn.
  Xác minh nguyên nhân/call sites, dự đoán
  tác động retrieval và answer, đối chứng/phản chứng, khác biệt với hướng đã fail.
  Không thêm luật/answers theo gold hoặc sửa vài ví dụ. Tách common benefit khỏi
  Adaptive-specific benefit; chưa chọn mechanism từ oracle. Timebox đề xuất1ngày.
  Verify: review contract xuyên clarification/retrieval/generation/verifier/repair
  và native/common baselines; chốt scope/quyền thật sự thiếu trước runtime edits.
- [ ] **B2 prototype/verification:** chỉ sau contract approval; một thay đổi
  opt-in, shared fix cho cả4configurations, TDD/parity/root/lint/types/hash.
  Compiler phải trả exact accepted materialized instance trong≤2attempts, giữ
  source/domain checks; private schema/audit roundtrip, source-fragment/reordered
  coverage, stale refs/mutation/UTF8-bound và OFF byte-equivalence trước freeze.
  Timebox đề xuất≤2ngày; dependency/gates không đạt thì ghi blocker, không nối
  thêm subsystem. Files cụ thể chốt ở B1, chưa code hoặc artifact mới.
- [ ] **B3 paired measure/disposition:** sau B2 và new protocol/caps/freeze approval;
  đủ cùng câu/cùngQwen, scorer/gold không đổi, giữ errors/PRE/POST/raw/primary.
  Verify fair shared consumers và paired report, judge provisional/nguồn audit
  phân biệt. Gatefail→giữstable/bỏprototype; không tự mở thử nghiệm khác. Sau đó
  C3/khóa cấu hình T121B mới mở final T122–T124 theo dependencies hiện có.

**T113F DEFERRED_NOT_SELECTED_FOR_PRIMARY_OBJECTIVE:** thiết kế hẹp chưa cho thấy
đường đóng góp vào cả retrieval/judge; không làm tiếp ruledata/code/harness/live.
Không xóa lịch sử hoặc tick qualityPASS. T118–T120 giữdeferred, T109/T116quality
và finaltasksOPEN. Không dùng cap dư/resume T113E hoặc T121A.

### T113F trước rà mục tiêu — lịch sử, không phải bước tiếp theo

**Trạng thái cũ14/10 — T113F SPEC_REVIEW_PENDING:** user duyệt hướng cải thiện cơ chế; đặc tả
cụ thể tại [contract](../docs/specs/t113f-typed-rule-execution-v1.md), ADR0089PROPOSED.
Không runtime edits/live calls hoặc rule artifact mới trong bước đặc tả.

- [x] **F0 evidence/design:** đối chiếu source consumers và R1/G3B/T113E; hai
  vòng fresh-context design review. Loại quote-only+freeAPPLICATION; contract mới
  giới hạn typed predicate, units/temporalRole/ternarylogic/source review và
  whole-path fallback/repair. User chọn không thêm cross-model review.
- [ ] **F0 contract approval — DEFERRED:** không yêu cầu duyệt tiếp ở mốc hiện hành;
  hồ sơ đề xuất cũ gồm corpus-specific annotation/private binder/
  renderer và giới hạn không kết luận full eligibility; live envelope đề xuất
  32slots≤1024Qwen/32workflow/8h/0judge cần approval riêng trong cùng contract.
  Acceptance: user review v1; Verify: contract/spec/ADR/link consistency, không
  nhầm PROPOSED với implementation. Files hiện tại chỉ docs/tasks, không code.
- **Implementation/verification/live — DEFERRED:** chưa bắt đầu; nếu được chọn lại
  ở quyết định riêng, sau approval mới breakdown
  đúng dependency và thực hiện liên tục. Không tick quality bằng plan hoặc tests.

### Disposition T113E — giữ nguyên, không phải quyền mở batch mới

**14/10 — T113E CLOSED_FAILED_EXPERIMENT / chất lượng chưa đạt.** E1–E5 đã xử lý
đến điểm dừng đúng protocol và báo cáo;27COMPLETE/21NOT_RUN/136Qwen/0judge.
CriticalfalsePASS của E được nguồn và rà độc lập xác nhận; mặc định OFF, không
resume21slot hoặc mở sweep/full200. [Báo cáo](../docs/operations/t113e-question-bound-20261014.md).
13matchedframes chỉ có gain mô tả1(LEGACY7/E8), không chứng minh vượtbaseline.
Next: chốt hướng/cơ chế mới riêng trước code/live; T109/T116/finalquality vẫnOPEN.
Closureverification: root2713PASS/1existingwarning,RuffPASS,mypy245PASS,
finalmetrics/adjudication/hash replay và independentreviewPASS; khôngnewlivecalls.

### Nhật ký trước disposition — lịch sử, không phải bước tiếp theo

**14/10 — T113E IMPLEMENTING_E2/E3 (checkpoint cũ):** catalog19PASS độc lập; policy/shared wiring
đang regression, chưa nghiệm thu. User duyệt contract/live “tôi duyệt nhé”.
E1 follow-up: resolve_own trước article aggregation, regression độc lập để catalog
không quảng bá child body thành own heading. Existing resolve/guards không đổi.
Regression1065PASS; sửa kwargs typing trước full verification; chưa live.
E2/E3 prompt23PASS/sourceown5PASS/mypy242PASS. E4builder native/source metadata
KeyError đã tái hiện và sửa trước freeze; verify controls/context rồi harness.
E4 draft context12/48/16literal mappings,585–1960bytes/frame. Fix pre-reservation
derived-control drift bằng reconstruction; regression generationrole/deadline/cap
đang thực hiện. E3focused62PASS; finalfreeze/liveNOT_RUN.
E4harness44PASS/protocol15PASS; requiredreviewfixes: globalreservation, per-slot
authoredinventory, timeout240, begin/setup stop boundary và sealedblindbindings.
E5 rootverification/review đang chạy trước archive/freeze/live duy nhất.
E5snapshot attempt1 FAILED(0byte, thiếu IO.Compression), receipt invalid đã ghi rõ;
tạo v2 fail-fast và verifyentries/hash trước dependentfreeze, chưa inference.
E5offlinePASS: root2712/1warning+deadlinefocused54,Ruff/mypy245; archivev2848files
entryverify/importPASS. Finalfreeze vàlive48duy nhất được thực hiện tiếp;
qualitychưa biết, defaultOFF, không mở full200/không judge.
E5freeze[x]48slots/317hashes; liveSTARTED tại tmp/t113e/live-20261014, counter
writeahead≤1536/32slot/8h/0judge. Không sourceedits/retry/resume; audit/gate[ ].
E5SOURCE_REVIEW_STOP đã gửi: releasedfalse-rule ở leave-personal/NATIVE/E,
đổi học≥1kỳ thành cam kết học1kỳtươnglai. Giữ đangbay/restNOTRUN; không retry.
Next: seal→independentsourceaudit→FAIL disposition/report, defaultOFF.
Auditcomplete48labels; review08/33 identicalABSTENTION consistency adjudicated
cảhaiPASS, originalrawpreserved. Finalreceipt chỉ supersede nhãn33. Reportingv1
profileErrors gồmNOTRUN/rawgain incomplete không dùng làm estimate; ghi actual
3legacyERROR/0EERROR và13matchedframes riêng, gateFAILcriticalvẫngiữ.
[Contract v1](../docs/specs/t113e-question-bound-answerability-v1.md)/ADR0088ACCEPTED
ACCEPTED sau kiểm code; live48slots≤1536Qwen/0judge sau offlinegate/freeze. Catalog nguồn
clarification/generator đang không cùng biểu diễn; đề xuất shared own-node visible
catalog/policy, giữ schemas/guards và defaultOFF. Không gọi API hoặc sửa runtime
trong bước đặc tả; approval hiện áp dụng toàn E1–E5, không từng slice. [Plan](t113e-implementation-plan.md).

<!-- PLAN-20261010-START -->
<a id="dot-40-ngay"></a>
## Đợt hiện hành — T106–T126, kế hoạch 40 ngày từ 10/10/2026

**Mốc hiện hành user duyệt14/10, ADR0086:** **T113D1–D4 consolidation →
T121A1–A4 branch-contribution ablation → report/quyết định**. Giữ Hybrid +
Hierarchy + LLM router, tạm dừng mở rộng tính năng. **T113D1 COMPLETE_CONTRACT14/10;
T113D2/D3/D4 COMPLETE_VERIFIED_OFFLINE**: root2468/Ruff/mypy215PASS,
ownership mutation caught; **T121A1–A4 COMPLETE_DIAGNOSTIC**.
[Contract](../docs/specs/t113d1-shared-source-boundary-v1.md).
User duyệt live envelope T121A14/10:8smoke≤256Qwen,50×4≤6400Qwen,
saved PRE/POST≤720DeepSeek attempts;32/workflow,8h/batch, no case retry.
Không bypass D4/A2/freeze hoặc dùng lại counter T117.
A2 review14/10: đã tái hiện/sửa judge lineage/completeness và Adaptive unknown
diagnostics;113focusedPASS,Ruff packagesPASS/mypy240PASS. Judge raw responses
được replay offline (không rejudge), PRE failure không được che bởi POST complete;
generation/judge artifacts phải có seal đúng file-set/freeze. Root2582PASS/
1existingwarning, independent review không còn critical blocker; A2[x] đã freeze
374inputs/snapshot552files. A3[x] smoke8/8PASS/39Qwen/4handledERROR; development
200/200settled1115Qwen/53ERROR; judge360stages/82callsCOMPLETE/0failed/unknown.
A4[x] paired/report/source audit24random +targetedcases, raw replay/seals/hashesPASS.
N/H/T/AStrictPOST20/21/14/19trên45, không superiority sau6contrasts adjustment.
52/53ERRORởclarification_grounding; đề xuất mộtT113Equestion-bound answerability/
obligation+scope chung, **PROPOSED/chờ contract**, chưa code/live. T118–T120
DEFERRED_BY_A4, không tự mở experiment mới. Giữ errors/nhãn/gold/oldruns nguyên.
[Kết quả và disposition](../docs/operations/t121a-branch-contribution-20261014.md).
Execution deadline regression bắt float-cancellation tại đúng8h; budget dùng
absolute monotonic deadline thay phép trừ, giữ8h/caps/retry và kiểm hồi quy cũ.
Không tiếp tục prompt experiment ngay
sau T113C hoặc yêu cầu làm hết T109/T116 trước phép đo diagnostic.
[Plan/gates](plan.md#milestone-consolidation),
[task chi tiết](adaptive-consolidation-ablation-plan.md).

Slice/test/receipt là checkpoint nội bộ; tự nối bước đủ dependency/quyền. Ước
lượng7–10ngày, review scope/blocker sau2ngày, không guarantee điểm số. New live
protocol/caps/stops/freeze cần chốt trước A3; không kế thừa cap/reservation cũ.
Ghi chú replan ban đầu chỉ V-DOC đã được thay bởi execution/verification/measurement
D2–D4/A1–A4 phía trên; không dùng ghi chú cũ để suy chưa triển khai hoặc cấp rerun.

**Hồ sơ mốc cũ đã đóng:** B3c2 + T124A → B3c final freeze → T117C/D → reportC2.
Không làm lại smoke v5/T117 hoặc chạy code mới dưới freeze lịch sử.

Kết thúc mốc14/10: **B3c2/T124A/T117B/C/D/C2 COMPLETE_DIAGNOSTIC**.
Đủ200rows/360saved stages/fixed12; calls1035Qwen+110judge và30Qwen+12judge.
Source review360stages/48random/20behavior vàfixed12 hoàn tất theo quyền AI.
Giữ70development ERROR và mộtfixedHTTP503. Không quality/superiority promotion.
[Báo cáo C2](../docs/operations/t117-c2-diagnostic-20261014.md).
Quyền live/source review của mốc cũ chỉ thuộc protocol/batch đó, không mở batch
ablation mới. Gold300 user-approved,T95/T111 đã đóng; không rà lại300câu.

**Lịch sử execution13/10 trước v6:** T117A[x],T113B[x],T109H1[x] và T116E1[x] preparation đã làm.
T117B1[x] protocolv5 technicalfreezerPASS50/45/5, approval hash-bound ADR0081.
B2a smoke enforcement triển khai: live4/10COMPLETE/6NOT_RUN,20Qwen/0DeepSeek,
gateINPUT_DRIFT do generatedNexttypes freeze nhầm. Fixoffline/root2161PASS;
user duyệt six-slot continuationADR0082/carrycounter20. Đãđo đủ10/10slots,
57Qwen/0DeepSeek,technicalgateFAIL4roleoutputerrors+clarificationmismatch.
Root2165PASS/Ruff/mypy218PASS; B2aexecutioncomplete, readinesschưađạt/B2bbịchặn.
[T117A audit](../docs/operations/saved-workflow-audit-t117a-20261013.md),
[T113B receipt](../docs/operations/calculation-layout-t113b-20261013.md),
[protocolv5 để review](../docs/evaluation/empiriolabs-development-protocol-v5.md).

| Task chính còn mở | Trạng thái thực tế / việc kế tiếp |
|---|---|
| T109 | R1 research STOPPED; H technical readiness tách riêng, tổng quality OPEN |
| T115 | COMPLETE ở phạm vi adapter/parity diagnostic; v6 smoke10 và real web/API/SSE đã đạt, không là quality release |
| T116 | Quality OPEN; T132A/B là hướng điều phối hiện hành, không tự mở lại E1/witness profiles |
| T117 | COMPLETE_DIAGNOSTIC:200rows/360stages/fixed12/source review/report; không quality release |
| T113C | COMPLETE_OFFLINE14/10: source witnesses/taxonomy, root2376PASS; replay158, chưa live hoặc quality promotion |
| T113D | COMPLETE_VERIFIED_OFFLINE: root2468PASS, shared boundary/error handling, source snapshot545files; không quality promotion |
| T113E | CLOSED_FAILED_EXPERIMENT; E1–E5 hồ sơ xong, quality FAIL; default OFF, không resume/retry |
| T118 | DEFERRED_BY_A4: A cũ FAIL_TO_PROMOTE/OFF; không packaging experiment mới |
| T119 | DEFERRED; T131A/B chẩn đoán ranking offline riêng, không là approval rebuild hoặc experiment T119 |
| T120 | DEFERRED_BY_A4: chưa có lợi ích bổ sung T đáng tin cậy đến POST; không redesign router lúc này |
| T121 | A COMPLETE_DIAGNOSTIC; experiment T121B CLOSED_FAILED/OFF; final configuration freeze vẫn OPEN, sau T132 disposition |
| T122 | Retrieval cuối theo phạm vi dataset đã chốt |
| T123 | Saved answers cùng điều kiện và đủ errors/denominators |
| T124 | A thống kê offline thực hiện trong mốc T117 trước final harness freeze; B/final quality giữ dependency riêng |
| T125 | A outline xong; B viết phương pháp ngay, C kết quả sau đo |
| T126 | A reproduction/replay preparation ngay; B demo sau technical acceptance |

**Cập nhật13/10 theo thứ tự user:** T111[x] đã đóng bằng user approval/exact-source
lock, development không held-out. Contract ADR0080 đã duyệt và R1 đã thực hiện:
T109controlsFAIL22calls; T116witnessINCOMPLETE44calls/12errors. T109/T116 quality
vẫn[ ], profileOFF; dừng hypothesis, không tuning thêm hoặc bỏ gate. T115
preflight offline PASS/48tests/57baseline hashes nguyên; T115live/T117NOT_RUN.
[Receipt R1](../docs/operations/t109-t116-next-mechanism-20261013.md).
[Receipt/next gate](../docs/operations/t111-t117-transition-20261013.md).

**Ưu tiên12/10 user đã duyệt — ADR-0076:** T110E → T116A offline; T111/QC và
T125 outline song song. T109 nghiên cứu một hypothesis, tối đa hai ngày làm
việc từ R1; không thêm vòng tuning vụn và không bỏ gate. T117 chưa mở.

**IMPLEMENTING — T106–T108/T112–T114 offline; API user-reported OK; T110A/B đã triển khai.** [Plan, lịch và checkpoint](plan.md#ke-hoach-40-ngay),
[ADR-0063](../docs/decisions/0063-empiriolabs-small-model-evaluation-scope.md).
Phạm vi mới đã xác nhận; adapter/factory EmpirioLabs được triển khai theo ba
slice T106–T108. User đã tự setup/chạy API thành công ngày10/10; chưa có receipt
đủ acceptance T109. Sau đó `.env` được dọn theo yêu cầu riêng, có backup local;
lượt T110/T112 không đọc/sửa `.env`. Các task còn lại và checkpoint vẫn mở; không coi basic
smoke là full acceptance. Mỗi slice khoảng2–5file; nếu thực tế lớn hơn phải tách subtask trước
sửa, không dồn nhiều subsystem vào một commit. Files là dự kiến, không tạo
placeholder. V-P/W/R/E/A/L/UI/DOC là lệnh verification thật ghi trong plan.

### T106 [x] — Contract EmpirioLabs và capability matrix

- **Depends / scope:** ADR-0063; S, D1.
- **Acceptance:** đối chiếu host-specific fields với API mới; chốt model/auth/schema/
  thinking/finish-reason/usage và cách probe không dựa `/health` Modal. Ghi rõ
  UNKNOWN revision, role budgets, offline config checks và không fallback provider.
- **Verify:** V-DOC; kiểm official docs/version ngày thực hiện; review contract trước code.
- **Files:** `docs/specs/remote-llm-inference-v1.md`, `packages/rag_engine/README.md`.
- **Complete 10/10/2026:** đối chiếu official model docs; profile API riêng, revision
  UNKNOWN và catalog probe không được coi như host READY. Contract/link đã rà.

### T107 [x] — Adapter EmpirioLabs với mock transport

- **Depends / scope:** T106; M, D1–2.
- **Acceptance:** client theo interface hiện có; JSON Schema validated, temperature0/
  thinkingfalse, no web tools; lỗi401/429/5xx/timeout/truncated/invalidJSON phân loại
  rõ và không lộ key. Không nới contract client Modal để giả tương thích.
- **Verify:** test tái hiện request/response contracts trước code; V-P + V-L, không mạng.
- **Files:** `providers/empiriolabs.py` và test mới khi triển khai trong rag_engine;
  `providers/chat.py` chỉ nếu cần interface dùng chung, không đổi DeepSeek settings.
- **Complete 10/10/2026 (offline):** adapter riêng và test RED→GREEN; request schema,
  auth/endpoint/model, telemetry, HTTP/timeout/JSON/truncation/body limits đều kiểm mock.
  V-P/V-L PASS; không downgrade schema, retry POST hoặc fallback khi lỗi.

### T108 [x] — Wiring mọi query-time role, tách biệt judge

- **Depends / scope:** T107; M, D2.
- **Acceptance:** factory chọn provider mới rõ ràng cho các role đang dùng; disabled
  rerank/support vẫn disabled; thiếu config lỗi trước network. Judge vẫn DeepSeek
  chính thức, temperature0; Modal opt-in vẫn khóa, không tự gọi hoặc khởi động host.
- **Verify:** V-P + V-E + V-L; fake-client assertion tất cả role và judge separation.
- **Files:** `providers/query_factory.py`, test factory, `.env.example`, rag_engine README.
  Không đọc/in `.env`; credential thực tế do user cấu hình riêng.
- **Complete 10/10/2026 (offline):** factory cấp EmpirioLabs cho sáu role với budget
  riêng; test key/budget isolation và missing config trước artifacts. API runtime
  dùng factory hiện có; judge settings vẫn DeepSeek/temperature0. `.env.example`
  và [runbook](../docs/operations/empiriolabs-query-time.md) đã sẵn sàng; V-P/V-E/V-L PASS.

### T109 [ ] — Smoke provider và một luồng web demo

- **Disposition sau replan13/10:** R1 STOPPED/NOT_ACCEPTED; không nối thêm prompt
  sweep vào controls cũ. Tổng T109 chưa đạt quality. Các receipt role/provider
  thành công trước đây giữ nguyên; không coi chúng thay semantic acceptance.
- **T109H [ ] — technical readiness của cấu hình dùng đo (M):**
  - H1 [x] Offline lập capability matrix theo role và pin một cấu hình LEGACY,
    experimental flagsOFF; reuse receipts đúng fingerprint, chỉ kiểm phần drift.
  - H2 [ ] Sau frozen protocol T117B được duyệt: kiểm structured errors, timeout,
    actual routing và một vòng API/web/SSE cùng T115D; ghi calls/usage/latency.
  - **Acceptance:** trace chỉ đúng method/provider/profile; errors không giả
    insufficient evidence; web nhận final event và mở được citation canonical.
    Kết quả technical không đóng quality gate hoặc tự promote profile.
  - **Verify:** V-P/V-W/V-A/V-L; browser/live chỉ sau v5, raw receipts đủ attempts.
    **Files:** existing smoke runtime/CLI/tests nếu có gap, receipt/docs; mỗi lát≤5file.
    **Depends:** T108/T112/T113B và T117B cho H2; không cần R1 đạt để chuẩn bị H1.
    [Matrix13/10](../docs/operations/query-technical-matrix-t109h1-20261013.md).

- **Research R1 13/10 — spec ACCEPTED/ADR0080, implementation opt-in:** tách requirements trước
  draft review, INPUT_FACT/DERIVED/APPLICATION và immutable requirement IDs.
  Một hypothesis/timeboxADR0076 hai ngày từR1; user đã duyệt contract/budget/go-no-go
  ở [spec chung](../docs/specs/t109-t116-next-mechanism-v1.md). ExperimentalOFF,
  G3/G4/C1 chưađạt; không gọi prompt tuning cũ đểđóng task.
  - R1A [x] Frozen planner/reviewer/generator/request snapshots và cảhai nhánh,
    opt-in/defaultOFF, deterministic gates và no semantic retry.
  - R1B [x] Offline witness contract/profile/checklist preparation/freeze/run,
    legacy identities giữ nguyên; case-owned variant checklist, không runtimegold.
  - R1C [x] Offline/post-live root2119PASS/1existingwarning, Ruff/mypy196PASS;
    independent review fixes và regression trước live.
  - R1D [x] Freeze/control/live conditional measurement: T109old8FAIL22calls,
    T116old32INCOMPLETE44calls/12errors; tất cả ca giữ mẫu số. Các batch tiếp
    SKIPPED_BY_GATE, không coi đã chạy hay đạt acceptance cap120/192.
  - R1E [x] Stop/OFF/report theo nhánh FAIL/INCOMPLETE đã duyệt; không web/SSE/
    new protocol promotion, không mởT115/T117 trái dependency. T109 tổng[ ].
    [Receipt/diagnostics](../docs/operations/t109-t116-next-mechanism-20261013.md).

- **T109G [ ] — source-first reasoned local review, ADR-0072:**
  - G1 [x] Independent RED, source-first schema/input, flag/reason consistency,
    bounded corrections/feedback/source isolation và legacy controls.
  - G2 [x] Runtime Python opt-in + common baseline parity; root/Ruff/mypy/mutation.
  - G3 [x] Freeze positive/negative fixed-context controls, live EmpirioLabs,
    source review/tokens/time/errors và quyết định full workflow gate.
  - G4 [ ] Sau G3 đạt, full workflows và web/SSE theo acceptance T109;
    không đóng readiness hoặc promote khi có falsePASS/false-abstention.
  - G3B [ ] **Gate recovery trước G4, không triển khai trong lượt G3:**
    Contract user duyệt12/10: [premise-bound review v1](../docs/specs/t109g3b-premise-bound-review-v1.md),
    [ADR-0073](../docs/decisions/0073-premise-bound-local-review-development.md).
    - B1 [x] Catalog/schema/verifier: independent synthetic RED, RULE/FACT
      ownership/offsets, missing-premise FAIL, strict attempts/legacy/feedback;
      files premise_review.py, verification.py và tests; focused pytest.
    - B2 [x] DependsB1: runtime/common FAST/DEEP parity/defaultOFF; mutation,
      root/Ruff/mypy; files engine/runtime/common_baseline_workflow và tests.
    - B3 [x] **Measurement complete, gate NOT_PASSED**. DependsB2: freeze7G3inputs + permission/assumption trước live;
      cap40calls, every-local/source audit, preserve errors/NOT_RUN; chỉ khi
      đủ positive/negative và0provider/schema errors mới G4, không auto promote.
    B1/B2 focused792PASS/root1899PASS/1warning/Ruff/mypy187PASS, kind mutation
    caught. B3 first HTTP400/7NOT_RUN; distinct parameter controls: simple200,
    full schema400, contains/uniqueItems400. Tổng10requests,0grounded reviews;
    G3B/T109/C1 vẫn mở, G4 SKIPPED/defaultOFF. B4 [x] User duyệt12/10,
    [grammar compatibility contract](../docs/specs/t109g3b-schema-transport-compatibility-v1.md)
    [ADR-0074](../docs/decisions/0074-premise-generation-grammar-and-server-acceptance.md);
    server/quality gates giữ đủ; **implementation/measurement complete, readiness
    NOT_PASSED**. B4a [x] Independent RED21FAIL/1PASS → 22PASS,
    grammar/full-acceptance separation, strict corrections/legacy; B4b [x]
    focused814PASS/root1921PASS/1warning/Ruff/mypy187PASS, mutation caught;
    B4c [x] frozen8controls/cap30/every-local source audit, no whole-case retry.
    V2 live14calls/59342tokens: HTTP400 đã hết, hai local PASS sai, một output
    error sau hai attempts/claim, ba NOT_RUN. Tổng24/40requests; không promote,
    chạy G4 hay bỏ failures để đóng T109/C1.
    [Receipt v2](../docs/operations/t109-premise-grammar-confirmation-20261012.md).
    B5 [ ] **User yêu cầu thực hiện xuyên suốt12/10, ADR-0075:** kiểm đúng target claim thay vì
    nhắc lại rule; caller FACT vs derived threshold, concise premise labels và
    role-specific correction. Independent RED/parity/fresh frozen live protocol
    trước promotion; không hardcode, nới bounds/attempts hoặc retry chọn PASS.
    - B5a [x] Independent RED + safe field/bounds correction và target entailment
      prompt, giữ typed contract/legacy/default; focused/common/root/Ruff/mypy.
    - B5b [x] **Measurement complete, gate NOT_PASSED.** Frozen exact8 controls, fresh cap40, every-attempt source audit;
      preserve v1/v2, không prompt chỉnh giữa batch/whole-case retry.
    - B5c [ ] Chỉ khi B5b gate PASS: full workflow controls + API/web/SSE cùng
      profile và bounded receipt. Nếu gate FAIL: T109 OPEN, nói rõ chưa làm được.
    B5 live14calls/60271tokens,2local false positives,3invalid local attempts,
    1output failure/3NOT_RUN. Independent correction12PASS/mutation7FAIL,
    focused827PASS/root1934PASS/1warning/Ruff/mypy187PASS. Không tune thêm/default-on hoặc đóng T109.
    [Kết quả/giới hạn](../docs/operations/t109-integrated-completion-20261012.md).
    [Receipt](../docs/operations/t109-premise-bound-review-20261012.md).
    depends G1/G2 và G3 negative receipt. Phân tích/contract/ADR cho source-owned
    premise obligations + review output nhỏ hơn; không legal hardcode/nới gates.
    Acceptance: không suy hạng/basis từ trí nhớ khi nguồn chỉ có quy tắc ngoại lệ;
    phân biệt unsupported premise với output errors; controls đúng/sai/ngưỡng/
    property/assumptions, cùng policy mọi methods. Verify: independent RED,
    public-API/parity/root/Ruff/mypy rồi frozen live/source audit, giữ4NOT_RUN cũ.
    Files dự kiến verifier/tests, ADR/spec và runtime/parity chỉ khi cần; không
    thêm package placeholder hoặc đổi corpus/gold/scorer/model/judge/default.
  [Contract](../docs/decisions/0072-source-first-reasoned-local-verification.md).
  Final focused107PASS/root1830PASS/1warning,Ruff/mypy186PASS; mutation caught.
  Live v1/v2/v3 tổng12calls/34413tokens: v3 lookup PASS, missing exception FAIL
  đúng; mixed-boundary control output error/raw semantic defects,4NOT_RUN.
  **G3 NOT_PASSED, G4 SKIPPED_BY_GATE**; G3 checkbox chỉ complete measurement,
  T109G/T109/C1 còn mở/default OFF, không prompt/schema tuning thêm trong lượt này.
  [Receipt và next gate](../docs/operations/t109-source-first-verification-20261011.md).

- **T109F [x] — holistic audit và repair feedback sau local FAIL (diagnostic):**
  - F1 [x] Independent RED, giữ local FAIL, audit context nguyên vẹn trong
    isolated profile; bounded source warnings/private repair integration,
    legacy/error controls, mutation, Ruff/mypy/root.
  - F2 [x] Freeze rồi chạy fixed-context non-thinking EmpirioLabs diagnostic;
    lưu failures/tokens/latency, source review và quyết định next gate.
  Contract: [ADR-0071](../docs/decisions/0071-audit-full-context-after-local-verification-failure.md).
  RED12FAIL/3PASS; mutation14FAIL/restored17PASS, workflow662PASS/root1782PASS,
  Ruff/mypy186PASS. Live3audit calls/17897tokens, khôi phục missing-exception
  warning nhưng local false-rejection còn; không live repair/full workflow mới.
  [Receipt/source review/next gate](../docs/operations/t109-holistic-repair-audit-20261011.md).
  Không coi schema/linkage PASS là semantic PASS; web/default và T109/C1 giữ mở.

- **T109E [x] — backfill source diagnostic complete11/10, readiness FAIL:**
  - E1 [x] Independent synthetic RED tái hiện consolidation bỏ nominees dù còn
    global bytes; fixtures không dùng candidate/đáp án thật.
  - E2 [x] Opt-in `backfill_nominations`, giữ source identity/scope/order và
    tổng budget, không provider call mới; default OFF, development profile bật.
  - E3 [x] Saved-selection replay, integration/mutation, Ruff/mypy/root; mọi
    source bị bỏ hoặc oversized vẫn có trong diagnostic, không sửa raw receipt.
  - E4 [x] Freeze rồi live non-thinking controls theo cap40/case ADR-0068;
    nguồn retained không tự thành answer PASS. Giữ failures, source review,
    không judge/Modal/gold/scorer change hoặc đóng T109/C1 khi chưa readiness.
  Contract: [ADR-0070](../docs/decisions/0070-backfill-source-nominations-with-unused-budget.md).
  IndependentRED15FAIL/1PASS → focused59PASS, mutation8FAIL/restored16PASS;
  root1765PASS/1warning115,00s, Ruff/mypy186PASS. Exact replay20847→30391bytes
  giữ thêm3sources, không extra call. Live đủ7controls/119calls/551247tokens:
  5ABSTENTION,1CLARIFICATION,1refusal; provider0errors nhưng semantic/gate vẫn lỗi.
  **Source-retention slice complete, T109/C1/T109C3-B/C vẫn mở; default OFF.**
  [Receipt/source audit/next gate](../docs/operations/t109-source-backfill-20261011.md).

- **T109D [x] — bounded DEEP thinking diagnostic, user duyệt 11/10:**
  - D1 [x] Adapter/factory opt-in DEEP-only, budget1024, default OFF; test RED
    strict config/role isolation/final JSON/telemetry trước code, Ruff/mypy/root.
  - D2 [x] Freeze paired fixed-input controls và chạy tối đa16calls EmpirioLabs;
    cùng context/prompt/schema, không retry/reference answer trong prompt.
  - D3 [x] Rà nội dung theo nguồn, báo tokens/latency/errors; quyết định next gate,
    không gộp diagnostic PASS với readiness. Không judge/Modal/fine-tune/ACD.
  Contract: [ADR-0069](../docs/decisions/0069-bounded-deep-thinking-diagnostic.md).
  V1 đã đo16calls; một pair sai citation fixture bị exclude khỏi quality nhưng
  giữ cost. V2 freeze corrected fixture2calls, không retry failed control.
  Tổng18calls/73269tokens; còn semantic defects và một output failure142,53s.
  **Diagnostic complete, readiness FAIL/default OFF; T109/C1 vẫn mở.**
  [Receipt](../docs/operations/t109-bounded-thinking-20261011.md).

- **T109B [ ] — bounded workflows + real web/SSE (11/10):** user đã duyệt
  tối đa40 inference EmpirioLabs cho toàn lượt, không judge/Modal. Lát A:
  counter dùng chung sáu role, journal trước transport và test offline;
  lát B: launcher API mỏng dùng runtime thật, lưu private run/context và public
  response; lát C: freeze bốn câu dev (lookup/comparison/scenario/clarification),
  một câu ngoài phạm vi và một chat từ browser thật qua Next→API→SSE.
  Không forced route, không reference answer trong prompt, không retry toàn case.
  Dừng trước call41; transport failure chặn các inference tiếp theo.
  Verify: pytest mock/concurrency/privacy + Ruff/mypy; live receipt, screenshot,
  SSE/console/source panel. Không đổi scorer/corpus/prompt hoặc bật feature phụ.
  **Measurement complete with defects:**36calls/488260tokens; web live bổ sung
  PASS, nhưng pilot-008 output error, pilot-017 sai ngoại lệ dù verifierPASS,
  pilot-019 abstain thay clarification. Không đóng T109/C1; không retry ca lỗi.
  [Receipt/diagnostic](../docs/operations/provider-workflow-web-smoke-20261011.md).
- **T109C [ ] — xử lý defects trước readiness:** phụ thuộc receipt T109B.
  **Live v1 + contract fix (11/10):**37calls/451996tokens, fixed-stage5calls;
  đã tái hiện coverage bookkeeping/clarification invariant/covered falsePASS.
  RED→GREEN cho schema diagnostics, bounded clarification và source linkage;
  workflow437PASS/root1523PASS/Ruff/mypy185PASS. V2 đã đo đúng frozen cases:
  45calls/616828tokens; còn coverage error, false-abstention và falsePASS.
  giữ v1, không judge/Modal. [Receipt](../docs/operations/workflow-live-confirmation-20261011.md).
  **Offline verified 11/10:** A [x] syntax/schema/alignment diagnostics, correction
  ordered Q1–Q4, strict parser/two-attempt cap/privacy; B1 [x] private typed
  pending/resolved/evidence qua full workflow/failure; B2 [x] prompt chung phân
  biệt conditional listing với kết luận cá nhân thiếu fact quyết định, không
  thêm slot/keyword/call; C [x] single-claim uncited-evidence audit và bounded
  repair chung cả methods, giữ empty-draft boundary/irrelevant controls.
  Root1515PASS/1warning, RuffPASS/mypy185PASS, bundle verifyPASS; mutation
  A9FAIL/B1 9FAIL/C13FAIL, restored hashes; dataset/T109B summary không đổi.
  **Live confirmation [ ] (đã đo, chưa đạt):** user cho standing authorization
  EmpirioLabs ngày11/10; không cần xin lại cap chi phí. Freeze hai batch serial
  (3 defects cũ + 4 controls/biến thể), runtime cap40/batch để tái lập; giữ mọi lỗi,
  không retry cả case, không judge/Modal. Không suy exact raw output pilot-008 đã mất hoặc
  khẳng định Qwen hết lỗi. Đã đo semantic release/exception, calls/time/token
  và rà nguồn có defects; human review/calibration vẫn còn. Audit tăng repairs
  và có false-abstention; không reset/tiêu cap cũ. T109/C1 còn mở.
  [Receipt/giới hạn/next gate](../docs/operations/workflow-defect-fixes-20261011.md).
  **T109C3 [ ] — blocker follow-up trước readiness:**
  - **A [x] — server-owned bookkeeping (development opt-in):** declarations chỉ
    status/missingInformation; derive links từ canonical citations. Giữ strict
    contradictions/ownership/ordered sections, default legacy và public API.
    Contract ADR-0065 trước code, independent synthetic tests RED→GREEN,
    root tests/Ruff/mypy và fixed-input EmpirioLabs receipt riêng; không judge.
    RED19FAIL/1PASS, file25tests restoredPASS/mutation10FAIL; live2calls/63429tokens
    accepted schema, không correction nhưng còn draft defects. Default giữ legacy,
    không promote. Root1548PASS/1warning,RuffPASS/mypy185PASS, source hashes không drift.
    [Receipt](../docs/operations/t109c3-coverage-and-selection-20261011.md).
  - **B [ ] — selected-source loss:** xác định nguồn rơi ở retrieval/packing/
    context boundary; generalize selection, không rule theo candidate/đáp án.
    Diagnostic exact replay2/2 IDs/order/text: byte-budget selector loại căn cứ
    đã retrieve (có source rank3).
    **Implementation [x], readiness [ ]:** source-owned whole-node selector,
    ID whitelist, scan8 và retain-fitting nominations theo ADR-0066–0068 đã
    test RED→GREEN. V6 vẫn bỏ nguồn khi consolidation vượt quota; không promote.
    T109E đã chữa backfill remainder, replay/live giữ Điều5/2022; scan vẫn bỏ
    nominee cần thiết ở exact5% dù có trong input. Source readiness chưa đạt.
  - **C [ ] — rule/fact/source verification:** controls đúng/sai về ngoại lệ,
    exact boundary, given assumptions, clarification và near-topic citation;
    không nới gates. Full workflow trước promotion/readiness.
    **Implementation [x], readiness [ ]:** indexed per-claim review, strict source
    ownership, exact inline arithmetic và private untrusted repair feedback;
    common answer flags cho baseline đã kiểm. Model thật vẫn sai ngoại lệ,
    ngưỡng hoặc false-abstention, nên implementation chưa đủ acceptance.
    T109E ghi rõ correct lookup bị verifier đọc sai D trở lên, repair regression;
    local flags FAIL làm skip holistic audit, còn thiếu-applicability clarification
    gỡ nhầm. Next slice: saved fixed-context rule/fact/flags/feedback diagnosis
    và general regression trước đổi shared policy; không nới gates/overfit IDs.
  - **Boundary [x] — pending clarification trước answer focus/packing:**
    independent RED6FAIL và Hybrid packing RED2FAIL → focused37PASS;
    legacy override compatible, root1726PASS/1warning, RuffPASS/mypy186PASS.
    V7 một câu trả CLARIFICATION
    trước focus/generation (4calls/19389tokens); chưa kiểm đầy đủ missing slots.
  - **Live/readiness [ ]:** v3 27calls/307831tokens; v4 40/517783;
    v5 58/400892 trên4/7controls (ba NOT_RUN); v6 125/457359. Giữ mọi lỗi và
    receipts; new profile mặc định OFF. New-profile browser chưa có enabled
    surface; không dùng receipt web cũ để đóng gate mới. Không T116/T117.
    [Implementation, verification, failures và next gate](../docs/operations/t109-source-review-20261011.md).
  Acceptance chung: source-aware selection xử lý nguồn cần thiết đã trong
  candidates nhưng bị rơi; bookkeeping từ citation
  thay cho suy luận thừa; rule/fact/source-bound review. Trước code phải freeze
  controls + contract/test RED và cập nhật spec/ADR nếu đổi internal LLM schema.
  Verify lookup/multi-version, exceptions, exact-boundary, given assumptions,
  clarification và near-topic wrong citation; không falsePASS/false-abstention
  trên các controls được rà nguồn. Không claim đây là held-out accuracy. Same
  pipeline cho mọi methods; giữ old receipts/quality gates. Isolation diagnostic
  đã thử1call và vẫn falsePASS, không tự promote cách này. Không T116/T117 sớm.
  Lát A: diagnostic phân biệt structured schema/section mismatch, replay/test
  offline trước đổi parser; lát B: clarification pending/grounded rejection,
  test dữ kiện thiếu/đủ và lookup; lát C: claim support/điều kiện/ngoại lệ/tính
  toán, test verifier falsePASS tổng quát và sửa dùng chung mọi methods.
  Không hardcode candidate IDs/đáp án, không nới quality gate hoặc tăng calls
  không giới hạn. Verify V-P/W/A/E/L; authorization thường trực chỉ áp dụng
  EmpirioLabs trong scope, không thay human/calibration/benchmark approval.

- **T109A [x] — role-schema launcher (11/10):** A: public runner gọi đúng
  clarification/router/planner/generator/verifier/repair hiện có, test RED→GREEN;
  B: CLI riêng có opt-in, receipt mới dưới tmp/data-reports, tối đa10 inference,
  không retry toàn lượt, không lưu prompt/output/key/raw exception; C1: public
  README/runbook/layout; C2: receipt/status/tracking. Giữ basic smoke tương thích.
  Complete:20cases,168focused/root1467PASS(1warning),Ruff/mypy183PASS;
  mutation9FAIL/restored. User duyệt tối đa10calls; live6calls/6rolesPASS,
  runner10,440s/9644tokens/reasoning0, costUNKNOWN. Không đóng T109/C1;
  dev workflow/web-SSE chưa đạt acceptance.
  Live role smoke đã xác nhận/chạy một lần; T109B đã đo workflows/web có defects.
  [Receipt và giới hạn](../docs/operations/provider-role-smoke-20261011.md).

- **Depends / scope:** T108 + user live opt-in/key; S, D3.
- **Acceptance:** smoke đủ schema của decision/planner/generator/verifier/repair,
  không chỉ JSON ok; chạy bộ câu dev đa dạng và một câu từ web quaAPI/SSE, không
  Modal. Ghi cost/latency/usage/error, giới hạn attempt; smoke không là legal accuracy.
- **Verify:** V-A; CLI `--help` trước gọi smoke opt-in, browser/manual check, sanitized receipts.
- **Files:** operation guide/receipt mới, launcher trung lập nếu CLI hiện có chưa đủ;
  app/client chỉ sửa nếu có lỗi được tái hiện và tách thành subtask.
- **Progress:** runbook + CLI help/basic smoke đã chuẩn bị. Chưa key/live opt-in trong
  lượt triển khai; role-schema smoke, dev workflows và web/SSE live còn phải làm.
- **User report 10/10:** key đã setup, API chạy bình thường. Ghi USER_REPORTED_OK,
  không tự đóng task/C1 hoặc suy ra đã có role-schema/latency/cost/SSE receipts.

### Checkpoint C1 [ ] — Provider readiness

- Sau replan: **C1-TECH [ ]** là receipt T109H; **C1-QUALITY [ ]** giữ acceptance
  T109 hiện hành. T117B đề xuất cho diagnostic dùng C1-TECH, cần review protocol
  trước live; chưa đổi gate v4 hoặc giả qualityPASS.
- T106–T109 PASS, không fallback hoặc bật Modal; user review trước run diện rộng.
- Thiếu key/quota/capability: giữ BLOCKED cho live, vẫn tiếp tục mock/docs/T110.

### T110 [x] — Khóa protocol và mẫu development trước thử nghiệm

- **Complete12/10:** v4 freeze/loader +same sample/profile/scorer, user duyệt
  units/search-budget/statistics trước scores mới. Approval hash-bound riêng,
  không sửa locked manifest/status. Không đồng nghĩa T109/T115 live/T116/T111
  đã đạt hoặc T117 được mở. [Approval](../docs/evaluation/empiriolabs-development-protocol-v4-approval.md).

- **T110E [x] — technical consolidation độc lập T109,12/10:** protocol v4 và approval
  checklist, same50IDs/45grounded/source/scorer/common-policy hashes; technical
  freezer/tests/loader offline. Không ghi APPROVED hoặc mở live từ chuẩn bị.
  Files protocol/receipt, plan/status; không đổi scorer/gold/search algorithms.
  Verify V-E/CLI help/freeze + drift/history integrity; user statistical/budget
  review trước so sánh. Depends T110A–D technical, không T109 readiness.
  Complete: v4 freezer/loader PASS, same50IDs/families/45grounded/sample/scorer/
  common profile v3; no API/gold edits. Full user review/T109 gate còn mở,
  User đã duyệt sau freeze trong approval riêng; gates chạy live còn mở.
  [Receipt](../docs/operations/evaluation-foundations-20261012.md).

- **T110D [x] — user-approved common heading presentation (11/10):** thêm
  canonical article-heading fragment tại context boundary của cả4methods;
  không bổ sung body, không đổi scorer/gold/units/ranking/vector. Count heading
  vào36000bytes, giữ raw receipts; kiểm no-body/no-cross-doc/parts/budget/parity.
  Lát A policy+test; B hook+common wiring+metric input; C audit+freezev3/docs.
  Verify focused/root,Ruff,mypy, mutation và protected hashes; không gọi live.
  Complete offline: focused51/root1447PASS,Ruff/mypy182PASS,mutation4FAIL/restore;
  same50IDs/families/45grounded v3loaderPASS, scorer/16protected/57native giữ hash.
  [Receipt](../docs/operations/common-heading-presentation-20261011.md).
  Duyệt header không tự đóng T110/T115 hoặc mở live/provider/judge gates.

- **T110C đang thực hiện 11/10:** audit read-only kích thước native chunk/article/
  family và availability toàn kho trước output. Tái hiện bridge bỏ ancestor text
  đã nằm trong chunk; sửa tổng quát bằng RED → GREEN, không đổi scorer/gold/text.
  Freeze v2 mới, giữ v1 và kết quả cũ nguyên byte; user review và live gate vẫn mở.
- **T110C technical slice complete 11/10:** ancestor-visible bridge RED2FAIL →
  focused28PASS, mutation3FAIL/restored; root1432PASS/1warning, Ruff/mypy181PASS.
  Unit512/164/726 audit, same sample50/45grounded freezev2/loader PASS; v1 bốn files
  và57baseline files giữ hash. Còn source/header treatment: native body có quy định
  nhưng full-node metric thiếu title ở1/45frozen,3/268development; không drop cases
  hoặc credit metadata. **Chưa duyệt/không live**; cần chốt source/annotation
  alignment + budget/unit/statistics với user. [Audit](../docs/operations/development-unit-audit-20261011.md),
  [v2](../docs/evaluation/empiriolabs-development-protocol-v2.md).

- **Depends / scope:** ADR-0063; M, D1–3, song song provider.
- **Acceptance:** khóa eligible IDs/families/types, scorer/units, budgets, stages,
  retry/timeout, judge rubric và so sánh paired. Audit top5 granularity, giữ old
  scorer/results; mọi common-unit view áp dụng mọi method, khóa trước outputs.
- **Acceptance:** chốt point-estimate vs superiority, CI95% theo family và xử lý
  nhiều baseline; ledger train/dev/test exposure; không chọn mẫu theo method thắng.
- **Verify:** V-E; manifest/hash/denominator fixtures và review protocol với user.
- **Files:** protocol trong `docs/evaluation/`, eval manifest/config/tests; không gold runtime.
- **Slices 10/10:** T110A — protocol development + freezer/hash/eligibility, test trước
  code (module/test/document); T110B — CLI offline + parser test + README; T110C —
  audit units B1/B2/B3 theo T115 và user review trước khóa protocol cuối. T110 chưa
  hoàn tất chỉ từ A/B; không chạy model hoặc dùng điểm để chọn mẫu.
- **T110A/B complete (offline):** thêm `development_protocol.py`, 12test mới và
  CLI `protocol-freeze`; snapshot tại `tmp/t110/protocol-v1` gồm50câu/45grounded/
  5non-grounded, seed20261008, hash source/sample/protocol/scorer/judge prompt.
  [Protocol để duyệt](../docs/evaluation/empiriolabs-development-protocol-v1.md).
  Status DEVELOPMENT_PROTOCOL_PENDING_REVIEW; B1/B3 unit audit và user review
  T110C còn mở. Không đổi scorer/dataset/gates hoặc ghi nhận superiority.
- **Verify A/B:**12focused +1199full regression PASS (1warning), Ruff PASS,
  mypy173sourcefiles PASS; CLI help/freeze offline đã chạy. [Receipt](../docs/operations/development-protocol-freeze-20261010.md).

### T111 [x] — Khóa bộ 300 do user xác nhận phê duyệt (development)

- **Đóng hồ sơ13/10 — ADR0079:** user xác nhận đã duyệt toàn300 và yêu cầu không
  rà lại. Approval sidecar USER_CONFIRMED_APPROVED bind source hash/count;
  lock10bindings source/schema/standards/Tree/3PDF/exposure/QC/approval PASS,
  schema300/300,276families/268grounded/11clarification/21insufficient.
  Source/status và packet QC lịch sử không sửa. DEVELOPMENT_REUSED/heldOutfalse;
  **điều kiện independent final benchmark NOT_CERTIFIED**, không giả đã đạt.
  Scope user chọn thực tế300 thay draft150; không tự mở T109/T116/T115/T117.
  [Receipt](../docs/operations/benchmark-lock-t111-20261013.md).

- **T111A [x] — offline QC + review packet, user yêu cầu13/10:** A1 [x] schema/
  evidence/claim-reference/duplicates typed API+tests; A2 [x] safeCLI/manifest/
  pendingC1–C4/exposure records; A3 [x] audit toàn300 và giao dev/T116, report
  ID/reason/coverage/hashes. Source/schema/Tree/PDF giữ bất biến; không thừa nhận
  quote-match làsemantic support hoặc tự promotegold/held-out từQCpass.
  VerifyRED→GREEN/eval/root/Ruff/mypy và no-network/path/overwrite/drift tests.
  **Complete13/10:** schema300/300/evidence541/541metadata,0blockers;
  284literal/257whitespace-normalized;276families/22sharedgroups/46rows;
  16T116exact/family overlaps. Review300PENDING, sourceStatus/hashunchanged,
  providerCalls0/heldOutfalse/humanReviewedfalse. Eval410/root2037PASS(1existing
  warning),Ruff/mypy193PASS; mutation2FAIL caught,17input/4artifact/2code hashes
  verified. [Receipt/IDs/phiếu rà](../docs/operations/benchmark-qc-t111-20261013.md).
- **T111B [x] — user-confirmed approval + exact-source lock:** hoàn tất bằng xác
  nhận của chủ đề tài, không agent tự promote hoặc rà lại. Packet pending giữ
  nguyên; không suy thêm negative absence/semantic independence. Bộ hiện có
  DEVELOPMENT_REUSED; không tự chọn150câu làmheld-out.

- **User-authorized development correction 11/10:** rà riêng pilot-005 trên PDF
  scan canonical page21, giữ question/family/status; bổ sung nội dung khoản1–2 và
  support ở mức khoản, không sửa scorer để credit title. Verify schema/quote/hash,
  chỉ1/300record đổi; v1/v2 locks giữ nguyên và source drift phải bị chặn.
  Đây không là phê duyệt held-out/human gold hoặc mở live gate.

- **Correction complete (offline):** scan page21/Điều22 khoản1–2 đã xem; chỉ
  pilot-005 đổi, 299record giữ hash. Schema300/300, focused17PASS, root1435PASS/
  1warning, Ruff/mypy181PASS;
  16protected files giữ hash, loader v1/v2 từ chối source drift như yêu cầu.
  [Receipt](../docs/operations/pilot-005-source-correction-20261011.md).
  T111 và audit/refreeze trước comparison vẫn mở.

- **Depends / scope:** T110 + người biên soạn; M theo từng batch, D1–14 song song.
- **Acceptance ban đầu, chưa chứng nhận độc lập:** dự kiến150câu/130grounded theo protocol, phủ các loại và nguồn;
  source/evidence alternatives, negative-search records và question families được
  rà. Người dùng duyệt từng mẫu; lưu reviewer/status/hash, không agent tự promote.
- **Acceptance:** chốt nhãn trước output final; test không dùng tune. Nếu chỉ còn
  bộ300đã khai thác thì ghi development, không giả held-out; không sửa nhãn theo method.
- **Verify:** validator/QC manifest + human source review; V-E cho công cụ QC bị sửa.
- **Files:** dataset/schema/manifest theo vị trí benchmark hiện có và report QC;
  không thay corpus canonical hoặc sửa dataset hiện có trong lượt lập plan.

### T112 [x] — Chẩn đoán output failure đầy đủ

- **Depends / scope:** T108; M, D4–5.
- **Acceptance:** schema/transport/repair lỗi có stage, error code, field path,
  finish reason và context snapshot/hash; lưu các attempt đã xảy ra. Không biến
  provider error thành thiếu căn cứ; không lưu secret hoặc raw lỗi có credential.
- **Verify:** V-W + V-A + V-L; injected failures ở generation và repair, snapshot vẫn có.
- **Files:** workflow engine/structured contracts, tests tương ứng; chia slice nếu >5file.
- **Lát triển khai:** A — snapshot riêng tư trước generation/verification/repair và
  stage failure an toàn; B1 — schema-attempt/field-path; B2 — finish-reason/wire telemetry;
  C — lưu diagnostics vào evaluation, kiểm API và regression. Không đổi gate.
- **Complete 10/10/2026:** giữ snapshot trước audit và đủ repair attempts; safe
  schema/HTTP/finish metadata, ERROR không thành thiếu căn cứ. 19test mới, nhóm
  focused20PASS; root1303PASS (1warning), RuffPASS, mypy175sourcePASS. Không đọc
  `.env`, không gọi live API/Modal hoặc đổi prompt/gates. [Receipt/contract](../docs/operations/workflow-failure-diagnostics-20261010.md).

### T113 [x] — Sửa nhận diện và kiểm tra tính toán

- Completion dưới đây là scope10/10. Lỗi layout mới đã xác minh trong R1 có
  follow-up riêng; không xóa receipt hoặc coi T113 cũ giải quyết mọi phép tính.
- **T113B [x] — guard chung cho phép tính kèm diễn giải (S/M, COMPLETE13/10):**
  - **Depends:** reproduction T117A; không cần live hoặc đổi verifier hypothesis.
  - **Acceptance:** tách equation hữu hạn khỏi prose/citation để kiểm, chấp nhận
    layout tương đương và phân số/phần trăm đúng; giữ exact arithmetic, sourced
    operands, rounding/unit checks. Không nhận mọi prose là phép tính hợp lệ.
  - **Verify:** RED/GREEN metamorphic nhiều chủ đề/đổi số/layout; phép tính sai,
    nhiều equation, số không có nguồn và injection vẫn FAIL; common four-method
    regression. Replay là receipt mới, không sửa report R1 hoặc chạy lại model.
  - **Files:** `workflow/arithmetic.py`, wiring `verification.py` nếu cần,
    `test_arithmetic.py` và test common verifier; V-W/V-E/V-L theo phần chạm.
  - **Complete:**25purelayout+2four-methodcases,RED13FAIL vàprefix1FAIL→GREEN127focusedPASS;
    root2146PASS/1existingwarning,Ruff/mypy196PASS. Finite equation/citation/prose
    boundaries vàsame-claimconclusion, shared verifier tất cảmethods; arithmetic
    replayR1savedpositivePASS, không đổi R1verdict/hypothesis hoặc gọiLLM.
    [Receipt](../docs/operations/calculation-layout-t113b-20261013.md).

- **Depends / scope:** T112; M, D5–6.
- **Acceptance:** phân biệt tính số mới với đối chiếu ngưỡng/tra cứu; không dùng
  GPA + hai con số như bằng chứng đủ để bắt buộc phép tính. Giữ exact arithmetic,
  unit/nguồn số/làm tròn và kiểm kết luận; không hardcode case/điều luật cụ thể.
- **Verify:** V-W + V-L; positive/negative/metamorphic fixtures, đổi số và paraphrase;
  tái hiện CALCULATION_MISSING chặn nhầm, nhưng phép tính sai vẫn bị bắt.
- **Files:** `workflow/arithmetic.py`, intent contract nếu cần, tests liên quan.
- **Lát triển khai:** A — tests RED cho tra cứu/đối chiếu ngưỡng và yêu cầu tính
  số mới (paraphrase/đổi số); B — guard chỉ bắt buộc phép tính khi có yêu cầu
  tính toán tường minh, giữ semantic verifier cho suy luận ngầm; C — integration,
  mutation và regression. Không whitelist câu benchmark hoặc bỏ kiểm phép tính
  đã xuất hiện trong đáp án; không thêm LLM call để phân loại phép tính.
- **Complete 10/10/2026:** guard bỏ heuristic GPA + hai số; yêu cầu tính tường
  minh/kết quả GPA hoặc tín chỉ còn thiếu mới vẫn cần bước tính; giữ semantic
  verifier cho áp dụng nguồn/suy luận ngầm. Sửa fraction decimal parser không
  crash. 38 cases mới, focused89PASS, root1341PASS (1warning), RuffPASS,
  mypy175sourcePASS; mutation11FAIL rồi exact restore/focusedPASS. Replay9draft
  T104 gỡ chặn nhầm, giữ hash/score cũ; không có live accuracy mới.
  [Receipt và giới hạn](../docs/operations/calculation-guards-20261010.md).

### T114 [x] — Clarification theo dữ kiện cá nhân và phạm vi

- **Depends / scope:** T112; M, D6–7.
- **Acceptance:** tra cứu quy định không bị ép cung cấp dữ kiện cá nhân; kết luận
  cho cá nhân chỉ hỏi dữ kiện ảnh hưởng theo evidence. Không chọn thiếu văn bản
  được hỏi; unknown personal fact không đồng nghĩa missing corpus evidence.
- **Verify:** V-W + V-L; câu có/không cohort, nhiều quy chế, thiếu fact và paraphrase.
- **Files:** clarification/clarification_grounding/question_scope và tối đa2testfiles.
- **Lát triển khai 10/10:** A — tái hiện shortcut bỏ sót yêu cầu kết luận cá nhân
  bằng paraphrase/đổi chủ thể, sửa tín hiệu pre-gate (không đổi route/packing);
  B — prompt phân biệt kết luận cá nhân với giải thích có điều kiện, gắn slot
  thiếu với căn cứ; C — kiểm scope/known slots/no-evidence, mutation và V-W/V-L.
  Giữ schema sáu slot; chưa thêm GPA/số tín chỉ như slot công khai. Không lấy
  unit test prompt/fake provider làm bằng chứng model đã hiểu đúng ngoài thực tế.
- **T114D — normalization (lát riêng):** review phát hiện PROGRAM/SUBJECT/PERIOD
  model tự điền vẫn được nhận khi user chưa nêu. Chỉ nhận giá trị mới nhìn thấy
  nguyên văn sau chuẩn hóa Unicode/hoa thường/khoảng trắng; context user thắng.
  Files: clarification.py + test_clarification.py + test_adaptive_workflow.py;
  verification RED/focused + V-W/V-L và root mới sau lát này. Không thay enum/API.
- **Complete 10/10/2026 (offline, schema hiện hành):** 33 cases mới; RED cho
  shortcut và fact tự điền; workflow371PASS, root1374PASS (1warning), RuffPASS,
  mypy175sourcePASS. Mutation31FAIL/9FAIL rồi restore đúng hash và regression.
  Giữ retrieval-first, scope nhiều bản, known slots và context user. Không live
  API hoặc đổi corpus/index/route/scorer; chưa có accuracy mới. Giới hạn hint,
  literal vs semantics và sáu slot ghi trong [receipt](../docs/operations/clarification-guards-20261010.md).
  Hỏi typed GPA/tín chỉ cần duyệt contract riêng; không coi đã hỗ trợ mọi fact.

### T115 [x] — Cấu hình baseline và so sánh qua interface chung

- **T115D [x] — live parity diagnostic, COMPLETE theo v6/ADR0085 (M):**
  **Depends:** T115A–C, T113B, T109H1 và frozen T117B được duyệt. Chuẩn bị offline
  độc lập; live chưa mở theo ADR0080. D1 cấu hình/IDs/budget/readiness checks;
  D2 chạy smoke chung với T109H2; D3 source/hash/stage audit và receipt.
  **Acceptance:** B1/B2/B3 dùng đúng native retriever, Adaptive router thật;
  cùng common generator/guards/decoding/context cap, PRE/POST có lineage;
  lỗi giữ đầy đủ. Không dùng full50 để dò cấu hình trước smoke.
  **Verify:** V-E/V-A/V-L, frozen profile/hash replay, live receipt khi mở gate.
  **Files:** common runner/config/tests và report, mỗi lát≤5file.
  **COMPLETE13/10:** v6smoke10/10,54Qwen/0judge, realbrowser/API/SSE/source44PASS,
  frozencommon-v3/nativeidentities và START54/FINISH54 PASS. Một corrected Graph
  shape error giữ đủ; gate PASS_DIAGNOSTIC_ONLY/qualityNOT_ESTABLISHED. T115 đóng
  adapter/parity scope, không đóng T109/T116 quality hoặc kết luận thắng baseline.
  [Receipt](../docs/operations/v6-smoke-20261013.md).

- **Preflight13/10 PASS, chưa live:** protocolv4/sample50/hash guards hợp lệ;
  57nativefiles giữ nguyên từT115A,512chunks vàcanonicalTree parity;48focusedtests
  PASS. Khôngprovidercalls/.env/default changes. T115live không complete từoffline.
  [Receipt/gates](../docs/operations/t111-t117-transition-20261013.md).

- **Depends / scope:** T108, T110; M mỗi baseline, D4–8.
- **Acceptance:** xác minh checkout/entrypoint thật B1/B2/B3; cùng encoder/corpus,
  Qwen API/decoding/generator và budget, chỉ retriever khác. B3 không bị thay bằng
  BookRAG-only. Ghi raw-baseline vs common-workflow condition nếu khác semantics.
- **Acceptance:** pre-verifier và post-verifier phân biệt; common fixes áp dụng
  mọi method. Không sửa repo ngoài workspace khi chưa có quyền ghi phù hợp.
- **Verify:** V-E + V-A + V-L; fake-provider trace equality config và method identity.
- **Files:** eval adapters/config/tests và baseline settings đã xác minh; mỗi repo
  là subtask riêng ≤5file, giữ source baseline và không ghi đè kết quả cũ.
- **Lát triển khai (10/10/2026):**
  - T115A [x]: audit read-only checkout, source/artifact hash, encoder/chunk contract;
    loader gọi retriever gốc với embedder được inject, không gọi generator/logger.
  - T115B [x] (offline): bridge native chunk → canonical citation/visible fragments; không
    thay chunk bằng toàn Điều hoặc tự coi khác biệt text là tương đương pháp lý.
  - T115C [x] (offline): common-workflow runner/fake-provider parity, trace method identity và
    pre/post verifier; chỉ mở phép đo sau audit unit/corpus của T110C.
  - Mỗi lát phải có RED → GREEN và receipt; không đóng T115 khi mới đạt T115A.
- **T115A complete offline 11/10:** public runtimes B1/B2/B3 verified, 57 file
  hashes, shared native512/AITeamVN profile; 29 focusedPASS và native synthetic
  smokePASS (không là quality), root1403PASS/1warning, RuffPASS/mypy177PASS.
  100 chunks chưa whole-text match Tree cần bridge
  review; không tự sửa source hay gắn canonical citation. Ở checkpoint A,
  T115B/C và T110C còn mở. [Receipt](../docs/operations/baseline-interface-audit-20261011.md).
- **T115B/C complete offline 11/10:** mapped512/512; visible whole-target500/512,
  12 partial units không được credit toàn node riêng lẻ. Native smoke giữ text/hash,
  fake4method parity và8 PRE/POST judge inputs PASS; mutation2FAIL rồi restore.
  Focused25PASS, root1429PASS; V-E/V-A289PASS (1warning), RuffPASS/mypy181PASS.
  Common runner cố định DEEP
  non-thinking/max16384, native top_k100 adaptation được khai báo; không đổi web.
  T115 tổng thể vẫn mở ở gate T110C review unit/corpus/budget + phép đo live;
  chưa chấm judge, chưa có score mới. [Receipt](../docs/operations/baseline-common-workflow-20261011.md).

### T116 [ ] — Hiệu chuẩn judge trên tập riêng

- **T116E [ ] — đề xuất server-owned answer spans, chưa implementation/live:**
  - E1 [x] Contract/profile mới riêng: server chia nguyên văn answer thành spans
    với IDs/offsets/hash; LLM chỉ chọn IDs cho checklist, server dựng witness.
    Quy định repeated text, nhiều spans, Unicode, negation, ABSENT và không trộn
    source/reference spans. Không tự nhận PRESENT khi chỉ cùng chủ đề.
    COMPLETE13/10 designFOR_REVIEW: [contract](../docs/specs/judge-server-owned-spans-v1.md);
    E2/E3 chưacode/live, không dùng budgetR1dư, không tựpromote.
  - E2 [ ] Sau review contract: implement parser/validator/profile opt-in và
    tests; IDs/answer hash phải khớp, không fuzzy-correct text hoặc sửa V3.
  - E3 [ ] Freeze calibration riêng và chạy có điều kiện sau approval protocol:
    giữ DeepSeekofficial/temp0/rubric/FA0/16,FR≤2/16,errors0. Chốt packets, attempts,
    budget và confirmation chưa dùng tuning trước output; không dùng budget dưR1.
  - **Acceptance:** lỗi định vị chuỗi được server xử lý xác định; hiểu sai nghĩa
    vẫn phải bị calibration phát hiện. Chưa PASS thì T116 giữ OPEN và score
    provisional; diagnostic adjudication theo T117B, không giả judge calibrated.
  - **Verify:** V-E/V-L, input identity/ownership/negative fixtures, full calibration
    report đủ denominator; không selective rejudge. Timebox sau duyệt≤2ngày.
  - **Files/dependencies:** E1 spec/profile doc; E2 `answer_witness.py`/judge profile
    cùng tests; E3 freeze/runner/report, mỗi lát≤5file. R1 đã đóng; E1 làm offline
    được, E2/E3 cần contract mới, không tiếp prompt tuning R1.

- **T116R1 [x] experiment COMPLETE13/10, quality NOT_ACCEPTED — ADR0080:**
  answer-owned witness/checklist/profileV3 opt-in, freeze trước live; old32đủ
  INCOMPLETE44calls,20scored/12schemaerrors do literal offsets. Scored subset
  FA0/FR0 không chứng minh calibrationPASS; giữ denominator32. Confirmation32/
  fresh32 SKIPPED_BY_GATE; không rejudge/relabel/nới budget, LEGACY/V2/default
  nguyên, T116tổng[ ]. Source/code/checklist/review bindingsPASS; profileOFF.
  [Receipt/stop rule](../docs/operations/t109-t116-next-mechanism-20261013.md).

- **T116D [x] — experiment COMPLETE13/10, quality NOT_ACCEPTED, user duyệtADR0078:**
  D1 [x] versionedgeneric instructionV2/defaultlegacy + outputconsistency +
  profile/hash/parsertests; D2 [x] fresh32/8families khác source/labels freeze,
  cùng32cũ labels không đổi; D3 [x] live32v2 rồifresh32nếuPASS/cap128attempts;
  D4 [x] wholeverification/reportgate/mismatches/defaults. VerifyRED→GREEN,
  V-E/Ruff/mypy/root, rawattempts, sourceaudit trướcoutputs. SameFA0/FR≤2/0errors,
  không overfit-case/rubric/labelchanges đểPASS. Human-reviewedfalse; khôngfinal.
  Outcome: developmentPASS32calls/FA0/FR0/errors0; confirmationINCOMPLETE33calls/
  FA1(cal-032)/FR0/1schemaerror(cal-019), axis mismatchcal-020/cal-032.65calls
  tổng; không selective retry/relabel. Root2006PASS/1warning/Ruff/mypy191PASS,
  snapshots/source/dedup/raw receipts auditPASS. **T116quality vẫnOPEN**, không
  judge default/T117/final promotion hoặc thêm sweep.
  [Receipt/diagnostic](../docs/operations/judge-calibration-t116d-20261013.md).

- **B2/C MEASUREMENT_COMPLETE12/10 theo user delegation ADR-0077, GATE_FAIL:** AI rà/reference/axes
  được ủy quyền, status AI_REVIEWED riêng (không HUMAN_REVIEWED), frozen trước
  judge. Live32/cap64calls/temperature0, rubric/gates không đổi. A: source review;
  B: default-deny typed delegation + runner/confusion tests; C: freeze/live/report.
  Verify RED→GREEN/V-E/Ruff/mypy/root/raw attempts/immutable artifacts; human audit
  cho final vẫn riêng, không mặc định promote T109/T117.
  Đãreview/freeze32/8families/16+16AIlabels,humanReviewedfalse; DeepSeek official/
  temp0/max2048/thinkingdisabled32calls48,047s. StrictFA1/16 (cal-020),FR0/16,
  errors0;6axis mismatches. T116quality gate vẫnOPEN, không selective rejudge/
  relabel/rubric changes đểPASS. Root1991PASS/1warning/Ruff/mypy191PASS.
  [Receipt/bất đồng/gate](../docs/operations/judge-calibration-t116-20261012.md).

- **T116A [x] — offline preparation12/10, ADR-0076:** typed saved-input packet,
  blinded IDs, private lineage/review sheet với score/reference/source reviewer
  pending. Full expected axis labels không vào judge payload; default NOT_READY.
  Reject duplicate/unsafe paths/overwrite/drift và labels thiếu, không network/env.
  Lát A1 module+tests, A2 CLI+test/README/layout, A3 seed packet/receipt.
  Verify RED→GREEN, V-E/Ruff/mypy/root; không tự gọi DeepSeek hoặc promote labels.
  Complete: API/CLI/packet7items/2families PENDING_HUMAN_REVIEW; chưa đủ calibration
  cuối. Prep13PASS/eval320PASS/root1947PASS/1warning/Ruff/mypy47PASS; mutation
  bỏ input hash caught/restore. T116B/C và judge live chưa làm.
  [Receipt/phiếu rà](../docs/operations/evaluation-foundations-20261012.md).
- **T116B [x] — source labels + tolerance freeze (AI được user giao theo ADR-0077):** người rà chốt ba axes,
  reference, evidence đúng và agree thresholds trước chấm; không từ verifier PASS.
  User đã duyệt pilot32/ít nhất8families/16Strictcorrect16Strictincorrect,
  strictFA0/16, strictFR≤2/16,0evalerrors. Không axis threshold ngầm hoặc permission
  judge live trong approval thiết kế ban đầu; user giao review và hoàn thiệnT116
  theoADR0077. B1 [x] selection/proposed variants/QC; B2 [x] AI-delegated
  labels/reference/source freeze, không HUMAN_REVIEWED. [Thiết kế được duyệt](../docs/evaluation/judge-calibration-pilot32-v1.md).
  B1 COMPLETE12/10 user duyệt: curated8families/2DIRECT2COMPARISON4SCENARIO
  theo metadata, không random/outcome-based. Plan frozen trước authoring; nguồn
  agent-PDF audit13trang và proposed labels tách human approval.32variants/16+16
  đề xuất; source spans/canonical metadata/balance/dedup typed QC. Human0/32,
  NOT_READY,0APIcalls. Eval335PASS/root1962PASS/1warning/Ruff/mypy48PASS;
  balance mutation3FAIL caught/restore. B2/C vẫn mở.
  [Phiếu rà/receipt B1](../docs/operations/judge-calibration-pilot32-preparation-20261012.md).
- **T116C [x] — live measurement sau B/user opt-in, quality gate FAIL:** DeepSeek official/temperature0, fixed
  rubric/blind/dedupe, false accept/reject/error/denominators report. Gate chưa đạt
  thì không final; không chuyển sang model khác hoặc selective rejudge.

- **Depends / scope:** T110 + reviewer (AIủyquyền cho lượt này, humanfinal riêng)
  + judge live opt-in; M,D4–10. T116 tổng vẫn[ ] vì qualitygate chưa đạt.
- **Acceptance:** DeepSeek official/temperature0, blind method labels, rubric cố
  định; tập calibration khác test cuối gồm đúng/sai ngưỡng, ngoại lệ, citation,
  thiếu dữ kiện và từ chối nhầm. Đo false accept/reject so người rà; user duyệt
  ngưỡng chấp nhận trước gọi calibration, không bịa ngưỡng học thuật phổ quát.
- **Verify:** V-E; saved-input dedupe và failure tests; human agreement report/gate,
  judge mismatch phải giải quyết trước final, không selective rejudge method thua.
- **Files:** calibration fixtures/protocol/report, `judge_provider.py` tests nếu cần.

### T117 [x] — Mốc so sánh API mới và fixed-evidence diagnostic

**COMPLETE_DIAGNOSTIC14/10:** B3c2/T124A/freeze355inputs →200rows/1035Qwen →
360stage judgments/110DeepSeek →fixed12/30Qwen/12DeepSeek →source review và C2.
Giữ errors/denominators/old snapshots; không qualityPASS. [Receipt/report](../docs/operations/t117-c2-diagnostic-20261014.md).

- **T117A [x] — audit saved data, COMPLETE13/10 (S/M):** đọc R1/T104 và snapshots
  liên quan, inventory nguồn/model/profile/exposure. Gắn mỗi error/abstention và
  PASS đáng ngờ với candidate→selected context→draft→verifier→answer→judge;
  UNKNOWN nếu thiếu artifact. Không gộp score khác model thành mốc EmpirioLabs.
  **Verify:** source/hash và stage lineage; summary counts khớp raw rows.
  **Files:** diagnostic report và review ledger; dùng API/scorer có sẵn, code mới
  chỉ khi cần logic tái dùng và phải có tests. Không API/gold300 edits.
  **Complete:** raw150pairs/15ERROR/23ABSTENTION,T104review70records25IDs,
  R1old8/22attempts,witness32/44attempts đối chiếu;13generationfieldsubtypes
  UNKNOWN,2repairERROR vàknownfalseaccept/reject tách rõ.3sourcehashes/99citation
  nodesexistencePASS; không coi thiếu snapshot là missing retrieval.0APIcalls.
  [Audit/ledger](../docs/operations/saved-workflow-audit-t117a-20261013.md).
- **T117B [x] — protocol/enforcement diagnostic v6 (v5 giữ lịch sử):** common
  profiles sau T113B, same50IDs/budgets/scorer/statistics đã duyệt; freeze roles,
  API cap tính theo code, retry/stop, blinded review và failure denominators.
  Đề xuất smoke10workflow, development50×4, fixed-evidence12; chốt metadata/IDs
  trước output. PRE đầu tiên và POST cuối không chọn best-of; judge provisional
  khi T116 chưa calibrated. Rà targeted errors/disagreements và random PASS
  riêng; số lượng/seed/reviewer được khóa. **Verify:** drift/history tests và
  V-DOC; **Files:** protocol/approval/run-config và freeze tests nếu cần.
  **Depends:** T110/T111/T117A/T113B, approved ADR0085/v6 và smoke B3b đã đạt.
  Approval v5/v6 đã có; code enforcement/final execution freeze đã hoàn tất ở
  B3c và đã dùng cho T117C/D. Không xin duyệt lại từng bước trong protocol hiện hành.
  - **B3a [x] v6 gate/freeze theo ADR0085:** pure diagnostic acceptance tách lỗi
    output được guard xử lý khỏi infra/lineage/parity/unknown lỗi; đủ10slots và
    >=1valid grounded PRE draft/method. Freeze same50/source/scorer + commonv3
    và runtime/baseline code/config trước network; giữ v5 raw/FAIL nguyên.
    Verify TDD gate/lineage/model/context/web/default-v5 + frozen hash drift/
    exclusive outputs; V-E/root/Ruff/mypy, không env/live trong unit/offline.
    COMPLETE13/10: 52focused/2279root PASS,Ruff PASS/mypy224files PASS;
    missing-method mutation6FAIL caught/restore. Freeze335inputs/same50exactbytes/
    native-common-v3 PASS; smokeNOT_RUN,0Qwen/0judge/noreservation.
    [Receipt](../docs/operations/v6-gate-freeze-20261013.md).
  - **B3b [x] v6 smoke mới:** reservation/cap320/32 và real web/API/SSE, guard
    runtime không đổi. Gate diagnostic PASS mới mở T117C/D; không reset/case retry.
    COMPLETE13/10:10settled/54calls/max12perworkflow/0judge, lineage/model/hash/
    websource PASS,551378tokens. One corrected output error preserved;
    strictTechnicalFAIL/v6PASS_DIAGNOSTIC_ONLY, qualityNOT_ESTABLISHED. T117C/D
    chưa chạy; T117B còn downstream gate enforcement trước comparison200.
    [Receipt](../docs/operations/v6-smoke-20261013.md).
  - **B3c [x] downstream receipt enforcement:** offline implementation/tests
    ràng buộc approved v6 freeze + exact PASS smoke/report/journals/sample/source
    vào development200 caps6400Qwen/720DeepSeek và fixed12 separate source freeze.
    Reject altered/mismatched/cross-profile/unknown receipts, duplicate reservation
    hoặc cap reset; PRE/POST/errors đủ mẫu số, judge provisional/độc lập. Không
    live trước runner enforce được dependency; mỗi slice≤5files, TDD/V-E/root/
    Ruff/mypy và artifact/input drift checks. Runtime/prompt/retrieval không đổi.
    - **B3c1 [x] receipt + generation policy offline:** pin/replay exact smoke;
      evaluation-only overlay tách335runtime inputs, reject new source/drift;
      per-original-protocol reservation/6400Qwen/32workflow/200rows giữ PRE/POST/
      ERROR/NOT_RUN,0judge. 26newtests/82focused/2305rootPASS/RuffPASS/mypy226PASS;
      mutation caught/restore, real receipt343inputs và dry execution346PASS.
      Production overlay/reservation chưa tạo,0new inference, chưa mở batch200.
      [Receipt](../docs/operations/v6-downstream-generation-20261014.md).
    - **B3c2 [x] judge + fixed12 dependencies:** enforce global720DeepSeek
      physical attempts/LEGACY/temp0/blind/dedupe/saved PRE-POST; fixed12 literal
      source review/freeze và budgets72Qwen/24DeepSeek riêng, không reference
      text vào generation. Sau offline tests/root/lint/types và final source
      freeze mới seal production execution overlay/mở T117C/D. B3c1 field
      B3c1 ban đầu chỉ có policy720; B3c2 đã có judge transport guard.
      **Checkpoint14/10 trước verification cuối:** guard judge720/24, fixed/source/selection và
      pipeline/report đã code; source packet12/25entries/20PDFpages reviewed AI.
      Focused33PASS, full root đang kiểm; chưa production freeze hoặc live.
      Dùng pytest basetemp mới vì temp cũ WinError5; receipt343inputs vẫn PASS.
      **Verification cuối:** focused38/root2329PASS/1existingwarning,
      RuffPASS/mypy214filesPASS; mutation caught/restore. Final dry overlay355
      inputsPASS. [Receipt](../docs/operations/v6-downstream-ready-20261014.md).
      **Acceptance cụ thể:** journal START trước mọi transport; cùng frozen
      input chỉ một lineage, ≤2judge attempts/input và720 toàn development;
      fixed12 có reservation/budget riêng72Qwen/24DeepSeek, một initial generation
      +verifier mỗi câu, không repair/regenerate. Ghi interrupted/error/deadline,
      không tạo output mới để reset. Bind judge vào saved PRE/POST/source/receipt
      và đúng model/LEGACY/temp0; method names bị loại khỏi judge payload.
      **Source/review:** giữ12IDs đã chọn; literal source+canonical citation,
      đủ support/ngoại lệ, ≤36000bytes; source order/hash/reviewer provenance
      khóa trước model output. Chọn random24method/case audit trước output theo
      seed đã duyệt; targeted review phát sinh theo rule protocol. Rà nguồn
      theo quyền USER_DELEGATED_AI, không mở lại authoring/approval gold300.
      **Wiring:** entrypoint kiểm đủ receipt/dependencies bằng code trước network;
      hoàn thiện T124A và các module execution/report cần dùng rồi mới mở rộng
      allowlist evaluation một cách tường minh và seal overlay cuối. Giữ335
      authored runtime inputs cũ; không sửa các module frozen để lách smoke.
      **Verify:** test vượt cap, double reservation, interrupted receipts,
      wrong source/stage/model/profile, dedupe, thiếu căn cứ, reference leakage,
      gold/scorer/runtime hash invariants và fake full batch đủ denominators;
      V-E/V-L/root trước freeze/live. Internal PASS → tự chuyển gate kế tiếp.
      **Files:** module judge/fixed/review/report và tests trong eval_harness;
      v6_development/contract/README cập nhật trước final freeze, artifacts tmp/t117.
  - B1 [x] v5drafted/technicalfreezerPASS13/10, same50IDs/45grounded/5behavior,
    code fingerprintsT113B, boundedbudgets/metadata-onlyfixed12/reviewselection.
    [Protocol](../docs/evaluation/empiriolabs-development-protocol-v5.md),
    lock `tmp/t117/protocol-v5-proposed-r2`; r1giữNOT_RUN/superseded.
    MachinePENDING_REVIEW lịch sử giữ nguyên; approval13/10 tại ADR0081 không
    sửa lock/protocol/v4/R1. Live phải qua runtime freeze mới.
  - B2 [ ] **Lịch sử v5, superseded ở đường chạy hiện hành bởi B3:**
    run-policyenforcement + attempts/time/stage/sourcebindings tests.
    - B2a [ ] Smoke10: exclusive per-freeze reservation, cap320/32workflow,
      deadline8h/streak3, exact-role journals, real browser/API/SSE thay CLI slot.
      Verify root/Ruff/mypy/web lint/typecheck, raw error/NOT_RUN đủ10rows.
      Code/tests vàmeasurement đãcomplete: original4+approvedremaining6,57calls,
      realbrowserPASS/corehashes nguyên,4roleerrors/behaviorFAIL. Khôngready,
      khôngwholecaseretry/resetcap hoặc mởB2b. Root2165PASS/Ruff/mypy218PASS.
      [Receipt](../docs/operations/v5-smoke-continuation-20261013.md).
    - B2c [x] Offline exact-output/schema replay + design tách metadata-only
      servercoverage khỏi R1; đồng thời replay initial/groundedclarification và
      preservation thiếu dữ kiện cá nhân. Không chỉ thêm prompt/thinking/attempts.
      Verify independent cases/bothbranches/nativeparity/nohardcodedIDs; implementation
      đổi contract cần spec/ADR/freeze trước live control mới, giữ mọigate cũ.
      **Complete implementation/offline 13/10 theo ADR0083:** coverage runtime,
      source-bound release/child ownership, conditional initial/repair/verifier,
      native parity và bounded controls runner. Root2210PASS/RuffPASS/mypy219PASS,
      mutation caught/hash restored. Approved live4:21calls/193574tokens/nojudge,
      technical4/4PASS; source review còn semantic FAIL và partial clarification.
      T109/T116 quality và T115D mở; no gold edits/R1promotion/v5rerun/batch200.
      [Receipt](../docs/operations/shared-answer-contract-v3-20261013.md).
    - B2b (SUPERSEDED_BY_V6, không mở lại v5): Sau smoke gate development200/fixed12/judge/adjudication freeze
      và conditional runner; không coi smoke implementation thay toàn batch.
    [Approval](../docs/decisions/0081-approved-v5-diagnostic-workflow.md),
    [six-slot disposition](../docs/decisions/0082-v5-smoke-exact-slot-continuation.md).
- **T117C [x] — paired development run:** sau B3c final preflight/freeze;
  **COMPLETE_DIAGNOSTIC14/10:**200/200settled,1035Qwen/110DeepSeek,
  đủ360stage scores (197SCORED/163NO_ANSWER), không missing/drop/reset;
  primary/CI/usage/latency và source audit đã lưu, không qualityPASS.
  Raw `tmp/t117/v6-development-20261014`.
  C2 audit cần phân biệt raw/presented/final context và parse/schema/domain lỗi
  theo [observations](../docs/operations/t117-c2-live-observations-20261014.md),
  không gán mọi final-context0 là retrieval miss hoặc INVALID_JSON là syntax lỗi.
  dùng exact PASS smoke v6 của B3b/T115D đã có. Quyền chạy theo mốc14/10,
  đủ gate thì tự thực hiện, không cần user nhắc tiếp. Acceptance:
  đủ200rows,45grounded+5behavior mỗi method, errors ở mẫu số. Đo retrieval,
  generation PRE/POST, calls/token/time; saved answers chấm riêng theo judge
  profile đã freeze, chưa calibration thì score provisional/adjudication.
  **Verify:** V-E + paired completeness/hash/source audit; report không tuyên bố
  superiority cuối. **Files:** run manifests/report; runner/tests chỉ sửa gap.
- **T117D [x] — fixed-evidence + verdict adjudication:** cùng mốc thực hiện;
  **COMPLETE_DIAGNOSTIC14/10:**12/12drafts,30Qwen/12judge calls,
  9verifierPASS/2FAIL/1HTTP503; review12source-bound drafts, đủ360grounded
  stages/48random/20behavior development. Review AI không human-certified.
  source/review freeze chuẩn bị ở B3c2 trước outputs, batch riêng theo v6.
  Context nguồn được rà và
  khóa trước generation trên12ca chọn theo protocol; xem đủ source mà còn sai
  ở generator hay gate. Rà output method-blind, provenance AI/human rõ; giữ
  UNKNOWN/unreviewed, không lấy output verifier làm nhãn. **Verify:** exact
  prompt/context/stage hashes và review completeness; report C2.
- **Depends / scope:** A/B offline độc lập T109/T116 quality PASS; C/D theo
  protocol v6 đã duyệt, mở khi B3c machine gates đạt. T124A phục vụ tổng hợp
  paired; T124B/final quality ngoài mốc này. V4/v5 giữ nguyên hồ sơ lịch sử.
  Mỗi slice có thể nhỏ; agent thực hiện liên tiếp đến acceptance T117/C2.
- **Acceptance:** các methods chạy cùng frozen dev subset qua provider mới;
  ghi retrieval/candidate/selected context, draft trước gate và kết quả sau gate.
  Fixed-evidence diagnostic dùng context được rà nguồn, không đưa đáp án vào prompt.
- **Acceptance:** từng failure có taxonomy; phân biệt missing evidence với áp
  dụng sai/gate sai. Oracle chỉ chẩn đoán offline, không dùng trong runtime score.
- **Verify:** V-E; paired completeness/hash audit, manual source audit và báo cáo C2.
- **Files:** eval saved-context runner/tests nếu thiếu, run config và operation report.
- **Bàn giao mốc:** report bốn methods trên200planned rows +fixed12, retrieval
  Recall@5/MRR@5/context recall, C/R/K/Strict PRE/POST, behavior/errors/calls/token/
  time và paired family CI theo T124A khi eligible scores đầy đủ. Judge failure
  thiếu điểm → INCOMPLETE/descriptive, không drop pairs để tính CI. Lưu random/
  targeted source labels, failure taxonomy và receipt/hash/counter đủ tái lập.
  T117C/D không đánh hoàn tất nếu thiếu acceptance; fatal stop ghi disposition,
  tiếp tục phần offline còn hợp lệ và báo blocker thật. Model trả lời sai là
  outcome phải phân tích, không tự thêm vòng chạy đến khi điểm tốt.

### Checkpoint C2 [x] — Chọn tầng cần cải tiến, hết D12

**Diagnostic/report COMPLETE14/10:** Adaptive Strict19/45,Hybrid22/45;
chưa superiority. Presented Adaptive context recall1,00 nhưng18/45final0;
70development errors ở clarification_grounding,63quote-check failures whitespace-visible
và2node-binding failures tách riêng theo auditv2;
fixed12 xác nhận cả generation error/false rejection/provider503. Ưu tiên đề
xuất T113C rồi review clarification/verifier/generation dùng chung; không mở
thử nghiệm mới hay thay graph/router từ kết quả này. User discussion còn là
decision cho mốc tiếp theo, không là task-con blocker của T117 đã đóng.
[Báo cáo](../docs/operations/t117-c2-diagnostic-20261014.md).

- **C2A [x] — Replay offline T118A:** giữ nguyên 16 rows và hồ sơ live; replay
  12 generation verdicts bằng responses đã lưu, kiểm exact messages/schema và
  hash trước/sau. Đối chiếu nhãn core conclusion/applicability từ rà AI có provenance,
  không gọi mạng, không sửa gold hoặc coi nhãn này là Strict/human legal accuracy.
  Acceptance: toàn bộ verdict replay khớp hoặc báo drift; false accept/reject tách
  khỏi output errors/clarification; chỉ đề xuất bước tiếp, không đổi runtime gates.
  Verify: fake-provider tests + replay saved artifacts + Ruff/mypy eval package.
  **COMPLETE13/10:** exact12/12 verifier replays, 16rows giữ đủ; targeted AI core
  review có3false accepts/3false rejects, không phải Strict/human accuracy.
  19focused/519eval/2239root PASS, Ruff PASS/mypy61files PASS; schema mutation
  bị bắt/restore hash. Runtime/gold/frozen live code và artifacts không đổi.
  [Receipt](../docs/operations/c2-saved-verdict-audit-20261013.md).
- **Disposition lịch sử user duyệt ADR0085:** v6 dùng shared contract v3, giữ runtime
  gates nhưng cho handled output/semantic errors là diagnostic outcomes. T117B
  Khi chốt disposition, B3a/B3b đãcomplete và B3c còn enforcement; đến14/10 B3c và
  T117C/D đãcomplete. Không diễn giải đoạn lịch sử này thành blocker hiện hành.
  Mốc14/10 gồm report C2, không sửa v5 FAIL thành PASS.
  [Proposal](../docs/specs/c2-diagnostic-next-step-v1.md).

- Chọn bằng T117A/C/D: phân biệt lỗi code/format, semantics, retrieval và judge;
  raw controls không đủ quy lỗi cho graph. Ghi tầng nào đã có bằng chứng và UNKNOWN.
- Review T117 với user: evidence đúng mà generation sai → ưu tiên T118/guard;
  candidate miss/selection miss → đánh giá T119. Không đổi model lớn để che lỗi.
- Provider lỗi còn chi phối thì chưa kết luận thuật toán retrieval tốt/xấu.
- **Kết thúc mốc xuyên suốt:** giao báo cáo có bằng chứng phân loại nguyên nhân,
  mức chắc chắn/UNKNOWN và một hướng cải tiến được đề xuất. Đây mới là điểm bàn
  luận quyết định thí nghiệm T118/T119/T120 tiếp theo, không hỏi giữa task con.

### T118 [ ] — Evidence packaging bảo toàn nội dung

**14/10 A4: DEFERRED_BY_A4.** Giữ hồ sơ A/OFF bên dưới; không mở experiment
packaging mới. T113E sau đó đã CLOSED_FAILED/OFF, T113F hoãn; chỉ xem lại khi
T121B1 chọn được một hypothesis khác có bằng chứng, không tự thử presentation tiếp.

- T118A [x] Sources-first bounded experiment theo ADR0084: một helper top-level key
  order, parse-equivalent literal payload; default OFF/no system/schema changes.
  Slices helper/TDD → shared opt-in wiring/parity → freeze6grounded+2clarification
  controls/twoorders. Live cap80/nojudge cần disposition riêng; không khẳng định
  presentation gây lỗi hoặc đánh dấu tổng task xong chỉ từ unit PASS.
  Verify same-content/order/default/repair/holistic/hash và V-W/V-E/V-L/mutation.
  **Complete measurement / FAIL_TO_PROMOTE 13/10:** root2220PASS/RuffPASS/mypy221PASS,
  mutation/native parity/mock fatal NOT_RUN kiểm; live16rows/38calls/424461tokens,
  14COMPLETE/2ERROR/4output-attempt errors/nojudge. Two generation repairs, one
  positive-control regression, verifier false rejects; quality gateFAIL, OFF.
  Freeze/raw/history giữ nguyên, không retry/sweep/batch200. T118 tổng cònOPEN.
  [Source review/disposition](../docs/operations/t118-sources-first-20261013.md).

- **Disposition:** CONDITIONAL_BY_C2. Chỉ triển khai nếu đo cho thấy evidence đã
  đủ nhưng model dùng nguồn sai do presentation; shared fixes áp dụng cả baseline.
  Đo same-context trước/sau, không trộn với thay router/retrieval trong một delta.
- **Depends / scope:** T117 và C2 review; M, D13–16.
- **Acceptance:** loại lặp serialization, gắn nguồn/ý hỏi rõ; không tóm tắt làm
  mất ngoại lệ, không cắt im lặng hoặc gộp units để tăng @5. Một contract dùng
  chung generator/verifier/baseline; source excerpts vẫn literal và truy nguyên được.
- **Verify:** V-W + V-E + V-L; same-context/hash/quote tests và paired saved-context
  generation; đo token, answers trước/sau gate, không chỉ độ ngắn prompt.
- **Files:** grounded/verification serialization và tests; thêm contract module chỉ nếu cần.

### T119 [ ] — Thí nghiệm Hierarchy mở rộng từ điểm xuất phát có nguồn

**14/10 A4: DEFERRED_BY_A4.** Không mở rộng/rebuild retriever; source audits thấy
shared downstream/answerability chi phối. Chỉ xem lại candidate miss được xác minh.

- **Disposition:** CONDITIONAL_BY_C2. Chỉ mở khi candidate/selection miss được
  xác minh; giữ graph/index đang chạy. Không mặc định rebuild hoặc thêm rerank.
- **Depends / scope:** T117, C2 review, contract subtask đã duyệt; M mỗi slice, D13–19.
- **Acceptance:** audit BookRAG hiện có; chốt khác biệt với T98–T103, node/hop/call/
  budget/stop policy trước coding. Thử một biến thể dùng lexical/dense anchors và
  quan hệ Tree–Graph có provenance, không blind union hoặc whole-corpus prompt.
- **Acceptance:** giữ original retriever opt-in comparison; structural match không
  là semantic proof, không bật gate T103. Gold/IDs benchmark không vào selector;
  candidate/context failures trace đầy đủ, không trộn kết quả best-of từng câu.
- **Verify:** V-R + V-E + V-L; lineage/scope/limit/injection tests, saved replay rồi
  fresh paired confirmation; C3 theo plan. Gate fail → không promote.
- **Files:** BookRAG operators/retriever/config và tests, tách contract/implementation/
  evaluation thành slice ≤5file; ADR thí nghiệm trước khi đổi hành vi.

### T120 [ ] — Router theo nhu cầu nối căn cứ

**14/10 A4: DEFERRED_BY_A4.** Giữ router hiện hành; chỉ trở lại khi có lợi ích bổ
sung đáng tin cậy của T trên pipeline đã ổn định. Không suy T vô dụng từ reused50.

- **Depends / scope:** T117/C2 và fingerprint hai nhánh được chọn; T119 chỉ là
  dependency khi nhánh đã thay đổi. Có thể đo router trên hai nhánh hiện hữu.
  CONDITIONAL_BY_C2; M, D18–20. Không bắt làm T119 trước nếu lỗi nằm ở routing.
- **Acceptance:** prompt tiếng Việt phân biệt lookup/comparison độc lập với phụ
  thuộc điều kiện/ngoại lệ; số văn bản/độ dài/phép tính không tự quyết định route.
  Unknown/confidence fallback có giới hạn và trace; giữ đúng hai nhánh.
- **Acceptance:** đánh giá router qua kết quả thực từng branch trên dev, không
  case lookup/answer labels runtime. Không dùng oracle35/45 làm điểm router thật.
- **Verify:** V-W + V-E + V-L; unseen paraphrase/topic fixtures và router-only vs
  forced-branch diagnostic; giữ scope extraction riêng khỏi routing.
- **Files:** routing, workflow dispatch nếu cần, tests router, diagnostic report.

### Checkpoint C3 [ ] — Giữ hoặc bỏ thí nghiệm, hết D20

- Áp dụng gate trong plan trên paired dev/fresh confirmation; user review và ghi
  cả kết quả âm. Không đạt → giữ bản shared fixes và dừng hướng mới, không hạ gate.

### T121 [ ] — Ablation và khóa cấu hình trước test cuối

- **T121A [x] — COMPLETE_DIAGNOSTIC14/10, ADR0086/0087:** đo contribution N nativeHybrid,
  H forced internalHybrid,T forcedHierarchy,A actualRouter; shared answer profile,
  không dùng B3Graph thayHierarchy. Chi tiết acceptance/files/verification tại
  [task plan](adaptive-consolidation-ablation-plan.md#t121a--phân-rã-đóng-góp-planned-phụ-thuộc-d4).
  A1–A4xong;113focused/2582rootPASS,Ruff/mypy240PASS; freeze374inputs/source552files,
  200rows/360stages/source24random/targeted/pairedreport đã audit. Không quality promotion.
  - [x] **A1:** protocol/inventory và source sample/exposure/order/metrics/caps/
    stops/statistics/review; không tạo gold mới ngầm, không đợi T116quality PASS
    để chuẩn bị diagnostic. Development50/selectedtext36KB/DEEP16384 đã ghi rõ;
    user duyệt smoke8≤256Qwen/development200≤6400/judge≤720,32calls/workflow,8h.
    Bootstrap/statistics recipe giữ; freeze mới đã khóa sau A2 verification.
  - [x] **A2:** forced full-workflow/common parity/harness/freeze tests; giữ shared
    clarification/generation/verifier, pin visible input thực, không retrieval-only bypass.
  - [x] **A3:** new smoke/batch paired sau D4/A2 và protocol/quyền đã chốt; giữ
    errors/NOT_RUN/counters, independent judge saved answers, no case retry/reset.
  - [x] **A4:** reproduce paired report primaryRecall@5/StrictPOST, supplementary
    pre-gate/context/PRE/cost/behavior, complementarity/router/shared losses;
    post-hoc oracle chỉdiagnostic, judgeprovisional, quyếtđịnh tiếp/pivot/stop.
  **Verify:** V-E/V-L + offline parity/reservation/hash/completeness/paired audit;
  mỗi implementation slice≤5files. A COMPLETE_DIAGNOSTIC;B/tổng121quality vẫnOPEN.
- **T121B [ ] — vòng cải tiến cuối có giới hạn rồi khóa cấu hình:** B0audit[x],
  B1chọn một hypothesis tổng quát[ ], B2prototype sauapproval[ ], B3pairedmeasure/
  disposition[ ] theo mục hiện hành đầu todo và [hồ sơ](../docs/operations/adaptive-objective-alignment-20261014.md).
  B0không đóng tổng B; T113F hoãn, T113Efailed không mở lại. Sau C3 khóa đúng
  một cấu hình; thí nghiệm bị bỏ ghi SKIPPED có lý do. Judge chưa đạt thì final
  answer-quality gate vẫn mở; không biến freeze kỹ thuật thành approval T122–124.
- **Depends / scope:** A phụ thuộc T113D và protocol mới; T118–T120 và T116quality
  không bắt buộc để chuẩn bị/đo diagnostic có disposition trước. B/final-quality
  giữ C3/T116 hoặc disposition riêng; M theo run. Thứ tự D21–24 cũ được ADR0086
  supersede riêng để đưa contribution measurement lên trước feature expansion.
- **Acceptance:** ablation original/improved Adaptive, forced Hybrid/Hierarchy,
  bỏ packaging/mở rộng/router lần lượt khi có thay đổi; same model/provider và
  budgets. Tối đa một cấu hình mới được chọn bằng dev, không nhìn final labels.
- **Acceptance:** freeze code/config/prompt/scorer/dataset/judge hashes, seeds và
  retry policy; không thêm kỹ thuật sau D24. C3fail dùng stable config, vẫn ghi âm.
  Dependencies T118–T120 có thể là SKIPPED_BY_GATE có biên bản; không giả PASS hoặc
  bắt triển khai thêm để mở khóa final evaluation trên cấu hình ổn định.
- **Verify:** V-E + V-L; all-run completeness/hash/ablation comparability review C4.
- **Files:** eval configs/manifests, operation report; không sửa câu gold để qua gate.

### T122 [ ] — Final retrieval B1/B2/B3/Adaptive

- Phải ghi rõ phạm vi: toàn bộ eligible268grounded của user-approved300 là
  DEVELOPMENT_REUSED, hoặc tập độc lập được duyệt riêng. Protocol mới chốt trước
  run; không tái author300, không gọi split từ300 là held-out mới. Chuẩn bị scorer/
  manifest offline không cần judge, nhưng final run vẫn theo gate protocol đã chốt.
- **Depends / scope:** T121 + user live opt-in; S theo run, D25–27.
- **Acceptance:** cùng eligible grounded IDs qua actual router; Recall@5/MRR@5/
  final-context recall, scope/route và errors đủ mẫu số. Artifact immutable;
  thứ tự seeded/interleaved theo protocol, không dùng forced-route thay Adaptive.
- **Verify:** V-E; exact scorer replay, visible-fragment/source/hash audit và report.
- **Files:** frozen run config, manifest và `docs/operations/` report.

### T123 [ ] — Final answers cùng điều kiện

- **Depends / scope:** T121; T122 contexts dùng lại chỉ khi hash/contract đúng;
  S theo run, D27–29, live opt-in riêng.
- **Acceptance:** lưu pre/post-verifier, citation/context/route/tokens/latency và
  failure cho mọi ID; không generation lại riêng câu thua. Nếu dùng saved contexts
  phải ghi staged evaluation, không trình bày như fresh end-to-end lần mới.
- **Verify:** V-E + V-A; denominator/missing-row/hash audit; failure giữ nguyên.
- **Files:** answer run config/manifests và raw result pointers, không data nguồn.

### T113C [x] — canonical quote whitespace và lý do từ chối role output

**COMPLETE_OFFLINE14/10, user duyệt bước kế tiếp sau C2.** A/B/C đã nghiệm thu:
canonical span witness + strict requirement/release ownership; safe syntax/schema/
source/domain diagnostics (public unions giữ nguyên);99focused/2376rootPASS,
Ruff packagesPASS/mypy215PASS. Mutation document bị bắt/restore. Replay đủ158:
22old-rejected responses qua callback mới;3old-accepted bị chặn canonical ownership;
66source/59domain rejections giữ, không suy workflow recovery/legal PASS.
Rehash355archived inputs/11original artifactsPASS, old freeze/raw scores nguyên.
Không inference live/rerun T117. Runtime mới cần profile/freeze mới trước live.
[Receipt và giới hạn](../docs/operations/t113c-source-witness-20261014.md).

- Phát hiện live14/10:5saved outputs của case215 chỉ khác whitespace/newline
  giữa quote và evidence; JSON parse hợp lệ nhưng bị gắn INVALID_JSON ở trace.
  [Evidence](../docs/operations/t117-c2-live-observations-20261014.md).
- C2 completed/auditv2:63quote-check-failing attempts/43pairs,42ERROR/1CLARIFICATION;
  2attempts text nhìn thấy nhưng sai node phải giữ từ chối, không gộp vào whitespace.
  158/158groundingresponses parseJSON được,20root-schema failures. Không suy
  sửa whitespace sẽ cứu42workflow; callback/semantic checks vẫn phải giữ.
- Làm sau khi hoàn tất/đóng snapshot T117 hiện tại. Chuẩn hóa whitespace để tìm
  witness rồi giữ/materialize span từ canonical text; không chấp nhận đổi số,
  phủ định, source node/doc/page hoặc dùng source quote thay caller fact.
- Acceptance: tests newline/space/wrapped-PDF positives, changed numeral/negation/
  sibling/absent-source negatives; tách JSON syntax/schema/source/domain reason
  cho diagnostics. Không tự coi sửa format là sửa semantic missing-slot error.
- Verify: focused/root/lint/types và rehash archived old snapshot; profile/freeze
  mới khi kiểm live, không rerun/reset batch hiện tại hoặc sửa raw scores.

### T113D [x] — Củng cố tính thống nhất trước contribution measurement

**COMPLETE_VERIFIED_OFFLINE14/10, USER_APPROVED ADR0086**;
[receipt](../docs/operations/t113d-consolidation-20261014.md). D2/D3/D4 đã kiểm;
không mở lại T113C đãcomplete.
Review đã tái hiện source/page guard bất nhất và generation ID5.000digits ném
ValueError; phải có REDtests trước fix. Chi tiết đầy đủ acceptance/dependencies/
files ở [task plan](adaptive-consolidation-ablation-plan.md#t113d--consolidation-ready-chưa-implementation).

- [x] **D1 — Contract/consumers (COMPLETE_CONTRACT14/10):** ma trận source/node/doc/page/visible-fragment/
  typed errors cho clarification/generation/verifier/calculation/repair/API;
  chốt các khác biệt có chủ ý, không blanket nới guard để PASS.
  [Contract](../docs/specs/t113d1-shared-source-boundary-v1.md);11source cases,
  4literal controls,4ID consumers, public workflow và REST/SSE tái hiện offline;
  224source/protected-input hashes nguyên. Receipt:
  `tmp/consolidation/t113d1-20261014/verification.json`. Chưa sửa runtime/đo quality.
- [x] **D2 — Source consistency (VERIFIED):** shared validator/two-branch/common integration;
  RED62cases:18fail/44pass; boundary/ID/public API checkpoint76pass. Fixtures cũ
  source_witness/grounded/verification được làm đầy canonical metadata và visible
  excerpt, giữ mục tiêu/assertions; không giữ expectation chấp nhận hidden sources.
  Review follow-up: primary body cũng phải trace về canonical own/selected members,
  không chỉ ID/page; fabricated/mixed-body/heading negatives và whitespace assembly
  positives đã RED→GREEN;78source cases PASS.
  wrong sibling/doc/page-end và heading/clipped/fragment controls; giữ provenance
  không đồng nghĩa legal entailment. TDD/mutation;≤5files mỗi slice.
- [x] **D3 — Bounded IDs/errors (VERIFIED):** inventory/tái dùng safe reference handling;
  IN_PROGRESS: RED9fail/1pass; cùng bounded index đã thay5sites; REST/SSE hai
  nhánh trả controlled provider output error, không INTERNAL_ERROR; full gates đã đạt.
  Giữ no-retry ownership failure hiện hành; schema/index correction vẫn tối đa2,
  safe SOURCE_BINDING reason được giữ qua provider adapter (không raw ID).
  invalid/oversized/unknown IDs không uncaught ValueError/IndexError, không leak;
  workflow/API/SSE synthetic regressions, public unions/attempt limits giữ.
- [x] **D4 — Technical acceptance (VERIFIED):** defaults/flags/docs đúng currentADR, legacy
  offline có chủ ý, root/Ruff/mypy/schema/parity/source/hashPASS; inventory Git
  và snapshot gồm runtime untracked, không tự stage/commit/push hoặc xóa code.

**Depends:** T113C + audit; **Verify:** focused→integration→root và commands tại
task plan, archived355inputs/raw/labels nguyên. D4PASS mở T121A preparation/freeze,
không là legal release hoặc tự cấp new live budget. Target1–2ngày, review blocker
sau2ngày nếu chưa đạt; không nối vô hạn bugfix/features. Tổng T113D completeOFFLINE;
T121A1–A4 COMPLETE_DIAGNOSTIC, không đóng T109/T116quality hoặc final comparison.

### T113E [ ] — CLOSED_FAILED_EXPERIMENT; triển khai/hồ sơ xong, quality chưa đạt

- **Disposition14/10:** user đã duyệt hướng tiếp tục; [contract v1](../docs/specs/t113e-question-bound-answerability-v1.md)
  và ADR0088đã được duyệt cùng live envelope ở user “tôi duyệt nhé”. Không phải
  task nhỏ mở vô hạn; không đổi kiến trúc/model/
  source/scorer hoặc nới guard để PASS.
- **Bằng chứng:**52/53ERRORởclarification_grounding; nhiều ca đủ nguồn nhưng hỏi
  thừa/vi phạm quote-node/callerfact/release; verifier bỏ lỗi thật và đòi dẫn chi
  tiết ngoài ý hỏi. Source-reviewed24pairs và targetedcases ở reportT121A.
- **Mục tiêu đề xuất:** cùng question obligations/answerability/scope xuyên các
  bước, phân biệt quy tắc chung/quyết định cá nhân/decisive negative; shared cho
  baseline. Cần narrow contract trước sửa prompts/code, không overfit ví dụ.
- **Depends:** T121A4[x], user duyệt contract/controls/gates/bounds trước code/live;
  không reuse T121Areservation/counter/cap. **Verify dự kiến:** syntheticRED/parity/
  fixed-context controls mới/source outcome audit/paired errors,cost,time; legacy
  controls giữ nguyên, experimentalOFF,fail→stop. Chưa có kết quả hoặc cam kết tăng điểm.
- **Files:** trước hết spec/ADR/testplan nếu được duyệt, không tạo code placeholder.
  T118/T119/T120DEFERRED;T109/T116quality vẫnOPEN.
- [x] **E0 specify:** rà actual consumers và T121A receipts; xác định own-node
  catalog disparity, phân biệt R1failedledger với coordinated input/prompt profile;
  lưu objective/interfaces/boundaries/testcommands/controls/risks/gates ở contract.
- [x] **E0 approval:** user duyệt contractv1 và envelope live mới; planE1–E5đã lưu,
  tự nối checkpoint đủ quyền.
- [x] **E1–E3:** shared visible/intrinsic catalog và question/caller/normalized frame;
  clarification/generator/semantic/holistic/repair cùng policy, common baseline
  kế thừa, xung đột research fail trước provider. Focused62PASS; mặc định OFF.
- [x] **E4 implementation:**12controls6cặp/2formats; deterministicfreeze rebuild,
  globalexclusive reservation,32slot/1536batch/8h, nojudge/live retrieval. Harness
  harness45PASS/protocol15PASS/reporting9PASS; toàn bộ focused131PASS.
- [x] **E5 execution/disposition:** root cuối2713PASS/1warning,
  RuffPASS/mypy245PASS,10protectedhashPASS; archive848files/importPASS, freeze317
  inputs. Live dừng27/48 vì source-review criticalfalsePASS;21NOT_RUN,136Qwen,
  0judge. Seal/journal/freeze/audit48inventoryPASS. Nhãn08/33 adjudicate nhất quán
  có receipt riêng, rawlabels/reportv1 giữ nguyên. Finaldisposition/report đã ghi.
- [ ] **Quality acceptance:** FAIL, không tick hoàn thiện chất lượng. E vẫn có
  criticalfalsePASS;13matchedframes7vs8 chỉ mô tả, full48khôngcomplete. Không dùng
  NOT_RUN làm modelERROR hoặc raw incompletegain. DefaultOFF, không promote.
- **Envelope đã dùng, không chạy lại:**12controls/6contrastpairs×2formats×2profiles=
  48slots≤1536Qwenphysicalcalls/32slot/8h/0judge; freeze mới,0criticalfalsePASS,
  noEerrors/noregression vàsource-auditedpairedgain≥2/24frames. Một lượt,fail→OFF/
  stop, không full200/sweep/capcarry. Đây là development tolerance chưa xác lập
  học thuật, không hứa superiority. Labels mới source-auditedAI, khôngHUMAN_REVIEWED.

### T124 [ ] — Judge độc lập và phân tích paired cuối

- **T124A [x] — thống kê offline (M, làm trong mốc T117 trước final harness freeze):** code paired
  family bootstrap10000/seed20261010,CI95% và99,1667% cho6contrasts như approvalv4;
  input contracts phân biệt workflow failure và missing judge. Test fixtures
  delta0/known difference, grouped resampling, missing pairs, zero denominator,
  repeatability; không chọn bootstrap seed/CI theo kết quả. V-E/V-L; scorer/report
  module và tests≤5file. Implementation hiện có ở paired_statistics/v6_report.
  **Depends cho A:** protocol v6/statistics v4 đã duyệt + fixtures offline;
  không chờ T116 calibration hoặc T122/T123. Pin implementation/input contract
  trước outputs mới; tái dùng cho T117 report, giữ B/final-quality chưa hoàn tất.
  Complete14/10: paired_statistics/report,8bootstrap tests và root2329PASS;
  fixed seed/CI, whole-family resampling, missing pairs/zero denominator checks.
- **T124B [ ]:** chấm/aggregate saved outputs và reviewer audit theo protocol đã
  khóa; cần T116 calibration hoặc disposition được duyệt riêng cho báo cáo chỉ
  diagnostic. Không dùng provisional judge scores để đóng final-quality task.
- **Depends / scope:** T116, T122–T123; M theo run/report, D29–30.
- **Acceptance:** chấm saved outputs bằng cấu hình judge đã khóa, đủ three scores/
  Strict và stage, exact-input dedupe. Judge failures INCOMPLETE; báo paired delta/
  CI/multiple comparisons, nhóm câu, errors/cost; không selective rejudge.
- **Acceptance:** human random audit và targeted disagreements báo riêng; claim
  thắng cả retrieval/judge chỉ khi số liệu hỗ trợ. Không lấy judge làm legal gold.
- **Verify:** V-E; replay aggregation, blinded human/source sample, freeze report C5.
- **Files:** comparison/report config, result report, audit records và manifests.

### T125 [ ] — Viết chương thực nghiệm và giới hạn

- **T125B [ ]:** viết phương pháp/conditions, sơ đồ hai nhánh, metric và trạng thái
  thí nghiệm từ evidence ledger; làm ngay, không cần T109/T116 PASS. Chốt source
  luận đang dùng trước sửa. C [ ] bảng kết quả/paired analysis/limits sau T124.
- **T125A [x] — outline/evidence ledger12/10:** phương pháp/conditions/metrics/
  stages/exposure/known limits có nguồn repo; không sửa luận hoặc viết final
  scores chưa đo. [Ledger](../docs/evaluation/experiment-evidence-ledger-v1.md).

- **Depends / scope:** bắt đầu với T110; kết quả cần T124; M mỗi chương, D1–40.
- **Acceptance:** phương pháp trước D20, bản kết quả trước/hết08/11 theo lịch giả
  định; phương pháp khác baseline/ablation rõ, kết quả âm và contamination/provider
  revision limits không bị giấu. Không trình bày QLoRA/ACD như đã thực hiện.
- **Verify:** cross-check bảng với frozen report; compile và xem rendered PDF nếu
  sửa luận; source citations/hash và nội dung trước/sau chỉnh không sai nghĩa.
- **Files:** source luận hiện hành được xác minh trước sửa, bảng/hình dẫn xuất và report links.

### T126 [ ] — Tái lập và demo bàn giao

- **T126A [ ]:** inventory commands/config/artifact và rehearsal offline/replay
  có nhãn; làm độc lập live quality. B [ ] demo live/API/web/citation/error sau
  T109H technical receipt; giới hạn đã biết trình bày rõ, không chứng nhận quality
  từ demo chạy. Final handoff vẫn theo các acceptance bên dưới.
- **Depends / scope:** T109, T121, T124–T125; M mỗi slice, D31–40.
- **Acceptance:** hướng dẫn môi trường mới, explicit live opt-in, secret scan,
  smoke API/web/citations/error states; demo dự phòng từ kết quả lưu phải gắn nhãn
  replay, không giả live. Không cần fine-tune/ACD hay bật Modal để đạt bàn giao.
- **Verify:** V-P + V-W + V-R + V-E + V-A + V-L + V-UI; clean-env/reproduction
  rehearsal, human review C6. Chỉ báo suite/live đã thực sự chạy.
- **Files:** reproduction/demo guide và verification receipt; lỗi mới tách regression task.

### Phạm vi hoãn và công việc cũ

T39–T44/T53/M1 và phần Base–SFT của T51 **CANCELLED_BY_USER_20261016 / ADR0097**.
Fixed-evidence RAG diagnostic không phục vụ training. Yêu cầu T53 của T55 và bộ A/B/C
cũ ở E1 không là gate bàn giao đợt này; thay bằng T122–T126 theo ADR-0063.
Các task training đã được xóa khỏi backlog. T50/T52/T54/T58/T59/T59A/T60 chỉ được đóng sau mapping acceptance
với task mới, không suy từ development harness rằng final protocol đã hoàn tất.
ACD không được lên lịch. **T117/C2 COMPLETE_DIAGNOSTIC14/10**; B3c2/T124A,
final overlay355inputs,200rows/360stages/fixed12/source review/report đã xong.
**T113C COMPLETE_OFFLINE14/10** trước thay đổi ngữ nghĩa/thuật toán; chưa mở live mới.
Hướng hiện hànhADR0086 là **T113Dconsolidation → T121Acontribution measurement**;
tạm dừng mở rộng T118/T119/T120 và reviewer hypotheses, không thử semantic
clarification ngay. New live cần protocol/caps/freeze mới; T109/T116quality OPEN.
T115D/smoke v6 đã đạt; T116E2/E3 là hướng riêng ngoài batch diagnostic hiện tại.
T110/T111 giữreceipt, không làm lại từ đầu.

Backlog cũ có checkbox mở được mapping tại
[audit13/10](../docs/operations/adaptive-bottleneck-review-20261013.md): không
tự chạy T81Modal/T74rebuild/T65cleanup/T61Bextraction, không tự đóng formal
T50/T58/T59 chỉ vì development harness tồn tại. Acceptance chưa chứng minh giữ mở.
<!-- PLAN-20261010-END -->

### T105 [x] — Pause Modal / prevent accidental billable use

- User08/10 yêu cầu dừng vì chi phí; giữ source/cache/Secrets.
- Acceptance/dependency/verify: [plan](modal-pause-plan.md).
- COMPLETE: Qwen/reranker stopped, tasks0/container[]; default-off guards.
- Serving68/full1232 tests PASS; Ruff/mypy131 PASS. [Receipt](../docs/operations/modal-pause-20261008.md).


### T104 [x] — Full answers / stratified random50 / three RAGs

- **Depends:** T103; user yêu cầu 50 random đủ types từ gold300,08/10.
- **Acceptance/Verify:** [plan](full-answer-stratified50-plan.md).
- **Status:** MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS;150pairs/73judgecalls/
  0judgefails,15workflowerrors. Strict baRAG30/45; source review cójudge false
  positive, development only.1134tests/auditsPASS/GPU0/0 final18:55VN08/10.
  [Report](../docs/operations/full-answer-stratified50-20261008.md).

### T103 [x] — Independent coverage verifier feasibility

- **Depends:** T102; user yêu cầu plan rồi thực hiện08/10.
- **Acceptance/Verify:** [plan](verified-coverage-plan.md).
- **Status:** COMPLETE / NEGATIVE_VERIFIER_CALIBRATION;48calls/0errors,
  falseSUPPORTED6/24, truecomplete22/24; gateFAIL.184hash audit/1129tests PASS;
  selector/gap/answer/fresh SKIPPED_BY_VERIFIER_GATE, defaults giữ/GPU0 lúc13:08.
  [Report](../docs/operations/verified-coverage-20261008.md).

### T102 [x] — Span-referenced requirement/support experiment

- **Depends:** T101; user đã cho phép thử nghiệm mới.
- **Acceptance/Verify:** [plan](span-support-plan.md).
- **Status:** COMPLETE / POSITIVE_POINT_ESTIMATE_NOT_PROMOTED; saved522/fresh300,
  1105tests/audits PASS. Fresh Book90,80/Adaptive91,19/Hybrid95,40%@5(n87);
  same-trace+1,53pp,CI đi qua0/support incomplete. DefaultDISABLED/GPU0.
  [Report](../docs/operations/span-support-20261007.md).

### T101 [x] — Requirements planner và support groups

- **Depends:** T100; user yêu cầu triển khai hướng tiếp07/10.
- **Acceptance/Verify:** [plan](requirement-support-plan.md).
- **Status:** COMPLETE / NEGATIVE_FRESH_OPERATIONAL; savedA+0,38pp Adaptive@5,
  fresh300records/32planner errors không đạt gate.1.074tests/audits PASS,
  GPU0; defaultDISABLED, gap/answerSKIPPED_BY_GATE. [Report](../docs/operations/requirement-support-20261007.md).

### T100 [x] — Facet-aware atomic family selection

- **Depends:** T97/T99; user cho phép thực hiện07/10.
- **Acceptance/Verify:** [plan](facet-evidence-selection-plan.md).
- **Status:** COMPLETE / NEGATIVE_SAVED.159 exact baseline rebuilds/522 paired
  records; Adaptive/Book @5 giảm2,87điểm%, full giữ nguyên, zero model calls.
  Gate FAIL, fresh/gap SKIPPED_BY_GATE; FUSED default, T98/T99 off.
  1.050 tests/lint/types/187hash audit PASS; hai GPU=0.
  [Report](../docs/operations/facet-evidence-selection-20261007.md).

### T99 [x] — Vietnamese reranker cho Adaptive và paired confirmation

- **Depends:** T97/T98; user yêu cầu plan rồi thực hiện 07/10/2026.
- **Acceptance/Verify:** [plan](vietnamese-reranker-improvement-plan.md).
- **Status:** COMPLETE / NEGATIVE_SAVED; 522 paired records/174 requests,
  zero fallback, Adaptive @5 giảm13,60điểm%, full giữ nguyên. Fresh SKIPPED_BY_GATE;
  giữ T98/classifier off. 1.036 tests/lint/types/parse/audit PASS, cả hai GPU=0.
  [Report](../docs/operations/vietnamese-reranker-20261007.md).

### T98 [x] — Rerank căn cứ BookRAG và đo paired qua Adaptive

- **Depends:** T97; user yêu cầu triển khai 06/10/2026.
- **Acceptance/Verify:** [plan](evidence-reranking-plan.md).
- **Status:** COMPLETE / NEGATIVE_FRESH_CONFIRMATION, 07/10/2026. A tăng nhẹ,
  B giảm @5 Book/Adaptive; không promote, DEFAULT DISABLED. Đủ 300 records,
  992 tests + canonical/hash/permutation audit PASS, GPU=0. Không tuning theo điểm.

### T97 [x] — Đo lại retrieval 201–300 với ba RAG

- **Depends:** T95/T96; user yêu cầu 06/10/2026.
- **Acceptance/Verify:** [plan](gold300-last100-retrieval-plan.md).
- **Status:** COMPLETE; 261 scored + 39 non-grounded status, một timeout
  retry đúng một lần; canonical context/score/hash checks PASS và Modal after=[].
  Full recall Book/Adaptive 100%, Hybrid 98,85%; giữ runtime/model/scorer/labels.
  [Report](../docs/operations/gold300-last100-retrieval-20261006.md).

### T96 [x] — Dọn cache/tmp và artifact xử lý hết dùng

- **Depends:** T95; user yêu cầu 06/10/2026.
- **Acceptance/Verify:** [plan T96](workspace-cleanup-plan.md).
- **Status:** COMPLETE_WITH_MANUAL_HANDOFF; 521 mục xóa (~2,27 GiB), test
  fixture/audit tmp đã chuyển folder manual, 4 mục Access denied cả delete/move được ghi gốc.
  238 tests offline/hash/gold300 PASS; bảo toàn corpus/runtime/kết quả live.
  [Receipt](../docs/operations/workspace-cleanup-20261006.md), không Modal/network.

### T95 [x] — Gộp 200 v2 + 50 v8 + 50 v9 thành 300 câu

- **Depends:** T94; user yêu cầu gộp/xóa ba file nguồn ngày 06/10/2026.
- **Acceptance/Verify:** [plan T95](benchmark-300-merge-plan.md).
- **Status:** COMPLETE; một file gold300, ID/thứ tự 1–200 pilot/201–250 v8/
  251–300 v9; nội dung ngoài caseId giữ nguyên. Ba input đã xóa, source hash
  tái dựng đạt 3/3; 300 schema/loader, 153 tests, lint/PowerShell PASS.
  Lock v8 lưu lịch sử, không Modal/benchmark mới.
  [Báo cáo/mapping](../docs/operations/gold-300-merge-20261006.md).

### T94 [x] — Dọn benchmarks và lưu lịch sử đúng nguồn

- **Depends:** T93/T91/T90; user yêu cầu 06/10/2026.
- **Acceptance/Verify:** [plan T94](benchmark-cleanup-plan.md).
- **Status:** COMPLETE; còn 11 active files, giữ v2/v8/v9/schema/standards và
  dependencies đang dùng. 24 history archive, schedule về tasks, xóa một
  output lỗi; 300 schema/loader checks, 175 tests, lint/hash/link/PowerShell
  PASS, không model/Modal. [Báo cáo](../docs/operations/benchmark-cleanup-20261006.md).

### T93 [x] — Sửa 23 lỗi pilot200 thành candidate v2

- **Depends:** T92; user yêu cầu sửa 06/10/2026.
- **Acceptance/Verify:** [plan T93](gold-pilot-200-correction-plan.md).
- **Output:** pilot200 v2, 200 change records, manifest/verification/report.
- **Status:** CORRECTION_COMPLETE / PILOT200_V2_HUMAN_REVIEW_PENDING.
  200 schema/change checks PASS, đúng 23 sửa/177 không đổi; 380 evidence
  liên tục đúng trang và 367 grounded groups. Giữ 432 protected hashes,
  nguồn/runtime/scorer/results/v8/v9; không Modal hoặc điểm RAG mới.
  [Báo cáo](../docs/operations/gold-pilot-200-v2-corrections-20261006.md).

### T92 [x] — Source review toàn bộ pilot200 candidates

- **Depends:** tiêu chuẩn gold v1, corpus khóa; user yêu cầu 06/10/2026.
- **Acceptance/Verify:** [plan T92](gold-pilot-200-source-review-plan.md).
- **Output:** 200 source-review records, báo cáo readiness và verification.
- **Status:** AUDIT_COMPLETE / NOT_READY_FOR_GOLD_AS_IS / HUMAN_REVIEW_PENDING.
  200 records/rows/schema PASS; 177 bản ghi chưa thấy lỗi trọng yếu, 23 cần sửa;
  195 reference PASS/5 cần làm rõ, 15 trang PDF kiểm trực quan. Giữ hash input/
  sources và 416 protected inputs; không gọi Modal, sửa dataset/runtime/scorer.
  [Báo cáo](../docs/operations/gold-pilot-200-source-review-20261006.md).

### T91 [x] — Sửa scenario v6 thành candidate v9 theo T90

- **Depends:** T90 source review; user yêu cầu sửa ngày 06/10/2026.
- **Acceptance/Verify:** [plan T91](gold-scenario-v9-correction-plan.md).
- **Output:** scenario v9 riêng, changelog 50 ID, manifest/verification/report.
- **Status:** CORRECTION_COMPLETE / SCENARIO_V9_HUMAN_REVIEW_PENDING.
  50/50 schema/source/reference/change checks PASS; 9 question/context,
  12 answer, 22 claim/support, 14 evidence sửa. Giữ v6/v8/corpus/runtime/
  results; không gọi Modal hoặc đo mới. [Báo cáo](../docs/operations/gold-scenario-v9-corrections-20261006.md).

### T90 [x] — Chốt v8, xóa v7 và review scenario v6

- **Depends:** T88/T89, tiêu chuẩn gold v1; user chốt v8 ngày 06/10/2026.
- **Acceptance/Verify:** [plan T90](gold-v6-source-review-plan.md).
- **Output:** v8 approval/lock và deletion receipt; review 50 câu v6 bằng ba
  Markdown/PDF khi cần; v6/runtime/corpus/results không đổi, không gọi Modal.
- **Status:** COMPLETE. V8 USER_APPROVED_DATASET_LOCKED, hash không đổi; active
  v7 đã xóa/receipt lưu. V6 review 50/50: 43 answer PASS/7 PARTIAL, 29 C1 PASS/
  21 cần sửa; cả 50 cần chỉnh requestedRegulationYears. Schema/source checks
  PASS nhưng V6_NOT_READY_FOR_GOLD_AS_IS; v6 giữ nguyên, human review pending.
  [Báo cáo](../docs/operations/gold-v6-source-review-20261006.md).
- **Follow-up T91:** đã tạo scenario v9 riêng theo source review; các số T90
  vẫn mô tả v6 trước sửa, approval v9 chưa được suy từ approval v8.

### T89 [x] — Sửa 50 candidate v7 thành bản v8 có căn cứ

- **Depends:** T88, tiêu chuẩn gold v1; yêu cầu sửa 06/10/2026.
- **Acceptance/Verify:** [plan T89](gold-v8-correction-plan.md).
- **Output:** v8, change log 50 ID, source/input manifests và verification;
  v7/T87 bất biến, không gọi Modal; human review pending.
- **Status:** CORRECTION_COMPLETE / HUMAN_REVIEW_PENDING. 50/50 schema và
  source/claim/change checks PASS; 37 grounded/2 clarification/11 insufficient,
  31 câu sửa question/context; 171 inputs runtime/config/index khớp T87.
  [Bản sửa và thay đổi từng câu](../docs/operations/gold-v8-corrections-20261006.md).
- **Follow-up T90A:** user đã chốt v8; approval/lock ở manifest bên ngoài,
  active v7 được xóa theo yêu cầu. Pending của T89 là snapshot lịch sử.

### T88 [x] — Review 50 candidate v7 trực tiếp với PDF gốc

- **Depends:** corpus canonical đã khóa, tiêu chuẩn gold v1; yêu cầu 06/10/2026.
- **Acceptance/Verify:** [plan T88](gold-v7-source-review-plan.md).
- **Output:** review từng case C1/C2, C3/C4 toàn bộ; giữ nguyên candidate và
  trạng thái CANDIDATE_UNREVIEWED; không gọi Modal.
- **Status:** AUDIT_COMPLETE / NOT_READY_FOR_GOLD; đủ 50 records, hashes
  input/ba PDF không đổi. 9 đáp án PASS, 18 WRONG, 14 PARTIAL, 9 UNSUPPORTED;
  C1 kèm nhóm căn cứ 4 PASS/46 cần sửa, metadata cả 50 cần sửa. Human review
  pending; không đổi runtime/gold hoặc chấm lại T87.
  [Báo cáo](../docs/operations/gold-v7-source-review-20261006.md).

### T87 [x] — Retrieval ba RAG trên 50 câu v7 mới

- **Depends:** T86, Modal T81; yêu cầu 05/10/2026.
- **Acceptance/Verify:** [plan T87](scenario50-v7-retrieval-plan.md).
- Chỉ Hybrid/BookRAG/Adaptive qua router thật; 150 records, scorer 2.2;
  giữ runtime/input nguyên trạng, audit hashes/context và dừng GPU sau live.
- **Status:** COMPLETE_WITH_DATASET_LIMITATIONS; 150/150 READY, 0 errors/retries.
  Final Book/Adaptive/Hybrid 84%/82%/74%; R@5 54%/58%/69%. Audit 150 contexts/
  scores và 172 hashes/snapshots PASS; schema/provenance issues giữ riêng.
  Không đổi runtime/gold, không generation/judge; Modal inventory `[]`.
  [Báo cáo](../docs/operations/scenario50-v7-retrieval-20261005.md).

### T86 [x] — Clarification có căn cứ, router ablation, retrieval và answer

- **Depends:** T84/T85, T81; yêu cầu triển khai 05/10/2026.
- **Acceptance/Verify:** [plan T86](evidence-grounded-clarification-evaluation-plan.md).
- [x] T86A: pending clarification grounded + tests; negated limited-condition bypass removed.
- [x] T86B: budgeted merged union + tests.
- [x] T86C: router diagnostic/full-answer comparison; 920 frozen-suite tests PASS,
  Ruff PASS, mypy 147 files PASS; frozen runtime giữ nguyên suốt v2.
- [x] T86D: 924 retrieval + 150 answers, frozen audit/report/GPU cleanup PASS.
- [x] T86E: consistency-v3 trên 100 unique saved inputs/150 records, giữ raw-v2,
  không selective rejudge; audit lineage/identity/unchanged fields PASS. Root
  968 tests PASS, Ruff PASS, mypy 148 files PASS; GPU inventory rỗng.
  COMPLETE_WITH_LIMITATIONS: Strict Book/Adaptive/Hybrid 66%/66%/64%, 34 abstain
  có đủ căn cứ retrieval. [Báo cáo](../docs/operations/evidence-grounded-evaluation-20261005.md).

### T85 [x] — Đo ba biến thể retrieval trên scenario-50 v6

- **Depends:** T83/T84, T81 host; yêu cầu người dùng 05/10/2026.
- **Acceptance/Verify:** [protocol và plan T85](scenario-50-retrieval-evaluation-plan.md).
- **Status:** COMPLETE_WITH_LIMITATIONS; 50/variant, 150 records, 0 errors/retries.
  Book final 98,67%, Hybrid 98,00%, Adaptive router 64,67%; 17 clarification,
  pilot-244 thiếu căn cứ. 39 tests PASS; 150 scores/context, 169 hashes/164
  snapshots khớp; GPU đã dừng/list `[]`. Không sửa runtime hoặc claim held-out.
  [Báo cáo](../docs/operations/scenario-50-retrieval-20261005.md).

### T84 [x] — Cải tiến Adaptive theo độ đầy đủ căn cứ

- **Depends:** T83 paired run/audit, T82 schema, T78 Adaptive, T81 Modal.
- **Acceptance/Verify:** [plan T84](evidence-first-adaptive-improvement-plan.md), ADR-0053.
- **Status:** COMPLETE_WITH_LIMITATIONS. 181 câu mỗi variant, protocol 2.2:
  Adaptive qua router 97,91%, Book-only 98,73%, Hybrid-only 94,77% final recall.
  Audit 543 records/hashes/context khớp; 884 tests, Ruff/mypy PASS. Generation
  document coverage/order fix: 4/4 answer smoke PASS; GPU đã dừng/list `[]`.
  Giữ labels/corpus/QLoRA/router; 6 retrieval misses, facet gate/held-out/Graph
  và full answer evaluation còn mở. [Báo cáo](../docs/operations/evidence-first-adaptive-improvement-20261004.md).

### T83 [x] — Paired retrieval BookRAG-only và Adaptive qua router production

- **Depends:** T78 Adaptive, T81 host, T82 query/context; xác nhận người dùng 04/10.
- **Acceptance/Verify:** [plan/protocol T83](router-aware-retrieval-evaluation-plan.md).
- **Status:** COMPLETE. 181/181 mỗi biến thể, 0 provider errors; 800 tests,
  Ruff/mypy PASS; 362 scores tính lại khớp và hashes giữ nguyên. GPU đã dừng,
  container list `[]`. T82 vẫn là Hybrid-only ablation; 19 behavior cases không chạy.
  [Kết quả và artifacts](../docs/operations/retrieval-comparison-20261004.md).
  Audit follow-up COMPLETE: kiểm fragment/112 Hybrid contexts/362 saved scores;
  đối chiếu cùng coverage T82, Adaptive finalContextRecall 0,936694. Scorer và
  runtime chưa sửa; không có GPU calls mới. [Chẩn đoán và đề xuất](../docs/operations/retrieval-hybrid-gap-diagnosis-20261004.md).

### T82 [x] — Truy vấn không chọn quy chế và hiệu quả evidence/context

- **Depends:** T78 core, T81 host đã hoạt động; yêu cầu sửa lỗi 04/10/2026.
- **Acceptance/Verify:** [plan T82](query-evidence-efficiency-plan.md).
- **Status:** COMPLETED_WITH_LIMITATIONS; 875 tests, web 13 E2E và live hai câu/C+
  đạt, B+ 30.585 total tokens (giảm 43,97%), max prompt 16.865. Giữ excerpt và
  citation guards; rút span sau false PASS. Paired 181 grounded recall không đổi,
  không claim thắng baseline; Hierarchy packing/full legal evaluation còn mở.
  [Evidence](../docs/operations/query-evidence-efficiency-20261004.md).

### T80 [x] — Gỡ host Colab trước khi chuyển Modal

- [x] Audit dependency; gỡ host source/tests, notebook, ngrok và dependency pins.
- [x] Giữ remote client/factory, Adaptive, data/judge offline; không fallback vendor.
- [x] Archive lịch sử T79/H1–H6 và hủy các gate Colab chưa thực hiện.
- [x] Gom artifact không xóa được vào `tmp/_delete-manually-colab-20261003/`.
- [x] ADR-0050/Intent/Spec/README/layout và contract remote đồng bộ.
- [x] Focused 265/full 795 pytest PASS, Ruff/strict mypy PASS; residual audit
  319 code/config files PASS; báo cáo tokenizer giữ nguyên từng byte.
- **Depends:** yêu cầu dọn host cũ; T78 core và T79 remote client đã có.
- **Acceptance/Verify:** [plan T80](retire-colab-host-plan.md).
- **Status:** COMPLETED_WITH_MANUAL_DELETE_FOLDER. Không triển khai Modal hoặc sửa `.env`.
  [Báo cáo](../docs/operations/colab-retirement-20261003.md).

### T81 [ ] — Modal Qwen3.5-4B L4 FP8 (offline core xong; live đang mở)

- **Depends:** T80; [acceptance/verification](modal-qwen-plan.md), ADR-0051.
- [x] Phân tích FP8/BF16-KV/native 262144 và ACD khác training; plan/runbook.
- [x] Remote-v1 typed host, auth/revision/budget/final-JSON/stop/bounded transport.
- [x] Busy/deadline/disconnect/dedup TTL trong một container; tests offline.
- [x] Thin Modal L4 entrypoint, pinned image/SDK, cache Volume và named Secret.
- [x] 36 host/full 831 tests PASS, Ruff và strict mypy 157 files PASS; SDK/lock/
  cloud namespace/doc links và context-boundary mutation đã kiểm offline.
- [x] Cập nhật plan theo xác nhận: defer ACD/QLoRA, mỗi call context riêng,
  evidence RAM theo workflow; phân biệt app Modal ổn định và tmp test/CLI.
- [x] T81A: 7 test cases provider/role/workflow context isolation, selected evidence,
  repair và budget riêng từng call; focused 308/full 838 PASS, Ruff/strict mypy PASS,
  history mutation bị test phát hiện; checkpoint file vẫn chưa triển khai.
- [x] SDK lâu dài `apps/modal_qwen/.venv/` đã cài 1.6.0, deployment import PASS;
  `modal app list --json` báo `Token missing`, chưa có credential/cloud deploy.
- [x] Người dùng chạy modal setup; app/secret list read-only exit 0, xác minh login.
- [x] Tạo Secret `edu-law-qwen-host` theo xác nhận; local token mã hóa Windows
  DPAPI và ignored, roundtrip PASS; không in token hoặc ghi `.env`.
- [x] Image pinned vLLM build thành công trên Modal; auth/Secret đã đạt.
- [x] Billing đã thêm; deploy, L4 READY và provider smoke PASS; endpoint trong runbook.
- [x] Live JSON/stop/auth/revision/context/busy/dedup/recovery; disconnect phục hồi
  1,860s. Ladder 8K–128K và full-native 262016+128 PASS; full-native gồm cold start
  381,437s qua một POST + một GET, không retry generation. VRAM sampled 20746 MiB;
  cost là rate estimate, không hóa đơn/continuous hardware peak/legal quality.
- [x] Live route/dispatch Hybrid/Hierarchy/General: selected evidence local,
  router/planner/LLM transport hoạt động; General refusal đúng scope.
- [ ] Successful grounded output/quality: Hybrid `CLAIM_COUNT_MISMATCH` dù repair;
  Hierarchy `PROVIDER_OUTPUT_ERROR`. Capture typed diagnostics/repro, không hạ guard.
- [ ] Workflow-wide deadline/cancellation acceptance.
- **Status:** HOSTING_CAPACITY_VERIFIED_WORKFLOW_QUALITY_NOT_PASSED. Host 300s +
  bounded Modal 303 GET result đã deploy/verify; 852 full tests/lint/types PASS.
  T81 chưa hoàn tất. ACD/QLoRA DEFERRED_BY_USER; không đổi task T39–43.
  Không dùng mocks làm GPU/legal evidence.

T79/H1–H6: phần host đã RETIRED_BY_REQUEST, phần client query-time được giữ.
Lịch sử offline và live gates bị hủy ở [archive](../docs/archive/colab/todo-history.md).

### T78I [x] — Router dựa trên phụ thuộc bằng chứng và requested document scope

- [x] Review + plan được người thực hiện yêu cầu triển khai, giữ T78G/H còn mở.
- [x] Scope: RED/GREEN cohort/context + explicit documents; không bỏ nguồn,
  không nhầm năm cohort thành nguồn so sánh, normalized-context idempotence.
- [x] Prompt tiếng Việt: independent lookup vs multi-hop/dependent evidence,
  simple arithmetic vs multi-rule calculation; không hardcode gold.
- [x] Integration: scope đi qua clarification/router tới retrieval không thu hẹp.
- [x] Spec/ADR/README đồng bộ; full test + Ruff + strict mypy + review diff.
- **Depends:** T78A–F. **Verify:** lệnh và acceptance tại T78I trong plan.md.
- **Status:** IMPLEMENTED_AND_OFFLINE_VERIFIED. 745 full tests PASS (một
  dependency deprecation warning), Ruff PASS, strict mypy PASS 150 source file.
  Live LLM classification thuộc T78G, không báo fake provider test như bằng chứng
  model phân loại đúng. [Verification](../docs/operations/router-scope-refinement-20261002.md).

### T78 [ ] — Khôi phục LLM-routed Hybrid + Hierarchy/BookRAG

- [x] Audit flow thật: router ép Hierarchy, runtime một BookRAG retriever;
  Hybrid còn offline; 7 focused test và bundle verification PASS.
- [x] Ghi plan theo yêu cầu xác nhận lại ngày 02/10/2026; không cần hỏi lại
  việc Adaptive phải có hai nhánh. Giữ mọi backlog chưa hoàn tất khác.
- [x] T78A: ADR-0043/Intent/Specification/AGENTS — contract đích hai nhánh.
- [x] T78B: promote Hybrid dense + BM25 + RRF core và legacy adapter; RED/GREEN.
- [x] T78C: router LLM tiếng Việt, temperature=0; bỏ ép mọi grounded → Hierarchy.
- [x] Checkpoint B/C: offline Hybrid + router tests, không đổi BookRAG scope.
- [x] T78D: runtime hai retriever, dispatch thật, shared encoder/citation parity.
- [x] T78E: document coverage, một lần retrieval escalation có trace;
  giữ generator/verifier/repair quality gates.
- [x] T78F: API trace và online-router/dispatch tests; web hiển thị nhánh cuối.
- [x] Checkpoint D–F: fake-provider end-to-end + browser integration.
- [ ] T78G: development acceptance; rerank chỉ bật sau matched ablation,
  nếu chưa đủ bằng chứng ghi deferred; live calls cần opt-in riêng.
- [ ] T78H: sau verify dọn cache/vector model cũ không còn consumer, giữ
  manifest/historical results và báo khả năng phục hồi/dung lượng.
- **Depends:** T72/T75/T76, yêu cầu kiến trúc xác nhận lại; không phụ thuộc
  benchmark gold hoặc triển khai host LLM.
- **Acceptance:** LLM route hợp lệ điều khiển đúng một trong hai nhánh; comparison
  trực tiếp nhiều quy chế có thể chạy Hybrid; tình huống multi-step chạy BookRAG;
  no hardcode gold, canonical citations đúng, escalation/repair có giới hạn.
- **Verify/files:** chi tiết T78 trong [plan](plan.md); audit và evidence tại
  [flow review](../docs/status/adaptive-routing-flow-review-20261002.md).
- **Status:** CORE_IMPLEMENTED_AND_VERIFIED. Full 733 test PASS, Ruff PASS,
  strict mypy PASS (150 source file), web 7 unit + 12 browser test, lint/type/build PASS.
  Startup thật hai retriever + Hybrid smoke top 3 đúng ba điều học cải thiện;
  164 canonical payload PASS. Không gọi LLM thật; live route quality/rerank
  ablation và cleanup cache lịch sử còn mở ở G/H. Facet completeness vẫn do
  generator/verifier kiểm; semantic FAIL không tự kích hoạt retrieval escalation.

### T77 [x] — Repository cleanup và GitHub prototype v0.1.0

- [x] Xác nhận remote đích `DangShark/edu-law-chatbot`; đọc ADR-0042/runtime.
- [x] Rà ignore/cache/file lớn/secret; giữ nguồn và artifact nghiên cứu.
- [x] Đồng bộ README/API docs, changelog và hướng dẫn release asset/model setup.
- [x] Pytest/Ruff/mypy/web/bundle verification; export sạch kiểm khả năng tái lập.
- [x] Commit logic; fast-forward main; push và tag `v0.1.0`; kiểm remote SHA.
- [x] Phân phối runtime/test data bằng release asset có SHA-256.
- **Result:** [GitHub prerelease v0.1.0](https://github.com/DangShark/edu-law-chatbot/releases/tag/v0.1.0),
  release commit `bd5bedc20a3cc5e5fb392be44ee3cb7f548104cb`; ba asset khớp
  SHA-256 phía GitHub. Báo cáo: [verification](../docs/operations/release-v0.1.0-verification.md).
- **Depends:** T76/ADR-0042, authorization push của người thực hiện.
- **Acceptance:** GitHub chứa code/config/test/tài liệu; không chứa secret/model/
  cache/output; có hướng dẫn clone, khôi phục bundle và chạy API/web.
- **Verify:** full pytest với asset dữ liệu, Ruff, strict mypy Python 3.12,
  web test/lint/typecheck/build, bookrag-verify, staged audit và remote refs.

### T76 [x] — Tích hợp BookRAG-style làm retrieval runtime

- **Plan/acceptance/verification:** [edu-law-bookrag-integration-plan.md](edu-law-bookrag-integration-plan.md).
- M1–M8/M10 hoàn tất theo ADR-0042; M9 held-out bổ sung còn mở trong plan.
- Bundle full corpus, encoder AITeamVN 2.048, question-only FPT planner và
  một retriever grounded; giữ citation/generator/verifier và QLoRA offline.
- Verification migration: 633 test, focused 22, Ruff/mypy; live/API evidence
  nằm ở `docs/operations/bookrag-integration-20261001.md`.

### T75 [x] — Chuyển dense embedding sang AITeamVN/Vietnamese_Embedding

- [x] Khóa model/revision 40-hex, 1.024 chiều, normalized, no-prefix và max
  sequence length 2.048 trong ADR/config/manifest.
- [x] RED/GREEN adapter + manifest/runtime: không thêm khoảng trắng khi prefix
  rỗng; model thật phải đúng dimension; index cũ phải fail closed.
- [x] Tạo/dựng `standard-v1-3`; chuyển Adaptive Hybrid/Hierarchical sang
  index mới, không sửa byte config/index/báo cáo lịch sử.
- [x] Migrate Standard baseline và shared dense branch của Hybrid; rebuild exact
  dense/BM25 binding. Xác nhận KG-RAG thuần graph không có consumer cần đổi.
- [x] Migrate Gradient ER v5 model contract; không rebuild/publish Graph v5.
- [x] Focused/full test, Ruff/mypy, model/index/retrieval smoke thật đạt; ghi hash
  manifest và kết quả, không coi smoke là benchmark.
- [x] Sau verification, xóa chính xác cache model
  `bqbbao6/vietnamese-legal-embedding` trong cache repo và Hugging Face; báo dung
  lượng giải phóng, không xóa model mới hay cache root.
- **Depends:** T71/T73; không phụ thuộc T74 BookRAG draft.
- **Verify:** unit tests không mạng; main index build + retrieval; Standard/Hybrid
  build + retrieval; full pytest/Ruff/mypy theo repo; cache target resolved trước xóa.
- **Files:** ADR-0041, config/index/embedding/runtime/tests, baseline Standard/Hybrid,
  Gradient ER contract, README/spec/status/tasks. Không đọc/sửa `.env`.
- **Kết quả:** main/Standard/Hybrid smoke top 3 đúng ba điều học cải
  thiện; 693/35/21/67 test pass; main Ruff+mypy và baseline Ruff pass. Xóa
  ba cache model cũ + một cache tải hỏng (~6,07 GiB). Gradient cache
  config được version theo hash. Không gọi LLM API.

### T74 [ ] — BookRAG Legal Index mới từ Markdown — DRAFT, chờ xem xét

- **Nguồn:** yêu cầu ngày 27/09/2026, tiếp nối T73; `D:/BookRAG`, ba Markdown
  trong `data/interim_markdown/documents`, paper arXiv 2512.03413.
- **Kế hoạch/acceptance/dependencies/verify:**
  [bookrag-legal-index-plan.md](bookrag-legal-index-plan.md), §5–8.
- [ ] Người thực hiện xem xét kế hoạch và cap pilot trước code/live extraction.
- [ ] T74.1–.4: contract/ADR, input preflight, MD→Tree/crosswalk, provider FPT.
- [ ] T74.5–.8: legal extraction, directed raw store, BookRAG ER adaptation, export.
- [ ] T74.9: pilot nguồn có phân tầng, source review, usage và dự toán full-run.
- [ ] Người thực hiện xem pilot và duyệt full live budget.
- [ ] T74.10–.12: full candidate, retrieval adapters và matched-condition ablation.
- [ ] T74.13–.14: selection/answer evaluation, review/publication, opt-in integration.
- **Giới hạn:** không đổi v4.2/source/benchmark; không tự thêm type/relation;
  không tự chuyển GLM; không coi source_ids/weight là quote/confidence;
  chưa công bố strategy tối ưu hoặc artifact mới đã hoàn tất.

### T73 [x] — Sửa retrieval Tree–Graph v4.2 sau review BookRAG

- **Nguồn/ủy quyền:** người thực hiện yêu cầu kế hoạch rồi sửa ngày 27/09/2026;
  `tmp/bookrag-v4-2-review/review.md`; dependencies T72, bộ artifact v4.2 hiện hành.
- [x] T73A: alias match theo boundary; alias một ký tự cần ngữ cảnh ký hiệu/điểm;
  location ngắn cần scope Điều/Khoản phù hợp; scope trước seed limit và ambiguity.
- [x] T73B: Tree seeds giữ relevance source, không dùng ancestor DOCUMENT;
  graph entity/edge/mapping được scope trước quota; neighbor ưu tiên relevance,
  vẫn approved/allowlist/bounded/path/deterministic.
- [x] T73C: Article projection/dedup trước quota expansion; không tiêu quota cho
  chapter/node con đã có trong aggregate; sibling gần source và REFERS_TO ưu tiên.
- [x] T73D: focused/full offline pytest, Ruff/mypy; fresh audit/hash và paired
  development pilot có report mới, không ghi đè output lịch sử; cập nhật tài liệu.
- **Acceptance:** fixture tổng quát tái hiện từng lỗi phải RED trước sửa/GREEN
  sau sửa; citation/provenance/ambiguity/limits giữ nguyên; artifact Tree/Graph/
  mapping/index/config không đổi byte; không phát sinh API call live.
- **Verify:** `uv run --offline pytest packages/rag_engine/tests/retrieval/hierarchical -q`,
  `uv run --offline pytest -q --basetemp=tmp/t73-full -p no:cacheprovider`,
  `uv run --offline ruff check packages`, `uv run --offline mypy`; pilot development
  v4.2 dùng cached model/index, audit và so sánh hashes trước/sau.
- **Files:** hierarchical retriever/traversal/expansion, graph evidence scope helper,
  focused tests; spec/README/status/ADR cùng thay đổi. Không sửa benchmark/gold.
- **Kết quả:** focused 56 pass; full 691 pass; Ruff pass; mypy 129 source files pass.
  Paired 16 câu Recall@5 giữ 1.0, MRR giảm 0.0104; repeat signature giống nhau.
  Probe 40 câu inside-word seeds 73 → 0; graph-only truncation vẫn 31/40.
  Hash input/config/index manifest và artifact v4.2 không đổi. ADR-0040;
  `tmp/bookrag-v4-2-review/t73-verification.md`. Không gọi model live.

### T72 [x] — Hybrid route và quality fixes cho Adaptive RAG

- [x] Contract mới chỉ xuất `HYBRID_RAG`/`HYBRID_ONLY`; input lịch sử
  `STANDARD_RAG`/`STANDARD_ONLY` được chuẩn hóa tương thích, report cũ không sửa.
- [x] Evidence focus không được xóa article/evidence đã chọn; regression tổng quát
  tái hiện article đúng hạng cao và clause khớp giả ở article hạng thấp.
- [x] Citation judge chấp nhận node con hiện diện theo aggregate coverage có cấu
  trúc, đồng thời vẫn chặn sai document/page/evidence/source.
- [x] Grounded generation retry output JSON/schema lỗi có giới hạn; ErrorResponse
  giữ route/evidence trace và telemetry trước lỗi.
- [x] Retrieval report giữ Recall@5 và bổ sung full-context coverage với mẫu số,
  unit count và trạng thái riêng; không dùng metric mới để ghi đè kết quả lịch sử.
- [x] ADR/Intent/Spec/API/status/README/web được đồng bộ; focused/full pytest,
  Ruff, mypy, web test/typecheck/lint/build đạt. Không gọi live API trong test.
- **Không hardcode/overfit:** không dùng case ID, câu hỏi, Điều, node hoặc đáp án
  benchmark trong production rule; không sửa gold/corpus/Tree/Graph/mapping/index.
- **Verification 25/09/2026:** focused workflow/eval/API 218 pass; full repo 665
  pass (1 warning dependency); Ruff pass; mypy 111 source files pass; web 7 test,
  typecheck/lint/build pass. Không gọi API live và không sửa artifact dữ liệu.

### T71 [x] — Evidence selection và reasoning thích nghi

- [x] RED/GREEN selector giữ coverage từng document, tách candidate khỏi selected context
  và dùng ngân sách lớn hơn cho câu nhiều vế/rủi ro cao.
- [x] Fast path dùng DeepSeek non-thinking `temperature=0`; deep path giữ thinking `high`;
  verification/repair thất bại ở fast path phải nâng cấp sang deep path.
- [x] Trace/API/web hiển thị candidate/selected/cited evidence, latency stage và token usage
  khi provider cung cấp; không log prompt, response hoặc secret.
- [x] Verifier chỉ rà selected answer context; holistic audit vẫn fail closed và không bị
  tắt để lấy tốc độ.
- [x] Focused/full pytest, Ruff, mypy, web test/build và live A/B pass; không sửa dữ liệu hay
  artifact retrieval.
- **Không hardcode:** không dùng câu hỏi, case ID, node ID, Điều hoặc đáp án benchmark trong
  selector/policy; ngưỡng chỉ là mặc định vận hành và phải được kiểm bằng tập đánh giá.
- **Verification 24/09/2026:** focused 184 pass; full repo 650 pass (1 warning
  dependency); Ruff/mypy pass; web 7 test, typecheck/lint/build pass. Ba lượt live
  câu trực tiếp: `ANSWER`/`PASS`, 101 candidate → 3 selected → 3 cited, `FAST`,
  3 call, 9.093 token, 3,59–4,28 s. Live câu so sánh/liệt kê: `DEEP`, 118 → 36 →
  12, một repair rồi `PASS`; 205,11 s/416.937 token, nên không coi deep path là
  latency SLA. API đã restart và health `READY`.

### T70 [x] — Evidence-first workflow, không dùng top-5 làm trần trả lời

- [x] Scope nhận đủ năm/văn bản được nêu và không bị router thu hẹp.
- [x] Facet fusion dùng relevance order thực; structural order không làm sai rank.
- [x] Runtime giữ toàn bộ candidate evidence đã retrieval, không cắt top-5; coverage
  đủ mọi văn bản trước generation.
- [x] Focus chỉ thay parent/reorder, không xóa evidence khác; multi-document chạy
  Standard + Hierarchical độc lập từng văn bản với candidate limit 100.
- [x] Draft toàn `INSUFFICIENT_EVIDENCE` được repair khi verifier thấy evidence đủ;
  ca corpus thực sự thiếu vẫn abstain.
- [x] Verifier có audit holistic theo từng evidence, trả ID bị bỏ sót cho tối đa
  hai repair; generator/verifier dùng DeepSeek thinking `high` riêng.
- [x] Audit 200 candidate, focused/full pytest, Ruff, mypy và live `pilot-008` pass.
- **Không hardcode:** không dùng câu hỏi, case ID, node ID, Điều hoặc đáp án gold
  trong production logic/prompt; không sửa dữ liệu và artifact retrieval.
- **Verification 24/09/2026:** 642 test pass (1 warning dependency), Ruff pass,
  mypy 97 source pass. Scope audit 200/200; một mismatch `pilot-125` do question
  không nêu năm nhưng metadata candidate ghi 2022, runtime giữ policy hỏi thiếu
  năm thì đối chiếu ba bản. Live `pilot-008`: 118 evidence, draft đầu bị verifier
  bác, repair cuối `PASS` và trả đủ nhóm 2010/2014/2022, kỹ năng bổ trợ, ngoại ngữ,
  tự chọn tự do và loại P. Lượt accuracy-first thinking high mất 277,08 giây;
  provider decision/reasoning đã được tách sau phép đo, cần profile latency riêng.

### T69 [x] — Ngăn evidence focus làm sai thứ hạng retrieval

- [x] RED: scope phrase không được chọn làm clause; candidate ngoài top-5 không
  được focus nâng hạng.
- [x] GREEN: focus chỉ chạy trên final evidence budget và bỏ phrase chỉ mô tả
  quy chế/năm/văn bản.
- [x] Focused/full pytest, Ruff, mypy và live API reproduction pass.
- **Không hardcode:** câu hỏi, Điều 42, node ID hoặc đáp án 60%; không rebuild
  corpus/index/Tree/Graph/mapping.
- **Verification 24/09/2026:** evidence-focus 8 pass; workflow 122 pass; full repo
  628 pass (1 warning dependency); Ruff pass; mypy 108 source files pass. Live API
  trả `ANSWER`/`STANDARD_RAG` trong 7,666 giây, dẫn đúng Điều 42 trang 41 và cả hai
  lượt verifier đều `PASS`.

### T68 [x] — Chuyển toàn bộ LLM API sang DeepSeek‑V4.1‑Flash chính thức

- [x] RED/GREEN provider contract: endpoint/model/key chính thức, JSON mode,
  non-thinking, `temperature=0`, lỗi HTTP/timeout/envelope/finish reason.
- [x] Migrate query-time, Graph extraction/review và LLM judge khỏi tên lớp/biến
  môi trường FPT; không có fallback FPT âm thầm.
- [x] Cập nhật config và tài liệu hiện hành; giữ nguyên provenance lịch sử và
  không sửa corpus, Tree, Graph, mapping, benchmark hay prompt nghiệp vụ.
- [x] Focused/full pytest, Ruff, mypy pass; live DeepSeek smoke là opt-in riêng.
- **Nguồn chính thức:** DeepSeek API docs, model API `deepseek-flash`, base URL
  `https://api.deepseek.com`; thinking phải tắt để temperature có hiệu lực.
- **Verification 24/09/2026:** repo chính 626 test pass (1 warning dependency),
  Ruff pass, mypy 108 source files pass; baseline Standard/Hybrid/Graph lần lượt
  33/21/67 test pass. Chưa gọi live API và không đọc/sửa `.env` chứa secret.


### T67 [x] — Chuẩn hóa ba luồng trả lời và câu hỏi nhiều vế

- [x] Ngoài phạm vi trả từ chối cố định, không gọi General LLM hoặc retrieval.
- [x] Grounded output có section theo từng câu hỏi con, verifier kiểm đủ vế và
  cho phép thiếu căn cứ cục bộ thay vì xóa phần trả lời hợp lệ.
- [x] Answer chỉ hiện `[E#]`; tên văn bản kèm năm được chuẩn hóa từ metadata;
  citation card vẫn giữ Điều/Khoản/Điểm/trang.
- [x] Giao diện dùng nhãn ngoài phạm vi; test workflow/API/web, Ruff/mypy và
  live FPT smoke độc lập. Không dùng candidate QH-2022 làm prompt/rule.
- **Depends:** T66. **Không đổi:** corpus, Tree/Graph/index, gold, model/provider,
  `temperature=0`, public response union và giới hạn một repair.
- **Verification 23/09/2026:** workflow/API 135 pass; web unit 7 pass, ESLint,
  mypy và Next build pass; live FPT schema + section/verifier pass ở
  `temperature=0`. Playwright bị Next dev server hiện hành giữ lock nên không
  dừng tiến trình của người dùng để ép chạy E2E.


### T66 [x] — Cải tiến prompt và cách diễn đạt grounded answer

- [x] Rà và viết lại năm system prompt tiếng Việt, đồng bộ schema và semantics.
- [x] Repair nhận bản nháp; verifier kiểm suy luận nhiều nguồn, điều kiện và
  đủ ý; giữ kiểm số học/citation và một lần repair.
- [x] Renderer thêm căn cứ đọc được từ metadata, giữ thứ tự claim/phép tính;
  kiểm nguồn khác node nhưng cùng evidenceId.
- [x] Tests, Ruff/mypy và live FPT smoke; ADR/README/status ghi kết quả thực tế.
- **Kết quả:** full repo 619 pass; sau bổ sung guard nhãn Quyết định ban hành,
  lượt cuối workflow/API 128 pass (bao gồm test mới). Ruff pass, mypy 96 files pass.
  Chín kiểm tra live FPT đúng kỳ vọng; test âm tính bị bác, repair sửa đúng.
  Test/nguồn giả lập không phải gold hoặc chứng minh độ chính xác toàn miền.
- **Depends:** T65A. **Verify:** workflow/provider/API tests; kiểm tra package;
  smoke development độc lập, không sửa gold/Tree/Graph/retrieval/model.


### T65A [x] — Gỡ giới hạn local/OOM khỏi query-time FPT

- [x] RED/GREEN cho evidence 21.000 ký tự phủ ba văn bản, grounded prompt lớn hơn
  100.000 ký tự và output budget runtime 8.192 token.
- [x] Bỏ `_MAX_EVIDENCE_CHARS=10000`, debug print, compact provider và đường
  1.024/2.048; giữ một FPT provider, verifier và one-repair.
- [x] Guard grounded prompt 400.000 ký tự chỉ từ chối trước network, không cắt
  evidence; giữ `topK=5`/scope/dedup/rerank/coverage vì đây là ngân sách retrieval.
- [x] Full pytest 615 pass (1 warning phụ thuộc Starlette/httpx), Ruff pass và
  mypy 96 source files pass; tài liệu quyết định/trạng thái đã cập nhật.
- **Depends:** T65 migration code đã có. **Files:** workflow runtime/engine/
  grounded, tests, ADR/spec/README/status/tasks; không đổi `.env`, corpus, Tree,
  Graph, index, judge hoặc Graph extraction.

### T65 [ ] — Chuyển query-time và baseline về FPT API, gỡ model local

- [x] Test RED/GREEN: workflow dùng FPT DeepSeek-V4-Flash, không cần llama.cpp; cả ba baseline từ chối provider local và dùng FPT.
- [x] Migrate runtime/CLI, cấu hình mẫu, tài liệu vận hành và ADR; giữ nguyên retrieval, prompt tiếng Việt, Graph extraction và judge độc lập.
- [ ] Đã kiểm đúng sáu thư mục model/runtime/source/download local (~30,9 GiB), nhưng môi trường chặn lệnh xóa; không đụng embedding cache hoặc corpus.
- [x] Chạy focused/full test, Ruff và smoke live FPT; full repo 614 pass, ba baseline 33/21/67 pass. Mypy module migration qua; toàn package còn lỗi annotation ngoài phạm vi ở `workflow/engine.py`. Baseline `.env` riêng có key lỗi, nhưng cùng code trả lời được khi dùng cấu hình FPT hợp lệ từ repo chính.
- **Depends:** T64; không phụ thuộc QLoRA. **Verify:** test offline + lint/type + smoke cấu hình/live. **Files:** rag_engine, query_api docs, baseline config/launcher/docs/tests, cache local đã kiểm kê.

### T64 [x] — Qwen3 Legal 4B Q4_K_M local cho Adaptive workflow

- [x] Test RED/GREEN settings/client llama.cpp loopback, JSON mode và lỗi miền.
- [x] Runtime/API/CLI dùng llama.cpp cho toàn bộ node query-time; không đổi FPT
  Graph extraction hoặc FPT LLM-as-a-judge độc lập.
- [x] Việt hóa toàn bộ prompt query-time và thêm regression test chống sót chỉ
  dẫn tiếng Anh.
- [x] Có script chuẩn bị GGUF Q4_K_M và launcher Windows CUDA bind loopback cho
  RTX 2050 4 GB; model/binary ở vùng Git-ignore.
- [x] Focused/full test, Ruff, mypy và local health/structured smoke đạt; cập
  nhật ADR/README/spec/status, không tuyên bố benchmark từ smoke.
- **Depends:** T31–T38, T45–T49 đã hoàn tất; không phụ thuộc T39–T43 QLoRA.
- **Files:** `providers/`, `workflow/`, CLI/tests, script vận hành và tài liệu.
- **Kết quả 21/09:** Binary llama.cpp CUDA tag b11065 + checkpoint Hugging Face
  `luanngo/Qwen3-4B-VietNamese-Legal-Chat` lượng tử hóa Q4_K_M (2,38 GB, SHA-256
  `b9212e27...`). Chạy hoàn toàn local trên NVIDIA RTX 2050 4 GB; VRAM thực tế
  ~2,37 GB / 4 GB (dư ~1,6 GB) với context 16.384, Flash Attention và KV cache Q8.
  Toàn bộ prompt query-time (clarification, routing, general, grounded, verifier,
  repair) chuyển sang tiếng Việt 100%. Live HTTP API: câu đơn văn bản trả 200 trong
  14,41s, citation `Điều 21, Khoản 5`, verifier PASS; câu đa văn bản trả 200 trong
  33,46s, trích dẫn chuẩn 3 quy chế 2010/2014/2022, verifier PASS. Full test 627 passed
  (1 warning Starlette), Ruff passed, mypy 126 source files passed.


### T63 [x] — Archive 38 báo cáo lịch sử khỏi `data/reports`

- **Acceptance:** `data/reports` chỉ còn 17 report hiện hành/gold và nhánh
  `bookrag-v5`; 38 bản lịch sử nguyên hash ở archive ngoài `data` (35 ở gốc,
  3 từ `_archive`); R2 lock v1/v2 vẫn xác minh được.
- **Verify:** SHA-256 38/38; RED/GREEN test layout, R2 lock, full pytest và
  kiểm các báo cáo v4.2/v5 còn nguyên; Ruff/mypy nếu đổi source.
- **Depends:** T62 đã hoàn tất; ZIP/archive local phải được tạo trước khi chuyển.
- **Files:** `data/reports` gốc, `output/archives/legacy-reports`, test, ADR,
  data map, repository layout và status. Chỉ giữ `bookrag-v5`.
- **Kết quả 17/09:** 17 report ở gốc và một report v5 trong `bookrag-v5`;
  38/38 file lịch sử khớp SHA-256 với ZIP archive. R2 lock v1/v2 pass;
  CLI so sánh lịch sử chạy offline PASS, full pytest 587 pass (1 warning),
  Ruff pass, mypy 122 source pass.

### T62 [x] — Archive và migrate các Tree/Graph/mapping lịch sử

- **Acceptance:** `data/processed` chỉ còn 10 artifact của Tree v1.1,
  Graph/mapping v4.2 và bộ v5; 22 file cũ được giữ nguyên hash trong archive
  ngoài `data`; mọi consumer lịch sử còn dùng được mà không trỏ nhầm phiên bản.
- **Verify:** 22/22 SHA-256; RED/GREEN test layout và consumer; full pytest,
  Ruff/mypy, quality/runtime check offline; không skip test, không sửa corpus,
  gold hoặc artifact v4.2/v5.
- **Depends:** bộ v4.2/v5 đã publish; backup 22 file đã kiểm hash.
- **Files:** `data/processed`, archive local, legacy configs/code/tests, ADR,
  README/status/repository layout.
- **Kết quả 17/09:** 10 file hiện hành, 22 file lịch sử trong archive và ZIP
  khớp SHA-256 22/22. Config/R2 lock giữ nguyên; fallback hẹp cho retrieval.
  Full pytest 583 pass (1 warning), Ruff pass, mypy 122 source pass;
  quality v4.1/v4.2/v5 PASS và loader v1/v4.1/v4.2/v5 nạp offline.

## Nhánh Graph v5 — model và gradient đã chốt 08/09/2026, ADR-0023

- [x] Chốt embedding `namnguyenba2003/Vietnamese_Law_Embedding_finetuned_v3_256dims`,
  reranker `AITeamVN/Vietnamese_Reranker`, LLM `DeepSeek-V4-Flash` qua FPT.
- [x] Chốt `current >= previous * g`, `g = 0.6`, previous cập nhật từng bước;
  sửa so sánh hai độ dài để nhánh chọn hết→NEW hoạt động; đánh dấu bug fix.
- Các dấu hoàn tất trên chỉ là quyết định thiết kế, không phải verification code.

### T61A [x] — Khóa contract và đầu vào trước ER

- **Kết quả 09/09:** contract `docs/specs/gradient-er-v5-contract.md`, validator
  `gradient_contracts.py`, audit `gradient_preflight.py`; 19 focused tests đạt,
  full suite sau T61A: 335 pass; Ruff ba package/mypy 83 source file đạt.
  `data/reports/graph-v5-input-audit.json` ghi REEXTRACTION_REQUIRED: 406 context,
  1.058 entity occurrence không có description, 919 target disposition dựa trên
  canonical cũ; 405 context/2.729 relation occurrence gắn canonical endpoint.
  Tree hash cũ khác v1.1; raw input mới cần phủ 1.513 node. Đây là kết luận nguồn
  cần tạo lại, không phải đã có đủ raw input để full run.

- **Acceptance:** dùng bộ model/gradient đã chốt; khóa input contract và manifest chứng minh
  đầy đủ mention/subgraph trước ER, origin node, thứ tự và hash. Nếu không phục
  hồi được từ extraction report thì ghi rõ phạm vi re-extraction cần thực hiện.
  Không coi canonical v4 là raw source; giữ ontology/corpus và bảo vệ identity
  của DOCUMENT/PROVISION. Đối chiếu exact-name/type shortcut, top-k, minimum
  candidates, distance/score floor của tác giả; ghi rõ thích nghi với model mới.
  Cập nhật ADR-0023/Specification trước code.
- **Verify:** đối chiếu từng input contract với file thật; fixture kiểm duplicate
  ID, thiếu node/quote, sai tree hash, coverage thiếu và input đã qua ER.
- **Depends:** quyết định model/gradient đã đạt; còn kiểm input và contract chi tiết.
- **Files:** contract/validator/test và ADR/spec; không quá khoảng năm file/lát.

### T61B [ ] — Lõi incremental Gradient-based ER và provenance

- [x] Lát B1: `gradient_selection.py` — sigmoid ổn định, distance/score gates,
  prefix theo previous, sửa all-selected, singleton→LLM_SELECT; 18 focused tests.
  Verification sau B1: full suite ba package 353 pass với
  `uv run pytest packages/data_pipeline/tests packages/rag_engine/tests packages/eval_harness/tests -q --basetemp=tmp/gradient-final-full -p no:cacheprovider`;
  Ruff ba package đạt, mypy 84 source file đạt; không gọi mạng trong tests.
- [x] Lát B2: state/shortcut/alias/identity scope, vector retrieval, bootstrap,
  unit-level index visibility và cập nhật representation sau merge.
  Test state 11, vector 5 và backend 2 đạt; model/LLM dùng fake trong unit test.
- [ ] Lát B3: LLM selection/merge contract, redirect/evidence union, relation
  endpoint remap, trace/failure; không publish tự động. Test fake provider.

- **Acceptance:** top-k/rerank/gradient prefix theo `current >= previous * 0.6`;
  previous là score vừa chọn; rỗng hoặc chọn hết→NEW; prefix sau điểm cắt luôn
  qua LLM selection (kể cả singleton), chỉ exact identity/alias shortcut merge
  trực tiếp. Giữ bootstrap và unit-level index visibility theo contract T61A.
  Cập nhật index sau merge; trace scores/selection/reason và redirect đầy đủ;
  origin evidence được union, không sửa text. Marker `BOOKRAG_V5_EXPERIMENT`.
- **Verify:** fake embedding/reranker/selector; test biên ngưỡng, tie, một candidate,
  NaN/score không hợp lệ, invalid LLM ID, provider error, cập nhật index, nhiều lần
  merge, bảo toàn provenance và không gộp sai type/document. Test lỗi trước code.
- **Depends:** T61A. **Files:** module ER, contract/test; không gọi mạng.

### T61C [x] — Runtime model, smoke và full extraction/ER có checkpoint

- **Tiến độ 12/09:** extraction độc lập đủ 1.513 Tree node, 4.128 entity mention,
  3.513 relation; ER run `a905a8c1afba79f1` đã tạo candidate 3.109 entity/
  3.513 relation. Full run có hash/lineage. **Kiểm xong 13/09:** local model smoke
  `MODEL_SMOKE_PASS` (embedding 1.024 chiều, reranker raw single logits),
  candidate manifest `LIVE_PINNED_MODELS`, 1.513 source unit và config/raw hash;
  full review/publication phía sau đã chạy trên đúng candidate này. Provider
  không cung cấp chi phí để tổng hợp; không suy diễn chi phí bằng 0.

- **Tiến độ 10/09:** live FPT được người thực hiện cho phép; smoke extraction v2
  đạt 6/6, full 1.513 node đang chạy/resume. Có journal config/request/response
  hash-bound, không ghi đè phản hồi và không bỏ node lỗi. Model local đang smoke;
  bổ sung SentencePiece sau lỗi tokenizer. Full suite trước sửa dependency:
  390 pass, mypy 92 file đạt; chưa đánh dấu runtime/full ER hoàn tất.

- **Acceptance:** đúng ba model đã chốt trong ADR-0023; revision/config được khóa;
  kiểm output dimension/truncation/normalization embedding và biến đổi score
  reranker, device/dtype/batch/context bằng smoke. Preflight không in key;
  explicit live opt-in, timeout/retry có giới hạn; resume cùng input/config/order.
  Smoke đạt trước full, mọi failure còn lại chặn hoàn tất. Đánh dấu model thay
  thế nếu không dùng cấu hình paper, không dùng lexical score giả làm reranker.
- **Verify:** provider fake/schema/failure/resume tests; smoke/full report có
  coverage, request/failure counts, config/model/input hashes và chi phí nếu có.
- **Depends:** T61B, cho phép runtime và ngân sách. **Files:** adapter/config/CLI
  mỏng/tests/README, chia lát tối đa khoảng năm file.
- **Nguồn cần tạo lại theo T61A:** extraction độc lập trên Tree v1.1 cho toàn bộ
  1.513 node, có description/origin và raw mention endpoints; không seed canonical
  v4 hoặc dùng disposition COVERED_BY_EXISTING_ENTITY để bỏ mention. Batch được
  phép nhưng phải giữ source unit, ordinal và hash response cho mỗi node.

### T61D [x] — Review và xuất Graph/Mapping v5 độc lập

- **Tiến độ 12/09:** second-pass FPT review 508/508 batch, 0 failure. Override
  `codex-human-review-proxy` hash-bound: 21 `PROVISION` xác nhận từ Tree và 56
  relation có endpoint concept bị bác. Reviewed candidate: 3.001 entity/2.780
  relation, 772 ownership gap. REGULATES proxy sample 58/60 = 96,67%; hai false
  positive được correction publisher loại khỏi output, không nới ngưỡng. Live
  ownership đang chạy; chưa có isolate closure, final publication hoặc duyệt
  độc lập của người thực hiện.

- **Kết quả 13/09:** ownership 772/772 review, 1.475/1.475 provision có đúng
  một owner. Isolate 626/626 case; vòng relation độc lập 439/439, proxy bác thêm
  42 cạnh yếu. Final isolate áp 101 repair, 513 retrieval-only, 12 invalid/
  duplicate. `data/processed/clean-graph-v5.json` và mapping/redirect/canonical/
  unresolved/manifest v5 `PUBLISHED_CLEAN`, 3.001 entity/3.651 relation; publisher
  bỏ 2 REGULATES false positive đã biết. Graph quality `PASS`, publication repeat
  cùng hash; 355 test, Ruff, mypy 85 file đạt. Review vẫn là human-proxy của
  Codex, chưa phải duyệt ngữ nghĩa độc lập của người thực hiện. 12 nhãn isolate
  `INVALID_OR_DUPLICATE` là cảnh báo từ vòng isolate, không tự bác entity đã được
  duyệt ở vòng trước; cần phán quyết độc lập trước khi coi v5 là bản ngữ nghĩa cuối.

- **Acceptance:** relation endpoint có lineage hoặc được LLM trích xuất lại;
  không tự nhân bản/vá cạnh từ v4. Review hash-bound; giữ gate ngữ nghĩa,
  REGULATES, ownership, isolate disposition. Graph/mapping/redirect/unresolved/
  manifest v5 đồng bộ; output cũ bất biến; không đánh dấu APPROVED tự động.
- **Verify:** exact quote/node, canonical page resolution, redirect không cycle/
  dangling, endpoint/type hợp lệ, mapping union đúng; xuất lại cùng input phải
  cùng hash; thiếu review/failure/output xung đột phải fail closed.
- **Depends:** T61C và final review. **Files:** publisher/tests/config/README/layout.

### T61E [x] — Kiểm chứng bộ v5 và paired development

- **Acceptance:** báo rõ artifact thật và review status; query-time model/index/
  reranker matched không đổi ngoài binding graph/mapping/redirect v5. Không dùng
  held-out để tune g/top-k; không tự đổi v5 thành baseline hoặc đánh dấu R2.
- **Verify:** `uv run pytest packages/rag_engine/tests packages/eval_harness/tests -q --basetemp=tmp/graph-v5-tests -p no:cacheprovider`;
  `uv run ruff check packages/rag_engine packages/eval_harness`;
  `uv run mypy packages/rag_engine/src packages/eval_harness/src`;
  graph audit và paired development repeat với manifest đã khóa.
- **Depends:** T61D. **Files:** config/report/status/README, giữ report v4.2.
- **Kết quả 13/09:** config `hierarchical-v5-matched.yaml` chỉ đổi binding
  graph/mapping/redirect; Standard v1.1, Tree v1.1, index, top-k và trọng số
  matched giữ nguyên. Hai pilot v5 cho cùng signature. Trên 16 grounded dev,
  Recall@5 v5 = 0,7500, Standard = 0,7708, v4.2 matched = 1,0000; 5 ca hồi quy.
  Comparison `REVIEW_REQUIRED`: hoàn tất kiểm chứng, **không** phê duyệt chuyển
  R2 mặc định sang v5 hoặc dùng held-out để tune.

## Phạm vi đánh giá hiện hành — 07/09/2026

Người thực hiện đã chốt **chỉ Tầng 2 và Tầng 3** của framework mục 4/5, theo
ADR-0021 và Specification v0.18.0. Các thay đổi acceptance dưới đây hiện thực hóa
yêu cầu này; không phải phê duyệt R2/B1, không đánh dấu metric đã triển khai.

| Nhóm metric | Contract/gold | Scorer | Run cuối |
|---|---|---|---|
| Route Macro-F1, Slot micro-F1; route/slot/clarification diagnostics | T58A | T50B | T54 |
| Recall@5; MRR@5 và retrieval diagnostics | T58 | T50A | T52, T54 |
| Citation/Reasoning/Conclusion Accuracy; Strict Answer Success | T58, T59A | T50C | T52, T53, T54 |
| Verifier F1; FAR/FRR; independent Repair Success Rate | T60 | T50D | T54 |

Không tạo metric/gold dataset nghiên cứu cho Tầng 1 hoặc metric tổng Tầng 4.
T57/T38/T49 vẫn kiểm nguồn, artifact và hành vi sản phẩm. Thứ tự làm metric:
T58 → T58A → T59 → T50A–T50D; T57 mở authoring sau phê duyệt R2, T59A khóa judge
trước final run. T60 tạo verifier challenge sau B1. Xem mẫu số/công thức/edge case
trong framework mục 4/5/9/10 và kế hoạch metric ở đầu `tasks/plan.md`.

## Điều chỉnh sau review 06/09/2026

Bỏ 9B/T44 theo yêu cầu và ADR-0020; còn hai adapter, bốn condition Base/SFT.
Deadline **20/11/2026 bao gồm cả báo cáo**. Lịch tuần ở `plan.md` và các bổ sung
T57–T59, T50A, T55A–T55C là đề xuất lịch sử, được cập nhật phạm vi metric ở trên;
chi tiết lịch/ngân sách/gate vẫn cần xác nhận, chưa phải task đã triển khai
hay checkpoint được duyệt. Acceptance metric được cập nhật theo phạm vi 07/09
ở trên; các đề xuất lịch/nguồn lực còn lại không tự thành phê duyệt.

Thứ tự ưu tiên: T57/T58/T59 → benchmark sau phê duyệt R2 hiện hành; xen kẽ
T31/T32/T36/T37, T39–T41 và T55A. Không đợi B1 mới làm runtime trên dev.

## Sửa lỗi review 06/09/2026 — ưu tiên trước benchmark

### F01 [x] — Thứ tự nguồn và citation scope

- **Acceptance:** đoạn kết Khoản/Điều nằm sau con đúng nguồn; resolver của Điều
  khớp aggregate text/trang; giữ khả năng resolve node Khoản/Điểm chính xác.
- **Verify:** parser/source/ranking regression tests, đối chiếu Điều 44/3626.
- **Depends:** review đã được người dùng cho phép sửa.
- **Files:** schema, segmentation, retrieval content/sources và test tương ứng; chia
  hai lát parser rồi consumer.

### F02 [x] — Evidence matching chính xác

- **Acceptance:** không tự tính descendant là đủ bằng chứng cho ancestor; coverage
  aggregate có khai báo; acceptable evidence chỉ ảnh hưởng relevance/MRR.
- **Verify:** metric fixtures tính tay: sibling sai, aggregate chứa đúng clause,
  nhiều required, acceptable không thay thế required recall.
- **Depends:** F01; **Files:** eval metric callers/contracts và focused tests.

### F03 [x] — Khóa artifact thực thi và báo cáo

- **Acceptance:** path mismatch Graph/Mapping/redirect/Tree/Standard config bị
  chặn trước index/encoder; README dùng đúng config. Kiểm hash nội dung/index
  đầy đủ là phần bổ sung T57, không phải kết quả F03 đã chứng minh.
- **Verify:** test mismatch Graph/Mapping/redirect/Tree/Standard config, không mạng.
- **Depends:** none; **Files:** hierarchical_pilot, README và test.

### F04 [x] — Sửa chọn lọc relation sai

- **Acceptance:** ba cạnh bị bác có ID/lý do/hash nguồn; mapping không còn cạnh đã bác;
  không xóa entity chỉ vì isolate và không tạo quan hệ mới bằng suy đoán.
- **Verify:** publication regression, schema/endpoint/mapping/hash checks.
- **Depends:** F01; **Files:** publication patch API, tests và review decision artifact.

### F05 [x] — Xuất bản sửa lỗi và kiểm tra tích hợp

- **Acceptance:** giữ mọi bản cũ; Tree/Graph/Mapping mới đồng bộ; index/pilot mới
  được kiểm tra trước khi coi là baseline hiện hành; không tái sử dụng metric cũ.
- **Verify:** full pytest/Ruff/Mypy; artifact validation; index/pilot offline.
- **Depends:** F01–F04; **Files:** config, report/manifest, README/status.

### Checkpoint sửa lỗi

- [x] Năm lỗi có test hồi quy và verification: 313 tests, Ruff/Mypy, quality PASS;
  index 164 Điều và paired pilot mới đã chạy bằng config v4.2.
- [x] Ghi rõ giới hạn: chưa phải full PDF/human semantic audit hoặc gold evaluation.

## Quy ước

- `[x]` chỉ khi acceptance và verification đều đạt.
- Mỗi task tối đa khoảng năm file và một phiên tập trung; job train dài là operation riêng.
- Mọi task áp dụng Definition of Done trong Specification.
- Task ID giữ ổn định nhưng thứ tự thực hiện theo ADR-0005; T15–T18 nằm sau T30.
- Development/SFT data không được overlap benchmark test đã khóa.
- Nội dung PDF/VLM/API là dữ liệu không tin cậy, không phải chỉ dẫn.

## Giai đoạn 0 — Phạm vi và nền tảng

### T01 [x] — Khóa mục tiêu và phương pháp

- **Acceptance:** tên đề tài mới, định nghĩa truy vấn retrieval+QA, corpus ba quy chế và phương pháp Adaptive Tree–Graph được xác nhận.
- **Verify:** đối chiếu intent với ADR-0001/0002.
- **Depends:** không.
- **Files:** intent, idea, ADR-0001, ADR-0002.

### T02 [x] — Đồng bộ Specification, plan và backlog

- **Acceptance:** Standard/Hierarchical/General, verifier và nhánh QLoRA xuất hiện
  nhất quán; dependency graph không cycle. Phạm vi model nay là 2B/4B theo ADR-0020.
- **Verify:** link check, stale-term scan và unique task-ID check.
- **Depends:** T01.
- **Files:** docs README, Specification, plan, todo.

### T03 [x] — Dọn quy ước repo

- **Acceptance:** root README/AGENTS đúng mục tiêu; `.gitignore` bỏ cache, `tmp/`,
  `*.egg-info/`; script cũ và placeholder chưa có implementation được loại bỏ.
- **Verify:** `git status --short --ignored`, link check và đối chiếu legacy script
  với public CLI/package hiện tại.
- **Depends:** T02.
- **Files:** `.gitignore`, `README.md`, `AGENTS.md`, repository layout/status.

### T04 [x] — Ghi baseline pipeline hiện có

- **Acceptance:** test/lint/type xanh; prepare report rõ completed/pending/failed; không gọi mạng khi thiếu cấu hình.
- **Verify:** 27 test; Ruff; mypy; CLI dry run `--no-render-vlm` vào `tmp/` và
  report hiện tại của ba document.
- **Depends:** T03.
- **Files:** chỉ test/config/report cần sửa sau khi tái hiện lỗi.

### Checkpoint F0

- [x] T01–T04 đạt Definition of Done và có checkpoint Git không chứa secret.
- [x] Người thực hiện đã cập nhật/duyệt Specification và plan trước khi triển khai mới.

## Giai đoạn 1 — Clean corpus và hierarchy tree

### T05 [x] — Clean-data schema và golden fixture

- **Acceptance:** schema có stable ID, `DOCUMENT_PART`, hierarchy, source/normalized
  text, canonical page/hash; fixture text/scan/support mapping hợp lệ.
- **Verify:** schema/golden tests pass và invalid provenance bị từ chối.
- **Depends:** T04.
- **Files:** schema module, fixture, expected output, tests.

### T05A [x] — Contract Qwen audit phát hiện ca đáng ngờ

- **Acceptance:** settings kiểm tra key/base/model trước network; Qwen chỉ trả finding
  `UNREVIEWED` có category/severity/confidence và evidence quote tồn tại trong context;
  output sai schema/evidence bị từ chối; không sửa clean node.
- **Verify:** test cấu hình, JSON mode, response lỗi/truncated và evidence hallucination
  bằng HTTP mock; unit test không gọi mạng.
- **Depends:** T05.
- **Files:** audit contract/provider, `.env.example`, tests và README.

### T06 [x] — Inventory và allowlist ba document

- **Acceptance:** đúng ba canonical + một support representation; role/hash/page/raw provenance đầy đủ; file lạ bị từ chối.
- **Verify:** corpus/inventory tests và manifest review.
- **Depends:** T05.
- **Files:** `corpus.py`, `inventory.py`, config và tests.

### T07 [x] — Page classification và extraction routing

- **Acceptance:** mọi trang là TEXT/SCAN/MIXED/FAILED, có reason/method; không route bằng filename heuristic.
- **Verify:** fixture classification tests và route manifest review.
- **Depends:** T06.
- **Files:** routing module, pipeline wiring, tests và fixture.

### T08 [x] — Text extraction và mapping 3626

- **Acceptance:** text extraction xác định; support page ánh xạ canonical page; anchor đầu/giữa/cuối đạt.
- **Verify:** mapping tests, idempotence test và manual page spot-check.
- **Depends:** T07.
- **Files:** extraction module, mapping config, tests và report.

### T09 [x] — VLM extraction cho trang scan

- **Acceptance:** cấu hình được validation trước network; output resumable; uncertain/truncated result vào review/failed.
- **Verify:** fake-client tests, one-page opt-in smoke sau khi được phép.
- **Depends:** T07.
- **Files:** VLM client/batch, prompt/config và tests.

### T10 [x] — Normalization bảo toàn nghĩa

- **Acceptance:** Unicode/whitespace/header-footer được chuẩn hóa idempotent; số/điều/khoản/điểm không đổi.
- **Verify:** golden normalization tests và diff sample trên cả ba document.
- **Depends:** T08, T09.
- **Files:** normalization module, config, tests và fixture.

### T11 [x] — Segmentation, stable ID và hierarchy tree

- **Acceptance:** Document→DocumentPart→Chapter→Section→Article→Clause→Point giữ
  parent/order/page bằng cạnh `CONTAINS`; mục lục không sinh node trùng;
  cycle/orphan/duplicate bị từ chối.
- **Verify:** golden tree tests và stable-ID rerun.
- **Depends:** T10.
- **Files:** segmentation/tree modules, tests và expected tree fixture.

### T12 [x] — Qwen audit, human review, publish clean dataset và quality gate

- **Acceptance:** đúng ba document, không duplicate 3626, không pending/failed; chạy
  deterministic validator trước Qwen audit; mọi finding/ca bắt buộc review đã được
  người thực hiện xử lý; report có per-node model, danh sách model của batch, prompt,
  review count và hash. Model rotation chỉ tiếp tục target chưa xử lý khi
  candidate/manifest/prompt không đổi. Không finding không tự động đổi node thành
  `REVIEWED`.
- **Verify:** publish hai lần tương đương; full data validation, fake-provider audit
  integration và manual stratified sample.
- **Depends:** T11.
- **Files:** publisher, validator, CLI và tests/report schema.
- **Kết quả 2026-08-22:** [x] parser/footer và 19 ranh giới `TREE_SCOPE`
  được kiểm chứng; [x] candidate 1.513 node validation đạt; [x] audit cuối
  bao phủ 1.513/1.513 target, tái dùng 1.371 report Qwen cho context không
  đổi, chuyển 136 context invalidated và 6 invalid model output vào review;
  [x] review ủy quyền minh bạch 311 node/132 finding; [x] publish
  `data/processed/clean-tree.json`; [x] quality report `PASSED`, test/lint/type-check đạt.

### Checkpoint F1

- [x] Clean dataset/tree được duyệt; node mẫu mở đúng canonical page.
- [x] Dataset/audit/review hash được khóa trong quality report trước index.

## Giai đoạn 2A — Retrieval contract

### T19 [x] — Retrieval contracts

- **Acceptance:** immutable `RetrievalRequest`, `Evidence`, trace và `Retriever`
  protocol không phụ thuộc backend.
- **Verify:** fake Standard/Hierarchical retriever cùng qua contract tests; mypy strict.
- **Depends:** T12.
- **Files:** contracts module, package config/init và tests.
- **Kết quả 2026-08-23:** [x] `RetrievalRequest`, `Evidence`, trace và
  `Retriever` bất biến, không phụ thuộc backend; [x] fake Standard/Hierarchical
  cùng qua contract tests; [x] mypy strict đạt.

## Giai đoạn 2B — Evaluation contract và development set nhỏ

### T13 [x] — Benchmark schema và leakage validator

- **Acceptance:** case có behavior/route/reference/evidence/citation/review; overlap development/SFT bị báo.
- **Verify:** schema tests và duplicate/near-duplicate fixtures.
- **Depends:** T12.
- **Files:** benchmark schema, validator, tests và manifest schema.
- **Kết quả 2026-08-23:** [x] schema typed cho behavior/route/evidence/citation/
  review; [x] exact và token-Jaccard near-duplicate leakage bị từ chối.

### T14 [x] — Development set và route rubric

- **Acceptance:** khoảng 20–30 câu có Standard/Hierarchical/General/Clarification/
  Abstention cases; không thuộc benchmark test và được phép dùng để tune.
- **Verify:** review toàn bộ set và route-rubric consistency check.
- **Depends:** T13.
- **Files:** development JSONL, manifest, rubric và validator config.
- **Kết quả 2026-08-23:** [x] 22 câu gồm 12 Standard, 4 Hierarchical, 2
  General, 2 Clarification, 2 Abstention; [x] mọi evidence node tồn tại trong
  Clean Tree; [x] manifest khóa SHA-256 dữ liệu và Clean Tree.

### Checkpoint D1

- [x] Evaluation schema/leakage validator đạt và development set nhỏ được review.
- [x] Development set tách khỏi benchmark test và SFT.

## Giai đoạn 2C — Standard RAG

### T20 [x] — Pilot chunking, embedding, sparse và reranker

- **Acceptance:** so sánh trên development set; chọn stack bằng quality/latency/complexity; không dùng benchmark.
- **Verify:** reproducible pilot report có config/hash và ADR quyết định.
- **Depends:** T14, T19.
- **Files:** pilot runner, configs, report và ADR.
- **Kết quả:** khóa `ARTICLE_ONLY` aggregate descendants, multilingual MiniLM +
  `Qdrant/bm25`, weighted RRF 1:10; Recall@5 0,7708 trên 16 grounded development
  cases. Token-overlap reranker bị loại vì không cải thiện; xem ADR-0008.

### T21 [x] — Index builder idempotent

- **Acceptance:** dense/sparse payload có tree path/page; chỉ ba document; rebuild không duplicate.
- **Verify:** temporary-index integration test hai lần và manifest count/hash.
- **Depends:** T20.
- **Files:** indexing module, CLI, config và integration test.
- **Kết quả:** `edu-law-rag build-index` dựng 164 dense/sparse point của đúng ba
  document; rebuild integration test giữ nguyên count/hash, manifest ghi đầy đủ
  clean Tree/config/content/model/dimension.

### T22 [x] — Standard retriever dense+lexical/RRF

- **Acceptance:** không graph expansion; trace rank/method/score; empty result xử lý đúng contract.
- **Verify:** fusion unit tests và direct development retrieval report.
- **Depends:** T21.
- **Files:** standard retriever, fusion utility, config và tests.
- **Kết quả:** retriever query hai named vector rồi weighted RRF, không graph
  expansion; Evidence có method/rank/score trace. Direct report đạt Recall@5
  0,7708 và MRR 0,4885.

### T23 [x] — Source resolver và citation metadata

- **Acceptance:** node ID phân giải document number/path/excerpt/canonical page; path tùy ý bị từ chối.
- **Verify:** resolver tests cho cả ba document và 3626 canonical mapping.
- **Depends:** T22.
- **Files:** source resolver, citation model, tests và fixture.
- **Kết quả:** resolver phân giải 1.513 node về document number/title/excerpt/trang
  canonical và từ chối path ngoài corpus; 3626 luôn mở bản scan canonical.

### Checkpoint R1

- [x] Standard RAG config được khóa làm đối chứng.
- [ ] Direct development cases lấy đúng node top-k và mở đúng source.

Trạng thái: source gate đạt; retrieval lấy được evidence đúng cho 13/16 grounded
case. Ba ca miss được giữ để đánh giá mức cải thiện của Hierarchical RAG.

## Giai đoạn 3 — Entity graph và Hierarchical RAG

### T24 [x] — Graph schema và serialization

- **Acceptance:** bốn entity `DOCUMENT`/`PROVISION`/`LEGAL_CONCEPT`/`COHORT_PERIOD`,
  năm relation `MAPPED_TO`/`DEFINED_IN`/`REFERS_TO`/`APPLIES_TO`/`SUPERSEDES`,
  supporting node, confidence/review; JSON version nạp được NetworkX.
- **Verify:** schema/round-trip/cycle-independent tests.
- **Depends:** T23.
- **Files:** graph contracts, serializer, tests và fixture.
- **Kết quả:** schema giới hạn đúng bốn entity/năm relation; evidence,
  confidence/review/model/prompt bắt buộc; candidate chỉ có extraction method
  `LLM`; JSON round-trip nạp được `NetworkX MultiDiGraph` kể cả graph có chu trình.

### T25 [x] — Entity extraction và alias normalization

- **Acceptance:** LLM sinh toàn bộ candidate thuộc bốn entity allowlist từ clean
  Tree; typed entity có canonical name/alias/evidence/model/prompt; mọi candidate
  bắt đầu `UNREVIEWED`; deterministic normalization không tự tạo entity mới.
- **Verify:** golden entity tests và manual sample review.
- **Depends:** T24.
- **Files:** entity extractor/normalizer, config, tests và fixture.
- **Kết quả 2026-08-24:** [x] adapter FPT/DeepSeek có typed settings/errors và fake
  HTTP tests; [x] prompt/schema/grounding validator; [x] dry-run sinh xác định 167
  context từ clean Tree; [x] live smoke prompt v3 đạt 5/5 context, 0 failure, 14
  candidate `UNREVIEWED`, đã kiểm tra loại entity và evidence; [x] full runner có
  checkpoint/retry hoàn tất 167/167 context, 0 failure; [x] hợp nhất xác định 1.033
  occurrence thành 860 candidate mà không tạo entity mới; [x] 1.034 evidence đều
  nguyên văn trong clean Tree và đủ 167 source context; [x] review mẫu toàn bộ ba
  `DOCUMENT` và tám `COHORT_PERIOD` phát hiện bốn false positive. Candidate vẫn
  `UNREVIEWED`; chỉ quyết định `APPROVED` ở review gate mới được dùng cho retrieval.

### T26 [x] — Relation extraction có evidence

- **Acceptance:** LLM sinh toàn bộ candidate thuộc năm relation allowlist; mỗi
  relation có model/prompt/confidence và supporting tree node nguyên văn; output
  sai schema/evidence bị từ chối và chỉ relation `APPROVED` được dùng retrieval.
- **Verify:** positive/negative relation tests và sample review.
- **Depends:** T25.
- **Files:** relation extractor, policy/config, tests và fixture.
- **Kết quả:** ADR-0010 khóa hướng/endpoint của năm relation và context theo từng
  Điều. Live smoke đạt 5/5; full runner checkpoint/retry đạt 167/167 context, 0
  failure. 923 occurrence được hợp nhất xác định thành 911 candidate `UNREVIEWED`
  (622 `MAPPED_TO`, 215 `DEFINED_IN`, 62 `REFERS_TO`, 10 `APPLIES_TO`, 2
  `SUPERSEDES`). Mọi endpoint/evidence đều qua allowlist và kiểm tra quote nguyên văn.
  Review phân tầng 39 candidate chấp nhận 35, loại 4 false positive; artifact vẫn
  chưa được tự động `APPROVED` và chưa được dùng cho retrieval.

### T27 [x] — Entity–tree mapping và graph build manifest

- **Acceptance:** retrieval entity/relation map về tree evidence; graph hash ổn định; unresolved report đầy đủ.
- **Verify:** mapping/round-trip tests và rebuild hash check.
- **Depends:** T26.
- **Files:** mapper, graph builder, tests và manifest/report.
- **Kết quả:** ADR-0011 khóa review gate hai lớp. Proposal v3 hoàn tất 104/104
  batch, 0 failure và phủ đủ 1.771 candidate; 66 override của
  `codex-human-review-proxy` được khóa bằng hash proposal. Final review chấp nhận
  854/860 entity và 869/911 relation. Builder chỉ publish `APPROVED`, kiểm hash,
  evidence và endpoint; clean graph có 854 node/869 edge, đúng ba document, không
  dangling endpoint và nạp được bằng NetworkX. Mapping có 854 entity/869 relation;
  unresolved report giữ 6 entity/42 relation bị loại. Bốn artifact rebuild ổn định;
  SHA-256 clean graph là `8727f4a03133cba7fd1e90bcd57eaf36804dc41208ee67ed6b92bcaf65f9fd95`.

### T28 [x] — Graph traversal allowlist/hop limit

- **Acceptance:** traversal bỏ unresolved/rejected, tối đa hop/node config, giữ explanation trace.
- **Verify:** adversarial graph tests cho cycle, fan-out và rejected edge.
- **Depends:** T27.
- **Files:** traversal module, config, tests và fixture.
- **Kết quả:** `GraphTraverser` dùng BFS xác định trên clean graph, chỉ đi qua
  entity/relation `APPROVED` thuộc allowlist. Config v1 duyệt hai chiều, mặc định
  1 hop/20 node; schema hard-cap 2 hop/20 node và tính cả seed. Mỗi hit giữ path
  relation ID/type, hướng, hop và supporting node; fan-out bị cắt có `NODE_LIMIT`.
  Fixture đối kháng xác nhận cycle không lặp, rejected edge/entity và relation ngoài
  allowlist không lọt qua, fan-out được cắt xác định. Smoke trên ba document có bậc
  lớn nhất đều dừng đúng 20 entity/1 hop và không gọi LLM API.

### T29 [x] — Tree expansion và Hierarchical retriever

- **Acceptance:** parent/children/siblings suy từ cây và referenced nodes suy từ
  `REFERS_TO`, tất cả có limit; hợp nhất hybrid candidates; final Evidence contract.
- **Verify:** operator tests và integration retrieval trên structural fixtures.
- **Depends:** T22, T28.
- **Files:** expansion module, hierarchical retriever, config và tests.
- **Kết quả:** `TreeExpander` suy bốn operator có hard limit; referenced node chỉ
  qua `REFERS_TO` đã duyệt. `HierarchicalRetriever` phân giải entity có kiểu, giữ
  seed priority, ánh xạ traversal về article aggregate, hợp nhất Standard/Graph/
  Tree bằng weighted RRF + token-overlap và sắp context cuối theo cấu trúc. Trace
  giữ entity/relation/mapping/operator cùng trạng thái giới hạn; child/parent chiếu
  về chính article nguồn bị loại để không tự cộng điểm.

### T30 [x] — Hierarchical pilot fail-fast

- **Acceptance:** Standard–Hierarchical report trên development set có retrieval/citation trace và error categories.
- **Verify:** rerun cùng config/hash cho kết quả tương đương; human review sample.
- **Depends:** T29.
- **Files:** pilot runner/config, paired report và review note.
- **Kết quả:** paired report trên 16 grounded development case đạt Standard/
  Hierarchical Recall@5 `0,7708/1,0000`, relevance MRR `0,4885/0,7417`; cứu 5 ca,
  0 regression. Runner fail-closed với split khác `DEVELOPMENT`, tách relevance MRR
  khỏi structural-context MRR, khóa config/index/implementation hash và giữ chữ ký
  retrieval ổn định qua hai lần chạy. Review mẫu proxy đã chấp nhận tại
  `docs/status/r2-pilot-review.md`.

### Checkpoint R2

- [x] Mọi hierarchical evidence có supporting tree node và bounded trace.
- [x] Người thực hiện duyệt pilot trước khi khóa graph/route config.

## Giai đoạn 3A — Cải thiện chất lượng Tree–Graph v4 (đã hoàn tất kỹ thuật)

Không bắt đầu các task dưới đây trước Checkpoint GQ0. Clean Tree không được sửa chỉ
để tăng connectivity; mọi thay đổi graph làm mất hiệu lực R2-v1 và phải khóa lại
R2-v2 trước khi biên soạn benchmark.

### T30A [x] — Quality audit tái lập cho Tree, Graph và mapping

- **Acceptance:** report phân biệt Tree orphan/isolate, Graph degree-0, semantic
  isolate khi bỏ structural edge, mapping dangling và alias collision; khóa input
  hash cùng baseline 1.513 Tree node/854 entity/869 relation.
- **Verify:** unit test fixture lỗi có chủ đích; CLI chạy hai lần cho cùng JSON/hash;
  test/lint/type-check package `rag_engine` đạt.
- **Depends:** T30 và phê duyệt Checkpoint GQ0.
- **Files:** quality-audit module, CLI wiring, tests và report schema/artifact.
- **Estimated scope:** M.

### T30B [x] — ADR và contract ontology/layer Graph v2

- **Acceptance:** ADR/spec khóa `REGULATES`, entity canonical redirect,
  `RETRIEVAL_ONLY` và provenance ảo `SUPPORTED_BY`; định nghĩa rõ cạnh nào được
  traversal và cạnh nào bị loại khỏi semantic metrics.
- **Verify:** schema/endpoint-direction tests được viết trước implementation; docs
  không mâu thuẫn ADR-0003/0007/0010/0012 và ghi rõ R2-v1 bị invalidated.
- **Depends:** T30A.
- **Files:** ADR mới, Specification, graph contract tests và task/status docs.
- **Estimated scope:** M.

### T30C [x] — Candidate entity-resolution và alias-collision review

- **Acceptance:** tạo candidate merge/keep/suppress-alias cho duplicate chính xác,
  near-duplicate và 248 phrase collision; LLM chỉ đề xuất, không tự publish và mỗi
  quyết định giữ evidence/canonical IDs nguồn.
- **Verify:** fake-provider/schema/coverage tests; full proposal phủ đúng candidate
  manifest, không gọi mạng trong unit test.
- **Depends:** T30B.
- **Files:** entity-resolution contracts/runner, prompt/config, tests và manifest.
- **Estimated scope:** M.

### T30D [x] — Publish canonical entity set và resolver-safe aliases

- **Acceptance:** chỉ merge entity thật sự đồng nghĩa vào một existing canonical
  ID, xuất redirect map và gộp evidence; alias mơ hồ không còn chọn một entity chỉ
  do thứ tự/entity ID.
- **Verify:** deterministic rebuild/hash; adversarial resolver tests cho năm/văn
  bản/điều-khoản và các cụm “học lực”, “GPA”, “chương trình đào tạo”.
- **Depends:** T30C.
- **Files:** canonical publisher/redirect model, resolver policy, tests và artifact.
- **Estimated scope:** M.

### Checkpoint GQ1 — Identity gate

- [x] Merge/keep/suppress-alias sample có evidence và lý do kiểm tra được.
- [x] Không merge quy định khác thế hệ chỉ vì tên gần giống.
- [x] Ba entity document cũ bị gán nhầm `PROVISION` được reject hoặc chuẩn hóa đúng.

### T30E [x] — LLM relation extraction v2 có `REGULATES`

- **Acceptance:** LLM sinh lại toàn bộ candidate thuộc sáu relation từ canonical
  entity set; `REGULATES` chỉ chấp nhận normative effect trực tiếp và evidence đủ
  dài; rule không tự tạo cạnh hay vá sáu `MAPPED_TO` thiếu.
- **Verify:** positive/negative policy tests, fake provider, live smoke opt-in rồi
  resumable full run 167/167 context khi cấu hình API hợp lệ.
- **Depends:** T30D.
- **Files:** relation schema/prompt/policy, runner config, tests và candidate report.
- **Estimated scope:** M.
- **Kết quả 2026-08-27:** live smoke v6 đạt 5/5; full report hoàn tất 167/167,
  0 failure sau checkpoint/retry. Retry runner cô lập lỗi request theo context để
  không chặn các failure phía sau, còn rate-limit vẫn dừng batch. Hợp nhất xác định
  1.192 occurrence thành 1.183 candidate duy nhất, gồm 621 `MAPPED_TO`, 91
  `DEFINED_IN`, 53 `REFERS_TO`, 5 `APPLIES_TO`, 2 `SUPERSEDES` và 411 `REGULATES`.
  Artifact có 0 self-loop, 0 dangling endpoint, 0 evidence sai/thiếu; toàn bộ vẫn
  là `LLM`/`UNREVIEWED` và phải qua T30F trước khi dùng cho retrieval.

### T30F [x] — Review gate và publish Clean Graph v2

- **Acceptance:** LLM vòng hai tạo proposal, reviewer proxy quyết định cuối; graph
  v2 không dangling/self-loop, mapping phủ 100%, mọi isolate được gán nguyên nhân
  `SEMANTIC_CONNECTED`/`RETRIEVAL_ONLY`/`MERGED`/`REJECTED`.
- **Verify:** precision review phân tầng `REGULATES` tối thiểu 95%; rebuild graph,
  mapping, unresolved, redirect và manifest giữ nguyên byte/hash.
- **Depends:** T30E.
- **Files:** review policy/overrides, graph builder, tests và processed artifacts.
- **Estimated scope:** M.
- **Kết quả 2026-08-27:** second-pass review hoàn tất 79/79 batch, 0 failure sau
  checkpoint/retry và phủ đúng 1.183 relation candidate. Reviewer proxy áp dụng 35
  override có evidence/lý do (6 `DEFINED_IN`, 1 `MAPPED_TO`, 28 `REGULATES`), giữ
  12 relation bị loại. Precision sample `REGULATES` phân tầng đạt 60/60 = 100%, vượt
  gate 95%. Clean Graph v2 có 839 entity, 1.171 relation (400 `REGULATES`), 0
  dangling/self-loop; mapping phủ 100%; participation gồm 514
  `SEMANTIC_CONNECTED`, 325 `RETRIEVAL_ONLY`, cùng 12 `MERGED` và 3 `REJECTED` từ
  identity gate. Audit PASS và rebuild giữ nguyên byte/hash của Tree, Graph,
  mapping, unresolved, manifest, canonical và redirect.

### Checkpoint GQ2 — Graph publication gate

- [x] Clean Tree vẫn đúng ba component, 0 orphan/cycle/isolate và hash chỉ đổi nếu
  có lỗi evidence được phê duyệt riêng.
- [x] Graph/mapping v2 không dangling; isolate semantic có classification rõ.
- [x] Không dùng `MENTIONED_IN`, co-occurrence hoặc similarity edge để làm đẹp số.

### T30F-R [x] — Closed-coverage repair và publish Clean Graph v3

- **Acceptance:** LLM xử lý toàn bộ provision thiếu ownership và concept full-isolate,
  trả đúng một disposition/target; không bịa endpoint; second-pass review trước khi
  chỉ cộng relation được duyệt vào Graph v2.
- **Verify:** 30/30 context, 0 failure; mỗi active `PROVISION` có đúng một
  `MAPPED_TO` cùng document; audit Graph/mapping/manifest v3 đạt `PASS`.
- **Depends:** T30F.
- **Files:** ADR-0014, relation repair config/report/candidate/review, Graph v3,
  mapping/disposition/unresolved/quality report và tests.
- **Kết quả 2026-08-27:** extraction đạt 30/30, gồm 10 `PROPOSED_RELATION`, 18
  `NO_VALID_RELATION`, 2 `ENTITY_REVIEW`. Review vòng hai duyệt 8/11 relation, bác
  3. Graph v3 có 839 entity/1.179 relation, ownership 624/624; full isolate giảm
  22→17, component hai node được nối vào giant component 822/839 (98,0%). Không
  thêm mention/co-occurrence/similarity edge và quality audit đạt `PASS`.

### T30G [x] — Traversal và entity resolver cho Graph v4 final

- **Acceptance:** traversal cho phép `REGULATES` với hop/node bound; seed
  `RETRIEVAL_ONLY` chỉ ánh xạ evidence Tree, không mở rộng qua cạnh cấu trúc; resolver
  ghi trace ambiguity thay vì tie-break âm thầm.
- **Verify:** adversarial tests cho collision, fan-out, direction và provenance;
  integration retrieval không nhận rejected/redirected endpoint.
- **Depends:** T30F.
- **Files:** traversal/resolver, config v2, integration tests và redirect loader.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** traversal v4 chỉ đi qua semantic relation đã duyệt,
  loại `MAPPED_TO` khỏi semantic expansion và không mở rộng seed
  `JUSTIFIED_RETRIEVAL_ONLY`. Resolver dùng redirect v4, ghi ambiguity trace và
  bổ sung heading rút gọn cho `PROVISION`; integration pilot không nhận endpoint
  rejected/redirected.

### T30H [x] — Trực quan hóa Graph nhiều lớp và quality report v3

- **Acceptance:** HTML bật/tắt semantic/structural/grounding layer, hiển thị
  `RETRIEVAL_ONLY` và redirect; report tách component/isolate/degree theo lớp và
  không tính `SUPPORTED_BY` vào semantic convergence.
- **Verify:** deterministic report tests và manual open/search ba ví dụ “Kiểm tra
  đánh giá bộ phận”, “kinh phí khoán chi”, “Phụ lục văn bằng”.
- **Depends:** T30F.
- **Files:** visualization module, CLI, tests và HTML/report artifact.
- **Estimated scope:** M.
- **Kết quả 2026-08-27:** HTML v3 chuyển được `FULL`/`SEMANTIC`/`GROUNDING`, hiển
  thị `RETRIEVAL_ONLY`, redirect, Tree node và cạnh ảo `PARENT_OF`/`SUPPORTED_BY`.
  Report lần lượt ghi Full `839 node/1.179 cạnh/17 isolate`, Semantic `839/555/320`
  và Grounding `2.352/3.713/0`; 2.534 cạnh ảo chỉ xuất hiện trong Grounding. Mở
  bằng Chrome headless không có console warning/error; ba cụm kiểm tra đều tìm
  thấy lần lượt 2/1/1 node.

### T30I [x] — Paired pilot và khóa kỹ thuật Checkpoint R2-v2

- **Acceptance:** so sánh Graph/Retrieval v1–v2 trên development set, báo relation
  contribution, Recall@5/MRR, regression và ambiguity; không đọc/tune bằng benchmark.
- **Verify:** hai lần chạy cùng input giữ result signature; review sample và lock
  manifest khóa Tree/Graph/mapping/redirect/config/implementation hash.
- **Depends:** T30G, T30H.
- **Files:** pilot runner/config, paired report, review note và R2-v2 lock.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** hai lần chạy Graph v4 final giữ result signature
  `66d102df…`; Hierarchical Recall@5 đạt `1,0000`, MRR `0,6406`, cứu 5 ca Standard
  bỏ lỡ và không có regression top-5. So với R2-v1, Recall@5 không đổi, không có
  case regression; MRR giảm `0,1010` đã được giải thích do catalog giàu hơn đưa
  thêm evidence hợp lệ lên trước required node. Lock v2 đã khóa toàn bộ artifact,
  config, implementation và review với trạng thái `READY_FOR_USER_APPROVAL`.

### T30J [x] — Contract và batch Entity Extraction v4

- **Acceptance:** hai pass `PROVISION`/`CONCEPT`; context chia theo target node nhỏ;
  mỗi target có đúng một closed disposition; không còn trần tám entity/Điều.
- **Verify:** test RED/GREEN cho split Điều dài, exact disposition coverage,
  evidence ngoài target/context và output bỏ sót target.
- **Depends:** T30H và phê duyệt ADR-0015.
- **Files:** ADR-0015, entity extraction/batch v4, config, CLI và tests.
- **Estimated scope:** M.

### T30K [x] — Live Entity Extraction v4 và canonical review

- **Trạng thái 28/08/2026:** full DeepSeek-V4-Flash đạt 406/406 sau retry/split
  repair; tạo 945 candidate và đủ 2.950 target-pass disposition. Semantic review
  duyệt 942 candidate, bác 3 candidate. Review disposition khóa đủ 20/20 ca còn
  mở: 11 `COVERED_BY_ENTITY`, 9 `NO_ENTITY_REQUIRED`, 0 `REEXTRACTION_REQUIRED`.
  Identity source cuối có 1.694 entity, giữ 823/839 entity v2 và retire 16 entity.
  Identity review đạt 241/241 case (235 case tái sử dụng an toàn, 6 live call),
  final review dùng 8 override để phá redirect cycle. Publisher xác định tạo
  `canonical-entities-v4.json` gồm 1.667 entity và `entity-redirects-v4.json`
  gồm 27 redirect; `unresolvedDispositionCount = 0`. T30K hoàn tất và T30L đã mở.

- **Acceptance:** DeepSeek smoke đạt trước full run; mọi context thành công hoặc
  retry rõ ràng; candidate `UNREVIEWED` qua identity/semantic review trước publish.
- **Verify:** exact target disposition coverage, evidence nguyên văn, hash/rebuild
  xác định và không còn target bị bỏ qua do output budget.
- **Depends:** T30J.
- **Files:** report/candidate/disposition, review/final canonical/redirect artifact.
- **Estimated scope:** M.

### T30L [x] — Relation v4 và full rebuild Clean Graph/Mapping v4

- **Kết quả 2026-08-30:** batch reference/workload-aware đạt 405/405, 0 failure;
  hợp nhất 2.406 candidate. Second-pass review duyệt 2.388 và bác 18 relation;
  precision sample phân tầng đạt 60/60 = 100%. Build xác định tạo 1.667 entity,
  2.388 relation trước repair; không dangling/self-loop và Graph/Mapping cùng
  canonical catalog v4.

- **Acceptance:** trích xuất/review lại sáu relation trên canonical entity v4;
  Graph v4 không dangling/self-loop; mapping v4 phủ 100% entity/relation.
- **Verify:** smoke/full/retry, second-pass review, precision sample tối thiểu 95%
  và deterministic build hash.
- **Depends:** T30K.
- **Files:** relation/review config và artifact, Graph/Mapping/manifest v4, tests.
- **Estimated scope:** M.

### T30M [x] — Selective isolate audit và publication gate v4

- **Acceptance:** mỗi full/semantic isolate thuộc đúng một disposition trong ADR-0015;
  repair chỉ dành cho `MISSING_ENTITY_ENDPOINT`/`MISSED_RELATION`;
  `unclassifiedIsolateCount = 0`.
- **Verify:** adversarial audit tests, quality report/visualization v4 và paired
  retrieval pilot so với Graph v3.
- **Depends:** T30L.
- **Files:** isolate audit/repair/review, quality/topology reports và R2 lock.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** audit phân loại đủ 399 case thành 178
  `MISSED_RELATION` và 221 `JUSTIFIED_RETRIEVAL_ONLY`, không còn case chưa phân
  loại hoặc thiếu endpoint. Repair relation và ownership review bổ sung 178 cạnh
  semantic cùng 10 `MAPPED_TO` đã duyệt. Graph final có 1.667 entity/2.576
  relation, mapping phủ 1.250/1.250 `PROVISION`, còn 7 full isolate đều có lý do
  retrieval-only; quality `PASS`, giant component đạt 99,58%.

### T30N [x] — Tái phân xử bảy full isolate và publish Graph v4.1

- **Acceptance:** cleanup plan phủ đúng 7/7 full isolate bằng `KEEP`, `MERGE`,
  `RETIRE_NOISE` hoặc `ADD_APPROVED_RELATION`; relation repair chỉ được publish sau
  LLM extraction và second-pass review; Graph/Mapping/redirect sinh đồng bộ.
- **Verify:** contract/hash tests, quality/topology/visualization v4.1, paired pilot hai
  lần và so sánh không regression với Graph v4.
- **Depends:** T30M và ADR-0017.
- **Files:** selective relation batch/review, cleanup plan/publisher, Graph/Mapping/
  redirect/manifest v4.1, report và retrieval config v4.1.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** LLM đề xuất 2 relation; second-pass review duyệt
  `REGULATES` cho “Tín chỉ không đạt” và bác `DEFINED_IN` cho “hình thức đào tạo”.
  Publication giữ 3 retrieval-only, gộp 1, retire 2 và thêm 1 relation. Graph v4.1 có
  1.664 entity/2.577 relation, 3 full isolate, 209 semantic isolate; quality `PASS`,
  giant component 99,82%. Hai pilot có cùng signature, Recall@5 `1,0000`, 0 regression.

### Checkpoint R2-v2 (lịch sử v4.1; bộ v4.2 cần T57)

- [x] Không regression không giải thích trên development set.
- [x] Relation/provenance trace có thể giải thích trước hội đồng.
- [ ] Phê duyệt bộ hiện hành trước T15–T18; không dùng lock lịch sử v4.1 cho v4.2.

### T56 [x] — Tổ chức lại `rag_engine` theo capability

- **Acceptance:** source/test được chia thành `providers`, `retrieval`, `graph` và
  `cli`; Graph v4/v4.1 là implementation canonical; không còn module/command entity
  v1 hoặc publisher v1–v3; public retrieval API và `edu-law-rag` entry point hoạt động.
- **Bất biến:** không sửa/xóa artifact trong `data/processed`; SHA-256 Clean Tree,
  Graph v4.1, mapping v4.1 và redirect v4.1 giữ nguyên.
- **Verify:** toàn bộ pytest, Ruff, mypy và CLI help; zero-reference module cũ; paired
  pilot giữ nguyên evidence/metric theo case, signature mới ổn định qua hai lần chạy,
  rồi cập nhật `implementationSha256` và `resultSignatureSha256` của R2-v2.
- **Depends:** T30N và ADR-0018.
- **Files:** `packages/rag_engine/`, consumer trong `eval_harness`, docs/tasks và R2 lock.

## Giai đoạn 3B — Biên soạn và khóa benchmark v1

### T15 [ ] — Benchmark batch direct

- **Acceptance:** 45 direct cases mục tiêu được đối chiếu canonical source và gán
  required/acceptable nodes; không thay retrieval/graph config đã khóa ở R2.
- **Verify:** batch validator và manual source review 100%.
- **Depends:** T58, T58A, T59, T57 (gồm phê duyệt R2 bộ hiện hành).
- **Files:** một JSONL batch, review note và validation report.

### T16 [ ] — Benchmark batch structural/temporal

- **Acceptance:** 40 structural + 15 applicability/temporal cases mục tiêu có
  route/evidence rubric; không thay retrieval/graph config đã khóa ở R2.
- **Verify:** batch validator và source review; không yêu cầu tài liệu ngoài corpus.
- **Depends:** T58, T58A, T59, T57 (gồm phê duyệt R2 bộ hiện hành).
- **Files:** tối đa một batch nhỏ mỗi phiên, review note/report.

### T17 [ ] — Benchmark batch citation/edge/general

- **Acceptance:** 30 evidence/citation, 10 clarification, 5 general và 5
  insufficient-evidence cases mục tiêu; không tune bằng output benchmark.
- **Verify:** behavior/citation rubric review; General cases không yêu cầu citation.
- **Depends:** T58, T58A, T59, T57 (gồm phê duyệt R2 bộ hiện hành).
- **Files:** chia batch nhỏ, mỗi phiên tối đa năm file.

### T18 [ ] — Merge, review và khóa benchmark v1

- **Acceptance:** khoảng 150 cases đúng sampling plan, không pending, có
  manifest/hash; test-only read-only policy và tham chiếu config hash đã khóa tại R2.
- **Gold gate:** 45/40/15/30/10/5/5 là primary strata loại trừ nhau, tổng 150;
  secondary tags được phép chồng lấn. 130 grounded + 20 behavior; toàn bộ case có
  người review nguồn/rubric và audit danh tính/thời điểm. LLM sinh chỉ candidate/
  silver; không gắn nhãn human review cho assistant/proxy. Tách 22 dev và SFT cả
  duplicate lẫn paraphrase; lưu provenance câu hỏi và phương pháp kiểm leakage.
- **Metric readiness:** 130 grounded có reference/quote/groups; 135 route labels
  (130 grounded + 5 general), semantic annotation đầy đủ có missing/empty state.
  Expected behavior chỉ chọn tập chấm/QA, không yêu cầu Behavior/E2E Accuracy.
  Verifier challenge T60 khóa riêng, không cộng vào số lượng 150.
- **Verify:** full validator, leakage check và review summary.
- **Depends:** T15–T17.
- **Files:** merged JSONL, manifest, review report và lock metadata.

### Checkpoint B1

- [ ] Benchmark v1 được khóa và tách khỏi development/SFT.
- [ ] Không final evaluation nào chạy trước checkpoint này.

## Giai đoạn 4 — Adaptive workflow

**Hoàn thành triển khai 2026-09-14:** T31–T38 đã có typed contract, các agent,
retrieval wiring, verifier hai tầng, bounded repair và fake-provider tests.
Runtime mặc định Standard v1.1/Graph v4.2; không đổi sang v5 và không chạy QLoRA.
FPT smoke đạt; route development report sau sửa parse/policy từng đạt 18/18
(Standard 12/12, Hierarchical 4/4, General 2/2; 4 case không có expected route
được bỏ qua). ADR-0026 đã thay policy cho câu không mốc nên report đó chỉ còn là
artifact lịch sử, chờ T58A rà lại nhãn; đây không phải benchmark held-out.
Semantic slot values trong trace là dự đoán LLM; T58A/T50B chấm độc lập sau.

### T31 [x] — LLM provider adapter và fake provider

- **Tiến độ 2026-09-14:** có async provider protocol, adapter đưa client đồng bộ
  ra worker thread, fake scripted response/lỗi, settings workflow tách khỏi model
  Graph và timeout/invalid-JSON error riêng. Model query-time tạm thời đã chọn
  `DeepSeek-V4-Flash` (ADR-0024); live smoke FPT 2026-09-14 đạt.
  Verification cuối ghi trong `docs/status/current.md`.

- **Acceptance:** settings validate key/base/model trước network; timeout/rate-limit/invalid output có typed error; log không secret.
- **Verify:** provider contract tests; live smoke opt-in riêng.
- **Depends:** T19.
- **Files:** provider protocol/adapter, settings và tests.
- **Nền tảng tái sử dụng:** FPT OpenAI-compatible adapter phục vụ T25–T26 đã đáp ứng
  validation/timeout/429/invalid-envelope bằng fake provider; T31 bổ sung async
  workflow adapter, fake và smoke riêng.

### T32 [x] — Workflow state và response unions

- **Acceptance:** typed state có question/context/route/evidence/answer/citations/verification/repair count; public union ổn định.
- **Verify:** schema/state transition tests và serialization round-trip.
- **Depends:** T31.
- **Files:** state model, public responses, tests và API contract doc.

### T33 [x] — Clarification Agent

- **Acceptance:** hỏi chủ thể/chương trình/văn bản/khóa/giai đoạn chỉ khi thông
  tin thiếu có thể đổi kết luận; không mặc định luôn hỏi năm. Khi hỏi không sinh
  final legal answer; có test cho cả ambiguity theo thời gian và không theo thời gian.
- **Eval trace:** xuất `clarificationRequired`, missing slots và semantic slot
  values theo closed schema T58A; không tự suy slot từ gold answer hoặc mặc định
  năm hiện tại. Nhãn không cần hỏi cũng được kiểm để phát hiện hỏi thừa.
- **Verify:** rule/structured-output tests trên development cases bằng fake provider.
- **Depends:** T14, T32.
- **Files:** clarification node, prompt/policy, tests và fixtures.

### T34 [x] — Routing Agent

- **Acceptance:** trả Standard/Hierarchical/General + confidence/reason; low-confidence in-scope fallback Hierarchical.
- **Eval contract:** trace đủ predicted route/normalized slots để T50B chấm;
  không thêm route mới hay dùng route gold/best-of-test để quyết định runtime.
- **Verify:** route confusion report trên development set; invalid output fallback tests.
- **Depends:** T30, T32, T33.
- **Files:** router node, prompt/policy/config và tests.

### T35 [x] — General LLM Agent

- **Acceptance:** không retrieval/context/citation; `GENERAL_KNOWLEDGE`, notice bắt buộc; provider errors có cấu trúc.
- **Verify:** tests chứng minh retriever không được gọi và citations luôn rỗng.
- **Depends:** T31, T34.
- **Files:** general node, response mapper, prompt và tests.

### T36 [x] — Grounded answer generator

- **Acceptance:** chỉ nhận evidence cuối; material claim gắn citation ID đúng
  Điều/Khoản/Điểm. Citation con của aggregate phải thuộc `coveredNodeIds` thực sự,
  resolve đúng quote/trang, không suy ra coverage từ prefix. Cấm instruction trong
  source điều khiển workflow; output truncated/invalid citation fail closed.
- **Verify:** fake-provider tests Standard/Hierarchical/comparative answer.
- **Depends:** T23, T29, T31.
- **Files:** generator node, prompt, schema và tests.

### T37 [x] — Citation/applicability verifier và repair policy

- **Acceptance:** kiểm support/existence/completeness/granularity/applicability;
  tách deterministic ID/coverage check khỏi semantic support judgment. Citation
  tồn tại nhưng không hỗ trợ claim phải bị phát hiện; repair một lần, lỗi còn lại
  thì abstain. Không báo deterministic PASS là entailment đã được chứng minh.
- **Eval trace:** giữ answer/context trước verifier, quyết định đầu tiên, repair
  eligibility/attempt và output sau repair; không overwrite output gốc. Gold
  validity và repair-success evaluation do T50D/T60 đối chiếu độc lập, không lấy
  verifier tự PASS làm nhãn chuẩn.
- **Verify:** adversarial citation tests, insufficient-evidence và repair-count tests.
- **Depends:** T36.
- **Files:** verifier, repair/abstention policy, tests và fixtures.

### T38 [x] — Compile và integration-test bounded workflow

- **Acceptance:** năm hành vi Standard/Hierarchical/General/Clarification/Abstention đi đúng edge; không loop quá limit.
- **Verify:** full fake-provider workflow suite và trace snapshot.
- **Depends:** T33–T37.
- **Files:** workflow compiler, service wiring, integration tests và fixture.

### Checkpoint A1

- [x] General không citation; in-scope thiếu evidence không qua General.
- [x] Workflow có typed trace, bounded loop và test xác định.

### T34A [x] — Sửa phân tích phạm vi quy chế và routing dự phòng hai retriever

- **Kết quả 16/09:** thêm question-scope deterministic, document-filtered retrieval,
  strategy `BOTH` + RRF/dedup/budget, và gate citation phủ mọi document trong
  multi-scope. UI trace hiển thị strategy. Smoke live: câu 2011 chỉ dẫn 2010;
  câu không mốc dẫn đủ 2010/2014/2022. Route development cũ không được tái dùng
  cho đến khi T58A rà nhãn theo ADR-0026.
- **Verification:** 529 pytest; Ruff, mypy 119 source, frontend unit/lint/typecheck/
  build và 12 Chromium E2E đều đạt. Còn cảnh báo deprecation FastAPI TestClient
  và cảnh báo pooling FastEmbed đã biết, không bị che.

- **Báo lỗi 16/09:** "tôi học năm 2011 thì điểm nào được học cải thiện?" bị hỏi
  chương trình/trường dù corpus đã khóa; câu không nêu thời gian bị ép hỏi khóa
  thay vì đối chiếu ba quy chế.
- **Acceptance:** mốc 2011 lịch sử chọn 2010 nhưng không tự biến năm học thành
  năm tuyển sinh; cohort/tuyển sinh rõ ràng dùng đúng văn bản; không có mốc và
  không chỉ đích danh văn bản thì lấy nguồn từ cả ba, trả lời có điều kiện.
  Chỉ hỏi sự kiện cá nhân thật sự bắt buộc; không yêu cầu người dùng cung cấp
  "quy định của trường" đã có trong corpus. Standard cho một văn bản/ngữ cảnh,
  Hierarchical cho liên văn bản/nhiều Điều; confidence thấp in-scope lấy cả
  Standard lẫn Hierarchical, hợp nhất evidence một lần trong ngân sách cố định,
  không có route thứ tư/General fallback. Nếu thiếu nguồn thì abstain.
- **Verify:** RED/GREEN cho lỗi 2011 và không mốc, tests scope/cohort/ngoại lệ,
  retrieval filter/dedup/budget/low confidence/General, fake-provider API test,
  full pytest/Ruff/mypy và browser E2E; live smoke FPT chỉ dùng khi cấu hình
  hợp lệ và người vận hành đã cho phép.
- **Depends:** T31–T38, T45–T49. **Files:** contract/policy, Clarification,
  Routing, retrieval/workflow, tests, ADR/spec/README/status.

### T34B [x] — Giảm latency live FPT cho câu tra cứu quy chế rõ ràng

- **Kết quả 16/09:** cùng câu hỏi có Clarification 0,00 s, Routing 0,00 s,
  retrieval 0,24 s, generation 107,92 s, verifier 25,67 s; tổng 133,83 s,
  `ANSWER`/`PASS`/3 citation. Baseline run trước sửa 285,49 s rồi HTTP 524;
  không xem hai run là A/B cố định vì FPT biến thiên. Evidence rút từ 5 Điều
  (~20,5 nghìn ký tự) còn 3 Khoản (~1,15 nghìn ký tự) đúng nguồn.
- **Bổ sung:** ngân sách 2.048 token chỉ cho tối đa 3 Khoản/2.000 ký tự,
  fallback 8.192 khi bị cắt cụt và cho repair; live runtime sau bổ sung
  21,87 s, `ANSWER`/`PASS`/3 citation. Đây là quan sát, không phải SLA FPT.
- **Verification đã chạy:** full suite cuối 539 pytest, Ruff
  rag_engine/query_api, mypy 93 source và `git diff --check` đạt; thêm một
  live run 24,12 s cho cùng câu với đáp án đối chiếu đúng nguồn. Live smoke
  không in credential/prompt trong báo cáo.

- **Acceptance:** đo latency theo state trên câu “điểm nào được học cải thiện?”;
  bỏ lượt FPT Clarification/Router khi policy đã xác định chắc, giữ fallback
  `BOTH` cho câu mơ hồ; chỉ thu hẹp evidence nguyên Điều khi Khoản khớp duy nhất
  và giữ coverage/citation verifier. Workflow dùng endpoint chat FPT được công
  bố, không đổi model hoặc Graph extraction.
- **Verify:** test RED/GREEN cho fast path, endpoint và evidence fallback; full
  pytest/Ruff/mypy; một live smoke đo từng state, không in credential/prompt.
- **Depends:** T34A, T36, T37. **Files:** provider, workflow, tests,
  ADR/spec/README/status.

### T34C [x] — Format grounded answer nhất quán, gọn và có citation gần claim

- **Acceptance:** renderer xác định cho `ANSWER` dùng nguyên văn claim đã được
  verifier kiểm; hiển thị citation ID gần từng claim, nhóm theo văn bản khi
  đối chiếu, không tạo căn cứ/ngày hiệu lực mới. Không ép mục tính toán rỗng,
  không đổi `GENERAL_ANSWER`/Clarification/Abstention hoặc public API shape.
- **Verify:** test RED/GREEN cho một/nhiều văn bản, citation order, không thêm
  nội dung pháp lý; workflow/API regression và web hiển thị text có xuống dòng.
- **Depends:** T34B, T36–T38. **Files:** answer renderer, engine, tests, README.
- **Kết quả 16/09:** renderer sau verifier `PASS` giữ nguyên claim, thêm mục
  kết luận/phân tích hoặc theo quy chế và `[E#]` sát claim; `Tính toán` chỉ khi
  có phép tính. API response union/SSE không đổi; web đã có
  `white-space: pre-wrap`. Test fake-provider và Query API nằm trong 558 pytest
  toàn repo.

### T34D [x] — Kiểm phép tính tín chỉ/GPA trước semantic verifier

- **Acceptance:** phép tính hiện biểu thức và kết quả kiểm bằng số học xác định;
  từ chối kết quả sai, phép chia 0, expression không an toàn, số đầu vào bịa;
  làm tròn chỉ khi thể hiện rõ và phải khớp quy tắc nguồn ở tầng semantic.
  Thiếu phép tính ở câu yêu cầu tính với đủ dữ liệu được repair tối đa một lần;
  không tự coi số đã đăng ký là số tích lũy.
- **Verify:** RED/GREEN cho tín chỉ còn thiếu, GPA có trọng số, tỷ lệ, làm tròn,
  sai phép tính/thiếu dữ kiện/injection; full pytest/Ruff/mypy và live smoke
  opt-in. Kiểm thủ công ít nhất một đáp án với PDF canonical.
- **Depends:** T34C, T37. **Files:** arithmetic validator, generator/verifier,
  tests, ADR/spec/status.
- **Kết quả 16/09:** số học exact `Fraction`/`Decimal`, biểu thức AST allowlist,
  check input/citation, kết quả/làm tròn/kết luận, chặn chia 0 và biểu thức lạ.
  Test RED/GREEN cho tín chỉ, GPA, tỷ lệ, rounding và repair; full suite 558
  passed (1 Starlette deprecation warning), Ruff `packages` và mypy 95 source
  passed. Live FPT: câu cải thiện 19,61 s `ANSWER`/3 citation, câu thiếu tín chỉ
  47,98 s `ANSWER`/1 citation, nêu `128 - 92 = 36`. Đã xem trang PDF canonical
  20 của 3626/2022 cho ý D/D+; không coi hai smoke là benchmark hoặc chứng minh
  mọi công thức/tín chỉ được áp dụng đúng.

### T34E [x] — Không nhầm GPA thập phân với năm trong kiểm phép tính

- **Acceptance:** câu có GPA `3,68/4,00` hoặc `3.68/4.00` không phát sinh
  `ValueError`/`INTERNAL_ERROR`; chỉ token bốn chữ số nguyên trong khoảng năm
  mới được loại khỏi dữ kiện số học. Không thay policy quy chế/tín chỉ.
- **Verify:** test RED/GREEN cho hai cách viết GPA và `QH-2022`; workflow/API
  regression, full pytest/Ruff/mypy, rồi thử lại câu của người dùng qua runtime.
- **Depends:** T34D. **Files:** arithmetic validator, regression test, status.
- **Kết quả 17/09:** test RED tái hiện `ValueError` với cả `3,68/4,00`
  và `3.68/4.00`; chỉ token bốn chữ số ASCII mới được thử parse thành năm.
  Focused 35 passed; full pytest 561 passed (1 Starlette deprecation warning),
  Ruff `packages` và mypy 95 source passed.
  Runtime FPT mới trên nguyên văn câu hỏi báo `ANSWER` sau 161,03 s, first issue
  `CALCULATION_MISSING`, final issues rỗng; không còn exception. API đang chạy
  trước bản vá phải được khởi động lại để nạp code mới.

### T34F [x] — Tránh abstain sai ở câu QH-2022 nhiều vế tốt nghiệp

- **Lỗi:** `QH-2022` có dấu gạch nối không được phân tích thành khóa, retrieval
  mở sang ba văn bản; ngay cả khi lọc 2022, top-5 nguyên câu thiếu Điều 47.
  Verifier số học cũng từng từ chối hằng số 100 khi quy tắc phần trăm chỉ nằm
  trong nguồn; semantic verifier từng chấp nhận dẫn nhầm Điểm d thay Điểm đ.
- **Acceptance:** giới hạn đúng 3626/2022, truy xuất các vế hỏi trong ngân sách
  evidence 5, giữ Điều 46–47; tính ngưỡng phần trăm chính xác, không nới lỏng
  phép tính sai; generator nhận ánh xạ node–đoạn trích, verifier kiểm đoạn trích
  được dẫn và repair tối đa một lần. Câu thật phải trả lời đủ ba ý, citation
  đúng Điểm đ/Khoản 10/Khoản 5 và 7, không dùng gold ở runtime.
- **Verify:** RED/GREEN scope, multi-question, percentage, citation-point;
  workflow/API regression, full pytest, Ruff, mypy và live FPT smoke đối chiếu
  PDF scan canonical trang 48–50. Không sửa gold dataset.
- **Depends:** T34A–E, T36–T38. **Files:** workflow analysis/retrieval,
  arithmetic, generator/verifier, tests, README/status.
- **Kết quả 17/09:** test RED/GREEN cho bốn lỗi; full pytest 567 passed
  (1 Starlette deprecation warning), Ruff rag_engine/query_api và mypy 95
  source passed. Live API trên nguyên văn câu hỏi trả `ANSWER`/`PASS`, 4
  citation đúng Điều 46(1)(đ), Điều 47(10), (5)(a), (7); không repair.
  Kiểm PDF scan canonical trang 48–50. Đây là smoke đơn, không phải kết quả
  benchmark đã khóa.

### T34G [x] — Tổng quát hóa T34F, kiểm overfit ngoài ca báo lỗi

- **Acceptance:** prompt không chứa số ví dụ 120/5/6; công thức phần trăm dùng
  biến và chỉ lấy số có căn cứ. Facet retrieval xử lý câu nhiều ý theo `?`, `;`
  hoặc danh sách đánh số, giữ full query, giới hạn số lượt và `topK`; phạm vi
  nhiều văn bản vẫn giữ document coverage. Không có nhánh đáp án/Điều được
  hard-code; câu một ý không phát sinh retrieval thừa.
- **Verify:** test RED/GREEN cho cách diễn đạt và chủ đề khác tốt nghiệp, nhiều
  tổng/ngưỡng phần trăm, một/nhiều quy chế và biên số thập phân; full pytest,
  Ruff, mypy; smoke ngoài câu đã dùng để sửa nếu cấu hình live hợp lệ.
- **Depends:** T34F. **Files:** workflow retrieval/generator, tests, README,
  status; không sửa gold dataset.
- **Kết quả 17/09:** prompt bỏ ví dụ 120/5 cố định; facet retrieval có guard
  cho câu kể và giới hạn bốn vế, hỗ trợ một/nhiều quy chế và giữ phủ document
  trong top-5. RED/GREEN theo ca 2014, so sánh 2010/2022, số học nhiều ngưỡng;
  full pytest 575 passed, Ruff/mypy đạt. Smoke FPT câu QH-2014 khác ca gốc
  trả `ANSWER`/`PASS` từ 5115/2014; chưa phải benchmark hoặc rà PDF độc lập.


## Giai đoạn 6 — API và web demo

**Hoàn thành demo local 2026-09-14:** T45–T49 đã có Query API health/answers/source/SSE,
Next.js client/chat/citation/source/trace, API tests và 12 browser E2E (9 fixture
UI + 1 full-stack với fake provider + citation race + mobile). Smoke FPT thật qua
Query API local đạt; một câu hỏi khác fail closed `PROVIDER_OUTPUT_ERROR` khi
model không trả cấu trúc grounded hợp lệ. Demo chỉ bind loopback, chưa có
auth/rate limit để public Internet; không coi smoke là kiểm đúng pháp lý.

### T45 [x] — API startup, health và error envelope

- **Acceptance:** startup validate dataset/index/provider; health không lộ secret; public errors ổn định.
- **Verify:** API tests READY/NOT_READY và invalid config.
- **Depends:** T32, T38.
- **Files:** app main, core config/errors, tests.

### T46 [x] — Answers và source endpoints

- **Acceptance:** `/answers` dùng workflow; source endpoint allowlist node/document, chống arbitrary path.
- **Verify:** API contract tests cho năm response type và path traversal.
- **Depends:** T23, T38, T45.
- **Files:** routes/schemas/service wiring và tests.

### T47 [x] — SSE answer-stream endpoint

- **Triển khai:** đã giữ SSE trong mốc demo; `delta` xuất đáp án hoàn chỉnh sau
  verifier, không tuyên bố token streaming.
- **Acceptance:** status/clarification/route/citations/delta/done/error event có schema; stream kết thúc đúng.
- **Verify:** SSE tests cho answer, clarification, provider error và disconnect.
- **Depends:** T46.
- **Files:** SSE route/events, workflow adapter và tests.

### T48 [x] — Typed web client và chat states

- **Acceptance:** parse response union; render grounded/general/clarification/
  abstention/error; General notice rõ. SSE là lát bổ sung khi T47 được làm.
- **Verify:** frontend unit tests và production build.
- **Depends:** T46; tích hợp SSE phụ thuộc T47 nếu giữ trong milestone demo.
- **Files:** chia subtask client/types/state/components, mỗi phiên tối đa năm file.

### T49 [x] — Citation/source/trace UI và browser E2E

- **Acceptance:** citation card/source panel/route trace; keyboard/focus; chín kịch bản core chạy Chromium.
- **Verify:** Playwright E2E bằng fake provider; live-provider smoke opt-in.
- **Depends:** T48.
- **Files:** chia subtask UI/E2E nhỏ khi thực hiện.

### Checkpoint P1

- [x] Browser demo chạy Standard, Hierarchical, General, Clarification, Abstention.
- [x] Không lộ chain-of-thought, raw prompt, API key hoặc filesystem path.

## Giai đoạn 7 — Đánh giá và bảo vệ

### T50 [ ] — Metric/report harness

- **Acceptance:** nối bốn scorer T50A–T50D vào runtime; từng component có eligible
  IDs, condition/stage, denominator và completed/failed/N/A status. Không có metric
  Tầng 1/4; report tách bộ 150 câu, grounded subset và verifier challenge. Không
  dùng cùng cột cho PRE_VERIFIER/POST_VERIFIER hoặc ghi judge failure thành N/A.
- **Verify:** fake-provider integration trên dev, missing condition/stage/failure
  và paired-ID tests; deterministic report smoke. Chạy
  `uv run pytest packages/eval_harness/tests -q`; cập nhật README với CLI thật khi có.
- **Depends:** T50A, T50B, T50C, T50D, T59A, T18, T38.
- **Files:** runner/report wiring, manifest schema, tests và package README;
  tối đa khoảng năm file/lát, không viết lại logic scorer trong CLI.

### T51 [ ] — Tạo fixed evidence contexts

- **Acceptance:** mỗi cấu hình ablation prompt/pipeline dùng cùng evidence per case; context hash/ordering/version cố định; leakage check đạt. Không tạo Base–SFT condition.
- **Protocol:** chỉ grounded subset, phương pháp chọn context được chốt T59;
  không chọn evidence khác theo từng model hoặc chọn từ output test tốt nhất.
- **Verify:** context validator và equality assertions giữa các cấu hình ablation đã khóa.
- **Depends:** T18, T22, T29.
- **Files:** context builder, manifest, tests và output report.

### T52 [ ] — Thí nghiệm A B1/B2/B3/Ours

- **Acceptance:** tuân protocol được chốt T59; B1 dense-only, B2 dense+lexical,
  B3 Entity Graph-guided không Tree/router và Ours adaptive routed trên cùng
  câu hỏi/corpus/content cấp Điều. Giữ generator/prompt, decoding, evidence budget
  và judge cố định; khóa seed/fusion/graph hop/dedup/rerank/evidence selector trước
  test. Báo theo nhóm và paired errors; không quy delta pipeline cho riêng Graph.
- **Metric:** B1/B2/B3/Ours trên cùng 130 grounded IDs: Recall@5/MRR@5, ba Answer Accuracy
  và Strict Answer Success, cùng output stage. Context Precision@5 cần đủ relevance
  labels; UNJUDGED không tự tính sai. Báo failure/denominator và paired delta/CI.
- **Verify:** run manifest/hash, rerun sample và manual audit.
- **Depends:** T30, T50.
- **Files:** experiment config, runner invocation/report và analysis note.


### T54 [ ] — Thí nghiệm C component Tầng 2/3 của Ours và verifier

- **Acceptance:** Ours báo route/slot/clarification trên eligible subsets; retrieval
  và ba answer score trước/sau verifier trên cùng grounded IDs với A. Challenge
  T60 báo Verifier F1, FAR/FRR và independent Repair Success Rate; không có Behavior
  Accuracy, Abstention Accuracy hoặc End-to-End Success Rate.
- **Verify:** run/condition/stage/hash completeness, không lọc case theo actual
  output; kiểm nhãn độc lập verifier, paired B1/B2/B3/Ours và question-family CI.
  Human audit stratified, ghi riêng random sample và failure-targeted review.
- **Depends:** T38, T50, T52, T60.
- **Phạm vi:** đánh giá backend không chờ UI; T49 vẫn bắt buộc cho P1/T55.
- **Files:** component experiment config/report, run manifest và analysis note.

### T55 [ ] — Tái lập, khóa luận và diễn tập bảo vệ

- **Acceptance:** report hợp nhất truy vết hash; giới hạn/kết quả âm ghi trung thực; clean-machine guide và demo fallback hoàn tất.
- **Verify:** full test/lint/type/build/E2E, secret scan, reproduction rehearsal và defense rehearsal.
- **Depends:** T52, T54, T49, T55C; T53 đã hủy theo ADR0097.
- **Files:** reproduction guide, thesis result notes, final manifest và demo checklist.

### Checkpoint E1 — Hoàn tất

- [ ] So sánh RAG (A) và component (C) có metric Tầng 2/3, artifact/hash, denominator/status và phân tích lỗi; không có Base–SFT (B).
- [ ] Repo không track secret/cache/checkpoint/model artifact lớn.
- [ ] Prototype và tài liệu sẵn sàng bảo vệ.

## Bổ sung evaluation — phạm vi hai tầng đã chốt, implementation/gate còn mở

### T57 [ ] — Gate kỹ thuật nguồn/artifact và khóa/phê duyệt R2 hiện hành

- **Acceptance:** hai lát: checklist lỗi nguồn/provenance rồi freeze. Giữ gate
  hiện có; đối chiếu regression source order/Điều 44, canonical page mapping,
  ba DEFINED_IN đã bác, mapping/redirect và finding còn mở. Ghi source/quote/page/
  reviewer/disposition; lỗi làm đổi nghĩa/citation phải xử lý và kiểm lại.
  Không lập bộ gold hay tính accuracy/precision/F1 riêng cho Data/Tree/Graph.
  Các cỡ mẫu 12 trang/30 node/60 relation từng đề xuất không còn là deliverable
  nghiên cứu bắt buộc; audit mở rộng theo rủi ro nếu phát hiện lỗi. Không bỏ source
  review gold QA hoặc giả assistant/LLM review là human review.
- **Freeze:** khóa Tree v1.1/Graph v4.2/mapping/redirect/config/code/dev và index
  fingerprint; kiểm hash nội dung trước mở index/encoder. Hai dev run cùng signature;
  người thực hiện phê duyệt bộ mới. Không ghi đè r2-lock-v2 lịch sử.
- **Verify:** mẫu audit có thể tái kiểm từ canonical PDF; test sửa byte cùng đường
  dẫn, đổi tree/index fingerprint, mismatch mapping/config đều fail trước resource
  load; quality check, paired pilot và manifest hash validator. Chạy unit tests
  `uv run pytest packages/eval_harness/tests packages/rag_engine/tests -q`.
- **Depends:** F05, T59 cho bước freeze/phê duyệt; audit nguồn được bắt đầu trước
  T59. **Files:** audit report/review, lock validator/tests, new lock;
  chia mỗi lát tối đa khoảng năm file. Không live LLM nếu chưa được phép.

### T58 [ ] — Gold QA schema, evidence alternatives và migration contract

- **Acceptance:** bổ sung reference answer, structured user context, exact source
  quote/node/page, expected behavior và review status/provenance; formalize nhóm
  evidence requirement groups `anyOf` phương án, mỗi phương án `allOf` node IDs;
  không cho một acceptable node thay mọi required group. Khóa trường expected
  behavior để chọn tập chấm, không tạo Behavior Score.
  Behavior-only case không bị ép có đáp án pháp lý. Giữ đọc được dev v1; không tự
  điền gold thiếu bằng suy đoán hoặc gán review approved cho bản migrate.
- **Verify:** schema/validator tests cho thiếu reference/quote, quote sai node,
  nguồn text support bị dùng thay scan, alternate evidence nhiều ý và case behavior;
  fixtures tính tay, legacy round-trip; `uv run pytest packages/eval_harness/tests -q`.
- **Depends:** T13, F02. **Files:** eval contracts/validators/tests/schema docs;
  acceptance T13 đã hoàn thành là lịch sử, không đồng nghĩa gold QA contract đã có.

### T58A [ ] — Gold semantic labels và closed slot contract

- **Acceptance:** expected route/rationale theo policy; slot allowlist/value
  normalization và annotation status (missing khác chưa gán nhãn); gold
  `clarificationRequired`/`missingSlotNames`. Label chỉ từ question/user context,
  không dùng answer gold hoặc route thắng thực nghiệm. Không thêm NER mở.
- **Verify:** valid/invalid fixture, năm văn bản khác năm tuyển sinh, alias,
  slot gold rỗng/unknown, bịa slot, clarification/abstention không forced route;
  `uv run pytest packages/eval_harness/tests -q`. Legacy dev giữ đọc được;
  nhãn mới chưa review không tự approved.
- **Depends:** T58, T14. **Files:** semantic contract/validator, dev annotation
  fixtures, tests và schema doc; mẫu test cuối được gán trong T15–T18.

### T59 [ ] — Khóa protocol Tầng 2/3 và rubric trước authoring

- [x] Lát reranker 08/09/2026 (ADR-0022): giữ Standard disabled, thêm Hierarchical
  matched weight 0; pilot control/matched và repeat không có Recall regression,
  repeat giữ signature; 316 tests/Ruff/mypy đạt. Chưa hoàn tất protocol hoặc R2.
- **Acceptance:** A=B1/B2/B3/Ours retrieval+answer; C=Ours semantic/
  retrieval/answer + verifier challenge. Chỉ metric Tầng 2/3; S0/H1 tùy chọn phải
  pre-register. Chốt reranker theo spec hoặc ADR full-pipeline contrast trên dev,
  không tự thay baseline đã khóa hoặc quy hiệu quả riêng graph từ whole-pipeline.
- **Protocol:** khóa eligibility/denominator, route policy, slot normalization,
  group recall, relevance labels/P@5, answer stage/repair, failure/N/A policy,
  TP/FP/FN/TN, question-family split/CI và judge rubric. Ước tính số API calls,
  cỡ challenge/calibration/audit và giờ review; xác nhận nguồn lực trước final run.
  Không chọn threshold/metric/subset sau khi thấy test score. Calibration là T59A.
- **Verify:** bảng RQ→experiment→metric→gold→denominator→task/artifact; fixture tính
  tay cho mỗi công thức/edge case; protocol được review trước T15, sample/config
  hash trước run. Không có deliverable nghiên cứu Tầng 1/4 trong checklist.
- **Depends:** T58, T58A. **Files:** spec/framework/protocol/rubric và review note;
  đồng bộ tài liệu lượt này chưa hoàn tất task khóa cấu hình/nhãn/protocol.

### T50A [ ] — Scorer retrieval trên development fixtures

- [x] Lát 18/09: contract/scorer thuần theo requirement group + fixture tính tay;
  giữ report legacy ID-recall riêng và chưa chạy benchmark test.

- **Acceptance:** group Recall@5, MRR@5, fixed-slot Context Precision@5, optional
  document coverage/latency; exact ID/explicit coverage trong context cuối, không
  prefix. Scorer thuần, report version khác legacy ID-recall nếu groups thay nghĩa.
- **Verify:** `{A} OR {B,C}` + `{D}`, sibling sai, aggregate/truncated coverage,
  duplicate units, <5 hits, UNJUDGED relevance, zero hits, no required groups/N/A;
  fixtures tính tay, `uv run pytest packages/eval_harness/tests -q`, không mạng.
- **Depends:** T58, T59. **Files:** retrieval scorer/report fields/tests/README;
  T50 chỉ wiring, không copy logic metric vào CLI.

### T50B [ ] — Scorer route, slot và clarification

- **Acceptance:** route Accuracy/Macro-F1/confusion/support trên fixed eligible
  set; Slot micro-P/R/F1/Exact Match; clarification P/R/F1 trên gold yes/no. Missing
  prediction không bị loại case; thiếu gold class thì macro-3 N/A, không đổi macro-2.
- **Verify:** fixtures tính tay cho lệch class, no-route/error, không predict một
  lớp, slot wrong value = FP+FN, hallucination trên gold rỗng, missing annotation;
  `uv run pytest packages/eval_harness/tests -q`, fake output, không mạng.
- **Depends:** T58A, T59. **Files:** semantic scoring/report/tests/README; không
  triển khai thêm router/NER trong eval package.

### T50C [ ] — Structured answer judge và aggregation ba score

- [x] Lát 18/09: contract/adapter FPT DeepSeek-V4-Flash `temperature=0`, scorer
  pointwise + aggregation, fake-provider tests; không gọi live/chấm gold test.

- **Acceptance:** pointwise/blinded input question/context/reference/gold/actual
  evidence/answer/citations; ba score 0/1 + reason/error, deterministic invalid
  citation buộc C=0. Tách pre/post verifier; N/A theo expected behavior, non-answer
  trên expected grounded = 0. Mọi judge call/retry gửi `temperature = 0` và lưu
  decoding config trong run manifest. Judge failure khác N/A, retry giới hạn rồi incomplete.
- **Verify:** fake-provider/schema tests, C/R/K độc lập khi hợp lý, đúng đáp án sai
  citation, thiếu điều kiện, short direct answer, missing/error, không lộ model/
  condition, injection trong source; `uv run pytest packages/eval_harness/tests -q`.
- **Depends:** T58, T59, T31. **Files:** chia lát judge contract/adapter rồi
  aggregation/tests, mỗi lát tối đa khoảng năm file. Live calibration ở T59A opt-in.

### T50D [ ] — Scorer verifier và repair độc lập

- **Acceptance:** positive=invalid answer; P/R/F1, FAR=FN/(TP+FN), FRR=FP/(TN+FP).
  Repair denominator là gold invalid+eligible đã khóa, không chỉ các case verifier
  chọn sửa; PASS của verifier không là gold success. Lưu eligible/attempted/success,
  failure và family ID; mẫu số rỗng N/A, invalid decision không giả tính TP.
- **Verify:** fixture tính tay cả bốn ô confusion, zero predicted positive,
  no-trigger repair, failed/successful repair, unrepairable→abstain, timeout/error;
  `uv run pytest packages/eval_harness/tests -q`. Không gọi verifier thật trong unit test.
- **Depends:** T58, T59. **Files:** verifier evaluation contracts/scorer/tests/doc;
  gold fixture cuối ở T60, runtime verifier là T37.

### T59A [ ] — Human calibration và khóa judge trước final evaluation

- **Acceptance:** tối thiểu 20 dev outputs đúng/sai/mixed có human C/R/K labels,
  phủ từng score 0/1; chấm mù tên condition, agreement/kappa và confusion riêng
  từng trục. Đối chiếu validity/repair labels độc lập với verifier. Review
  disagreement, ghi tiêu chí chấp nhận, khóa judge/model revision/prompt/decoding.
- **Verify:** calibration report có gold/output/config hashes, reviewer/status,
  kappa undefined N/A, không rò test; nguồn/family dev khác T60. Chốt sampler ít
  nhất 30 final output audit và ngân sách lỗi nghiêm trọng/invalid judge output;
  không tự gọi live LLM nếu chưa được cho phép. Chưa đạt thì giữ gate pending.
- **Depends:** T50C, T50D, T14. **Files:** dev output/labels, calibration config/
  report/review note; code scorer không tune từ benchmark test.

### T60 [ ] — Held-out verifier challenge, không phải benchmark Tầng 1/4

- **Acceptance:** đề xuất 20 base question families từ grounded test đã khóa,
  mỗi family một valid và một invalid answer = 40 fixture. Phủ các lỗi mục 5.2
  framework; reviewer gán validity, mutation, evidence sufficiency/repair eligibility
  từ canonical source, không dùng verifier dự đoán làm gold. Khóa manifest riêng.
- **Verify:** 20/20 valid/invalid nếu giữ cỡ mẫu; source/quote, mutation thực sự
  làm answer sai, no dev-family leakage, review completeness và deterministic
  fixture validation. Lưu family để paired/grouped CI; báo đây là challenge có
  chọn mẫu, không suy tỷ lệ lỗi tự nhiên. Không sửa 150 QA records để vừa fixture.
- **Depends:** T18, T58, T59. **Files:** fixture JSONL/manifest, review note,
  validator/tests (logic public trong eval package), tối đa khoảng năm file/lát.

### T55A [ ] — Viết đề cương và các chương nền song song triển khai

- **Acceptance:** bắt đầu 07/09; đề cương/RQ/related work/data/methods có bản nháp;
  chương phương pháp trước 11/10, chương 1–3 và bảng kết quả trống trước 25/10.
  Dùng số liệu hiện hành và trích nguồn; không viết kết luận thực nghiệm trước run.
- **Verify:** checklist chương, reference/source check, giảng viên xem đề cương.
- **Depends:** T01, T13. **Files:** bản thảo báo cáo và bibliography theo mẫu trường
  do người thực hiện cung cấp; không tự tạo thư mục placeholder.

### T55B [ ] — Bản báo cáo đầy đủ trước/hết 08/11

- **Acceptance:** kết quả A/B/C, bảng số liệu, phân tích lỗi/giới hạn, kết luận;
  gửi người thực hiện bản hoàn chỉnh để chuyển giảng viên, không tự gửi bên ngoài.
- **Verify:** mọi con số truy được run/hash; không lẫn development/gold, historical/
  current hoặc LLM/human review; kiểm format theo mẫu trường.
- **Depends:** T55A, T52–T54. **Files:** bản thảo và bảng/hình được kiểm chứng.

### T55C [ ] — Phản hồi, sửa báo cáo và chốt bản nộp

- **Acceptance:** đề nghị lịch phản hồi 09–13/11; xử lý review log, chốt bản cuối
  19/11 để nộp 20/11. Lịch giảng viên là dependency ngoài, chưa được xác nhận.
- **Verify:** review checklist, citation/bibliography/format, artifact/report consistency;
  kiểm bản nộp đúng quy cách. Không tự sửa số liệu để khớp giả thuyết.
- **Depends:** T55B và phản hồi/định hướng của giảng viên qua người thực hiện.
- **Files:** bản cuối và review log; không tự gửi/nộp thay người thực hiện.

### T71 [x] — Thống nhất embedding cho runtime và baseline

- **Acceptance:** mọi thành phần vốn có dense embedding dùng
  `bqbbao6/vietnamese-legal-embedding` cùng revision, 768 chiều, normalization và
  prefix E5; KG-RAG thuần graph không bị thêm dense retrieval.
- **Kết quả 25/09:** tạo `standard-v1-2`, dựng 164 point; Standard baseline dựng
  512 vector trên nguyên tập chunk khóa `eb4da80a…`, Hybrid dựng lại BM25; Graph v5
  model smoke đạt. Cache/index đang hoạt động của model cũ đã xóa sau khi bản mới
  qua smoke. Paired development lặp hai lần cùng signature `7b7a39ee…`, Recall@5
  Standard/Hierarchical = `0,7917/1,0000`. Artifact lịch sử giữ provenance.
- **Verify:** focused tests, Ruff/mypy, model smoke thật, Standard/Hybrid retrieval
  smoke và API health `READY`. Benchmark chất lượng phải chạy lại riêng trên gold đã khóa.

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
