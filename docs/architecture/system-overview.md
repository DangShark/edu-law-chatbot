# Tổng quan hệ thống Edu-Law Chatbot (Adaptive Tree–Graph RAG)

Ảnh chụp trạng thái ngày 20/10/2026. Tài liệu mô tả hệ thống **đang có trong repo**: mặc định runtime, cấu hình
tốt nhất đã đo và các nhánh thử nghiệm còn OFF. Không phải specification đích; nếu khác nhau, ưu tiên
[intent](../intent/edu-law-chatbot.md), ADR mới nhất trong [decisions](../decisions/) rồi
[specification](../specs/adaptive-legal-tree-graph-rag-spec.md). Trạng thái chi tiết: [current.md](../status/current.md).

## 1. Hệ thống làm gì

Chatbot hỏi–đáp quy chế đào tạo đại học ĐHQGHN cho sinh viên. Một lượt truy vấn gồm: phân tích câu hỏi → truy xuất
đúng văn bản/điều/khoản → sinh câu trả lời tiếng Việt bám căn cứ → trả kèm trích dẫn (văn bản, điều, khoản, điểm,
trang) để kiểm chứng.

| Thành phần | Giá trị hiện hành |
|---|---|
| Corpus | 3 quy chế khóa trong `data/main_data/`: QĐ 3079/2010, 5115/2014, 3626/2022 (bản text 3626/2022 chỉ hỗ trợ trích xuất) |
| LLM query-time | Qwen3.5-4B qua EmpirioLabs, temperature 0 (router, clarification, planner, sinh, kiểm chứng, sửa) |
| Thinking | Bật cho vai trò DEEP (sinh/sửa/kiểm chứng DEEP), ngân sách 1024 token — mặc định từ T156 |
| Embedding | `AITeamVN/Vietnamese_Embedding`, 1.024 chiều, chuẩn hóa L2, max 2.048 token |
| LLM offline | DeepSeek V4.1 Flash (`deepseek-flash`): xây graph/rule card, judge đánh giá |
| Không làm | Fine-tune/SFT/QLoRA, ACD (hủy theo ADR-0097); tài liệu ngoài 3 quy chế |

## 2. Kiến trúc tổng thể

```mermaid
flowchart TB
    subgraph OFF["Offline — dữ liệu & index"]
        PDF["3 PDF canonical<br/>data/main_data/"] --> MD["PDF → Markdown (VLM)<br/>data/interim_markdown/"]
        MD --> TREE["Legal Tree<br/>Văn bản › Chương › Điều › Khoản › Điểm<br/>citation-tree.json + trang canonical"]
        TREE --> FAM["726 legal family<br/>(Khoản + các Điểm, hoặc Điều không Khoản)"]
        FAM --> VEC["Vector family/entity<br/>AITeamVN"]
        TREE --> G2["Graph v2 (bundle BookRAG)<br/>entity + MAPPED_TO + CORRESPONDS_TO"]
        TREE --> LRG["Legal Rule Graph v1 (Graph v3)<br/>888 concept · 1.941 rule card<br/>64 dẫn chiếu · 571 mapping phiên bản"]
    end

    subgraph ON["Query-time — Adaptive workflow (packages/rag_engine)"]
        Q["Câu hỏi + context<br/>(khóa, năm nhập học…)"] --> AN["Phân tích phạm vi<br/>question_scope"]
        AN --> CL["Clarification gate<br/>APPLICABILITY_V1"]
        CL --> RT{"LLM Router V4"}
        RT -->|"tra cứu đơn giản"| HY["HYBRID_RAG<br/>dense + BM25 + RRF"]
        RT -->|"so sánh, tình huống,<br/>tính toán, dẫn chiếu"| BK["HIERARCHICAL_RAG<br/>BookRAG (Tree + Graph + Mapping)"]
        RT -->|"ngoài phạm vi"| GL["GENERAL_LLM<br/>từ chối lịch sự, không gọi LLM"]
        HY --> EP["Chuẩn bị evidence<br/>gộp Điều ngắn, giới hạn byte, lọc văn bản"]
        BK --> EP
        EP --> GEN["Sinh đáp án có trích dẫn<br/>FAST / DEEP (+thinking)"]
        GEN --> VER["Citation Verifier"]
        VER -->|FAIL| REP["Repair (DEEP)"] --> VER
        VER -->|PASS| OUT["Answer + citations + trace"]
        VER -->|"hết lượt sửa"| ABS["Abstention"]
    end

    VEC -.-> HY
    VEC -.-> BK
    G2 -.-> BK
    LRG -.->|"chỉ profile OFF"| BK
    OUT --> API["query_api (REST/SSE)<br/>apps/api"] --> WEB["Web demo<br/>apps/web"]
```

