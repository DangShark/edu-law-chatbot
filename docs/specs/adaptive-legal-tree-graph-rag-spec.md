# Specification: Adaptive Legal Tree–Graph RAG

## 19/11/2026 — Code hệ thống = `freeze-20261118-k3` + gỡ Qdrant khỏi đường phục vụ, HIỆN HÀNH

User chốt 19/11: code hệ thống quay về tag `freeze-20261118-k3` (profile ADR-0132, K3 bật, giống từng biến), chỉ thêm một
thay đổi: runtime chỉ mở Qdrant local khi Hybrid là ARTICLE_LEGACY (FAMILY_V1 phục vụ dùng vector bundle), để các arm
chạy song song. C3 (ADR-0133) đã rút lại và gỡ khỏi code; trace gói Hier và công cụ đo F49 cũng gỡ (còn ở commit
`696be45`). Phép so chính trên test-v2 là đánh
giá router (quyết định router áp lên câu trả lời của arm ép), kèm lượt Adaptive live. Mọi phần khác như mục dưới.

## 18/11/2026 — Profile phục vụ ADR-0132 (trên ADR-0131), HIỆN HÀNH (ADR-0133 đã rút lại)

Tiêu chí: chất lượng theo chi phí (ADR-0131). Hợp đồng nhánh: Hybrid xếp hạng phẳng trên family Khoản + gộp Điều ngắn;
Hierarchical điều hướng (Tree, Graph, B4, mồi Hybrid). Profile phục vụ: router `V14_ENSEMBLE` (V11_BINARY ∪ V13_TOC,
hai lượt Qwen song song), ngữ cảnh 6 KB cho Adaptive/ép Hybrid/ép Hierarchical (LightRAG/RAPTOR 24 KB), Graph v3 r4e,
walk APPLY hai chiều (F46.2), B4 không cắt đơn vị graph (F46.3), self-consistency K3 chỉ ở Hierarchical (tắt ở
`freeze-20261118`, bật lại 18/11, ADR-0132 mục 5). Thay router V10.1A, 24 KB và r4b của các mục bên dưới, nay là lịch sử. Phạm vi văn bản (ADR-0122 + F44.5), F38.1/F38.2, model sinh, judge không đổi.

## 16/11/2026 — Cấu hình E chính thức (ADR-0130), LỊCH SỬ (thay bởi ADR-0132 ở router, ngữ cảnh, graph, K3)

Profile phục vụ = ADR-0123 + Graph v3 r4b + ba sửa 0 call của ADR-0127 trên mọi nhánh: câu tìm kiếm bỏ cụm áp dụng
đã phân giải (F38.1, cả router digest), Hierarchical nhận 6 family đầu của Hybrid làm mồi graph walk (F38.2), đóng
gói láng giềng của 3 Điều đầu trong trần 24 KB (B4). Kiểm điều kiện F38.5, máy tính server và conditional fallback
đã đo, không promote; code gỡ khỏi main (tag `dev-history-20261116`). Router, model sinh, prompt sinh/kiểm không đổi. Các mục "flag OFF" của F38 bên dưới là lịch sử từ 16/11.

## 16/11/2026 — Graph v3 r4b đóng băng (ADR-0129), LỊCH SỬ (graph phục vụ: r4e, ADR-0132)

Profile phục vụ đọc Graph v3 `legal-rule-graph-v3-curated-r4b-20261116` (r3 + 51 cạnh `CURATED` user soạn, đã review)
thay r3; Tree, LRG v1, GT-Link, aliases, equivalence giữ r3. Bộ này đóng băng cho dev/test
([freeze-20261116-graph](../operations/freeze-20261116-graph.md)). Cạnh DeepSeek F38.4 không dùng. Mọi chỗ "release r3"
của Graph v3 trong các mục cũ bên dưới là lịch sử từ 16/11.

## 15/11/2026 — F38 sau phân tích ba hệ thống (ADR-0127), flag OFF

Bổ sung mục 15/11 bên dưới; cấu hình phục vụ **chưa đổi**. Đã cài, chưa đo live:

- `ADAPTIVE_RETRIEVAL_QUERY=APPLICABILITY_STRIPPED_V1`: retriever của cả hai nhánh tìm bằng câu hỏi bỏ cụm khóa/năm
  tuyển sinh và tên quy chế đã được phân tích phạm vi tiêu thụ; các bước khác giữ câu gốc.
- `ADAPTIVE_HIER_TEXT_SEEDS=HYBRID_SEEDS_V1` (sửa một phần ADR-0115): Hierarchical nhận 6 family đầu của Hybrid làm mồi
  cho xếp hạng và graph walk.
- Câu dẫn Điều đi kèm Khoản: dùng B4 của ADR-0125 (`ADAPTIVE_STRUCTURAL_PACKING=V1`).
- Graph: bước `rule-graph-v3-pairs` gán cạnh trên toàn văn cặp Điều có chung khái niệm cụ thể; release r4 sau review,
  r3 giữ làm mặc định. Chưa chạy (chờ duyệt ngân sách DeepSeek).
- `ADAPTIVE_CONDITION_CHECK=PROMPT_V1`: khối kiểm điều kiện trong prompt bộ sinh dùng chung.

## 15/11/2026 — test-v1 (ADR-0124), Conditional Fallback (ADR-0125), máy tính phía server (ADR-0126)

Bổ sung mục 14/11 bên dưới; cấu hình phục vụ **chưa đổi** (hai flag mới mặc định OFF tới khi đo trên dev đạt):

- **Đánh giá** ([ADR-0124](../decisions/0124-heldout-test-v1-four-axis-taxonomy.md)): capability-v1 là bộ dev; số cuối từ
  bộ held-out test-v1 (~200 câu, taxonomy bốn trục, bỏ loại phủ toàn cục, NEW_SOURCE ≥ 50%).
- **Máy tính phía server** ([ADR-0126](../decisions/0126-server-side-calculator.md), `ADAPTIVE_CALCULATOR=OFF|SERVER_V1|SERVER_V2`;
  V1 bị cắt token ở 32/49 câu dev, V2 chỉ yêu cầu biểu thức số + ngưỡng, chưa đo):
  router báo cần tính → một lượt Qwen lập kế hoạch tính (đầu vào có trích dẫn, mục bị loại, biểu thức, phép so ngưỡng);
  code kiểm trích dẫn và tính bằng phân số chính xác; kết quả hợp lệ vào payload bước sinh (`serverCalculations`).
- **Conditional Fallback** ([ADR-0125](../decisions/0125-conditional-fallback.md), thiết kế): đóng gói láng giềng cấu trúc
  vào cuối ngữ cảnh (24 KB) → kiểm đủ (1 lượt Qwen + phủ `neededArticles`) → bổ sung nhánh còn lại tối đa một lần →
  verifier FAIL vì thiếu căn cứ có thể kích hoạt bước bổ sung. Đã cài sau flag `ADAPTIVE_STRUCTURAL_PACKING=V1`,
  `ADAPTIVE_CONDITIONAL_FALLBACK=V1` (OFF; B5/B6/B8 chỉ cho Adaptive), chưa đo live.

## 14/11/2026 — Phạm vi văn bản (ADR-0122) và router V10.1A (ADR-0123), ACCEPTED (phạm vi: HIỆN HÀNH; router: thay bởi V14_ENSEMBLE, ADR-0132)

Bổ sung mục 09/11 bên dưới; mọi phần khác giữ nguyên:

- **Phạm vi văn bản** ([ADR-0122](../decisions/0122-scope-extraction-regex-and-qwen.md)): trước router, regex và một lượt Qwen
  planner (không thinking, prompt `FULL_V1`) luôn cùng chạy (`ADAPTIVE_SCOPE_EXTRACTION=QWEN_ALWAYS_V2`). Qwen chỉ trích nhắc
  đến quy chế, năm nhập học, năm đang học kèm đoạn trích; code kiểm đoạn trích rồi ánh xạ sang quy chế (F22.1). Qwen lỗi
  thì giữ kết quả regex.
- **Router `V10_1A`** ([ADR-0123](../decisions/0123-router-v10-1a-no-article-rule.md)): prompt, schema và client của V10.1;
  thêm luật code: câu trong phạm vi mà router không nêu Điều nào thì đi `HIERARCHICAL_RAG` (Hybrid đã bỏ sót căn cứ).
  Quay về: `ADAPTIVE_ROUTER_PROFILE=V10_1`. V10.2/V10.2B (đọc thêm tiêu đề Điều hạng 9–30) là thí nghiệm, nằm
  trong tag `dev-history-20261114`.

## 09/11/2026 — Router đọc câu hỏi + retrieval (ADR-0120), ACCEPTED và đã promote (router: thay bởi V10.1A ở mục 14/11)

Theo [ADR-0120](../decisions/0120-retrieval-reading-router-v10-1.md), thay phần router của ADR-0119; mọi phần khác của cấu hình
cuối bên dưới giữ nguyên:

- **Luồng:** câu hỏi → retrieval Hybrid (BM25 + dense + RRF, không gọi LLM) → router → một nhánh → trả lời. Không trả lời thử trước.
- **Router `V10_1`** (phục vụ 09/11–14/11, nay là nền của `V10_1A`): một lượt Qwen có thinking đọc câu hỏi và nguyên văn top 8 Điều, trả
  `outOfScope`, `neededArticles`, `needsCalculation`, `reasoningType`. Code quyết nhánh: ngoài phạm vi → `GENERAL_LLM` (qua scope
  guard); kiểu R1–R5, cần tính, hoặc LLM nêu từ hai Điều → `HIERARCHICAL_RAG`; còn lại `HYBRID_RAG`.
- **Trường hợp xấu nhất về Hybrid:** output lỗi, lỗi provider, retrieval rỗng. Cạnh đồ thị giữa các Điều chỉ ghi trace.
- **Quay về:** `ADAPTIVE_ROUTER_PROFILE=V7`. Cấu hình đã đo với router V7 giữ tên `RESEARCH_PROFILE_V7_ENVIRONMENT`.

## 07/11/2026 — Cấu hình nghiên cứu cuối và chỉ số báo cáo (ADR-0119), ACCEPTED (HIỆN HÀNH trừ router)

Theo [ADR-0119](../decisions/0119-final-research-configuration-and-metrics.md), bổ sung ADR-0114/0115 bên dưới:

- **Cấu hình cuối**: router ~~V7~~ (nay V10.1A, xem mục 14/11 ở trên); Hierarchical `GRAPH_NATIVE_V1` trên release r3 với Qwen
  chọn tập căn cứ; Hybrid `FAMILY_V1`; context trả lời 24 KB, không khối Graph v3; thinking DEEP mọi câu có căn cứ;
  self-consistency 3 bản nháp chỉ ở nhánh Hierarchical; Verifier số học chặn tính sai, chấp nhận làm tròn có quy tắc nguồn.
- **App phục vụ dùng đúng cấu hình đã đo**; profile ADR-0113 chỉ còn cho harness T163.
- **Chỉ số:** câu trả lời báo Overall (trung bình citation/reasoning/conclusion) là chính, strict và từng tiêu chí phụ;
  retrieval báo Macro Recall@k và allFound, không báo precision/F1, không reranker/lọc (bằng chứng O2/O3 trong ADR-0119).

## 23/10/2026 — T163 phân vai nhánh rõ ràng (ADR-0114), DESIGN ACCEPTED (hiện hành cho kiến trúc nhánh; cấu hình cuối ở ADR-0119)

Theo [ADR-0114](../decisions/0114-branch-separation-hierarchical-tree-graph-link.md):

- **Hợp đồng nhánh.** `HYBRID_RAG` = BM25 + dense + RRF trên đơn vị phẳng. `HIERARCHICAL_RAG` = duyệt Tree + Graph v3 +
  Link: neo (được dùng dense/BM25 trên node graph/tree) → mặt nạ quy chế áp dụng → duyệt cạnh theo kiểu câu → Link về
  Khoản/Điểm, nâng Điều cha → evidence + đồ thị con lập luận. Mỗi evidence của nhánh 2 ghi operator đã đưa nó vào; không
  được là danh sách top-k của một Hybrid con. `GENERAL_LLM` từ chối câu ngoài phạm vi.
- **Graph v3** = node + GT-Link của LRG v1 + cạnh nguyên tử `REFERS_TO`, `EXCEPTION_TO`, `LEADS_TO`, `REQUIRES`,
  `PARAMETER_OF`, `CORRESPONDS_TO` (L4 T161) và quan hệ khái niệm (L2 T161). Không dựng sẵn chuỗi; chuỗi được ghép lúc truy vấn.
- **Sinh dùng chung** cho mọi nhánh RAG; khác biệt chỉ ở dữ liệu đầu vào (khối quan hệ). Prompt theo nhánh
  (`ADAPTIVE_BOOKRAG_ANSWER_PROFILE`) không dùng trong kiến trúc mới.
- **Benchmark v2** có trục kiểu suy luận (OUT_OF_SCOPE, L1, L2, R1–R5), `expectedRoute` và đường suy luận gold; đo
  retrieval, path recall, đáp án (judge) theo từng nhóm trên các arm Hybrid-only, Hierarchical-only, Adaptive, Oracle-router.

Các mục bên dưới là thiết kế/thí nghiệm trước 23/10; chỉ còn hiệu lực ở phần được ADR-0114 tái dùng (Tree, LRG v1, L2/L4).

## (lịch sử) 22/10/2026 — T161 Legal Rule Graph v2 + Rule-Chain BookIndex (ADR-0112), DESIGN, OFF tới gate

Theo [ADR-0112](../decisions/0112-legal-rule-graph-v2-rule-chain.md): nhánh HIERARCHICAL_RAG có profile `RULE_CHAIN_V1`
(OFF) — text tìm đơn vị neo; graph LRG v2 **không cộng điểm xếp hạng** mà dựng chuỗi quy tắc có hướng (L3), nối khái niệm
(L2), đối ứng phiên bản hai trục (L4: cấu trúc S × hiệu lực N, theo T161A);
tree đưa nguyên văn từng đơn vị trên chuỗi. LRG v1 giữ nguyên cho profile cũ. Cổng G0 (chất lượng graph, 0 LLM) bắt buộc
trước mọi call live.

## 20–21/10/2026 — T159 Version-Aware Adaptive RAG / V-BookRAG (ADR-0111): ĐÃ ĐO, mọi profile OFF

21/10: VER-001…005 đã triển khai và đo (E1–E4); không profile nào đạt gate dev nên đều giữ OFF. Kết luận: tổng hợp T159.

Theo ADR-0111, trọng tâm nghiên cứu là nhận biết phiên bản trên
3 quy chế (2010/2014/2022). Nhánh `HIERARCHICAL_RAG` được gọi là V-BookRAG trên `B_V = (T_V, G, M, E_diff)`: cây theo
quy chế, LRG v1 với khái niệm dùng chung, GT-Link, `CORRESPONDS_TO` có `changeType`. Hợp đồng mới (đều OFF mặc định):

- **VER-001** Bộ xác định phiên bản `R(q, ctx) → (V_q, mode)` là một module dùng chung trong `rag_engine`, bọc
  `question_scope`; `mode ∈ {APPLY, COMPARE, UNRESOLVED}`; `UNRESOLVED` theo clarification hiện có. Mỗi câu con có
  `V_s` (quy chế nêu trong câu con, mặc định `V_q`). Không đọc dữ liệu đánh giá.
- **VER-002** `ADAPTIVE_BOOKRAG_VERSION_SCOPE=SUBQUERY_V1`: Select_by_Entity, Select_by_Section, ứng viên text và đồ thị
  con PPR của từng câu con chỉ dùng node thuộc `V_s` (`M_V(e | V_s)`). Mặc định `QUESTION` (hợp các quy chế của câu hỏi,
  hành vi hiện hành).
- **VER-003** `ADAPTIVE_BOOKRAG_EDIFF=EDIFF_PAIRS_V1`: với `|V_q| ≥ 2`, node tương ứng qua `CORRESPONDS_TO` được thêm có
  nhãn phiên bản và `changeType`, đặt sau evidence gốc, không đẩy căn cứ trực tiếp khỏi top 5.
