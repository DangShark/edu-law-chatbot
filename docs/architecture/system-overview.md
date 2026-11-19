# Tổng quan hệ thống Edu-Law Chatbot (Adaptive Tree–Graph RAG)

Tài liệu mô tả **hệ thống phục vụ hiện tại** (mở băng từ 18/11, F48.4; mốc tái lập là tag `freeze-20261118` và
`freeze-20261118-k3`): profile `RESEARCH_PROFILE_ENVIRONMENT` trong
[runtime.py](../../packages/rag_engine/src/edu_law_rag/workflow/runtime.py), cũng là cấu hình mặc định của app
([ADR-0119](../decisions/0119-final-research-configuration-and-metrics.md),
[ADR-0120](../decisions/0120-retrieval-reading-router-v10-1.md)). Nếu khác nhau, ưu tiên
[intent](../intent/edu-law-chatbot.md), ADR trong [decisions](../decisions/) rồi
[specification](../specs/adaptive-legal-tree-graph-rag-spec.md).

## 1. Hệ thống làm gì

Chatbot hỏi–đáp ba quy chế đào tạo đại học ĐHQGHN. Mỗi câu hỏi được truy xuất đúng văn bản/Điều/Khoản/Điểm, trả lời
bằng tiếng Việt bám căn cứ và kèm trích dẫn (văn bản, Điều, Khoản, Điểm, trang bản scan) để người dùng tự kiểm.

| Thành phần | Giá trị |
|---|---|
| Corpus | QĐ 3079/2010, 5115/2014, 3626/2022 trong `data/main_data/` (bản text 3626/2022 chỉ hỗ trợ trích xuất) |
| LLM lúc trả lời | Qwen3.5-4B qua EmpirioLabs, temperature 0, thinking cho mọi câu có căn cứ |
| Embedding | `AITeamVN/Vietnamese_Embedding` (1.024 chiều, tối đa 2.048 token) |
| LLM offline | DeepSeek V4.1 Flash: dựng graph và làm judge |
| Không làm | Fine-tune/SFT/QLoRA, ACD ([ADR-0097](../decisions/0097-remove-training-acd-scope.md)); tài liệu ngoài 3 quy chế |

## 2. Luồng một câu hỏi

```mermaid
flowchart TB
    Q["Câu hỏi"] --> SC["Phân tích phạm vi<br/>regex + 1 lượt Qwen không thinking<br/>(quy chế được hỏi, năm nhập học)"]
    SC --> HR["Truy xuất Hybrid<br/>(không gọi LLM)"]
    HR --> RT{"Router V14_ENSEMBLE<br/>2 lượt Qwen có thinking song song:<br/>V11 (gói Hybrid) + V13_TOC (mục lục)"}
    RT -->|"ngoài phạm vi<br/>(scope guard CORPUS_V1)"| GL["GENERAL_LLM<br/>từ chối lịch sự"]
    RT -->|"tra cứu"| HY["HYBRID_RAG"]
    RT -->|"một router thấy thiếu căn cứ<br/>hoặc quy chế không quy định"| HI["HIERARCHICAL_RAG<br/>Tree + Graph + Link"]
    HY --> GEN["Sinh đáp án có trích dẫn<br/>context 6 KB, thinking DEEP"]
    HI --> GEN
    GEN --> VER["Citation Verifier<br/>+ kiểm phép tính tất định"]
    VER -->|FAIL| REP["Sửa"] --> VER
    VER -->|PASS| OUT["Câu trả lời + nguồn + trace"]
    VER -->|"hết lượt / không quy định"| ABS["Từ chối có giải thích"]
    OUT --> API["query_api (REST/SSE)"] --> WEB["apps/web"]
```

Các điểm quyết định:

0. **Phạm vi văn bản** ([question_scope.py](../../packages/rag_engine/src/edu_law_rag/workflow/question_scope.py),
   [scope_extraction.py](../../packages/rag_engine/src/edu_law_rag/workflow/scope_extraction.py)): regex và một lượt Qwen
   (`QWEN_ALWAYS_V2`, prompt `FULL_V1`) luôn cùng chạy; Qwen trích nhắc đến quy chế/năm kèm đoạn trích, code kiểm rồi
   ánh xạ năm nhập học → quy chế (F22.1). Qwen lỗi thì giữ kết quả regex
   ([ADR-0122](../decisions/0122-scope-extraction-regex-and-qwen.md)).