## 3. Dữ liệu và index offline

| Lớp | Artifact | Vai trò |
|---|---|---|
| Nguồn | `data/main_data/canonical/` | Bất biến; mọi trang/citation ánh xạ về bản scan canonical |
| Markdown | `data/interim_markdown/` | Kết quả PDF → Markdown (VLM), có provenance/hash |
| Tree | `citation-tree.json` trong bundle | Phân cấp Điều/Khoản/Điểm, `normalizedText`, trang |
| Family | `EvidenceFamilyIndex` (726 family) | Đơn vị truy xuất của cả hai nhánh |
| Bundle phục vụ (T128) | `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015` | Tree + entity graph + mapping + vector; Hybrid FAMILY_V1 dùng family/vector của bundle này |
| Graph v2 | `data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017` | Thêm 1.104 cạnh `CORRESPONDS_TO` giữa các phiên bản; BookRAG `GRAPH_PRIOR_V1` chạy trên bundle này |
| Legal Rule Graph v1 | `data/indexes/legal-rule-graph-v1-20261018` | Concept dùng chung, rule card có trích dẫn, `REFERS_TO`/`EXCEPTION_TO`, `CORRESPONDS_TO` có `changeType`; audit đạt (rule 0,975; mapping 0,975; dẫn chiếu 0,985) |

**So sánh hai graph** (đo 18–20/10, 0 LLM):

| | Graph v2 (đang dùng) | Legal Rule Graph v1 (chưa dùng trong retrieval mặc định) |
|---|---|---|
| Node | 3.667, trong đó 1.475 là bản sao node cây (PROVISION) | 888 CONCEPT · 1.941 RULE · 1.426 PROVISION (chỉ là điểm neo về Tree) |
| Hub | 3 node DOCUMENT bậc 1.007–1.439 | Không có node DOCUMENT; 95 concept quá chung mang cờ `STOP` |
| Khái niệm dùng chung | 1.333/1.548 khái niệm chỉ nối 1 khoản | 463 concept có mặt ở cả 3 quy chế; 394 concept nối ≥ 3 rule |
| Quan hệ pháp lý | 98 `REFERS_TO`, 12 `EXCEPTION_TO`, không có điều kiện/ngưỡng | Rule card có điều kiện, ngưỡng (so sánh + đơn vị), hệ quả, ngoại lệ, thẩm quyền, thời hạn |
| Mapping phiên bản | Heuristic (giống embedding/tên) | Có `changeType` (UNCHANGED/MODIFIED/SPLIT/MERGED/ADDED/REMOVED) và trích đoạn trước/sau |

## 4. Workflow query-time

Entry point: `AdaptiveWorkflow.run` trong [engine.py](../../packages/rag_engine/src/edu_law_rag/workflow/engine.py);
runtime dựng trong [runtime.py](../../packages/rag_engine/src/edu_law_rag/workflow/runtime.py).

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant W as AdaptiveWorkflow
    participant C as Clarification
    participant R as Router (Qwen)
    participant X as Retriever (Hybrid | BookRAG)
    participant G as Generator (Qwen)
    participant V as Verifier (Qwen + kiểm tất định)

    U->>W: câu hỏi + context
    W->>W: analyze_question (quy chế được hỏi, khóa → quy chế)
    W->>C: evaluate (thiếu dữ kiện?)
    W->>R: route(question, context, documentScope)
    alt GENERAL_LLM
        W-->>U: từ chối ngoài phạm vi (không retrieval, không citation)
    else HYBRID_RAG / HIERARCHICAL_RAG
        W->>X: retrieve (top-k family)
        Note over W,X: Hybrid thiếu evidence/thiếu văn bản → leo thang sang BookRAG
        W->>W: gộp Điều ngắn, giới hạn byte, chọn FAST/DEEP
        W->>C: resolve trên evidence (clarification có căn cứ)
        W->>G: generate (claims + mã evidence E1..En)
        G-->>W: draft
        W->>V: verify (citation, số học, phủ quy chế)
        alt PASS
            W-->>U: Answer + citations + trace
        else FAIL
            W->>G: repair DEEP (tối đa số lượt cố định)
            W->>V: verify lại
            W-->>U: Answer hoặc Abstention
        end
    end