- **VER-004** Mọi evidence đưa vào bộ sinh mang nhãn quy chế (hành vi hiện hành, nay là yêu cầu bắt buộc).
- **VER-005** `ADAPTIVE_PLAN_PROFILE=PLANNER_V1 | DERIVED_V1 | UNIFIED_V1`: router quyết định phạm vi/hỏi lại/nhánh/
  `(V_q, mode)`, planner chỉ quyết định chuỗi toán tử. Mặc định `PLANNER_V1` (hành vi hiện hành).
- **EVAL-VER** Chỉ số rò rỉ phiên bản (VLR@5, VLR_ctx, VLR_cite, SVP, ARA) tính trong `eval_harness`, chỉ dùng nhãn gold
  khi chấm.

Router `V4`, Hybrid, Tree, LRG, embedding, gold, scorer và judge không đổi. Profile `BOOKINDEX_V3`/`MAP_REDUCE_V1`/`V6`
(mục dưới) vẫn OFF.

## 20/10/2026 — T157 BookIndex v3, BookRAG theo paper (ADR-0109), OFF tới gate

Theo [ADR-0109](../decisions/0109-bookindex-v3-paper-bookrag.md): hai nhánh có vai trò riêng do router giao —
HYBRID_RAG cho tra cứu đơn giản/độc lập trong 1–3 quy chế; HIERARCHICAL_RAG cho suy luận, xuyên văn bản, dẫn chiếu,
cấu trúc/tổng hợp. Profile `BOOKINDEX_V3` thay Graph v2 bằng BookIndex v3 = Tree + Legal Rule Graph v1 + GT-Link
(concept → node cây, dựng tất định). Workflow BookRAG theo paper: planner (category SINGLE_HOP/MULTI_HOP/
GLOBAL_AGGREGATION + intent) → Formulator (Decompose, Extract concept) → Selector mềm (Select_by_Entity,
Select_by_Section, Filter_Range) → Reasoner (PPR trên LRG ∥ dense+BM25+RRF → Skyline) → quan hệ (dẫn chiếu, mapping
phiên bản) → Synthesizer Map/Reduce (`MAP_REDUCE_V1`). Planner, chọn mục, Map, Reduce dùng vai trò DEEP (thinking).
Router `V6` mô tả phân vai trên. Mọi profile OFF mặc định; mốc V4 + `GRAPH_PRIOR_V1` + `PLAN_SOLVE_V1` + thinking.
Hợp đồng `RULE_GRAPH_EXPAND_V1` ở mục 18/10 dưới đây được thay bằng `BOOKINDEX_V3`.

## 18/10/2026 — T150 Legal Rule Graph v1 (ADR-0104), DESIGN

Graph/mapping được xây lại thành Legal Rule Graph v1 ("Graph v3" trong trao đổi; tên chính thức tránh trùng
Graph v3/v4 lịch sử ở INDEX-024/030) theo [schema](legal-rule-graph-v1-schema.md) (INDEX-035). Tree, corpus,
embedding, Hybrid, router V4 không đổi. LRG chỉ dùng ở nhánh HIERARCHICAL_RAG qua profile OFF tới gate
(`RULE_GRAPH_V1`, phụ: `RULE_GRAPH_EXPAND_V1`). Graph v2 (INDEX-034) giữ làm mốc đến khi có quyết định promote.

## 17/10/2026 — T145 router chọn bằng thực nghiệm, sinh đáp án có graph (ADR-0102)