1. **Router V14_ENSEMBLE** ([routing.py](../../packages/rag_engine/src/edu_law_rag/workflow/routing.py),
   [ADR-0132](../decisions/0132-router-v14-ensemble-6kb-graph-r4e.md)): hai thành viên chạy song song trên cùng gói
   Hybrid 6 KB. V11_BINARY hỏi gói có Điều quy định trực tiếp không và có thiếu quy định ngoài gói không; V13_TOC đọc
   thêm mục lục Điều của quy chế áp dụng ([router_toc.py](../../packages/rag_engine/src/edu_law_rag/workflow/router_toc.py)),
   nêu Điều quyết định cho điều được hỏi và từng dữ kiện, rồi code kiểm các Điều đó có trong gói không. Một thành viên
   chọn Hierarchical là đi Hierarchical; GENERAL chỉ khi cả hai thấy ngoài phạm vi; thành viên lỗi không phủ quyết, cả
   hai lỗi thì về Hybrid. V11 không thấy Điều quyết định thì bỏ phiếu Hierarchical; luật C3 bỏ phiếu Hybrid
   ([ADR-0133](../decisions/0133-router-v11-no-direct-votes-hybrid.md)) đã rút lại và gỡ khỏi code 19/11.
2. **Không hỏi lại** (`ADAPTIVE_CLARIFICATION_RESPONSE=OFF`): câu thiếu dữ kiện được trả lời có điều kiện.
3. **Scope guard** ([scope_guard.py](../../packages/rag_engine/src/edu_law_rag/workflow/scope_guard.py)): câu router coi
   là ngoài phạm vi nhưng dùng từ vựng của corpus được đưa về Hybrid; câu về trường ngoài ĐHQGHN vẫn ngoài phạm vi.
4. **Không quy định thì từ chối** (`ADAPTIVE_NOT_REGULATED=ABSTAIN_V1`): không suy rộng sang đối tượng/tình huống khác.
5. **Verifier**: kiểm trích dẫn, phép tính, phủ đủ quy chế được hỏi; tính sai thì chặn, lỗi định dạng phép tính thì
   không chặn.

## 3. Hai nhánh truy xuất

### 3.1 HYBRID_RAG (`FAMILY_V1` + `ARTICLE_MERGE_V1`)

- Đơn vị: 726 family pháp lý (một Khoản cùng các Điểm, hoặc phần dẫn của Điều).
- Dense AITeamVN + BM25, gộp RRF 1:1, 50 ứng viên
  ([family-hybrid-v1.yaml](../../configs/retrieval/family-hybrid-v1.yaml),
  [family_hybrid.py](../../packages/rag_engine/src/edu_law_rag/retrieval/family_hybrid.py)).
- Điều ngắn (≤ 1.800 byte) được trình bày nguyên Điều
  ([article_merge.py](../../packages/rag_engine/src/edu_law_rag/workflow/article_merge.py)); context chọn xoay vòng
  theo văn bản, tối đa 6 KB (ADR-0132). Hybrid xếp hạng phẳng, không mở rộng theo cấu trúc (hợp đồng nhánh,
  [ADR-0131](../decisions/0131-cost-quality-criterion-and-branch-contract.md)).

### 3.2 HIERARCHICAL_RAG (`GRAPH_NATIVE_V1`, [ADR-0115](../decisions/0115-text-free-hierarchical-retrieval.md))

Nhánh này **không** chạy dense/BM25 trên văn bản quy chế; căn cứ được neo bằng Graph + Tree + Link:

1. **Link**: nối câu hỏi với khái niệm của graph (khớp nhãn/alias + dense trên biểu diễn khái niệm, RRF); Qwen chọn
   khái niệm (`ADAPTIVE_CONCEPT_SELECTION=QWEN_V1`).
2. **Score + Tree**: chấm Khoản/Điểm theo khái niệm mà quy tắc của node nói tới, cộng dồn theo cây; Qwen chọn Điều
   (`ADAPTIVE_ARTICLE_SELECTION=QWEN_V1`) và thuộc tính quy tắc (`ADAPTIVE_RULE_FACETS=QWEN_V1`).