```

Các điểm quyết định:

1. **Clarification** (`APPLICABILITY_V1`): không hỏi lại khi đã biết quy chế áp dụng; quyết định chặn phải có trích
   dẫn. Đây là điểm yếu còn lại: câu hành vi đúng chỉ 3/16 trên held-out.
2. **Router V4** ([routing.py](../../packages/rag_engine/src/edu_law_rag/workflow/routing.py)): tra cứu một ý trong
   một quy chế → Hybrid; so sánh nhiều quy chế, tình huống cá nhân, tính toán, dẫn chiếu, chuỗi hệ quả → BookRAG;
   lỗi JSON/độ tin cậy thấp → Hybrid. Trên dev, V4 gửi khoảng 62% câu sang BookRAG.
3. **FAST/DEEP**: chọn theo số vế, độ dài, lý do route và category của planner BookRAG (khác `SINGLE_HOP` → DEEP).
   Thinking chỉ bật cho DEEP.
4. **Verifier + repair**: kiểm citation, số học, phủ đủ quy chế được hỏi; FAIL → sửa ở chế độ DEEP; hết lượt thì
   trả lời từ chối. `COMPACT_V2` giữ bản nháp khi mọi kiểm tra tất định đã qua.

## 5. Hai nhánh truy xuất

### 5.1 HybridRAG (`HybridProfile.FAMILY_V1` + `ARTICLE_MERGE_V1`)

```mermaid
flowchart LR
    Q["Câu hỏi"] --> D["Dense AITeamVN<br/>trên vector family"]
    Q --> B["BM25 trên family"]
    D --> F["RRF"]
    B --> F
    F --> M["Gộp Điều ngắn<br/>(ARTICLE_MERGE_V1)"]
    M --> S["Chọn context theo văn bản<br/>giới hạn byte"]
```

- Module: [family_hybrid.py](../../packages/rag_engine/src/edu_law_rag/retrieval/family_hybrid.py),
  [article_merge.py](../../packages/rag_engine/src/edu_law_rag/workflow/article_merge.py).
- Không gọi LLM khi truy xuất. Lấy đủ căn cứ ở khoảng 99% số câu của gold-300 (FCR 0,99).

### 5.2 BookRAG (`BookRAGRankingProfile.GRAPH_PRIOR_V1`, graph-pool trên Graph v2)

```mermaid
flowchart LR
    Q["Câu hỏi"] --> P["Planner Qwen<br/>category + 1–4 subquery + entity"]
    P --> T["Mỗi subquery:<br/>dense + BM25 → RRF (text)"]
    P --> E["Entity dense → seed"]
    E --> PPR["PPR 2-hop trên Graph v2<br/>→ điểm graph theo family"]
    T --> RK["Xếp hạng: text trước<br/>(trọng số graph = 0)<br/>+ đuôi graph-pool"]
    PPR --> RK
    RK --> SEL["CoverageAwareSelector<br/>family nguyên vẹn, phủ văn bản"]
    SEL --> GEN["Sinh: COMPACT_V2 + PLAN_SOLVE_V1"]