Theo ADR0102: BookRAG dùng
`GRAPH_PRIOR_V1` graph-pool; router V3 hoặc V4 (ý tưởng gốc: tra cứu → Hybrid, xuyên văn bản/suy
luận/tính toán → BookRAG) chọn theo đo đầu-cuối trên dev; nhánh BookRAG có profile sinh đáp án mới
(OFF tới gate): khối bản đồ căn cứ dựng tất định từ Graph v2 + mapping (chỉ quan hệ trong context,
trỏ E#, không phải căn cứ pháp lý), Plan-and-Solve, few-shot tự viết. Judge DeepSeek V4.1 Flash API
chính thức, provisional. Mục 5.3 (router chọn Hybrid cho đối chiếu độc lập) sẽ được thay khi router
mới được nhận.

## 17/10/2026 — T144 BookRAG dùng graph như prior (ADR-0101)

T143 FAIL vì cách BookRAG dùng graph (skyline coi PPR ngang text; gộp subquery bằng nhau),
không vì dữ liệu Graph v2. Theo [ADR0101](../decisions/0101-bookrag-graph-usage-and-ranking.md),
nhánh Hierarchy có profile `BookRAGRankingProfile` (mặc định `SKYLINE_LEGACY`): fusion text +
β·graph, câu hỏi gốc trọng số cao hơn subquery, đồng thuận phiên bản λ qua `CORRESPONDS_TO`.
Profile mới OFF tới gate dev ADR-0100; Hybrid, Tree, Graph v2 không đổi.

## 17/10/2026 — T143 Graph v2 nâng cấp có cấu trúc (ADR-0100)

Theo ADR0100, graph được nâng cấp
bằng relation `CORRESPONDS_TO` (INDEX-034) nối cùng quy định/khái niệm giữa các quy chế
2010/2014/2022. Ứng viên do rule tất định đề xuất, chỉ vào graph khi có quyết định rà
nguồn; phần này thay thế INDEX-003/INDEX-011/INDEX-021/INDEX-033 **chỉ đối với
`CORRESPONDS_TO`**, các relation khác giữ nguyên yêu cầu cũ. INDEX-018 giữ nguyên.
Bundle mới bất biến, chưa kích hoạt; T128 vẫn là bundle serving cho tới quyết định
promote. Hybrid không dùng graph. Router chỉ đổi sau gate dev (ADR-0100). Cách 2 (xây
lại graph) chỉ mở khi cách 1 không đạt gate.

## Phạm vi hiện hành16/10/2026 — không training, không ACD

[ADR0097](../decisions/0097-remove-training-acd-scope.md) hủy hẳn fine-tune,
SFT/QLoRA/Base–SFT và ACD theo user. Không giữ module, câu hỏi nghiên cứu,
acceptance hoặc dependency training. Final evaluation tập trung so các RAG
trên cùng model API và phân rã thành phần; fixed evidence vẫn dùng cho kiểm
soát thực nghiệm, không gắn với training. T39–T44/T53/M1 không còn backlog.
Các checkpoint/ADR lịch sử dưới đây giữ nguyên nguồn gốc, phần nhắc giữ/hoãn
training hoặc ACD đã được quyết định này thay thế; không là yêu cầu hiện hành.

## 15/10 — T130C approved experimental implementation

User duyệt ADR0093
và contract, gồm missingFacts và envelope
A→B. Code/profile đang kiểm thử; default LEGACY và T128/router/Hybrid/Hierarchy
giữ nguyên. Không promotion/quality claim. Mục chờ concrete approval bên dưới
là checkpoint thiết kế đã được quyết định này thay thế.

## 15/10/2026 — T130B/T131C design complete, proposed profile chưa triển khai

Contract ANSWER_LED_V1 và ADR0093
PROPOSED chốt candidate cho một thử nghiệm common answer workflow. Thay đổi
gate và public clarification extension còn chờ user duyệt concrete contract;
runtime vẫn LEGACY/Hybrid+Hierarchy+router/T128/pinnedAITeamVN. Không tự suy
gate-equivalence từ giữ source validators; ranking không đổi trong candidate.
T130C controls, T132qualification/contribution và finalquality cònOPEN.

## 15/10/2026 — T130A/T131A–B/T132A diagnostic complete, runtime giữ nguyên

User chốt T128full-reviewed cùng Tree/citation hiện có và pinnedAITeamVN, duyệt
đợt chẩn đoán. Đã kiểm60workflow/120stages,45same-family rank cases exactparity
vớiT129 và120judgeinputs/27savedphysicalresponses. Report
ghi shared answerability/verifier failures, stage rank degradation và judge
omission dù reference đầy đủ. Không đổi kiến trúc/contract/gates/quality bar.
Đề xuất answer-led common workflow còn chờ T130B concrete contract/ADR/approval;
không suy diagnostic là quyền implementation/live hoặc proof vượtbaseline.

## 15/10/2026 — T129 data-impact diagnostic, không đổi kiến trúc

Default data vẫn T128 dưới đây. Pilot12×5 đã đo60workflows/412Qwen và120saved
stages/27DeepSeek: Adaptive old/new Strict5/12, nativeHybrid5/12, chưa có quality
gain. Không đổi model/prompt/gates/scorer hoặc promote failed profiles.
Trusted typed bundle override chỉ cho factory evaluation, không env/HTTP switch.
Report và next plan T130–T132
ghi rõ mọi contract simplification mới chỉ PROPOSED; cần ADR/spec/approval riêng,
không coi đây là quyền bỏ verifier, đổi quality bar hoặc mở budget mới.

## 15/10/2026 — T128 full graph review; trạng thái hiện hành

Theo ADR0092/user-delegated primary review, config serving trỏ
`bookrag-aiteamvn-2048-v1-full-reviewed-20261015`. Rà đủ 3.667 node/2.726 semantic
edges và ownership/mapping; sửa 38 node, retire 6, reject thêm 179 edges, retype 3.
Serving còn 3.661 node/2.540 semantic edges. Tree/citation/mapping giữ nguyên;
28 label rows re-embedded bằng pinned local AITeamVN, các vectors khác nguyên.
Parent T127/original giữ nguyên. Full ledger/receipt và source ambiguities:
report.

Không đổi router + Hybrid + Hierarchy, public citation, prompts/guards, corpus,
gold/scorer hoặc OFF profiles. Review AI không là legal certification hay quality
gain đã đo; T109/T116quality/finaleval vẫn OPEN, T121B failed/OFF giữ nguyên.

## Lịch sử T127 — pointer/coverage được ADR0092 supersede

Theo ADR0091/user-delegated review, config serving chuyển tới
`bookrag-aiteamvn-2048-v1-reviewed-20261015`.11cạnh sửa (7reject/4retarget);
tree/citation/mapping/entity vectors giữ nguyên byte. Không đồng nhất structural
PASS hoặc11cạnh sửa với toàn graph đã semantic approved, hoặc tăng điểm đã đo.
T121B CLOSED_FAILED_EXPERIMENT/OFF; các mục approved/implementing bên dưới là
lịch sử trước disposition, không là quyền resume. T109/T116quality vẫnOPEN.

## 15/10/2026 — T121B approved prototype, experimental OFF

User duyệt concrete contract/conditional envelope ADR0090 ngày14/10. B2 có
catalog/reference compiler, private versioned audit và runtime/common consumers;
chưa promote hoặc đo chất lượng. LEGACY source/domain validators và public API
giữ nguyên; chỉ source representation ở post-retrieval clarification thay đổi.
DefaultOFF; controls48 sau technical/freeze gates, PASS mới matrix400/judge720.
Giữ một hypothesis và mọi stop/denominator; không tự mở can thiệp mới nếuFAIL.
Trạng thái pending ở mục dưới là lịch sử trước approval, không phải hướng hiện hành.

## Lịch sử14/10 — T121B source-reference profile PROPOSED, trước approval

Contract B1/
ADR0090 đề xuất
một thay đổi catalog+wire cho clarification; common baseline cũng dùng, không
thêm knowledge/rule annotations hoặc retrieval branches. Server materialize
reference rồi chạy domain/source checks. Chỉ đề xuất private server quote-size/
audit contract và new live envelope; cần approval cụ thể trước implementation.
Giữ legacy/defaults và mọi frozen results; không tự promote hoặc cho phép một
literal source reference thay chứng minh reasoning. T121B1analysis đã làm,
B2/B3 chưa bắt đầu; mục tiêu retrieval+judge và các gate hiện hành giữ nguyên.

## 14/10/2026 — T113F hoãn; mục tiêu đầu-cuối điều khiển T121B

Theo rà bằng chứng,
không tiếp tục đề xuất ruleengine T113F làm critical path. Thiết kế chưa triển
khai, status DEFERRED_NOT_SELECTED_FOR_PRIMARY_OBJECTIVE; không đổi kiến trúc
hoặc scope pháp lý hiện hành. T121B tiếp audit[x] → chọn một can thiệp tổng quát/
đối chứng → sau approval mới prototype chung và paired measurement → khóa cấu
hình/giữ-bỏ. Điều kiện triển khai/live/gates vẫn theo plan/todo và protocol mới.
Không đồng nhất common pipeline improvement với Adaptive superiority; đánh giá
cả retrieval và judge, giữ provisional và exposure của dữ liệu. Không mở lại
T113E hoặc thay kết quả T121A. Runtime/defaults trong lần cập nhật này giữ nguyên.

## T113F trước rà mục tiêu — lịch sử, không còn là bước tiếp theo

T113F contract và
ADR0089 PROPOSED đề xuất typed
predicate execution ở answer stage, không thay hai retrieval branches/router.
Đây là source-annotated/corpus-specific adaptation có phạm vi hẹp; Qwen fact/intent
binding vẫn có thể sai. Chưa triển khai hoặc promote, chưa duyệt private schema/
rule artifact/repair semantics/live32slots. Đặc tả dừng ở user review trước code.
Runtime và T113E outcome bên dưới không thay đổi; không suy batch mới từ cap dư.

## 14/10/2026 — T121A diagnostic xong; T113E thử nghiệm FAIL, giữ OFF

T113D COMPLETE_VERIFIED_OFFLINE và T121A1–A4 COMPLETE_DIAGNOSTIC:200rows/
360stages, không có bằng chứng Adaptive vượt baseline sau điều chỉnh contrasts.
Báo cáo. User duyệt tiếp tục
hướng T113E; contract v1 và
ADR0088 ACCEPTED
đã thực hiện theo envelope được duyệt:27slots/136Qwen/0judge, dừng nguồn phát
hiện criticalfalsePASS,21NOT_RUN không resume. Disposition.
Implementation/technicalverification đạt, qualityFAIL; không promote. R1/researchprofilesOFF,
giữ Hybrid+Hierarchy+router, nguồn/index/gold/scorer và quality gates.
Các trạng thái “T121A đang triển khai/chưa live” hoặc “T113E chờ live” là checkpoint trước đó,
được phần này supersede; không sửa historical freezes/outputs/metrics.

## 14/10/2026 — Củng cố thống nhất trước contribution ablation

ADR0086 xác nhận giữ
Hybrid + Hierarchy/BookRAG + LLM router, tạm dừng mở rộng tính năng. Thứ tự hiện
hành: T113D shared source/ID/error contracts và technical/reproducibility gate →
T121A nativeHybrid/internalHybrid/forcedHierarchy/actualRouter paired measurement
→report rồi mới chọn tối đa một hypothesis tiếp. Không thay branchHierarchy bằng
baselineGraph, không giả định hoàn tất backlog sẽ bảo đảm thắng baseline.

T113D consolidation đã COMPLETE_VERIFIED_OFFLINE14/10; T121A harness đang triển
khai, new live chưa chạy. Receipt.
Giữ Qwen4B EmpirioLabs/
officialDeepSeek judge/temp0, AITeamVN/corpus/gold/index; T109/T116quality OPEN,
T118–T120/reviewer hypotheses chờ report. Không chạy code mới dưới freezeT117;
new protocol/sample/caps/stops/statistics/review cần chốt trước inference.
Plan,
task acceptance.

## 13/10/2026 — diagnostic v6 gate/freeze được duyệt

ADR0085 chốt disposition C2: shared answer contractv3, không đổi Adaptive hoặc
runtime legal guards; handled role-output/semantic mistakes được giữ làm outcomes
trong phép đo chẩn đoán. Smoke cần parity/hạ tầng/lineage/web và grounded draft
mỗi method. Protocol v6
pin same sample/scorer/budgets/review; v5 FAIL giữ nguyên. Freeze/offline tests
không mở batch200 hoặc đóng T109/T116 quality; cần live gate receipt mới.

## 13/10/2026 — shared answer contract v3 được duyệt triển khai

Theo ADR0083 và contract v3: runtime tính document
claim indices từ validcitations độc lập R1; source-bound readiness release cho
personalpending chưabiết, conditionalconstraint giữ qua generation/repair/verifier.
Commonbaseline parity, không model/data/retrieval/publicHTTP union changes.
Implementation/test không là semanticreadiness; frozenv5/R1/protocol giữ nguyên,
future measurements cần profile/freeze mới, không reset failedsmoke.

## 13/10/2026 — replan sau R1, chưa đổi runtime hoặc gate live

User yêu cầu rà task/điểm nghẽn và cập nhật kế hoạch. Plan hiện hành
tách audit offline, sửa common guard, technical readiness và đề xuất diagnostic
protocolv5. T109/T116 R1 dừng theo ADR0080, profilesOFF; v5 là thay đổi dependency
phải review trước live, không thay frozen v4. Giữ kiến trúc hai nhánh/provider/
corpus và quyền user-approved300 của ADR0079; không tái rà dataset trong replan.
Bằng chứng/mapping backlog.

## 13/10/2026 — user-confirmed approval và khóa development benchmark

ADR-0079:
user xác nhận toàn bộ300 đã duyệt và không cần rà lại; T111 đóng theo phạm vi
phê duyệt nội dung + exact-source lock. Approval sidecar riêng, source/status/
schema/Tree/corpus/QC snapshot giữ nguyên. DEVELOPMENT_REUSED/heldOutfalse,
independent final NOT_CERTIFIED; không tự mở T109/T116/T115/T117 quality gates.

## 13/10/2026 — versioned judge instruction, hai calibration batches có điều kiện

ADR-0078:
T116D `EXPLICIT_FRAMEWORK_V2` opt-in, legacydefault/hash/rubric giữ. User duyệt
same32inputs rồifresh32/8families khác chỉ nếu batch1PASS, cap128attempts cảhai.
Hai label/source sets freeze trước outputs, sameFA0/FR≤2/0errors. Không case
hardcode/relabel/sweep; không tựpromote comparisonjudge/final/human gold.

## 12/10/2026 — T116 delegated AI review theo quyền user

ADR-0077 chỉ cho
T116 development: AI source/reference/axes review với provenance riêng,
không HUMAN_REVIEWED. Default human readiness giữ, AI cần authorization/hash
và explicit opt-in. Giữ pilot32/8families/16+16, rubric/model/temperature0 và
StrictFA0/FR≤2/0errors. Có quyền T116C tối đa64attempts trong yêu cầu hoàn thiện
T116 hiện tại; không mở final hoặc suy human gold/superiority từ AI calibration.

## 12/10/2026 — ưu tiên nền đánh giá và timebox T109

ADR-0076
ưu tiên protocol consolidation, offline judge-calibration preparation, QC/reviewer
và outline luận; T109 OPEN/defaultOFF, không thay gates. T116 dùng DeepSeek
official/temperature0, nhãn source/reference/axes do người rà chốt trước live;
packet offline không là calibration PASS/gold approval. Không infer approval
budget/statistics hoặc live judge từ approval đổi thứ tự task.

## 12/10/2026 — T109 integrated completion attempt

ADR-0075
giữ premise schema/quality gates, sửa prompt kiểm chính kết luận đích và shared
correction với allowlisted field/constraint diagnostics. Không thêm call/model;
giữ two attempts, defaultOFF, ownership và semantic checks. Một frozen batch
exact8controls phải đạt trước full workflows/web-SSE; không tuning từng ca hoặc
đánh dấu T109 hoàn tất khi chỉ unit/schema PASS. User yêu cầu triển khai liên tục;
nếu không đạt phải báo rõ limitation, không âm thầm giảm acceptance.

## 12/10/2026 — premise grammar tương thích, server acceptance giữ đủ

ADR-0074
được user duyệt sau schema HTTP400. Development premise request dùng grammar
subset, không contains/uniqueItems; full RULE/FACT/unique/status/check/code
acceptance vẫn ở server. Prompt phân biệt hai schemas; giữ strict attempts,
legacy/defaultOFF, source/semantic gates. Fixed8controls phải source-audit trước
G4; không suy legal correctness từ grammar/schema PASS.

## 12/10/2026 — premise-bound review đã được duyệt, development only

ADR-0073 và
contract thử indexed RULE/FACT anchors
với compact premise/check output. DefaultsOFF, không thay historical profiles;
one-call/claim và two-attempt cap, local/holistic gates giữ. Source binding không
chứng minh legal semantics. Offline/live gates phải kiểm trước G4/promotion.

## 11/10/2026 — source-first reasoned local review, development only

ADR-0072 bổ sung
Python opt-in đọc cited sources trước claim, schema source-first và lý do cho
local flags FAIL. Yêu cầu isolated/server-owned review; giữ toàn bộ verdict,
source isolation, attempt bounds và holistic audit. Không coi paraphrase/reason
là chứng minh đã kiểm pháp lý. Runtime opt-in
`development_source_first_review=True` cần `development_source_review=True`;
common native workflows kế thừa cùng policy. Không env switch hoặc promote web
mặc định; source-audited positive/negative controls phải đạt trước full workflow.

## 11/10/2026 — holistic audit sau local FAIL, development only

ADR-0071
giữ audit toàn context trong isolated verifier sau local output hợp schema dù
verdict FAIL. Local FAIL không được audit PASS cứu; source warnings là private
phản biện không tin cậy cho repair, không legal proof. Giữ schema/attempt bounds,
legacy fail-fast, deterministic/error stops và default web. Fixed-input live
diagnostic phải được source review trước full workflow/promotion.

## 11/10/2026 — nominated-source backfill, development only

ADR-0070
cho phép tận dụng phần tổng byte budget còn dư để giữ thêm whole sources đã
được bounded scan đề cử. Không thêm ngoài nominees, không tăng budget/calls hay
sửa text/provenance/native ranks. Smallest-whole-first là packing heuristic,
không chứng minh relevance/completeness. Development opt-in; web/comparison
mặc định không đổi. Full answer/source audit vẫn phải đạt trước promotion.

## 11/10/2026 — bounded DEEP thinking diagnostic đã được duyệt

ADR-0069 cho phép thử
thinking budget1024 chỉ DEEP qua opt-in Python. Default web và comparison
non-thinking giữ nguyên; decision/FAST/planner và judge không đổi. Paired saved
inputs phải giữ context/prompt/schema, source review sau chạy; không coi flag
thinking hoặc schema PASS là legal correctness/readiness.
Diagnostic đã đo nhưng negative/error gates chưa đạt; giữ default OFF.
Receipt và phạm vi.

## 11/10/2026 — T109 bounded scanning / isolated review, development only

ADR-0068
cho phép scan nhỏ, bảo toàn nominees vừa quota, review riêng từng claim và
private repair feedback. Pending clarification được review trước answer focus,
bao gồm hoãn Hybrid answer packing; answer budget không đổi. Native baseline
retrieval giữ riêng, shared answer contract phải parity. Default OFF; live
controls chưa đạt nên T109/C1 vẫn mở. Receipt và blockers.

## 11/10/2026 — T109 server-owned source witnesses, development only

ADR-0067 thay
việc model chép định danh/quote bằng source indices caller-owned trong profile
development. Ownership, byte budget, bounded attempts và semantic gates giữ nguyên.
Parser inline calculation chỉ cho phép phương trình hữu hạn được kiểm exact,
không coi format lỗi là số học sai. Chưa promote web.

## 11/10/2026 — T109 source selection / rule review development

ADR-0066
cho phép thử source selection trên candidate pool và quote-bound verifier, default
tắt. Giữ nguyên source text/metadata, byte budget, hai nhánh và quality gates.
Không promote hoặc coi quote nguyên văn là chứng minh kết luận đúng trước live controls.

## 11/10/2026 — T109C3 server-owned coverage, development only

ADR-0065
định nghĩa opt-in generation contract không yêu cầu LLM đánh số claimIndices.
LLM vẫn khai báo status/missingInformation cho đủ requested documents; server
derive links từ citation canonical đã validated, từ chối contradictory status,
missing/extra docs và invalid citation. Không tự sửa output contract cũ.
Default runtime/web/comparison giữ legacy; public API và semantic gates không
đổi. Fixed-input stage confirmation chưa là legal/readiness PASS. T109C3 còn
source selection và rule/fact/source review trước promotion/T116/T117.

## 11/10/2026 — Common comparison heading presentation

Theo ADR-0064, user
duyệt biểu diễn heading canonical chung cả4methods, giữ scorer/cases/native
retrieval/index. Policy post-selection chỉ thêm source heading fragment, count
vào36000bytes và giữ raw context; không thêm legal body. Callback opt-in chỉ ở
COMMON_WORKFLOW comparison, production web không đổi. Snapshotv3 mới/policyhash
giữ v1/v2/history; header approval không là full protocol/live/gold approval.
Receipt.

<!-- PLAN-20261010-START -->
## 10/10/2026 — Điều chỉnh phạm vi/provider, chưa thay runtime

[ADR-0063](../decisions/0063-empiriolabs-small-model-evaluation-scope.md) có hiệu lực
với kế hoạch mới: Qwen3.5-4B/EmpirioLabs cho query-time; DeepSeek chính thức
`deepseek-flash`, temperature 0 cho judge; giữ Modal disabled. Không fine-tune,
không Base–SFT, không ACD trong đợt này. Các yêu cầu adapter/SFT phía dưới là lịch
sử đang hoãn, không được dùng để chặn bàn giao phần RAG đã chốt mới.

Không thay corpus, encoder, index hoặc Tree/Graph/Mapping trong migration.
Runtime hai nhánh vẫn giữ; phần anchor-guided Hierarchy/router trong
kế hoạch là nghiên cứu có điều kiện, chưa
được promote. Không tái dùng semantic coverage gate T103 đã FAIL hoặc hạ gate.

Provider adapter phải phân biệt capability thật với contract host Modal;
giữ schema/citation/finish-reason validation và error trace. Migration không
có nghĩa demo đã hoạt động: cần mock contracts, live smoke được cho phép và
rebaseline cùng provider trước kết luận chất lượng. Protocol T110 sẽ khóa cách
so retrieval units, budgets, answer stages và judge; không đổi scorer sau khi xem
test để làm tăng điểm. Roadmap chỉ là kế hoạch; current.md ghi trạng thái thực tế.
<!-- PLAN-20261010-END -->

## 08/10/2026 — Modal tạm dừng theo yêu cầu người dùng (T105)

Dừng vì chi phí; Qwen và reranker đều stopped/tasks0, container inventory[].
Giữ source/Secrets/Volumes, không tự chọn provider thay thế. Query-time Qwen
remote hiện không khả dụng. Deploy và billable launchers mặc định bị khóa;
chỉ bật lại có chủ ý bằng EDU_LAW_MODAL_ENABLED=1 sau yêu cầu mới của user.
Receipt / cách dùng lại.


## Independent coverage verification — ADR-0062 / T103

Development-only one-requirement/source-bundle verifier với source span IDs,
scope/conditions/uncertainty checks.48controlled source-checked cases chỉ ở
eval, not human reviewed/gold. Không labels/reference answers trong prompts.
Gate falseSUPPORTED0/24 + sensitivity>=22/24 + zero provider/schema failures
trước deterministic<=5-unit selector và bounded gap retrieval. FAIL skip các
bước sau; defaultFUSED/supportDISABLED/router/corpus/QLoRA/ACD giữ nguyên.
Plan,
decision.

08/10 outcome:48controls/0errors, falseSUPPORTED6/24 và truecomplete22/24;
gateFAIL, selector/gap/answer/fresh SKIPPED_BY_VERIFIER_GATE. Chưa nối online
verifier, defaults không đổi. Results.

## Serving compact JSON — ADR-0061

Pinned vLLM0.30.0 dùng xgrammar disable_any_whitespace=true cho structured
JSON; giữ strings/schema/EOS/output budgets và strict incomplete-output rejection.
Không sửa prompt/gold để chữa whitespace loop. T102 v3 freeze dùng policy này;
support default DISABLED. Decision.

## Span-reference experiment — ADR-0060 / T102

Opt-in SPAN_SUPPORT, defaultDISABLED; model chọn deterministic source span IDs,
code derive anchors/quotes nguyên văn và kiểm ownership. Spans annotate full
text, không thay evidence/citation/scoring units. Reuse strict AND-group guard;
refs chỉ provenance, chưa semantic sufficiency. T101 mode/artifacts giữ nguyên.
Saved paired và fresh actualrouter đo reliability/coverage với đủ mẫu số.
Plan.

T102 COMPLETE08/10: saved/fresh audits PASS; fresh Adaptive91,19%@5(n87),
Hybrid95,40%; same-trace+1,53pp nhưng CI đi qua0/support chưa đủ. Không promote,
support defaultDISABLED; serving fix ADR-0061 giữ.
Results.

## Requirement support development — ADR-0059 / T101

DefaultDISABLED; opt-in planner tạo question-grounded rule requirements và
support role kiểm nhómAND ID/quote theo từng requirement/requested document.
Đưa unionproof≤5 lên trước chỉ khi tất cảsupported/hợp lệ; giữ nguyên evidence
còn lại. Support missing/invalid/oversized/provider error giữFUSED với diagnostic.
Planner invalid schema/anchor trả retrievalERROR; saved-context ablation giữ
context cũ để tách riêng order effect, không đại diện runtime success. Visible quotes
không chứng minh semantic sufficiency. Chưa thêm gap retrieval trước validation.
Giữ router/Hybrid/Book/index/gold/scorer/citation verifier/ACD/QLoRA.
Plan.

## Facet-aware family selection development — ADR-0058 / T100

FUSED default; opt-in FACET_COVERAGE chọn nguyên families còn fit36KB theo
marginal coverage proxy từ per-subquery ranks hiện có. Một facet/thiếu trace
fallbackFUSED; không thêm model/rerank, không đổi units/gold/router. Proxy không
phải legal sufficiency. Exact canonical baseline replay và paired gates phải
đạt trước fresh/promotion. Plan.

07/10: T100 saved experiment NEGATIVE_SAVED, Adaptive/Book @5 giảm2,87điểm%;
full/evidence sets giữ nguyên. Không promote, FUSED default; fresh/gap skipped
theo gate. Report.

## Vietnamese cross-encoder development 07/10/2026 — ADR-0057 / T99

Thử AITeamVN/Vietnamese_Reranker pinned trên Modal, opt-in sau final selection
cho cả Hybrid/BookRAG; DEFAULT DISABLED, T98 off. Question + intact evidence only,
không gold; long passages score toàn windows rồi MAX về unit, không truncate
generator text. Giữ router/clarification/provenance/index/QLoRA/ACD. Saved ablation
và fresh gate phải đạt trước thay selection/budget. Chưa ngụ ý triển khai hoàn tất
hoặc thắng baseline. ADR,
acceptance.

07/10: implementation và saved A hoàn tất; Adaptive/Book @5 giảm, zero failures/
full coverage loss. Fresh/answer/budget SKIPPED_BY_GATE, classifier DEFAULT
DISABLED. Kết quả và nguyên nhân.

## Rerank development 06/10/2026 — ADR-0056 / T98

BookRAG có opt-in rerank bằng Qwen hiện có, mặc định DISABLED. Input riêng question
và visible evidence, không gold/reference/caseId. RELEVANCE hoặc FACET_COVERAGE
chỉ đổi thứ tự atomic units sau selection, không đổi text/coverage/provenance/
budget hoặc router. Loại proof ID/quote/facet lỗi; gộp annotations hợp lệ cùng unit
không nhân đôi hoặc cộng relevance. Schema/provider lỗi hoặc không còn proof hợp
lệ giữ thứ tự cũ với fallback rõ. Role RERANK Qwen riêng, output budget 2048.
Saved paired ablation trước, mới đo qua router nếu có lợi; bộ đã xem là development.
Contract/acceptance.

07/10: T98 đã hoàn tất A/B; fresh B giảm @5, không promote. Rerank tiếp tục
DEFAULT DISABLED; không thay router hoặc units để làm đẹp điểm. Đây là kết quả
development âm, chưa có answer/held-out validation.
Report.

## Judge consistency 05/10/2026 — ADR-0055 / T86E

Sau frozen full-answer run/audit, chấm bổ sung toàn bộ saved inputs khác biệt
bằng cùng judge/rubric/context policy. Identity dùng exact system/user prompt và
canonical citation metadata; cùng input nhận cùng kết quả, giữ case/stage/variant.
Không selective rejudge/best-of, không gọi lại workflow hoặc thay raw scores.
Artifact/lineage/evaluator hash riêng; no-answer zero, failures INCOMPLETE và đủ
mẫu số. Dedupe không thay human review hoặc chứng minh semantic correctness.
ADR-0055,
T86E.

## Clarification có căn cứ 05/10/2026 — ADR-0054 / T86

Pre-gate đề xuất pending/context; required chỉ được chốt sau router/retrieval
với requirement gắn slot và quote evidence thực, không thể trả theo điều kiện.
Không có evidence thì abstain. BookRAG chọn trên toàn merged union đã bounded
theo subqueries trong text budget hiện hành. Router-only diagnostic báo riêng.
Full-answer fixed branches giữ domain/clarification/verifier và không escalation.
ADR-0054,
plan T86.

## Cải tiến căn cứ 04/10/2026 — ADR-0053 / T84

Giữ router Hybrid/BookRAG; clarification phân biệt lookup/xét riêng điều kiện
với áp dụng toàn hồ sơ. BookRAG atomic nhóm khoản/điểm, text budget cùng nghĩa
Hybrid, relevance trước support ancestors, lexical bổ sung trên index đã khóa.
Metric fragment-aware version riêng, trace plan/family/packing/fallback và paired
run cùng scorer. Generation nhiều văn bản có internal `documentCoverage`:
claim index phải dẫn nguồn của từng requested document, hoặc khai báo nguồn
thực sự thiếu. Kiểm tra local/retry trước verifier, giữ sections và public
response; không coi document coverage là chứng minh đúng pháp lý.
Output viết sections trước coverage để tránh dự đoán indices của claims chưa
có; giới hạn schema theo số question parts, kiểm indices unique/bounds local.
ADR-0053,
acceptance/trạng thái T84.
Cấu trúc đích này chưa ngụ ý implementation hoàn tất hoặc thắng baseline.

## Làm rõ đánh giá retrieval 04/10/2026 — toàn Adaptive qua router

Metric retrieval chính phải đưa từng câu/context qua clarification và LLM
router production, chạy Hybrid hoặc Hierarchy/BookRAG theo nhánh được chọn,
kể cả escalation, rồi chấm selected context cuối sau scope/coverage/budget.
Không ép nhánh theo nhãn, ghép bằng chứng hai nhánh hoặc lấy kết quả tốt hơn.
Grounded bị route sai không được bỏ khỏi mẫu; behavior không-grounded báo riêng.
Group Recall@5/MRR@5/finalContextRecall là scorer chung, không chỉ định kiến trúc.
Thí nghiệm ép Hybrid/BookRAG chỉ là ablation riêng, không thay điểm Adaptive.
Protocol và trạng thái.

## Cập nhật 04/10/2026 — ADR-0052 / T82

Query-time có JSON schema riêng cho generator/verifier và correction schema có
giới hạn tại role bị lỗi. Lỗi cấu trúc verifier không trở thành verdict pháp lý.
Grade/thang điểm không cần chọn quy chế để tra cứu theo cả ba bản. Hybrid FAST
được dùng literal anchor cho câu đổi một điểm chữ đơn giản, giữ toàn điều, đủ
scope và fallback context rộng khi điều kiện không rõ. Không dùng đáp án gold,
không bật reranker hoặc thay cấu trúc Adaptive. Selected text giữ nguyên;
generator/verifier đều nhận nguyên excerpt của citation; thử nghiệm dedup
bằng span đã rút lại do C+ bị dẫn sai nguồn. Schema ràng buộc cặp evidenceId–nodeId theo input.
Tổng usage và prompt/total token lớn nhất mỗi call được báo riêng, không bao gồm
output reserve chưa dùng. ADR-0052,
plan/verification.

## Cập nhật 03/10/2026 — ADR-0051 / T81

Host Modal L4 đã deploy, readiness/provider smoke đạt theo plan T81.
Serving chọn online FP8 per-tensor W8A8, BF16 residual/KV, Qwen3.5-4B cùng revision
đã khóa và total native context 262144. Supersede mục tiêu serving BF16 của T80;
không đổi retrieval/corpus/embedding/GENERAL_LLM refusal/citation hoặc QLoRA 2B/4B.
Capacity/latency/workflow live ghi ở báo cáo;
quality và workflow-wide deadline vẫn cần acceptance riêng.
Host có auth, strict JSON/stop, full-template budget, busy/deadline/disconnect và
dedup trong một container. ASGI deadline 300s sau endpoint 120s/140s timeout;
Modal HTTP 303 sau 150s chỉ được client theo để GET kết quả cùng origin/path,
tối đa bốn lookup trong thời gian còn lại của call, không gửi lại generation.
Không cắt context để
né giới hạn. ACD là decoding experiment tương lai, không thay QLoRA hay baseline.
Xem ADR-0051, runbook.

## Cập nhật 03/10/2026 — ADR-0050 / T80

Đã ngừng host Colab/ngrok theo yêu cầu, gỡ serving implementation, notebook,
pins và test host. Giữ Qwen3.5-4B query-time remote client/factory và toàn bộ roles;
DeepSeek data-building/judge offline, Adaptive Hybrid/BookRAG và QLoRA không đổi.
Modal là nền tảng dự kiến, chưa triển khai hoặc kiểm chứng trong task dọn này.
BF16/native context 262144 vẫn là mục tiêu; cần đo active GPU budget/VRAM/latency,
không suy full-context fit từ trần model hoặc mock tests. Giữ JSON/truncation/
context/service error và citation gates; không fallback thương mại.
Contract client remote ghi giao thức hiện có;
ADR-0050 supersede phần
hosting/vận hành ADR-0045–0049. Lịch sử triển khai ở `docs/archive/colab/`;
các live gates nền tảng cũ bị hủy, quality/latency/deadline cho host mới vẫn mở.
Các đoạn query-time DeepSeek/FPT bên dưới là lịch sử, không đổi policy hiện hành.

## Cập nhật 02/10/2026 — ADR-0044 / T78I

Router phân biệt tra cứu độc lập với phụ thuộc giữa căn cứ (multi-hop), không
theo số văn bản/tình huống cá nhân hoặc phép tính đơn giản. Requested documents
trong question được bảo toàn qua cohort/context và các lượt phân tích lại.
Năm cohort/nhập học không được thêm vào danh sách năm quy chế. Fallback online
là Hierarchy-only, không BOTH. Xem ADR-0044.

## Cập nhật 02/10/2026 — ADR-0043 / T78

LLM router chọn Hybrid dense + BM25 + RRF hoặc Hierarchy/BookRAG. BookRAG là
implementation nhánh Hierarchy, không thay cả Adaptive. Scope nhiều văn bản
không tự ép Hierarchy; tra cứu/so sánh trực tiếp có thể dùng Hybrid. Output Hybrid
hợp lệ được giữ; low-confidence/invalid fallback Hierarchy. Hybrid thiếu evidence/
document coverage được nâng một lần có trace; không dùng BOTH thường trực.
Giữ generator/verifier/repair có giới hạn và model AITeamVN đã pin.
[ADR-0043](../decisions/0043-khoi-phuc-adaptive-hybrid-bookrag.md) thay policy
single-retriever bên dưới; status/todo ghi tình trạng triển khai thực tế.

## Cập nhật đã chốt 01/10/2026 — ADR-0042

Theo ADR-0042, grounded
runtime dùng một BookRAG-style retriever với AITeamVN 2.048; Hybrid/v4.2/BOTH
được chuyển sang evaluation offline. Clarification, document/cohort scope,
GENERAL_LLM, Citation Verifier và QLoRA không đổi trách nhiệm. Các đoạn mô tả
hai retriever online ở dưới là thiết kế lịch sử, không còn policy runtime.

Profile import BookRAG giữ ontology DOCUMENT/PROVISION/LEGAL_CONCEPT/
APPLICABILITY_SCOPE cùng REGULATES/DEFINED_IN/REFERS_TO/APPLIES_TO/SUPERSEDES/
EXCEPTION_TO. Quy tắc loại EXCEPTION_TO và COHORT_PERIOD của schema cũ chỉ áp
dụng pipeline/baseline lịch sử; không áp vào index BookRAG nhập nguyên bản.
MAPPED_TO là ownership, không phải semantic edge dùng trong PPR. Không tạo
tài liệu thứ tư hoặc đổi citation của 3626/2022 khỏi bản scan canonical.

Context tối đa 36.000 byte UTF-8 sau family selection; 2.048 là giới hạn token
embedding từng text. Không cắt tiếp còn 4/12 evidence mỗi document hoặc gọi
retrieval lại khi repair answer. Review status source giữ nguyên; authorization
activate bundle ghi riêng. Code/artifact/verification hiện hành nằm trong
plan tích hợp.

## Kiểm soát tài liệu

| Trường | Giá trị |
|---|---|
| Tên đề tài | Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng |
| Trạng thái | Phạm vi đã xác nhận; chi tiết kỹ thuật chờ duyệt trước khi triển khai từng giai đoạn |
| Phiên bản | 0.25.0 |
| Ngày cập nhật | 2026-10-03 |
| Chủ sở hữu | Người thực hiện khóa luận |
| Ý định nguồn | `docs/intent/edu-law-chatbot.md` |
| ADR phạm vi corpus | `docs/decisions/0001-khoa-pham-vi-corpus-quy-che-dao-tao-dai-hoc.md` |
| ADR kiến trúc | `docs/decisions/0002-giu-kien-truc-adaptive-tree-graph-rag.md` |
| ADR giới hạn model/deadline | `docs/decisions/0020-gioi-han-qlora-va-deadline-khoa-luan.md` |
| ADR LLM query-time / offline | `docs/decisions/0050-retire-colab-host-before-modal.md` / ADR-0035 cho DeepSeek offline |
| ADR embedding hiện hành | `docs/decisions/0041-chuyen-sang-aiteamvn-vietnamese-embedding.md` |
| ADR prompt và trình bày căn cứ | `docs/decisions/0033-prompt-va-can-cu-doc-duoc-cho-sinh-vien.md` |
| ADR phạm vi đánh giá | `docs/decisions/0021-gioi-han-danh-gia-tang-2-va-3.md` |
| ADR ontology MVP | `docs/decisions/0003-gioi-han-ontology-legal-tree-graph-mvp.md` |
| ADR LLM audit dữ liệu sạch | `docs/decisions/0004-dung-llm-phat-hien-ca-dang-ngo-truoc-khi-publish.md` |
| ADR thứ tự retrieval/benchmark | `docs/decisions/0005-uu-tien-retrieval-graph-truoc-benchmark-day-du.md` |
| ADR model rotation khi audit | `docs/decisions/0006-cho-phep-luan-chuyen-model-khi-resume-qwen-audit.md` |
| ADR LLM extraction graph | `docs/decisions/0007-dung-llm-tao-toan-bo-candidate-entity-relation.md` |
| ADR Standard RAG | `docs/decisions/0008-khoa-standard-rag-hybrid-tren-article-chunk.md` |
| ADR provider graph extraction | `docs/decisions/0009-dung-deepseek-v4-flash-qua-fpt-cho-graph-extraction.md` |
| ADR ngữ nghĩa relation/ngân sách T26 | `docs/decisions/0010-khoa-ngu-nghia-relation-va-ngan-sach-context-t26.md` |
| ADR review/publish graph | `docs/decisions/0011-khoa-review-gate-va-publish-clean-graph-t27.md` |
| ADR Hierarchical RAG/R2 | `docs/decisions/0012-khoa-hierarchical-rag-va-checkpoint-r2.md` |
| ADR ontology/quality Graph v2 | `docs/decisions/0013-cai-thien-ontology-va-chat-luong-tree-graph-v2.md` |
| ADR coverage repair/Graph v3 | `docs/decisions/0014-sua-coverage-va-xuat-ban-graph-v3.md` |
| ADR closed coverage/Graph v4 | `docs/decisions/0015-closed-coverage-entity-extraction-va-graph-v4.md` |
| ADR publication Graph v4/retrieval so sánh | `docs/decisions/0016-khoa-publication-graph-v4-va-retrieval-so-sanh.md` |
| ADR selective isolate cleanup/Graph v4.1 | `docs/decisions/0017-xu-ly-chon-loc-full-isolate-va-publish-graph-v4-1.md` |
| ADR tổ chức `rag_engine` | `docs/decisions/0018-to-chuc-rag-engine-theo-capability-va-loai-code-phien-ban-cu.md` |

Tài liệu này là nguồn sự thật về yêu cầu sản phẩm và thiết kế thực nghiệm. Khi
implementation, kế hoạch hoặc README mâu thuẫn với tài liệu này, phải cập nhật
hoặc nêu rõ mâu thuẫn trước khi tiếp tục.

## 1. Mục tiêu

Bổ sung sửa lỗi theo ADR-0019: node có thể lưu `sourceFragments` theo thứ tự dòng
nguồn để tái dựng evidence mà không đảo đoạn kết của Khoản/Điều. ContentUnit/Evidence
có `coveredNodeIds` cho các node thực sự được đưa vào aggregate. SourceResolver của
Điều phải cùng phạm vi text/trang với retrieval; citation Khoản/Điểm vẫn resolve
node chính xác, không được suy ra claim entailment chỉ từ coverage.

Metric evidence dùng exact ID hoặc explicit aggregate coverage, không dùng prefix
để coi một node con là đủ cho toàn node cha. Acceptable evidence tính relevance/MRR,
không tự thay mọi required evidence. Pilot phải khóa đúng artifact dùng lúc chạy.
Tree v1.1/Graph–Mapping v4.2 là bộ sửa lỗi riêng; mọi bản cũ giữ nguyên byte/hash
trong archive ngoài `data/processed/` theo ADR-0028. Manifest
review ghi `ASSISTANT_SOURCE_REVIEW`, không phải full human semantic audit.
Báo cáo thí nghiệm lịch sử được lưu nguyên byte ngoài `data/reports/` theo
ADR-0029; các biên bản khóa R2 vẫn đối chiếu SHA-256 bản gốc.

Xây dựng một hệ thống giúp sinh viên hỏi bằng tiếng Việt về ba quy chế đào tạo
đại học của ĐHQGHN. Hệ thống phải truy xuất đúng tài liệu và đúng đoạn bằng chứng,
sau đó tạo câu trả lời dựa trên chính bằng chứng đó và cung cấp citation để người
dùng tự kiểm chứng.

Phương pháp đã thống nhất là **Adaptive Legal Tree–Graph RAG**. Workflow có giới
hạn hỏi làm rõ khi cần, định tuyến giữa Standard RAG, Hierarchical RAG và General
LLM, sau đó kiểm tra câu trả lời/citation của hai nhánh RAG. Hierarchical RAG dùng
cây cấu trúc văn bản kết hợp entity graph giới hạn và mapping về node bằng chứng.

Đánh giá phương pháp RAG trên cùng model API; không có nhánh training hoặc ACD.

### 1.1 Định nghĩa “truy vấn”

Một truy vấn hoàn chỉnh gồm:

1. Tiếp nhận và chuẩn hóa câu hỏi.
2. Xác định câu hỏi có nằm trong phạm vi corpus hay không.
3. Truy xuất đúng document và content node cần thiết.
4. Sinh câu trả lời chỉ từ evidence đã chọn.
5. Gắn citation canonical và kiểm tra tính bám nguồn.
6. Từ chối kết luận nếu evidence không đủ.

Retrieval và question answering là hai phần bắt buộc của cùng một hệ thống.

### 1.2 Người dùng mục tiêu

Sinh viên cần hiểu quy chế đào tạo đại học ĐHQGHN và muốn kiểm tra câu trả lời tới
đúng văn bản, điều, khoản, điểm hoặc trang nguồn.

### 1.3 Câu hỏi nghiên cứu

**RQ chính:** Việc kết hợp cấu trúc phân cấp văn bản, đồ thị quan hệ pháp lý và
cơ chế định tuyến thích ứng có cải thiện độ chính xác câu trả lời, độ đầy đủ bằng
chứng và độ chính xác trích dẫn so với Standard RAG hay không?

**RQ phụ:**

1. Nhóm câu hỏi nào hưởng lợi rõ nhất từ Hierarchical RAG?
2. Router chọn đúng `HYBRID_RAG`, `HIERARCHICAL_RAG` và `GENERAL_LLM` đến mức nào?
3. Citation verifier có giảm câu trả lời không bám nguồn hay không?

### 1.4 Không phải mục tiêu

- Tư vấn pháp lý hoặc quyết định thay cơ quan có thẩm quyền.
- Mở rộng corpus sang sau đại học, nhân sự, đầu tư hoặc hành chính.
- Knowledge graph pháp luật đầy đủ hoặc tái triển khai nguyên bản BookRAG.
- Agent tự do, tranh luận, tự ủy quyền hoặc vòng lặp không giới hạn.
- Dùng model SFT để ghi nhớ corpus hoặc làm dependency của demo.
- Huấn luyện foundation model từ đầu, authentication hoặc giao diện production cầu kỳ.

## 2. Thuật ngữ

| Thuật ngữ | Nghĩa trong dự án |
|---|---|
| Corpus | Đúng ba logical document 3079/2010, 5115/2014 và 3626/2022. |
| Canonical document | PDF được dùng làm nguồn index, provenance và citation cuối cùng. |
| Extraction support | Bản text 3626/2022 chỉ hỗ trợ trích xuất, không phải document thứ tư. |
| Content node | Đơn vị nội dung có cấu trúc như document, document part, chapter, article, clause hoặc point. |
| Evidence | Content node được retrieval chọn và được phép cung cấp cho answer generator. |
| Standard RAG | Dense + lexical retrieval, hợp nhất bằng RRF, có thể rerank, không mở rộng tree/graph. |
| Hierarchical RAG | Entity retrieval/traversal, mapping về tree node, mở rộng context cấu trúc rồi rerank. |
| General LLM | Trả lời câu rõ ràng ngoài miền, không retrieval/citation ĐHQGHN. |
| Legal Tree–Graph Index | Cây phân cấp, entity graph, mapping và vector/sparse index từ dữ liệu sạch. |
| Adaptive workflow | Clarification và Routing chọn nhánh xử lý có giới hạn. |
| Grounded answer | Câu trả lời có các kết luận thực chất được evidence hỗ trợ. |
| Citation | Tham chiếu từ câu trả lời tới metadata canonical của evidence. |
| Development set | Câu hỏi dùng để xây dựng và tinh chỉnh; không dùng để báo kết quả cuối. |
| Benchmark | Tập test-only khoảng 150 trường hợp được kiểm duyệt và khóa bằng hash. |
| Fixed evidence context | Cố định evidence để kiểm riêng ảnh hưởng prompt/pipeline, không dùng cho training. |

## 3. Capability map

| Module ID | Trách nhiệm | Phụ thuộc |
|---|---|---|
| `corpus-pipeline` | Tạo dữ liệu sạch, node cấu trúc và provenance từ ba quy chế. | — |
| `tree-index` | Tạo/validation cây Document→DocumentPart→Chapter→Section→Article→Clause→Point. | `corpus-pipeline` |
| `standard-rag` | Dense + lexical retrieval, RRF/rerank làm đối chứng. | `tree-index` |
| `graph-index` | Entity graph giới hạn và mapping thực thể/quan hệ về tree node. | `tree-index` |
| `hierarchical-rag` | Graph traversal, tree expansion và final evidence rerank. | `standard-rag`, `graph-index` |
| `adaptive-workflow` | Clarification, Routing và control flow ba nhánh. | `standard-rag`, `hierarchical-rag` |
| `grounded-answering` | Chọn answer context thích nghi; sinh/kiểm tra answer, citation, tối đa hai repair và abstention. | `adaptive-workflow` |
| `general-llm` | Câu ngoài miền, không retrieval/citation và có nhãn rõ. | `adaptive-workflow` |
| `evaluation-foundation` | Development/benchmark schema, leakage rule và metric contracts. | `corpus-pipeline` |
| `final-evaluation` | So sánh RAG và phân rã thành phần bằng metric Tầng 2/3; không có metric tổng Tầng 4. | `standard-rag`, `hierarchical-rag`, `adaptive-workflow`, `grounded-answering`, `evaluation-foundation` |
| `demo` | API và web chat tối giản. | `grounded-answering`, `general-llm` |

Thứ tự đường găng:

```text
corpus-pipeline → tree-index → retrieval contracts
              → evaluation schema/development set → standard-rag
              → graph-index → hierarchical-rag → benchmark authoring/lock
standard-rag + hierarchical-rag → adaptive-workflow
adaptive-workflow → grounded-answering + general-llm → demo
runtime modules + locked benchmark → final-evaluation
```

Không thêm module mới vào đường găng nếu chưa cập nhật Specification và kế hoạch.

## 4. Phạm vi dữ liệu

### 4.1 Ba logical document canonical

| Document ID | Văn bản | Nguồn canonical |
|---|---|---|
| `vnu_qd_3079_2010` | Quyết định 3079/QĐ-ĐHQGHN năm 2010 | `data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf` |
| `vnu_qd_5115_2014` | Quyết định 5115/QĐ-ĐHQGHN năm 2014 | `data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf` |
| `vnu_qd_3626_2022` | Quyết định 3626/QĐ-ĐHQGHN năm 2022 | `data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf` |

`data/main_data/extraction_support/3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf`
chỉ hỗ trợ lấy text. Mọi page/node/citation của 3626/2022 phải ánh xạ về bản scan
canonical.

### 4.2 Quy tắc dữ liệu

- `data/raw/` và `data/main_data/` là bất biến.
- Pipeline chỉ đọc file trong allowlist cấu hình.
- Mỗi artifact phải truy vết được về document ID, canonical path, SHA-256 và trang.
- Trang `PENDING_VLM` hoặc `FAILED` không được xuất bản như dữ liệu hoàn tất.
- Không sửa, diễn giải lại hoặc tự bổ sung nội dung pháp lý khi chuẩn hóa.
- Không index bản extraction support như một document riêng.

## 5. Trải nghiệm end-to-end

### 5.1 Câu hỏi trực tiếp

Ví dụ: “Theo quy chế 2022, điều kiện được đăng ký học cải thiện là gì?”

1. Clarification xác nhận không cần hỏi thêm.
2. Router chọn `HYBRID_RAG`.
3. Retrieval lấy các node gần nhất, ưu tiên một hoặc vài điều khoản.
4. Generator trả lời từ evidence và gắn citation.

### 5.2 Câu hỏi cần ngữ cảnh cấu trúc

Ví dụ: câu hỏi về một quy trình gồm nhiều bước hoặc ngoại lệ ở khoản liền kề.

1. Router chọn `HIERARCHICAL_RAG`.
2. Entity retrieval tìm thực thể/khái niệm và graph relation liên quan.
3. Traversal theo allowlist ánh xạ kết quả về tree node.
4. Tree expansion thêm parent/child/sibling/referenced node có giới hạn.
5. Candidate graph/tree được hợp nhất với dense/lexical rồi rerank.

### 5.3 Câu hỏi so sánh nhiều văn bản hoặc giai đoạn

1. Router chọn `HYBRID_RAG` khi đối chiếu các quy định trực tiếp độc lập;
   chọn `HIERARCHICAL_RAG` khi cần nối căn cứ/chuyển tiếp/phạm vi áp dụng để
   kết luận. Reason `TEMPORAL_COMPARISON` không tự ép nhánh.
2. Retrieval lấy riêng evidence của các văn bản/giai đoạn cần so sánh.
3. Ở nhánh Hierarchy, graph/tree relation hỗ trợ nối căn cứ khi có bằng chứng.
4. Câu trả lời nhóm citation theo giai đoạn và không trộn quy định.

### 5.4 Câu hỏi ngoài phạm vi

Router chọn `GENERAL_LLM`. Câu hỏi bỏ qua retrieval và citation verifier, response
có `answerMode=GENERAL_KNOWLEDGE`, `citations=[]` và lời từ chối cố định rằng
chatbot chỉ hỗ trợ ba quy chế. Tên route/mode được giữ để tương thích API v1;
nhánh này không gọi provider LLM.

### 5.5 Evidence không đủ

Hệ thống trả `INSUFFICIENT_EVIDENCE`, nêu rõ không đủ căn cứ trong corpus và không
fallback sang `GENERAL_LLM` hoặc dùng kiến thức tham số để lấp phần thiếu.

### 5.6 Thiếu thông tin có thể làm đổi kết luận

Với câu tra cứu quy chế không nêu thời gian hoặc văn bản, hệ thống truy xuất cả ba
quy chế và trình bày câu trả lời có điều kiện. Hệ thống chỉ hỏi lại khóa/năm/giai
đoạn khi thiếu sự kiện cá nhân khiến ngay cả câu trả lời có điều kiện cũng không
thể kết luận. Năm học lịch sử không được tự đổi thành năm tuyển sinh.

### 5.7 Hợp đồng prompt và trình bày đáp án

Theo ADR-0033 và ADR-0034, prompt tiếng Việt tách dữ kiện tình huống khỏi quy định trong
evidence. Generator được suy luận từ nhiều điều khoản khi đủ tiền đề, phải trả
đủ các vế hỏi và giữ rõ điều kiện/ngoại lệ; không biến quyền đề nghị thành tự động
được chấp thuận. Verifier kiểm các nguồn thật sự được dẫn, độ đầy đủ và tính áp
dụng, không đòi nguồn viết sẵn kết luận cho đúng tình huống hoặc đánh trượt văn phong.
Repair nhận cả bản nháp cũ cùng feedback, vẫn tối đa một lượt.
Với 2–4 vế tường minh, generator trả đúng một section `Q1..Qn` cho mỗi vế;
section thiếu căn cứ hợp lệ không xóa section khác đã được xác minh. Thân đáp án
chỉ hiện `[E#]`; tên quy chế có năm và Điều/Khoản/Điểm/trang nằm ở metadata/thẻ nguồn.

Sau PASS, renderer giữ nội dung/thứ tự claim và phép tính, thêm dòng căn cứ đọc
được từ metadata trước nhãn `[E#]`; không tự tạo số Điều/Khoản hoặc đổi nghĩa.
Phép tính có nhãn phải thành claim riêng để kiểm số học, không lẫn trong văn xuôi.
Prompt không thay thế retrieval đủ nguồn, validation hay đánh giá độc lập của người.

## 6. Kiến trúc mục tiêu

```text
Next.js Web → FastAPI Query API → Compiled bounded workflow
                                      │
                                      ├── Clarification Agent
                                      ├── Routing Agent
                                      ├── General LLM Agent ─────────→ General Answer
                                      ├── Standard Retrieval Agent ───┐
                                      ├── Hierarchical Retrieval Agent │
                                      │      ├── Entity Graph JSON      ├── Qdrant
                                      │      ├── Entity↔Tree Mapping    │   dense+sparse
                                      │      └── Hierarchy Tree         │
                                      └── Answer & Citation Verifier ──┘

Offline:
3 PDFs → clean data → tree/graph/indexes
Locked benchmark → A/B/C evaluation (semantic/retrieval/answer/verifier only)
```

Các retriever phải dùng chung interface và output `Evidence`. Node workflow không
gọi trực tiếp lẫn nhau ngoài edge đã định nghĩa. Grounded answer chỉ được repair
tối đa một lần; verification lỗi lần hai phải abstain. General LLM không đi qua
retrieval/citation verification.

## 7. Yêu cầu chức năng

### 7.1 `corpus-pipeline`

| ID | Yêu cầu |
|---|---|
| DATA-001 | Manifest phải có đúng ba canonical document và một extraction-support representation. |
| DATA-002 | Mỗi file phải lưu path, role, byte size, page count, SHA-256 và raw provenance khi có. |
| DATA-003 | Mỗi trang phải có trạng thái extraction và canonical page mapping. |
| DATA-004 | Normalization phải có tính xác định, idempotent và bảo toàn nghĩa. |
| DATA-005 | Phân đoạn phải nhận diện document/document-part/chapter/section/article/clause/point khi nguồn có; mục lục và header/footer không tạo node nội dung trùng. |
| DATA-006 | Mỗi node phải giữ source text, normalized text, hierarchy path và canonical page range. |
| DATA-007 | Node ID phải ổn định với cùng document identity và structural path. |
| DATA-008 | Validator phải từ chối orphan, duplicate ID, sai thứ tự và thiếu provenance. |
| DATA-009 | Quality report phải liệt kê trang pending/failed và node cần review. |
| DATA-010 | Sau deterministic validation, Qwen text LLM được phép phát hiện ca đáng ngờ nhưng không được sửa text, hierarchy hoặc provenance; mỗi finding phải có category, severity, confidence, evidence quote/node, model, prompt version và trạng thái `UNREVIEWED`. Audit được phép luân chuyển model khi resume nếu candidate/manifest/prompt không đổi; batch lưu danh sách model và từng node/failure lưu đúng model thực tế. |
| DATA-011 | Output LLM sai schema hoặc không có evidence nguyên văn bị từ chối; không finding/confidence cao không tự động phê duyệt node. |
| DATA-012 | Chỉ dataset hoàn tất deterministic gate và human-review gate mới được chuyển sang lập index. |
| DATA-013 | LLM hoặc luật offline được phép tạo `review-suggestions` để rút gọn công việc rà soát, nhưng artifact phải ghi rõ không có thẩm quyền, khóa bằng hash candidate/audit/human-review, giữ provenance model/phương pháp theo từng node, từ chối evidence không nguyên văn và không được tự ghi quyết định vào `human-review.json`. |
| DATA-014 | Đoạn không có số hiệu chỉ được chuyển khỏi node sâu nhất bằng annotation `TREE_SCOPE: ARTICLE/CLAUSE` đã đối chiếu. Mỗi annotation phải khớp SHA-256 của `canonical page + scope + dòng nội dung kế tiếp` trong allowlist `reviewed_tree_scope_annotations_sha256` ở front matter; annotation chưa được duyệt phải làm parser dừng. Annotation không được xuất hiện trong `sourceText` và không được sửa câu chữ nguồn. |
| DATA-015 | Kết quả audit chỉ được tái dùng khi context không đổi; context thay đổi sau hiệu đính phải mang failure `CONTEXT_INVALIDATED_AFTER_CORRECTION` và qua review gate. Quality report phải tách failure này khỏi `INVALID_MODEL_OUTPUT`. |

### 7.2 Hợp đồng content node

```json
{
  "schemaVersion": "1.0",
  "nodeId": "node:vnu_qd_3626_2022:attached_regulation:article_10:clause_2",
  "documentId": "vnu_qd_3626_2022",
  "nodeType": "CLAUSE",
  "documentPartType": null,
  "label": "Khoản 2",
  "parentNodeId": "node:vnu_qd_3626_2022:attached_regulation:article_10",
  "order": 2,
  "hierarchyPath": ["Quyết định 3626", "Quy chế đính kèm", "Điều 10", "Khoản 2"],
  "sourceText": "Nội dung trích xuất",
  "normalizedText": "Nội dung chuẩn hóa",
  "provenance": {
    "canonicalPath": "data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf",
    "canonicalSha256": "<sha256-pdf-canonical>",
    "canonicalPageStart": 12,
    "canonicalPageEnd": 12,
    "sourceTextSha256": "<sha256-source-text>",
    "extractionMethod": "SUPPORT_TEXT",
    "supportPath": "data/main_data/extraction_support/3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf",
    "supportSha256": "<sha256-pdf-support>",
    "supportPageStart": 11,
    "supportPageEnd": 11
  },
  "reviewStatus": "REVIEWED"
}
```

Public JSON dùng camelCase; code Python dùng snake_case. Với `SUPPORT_TEXT`, bốn
trường support là bắt buộc và page range phải ánh xạ về canonical scan. Schema
boundary được triển khai bằng Pydantic trong `edu_law_data.schemas`.

### 7.3 Legal Tree–Graph Index

Graph/Mapping v5 độc lập theo yêu cầu 08/09/2026 dùng Gradient-based ER tham khảo
BookRAG (ADR-0023, T61A–T61E). Các lần Gradient ER mới dùng embedding
`AITeamVN/Vietnamese_Embedding` tại revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568` (1.024 chiều, normalized,
không prefix, max 2.048 token theo ADR-0041), reranker
`AITeamVN/Vietnamese_Reranker`, LLM `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua
API chính thức của DeepSeek cho dựng graph.
Gradient bám code tác giả: `current >= previous * g`, `g = 0.6`, previous cập
nhật mỗi candidate được chọn; sửa kiểm tra chọn hết thành so sánh hai độ dài
để tạo NEW, có ghi nhận bug fix. Không dùng phép chia trong pseudocode paper.
Input contract, revision/dimension/score semantics và thông số vận hành còn
phải kiểm chứng trước full run; không tự thay model hoặc coi raw logit là
xác suất. Các yêu cầu dưới đây tiếp tục áp dụng; không đổi artifact
Graph v5 đã publish, review gate hoặc cho phép tự động publish v5. Artifact
hiện hành giữ provenance model tại thời điểm sinh. Chi tiết input/policy được
khóa trong `docs/specs/gradient-er-v5-contract.md` (T61A); code tác giả gọi LLM
selection cả với singleton sau gradient. T61A đã có validator/audit;
T61B1 đã có score/gradient selection offline, chưa có full ER/runtime v5.

| ID | Yêu cầu |
|---|---|
| INDEX-001 | Cây chỉ được tạo từ clean node hợp lệ và phải từ chối cycle, orphan, duplicate ID, sai thứ tự. |
| INDEX-002 | Entity graph MVP chỉ kích hoạt `DOCUMENT`, `PROVISION`, `LEGAL_CONCEPT`, `COHORT_PERIOD`; `ORGANIZATION` để sau MVP. |
| INDEX-003 | Graph v2 gồm sáu relation vật lý `MAPPED_TO`, `DEFINED_IN`, `REFERS_TO`, `APPLIES_TO`, `SUPERSEDES`, `REGULATES`; `AMENDS`, `EXCEPTION_TO`, mention, co-occurrence và similarity edge nằm ngoài phạm vi. |
| INDEX-004 | Mỗi relation dùng retrieval phải có supporting tree node ID hoặc trạng thái unresolved/rejected. |
| INDEX-005 | Traversal mặc định bỏ qua relation unresolved/rejected. |
| INDEX-006 | Graph JSON có schema/version và nạp được bằng NetworkX. |
| INDEX-007 | Qdrant payload giữ document/node ID, hierarchy path, applicability và canonical page. |
| INDEX-008 | Dense/sparse representation sinh từ cùng normalized content unit. |
| INDEX-009 | Index build idempotent và manifest chứng minh chỉ có ba logical document. |
| INDEX-010 | Trích xuất tự động lưu method, confidence, config/prompt version và review status. |
| INDEX-011 | Toàn bộ candidate entity/relation phải do LLM sinh từ context clean Tree có giới hạn; rule/metadata không được tự tạo candidate. Output chỉ được dùng sau schema/allowlist/evidence validation và review `APPROVED`. |
| INDEX-012 | Graph extraction qua provider phải non-streaming, giới hạn context/token, validate cấu hình trước network và coi toàn bộ model output là dữ liệu không tin cậy. |
| INDEX-013 | Lượt LLM phản biện chỉ tạo proposal và phải phủ chính xác toàn bộ candidate, có checkpoint/failure report; final review cần reviewer xác nhận và mọi override phải khóa bằng hash proposal. |
| INDEX-014 | Graph builder phải kiểm hash clean Tree/candidate/review, kiểm evidence nguyên văn và endpoint; chỉ publish candidate `APPROVED`, loại relation có endpoint không được duyệt và xuất unresolved report. |
| INDEX-015 | Clean graph, entity–tree mapping, unresolved report và build manifest phải tái lập theo byte/hash; manifest ghi đúng ba logical document và hash toàn bộ input/output. |
| INDEX-016 | `REGULATES` có hướng `PROVISION → LEGAL_CONCEPT` và chỉ hợp lệ khi evidence trực tiếp đặt ra quyền, nghĩa vụ, điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả pháp lý; cùng xuất hiện/chủ đề/tương tự không đủ. |
| INDEX-017 | Full view gồm sáu relation vật lý; semantic view loại `MAPPED_TO`; grounding view bổ sung `SUPPORTED_BY` suy từ mapping. `SUPPORTED_BY` không được persist như relation pháp lý, không dùng traversal và không tính vào semantic metrics. |
| INDEX-018 | Entity đồng nghĩa chỉ được merge vào existing canonical ID qua redirect đã review, có evidence/provenance/hash và không cycle/dangling; không dùng `SAME_AS`. Alias mơ hồ phải tạo ambiguity/suppress decision, không tie-break theo thứ tự ID. |
| INDEX-019 | Mỗi active entity v2 là `SEMANTIC_CONNECTED` hoặc `RETRIEVAL_ONLY`; item đã hợp nhất/loại ghi `MERGED`/`REJECTED` ngoài active graph. `RETRIEVAL_ONLY` chỉ resolve về Tree evidence, không mở rộng bằng cạnh cấu trúc. |
| INDEX-020 | Quality audit hash-bound phải tách Tree orphan/isolate, full/semantic isolate/component, grounding/mapping integrity và alias collision; không xem Tree leaf là isolate. |
| INDEX-021 | Lượt relation v2 phải để LLM sinh lại candidate của đủ sáu relation từ canonical entity set; validator không được tự tạo hoặc vá cạnh. `REGULATES` phải đạt precision review phân tầng tối thiểu 95% trước publish. |
| INDEX-022 | Coverage repair phải tạo đúng một disposition cho mỗi audit target: `PROPOSED_RELATION`, `NO_VALID_RELATION` hoặc `ENTITY_REVIEW`; relation đề xuất phải chạm target và chỉ dùng canonical endpoint trong context. |
| INDEX-023 | Mỗi active `PROVISION` phải có đúng một `MAPPED_TO` tới `DOCUMENT` cùng logical source; thiếu, nhiều hoặc lệch document phải chặn publication và quality audit. |
| INDEX-024 | Graph v3 là additive repair của Graph v2: giữ nguyên entity/relation đã publish, chỉ thêm candidate repair `APPROVED`, giữ relation bị bác trong unresolved và khóa hash toàn bộ nguồn repair. |
| INDEX-025 | HTML topology phải chuyển được `FULL`/`SEMANTIC`/`GROUNDING`, hiển thị participation/redirect; `PARENT_OF` và `SUPPORTED_BY` là cạnh ảo provenance, không persist/traversal/semantic metric. |
| INDEX-026 | Entity Extraction v4 chạy hai pass `PROVISION` và `CONCEPT`; mỗi target Tree node phải có đúng một closed disposition, không giới hạn coverage bằng số entity tối đa trên Điều. |
| INDEX-027 | Graph v4 được rebuild từ canonical entity v4 và relation đã review; Graph v3 là baseline bất biến, mapping/manifest/report v4 phải sinh đồng bộ. |
| INDEX-028 | Isolate v4 phải được phân loại có chọn lọc; publication yêu cầu `unclassifiedIsolateCount = 0`, không yêu cầu tổng isolate bằng 0 và không dùng cạnh yếu để làm đẹp topology. |
| INDEX-029 | Relation v4 được phép partition một Điều tại biên pháp lý để đáp ứng giới hạn provider, nhưng union các part phải phủ đúng toàn bộ node/local entity của context gốc. Catalog mỗi part chỉ gồm ba `DOCUMENT`, local entity và `PROVISION` được dẫn chiếu trực tiếp; rule không được sinh relation. Manifest phải khóa các ngưỡng workload và full extraction chỉ được consolidate khi đủ target, 0 failure. |
| INDEX-030 | Graph v4 final chỉ được publish khi mọi active `PROVISION` có đúng một `MAPPED_TO` tới `DOCUMENT` cùng nguồn. Ownership gap phải qua LLM candidate, second-pass review và hash-bound publisher; rule không được tự sinh cạnh. |
| INDEX-031 | Isolate đã được final là `JUSTIFIED_RETRIEVAL_ONLY` được giữ để resolve về Tree evidence nhưng không được semantic traversal. Publication yêu cầu không còn isolate chưa phân loại hoặc endpoint thiếu, không yêu cầu tổng isolate bằng 0. |
| INDEX-032 | Final retrieval áp dụng document filter/coverage theo tập document do question analysis xác định; câu không nêu thời gian có thể yêu cầu đủ ba văn bản, còn câu chỉ một văn bản không bị mở rộng ngoài phạm vi. |
| INDEX-033 | Full isolate cuối được tái phân xử bằng đúng một hành động `KEEP_RETRIEVAL_ONLY`, `MERGE`, `RETIRE_NOISE` hoặc `ADD_APPROVED_RELATION`. Cleanup plan phải phủ chính xác isolate nguồn và khóa hash; relation mới bắt buộc do LLM sinh và qua second-pass review. Relation bị bác không được phục hồi để làm đẹp topology; publisher phải sinh đồng bộ Graph, mapping, redirect, manifest rồi chạy lại quality và paired pilot. |
| INDEX-034 | (ADR-0100) `CORRESPONDS_TO` là relation semantic giữa hai entity cùng loại (`PROVISION`, `LEGAL_CONCEPT` hoặc `APPLICABILITY_SCOPE`) thuộc hai logical document khác nhau, biểu thị cùng quy định/khái niệm qua các phiên bản; evidence là node Tree của hai đầu; traversal dùng hai chiều. Không merge entity, không dùng trong cùng văn bản. Rule chỉ sinh ứng viên; publish chỉ cạnh có quyết định rà nguồn `ACCEPT`/`ADD`, ledger khóa hash bundle cha, ứng viên và quyết định. |
| INDEX-035 | (ADR-0104, DESIGN) Legal Rule Graph v1 không sao chép Tree và không có node DOCUMENT trong traversal; gồm concept vocabulary dùng chung (cờ `STOP` cho khái niệm quá chung), rule card theo family với mọi trường ngữ nghĩa có quote là chuỗi con `normalizedText` + offset và số khớp quote, `REFERS_TO`/`EXCEPTION_TO` đã resolve, `CORRESPONDS_TO` phiên bản có `changeType` và thay đổi cấu trúc kèm quote. LLM (DeepSeek offline) chỉ điền cấu trúc cho ứng viên tất định; record không qua validator bị loại, không sửa tay. Release bất biến, publish khi audit đạt ngưỡng ADR-0104. |

Hướng cạnh và kiểu endpoint của năm relation v1, catalog tham chiếu cùng logical
document, ngân sách context/output/timeout và evidence quote nguyên văn tối đa
2.000 ký tự tuân theo ADR-0010. Riêng Relation v4, ADR-0015 thay chiến lược một
Điều/context bằng partition bảo toàn coverage và catalog reference-aware để giảm
workload/gateway timeout; đây không phải quyền cho rule tự sinh candidate.
ADR-0013 bổ sung `REGULATES` và phân lớp Graph v2 nhưng không nới các giới hạn
grounding/context này. Dung lượng 500K context/200K output của model là trần năng
lực, không phải ngân sách mặc định cho mỗi request. Candidate hợp nhất vẫn
`UNREVIEWED`; sample review không đồng nghĩa phê duyệt toàn bộ tập. Review gate và
quy trình publish clean graph tuân theo ADR-0011. Candidate artifact gốc tiếp tục
giữ `UNREVIEWED`; chỉ bản sao đã được duyệt trong clean graph mang `APPROVED`.

Cây chỉ lưu cạnh vật lý `CONTAINS`. `PARENT`, `CHILDREN` và `SIBLINGS` là toán
tử suy ra từ `parent_id`/`order`; `REFERENCED_NODES` duyệt relation `REFERS_TO`
trong graph. Các cấp hierarchy không xuất hiện trong nguồn được bỏ qua, không tạo
node giả. Entity/relation v2 tuân theo ADR-0013; audit ca đáng ngờ trước khi publish
tuân theo ADR-0004.

MVP dùng graph JSON/NetworkX, không bắt buộc Neo4j. Traversal mặc định một hop,
tối đa hai hop và không quá 20 node trước final rerank; các giới hạn chỉ được tune
trên development set. Giới hạn node tính cả seed. Traversal dùng BFS với thứ tự
xác định, không thăm lại entity trong cycle, chỉ đi qua entity/relation `APPROVED`
thuộc allowlist. Mỗi hit giữ đường đi gồm relation ID/type, hướng duyệt, hop và
supporting tree node; chạm node limit phải trả cờ `NODE_LIMIT` thay vì cắt âm thầm.

### 7.4 Standard RAG

| ID | Yêu cầu |
|---|---|
| RET-STD-001 | Thực hiện dense và lexical retrieval trên cùng clean content. |
| RET-STD-002 | Hợp nhất ranked list bằng Reciprocal Rank Fusion hoặc fusion đã được pilot/version. |
| RET-STD-003 | Reranker phải được pilot; cấu hình khóa có thể bật một reranker cụ thể hoặc ghi rõ `DISABLED` khi reranker không cải thiện chất lượng. |
| RET-STD-004 | Filter applicability chỉ dùng metadata đã review; giá trị chưa rõ giữ `UNKNOWN`. |
| RET-STD-005 | Trace lưu candidate ID, method, rank và final score. |
| RET-STD-006 | Standard retriever không thực hiện graph traversal/tree expansion. |

Theo ADR-0008, Standard RAG v1 dùng 164 chunk cấp Điều đã aggregate Khoản/Điểm,
multilingual MiniLM + `Qdrant/bm25`, weighted RRF dense 1/lexical 10 và không bật
reranker. Cấu hình khóa nằm tại `configs/retrieval/standard-v1.yaml`.

### 7.5 Hierarchical RAG

| ID | Yêu cầu |
|---|---|
| RET-HIER-001 | Query được phân giải thành typed entity qua alias/rule/structured extraction. |
| RET-HIER-002 | Graph traversal theo relation allowlist và hop/node limit. |
| RET-HIER-003 | Mọi entity/relation retrieval phải ánh xạ về supporting tree node. |
| RET-HIER-004 | Tree expansion chỉ dùng `PARENT`, `CHILDREN`, `SIBLINGS`; `REFERENCED_NODES` được resolve qua relation `REFERS_TO`. |
| RET-HIER-005 | Node mở rộng giữ provenance, applicability và lý do được thêm. |
| RET-HIER-006 | Candidate graph/tree được hợp nhất với dense/lexical trước final rerank. |
| RET-HIER-007 | Context cuối sắp theo văn bản/cấu trúc, không chỉ theo score. |
| RET-HIER-008 | Trace giải thích entity, relation, mapping và tree operator tạo từng node. |
| RET-HIER-009 | Traversal v2 mặc định chỉ dùng `DEFINED_IN`, `REFERS_TO`, `APPLIES_TO`, `SUPERSEDES`, `REGULATES`; `MAPPED_TO` chỉ phục vụ ownership/filter/trace và `SUPPORTED_BY` chỉ phục vụ grounding. |
| RET-HIER-010 | Resolver v2 phải áp dụng canonical redirect và trả ambiguity trace cho alias nhiều nghĩa; không nhận endpoint `MERGED`/`REJECTED`. |
| RET-HIER-011 | Alias phải khớp word boundary sau Unicode normalization; ký hiệu một ký tự và locator ngắn cần ngữ cảnh phù hợp. Scope document phải áp dụng trước seed/traversal/mapping/fusion quota; ambiguity chỉ gồm owner trong scope. |
| RET-HIER-012 | Mapping seeds giữ relevance của source và bỏ DOCUMENT; traversal neighbor ưu tiên relevance trước tie-break xác định, giữ approved/allowlist/participation/hop/node bound. |
| RET-HIER-013 | Runtime expansion tính quota trên Article mới sau projection/filter/dedup, ưu tiên approved REFERS_TO và sibling gần source; giữ provenance raw node và báo truncation. API raw Tree mặc định giữ schema cũ (ADR-0040). |

Theo ADR-0012, cấu hình R2 dùng pool Standard 10 candidate, weighted RRF
Standard/Graph/Tree `1,0/2,0/0,5`, token-overlap `0,15`, graph tối đa 1 hop/20
entity và Tree expansion tối đa 20 node. Candidate được chọn theo relevance trước
khi sắp context theo văn bản/cấu trúc. Pilot/evaluator phải tách relevance MRR khỏi
structural-context MRR, chỉ chấp nhận split `DEVELOPMENT` và khóa hash của mọi input
hành vi trong `configs/retrieval/r2-lock-v1.json`. Đây là baseline v1 và đã bị vô
hiệu làm configuration lock cho benchmark từ khi schema/implementation Graph v2
được đưa vào repository. Paired pilot và `r2-lock-v2` phải được review/khóa theo
ADR-0013 trước T15–T18.

### 7.6 Hợp đồng retrieval

```python
from dataclasses import dataclass
from typing import Literal, Protocol

@dataclass(frozen=True)
class RetrievalRequest:
    question: str
    cohort_code: str | None
    admission_year: int | None
    top_k: int

@dataclass(frozen=True)
class Evidence:
    node_id: str
    document_id: str
    text: str
    hierarchy_path: tuple[str, ...]
    page_start: int
    page_end: int
    retrieval_methods: tuple[str, ...]
    score: float

class Retriever(Protocol):
    async def retrieve(self, request: RetrievalRequest) -> list[Evidence]: ...
```

Hybrid và Hierarchical retriever cùng phải đạt contract tests này. Workflow phụ
thuộc `Retriever`, không phụ thuộc trực tiếp Qdrant hoặc NetworkX.

### 7.7 Clarification và Routing

Route hợp lệ: `HYBRID_RAG`, `HIERARCHICAL_RAG`, `GENERAL_LLM`.

| ID | Yêu cầu |
|---|---|
| AGENT-CLR-001 | Clarification chạy trước routing; câu tra cứu quy chế không mốc mặc định trả lời có điều kiện theo ba văn bản, chỉ hỏi khi thiếu sự kiện cá nhân làm câu trả lời có điều kiện không khả thi. |
| AGENT-CLR-002 | Khi cần làm rõ, lượt đó không sinh kết luận pháp lý cuối. |
| AGENT-SCOPE-001 | Context tường minh của người dùng thắng dự đoán LLM; năm học lịch sử có thể giới hạn nguồn nhưng không được tự biến thành năm tuyển sinh. |
| AGENT-SCOPE-002 | Retrieval chỉ nhận evidence thuộc tập document đã phân tích và giữ coverage đa văn bản trong ngân sách cố định. |
| AGENT-SCOPE-003 | Khóa `QH-2022` và `QH2022` phải cho cùng phạm vi; câu một văn bản có nhiều vế hỏi tường minh có thể truy xuất từng vế và hợp nhất trong ngân sách evidence cuối, không dùng nhãn gold ở runtime. |
| AGENT-SCOPE-004 | Văn bản yêu cầu tường minh trong question không bị cohort/context làm mất; tách requested retrieval scope khỏi applicability. Phân tích lại normalized context giữ scope; năm cohort/nhập học không tự là năm văn bản yêu cầu. F44.5: văn bản nêu dưới dạng giả định/so sánh ("nếu theo Quy chế 2022", "so với QC 2010") thì giữ thêm văn bản theo cohort/context (COMPARE). |
| AGENT-ROUTE-001 | Router trả route, confidence `[0,1]` và reason code bằng typed schema. |
| AGENT-ROUTE-002 | Tra cứu/list/đối chiếu trực tiếp các căn cứ độc lập dùng Hybrid; multi-hop/dẫn chiếu/điều kiện–ngoại lệ–hệ quả phụ thuộc dùng Hierarchy. Số văn bản/câu hỏi/tình huống cá nhân/con số và reason code không tự quyết định route. |
| AGENT-ROUTE-003 | Confidence dưới 0.6 hoặc output router không hợp lệ dùng Hierarchy với `retrievalStrategy=HIERARCHICAL_ONLY`, có reason fallback; không fallback General. Confidence là self-report của phân loại, không phải xác suất đáp án đúng. |
| AGENT-ROUTE-004 | Câu rõ ràng ngoài miền đi General LLM. |
| AGENT-ROUTE-005 | Route decision và retrieval strategy có trong trace, không truy cập benchmark label ở runtime và không tạo route thứ tư. |

Reason code ban đầu: `DIRECT_PROVISION`, `MULTI_PROVISION`,
`TEMPORAL_COMPARISON`, `AMENDMENT_OR_EXCEPTION`, `STRUCTURAL_CONTEXT`,
`OUTSIDE_DOMAIN`, `LOW_CONFIDENCE_FALLBACK`.

### 7.8 General LLM

| ID | Yêu cầu |
|---|---|
| GENERAL-001 | Nhận câu hỏi đã validation và trả lời từ chối cố định trong phạm vi ba quy chế; không gọi provider. |
| GENERAL-002 | Response đặt `answerMode=GENERAL_KNOWLEDGE`, `route=GENERAL_LLM`, `citations=[]`. |
| GENERAL-003 | UI hiển thị nhãn `NGOÀI PHẠM VI HỖ TRỢ` và notice rằng không dùng knowledge base ĐHQGHN. |
| GENERAL-004 | Không ngụ ý đã tham khảo tài liệu ĐHQGHN. |
| GENERAL-005 | Không retrieval, không provider call và không sinh nội dung kiến thức tổng quát. |
| GENERAL-006 | Citation verification đặt `NOT_REQUIRED`. |

### 7.9 Grounded answer và citation verifier

| ID | Yêu cầu |
|---|---|
| ANSWER-001 | Generator chỉ nhận câu hỏi, context làm rõ cần thiết và evidence cuối. |
| ANSWER-002 | Prompt phải cấm dùng kiến thức ngoài evidence cho kết luận về quy chế. |
| ANSWER-003 | Mỗi kết luận thực chất phải trỏ tới ít nhất một evidence/citation ID. |
| ANSWER-004 | Citation chỉ được sinh từ metadata node tin cậy, không từ chuỗi tự do của LLM. |
| ANSWER-005 | Citation phải có document number, hierarchy path và canonical page. |
| ANSWER-006 | Verifier kiểm support theo đoạn trích của đúng node được dẫn (không thay Điểm/Khoản lân cận trong cùng Điều), citation existence/entailment, evidence completeness, granularity và applicability khi liên quan. |
| ANSWER-007 | Verification lỗi được repair tối đa hai lần bằng cùng evidence; mỗi bản repair phải được kiểm lại và hết lượt vẫn lỗi thì abstain. |
| ANSWER-008 | Evidence không đủ phải abstain thay vì đoán hoặc chuyển General LLM. |
| ANSWER-009 | Nội dung tài liệu và output provider là dữ liệu không tin cậy, không phải chỉ dẫn điều khiển. |
| ANSWER-010 | Không bịa document number, điều, ngày, trang hoặc quotation. |
| ANSWER-011 | Query-time không được cắt **candidate retrieval** theo top-5 evaluation. Scope nhiều văn bản retrieval độc lập với candidate limit 100 rồi dedup/fusion. Trước generation phải chọn answer context xác định theo từng document và giữ candidate pool riêng cho audit; mặc định fast/deep là 4/12 evidence mỗi document, thiếu coverage bắt buộc thì fail closed. Câu trực tiếp dùng generator/verifier non-thinking; câu nhiều bước/rủi ro dùng thinking high; fast verification thất bại phải mở rộng context và nâng lên deep repair. Prompt vượt guard 2.000.000 ký tự phải fail trước network. |
| ANSWER-012 | Câu 2–4 vế tường minh có đúng một section theo từng `questionId`; verifier kiểm đủ vế và cho phép thiếu căn cứ cục bộ khi evidence thực sự thiếu. |
| ANSWER-013 | Thân câu trả lời chỉ gắn `[E#]`; tên quy chế/năm được lấy từ metadata khóa, còn Điều/Khoản/Điểm/trang hiển thị trong citation card. |
| ANSWER-014 | Lỗi miền provider/schema ở generation/verification/repair phải giữ stage, code, attempt history và private selected-context snapshot/hash, kể cả trước verifier audit. Field path/finish reason chỉ ghi khi xác định được, không lưu raw lỗi hoặc credential. Public trace chỉ có metadata an toàn, không có unverified draft/snapshot; lỗi kỹ thuật là ERROR, không thành thiếu căn cứ. Contract triển khai T112: `docs/operations/workflow-failure-diagnostics-20261010.md`. |
| ANSWER-015 | Guard số học phân biệt tra cứu/đối chiếu ngưỡng từ dữ kiện có sẵn với yêu cầu tính số mới; không dùng GPA và số lượng con số để ép phép tính. Yêu cầu tính tường minh hoặc kết quả GPA/tín chỉ còn thiếu mới cần bước tính; mọi phép tính có nhãn vẫn được kiểm exact arithmetic, nguồn số và làm tròn. Loại đầu vào/đơn vị, applicability và suy luận ngầm vẫn qua semantic verifier, không tự PASS. Contract và giới hạn T113: `docs/operations/calculation-guards-20261010.md`. |
| ANSWER-016 | Clarification phân biệt chủ đề học vụ với yêu cầu kết luận cá nhân; pending chỉ được xác nhận sau retrieval theo quote/slot ảnh hưởng ý đang hỏi. Requested document scope độc lập với cohort/applicability; không nhận SUBJECT/PROGRAM/PERIOD do model tự điền nếu không có cụm từ tương ứng trong câu hỏi. Literal appearance/provenance không chứng minh đúng ngữ nghĩa hoặc necessity; giữ schema sáu slot, không gán GPA/tín chỉ vào slot khác. Contract và giới hạn T114: `docs/operations/clarification-guards-20261010.md`. |

Response end-to-end là discriminated union: `ANSWER`, `CLARIFICATION`,
`GENERAL_ANSWER`, `ABSTENTION` hoặc `ERROR`.

### 7.10 API và web demo

API mục tiêu tối thiểu:

- `GET /api/v1/health` — trạng thái dataset, index và provider.
- `POST /api/v1/answers` — response JSON xác định cho test/evaluation.
- `POST /api/v1/answer-streams` — SSE cho web demo.
- `GET /api/v1/sources/{document_id}/nodes/{node_id}` — xem evidence nguồn.

Web MVP gồm trường câu hỏi, context khóa/năm tùy chọn, clarification, grounded/
general answer, citation card, source detail và trạng thái lỗi/abstention. Trace
route chỉ hiển thị ở chế độ demo/debug; không hiển thị chain-of-thought, raw
prompt hoặc secret.

## 8. Thiết kế đánh giá

Theo ADR-0021, **phạm vi nghiên cứu chỉ gồm Tầng 2 và Tầng 3**, tương ứng mục 4/5
trong `data/benchmarks/edu-law-evaluation-framework-v1.md`. Mục 3/6 của framework
không còn là yêu cầu đánh giá. Test nguồn/Tree/Graph và integration/browser E2E
vẫn là quality gate kỹ thuật, không được đổi tên thành metric nghiên cứu.

### 8.1 Tập development và benchmark

Lưu ý hiện trạng 06/09/2026: R2-v2/v4.1 dưới đây là lock lịch sử. F01–F05 đã tạo
Tree v1.1/Graph v4.2 và index mới; phải khóa/phê duyệt lại bộ hiện hành trước
benchmark. Phạm vi hai tầng đã được xác nhận; cấu hình/mẫu/nhãn và phê duyệt
checkpoint vẫn phải hoàn tất T57–T59/T59A, không suy từ quyết định phạm vi.

- Development set dùng để chọn route rule/model, top-k, threshold và expansion limit.
- Trước pilot retrieval phải có evaluation schema/leakage validator và development
  set nhỏ khoảng 20–30 câu; không cần hoàn thành benchmark 150 câu ở thời điểm này.
- Standard RAG được khóa trước Hierarchical RAG; content representation và
  retrieval/graph config v2 phải được khóa tại R2-v2 trước khi biên soạn benchmark
  đầy đủ. R2-v1 chỉ là baseline lịch sử để paired comparison.
- Khóa kỹ thuật R2-v2 mang trạng thái `READY_FOR_USER_APPROVAL` cho tới khi người
  thực hiện phê duyệt. Chỉ sau phê duyệt mới chuyển sang benchmark test-only và
  cấm tune graph/retrieval/query policy bằng output benchmark.
- Benchmark test được khóa bằng manifest/hash trước đánh giá cuối.
- Không dùng câu benchmark để tune prompt, retrieval hoặc query analyzer.
- Mỗi câu answerable phải có reference answer và required/acceptable node IDs đã
  kiểm tra thủ công.
- Benchmark v1 gồm khoảng 150 trường hợp; số chính xác và phân bố cuối được khóa
  trong sampling plan/manifest trước final evaluation.
- Việc biên soạn benchmark sau implementation phải tuân theo sampling/rubric đã
  định trước và không được dùng kết quả test để thay đổi cấu hình đã khóa.

Các nhóm bắt buộc:

1. Câu trực tiếp/một điều khoản.
2. Câu nhiều điều khoản hoặc cần context cấu trúc.
3. Câu so sánh giữa các quy chế/giai đoạn.
4. Câu kiểm tra citation và độ đủ evidence.
5. Câu ngoài phạm vi.
6. Câu trong phạm vi nhưng corpus không đủ bằng chứng.
7. Câu cần hỏi làm rõ nếu có bằng chứng cho tình huống applicability.

Phân bố mục tiêu ban đầu: 45 direct; 40 multi-provision/structural; 30 evidence/
citation; 15 applicability/temporal; 10 clarification; 5 general; 5 in-scope
insufficient-evidence. Mọi thay đổi phải được giải thích trước khi khóa benchmark.

Primary strata loại trừ nhau; secondary tags có thể chồng lấn. Giữ mục tiêu 150
câu: 130 grounded cho retrieval/answer, 135 case có expected route cho route
classification (130 grounded + 5 general). Clarification/abstention không bị ép
route. Slot/clarification dùng tập có annotation đầy đủ, không chỉ các câu có slot.
Expected behavior được giữ để chọn tập chấm/kiểm an toàn, không tính Behavior Accuracy.

T58/T58A bổ sung reference answer, gold quote/node/page, evidence requirement
groups, gold route rationale, slot/value hoặc missing slot, annotation/review status.
Verifier có challenge set riêng T60, đề xuất 20 cặp valid/invalid = 40 fixture,
không cộng vào 150 câu và không coi biến thể cùng câu là mẫu độc lập.

### 8.2 Thí nghiệm A — B1/B2/B3/Ours

Theo ADR-0025, bảng chính so bốn cấu hình trên cùng expected-grounded subset:
B1 Standard Dense RAG (dense-only), B2 Hybrid RAG (dense + lexical/fusion),
B3 Knowledge-Graph RAG (seed retrieval + Entity Graph expansion, không Legal Tree
hay router), và Ours Adaptive Legal Tree–Graph RAG (router chọn Standard hoặc
Hierarchical theo câu hỏi). Đây là cấu hình đánh giá, không phải bốn route runtime.
Giữ cố định ba logical documents, clean data, nội dung cấp Điều, câu hỏi/gold,
generator/revision, prompt nền, decoding, final evidence budget, citation
contract, judge và cùng output stage; chỉ thay các thành phần được khai báo trong
config từng cấu hình. Báo Recall@5/MRR@5, ba Answer Accuracy và Strict Answer
Success của mục 8.6, paired delta/CI và lỗi theo nhóm. Kết quả âm là hợp lệ.

Config Standard/Hierarchical matched của ADR-0022 là cặp development chuẩn bị
freeze cho nhánh hiện có; nó không tự trở thành B1/B2/B3. B2/B3 cần config và
algorithm riêng được T59 khóa trước final run, gồm seed retriever, relation/hop
limit, dedup/rerank/evidence selection của B3. Không quy delta toàn pipeline cho
riêng Tree hoặc Graph. T57 và T59 vẫn phải hoàn tất trước R2/test; pilot matched
không tự mở benchmark gate. S0 LLM-only/H1 Tree-only chỉ là tùy chọn đăng ký
trước, không bắt buộc thêm run.


### 8.4 Thí nghiệm C — Thành phần Tầng 2/3 của adaptive workflow

Đo route/slot/clarification trên tập đủ nhãn; retrieval và ba answer score của Ours
trên cùng grounded subset với A; verifier trên challenge set riêng. Lưu output
trước/sau verifier để phân biệt lỗi generator và tác động repair. Không tính
Behavior Accuracy hoặc End-to-End Success Rate. General không citation, in-scope
thiếu evidence phải abstain vẫn được kiểm qua test T35/T38/T49, không bỏ runtime.


### 8.6 Metric

| Nhóm | Metric chính | Phụ/chẩn đoán | Task scorer |
|---|---|---|---|
| Tầng 2 — semantic | Route Macro-F1; Slot micro-F1 | Route Accuracy/confusion/support; Slot Exact Match; Clarification P/R/F1 | T50B |
| Tầng 2 — retrieval | Macro Recall@k (recall node gold từng câu, trung bình theo câu) và allFound tại top-5, top-10, 6 KB, 12 KB, 36 KB, khớp theo ID hoặc node cha có text đầy đủ (ADR-0117) | document coverage; median/p95 latency. Không báo precision/F1 (ADR-0117, ADR-0119 — lý do O2/O3); Recall@5 theo requirement group/Context Precision@5 của T50A là lịch sử | T50A → T164 |
| Tầng 3 — answer | **Overall** = trung bình Citation/Reasoning/Conclusion Accuracy (ADR-0119, chỉ số chính) | Strict Answer Success = AND của ba score; từng score; error type | T50C → T164 |
| Tầng 3 — verifier | Verifier F1 (positive = answer có lỗi) | Precision/Recall; False Accept/Reject Rate; independently judged Repair Success Rate | T50D |

Chi tiết công thức/edge case ở framework mục 4/5/9/10; các thay đổi sau protocol
lock phải version lại, không tune bằng test. Không triển khai thêm một bộ generic
faithfulness/correctness judge trùng chức năng ba score đã chọn.

- Route gold là nhãn theo policy nguồn, không phải route có output tốt nhất trên
  benchmark; ghi support từng lớp. `NO_ROUTE`/error chỉ là trạng thái eval, không
  runtime route thứ tư. Slot dùng closed schema và normalization khóa trước test.
- Retrieval đếm 5 unit cuối, không đếm mọi descendant thành nhiều hit; coverage
  phải thực sự nằm trong text đưa vào context. Một acceptable ID không tự thay
  mọi required evidence. Mẫu số/nhóm thay thế được khóa trong gold contract.
- Ba answer score là 0/1 trên expected grounded; expected non-grounded là N/A.
  Non-answer/lỗi generation trên expected grounded không được loại khỏi mẫu.
  Judge invalid output là evaluation failure, không tự gán score; phải giải quyết
  hoặc báo run chưa hoàn chỉnh, không công bố tỷ lệ final trên phần còn lại.
- Verifier được chấm trên nhãn độc lập trước repair; không dùng chính quyết định
  PASS của verifier làm gold cho repair. FAR = FN/(TP+FN); FRR = FP/(TN+FP).
- Khóa judge trên dev (T59A), audit output phân tầng và lưu failure/coverage. Báo
  numerator/denominator, paired delta và CI 95% theo question family khi khả thi;
  mẫu nhỏ phải ghi rõ độ bất định, không coi fixture cân bằng là tỷ lệ lỗi thực tế.

### 8.7 Metric ngoài phạm vi và gate vẫn giữ

Không yêu cầu Legal Data Accuracy, Tree Structural Accuracy, Entity/Relation F1,
Mapping Accuracy, Behavior Accuracy, End-to-End Success Rate; không tạo gold data
riêng cho Tầng 1. Giữ provenance/hash/ownership/no-dangling gate, source review,
regression tests, bounded repair và browser E2E. Audit T57 là checklist phát hiện/
xử lý lỗi để khóa baseline, không phải một thí nghiệm Tầng 1 trá hình.

## 9. Yêu cầu phi chức năng

- **Tái lập:** dependency, config, dataset, index, prompt và benchmark có version/hash.
- **Đúng đắn:** không có citation tới node/document không tồn tại.
- **Bảo mật:** không commit/log `.env`, API key hoặc credential.
- **Độ tin cậy:** provider có timeout; lỗi được chuyển thành response có cấu trúc.
- **Khả năng debug:** mỗi request có request ID, route và retrieval trace máy đọc được.
- **Khả năng dùng:** giao diện tiếng Việt, dùng được bằng bàn phím và lỗi không chỉ
  biểu diễn bằng màu.
- **Phạm vi:** hệ thống không tự nhận là tư vấn pháp lý chính thức.

## 10. Công nghệ và cấu trúc repo

### 10.1 Công nghệ hiện tại

- Python 3.11–3.12, quản lý bằng `uv`.
- Pydantic cho schema boundary; PyMuPDF cho PDF; HTTPX cho provider.
- Pytest, Ruff và mypy cho chất lượng Python.
- Qdrant cho dense/sparse index; NetworkX + JSON có phiên bản cho graph MVP.
- LangGraph hoặc state-graph tương đương cho workflow có giới hạn, chỉ chốt
  dependency/version sau task pilot.
- Query-time LLM dùng `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính thức
  theo ADR-0035/ADR-0037: decision agent non-thinking, `temperature=0`; generator
  và verifier chọn non-thinking hoặc thinking `high` theo độ phức tạp/rủi ro;
- Vector embedding, reranker và frontend chỉ được chốt bằng task/ADR
  tương ứng; không coi placeholder README là quyết định.

### 10.2 Cấu trúc mục tiêu

```text
apps/
  api/                         # API boundary và orchestration
  web/                         # Giao diện demo
packages/
  data_pipeline/
    src/edu_law_data/
    tests/
  rag_engine/
    src/edu_law_rag/
    tests/
  eval_harness/
    src/edu_law_eval/
    tests/
configs/
data/
  raw/                         # nguồn bất biến
  main_data/                   # ba canonical + extraction support bất biến
  interim_markdown/            # artifact extraction hiện tại, tái sinh được
  processed/                   # dataset sạch đã validation
  benchmarks/                  # development/test và manifest
  reports/                     # kết quả đánh giá
  # checkpoint/adapter lớn nằm ngoài Git
docs/
  intent/
  ideas/
  specs/
  decisions/
tasks/
tests/
  integration/
```

Business logic phải nằm trong package có test. `scripts/` chỉ được chứa wrapper
mỏng hoặc migration tạm thời có ghi trạng thái legacy.

## 11. Lệnh

Các lệnh đang tồn tại và phải tiếp tục hoạt động:

```powershell
uv sync
uv run edu-law data --help
uv run edu-law data prepare-markdown
uv run pytest packages/data_pipeline/tests -q
uv run ruff check packages/data_pipeline
uv run mypy packages/data_pipeline/src
```

Lệnh cho retrieval, evaluation, API và frontend chỉ được thêm khi module tương
ứng được triển khai và phải được cập nhật vào Specification/README cùng task đó.

## 12. Quy ước code

- Identifier/schema dùng tiếng Anh; tài liệu và thông báo cho người dùng dùng
  tiếng Việt.
- Python public/core có type hint; boundary ngoài dùng Pydantic hoặc schema tương đương.
- Ưu tiên hàm thuần và immutable value object cho logic retrieval/evaluation.
- Path dùng `pathlib.Path`; text pháp lý đọc/ghi UTF-8.
- Không để domain logic trong route handler, React component hoặc notebook.
- Mọi hành vi mới có unit/integration test tương ứng; unit test không gọi mạng.

## 13. Chiến lược kiểm thử

### Unit test

- Corpus allowlist, hash, page mapping và stable node ID.
- Normalization bảo toàn nghĩa và segmentation cấu trúc.
- Fusion/ranking, route rule, fallback và expansion limit.
- Tree cycle/orphan/order; entity/relation allowlist và entity–tree mapping.
- Citation mapping, abstention và schema validation.
- General LLM không citation; validation schema/manifest thí nghiệm RAG.

### Golden-data test

- Ít nhất một đoạn text PDF, một trang scan và mapping text→scan 3626.
- Article–Clause–Point lồng nhau và một layout/bảng khó nếu corpus có.
- Expected output được kiểm duyệt thủ công và không phụ thuộc khoảng trắng mong manh.

### Integration test

- Clean dataset → index → retrieval đúng node trên fixture.
- Cùng câu hỏi chạy qua Standard và Hierarchical retriever theo cùng contract.
- Graph JSON nạp được, traversal ánh xạ về tree evidence.
- Fake LLM chạy clarification/routing/general/grounded answer có tính xác định.
- API từ chối source path hoặc node ngoài allowlist.

### End-to-end test

- Câu trực tiếp có answer/citation.
- Đối chiếu trực tiếp đa văn bản có thể chạy Hybrid; câu multi-hop/quan hệ
  cấu trúc cần thiết chạy `HIERARCHICAL_RAG`.
- Câu ngoài phạm vi chạy `GENERAL_LLM`, có notice và không citation.
- Thiếu evidence trả `ABSTENTION`.
- Lỗi provider hiển thị trạng thái có thể hiểu được.

## 14. Definition of Done

Một task chỉ hoàn thành khi:

- Acceptance criteria đạt và có bằng chứng kiểm chứng.
- Test tập trung, lint và type check liên quan đều đạt.
- Không sửa dữ liệu nguồn hoặc làm mất provenance.
- Không để debug output, secret, cache hoặc artifact lớn vào Git.
- Hành vi/cấu hình công khai mới được cập nhật tài liệu.
- Không mở rộng phạm vi ngoài task.

## 15. Tiêu chí thành công của đề tài

### Dữ liệu

- [ ] Index manifest có đúng ba logical document.
- [ ] 3626/2022 không bị index hai lần và citation luôn về bản scan canonical.
- [ ] Không còn trang `PENDING_VLM`/`FAILED` trong dataset được công bố.
- [ ] Mọi node có document ID, hierarchy path, canonical page và source hash.
- [ ] Checklist nguồn/provenance và finding chặn baseline được xử lý trước benchmark;
  đây là gate kỹ thuật, không yêu cầu metric/bộ gold nghiên cứu riêng Tầng 1.

### Tree–Graph retrieval và adaptive workflow

- [ ] Standard và Hierarchical retriever dùng cùng hợp đồng Evidence.
- [ ] Tree/graph/mapping artifact đạt schema, provenance và traversal limit.
- [ ] Clarification/Router có typed output, route trace và được đánh giá trên benchmark.
- [ ] So sánh Standard–Hierarchical giữ cố định các biến ngoài retrieval.
- [ ] Báo cáo có metric tổng thể, theo nhóm câu hỏi và phân tích lỗi.

### Question answering

- [ ] Mọi answer trong phạm vi chỉ dùng evidence đã retrieval.
- [ ] Citation trỏ tới node canonical tồn tại và hỗ trợ claim tương ứng.
- [ ] Hệ thống abstain khi evidence không đủ và không fallback sang kiến thức chung.
- [ ] General LLM luôn không retrieval/citation ĐHQGHN và có notice.
- [ ] Citation/Reasoning/Conclusion Accuracy được báo riêng bằng rubric đã khóa;
  verifier có F1/FAR/FRR và repair success được kiểm độc lập, chỉ Tầng 2/3.


### Sản phẩm và khóa luận

- [ ] Luồng hỏi → retrieval → answer → citation chạy được end-to-end.
- [ ] Demo tối thiểu bao phủ Standard, Hierarchical, Clarification, General LLM và
  insufficient-evidence.
- [ ] Artifact thí nghiệm có config/hash và có thể tái lập.
- [ ] Kết quả âm hoặc không có ý nghĩa thống kê vẫn được báo trung thực.

## 16. Ranh giới thực hiện

### Luôn thực hiện

- Đọc Specification và task liên quan trước khi sửa code.
- Giữ nguồn pháp lý bất biến và validation trước khi index.
- Tách development set khỏi benchmark test.
- Sinh citation từ metadata tin cậy.
- Chạy test tương ứng trước khi đánh dấu task hoàn thành.

### Phải hỏi trước

- Thêm tài liệu thứ tư hoặc thay đổi ba canonical document.
- Đổi clean-data schema, public API hoặc benchmark đã khóa.
- Mở rộng graph entity/relation ngoài allowlist, agent loop hoặc SFT experiment
  ngoài hai kích thước đã khóa.
- Thêm dependency hạ tầng lớn, Neo4j hoặc dùng checkpoint SFT trong demo.
- Giảm quality threshold hoặc bỏ một metric chính.

### Tuyệt đối không

- Sửa/xóa dữ liệu nguồn hoặc suy diễn nội dung pháp lý chưa có bằng chứng.
- Tune bằng benchmark test đã khóa.
- Bịa citation, node, document number, page hoặc metadata hiệu lực.
- Cho LLM trả lời câu trong phạm vi khi evidence không đủ.
- Gắn citation ĐHQGHN cho General LLM hoặc trình bày nó là grounded answer.
- Train/tune/chọn checkpoint bằng benchmark test đã khóa.
- Commit secret, `.env`, model checkpoint hoặc cache sinh tự động.
- Bỏ test lỗi chỉ để pipeline xanh.

## 17. Câu hỏi còn mở

1. Standard RAG stack đã được khóa theo ADR-0008; chỉ mở lại nếu có ADR mới và
   tuyệt đối không dùng benchmark test để tune.
2. Router/Clarification dùng rule, LLM structured output hay kết hợp?
3. Route fallback, graph hop/node limit và confidence threshold cụ thể là bao nhiêu?
4. T25–T26 đã chạy full bằng DeepSeek-V4-Flash qua FPT; tỷ lệ coverage sau retry,
   phân bố candidate và sample quality được ghi trong ADR-0010/status. Chi phí token
   thực tế vẫn cần lấy từ dashboard FPT nếu dùng làm số liệu báo cáo.
5. Ai có thể review thêm một mẫu benchmark ngoài tác giả?
6. Có đủ bằng chứng để gán applicability theo khóa/năm hay chỉ so sánh theo văn bản?

Mỗi câu trả lời ảnh hưởng kiến trúc hoặc thực nghiệm phải được ghi bằng task,
Specification update hoặc ADR trước khi implementation phụ thuộc vào nó.
## Development full-answer evaluation T104

Random50 có phân tầng từ candidate300, seed/quotas/metadata coverage/source
hash/sample hash/IDs khóa trước model calls; không chọn theo performance.
50×3 Hybrid/Book/Adaptive cùng guards, chỉ force retrieval baseline; Adaptive
router thật. Stable FUSED, các experiment T98–T103 disabled. Runtime không nhận
gold; giữ câu hỏi và context rỗng như T86. Raw responses/audit lưu độc lập,
deferred judging chưa có điểm; saved judge độc lập consistent-input ADR0055
sau khi dừng GPU. 45 grounded chấm axes/strict và retrieval2.2;5non-grounded
N/A các metric đó, behavior riêng trên50. Candidates development chưa duyệt
người, không là held-out hoặc legal accuracy. T104 plan.