3. **Graph walk** (`ANCHORS_COMPACT_V2`, quan hệ `DEFINES`): đi cạnh theo nhu cầu lập luận, chặn nút trung tâm, đóng đủ
   đối ứng giữa các quy chế khi câu so sánh ([ADR-0116](../decisions/0116-graph-concept-layer-and-coverage-context.md)).
   Mồi là 6 family đầu của Hybrid (F38.2); walk APPLY đi `LEADS_TO`/`PARAMETER_OF` hai chiều (F46.2).
4. **Chọn tập căn cứ**: Qwen chọn tập evidence cuối (`ADAPTIVE_EVIDENCE_SET=QWEN_V2`), gói `ANCHORED_V1`, sắp theo độ
   liên quan.
5. **Đóng gói**: B4 thêm láng giềng cấu trúc của 3 Điều đầu (chỉ nhánh này, ADR-0131), không cắt đơn vị do graph
   walk thêm (F46.3).
6. **Trả lời**: context 6 KB, thinking; self-consistency K3 (3 bản nháp + 1 lượt chọn) khi ngữ cảnh có hơn 6 đơn vị
   (ADR-0119, ADR-0132 mục 5).

Dữ liệu nhánh: Graph v3 `legal-rule-graph-v3-curated-r4e-20261118`; Legal Rule Graph v1, GT-Link repair v3, concept
aliases v2, concept equivalence v3 giữ release `*-curated-r3-20261030` dưới `data/indexes/`, cùng một Tree.

## 4. Dữ liệu offline

| Lớp | Artifact | Vai trò |
|---|---|---|
| Nguồn | `data/main_data/` | Bất biến; trang và trích dẫn ánh xạ về bản scan canonical |
| Markdown | `data/interim_markdown/` | PDF → Markdown (VLM), có provenance/hash |
| Tree | `clean-tree-v1-2` / `citation-tree.json` của bundle | Chương › Điều › Khoản › Điểm, trang |
| Bundle BookRAG | `data/indexes/bookrag-aiteamvn-2048-*-20261026` | Tree + family + vector + mapping |
| Graph/Link | Graph v3 `*-curated-r4e-20261118`, còn lại `*-curated-r3-20261030` | Nhánh Hierarchical |

`data/processed/`, `data/indexes/` và `data/model_cache/` là artifact sinh cục bộ, không có trong Git. Danh mục đầy
đủ: [data/README.md](../../data/README.md).

## 5. Cấu hình phục vụ

`RESEARCH_PROFILE_ENVIRONMENT` (đầy đủ trong `runtime.py`; test
`test_deployment_environment_is_the_research_profile_and_keeps_explicit_settings` và
`test_v10_1_is_the_promoted_profile_and_v7_keeps_its_own_name` khóa giá trị):

| Biến | Giá trị |
|---|---|
| `ADAPTIVE_ROUTER_PROFILE` | `V14_ENSEMBLE` (ADR-0132) |
| `ADAPTIVE_GRAPH_V3_RELEASE` | `legal-rule-graph-v3-curated-r4e-20261118` (ADR-0132) |
| `ADAPTIVE_RETRIEVAL_QUERY` / `ADAPTIVE_HIER_TEXT_SEEDS` | `APPLICABILITY_STRIPPED_V1` / `HYBRID_SEEDS_V1` (ADR-0130) |
| `ADAPTIVE_STRUCTURAL_PACKING` / `_GRAPH` | `HIERARCHICAL_V1` (ADR-0131) / `KEEP_V1` (ADR-0132) |
| `ADAPTIVE_GRAPH_CHAIN_DIRECTION` | `BOTH_V1` (ADR-0132) |
| `ADAPTIVE_HYBRID_PROFILE` / `ADAPTIVE_EVIDENCE_UNIT_PROFILE` | `FAMILY_V1` / `ARTICLE_MERGE_V1` |
| `ADAPTIVE_BOOKRAG_PROFILE` | `GRAPH_NATIVE_V1` |
| `ADAPTIVE_GRAPH_WALK` / `ADAPTIVE_GRAPH_NATIVE_PACK` / `ADAPTIVE_EVIDENCE_SET` | `ANCHORS_COMPACT_V2` / `ANCHORED_V1` / `QWEN_V2` |
| `ADAPTIVE_ANSWER_PROFILE` / `ADAPTIVE_BOOKRAG_ANSWER_PROFILE` | `COMPACT_V2` / `LEGACY` |
| `ADAPTIVE_ANSWER_CONTEXT_BYTES` | `6000` (ADR-0132; LightRAG/RAPTOR giữ 24 KB) |
| `ADAPTIVE_REASONING_MODE` | `DEEP` |
| `ADAPTIVE_SELF_CONSISTENCY` | `USC_K3_V1` chỉ ở Hierarchical (ADR-0132 mục 5; `OFF` ở `freeze-20261118`) |
| `ADAPTIVE_CLARIFICATION_RESPONSE` | `OFF` |
| `ADAPTIVE_SCOPE_GUARD` / `ADAPTIVE_NOT_REGULATED` | `CORPUS_V1` / `ABSTAIN_V1` |
| `ADAPTIVE_RELATION_MAP`, `ADAPTIVE_PLAN_SOLVE_GATE`, `ADAPTIVE_ICL_GATE` | `OFF` |