```

- Module: [retriever.py](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/retriever.py),
  [planner.py](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/planner.py),
  [operators.py](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/operators.py),
  [selection.py](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/selection.py).
- Cấu hình xếp hạng: [bookrag-ranking-v1.yaml](../../configs/retrieval/bookrag-ranking-v1.yaml)
  (`graphWeight 0`, `correspondenceWeight 0`, `graphPool true`).
- Riêng nhánh này nhận thêm hướng dẫn Plan-and-Solve khi sinh đáp án
  ([answer_augmentation.py](../../packages/rag_engine/src/edu_law_rag/workflow/answer_augmentation.py)).

### 5.3 BookRAG trong repo so với paper BookRAG

Paper: `references/papers/BookRAG.pdf` (Wang, Zhou, Fang, arXiv:2512.03413). BookIndex = (Tree, KG, GT-Link);
planner phân loại Single-hop / Multi-hop / Global Aggregation rồi chạy workflow riêng gồm Formulator → Selector →
Reasoner → Synthesizer.

| Thành phần paper | Trong repo hiện tại | Ghi chú |
|---|---|---|
| Tree | Có (citation tree, family) | Dùng để gom Khoản + Điểm và dựng đường dẫn citation |
| KG + Gradient ER | Graph v2 (entity graph T128 + `CORRESPONDS_TO`) | Rời rạc, có hub, khái niệm không dùng chung (mục 3); LRG v1 tốt hơn nhưng chưa là graph của retrieval |
| GT-Link (entity → node cây) | Có (`mapping` của bundle) | Chỉ dùng để chuyển điểm PPR về family |
| Query Classification | Có trường `category` | Chỉ dùng để chọn DEEP; **không đổi workflow** theo category |
| Extract (nối entity câu hỏi với KG) | Entity dense → seed PPR | Không nối với concept đã chuẩn hóa |
| Select_by_Entity / Select_by_Section / Filter_Range | **Không có** | Không điều hướng cây; STRUCTURED_V1 (OFF) có CHAPTER_EXPAND kích hoạt bằng regex |
| Graph_Reasoning (PPR) | Có, trên Graph v2 | Trọng số trong top 5 = 0 (T144: graph hub làm giảm MRR) |
| Text_Reasoning | Dense + BM25 + RRF | Gần như trùng Hybrid → top 5 trùng Hybrid ở 10/15 câu pilot |
| Skyline_Ranker | Bản cũ `SKYLINE_LEGACY`; bản chọn bỏ skyline | Skyline + graph hub làm MRR tụt còn 0,83 (ADR-0101) |
| Decompose → Map → Reduce | Có Decompose (subquery); **không có Map/Reduce** | Sinh một lượt duy nhất trên toàn bộ evidence |

Kết luận đo được (T143–T153): trong cấu hình tốt nhất, graph và mapping chỉ mở rộng ứng viên ngoài top 24
(graph-pool) và không thay đổi top 5; phần tăng chất lượng của nhánh BookRAG đến từ router V4, Plan-and-Solve và
thinking DEEP.

### 5.4 Nhánh BookRAG mới: BookIndex v3 (T157, ADR-0109 — OFF, chờ đo live)

Phân vai do user chốt 20/10: Hybrid lo tra cứu đơn giản/độc lập trong 1–3 quy chế; BookRAG lo câu suy luận, xuyên
văn bản và câu cần liên kết, dựa vào Tree + Graph + Mapping. BookIndex v3 = Tree + Legal Rule Graph v1 + GT-Link
(concept → node cây).

```mermaid
flowchart TB
    Q["Câu hỏi (router V6 → BookRAG)"] --> PL["Planner v3 (Qwen, thinking)<br/>category: SINGLE_HOP / MULTI_HOP / GLOBAL_AGGREGATION<br/>intent: LOOKUP / APPLY / COMPARE_VERSIONS / FOLLOW_REFERENCE / STRUCTURE / ENUMERATE"]
    PL --> DEC["Decompose: 1–4 subquery"]
    PL --> EXT["Extract: entity/câu hỏi → concept LRG<br/>(bỏ concept STOP)"]
    PL -->|"GLOBAL, STRUCTURE/ENUMERATE<br/>hoặc không nối được concept"| SEC["Select_by_Section<br/>(Qwen chọn Chương/Điều từ mục lục)"]
    EXT --> SE["Select_by_Entity<br/>Điều chứa rule về concept (GT-Link)"]
    DEC --> TXT["Text_Reasoning<br/>dense + BM25 + RRF"]
    SE --> NS["Phạm vi mềm N_s =<br/>Selector ∪ ứng viên text"]
    SEC --> NS
    TXT --> NS
    EXT --> GR["Graph_Reasoning<br/>PPR trên LRG (concept–rule–provision,<br/>dẫn chiếu, mapping phiên bản)"]
    NS --> SKY["Skyline_Ranker (S_graph, S_text)<br/>+ Filter_Range cho GLOBAL"]
    GR --> SKY
    SKY --> SEL["Đóng gói family (CoverageAwareSelector dùng chung)"]
    SEL --> REL["Quan hệ theo intent: REFERENCE, VERSION_ALIGN,<br/>SECTION_EXPAND, ARTICLE_DIVERSITY"]
    REL --> MAP["Map (≤ 4): theo vế / theo quy chế / theo Điều"]
    MAP --> RED["Reduce: Plan-and-Solve + ruleCards/versionDiff + mapFindings"]
    RED --> VER["Citation Verifier + repair (dùng chung)"]
