# ADR-0109: BookRAG theo paper trên BookIndex v3 (Tree + Legal Rule Graph v1 + GT-Link) (T157)

Trạng thái: ACCEPTED hướng (user chốt ngày 20/10/2026); triển khai offline, OFF mặc định tới gate. Mọi lượt chạy live
(Qwen/judge) cần user duyệt envelope riêng. Kế thừa [ADR-0102](0102-adaptive-routing-and-graph-augmented-generation.md),
[ADR-0104](0104-legal-rule-graph-v1.md), [ADR-0105](0105-deep-thinking-end-to-end-dev.md),
[ADR-0107](0107-bookrag-structured-retrieval.md), [ADR-0108](0108-benchmark-expansion-315-360.md).
Task plan: [T157](../../tasks/t157-bookindex-v3-plan.md). Tổng quan hệ thống: [system-overview](../architecture/system-overview.md).

## Bối cảnh

User muốn nhánh BookRAG đúng tinh thần paper BookRAG (Wang, Zhou, Fang, arXiv:2512.03413): Tree + Graph + Mapping
phát huy tác dụng ở cả retrieval và trả lời. Đo được trong repo:

- **Nhánh BookRAG hiện tại gần như là Hybrid xếp lại.** `GRAPH_PRIOR_V1` có trọng số graph 0 trong top 5; graph-pool
  chỉ thêm ứng viên sau top 24. Top 5 trùng Hybrid ở 10/15 câu pilot (T152).
- **Thiếu các thành phần cốt lõi của paper:** category của planner không đổi workflow (chỉ chọn DEEP); không có
  Selector (Select_by_Entity / Select_by_Section / Filter_Range); không có Map/Reduce. Paper ghi nhận bỏ Planning là
  mức giảm lớn nhất (Table 7).
- **Graph đang dùng (Graph v2) không hợp cho suy luận:** hub DOCUMENT, 1.333/1.548 khái niệm chỉ nối 1 khoản, PPR bị
  hub kéo nên T144 chọn trọng số 0.
- **Legal Rule Graph v1 (LRG) đã có và đạt audit** nhưng chỉ dùng ở profile OFF: khối prompt (T150, đo khi chưa bật
  thinking) và toán tử STRUCTURED_V1 kích hoạt bằng regex (T153, trượt G4 vì regex không tổng quát).
- **Đo nhanh GT-link của LRG (20/10, 0 LLM, 155 câu dev có căn cứ):** nối từ câu hỏi với concept (khớp nhãn/alias)
  rồi lấy các Điều chứa rule về concept đó giữ được 0,875 Điều gold (83% câu đủ), trong khi chỉ còn 26% số Điều của
  các quy chế được hỏi; nhóm 30 câu stress dev: 0,770. GT-link thu hẹp phạm vi tốt nhưng không đủ để lọc cứng.

## Quyết định

1. **Phân vai hai nhánh (user chốt).** Cả hai nhánh đều trả lời được mọi loại câu, nhưng router giao việc:
   - HybridRAG: tra cứu đơn giản hoặc tra cứu độc lập trong 1–3 quy chế (kết quả đoạn này không phụ thuộc đoạn khác).
   - BookRAG: câu suy luận, áp dụng vào tình huống, tính toán, xuyên văn bản (so sánh/thay đổi giữa phiên bản), theo
     dẫn chiếu/ngoại lệ, câu cấu trúc và tổng hợp nhiều Điều — nhờ Tree + Graph + Mapping.
   - Hybrid giữ nguyên retrieval và cách sinh hiện tại. Prompt router mới `V6` mô tả đúng phân vai này (OFF; V4 là
     mốc). V6 khác V4 ở chỗ tra cứu song song nhiều quy chế không cần đối chiếu quay về Hybrid.
2. **BookIndex v3 = (T, G, M)** theo định nghĩa của paper:
   - T: citation tree hiện hành (`treeSha256` `fd8e0d00…`), family và vector family không đổi.
   - G: LRG v1 (`legal-rule-graph-v1-20261018`): node CONCEPT (bỏ cờ `STOP`), RULE, PROVISION; cạnh ABOUT, HAS_RULE,
     REFERS_TO, EXCEPTION_TO, CORRESPONDS_TO. Graph v2 không dùng trong profile mới, chỉ giữ cho profile cũ và đường
     quay về (user chốt).
   - M (GT-Link): concept → tập node cây, dựng tất định từ rule card (node của rule) — không gọi LLM.