App ASGI dùng profile này qua `deployment_environment()`; biến `ADAPTIVE_*` đặt trong `.env` vẫn ghi đè được và khi đó
API ghi cảnh báo nêu tên biến bị đổi. Các giá trị profile khác còn trong code là đường quay về hoặc arm so sánh, không
thuộc hệ thống báo cáo.

## 6. Đánh giá

- **Benchmark cuối**: test-v2, 200 câu taxonomy bốn trục, khóa 18/11/2026 ngoài repo; repo giữ commitment
  `data/benchmarks/test-v2.commitment.json` ([data/benchmarks](../../data/benchmarks/README.md)). Bộ dev: capability-v1
  (300 câu, ADR-0124) và dev-100 (100 câu test-v1 r5 đã chạy, F43).
- **Tiêu chí**: chất lượng theo chi phí — Overall, recall căn cứ, số call Qwen, thời gian, kích thước ngữ cảnh
  ([ADR-0131](../decisions/0131-cost-quality-criterion-and-branch-contract.md)).
- **Hệ thống so sánh**: Adaptive, ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG, RAPTOR; chấm chung một bộ chấm
  `edu_law_eval.capability` ([spec](../specs/capability-v1-scoring-spec.md)).
- **Chỉ số chính**: judge DeepSeek chấm citation/reasoning/conclusion (0/1), Overall = trung bình; T9 chấm theo nghĩa
  "không đủ căn cứ"; phụ: recall căn cứ trong ngữ cảnh cuối, độ đúng nhánh của router.
- Bộ v2.3 và capability-v1 là **tập tinh chỉnh**, không dùng làm số báo cáo cuối. Số dev-100 của router V14 là
  lạc quan (router chọn trên dev).

## 7. Bố cục code

| Package | Trách nhiệm |
|---|---|
| `packages/data_pipeline` (`edu-law`) | PDF → Markdown → Tree, provenance |
| `packages/rag_engine` (`edu-law-rag`) | Retrieval (Hybrid, BookRAG/Hierarchical, rule graph), workflow, provider, CLI dựng dữ liệu |
| `packages/eval_harness` (`edu-law-eval`) | Bộ chấm capability-v1, judge, thống kê so cặp |
| `packages/query_api` + `apps/api` | HTTP/SSE gọi workflow |
| `apps/web` | Giao diện chat + bảng nguồn |

Chi tiết: [repository-layout.md](repository-layout.md).

## 8. Giới hạn đã biết

- Router bắt được khoảng 70% số câu mà gói Hybrid 6 KB thiếu căn cứ (capability-v1, 33/47) và tự dao động 8–13%
  số câu giữa hai lần chạy; F46.2/F46.3 vào phục vụ trước khi đo live (ADR-0132).
- Nhánh Hierarchical tốn nhiều call nhất (khoảng 10 call/câu khi không K3, thêm khoảng 2–4 call khi K3 chạy).
- Judge là LLM; gold chưa có chuyên gia pháp lý duyệt toàn bộ.
- Cây gắn đoạn cuối của một Khoản vào Điểm cuối cùng ở một số Điều (lỗi Tree đã biết, không sửa trước lượt chạy cuối).