```

Bật bằng `ADAPTIVE_BOOKRAG_PROFILE=BOOKINDEX_V3`, `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=MAP_REDUCE_V1`,
`ADAPTIVE_ROUTER_PROFILE=V6` và `ADAPTIVE_RULE_GRAPH_BUNDLE=data/indexes/legal-rule-graph-v1-20261018`. Trace ghi
toán tử đã đưa từng evidence vào (TEXT, ENTITY_SELECT, SECTION_SELECT, GRAPH_PPR, REFERENCE, VERSION_ALIGN,
SECTION_EXPAND), nên đóng góp của graph/tree/mapping đo được theo từng câu.

**E0 offline (20/10, 0 LLM, planner v1 phát lại):** Skyline trên PPR của LRG làm giảm top 5 (ép BookRAG, gold-300 dev
R@5 0,919 → 0,852); bản text-first giữ top 5 nhưng FCR giảm 0,0083 → chưa chọn cấu hình nào. Planner v3,
Select_by_Section và Map/Reduce chưa đo vì cần call live. [Báo cáo E0](../operations/t157-bookindex-e0-20261020.md).

**Live dev (20/10):** Gate R trượt (planner v3 có thinking lỗi 17/155 câu; trên câu không lỗi, câu cấu trúc R@5 0,28 →
0,70); Gate A trượt (Map/Reduce + rule card: strict nhóm mục tiêu 0,847 → 0,856, chậm hơn khoảng 2–3 lần). Nhánh mới
giữ OFF. [Báo cáo live](../operations/t157-bookindex-live-20261020.md).

## 6. Cấu hình: mặc định runtime và cấu hình tốt nhất

> **09/11/2026 — hiện hành: [ADR-0119](../decisions/0119-final-research-configuration-and-metrics.md) và
> [ADR-0120](../decisions/0120-retrieval-reading-router-v10-1.md).** App dùng `RESEARCH_PROFILE_ENVIRONMENT` (router V10.1 đọc câu
> hỏi + retrieval trước khi chọn nhánh, `GRAPH_NATIVE_V1` + r3, 24 KB, DEEP mọi câu, self-consistency chỉ Hierarchical), đúng cấu
> hình arm `FULL_V10_1`; xem `packages/rag_engine/README.md`. Bảng và đoạn ADR-0113 bên dưới là lịch sử (router V4,
> Plan-and-Solve), nay chỉ còn dưới tên `ADR_0113_PROFILE_ENVIRONMENT` cho harness T163.

| Biến môi trường | Mặc định factory (harness) | Cấu hình tốt nhất = mặc định app từ 23/10 (V4 + PLAN_SOLVE_V1 + thinking) |
|---|---|---|
| `ADAPTIVE_ROUTER_PROFILE` | `LEGACY` | `V4` |
| `ADAPTIVE_CLARIFICATION_PROFILE` | `LEGACY` | `APPLICABILITY_V1` |
| `ADAPTIVE_HYBRID_PROFILE` | `ARTICLE_LEGACY` | `FAMILY_V1` |
| `ADAPTIVE_EVIDENCE_UNIT_PROFILE` | `LEGACY` | `ARTICLE_MERGE_V1` |
| `ADAPTIVE_BOOKRAG_RANKING_PROFILE` | `SKYLINE_LEGACY` | `GRAPH_PRIOR_V1` |
| `ADAPTIVE_ANSWER_PROFILE` | `LEGACY` | `COMPACT_V2` |
| `ADAPTIVE_BOOKRAG_ANSWER_PROFILE` | `LEGACY` | `PLAN_SOLVE_V1` |
| `EMPIRIOLABS_DEEP_THINKING` | `1` (T156) | `1` |
| `ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE` | `OFF` | `OFF` |
| `ADAPTIVE_RULE_GRAPH_BUNDLE` | không đặt | không đặt |

Từ 23/10 ([ADR-0113](../decisions/0113-best-profile-deployment-default.md)) app ASGI `apps/api/main.py` dùng cấu hình tốt nhất qua `deployment_environment()`: biến nào đặt trong môi trường/`.env` thì thắng, biến chưa đặt lấy cột phải. Factory `build_workflow_runtime` (dùng bởi harness) giữ cột giữa để receipt cũ tái lập được. Rủi ro đã biết: tiêu chí A2 ở T147 (pilot-238) từng trượt; trước 23/10 cấu hình này chưa được promote vì lý do đó.

## 7. Đánh giá

- **Benchmark hiện hành (từ 23/10, [ADR-0114](../decisions/0114-branch-separation-hierarchical-tree-graph-link.md)):**
  `data/benchmarks/edu-law-benchmark-v2.json`, 347 câu theo kiểu suy luận (OUT_OF_SCOPE 20, CLARIFICATION 15,
  INSUFFICIENT_EVIDENCE 20, L1 70, L2 50, R1 45, R2 30, R3 32, R4 40, R5 25), có nhánh kỳ vọng và đường suy luận gold;
  split dev 173 / held-out 174. Rà bởi agent được user ủy quyền, chưa có chuyên gia pháp lý duyệt.
- **Benchmark cũ (lịch sử, đo T140–T161):** gold-360 tại `data/benchmarks/archive/v1/gold-300-candidates-v1.json`, hash
  `0f00dd14…` ([ADR-0108](../decisions/0108-benchmark-expansion-315-360.md)): DIRECT 86, SYNTHESIS 96, SCENARIO 146,
  CLARIFICATION 11, INSUFFICIENT_EVIDENCE 21; split dev 171 / held-out 189.
- **Retrieval:** R@5, MRR@5, FCR (final context recall) trên context cuối của nhánh router đã chọn.
- **Đáp án:** judge DeepSeek `deepseek-flash`, temperature 0; strict = đúng cả ba tiêu chí (trích dẫn, suy luận,
  kết luận). Có audit mù để kiểm judge.
- **Harness:** [packages/eval_harness](../../packages/eval_harness/), mỗi lượt có freeze, ngân sách call và receipt
  dưới `tmp/`.

**Kết quả chính (đo trên bản 300 câu):**

| Phép đo | Kết quả |
|---|---|
| Retrieval 268 câu grounded (T149) | Adaptive V4 R@5 0,9567 / MRR 0,9253 / FCR 0,9904; Hybrid native 0,9179 / 0,9101 / 0,9871; GraphRAG native 0,4945; BookRAG native 0,4736 |
| Đáp án dev, V4 + PLAN_SOLVE_V1 (T151) | strict 0,840 → **0,920** khi bật thinking DEEP |
| Đáp án held-out (T151) | strict 0,769 → **0,860**; so sánh + tình huống 0,709 → 0,806; DIRECT 0,925 → 1,000; hành vi 2 → 3/16 |
| 30 câu held-out mới (T153 G4) | R@5 V4 0,81; V5 + STRUCTURED_V1 0,80 → không đạt |

## 8. Thí nghiệm đã thử và đang OFF

| Profile | Nội dung | Kết quả |
|---|---|---|
| `GRAPH_CONTEXT_V1` (T145 A1) | Bản đồ căn cứ từ Graph v2 vào prompt | 0,714 < Plan-and-Solve 0,805; tăng verifier FAIL |
| `RULE_GRAPH_V1` (T150I) | Plan-and-Solve + rule card LRG vào prompt | 0,779 < mốc 0,792 (thinking OFF) |
| `RULE_CHECK_V1` (T150K) | So ngưỡng tất định từ rule card | 0,792 < 0,805 (thinking OFF) |
| `STRUCTURED_V1` + router `V5` (T153) | CHAPTER_EXPAND, REFERENCE_FOLLOW, VERSION_ALIGN, ARTICLE_DIVERSITY | Đạt pilot/dev, trượt G4 held-out (kích hoạt bằng regex) |
| `SKYLINE_LEGACY` + graph weight > 0 (T144) | Skyline/PPR trên Graph v2 | MRR giảm do hub; chọn trọng số graph = 0 |

## 9. Bố cục code và lệnh chạy

| Package | Trách nhiệm |
|---|---|
| `packages/data_pipeline` (`edu-law`) | PDF → Markdown → Tree, provenance |
| `packages/rag_engine` (`edu-law-rag`) | Retrieval (Hybrid, BookRAG, rule graph), workflow, provider |
| `packages/eval_harness` (`edu-law-eval`) | Benchmark, split, scorer, judge, harness từng mốc |
| `packages/query_api` + `apps/api` | HTTP/SSE contract mỏng gọi workflow |
| `apps/web` | Giao diện demo chat + bảng nguồn |

Chi tiết bố cục: [repository-layout.md](repository-layout.md). Lệnh kiểm tra: xem [AGENTS.md](../../AGENTS.md) và
README của từng package.

## 10. Giới hạn đã biết

- Benchmark gold-300 phần lớn trả lời được bằng khớp từ, nên trần cải thiện retrieval nhỏ; giá trị của cấu trúc
  cây/graph chủ yếu nằm ở 60 câu nhóm STRUCTURE/CHANGE/REFERENCE/AGGREGATE/MULTIHOP và ở khâu suy luận.
- Held-out gốc đã dùng 3 lần (T141, T147, T151).
- Judge là LLM; gold chưa có chuyên gia pháp lý duyệt.
- Thinking DEEP làm độ trễ mỗi call DEEP tăng từ khoảng 4 s lên 14 s (trung vị).