3. **Agent-based planning** (Qwen, vai trò DEEP nên có thinking; user cho phép):
   - Planner v3 trả category của paper (SINGLE_HOP / MULTI_HOP / GLOBAL_AGGREGATION) kèm intent pháp lý (LOOKUP,
     APPLY, COMPARE_VERSIONS, FOLLOW_REFERENCE, STRUCTURE, ENUMERATE), 1–4 subquery và entity.
   - Category/intent quyết định workflow (thay cho regex của STRUCTURED_V1).
   - Select_by_Section là một call riêng có mục lục (Chương/Điều của quy chế được hỏi), chỉ chạy khi category
     GLOBAL_AGGREGATION, intent STRUCTURE/ENUMERATE hoặc không nối được concept nào.
4. **Toán tử truy xuất trên BookIndex** (module riêng, hàm thuần khi có thể, không đọc gold):
   - Formulator: Decompose (subquery của planner); Extract (entity/câu hỏi → concept LRG, bỏ `STOP`).
   - Selector: Select_by_Entity (Điều chứa rule về concept, qua M), Select_by_Section (subtree mục được chọn),
     Filter_Range (quy chế được hỏi). **Phạm vi mềm:** N_s = phạm vi Selector ∪ ứng viên text, để không mất căn cứ
     khi nối concept sót.
   - Reasoner: Graph_Reasoning = PPR trên đồ thị con LRG, seed là concept đã nối, điểm chuyển về family qua M;
     Text_Reasoning = dense + BM25 + RRF hiện có (dùng chung code, không sao chép); Skyline_Ranker trên (S_G, S_T)
     như paper.
   - Đi theo quan hệ: REFERS_TO/EXCEPTION_TO và CORRESPONDS_TO (đến quy chế được hỏi) theo intent; đơn vị thêm vào
     đặt sau top 5, không đẩy căn cứ trực tiếp ra ngoài (bài học T153B).
5. **Synthesizer Map/Reduce** (profile trả lời `MAP_REDUCE_V1`, chỉ nhánh BookRAG):
   - SINGLE_HOP: chỉ Reduce.
   - MULTI_HOP: Map theo từng subquery; COMPARE_VERSIONS: Map theo từng quy chế; STRUCTURE/ENUMERATE: Map theo từng
     Điều trong phạm vi. Tối đa 4 Map mỗi câu (user ưu tiên chất lượng hơn độ trễ).
   - Map trả phát hiện ngắn có mã evidence (E#) của đúng nhóm; Reduce là bộ sinh hiện có + Plan-and-Solve + khối LRG
     (ruleCards, versionDiff, references) + kết quả Map. Map/Reduce dùng vai trò DEEP (thinking).
   - Kết quả Map là dữ liệu trung gian không tin cậy, không phải căn cứ; claim cuối vẫn phải dẫn evidence và qua
     verifier/repair như mọi nhánh.
6. **Quan sát được đóng góp của graph:** trace ghi toán tử đã đưa từng evidence vào (TEXT, ENTITY_SELECT,
   SECTION_SELECT, GRAPH_PPR, REFERENCE, VERSION_ALIGN) và khối LRG nào đã gửi vào prompt. Báo cáo có chỉ số tỉ lệ căn
   cứ gold đến từ toán tử cấu trúc.
7. **Profile, đều OFF mặc định:** `ADAPTIVE_BOOKRAG_PROFILE=BOOKINDEX_V3` (cần `ADAPTIVE_RULE_GRAPH_BUNDLE`),
   `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=MAP_REDUCE_V1`, `ADAPTIVE_ROUTER_PROFILE=V6`. Cấu hình mốc và đường quay về: V4 +
   `GRAPH_PRIOR_V1` + `PLAN_SOLVE_V1` + thinking DEEP.
8. **Đánh giá, tiêu chí cố định trước khi đo** (benchmark 360 câu `0f00dd14…`, split T140; không đổi gold, scorer,
   judge):
   - **E0 — offline, 0 LLM** (planner/router phát lại từ journal đã lưu; Select_by_Section không chạy được vì cần
     call mới): retrieval nhánh BookRAG ép buộc trên dev; ablation kiểu paper Table 7: bỏ Selector, bỏ
     Graph_Reasoning, bỏ Text_Reasoning, Graph v2 thay LRG. Chỉ báo cáo, không gate.
   - **Gate R (dev, sau planner v3 live):** BookRAG v3 ép buộc so với BookRAG hiện tại: phần gold-300 dev R@5 và
     MRR@5 giảm không quá 0,005, FCR không quá 0,006; 30 câu stress dev R@5 tăng ≥ 0,10 và không nhóm nào giảm.
   - **Gate A (dev, Adaptive đầu-cuối, thinking DEEP):** mốc là V4 + `PLAN_SOLVE_V1` + thinking. Strict nhóm mục tiêu
     (SYNTHESIS ∪ SCENARIO ∪ 30 câu stress dev) ≥ mốc + 0,03 và thắng > thua; DIRECT không giảm; verifier FAIL ≤ mốc
     + 2; câu hành vi không giảm; câu lỗi provider ≤ mốc + 2.
   - **Held-out:** một lần sau khi chọn xong trên dev, cùng tiêu chí. Ghi rõ đây là lần dùng thứ 4 của 159 câu
     held-out gốc và lần thứ 2 của 30 câu held-out mới.
9. **Promote** chỉ khi đạt held-out và do user quyết định. Trượt thì giữ OFF, báo cáo trung thực, không nới tiêu chí.

## Hệ quả

- **Không đổi:** corpus, Tree, LRG release, embedding, gold, scorer, judge, Hybrid, router V4 và các profile cũ.
- **Thêm mới (rag_engine):** BookIndex v3 (index, nối concept, toán tử, retriever), planner v3 + chọn mục, Map/Reduce,
  router V6, nối runtime/engine sau cờ. **eval_harness:** harness E0 phát lại offline.
- **Rủi ro:**
  - Corpus nhỏ, câu gold-300 phần lớn khớp từ: trần cải thiện retrieval thấp; giá trị kỳ vọng nằm ở 60 câu stress
    và khâu suy luận. Không đạt thì báo kết quả âm.
  - Qwen 4B có thể làm sai JSON Map/Reduce; giảm bằng schema chặt, enum nhãn evidence, retry hiện có.
  - Độ trễ: planner + chọn mục + tối đa 4 Map + Reduce, đều có thinking — ước 40–80 s mỗi câu BookRAG; user chấp
    nhận để ưu tiên chất lượng, phải ghi vào báo cáo demo.
  - Held-out đã dùng nhiều lần; gold do agent soạn/rà, chưa có chuyên gia pháp lý duyệt.

## Kết quả E0 20/10/2026 (offline, 0 LLM, planner v1 phát lại)

Skyline trên PPR LRG làm giảm top 5 (gold-300 dev, ép BookRAG: R@5 0,919 → 0,852, MRR 0,904 → 0,684); Selector mềm
không đổi kết quả; bỏ text R@5 0,51. Thêm fusion `TEXT_FIRST_POOL` (ghi luật chọn trước khi đo): top 5 bằng mốc nhưng
FCR −0,0083 > dung sai 0,006, stress R@5 không tăng → không chọn fusion nào; profile giữ OFF. Planner v3, Select_by_Section
và Map/Reduce chưa đo (cần call live). [Báo cáo E0](../operations/t157-bookindex-e0-20261020.md).

## Kết quả live dev 20/10/2026 (user duyệt "đo live tiếp")

Gate R trượt (BookIndex v3 gold-300 R@5 0,950 → 0,838 vì 17/155 lỗi planner v3 có thinking; trên câu không lỗi top 5
bằng mốc, stress R@5 0,691 → 0,787, STRUCTURE 0,28 → 0,70). Gate A (theo luật: `MAP_REDUCE_V1` trên retrieval
PAPER_V1) trượt: strict nhóm mục tiêu 0,847 → 0,856 (< +0,03), hành vi 6 → 5. Giữ OFF; không chạy held-out.
751 Qwen / 122 judge. [Báo cáo live](../operations/t157-bookindex-live-20261020.md).
