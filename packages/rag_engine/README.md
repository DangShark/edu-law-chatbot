# Rag Engine

## Trực quan hóa Tree · Graph · Link (02/11/2026, chỉ đọc, 0 LLM)

`uv run edu-law-rag visualize-tree-graph-link` (`retrieval/rule_graph/tree_graph_link_view.py`,
`tree_graph_link_template.py`, `cli/tree_graph_link_commands.py`) ghi một trang HTML tự chứa, mở offline, cho profile
Hierarchical r3 (`R3_HIERARCHICAL`): Tree `citation-tree.json`, LRG v1, Graph v3, GT-Link repair và concept aliases
`*-curated-r3-20261030`, mỗi release qua loader kiểm hash/manifest và phải cùng Tree. Mặc định ghi
`output/views/tree-graph-link-r3-20261030.html` (artifact sinh cục bộ, ignored; dời khỏi `data/reports/` ngày 07/11); đổi release bằng `--rule-graph/--graph-v3/--gt-link-repair/
--concept-aliases/--tree`, chỉ được ghi dưới `output/views`. Không đổi runtime. Verify:
`uv run pytest packages/rag_engine/tests/retrieval/test_tree_graph_link_view.py -q`.

## Tree v1-2 đang phục vụ (26/10/2026, user: "dùng luôn từ bây giờ")

`edu-law-rag tree-rebase --report data/reports/clean-tree-v1-2/correction-report.json --suffix 20261026`
(`retrieval/tree_rebase.py`, `retrieval/bookrag/source_correction.py`, `cli/tree_rebase_commands.py`) phát hành lại trên
`clean-tree-v1-2`: bundle `bookrag-aiteamvn-2048-v1-full-reviewed-20261026` (`configs/retrieval/bookrag-v1.yaml`) và
`bookrag-aiteamvn-2048-v2-aligned-20261026` (`bookrag-ranking-v1.yaml`) — 1 bản ghi, 7 trích dẫn graph, 1 vector family tính
lại; `legal-rule-graph-v1-20261026` (18 trích dẫn dời vị trí); `legal-rule-graph-v3-20261026`, `gt-link-repair-v1-20261026`,
`concept-aliases-v1-20261026`, `concept-cards-v1-20261026` (gắn lại Tree/LRG, nội dung không đổi). Index chuẩn dựng lại:
`configs/retrieval/standard-v1-4.yaml` → `data/indexes/standard-v1-4/` (runtime `HYBRID_CONFIG`). Release cũ giữ nguyên làm hồ sơ;
receipt đo trước 26/10 gắn Tree v1-1. Verify: `uv run edu-law-rag bookrag-verify`.

## Cấu hình chạy app = cấu hình nghiên cứu cuối (07/11/2026, ADR-0119; thay ADR-0113)

Thí nghiệm F21, mặc định OFF, không thuộc cấu hình phục vụ: `ADAPTIVE_ROUTER_PROFILE=V9` (router đọc thêm kết quả Hybrid,
`workflow/router_evidence.py`; không đạt cổng) và `ADAPTIVE_ROUTE_ESCALATION=ANSWER_EVIDENCE_V1` (tầng hai sau trả lời,
`workflow/route_escalation.py`; chờ user quyết promote), `ADAPTIVE_ROUTER_PROFILE=V10` (router đọc câu hỏi + nguyên văn top 8
Điều Hybrid, code kiểm cạnh đồ thị; giữ để tái lập), `ADAPTIVE_ROUTER_PROFILE=V10_1` ([ADR-0120](../../docs/decisions/0120-retrieval-reading-router-v10-1.md);
đã promote 09/11). `workflow/route_adjudication.py` (kiểm tra hai chiều, không đạt) chưa nối engine. Số đo: `tasks/todo.md` F21.

App ASGI (`uv run uvicorn apps.api.main:app --host 127.0.0.1`) chạy `RESEARCH_PROFILE_ENVIRONMENT` trong
`workflow/runtime.py` (`BEST_PROFILE_ENVIRONMENT` là bí danh): router V10.1 (đọc câu hỏi + top 8 Điều Hybrid, một lượt Qwen
có thinking; bản router V7 giữ tên `RESEARCH_PROFILE_V7_ENVIRONMENT`), Hierarchical `GRAPH_NATIVE_V1` trên năm release
`*-curated-r3-20261030` với `ADAPTIVE_EVIDENCE_SET=QWEN_V2`, Hybrid `FAMILY_V1`, `ARTICLE_MERGE_V1`, context trả lời 24 KB
không khối Graph v3, `ADAPTIVE_REASONING_MODE=DEEP` (mọi câu có căn cứ trả lời thinking như harness đã ép), self-consistency
`USC_K3_V1` chỉ ở nhánh Hierarchical (`ADAPTIVE_SELF_CONSISTENCY_ROUTES=HIERARCHICAL_RAG`). Đây đúng là cấu hình arm
`FULL_V10_1`, tức r3 + `DEEP_24KB` của các số T164-R với router đổi sang V10.1 (test
`test_the_served_research_profile_is_the_measured_r3_24kb_configuration`). Biến
`ADAPTIVE_*` đặt trong `.env`/môi trường vẫn thắng; khi đó API ghi cảnh báo nêu tên key bị ghi đè (`profile_overrides`,
không nêu giá trị) — không chụp ảnh báo cáo khi có cảnh báo này. Profile ADR-0113 cũ (router V4, Plan-and-Solve) giữ tên
`ADR_0113_PROFILE_ENVIRONMENT` cho harness T163. `build_workflow_runtime` gọi trực tiếp (harness) vẫn mặc định LEGACY.
Khởi động app nạp encoder và index, khoảng 4–5 phút. Verify: `uv run --locked --offline pytest
packages/rag_engine/tests/workflow/test_runtime.py packages/query_api/tests/test_api_entrypoint.py`.

| Flag mới (T164-F) | Giá trị | Ý nghĩa |
|---|---|---|
| `ADAPTIVE_SELF_CONSISTENCY_ROUTES` | `ALL` (mặc định) / `HIERARCHICAL_RAG` / `HYBRID_RAG` | Nhánh áp self-consistency; `ALL` giữ arm pilot `DEEP_24KB_SC3` |
| `ADAPTIVE_REASONING_MODE` | `AUTO` (mặc định) / `DEEP` | `AUTO` để mỗi câu chọn FAST/DEEP; `DEEP` trả lời mọi câu có căn cứ ở chế độ thinking |
| `ADAPTIVE_CLARIFICATION_RESPONSE` | `ON` (mặc định) / `OFF` | `OFF` (user 08/11): không bao giờ hỏi lại; câu thiếu dữ kiện được trả lời có điều kiện |
| `ADAPTIVE_SCOPE_GUARD` | `OFF` (mặc định) / `CORPUS_V1` | `workflow/scope_guard.py`: router nói ngoài phạm vi nhưng câu dùng từ vựng của corpus → Hybrid; câu nêu trường khác ngoài ĐHQGHN giữ ngoài phạm vi |
| `ADAPTIVE_NOT_REGULATED` | `OFF` (mặc định) / `ABSTAIN_V1` | Quy tắc "không suy rộng sang đối tượng/tình huống khác; điều được hỏi không có quy định → INSUFFICIENT_EVIDENCE"; mọi vế thiếu căn cứ → ABSTENTION kèm giải thích, không repair |

## T163F nhánh Hierarchical không truy vấn văn bản quy chế (25/10/2026, ADR-0115; mọi cờ OFF, mặc định app không đổi)

| Biến | Giá trị | Tác dụng |
|---|---|---|
| `ADAPTIVE_BOOKRAG_PROFILE` | `GRAPH_NATIVE_V1` | neo chỉ từ Graph + Tree + Link (`retrieval/bookrag/graph_anchors.py`), không dense/BM25/RRF trên văn bản; cần `ADAPTIVE_GRAPH_V3_RELEASE` và `ADAPTIVE_RULE_GRAPH_BUNDLE` |
| `ADAPTIVE_CONCEPT_ALIASES` | `data/indexes/concept-aliases-v1-20261025` | alias khái niệm (DeepSeek, audit 0,78) |
| `ADAPTIVE_CONCEPT_ALIAS_SCOPE` | `LINK` (mặc định) / `CANDIDATES` | `CANDIDATES`: alias chỉ mở rộng ứng viên Qwen chọn, không vào Link tất định (ngưỡng alias ≥ 0,90 của user) |
| `ADAPTIVE_CONCEPT_SELECTION` | `QWEN_V1` | Qwen (vai planner) chọn khái niệm từ ứng viên (`concept_selection.py`) |
| `ADAPTIVE_GT_LINK_REPAIR` | `data/indexes/gt-link-repair-v1-20261025` | khái niệm cho 45/59 điều khoản GT-Link bỏ sót |
| `ADAPTIVE_ARTICLE_SELECTION` | `QWEN_V1` / `QWEN_DEEP_V1` | Qwen đọc mục lục (tiêu đề + ≤ 4 khái niệm Graph của mỗi Điều), chọn ≤ 4 Điều/quy chế; Graph đóng phiên bản (`article_selection.py`); `QWEN_DEEP_V1` trên vai DEEP (đo không hơn) |
| `ADAPTIVE_CONCEPT_CARDS` | `data/indexes/concept-cards-v1-20261025` | định nghĩa khái niệm + alias đã xét (DeepSeek) thay `ADAPTIVE_CONCEPT_ALIASES`; đo không hơn |
| `ADAPTIVE_GRAPH_NATIVE_PACK` | `V1` / `SUPPORT_TAIL_V1` | `SUPPORT_TAIL_V1` đặt unit duyệt cạnh sau mọi unit xếp hạng (đo kém, giữ làm hồ sơ) |
| `ADAPTIVE_HIERARCHY_ORDER` | `RELEVANCE_V1` | cấu hình T163F tốt nhất dùng thứ tự trình bày theo hạng gộp (cờ nhánh BookRAG sẵn có) |
| `ADAPTIVE_EVIDENCE_SET` | `OFF` (mặc định) / `QWEN_V1` / `QWEN_V2` | T164-R B: Qwen (vai planner) đọc các unit đã có trong gói Hierarchical, chọn tập căn cứ đưa lên đầu (hoán vị, 36 KB không đổi; `bookrag/evidence_set_selection.py`); `QWEN_V2` bỏ qua câu quét cấu trúc. Đo 28/10: top-5 0,70/0,51 → 0,86/0,73 |
| `ADAPTIVE_QUESTION_PARTS` | `OFF` (mặc định) / `COORDINATED_V1` | T164-R P1 (cả hai nhánh, experimental): tách các vế hỏi nối bằng "và" trong một câu thành questionParts riêng cho bước trả lời; truy hồi giữ facets cũ (`workflow/answer_coverage.py`). Đo 30/10 (45 câu đổi prompt): strict 0,778 → 0,733 (2 thắng/4 thua) → giữ OFF |
| `ADAPTIVE_SCAN_COVERAGE` | `OFF` (mặc định) / `TREE_V1` | T164-R P2 (chỉ Hierarchical, experimental): câu quét cấu trúc theo Chương phải nêu tên mọi Điều của Chương có trong gói (theo đường Tree); thiếu → repair. Không đổi `deterministic_pass` nên repair hụt vẫn giữ bản nháp có trích dẫn. Đo 30/10: bắt 2 câu, sửa được 1 (bench-324) → giữ OFF (n quá nhỏ) |
| `ADAPTIVE_ANSWER_CONTEXT_BYTES` | không đặt (mặc định = gói truy hồi) / 4000–36000 | T164-R NN1 (cả hai nhánh): cắt context của bước trả lời sau truy hồi (Hierarchical giữ thứ tự gói; Hybrid giữ cân bằng văn bản); truy hồi không đổi. Đo 30/10: 36 KB 0,853 · 24 KB 0,873 · 18 KB 0,853 (245 câu); **user chốt 24 KB + `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=LEGACY`, `ADAPTIVE_RELATION_MAP=OFF` (bỏ khối Graph v3) ngày 31/10** |
| `ADAPTIVE_ANSWER_PROMPT` | `DEFAULT` (mặc định) / `COMPACT_4B_V1` | T164-R (cả hai nhánh, experimental): prompt sinh câu trả lời rút gọn cho Qwen 4B (`workflow/answer_prompt_4b.py`, ~3.300 so với ~7.800 ký tự), cùng hợp đồng. Đo 01/11 trên r3 + 24 KB: 0,882 → 0,886 (14/13, nhiễu) → giữ OFF |
| `ADAPTIVE_SELF_CONSISTENCY` | `OFF` (mặc định) / `USC_K3_V1` | T164-R (chỉ chế độ DEEP; phạm vi nhánh theo `ADAPTIVE_SELF_CONSISTENCY_ROUTES`, profile nghiên cứu: chỉ Hierarchical): 3 bản nháp với 3 thứ tự context (giữ 5 đơn vị đầu, xáo phần sau theo seed của câu hỏi), loại bản trượt kiểm tra nguồn tất định, Qwen (vai planner) chọn bản có kết luận được nhiều bản khác ủng hộ nhất (USC); bản được chọn đi tiếp Verifier/repair (`workflow/answer_consistency.py`). Pilot 02/11 (r3, 24 KB, 137 câu gold Hier): 0,839 → 0,869 (8/4), R3 0,724 → 0,897 |

Cấu hình tốt nhất trên dev (v11, recall 0,947 / đủ 0,882, chưa qua cổng 0,95 / 0,90): `GRAPH_NATIVE_V1` + alias v1
`CANDIDATES` + `QWEN_V1` chọn khái niệm + GT-Link repair + `RELEVANCE_V1` + `ADAPTIVE_ARTICLE_SELECTION=QWEN_V1`.
Đo: `uv run python -m edu_law_eval.t163_native_offline --output tmp/t163/f/<file>.json ... --env KEY=VALUE`
(xem `packages/eval_harness/README.md`). Dựng thẻ khái niệm: `edu-law-rag rule-graph-v3-cards --confirm-live-api`,
`rule-graph-v3-cards-publish --release <tên>`, `rule-graph-v3-cards-audit --release <tên>`.

## T163C nhánh Hierarchical duyệt Graph v3 (24/10/2026, ADR-0114; mọi profile OFF, mặc định app không đổi)

| Biến | Giá trị | Tác dụng |
|---|---|---|
| `ADAPTIVE_BOOKRAG_PROFILE` | `GRAPH_V3_WALK` | neo = BookIndex v3 `NO_GRAPH` + `TEXT_FIRST_POOL` (dense + BM25 + RRF, GT-Link, section của Tree); planner v3 (Qwen DEEP) cho intent/section; rồi `retrieval/bookrag/graph_walk.py` duyệt cạnh Graph v3 theo intent (LOOKUP 1 bước dẫn chiếu/ngoại lệ; FOLLOW_REFERENCE 2 bước; APPLY/MULTI_HOP ≤ 2 bước hệ quả/tiên quyết/tham số; COMPARE hoặc ≥ 2 quy chế được nêu → `CORRESPONDS_TO`; STRUCTURE/ENUMERATE → mở Chương + đa dạng Điều). Unit thêm vào ghi `GRAPH_V3:<quan hệ>:<bước>` trong `bookIndexRelations` |
| `ADAPTIVE_GRAPH_V3_RELEASE` | `data/indexes/legal-rule-graph-v3-20261024` | bắt buộc cho `GRAPH_V3_WALK` và hai profile trả lời dưới; kiểm hash manifest và Tree |
| `ADAPTIVE_BOOKRAG_ANSWER_PROFILE` | `GRAPH_V3_MAP_V1` / `GRAPH_V3_MAP_PLAN_V1` | khối `evidenceMap` từ Graph v3 (quan hệ giữa các evidence, theo nhãn E*) cho prompt sinh chung; bản `_PLAN_` thêm Plan-and-Solve |
| `ADAPTIVE_ROUTER_PROFILE` | `V7` (đã thay bằng `V10_1` ở profile phục vụ) | Qwen phân loại kiểu suy luận benchmark v2; route/reason suy ra tất định (`TAXONOMY_ROUTES`), `RouteDecision.reasoningType` |

`GRAPH_V3_WALK` cần thêm `ADAPTIVE_RULE_GRAPH_BUNDLE=data/indexes/legal-rule-graph-v1-20261018` (node/GT-Link LRG v1).
Đo offline 0 LLM: `uv run --locked --offline python -m edu_law_eval.t163_walk_offline --output tmp/t163/walk/<file>.json`
(chỉ dev, intent oracle — chẩn đoán, không phải điểm hệ thống). Verify: `uv run --locked --offline pytest
packages/rag_engine/tests/retrieval/test_graph_walk.py packages/rag_engine/tests/retrieval/test_graph_v3_map.py
packages/rag_engine/tests/workflow/test_graph_walk_runtime.py packages/rag_engine/tests/workflow/test_router_taxonomy.py`.

## T163B Legal Rule Graph v3 (24/10/2026, ADR-0114; release đã publish)

Release `data/indexes/legal-rule-graph-v3-20261024/` (`edges.jsonl` + `manifest.json`; nạp bằng
`graph_v3_release.load_release`): 1.753 cạnh giữa các node Tree — `REFERS_TO` 92 (code), `CORRESPONDS_TO` 1.044 (L4 T161),
`REQUIRES` 306, `PARAMETER_OF` 114, `LEADS_TO` 115, `EXCEPTION_TO` 82 (DeepSeek, đã qua bước kiểm cạnh). Audit vòng 3:
dẫn chiếu 92/92, model 56/60 = 0,933; 4 cạnh audit sai không vào release. Cổng G-graph trên dev v2: R2 1,0, R1 0,972,
R3/R4 0,80. Dựng lại theo thứ tự (build dir `data/reports/t163-legal-rule-graph-v3/`, trần chung 1.500 call):

```
uv run --locked --offline edu-law-rag rule-graph-v3-plan
uv run --locked --offline edu-law-rag rule-graph-v3-links --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-v3-verify --confirm-live-api --run verify-b3 --rubric taxonomy --shard I/4   # I = 0..3, song song
uv run --locked --offline edu-law-rag rule-graph-v3-compile --round 3 --run verify-b3
uv run --locked --offline python -m edu_law_eval.t163_graph_gate --edges data/reports/t163-legal-rule-graph-v3/round-3/staging-edges.jsonl --audit-precision <precision.json> --output tmp/t163/gate/<file>.json
uv run --locked --offline edu-law-rag rule-graph-v3-publish --round 3 --release <tên> --gate-receipt <receipt đạt>
```

Compile không ghi đè audit của vòng trước; mẫu audit vòng sau dùng seed mới và loại cạnh đã audit. Verify:
`uv run --locked --offline pytest packages/rag_engine/tests/retrieval/test_rule_graph_v3.py`.

## T161 Legal Rule Graph v2 (22/10/2026, ADR-0112, DỪNG 23/10 theo ADR-0113; OFF, không nối runtime)

Mở rộng LRG v1 thêm ba lớp: L2 quan hệ khái niệm, L3 chuỗi quy tắc, L4 phiên bản hai trục. Dựng bằng DeepSeek
(`deepseek-flash`); mỗi lớp có ledger riêng dưới `data/reports/t161-legal-rule-graph-v2/`, trần call nằm trong envelope
ADR-0112 (L2 ≤ 300, L4 ≤ 900, L3 ≤ 1.200; `--cap` không vượt trần). Thứ tự L2 → L4 → L3 (L3 cần L2 xong):

```
uv run --locked --offline edu-law-rag rule-graph-v2-plan
uv run --locked --offline edu-law-rag rule-graph-v2-ontology --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-v2-versions --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-v2-chains --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-v2-compile
uv run --locked --offline edu-law-rag rule-graph-v2-publish --audit-review <audit.json> --release <id>
```

Record không qua validator bị loại và đếm, không sửa tay. Publish từ chối nếu độ chính xác audit < 0,90 ở lớp nào.
Verify: `uv run --locked --offline pytest packages/rag_engine/tests -k "rule_graph"`.

## T159 bộ xác định phiên bản (20/10/2026, ADR-0111)

`workflow/version_plan.py`: `resolve_version_plan(question, context, subqueries)` trả `VersionPlan` gồm `mode`
(APPLY / COMPARE / UNRESOLVED), `documents` (`V_q`, lấy nguyên từ `question_scope.analyze_question`) và `V_s` của từng
câu con (`documents_for`). Câu con chỉ thu hẹp được phạm vi của câu hỏi, không mở rộng.

Profile (đều OFF mặc định; đã đo ở E3/E4, xem ADR-0111):

| Biến | Giá trị | Tác dụng |
|---|---|---|
| `ADAPTIVE_BOOKRAG_VERSION_SCOPE` | `QUESTION` (mặc định) / `SUBQUERY_V1` | mặt nạ phiên bản theo câu con ở nhánh BookRAG |
| `ADAPTIVE_BOOKRAG_EDIFF` | `OFF` / `EDIFF_PAIRS_V1` | node tương ứng + khối `versionDiff` cho câu COMPARE (cần `ADAPTIVE_RULE_GRAPH_BUNDLE`) |
| `ADAPTIVE_PLAN_PROFILE` | `PLANNER_V1` (mặc định) / `DERIVED_V1` / `UNIFIED_V1` | ai quyết định category của planner BookRAG |

`version_ablation` (`NO_DOC_FILTER` / `NO_APPLICABILITY`) chỉ là tham số của `build_workflow_runtime` cho harness,
không có biến môi trường.

## T157 BookIndex v3 — BookRAG theo paper (20/10/2026, ADR-0109, OFF mặc định)

- `ADAPTIVE_BOOKRAG_PROFILE=BOOKINDEX_V3` + `ADAPTIVE_RULE_GRAPH_BUNDLE=data/indexes/legal-rule-graph-v1-20261018`:
  nhánh BookRAG dùng BookIndex v3 (Tree + LRG + GT-Link), planner v3 trên vai trò DEEP (có thinking), Selector mềm,
  PPR trên LRG + Skyline, rồi dẫn chiếu/mapping phiên bản/mở rộng Chương theo intent. Không kết hợp được với
  `STRUCTURED_V1` hay chế độ rerank/support của BookRAG. LRG phải dựng trên đúng Tree đang phục vụ (`treeSha256`).
- `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=MAP_REDUCE_V1`: Map (≤ 4 nhóm theo vế/quy chế/Điều) rồi Reduce với
  Plan-and-Solve + khối LRG + `mapFindings`; chỉ nhánh BookRAG.
- `ADAPTIVE_ROUTER_PROFILE=V6`: Hybrid cho tra cứu đơn giản/độc lập 1–3 quy chế; BookRAG cho suy luận, xuyên văn bản,
  dẫn chiếu, cấu trúc/tổng hợp.
- Verify: `uv run --locked --offline pytest packages/rag_engine/tests -k "bookindex or map_reduce" -q
  --basetemp=tmp/t157/pytest`.

## T153 retrieval có cấu trúc cho nhánh BookRAG (19/10/2026, ADR-0107, OFF mặc định)

- `retrieval/bookrag/structure.py`: CHAPTER_EXPAND, REFERENCE_FOLLOW, VERSION_ALIGN, ARTICLE_DIVERSITY (tất định,
  không LLM). Bật bằng `ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE=STRUCTURED_V1` cùng
  `ADAPTIVE_RULE_GRAPH_BUNDLE=data/indexes/<release>`; engine áp toán tử ngay sau retrieval BookRAG, trước bộ lọc
  văn bản, gộp Điều và giới hạn byte.
- `ADAPTIVE_ROUTER_PROFILE=V5`: prompt V4 + quy tắc tất định gửi câu "gồm những điều nào"/"những trường hợp nào"
  sang BookRAG khi LLM chọn Hybrid.
- Verify: `uv run --locked --offline pytest packages/rag_engine/tests -k "structure or structured_wiring"`.

## T150 Legal Rule Graph v1 (18/10/2026, ADR-0104, OFF until its gate)

Các bước build offline dùng DeepSeek V4.1 Flash. Mỗi lần gọi đều ghi vào
`data/reports/t150-legal-rule-graph/ledger.jsonl`. Khi gặp điểm dừng, phải ghi `rule-graph-resume --note …`
(nêu nguyên nhân và cách sửa) trước khi chạy tiếp:

```
uv run --locked --offline edu-law-rag rule-graph-terms --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-cluster
uv run --locked --offline edu-law-rag rule-graph-concepts --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-vocabulary
uv run --locked --offline edu-law-rag rule-graph-lock-vocabulary --review <review.json>
uv run --locked --offline edu-law-rag rule-graph-rules --confirm-live-api [--retry-failed]
uv run --locked --offline edu-law-rag rule-graph-references --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-align --confirm-live-api
uv run --locked --offline edu-law-rag rule-graph-compile
uv run --locked --offline edu-law-rag rule-graph-publish --audit-review <audit.json> --release <id>
```

Runtime: đặt `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=RULE_GRAPH_V1` và `ADAPTIVE_RULE_GRAPH_BUNDLE=data/indexes/<release>`.
Khi đó chỉ câu đi nhánh BookRAG nhận thêm khối `ruleGraph`. Không đặt hai biến này thì hành vi giữ nguyên.
Verify: `uv run --locked --offline pytest packages/rag_engine/tests -k "rule_graph or rule_context"`.

## T140 profiles (16/10/2026, ADR-0098, default OFF until dev gate)

| Biến môi trường / tham số runtime | Giá trị mới | Cũ (mặc định) |
| --- | --- | --- |
| `ADAPTIVE_CLARIFICATION_PROFILE` | `APPLICABILITY_V1`: không hỏi lại khi đã biết quy chế áp dụng; chặn phải có quote; lỗi output → trả lời | `LEGACY` (ADR-0054) |
| `ADAPTIVE_HYBRID_PROFILE` | `FAMILY_V1`: legal family + RRF theo `configs/retrieval/family-hybrid-v1.yaml` | `ARTICLE_LEGACY` |
| `ADAPTIVE_ROUTER_PROFILE` | `V2`: Hybrid-first, fallback Hybrid | `LEGACY` |
| `ADAPTIVE_HIERARCHY_ORDER` | `RELEVANCE_V1` (đo dev kém hơn, không promote) | `LEGACY` |
| `ADAPTIVE_ANSWER_PROFILE` | `COMPACT_V2`: nguồn con không lặp, không holistic veto, giữ bản nháp hợp lệ | `LEGACY` |

| `ADAPTIVE_EVIDENCE_UNIT_PROFILE` (T141, ADR-0099) | `ARTICLE_MERGE_V1`: trong 5 đơn vị đầu, Điều ≤ 1.800 byte được đưa nguyên văn (`workflow/article_merge.py`, `configs/retrieval/article-merge-v1.yaml`); áp dụng cả Hybrid và Hierarchy | `LEGACY` |

`retrieval/family_hybrid.py` còn có `MultiQueryHybridRetriever` (ADR-0099 P2): đã bị
bác ở gate dev, không nối vào runtime. `EmbeddingStore.encode_queries` làm mới mục trúng
cache trước khi cắt LRU (bug T141).

Kiểm tra: `uv run pytest packages/rag_engine/tests -q`.

## T135 typed clarification (15/10/2026, experimental OFF)

The trusted Python options `source_reference_clarification=True` and
`typed_clarification=True` select one typed post-retrieval decision wire.
Default remains LEGACY; no env, HTTP or question field enables it.
`workflow/typed_clarification.py` owns mode/sourceRef/callerRef compilation and
reuses T121B's catalog/materializer plus the existing domain/source callback.
It derives redundant flags, never a legal verdict; generator/verifier/repair
stay unchanged. Native common baselines inherit the same option.
[Contract](../../docs/specs/t135-typed-clarification-wire-v1.md)/
[ADR0095](../../docs/decisions/0095-typed-clarification-offline-prototype.md).
Technical checks do not establish quality or permit promotion/T137.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_typed_clarification.py packages/rag_engine/tests/workflow/test_typed_clarification_wiring.py packages/rag_engine/tests/workflow/test_source_reference_wiring.py -q -p no:cacheprovider --basetemp=tmp/t135-focused-new
```

T130C/T134 ANSWER_LED is CLOSED/QUALITY_FAIL/OFF; the older T130C status below
is historical, not the next task. T135–T137 are coordinated in tasks/plan.md.

## T133: mapping alignment review (15/10/2026)

The active T128 mapping remains byte-identical: all3979raw pairs/three views
were checked against current Graph/Tree and replayed T128 source decisions.
Primary directly reread247priority entities/559bindings; no confirmed mapping
correction identified within the recorded scope.3970serving pairs exclude6retired pairs and3document-root
pairs. No embedding inputs changed, no new release or runtime policy.
[Report and limitations](../../docs/operations/t133-mapping-review-20261015.md).
Completed verification:3028root tests passed/1existing warning,RuffPASS,
mypy264source filesPASS,bookrag-verifyPASS; active consumers and historical
raw seals unchanged. This is not an exhaustive all-mentions annotation or gain claim.

`bookrag.mapping_audit.inspect_mapping_alignment` owns offline pair accounting
and inherited review/source hashes, not semantic approval by matching.
`write_mapping_audit` writes a new inventory/priority packets only under
data/reports; it neither mutates nor activates the serving bundle.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/retrieval/test_mapping_audit.py packages/rag_engine/tests/retrieval/test_bookrag_data_audit.py -q -p no:cacheprovider --basetemp=tmp/t133-tests-fresh
```

## T130C answer-led common workflow (experimental, default OFF)

Controls remain unqualified: A24negative rejections passed, but B ended
INCOMPLETE because primary-audit input failed after two workflow outputs.
Keep candidate OFF; this is not a legal-quality release or superiority result.
[Disposition](../../docs/operations/t130c-answer-led-20261015.md).

Trusted Python callers may choose
`build_workflow_runtime(..., answer_workflow_profile="ANSWER_LED_V1")`.
The default is `LEGACY`; no env, HTTP or question field can enable it.
`answer_led.py` owns four typed outcomes/source compilation, `answer_led_review.py`
owns one combined review, and `answer_led_execution.py` owns one bounded repair.
Initial context/router/retrieval stay unchanged; ON skips post-retrieval release
and legacy semantic/holistic calls. Source/arithmetic owners are shared.
Research selection/review/rerank/support profiles cannot combine with ON.
Native common baselines inherit the same profile; private snapshots dispatch by
tag, never parse new sections as legacy GroundedDraft. Technical tests do not
establish legal accuracy or promotion. See [contract](../../docs/specs/t130b-answer-led-common-workflow-v1.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_answer_led.py packages/rag_engine/tests/workflow/test_answer_led_review.py packages/rag_engine/tests/workflow/test_answer_led_wiring.py -q -p no:cacheprovider --basetemp=tmp/t130c-rag-tests-new
```

T129 evaluation-only factory option: `build_workflow_runtime(...,
bookrag_config=BookRAGConfig(...))` selects a typed immutable release without
rewriting the active YAML. Default remains the reviewed T128 bundle below;
the option is not exposed through env/question/HTTP. Existing corpus/hash/tree/
embedding and Hybrid compatibility checks still apply to overrides.

## T128: exhaustive serving graph review (15/10/2026)

Runtime selects `bookrag-aiteamvn-2048-v1-full-reviewed-20261015` after direct
primary review of all nodes/semantic edges: 38 node repairs, 6 retirements,
179 additional edge rejections, 3 retypes. Active: 3,661 nodes/2,540 semantic
edges. Tree/mapping unchanged; exactly 28 changed label vectors re-embedded
locally with the pinned encoder. Parent and original bundles remain immutable.
[T128 report](../../docs/operations/t128-full-graph-review-20261015.md) and
[ADR0092](../../docs/decisions/0092-full-source-reviewed-bookrag-graph.md)
record source caveats, non-certification limits, verification and rollback.

Offline APIs: `bookrag.bundle_audit.inspect_release` inspects all record bindings
and source-alignment candidates; `bookrag.data_review.publish_graph_review`
stages and validates the historical T127 ledger into a new directory.
`bookrag.full_review` owns exhaustive source packets, explicit primary decisions
and hash-bound coverage/patch validation; it does not automatically infer semantic
approval. `bookrag.full_release.publish_full_graph_review` applies those decisions,
checks scope/vector integrity and publishes a new immutable release through the
same atomic staging owner. Publication does not itself activate the config.

```powershell
uv run --locked --offline edu-law-rag bookrag-verify
uv run --locked --offline pytest packages/rag_engine/tests/retrieval/test_bookrag_data_audit.py packages/rag_engine/tests/retrieval/test_bookrag_data_review.py packages/rag_engine/tests/retrieval/test_full_graph_review.py packages/rag_engine/tests/retrieval/test_full_graph_release.py -q -p no:cacheprovider --basetemp=tmp/t128-focused-new
```

## T121B source-reference clarification (15/10/2026, experimental OFF)

**CLOSED_FAILED_EXPERIMENT:** controls48/48,197Qwen/0judge; source-correct11/24
per profile, zero paired gain despite errors8→4. KeepOFF; no conditional matrix
or automatic promotion. [Disposition](../../docs/operations/t121b-source-reference-20261015.md).

`build_workflow_runtime(..., source_reference_clarification=True)` changes only
post-retrieval clarification's source wire. `source_references.py` owns immutable
request catalogs; `source_reference_models.py` separates model-authored aliases
from server-materialized quotes (UTF-8 byte bound). The adapter materializes inside
the existing two-attempt boundary and runs the same source/domain callback.
`diagnostics.py` owns a private profile-tagged review reader; call
`validate_lineage(question=..., sources=...)` after loading to rebuild private
witnesses. The public HTTP/SSE contract is unchanged.

Initial clarification, router, retrieval, generation and verification keep their
semantics. Flag defaults OFF, requires source-bound release, rejects other research
profiles; no environment/web switch or automatic promotion. Provenance-valid aliases
do not certify legal reasoning. [Approved contract](../../docs/specs/t121b-source-reference-profile-v1.md).

## T113E — experimental question-bound answerability (default OFF)

**Quality FAIL; not promoted.** The bounded experiment stopped on a released
false condition after27observed slots. This profile must remain OFF; technical
tests and valid citations did not establish legal correctness. See
[disposition](../../docs/operations/t113e-question-bound-20261014.md).

Python-only `question_bound_answerability=True` shares Vietnamese scope/fact/source
policy across clarification, generation/repair and semantic/holistic verification.
It does not add calls, schemas or weaken release/citation/arithmetic gates.
`workflow/question_bound.py` owns policy/frame serialization; `source_catalog.py`
owns visible own-node quotes using the existing witnesses. `SourceResolver.resolve_own`
preserves intrinsic metadata before article aggregation; legacy `resolve` is unchanged.
Custom source lookups without `resolve_own` must already return intrinsic metadata.
Research profiles cannot combine; API/default stays OFF. See
[contract](../../docs/specs/t113e-question-bound-answerability-v1.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_question_bound_catalog.py packages/rag_engine/tests/workflow/test_question_bound_prompts.py packages/rag_engine/tests/workflow/test_question_bound_own_resolver.py packages/eval_harness/tests/test_question_bound_wiring.py -q -p no:cacheprovider
```

## T113D: shared source/reference boundary

`workflow/source_witness.py` owns bounded ASCII evidence labels, canonical
node/document/page binding and visible source frames. Clarification, generation,
verification and arithmetic share these checks; the same code serves both
retrieval branches and common baselines. Primary frames remain selected text,
including validated clipped/family/heading spans, never unselected canonical body.
Secondary citations require the entire excerpt or every canonical fragment visible
in that same evidence. Literal quotes additionally require an own-node contiguous
span, allowing whitespace only. Provenance is not legal entailment.

Malformed evidence labels use bounded schema correction (at most two attempts).
Generation source ownership/page/visibility failures retain fail-fast behavior;
verifier returns deterministic FAIL before semantic calls. Safe reason/path/hash
diagnostics survive adapters; REST/SSE retain controlled provider-output errors.
[Contract](../../docs/specs/t113d1-shared-source-boundary-v1.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_shared_source_boundary.py packages/rag_engine/tests/workflow/test_bounded_source_ids.py packages/query_api/tests/test_bounded_reference_errors.py -q -p no:cacheprovider
```

## T113C: source-bound clarification validation

`workflow/source_witness.py` accepts only literal whitespace variants and retains
the original presented/canonical spans with offsets. Both requirements and release
anchors validate their own evidence/node/document/page; visible sibling text cannot
authorize a different node. Caller facts remain exact question substrings. These
checks prove provenance, not legal entailment or necessity of a missing slot.

Within workflow telemetry, `structured_output_rejected` logs safe categories
`JSON_SYNTAX`, `SCHEMA`, `SOURCE_BINDING`, `DOMAIN`, static reasons/paths and hashes.
Existing public response/error unions remain unchanged; per-attempt source/domain
failures use `INVALID_SCHEMA`, not a syntax diagnosis. Correction stays at two
attempts and never rewrites semantic false verdicts or the question/evidence input.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_clarification_source_witness.py packages/rag_engine/tests/workflow/test_output_rejection_categories.py packages/rag_engine/tests/workflow/test_shared_answer_contract_v3.py packages/rag_engine/tests/workflow/test_evidence_clarification.py packages/rag_engine/tests/workflow/test_structured_correction_constraints.py packages/rag_engine/tests/workflow/test_failure_diagnostics.py -q -p no:cacheprovider --basetemp=tmp/t113c/pytest-focused-new
uv run --locked --offline ruff check packages
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

[Contract](../../docs/specs/t113c-source-witness-v1.md),
[offline verification](../../docs/operations/t113c-source-witness-20261014.md).

## T118A — sources-first presentation, opt-in

`sources_first_presentation=True` đổi duy nhất thứ tự top-level key trong user
payload: citedSources/evidence trước question/context/draft. Nội dung, thứ tự
evidence/claims, schema và system prompt không đổi. Dùng chung grounding,
generation/repair và local/holistic verifier; runtime/common methods kế thừa
policy khi chủ động opt-in. Mặc định **False**, không env switch và không kết hợp
R1/research reviewers. Unit invariants không chứng minh model suy luận đúng.
[Spec/experiment](../../docs/specs/t118-sources-first-presentation-v1.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_source_presentation.py packages/rag_engine/tests/workflow/test_shared_answer_contract_v3.py -q -p no:cacheprovider
```

## Shared answer contract v3 — T117B2c

Runtime chuẩn bật `server_owned_coverage=True` và
`source_bound_clarification_release=True`, độc lập R1. Server tính claim indices
từ citation ownership; quyết định bỏ pending chưa giải quyết cần source-bound
release. Conditional answer được giữ qua generation, repair và verifier.
Common baseline workflows kế thừa cùng policy; không sửa retrieval/router.
Standalone constructors giữ legacy defaults; replay runtime cũ phải truyền rõ
hai options false, không được coi là cùng profile với kết quả mới.
[Contract và giới hạn](../../docs/specs/shared-answer-contract-v3.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_answerability_propagation.py packages/rag_engine/tests/workflow/test_shared_answer_contract_v3.py -q -p no:cacheprovider
```

## Shared arithmetic layout — T113B

CitationVerifier kiểm một equation hữu hạn có label, cho phép prose/citation
phía trước/sau mà vẫn giữ source operands/exact arithmetic/rounding/units và
conclusion agreement. Chained/additional equations không bị bỏ qua; conclusions
trong cùng claim cũng được kiểm. Cùng policy cho Hybrid/Hierarchy/native common
workflows, độc lập development reviewer flags. Không thêm LLM call.
[Verification/giới hạn](../../docs/operations/calculation-layout-t113b-20261013.md).

## R1 frozen requirements — opt-in, chưa promote web

Theo [ADR0080](../../docs/decisions/0080-frozen-requirements-and-answer-owned-judge-witnesses.md),
`build_workflow_runtime(..., development_requirements_review=True)` hoặc
`AdaptiveWorkflow(..., frozen_requirement_review=True)` khóa nghĩa vụ từ question,
raw caller context và selected source trước draft. Generator và verifier dùng
cùng ledger; target/dependencies/anchors không được bỏ/default. RULE anchors là
đoạn nguyên văn có offsets; dẫn cùng E-label nhưng sai đoạn không đủ ownership.
Ownership/immutability không chứng minh legal entailment hoặc planner đầy đủ.
Profile mới thay vòng semantic review/repair cũ, không kết hợp profile premise;
valid semantic FAIL giữ FAIL, không tự sinh lại. Private snapshots lưu ledger/
raw caller trước các bước có thể lỗi; public API không lộ facts/ledger.
Không env switch/default-on; phải đạt controls rồi workflow/web/SSE mới promote.
LiveR1 original8 đã FAIL; hypothesis kết thúc/defaultOFF, không chạy fresh hoặc
web/SSE. [Receipt13/10](../../docs/operations/t109-t116-next-mechanism-20261013.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_frozen_requirements.py packages/rag_engine/tests/workflow/test_requirements_workflow.py packages/rag_engine/tests/workflow/test_requirements_verifier.py -q -p no:cacheprovider
```

## T109 integrated correction và entailment controls

Theo [ADR-0075](../../docs/decisions/0075-t109-integrated-entailment-and-output-correction.md),
`complete_structured` giữ input/effective schema và hai attempts, thêm safe
field/type/bounds/length diagnostics khi validation lỗi; không chép raw values.
Premise prompt kiểm chính target claim, không lấy source recitation làm proof.
Full server/semantic gates và defaultOFF giữ nguyên; live controls vẫn chưa đạt,
không coi thay đổi này là profile web đã promote.
[Kết quả xuyên suốt và giới hạn](../../docs/operations/t109-integrated-completion-20261012.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_structured_correction_constraints.py packages/rag_engine/tests/workflow/test_premise_target_contract.py -q -p no:cacheprovider
```

## Premise-bound local review — T109G3B development only

`CitationVerifier(..., premise_bound_rule_review=True)` cần isolated/server-owned
review, không cùng `source_first_rule_review`. Catalog RULE/FACT giữ nguyên dòng
nguồn/offsets và facts caller, không dùng draft làm fact. Compact output vẫn
kiểm application/completeness/applicability/granularity; missing premise là
FAIL hợp lệ. Ownership không chứng minh model hiểu đúng luật.
Runtime Python opt-in `development_premise_review=True` cần
`development_source_review=True`; common workflows kế thừa policy cả FAST/DEEP.
DefaultOFF/no env switch; live controls phải đạt trước full workflow/promotion.
[Contract](../../docs/specs/t109g3b-premise-bound-review-v1.md).

Theo [ADR-0074](../../docs/decisions/0074-premise-generation-grammar-and-server-acceptance.md),
development request dùng `premise_transport_schema`: typed bounds/kind/index/
status grammar không chứa constructs provider từ chối. `premise_review_schema`
và server validator vẫn kiểm full acceptance, kể cả unique/RULE/check-code.
Grammar-valid không đồng nghĩa accepted hoặc đúng pháp lý; hai schemas được
phân biệt trong prompt. Defaults và hai-attempt maximum không đổi.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_premise_bound_review.py packages/rag_engine/tests/workflow/test_runtime.py -q -p no:cacheprovider
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_premise_transport_schema.py -q -p no:cacheprovider
```

## Source-first local review — T109G development only

`CitationVerifier(..., source_first_rule_review=True)` yêu cầu isolated
server-owned rule review. Schema/input đọc nguồn trước claim; flag false phải
có reason, flag true reason null. Wire schema và validator đồng nhất; effective
schema visible trong system instructions. Giữ riêng nguồn/claim, bounded
corrections/feedback và holistic gate; reason/paraphrase không là legal proof.
Runtime opt-in `development_source_first_review=True` cần
`development_source_review=True`; `AdaptiveWorkflow.source_first_rule_review`
read-only, common native baselines kế thừa. Không env switch/default web change.
Offline đã kiểm, live positive/negative gate **chưa đạt**; không promote.
[Contract](../../docs/decisions/0072-source-first-reasoned-local-verification.md),
[receipt/limits](../../docs/operations/t109-source-first-verification-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_source_first_rule_review.py packages/rag_engine/tests/workflow/test_runtime.py -q -p no:cacheprovider
```

## Full-context audit sau local FAIL — T109F development only

`CitationVerifier(..., isolated_rule_review=True)` giữ holistic audit sau valid
local review dù verdict FAIL, để tìm căn cứ/ngoại lệ chưa được dùng. Giữ local
FAIL; holistic PASS không cứu citation sai. Bounded private source warnings đi
vào repair như phản biện không tin cậy, không public response. Legacy batch
fail-fast/default web và provider/deterministic error boundaries không đổi.
Fixed-context diagnostic khôi phục warning nhưng local semantic controls vẫn
FAIL; chưa promote. [Contract](../../docs/decisions/0071-audit-full-context-after-local-verification-failure.md),
[receipt](../../docs/operations/t109-holistic-repair-audit-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_failed_local_holistic_audit.py packages/rag_engine/tests/workflow/test_isolated_rule_verification.py -q -p no:cacheprovider
```

## Whole-source backfill — T109E development only

`SourceSelector(..., backfill_nominations=True)` chỉ hợp lệ với server-owned
bounded scan và `preserve_fitting_nominations=True`. Sau quota consolidation,
giữ selected sources rồi dùng global bytes còn dư cho missing whole nominees,
nhỏ trước/tie theo nomination order; append theo nomination order. Giữ identity/
provenance/UTF-8 budget, không cắt text hoặc thêm provider call. Đây không là
semantic rerank; nguồn quan trọng chưa nominated hoặc quá lớn vẫn có thể mất.

Development source-review profile bật flag; default constructor False, web và
comparison legacy không đổi. Replay/live đã giữ thêm nguồn nhưng scan/answer/
verifier controls còn lỗi nên chưa promote. [Contract](../../docs/decisions/0070-backfill-source-nominations-with-unused-budget.md),
[receipt và giới hạn](../../docs/operations/t109-source-backfill-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_source_selection_backfill.py packages/rag_engine/tests/workflow/test_source_selection_wiring.py -q -p no:cacheprovider
```

## Bounded DEEP thinking — T109D development only

`build_query_providers(environment, development_deep_thinking=True)` opt-in
EmpirioLabs DEEP với request budget1024; roles khác giữ OFF, temperature0.
Không có env switch; default runtime/web/comparison không đổi. Parser chỉ nhận
final JSON, không dùng reasoning để cứu invalid/truncated output. Live paired
diagnostic có lợi ở một số inputs nhưng còn thiếu-premise/claim-review defects
và một output failure, nên **chưa promote/readiness PASS**.
[Contract](../../docs/decisions/0069-bounded-deep-thinking-diagnostic.md),
[receipt và giới hạn](../../docs/operations/t109-bounded-thinking-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/providers/test_empiriolabs_thinking.py -q -p no:cacheprovider
```

## Source review — T109 development only

`build_workflow_runtime(..., development_source_review=True)` hoặc audited
`build_smoke_runtime(..., development_source_review=True)` opt-in ADR-0066–0068:
source-owned node selection, bounded scan, isolated indexed rule review và
private repair feedback. Runtime constructor mặc định False; web không tự bật.
Pending clarification review trước answer focus/packing; dừng sớm nếu thiếu fact.
Live controls **chưa đạt readiness**, không dùng unit PASS để promote.
[Contract](../../docs/decisions/0068-bounded-source-scanning-and-isolated-rule-review.md),
[verification và failures](../../docs/operations/t109-source-review-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_source_focus_clarification_boundary.py packages/rag_engine/tests/workflow/test_source_selection_scanning.py packages/rag_engine/tests/workflow/test_isolated_rule_verification.py -q -p no:cacheprovider
```

## Server-owned coverage — T109C3 development opt-in

`GroundedGenerator(..., server_owned_document_coverage=True)` nhận coverage
declarations chỉ status/missingInformation; server derive indices từ citation
canonical đã validated, reject thiếu/thừa docs, contradictory status hoặc citation
sai. Không thêm citation, không persist bookkeeping vào public draft/response.
Default False giữ web/comparison cũ, không có auto-fallback hoặc biến env mới.
Hai fixed-input generation calls đã qua schema nhưng bản nháp còn lỗi ngữ nghĩa;
chưa promote, source selection/verifier và full readiness vẫn mở.
[Contract](../../docs/decisions/0065-server-owned-document-coverage-development.md),
[tests/live diagnosis](../../docs/operations/t109c3-coverage-and-selection-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_server_owned_document_coverage.py -q -p no:cacheprovider
```

## Shared workflow defect fixes — T109C

Diagnostics phân biệt JSON syntax/schema/section alignment; correction chỉ rõ
ordered question IDs, giữ parser strict và two-attempt cap. Private
`WorkflowRun.clarification_reviews` giữ pending/validated resolved/evidence,
kể cả failure, không có trong HTTP/SSE. Hai clarification prompts dùng chung
policy: liệt kê điều kiện không tự thay kết luận cá nhân thiếu dữ kiện quyết định.

Verifier chạy holistic coverage audit cả khi một claim/một document còn selected
evidence chưa dẫn. Uncited không mặc định relevant; audit FAIL mới đưa vào bounded
repair hiện có. Có thể thêm call/token/latency; không chứng minh model hết bỏ sót
ngoại lệ. Pipeline chung áp dụng cả baseline. Không đổi retrieval/gold/scorer/
provider. Grounded clarification có tối đa2 schema/grounding attempts, giữ exact
quote/known-slot checks. Coverage cần cả model verdict và citation/source linkage;
exact source overlap hợp lệ nhưng cùng parent không đủ. Document claim links sai
được ghi là INVALID_SCHEMA, không JSON syntax. Live readiness còn mở:
[live confirmation/giới hạn](../../docs/operations/workflow-live-confirmation-20261011.md).
[Contract, giới hạn và verification](../../docs/operations/workflow-defect-fixes-20261011.md).

## Bounded development runtime — T109B

`workflow/development_smoke.py` cấp journal/cap40 dùng chung mọi EmpirioLabs
role; `development_smoke_runtime.py` bọc runtime thật, lưu private replay runs
dưới tmp, không đưa draft/context vào public API. Existing directory bị từ chối;
chỉ dùng single process/no reload. Không đổi production entrypoint/policy.
Launcher và kết quả có lỗi: [T109B runbook](../../docs/operations/provider-workflow-web-smoke-20261011.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_development_smoke.py -q -p no:cacheprovider
```

## Role-schema smoke — T109A

`workflow/provider_smoke.py` gọi agent/prompt/parser thật của clarification,
router, planner, generation, verification và repair với căn cứ được cấp rõ.
CLI chỉ nối source/factory và lưu receipt mới; không đo retrieval/legal accuracy.
Cap10 inference kể cả correction nội bộ; dừng tại role lỗi, không retry toàn lượt.
Không đọc key vào trace hoặc bật Modal/judge. Basic smoke cũ giữ tương thích.

```powershell
uv run --locked --offline edu-law-rag workflow-role-smoke --help
uv run --locked --offline edu-law-rag workflow-role-smoke --output tmp/t109/role-smoke-v1.json --confirm-max-10-live-calls
```

Lệnh thứ hai gọi API có phí, cần user opt-in. `--offline` chỉ áp dụng uv dependency
resolution, **không** ngăn inference. [Runbook](../../docs/operations/empiriolabs-query-time.md).

`AdaptiveWorkflow.run(..., evidence_presentation=callback)` là boundary opt-in
cho controlled evaluation: callback nhận selected evidence, trả whole units đã
trình bày; chạy sau retrieval/escalation, trước grounded clarification/generation.
Default `None` giữ production/API behavior. Common comparison dùng source-bound
heading policy/cap từ eval_harness cho cả4methods; không đổi prompt/schema/router.
[Contract/giới hạn](../../docs/decisions/0064-common-canonical-heading-presentation.md).

## Clarification guards — T114

Tra cứu rõ ràng giữ fast path; tín hiệu yêu cầu kết luận cá nhân đưa qua LLM
phân tích, không tự bắt buộc hỏi lại. Pending không chặn retrieval: grounded
review phải dẫn quote và giải thích slot ảnh hưởng ý đang hỏi; không có evidence
thì abstain. Requested document scope giữ độc lập với cohort/applicability.
Giá trị context mới không xuất hiện trong câu hỏi không được coi là fact user;
literal appearance không thay kiểm nghĩa/phủ định. Giữ schema sáu slot hiện có.
[Contract, giới hạn và verification](../../docs/operations/clarification-guards-20261010.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow -q -p no:cacheprovider
```

## Calculation guards — T113

`workflow/arithmetic.py` phân biệt lookup/đối chiếu ngưỡng từ GPA đã cho với
yêu cầu tính số mới. Không dùng GPA + số lượng con số để ép `Phép tính:`.
Yêu cầu tính tường minh hoặc kết quả GPA/tín chỉ còn thiếu mới vẫn cần bước tính;
mọi phép tính có nhãn vẫn qua exact arithmetic/source/rounding checks.
Legal applicability, loại số/đơn vị và suy luận ngầm vẫn do semantic verifier
kiểm; guard không phải parser ngôn ngữ toàn diện. Không thêm provider call.
[Contract/receipt](../../docs/operations/calculation-guards-20261010.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_arithmetic.py packages/rag_engine/tests/workflow/test_verification.py packages/rag_engine/tests/workflow/test_hybrid_dispatch.py -q -p no:cacheprovider
```

## Failure diagnostics — T112

Workflow giữ private `context_snapshots` trước generation/verification/repair,
kể cả failure trước khi có verifier audit. Public trace chỉ thêm `failures`,
`outputAttempts` (schema/input/response hashes, safe field paths) và provider
`finishReason`; không trả bản nháp hoặc raw error. Giữ retry/gates hiện có.
[Contract và verification](../../docs/operations/workflow-failure-diagnostics-20261010.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_failure_diagnostics.py packages/rag_engine/tests/workflow/test_output_attempts.py -q -p no:cacheprovider
```

## Query-time EmpirioLabs — T106–T108 (10/10/2026)

Profile hiện hành theo [ADR-0063](../../docs/decisions/0063-empiriolabs-small-model-evaluation-scope.md):
`WORKFLOW_LLM_PROVIDER=EMPIRIOLABS`, model `qwen3-5-4b`, key riêng
`EMPIRIOLABS_API_KEY`. [Cấu hình và chạy demo](../../docs/operations/empiriolabs-query-time.md).
`providers/empiriolabs.py` là transport riêng; `query_factory.py` cấp cùng model
cho clarification/router/planner/generator/verifier/repair và role phụ nếu bật.
Rerank/support vẫn DISABLED; DeepSeek official giữ riêng cho data-building/judge.
Không thay retrieval/index, không bật Modal, fine-tune hoặc ACD.

Temperature 0, thinking/web search false; schema từng call vẫn qua ContextVar và
validators local. Catalog probe không chứng minh inference/accuracy hay revision.
Config được kiểm trước HTTP clients/artifacts; thiếu key dừng, không fallback.
Profile `QWEN_REMOTE` cũ vẫn tương thích cho cấu hình/lượt chạy lịch sử; không
tự chọn nó khi EmpirioLabs lỗi. `.env.example` chọn EMPIRIOLABS rõ ràng. Adapter
kiểm bằng mock; live/schema/web acceptance T109 cần key + opt-in của user.
Các runner comparison lịch sử còn khóa QWEN_REMOTE: migration baseline/manifest
theo T115, **chưa** được xem là EmpirioLabs-ready chỉ vì web runtime đã wired.

Verification offline:

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/providers -q -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

## Tạm dừng — 08/10/2026

Modal đã stopped để ngừng compute ([receipt](../../docs/operations/modal-pause-20261008.md)).
**28/10 (T165, user chốt bỏ hẳn Modal/Colab):** đã gỡ `serving/`, `reranking/{host,windows,classifier}.py`,
`apps/modal_qwen`, `apps/modal_reranker` và test `tests/serving/`; provider mặc định khi không đặt
`WORKFLOW_LLM_PROVIDER` là `EMPIRIOLABS`. Client `QWEN_REMOTE` (`providers/remote.py`) và client reranker
`VIETNAMESE_REMOTE` vẫn còn, chỉ chạy khi chọn tường minh, chờ user quyết định gỡ hẳn.


T103: public `RequirementCoverageVerifier.verify(CoverageRequest)` kiểm một
requirement/source bundle bằng request riêng, strict span ownership/scope/gap.
Không đổi runtime/defaults; chỉ nối selector sau calibration gatePASS.
[Contract](../../tasks/verified-coverage-plan.md).

T103 COMPLETE/GateFAIL:48controls/0errors, falseSUPPORTED6/24; chưa đủ tin cậy
để chọn proof tự động. Không nối online/defaults không đổi.
[Results](../../docs/operations/verified-coverage-20261008.md).

T102 opt-in `BOOKRAG_SUPPORT_MODE=SPAN_SUPPORT` dùng question/evidence span IDs
và code derive nguyên văn; module `retrieval/span_support.py`. Spans không đổi
text/citation units; AND proof guard chung T101, default DISABLED. ID hợp lệ chỉ
chứng minh provenance. [Contract/gates](../../tasks/span-support-plan.md).

T102 COMPLETE08/10: fresh Adaptive91,19%@5(n87),Hybrid95,40%; same-trace
gain+1,53pp nhưng CI đi qua0 và support còn thiếu căn cứ. Giữ DISABLED.
[Results](../../docs/operations/span-support-20261007.md).

## Rerank căn cứ — development opt-in T98

`BOOKRAG_EVIDENCE_RERANK_MODE=DISABLED` là mặc định. Có thể chọn RELEVANCE hoặc
FACET_COVERAGE để dùng Qwen hiện có xếp lại atomic evidence sau BookRAG selection.
Không thay text/units/coverage/router; Hybrid không rerank. Lỗi model/schema/quote
giữ thứ tự cũ, diagnostics `evidenceReranking` và stage token cost ghi riêng.
Không dùng gold làm runtime input. [Contract](../../docs/decisions/0056-question-grounded-evidence-reranking.md).

T98 đã đo A/B: saved A tăng nhẹ, fresh B giảm Recall@5 Book/Adaptive dù context
và router trùng baseline. Giữ DISABLED, chưa promote; quote validation không
đảm bảo relevance. [Kết quả/chi phí](../../docs/operations/evidence-reranking-20261006.md).

## Runtime hiện hành — Adaptive Hybrid + BookRAG (02/10/2026)

LLM router chọn Hybrid (dense AITeamVN + BM25 + RRF) hoặc Hierarchy/BookRAG
theo ADR-0043. Hybrid core: `retrieval/hybrid.py`, config `standard-v1-3.yaml`;
BookRAG config: `bookrag-v1.yaml`, current bundle
`bookrag-aiteamvn-2048-v1-full-reviewed-20261015` (ADR0092).
Runtime dùng chung pinned local encoder và lock cho hai retriever, không import
evaluation. Theo ADR-0050, toàn bộ query-time LLM dùng Qwen3.5-4B remote,
kể cả planner; DeepSeek chỉ giữ cho data-building/judge offline. Code đã test
offline; host Modal đã deploy, READY/provider smoke PASS. Capacity/latency và
workflow acceptance ở [báo cáo live](../../docs/operations/modal-qwen-verification.md).
Không fallback thương mại.
Hybrid thiếu evidence/document coverage được nâng một lần có trace; không chạy
BOTH thường trực. Repair tái dùng selected context và giữ verifier fail-closed.
Reranker DISABLED, cần development ablation riêng trước khi bật.

T82/ADR-0052 bổ sung JSON schema riêng cho generator/verifier, correction lỗi
schema tại chính verifier, literal anchor cho câu đổi một ký hiệu điểm và trace
usage từng call. Selected text và excerpt từng citation giữ nguyên ở cả generator/
verifier; đã rút lại thử nghiệm span do Qwen 4B dẫn sai nguồn. Câu phức tạp và
Hierarchy giữ context rộng. Hai câu context rỗng và C+ live đạt; B+ 6 selected/
4 calls/30.585 total tokens. Xem [plan T82](../../tasks/query-evidence-efficiency-plan.md)
và [kết quả/giới hạn](../../docs/operations/query-evidence-efficiency-20261004.md).

Router prompt: `workflow/routing.py`, theo ADR-0044 chọn dựa trên phụ thuộc
giữa căn cứ: tra cứu độc lập/đối chiếu trực tiếp → Hybrid; multi-hop → Hierarchy.
Không phân loại theo số văn bản, tình huống cá nhân hoặc phép tính đơn giản.
`workflow/question_scope.py` bảo toàn văn bản được yêu cầu dù có cohort/context;
tách requested retrieval scope khỏi applicability. Tests fake/prompt contract
không đo khả năng phân loại của LLM thật; live development acceptance ở T78G.

```powershell
uv run edu-law-rag bookrag-verify
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

CLI `bookrag-import --help` nhập release vào thư mục mới, không ghi đè bundle.
Model cache pinned dùng local weights; CUDA tự được chọn nếu torch của môi trường
chạy hỗ trợ CUDA, ngược lại CPU. RTX 2050 dùng fp16, batch 4. Không đổi CUDA của
môi trường khác. Runtime hiện tại `uv` là torch CPU; smoke CPU được ghi rõ.

Các mục triển khai lịch sử phía dưới không supersede policy ADR-0043 ở đầu file.
Implementation Hybrid core được promote về rag_engine; historical Standard name
là alias ở `edu_law_eval.legacy_retrieval`; Hierarchical-v4.2 vẫn offline;
workflow adapter cũ vào `edu_law_eval.legacy_workflow`. RAG engine không import
ngược evaluation. Test lịch sử vẫn kiểm tra hành vi cũ ở namespace offline,
test BookRAG riêng kiểm tra scope/context/uncached question/PPR/planner mới.

Verification strict type cho Python 3.12 hiện cài:
`uv run mypy --python-version 3.12 packages/rag_engine/src`.
Xem [plan tích hợp](../../tasks/edu-law-bookrag-integration-plan.md) và
[báo cáo vận hành](../../docs/operations/bookrag-integration-20261001.md).


## Qwen remote query-time — client độc lập nền tảng

`providers/remote.py` + `query_factory.py` giữ settings/client/profiles chung
cho API/runtime/CLI, theo [ADR-0050](../../docs/decisions/0050-retire-colab-host-before-modal.md).
Host Modal L4 FP8 (`serving/`) đã gỡ ngày 28/10 (T165); hồ sơ [runbook](../../docs/operations/modal-qwen.md) và
[plan](../../tasks/modal-qwen-plan.md) ghi auth/setup/verification. Client có revision/
health/payload riêng, xem [contract](../../docs/specs/remote-llm-inference-v1.md)
trước khi nối server mới. Không mặc định mọi OpenAI-compatible host sẽ tương thích.

Giữ model/tokenizer pin Qwen3.5-4B, toàn bộ query-time roles, output budgets,
greedy/non-thinking, timeout 240s (`REMOTE_LLM_TIMEOUT_SECONDS` override) và
JSON/truncation/context errors. Native 262144 là trần model; active context/VRAM/
FP8/BF16-KV và EOS/final JSON của host mới còn phải live verification. Frontend không biết
remote URL/token. Thiếu config fail trước network, key DeepSeek không thay thế.
Local health CONFIGURED không chứng minh GPU READY. CLI
`workflow-provider-smoke --confirm-live-api` là probe + inference opt-in.

Test host (`tests/serving`) đã gỡ cùng `serving/` (T165). ACD/training không thuộc phạm vi (ADR-0097).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/providers packages/rag_engine/tests/workflow -q --basetemp=tmp/t80-rag-tests -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src
```

Không có live model/GPU/quality verification trong mock tests. Prompt Việt,
planner/repair, schema/citation/semantic/arithmetic gates và retrieval giữ nguyên.
Route dev report cần `--output` JSON mới dưới tmp/ hoặc data/reports/.

## Giai đoạn 4 — lịch sử DeepSeek workflow, superseded query-time bởi ADR-0045

`providers/chat.py` giữ `DeepSeekChatSettings` và
`DeepSeekOpenAIChatClient` giữ cho Graph extraction/review và LLM judge offline;
trước T79 còn dùng query-time. Provider khóa API chính thức `https://api.deepseek.com`, model
`deepseek-flash` (DeepSeek‑V4.1‑Flash), JSON mode theo ADR-0035/ADR-0036.
Clarification/Router dùng non-thinking ở `temperature=0`; Grounded Generator và
Verifier chọn mức suy luận theo ADR-0037: fast path dùng non-thinking ở
`temperature=0`, deep path dùng thinking `high`; fast verification thất bại tự
nâng lên deep repair. Client báo lỗi timeout/rate-limit/envelope và không đưa
credential hay nội dung provider vào thông báo lỗi. Runtime xác minh cấu hình
trước khi nạp index; startup không gọi DeepSeek. Một smoke live riêng kiểm tra
khả năng truy cập API.

`providers/workflow.py` định nghĩa `AsyncJsonChatProvider`,
`AsyncChatAdapter` (đưa lời gọi client đồng bộ sang worker thread) và
`FakeJsonChatProvider` có kịch bản phản hồi/lỗi xác định cho test workflow.
Adapter từ chối JSON sai cú pháp hoặc không phải object bằng `INVALID_JSON`;
schema của từng agent vẫn phải được kiểm riêng ở T33–T37.
Toàn bộ chỉ dẫn tự nhiên gửi tới LLM query-time dùng tiếng Việt; tên trường JSON
và enum tiếng Anh là contract kỹ thuật. Không dùng benchmark gold để quyết định
model/lượng tử/prompt. Test offline:

```powershell
uv run --no-sync pytest packages/rag_engine/tests/providers -q --basetemp=tmp/t31-provider-tests -p no:cacheprovider
```

`workflow/` sở hữu typed state/response union, Clarification, Routing,
từ chối ngoài phạm vi xác định, grounded sections/claims/citations, verifier và
engine tối đa hai repair có kiểm chứng lại.
Question analysis giới hạn document trước retrieval: mốc học lịch sử 2011 chọn
nguồn 2010 nhưng không suy thành năm tuyển sinh; khóa viết `QH-2022` hoặc
`QH2022` chọn đúng văn bản 2022; câu tra cứu quy chế không có mốc
lấy cả ba văn bản và trả lời có điều kiện. Hybrid (Dense + BM25 + weighted RRF)
xử lý một hoặc nhiều document. LLM chọn một retriever; phạm vi nhiều văn bản
không tự ép Hierarchy. Document được nêu rõ để tra cứu không bị cohort thu hẹp.
Các policy triển khai cũ được giữ ở đoạn dưới chỉ để giải thích adapter evaluation
legacy, không mô tả runtime T78/T78I (không BOTH, không bỏ Router vì scope nhiều
văn bản, không áp dụng cap 4/12 evidence). Runtime dùng retriever được LLM chọn;
scope nhiều văn bản và cohort được bảo toàn theo ADR-0044 ở đầu file.

Câu có 2–4 vế hỏi tường minh (`?`, `;` với từ hỏi/yêu cầu, hoặc danh sách đánh số)
truy xuất thêm từng vế qua retriever đã chọn, vẫn giữ truy vấn toàn câu và
hợp nhất theo RRF với tối đa 100 candidate mỗi văn bản/truy vấn. Với scope nhiều
văn bản, phải giữ coverage từng văn bản nếu có nguồn; không tự bịa nguồn còn thiếu.
`BOTH` áp dụng cả hai retriever cho từng vế. Câu một ý,
vế mơ hồ hoặc hơn bốn vế chỉ dùng toàn câu. Đây là heuristic tìm thêm bằng
chứng, không bảo đảm mọi cách diễn đạt hay điều khoản đều được tìm thấy;
không thêm văn bản ngoài scope và không bỏ citation verifier.
Câu tra cứu quy chế rõ ràng không phụ thuộc chương trình bỏ qua lời gọi
Clarification; scope nhiều văn bản đã rõ chọn Hierarchical theo policy mà không
gọi Router. Khi tìm được Khoản khớp cụm hỏi, workflow đưa Khoản đó lên đầu và
thay parent tương ứng nhưng vẫn giữ mọi evidence khác; focus không được giảm recall.
Generator, coverage gate và semantic citation verifier vẫn chạy như cũ. Đây là
giảm số lượt gọi/kích thước prompt, không cam kết latency cố định.
Theo ADR-0037, runtime vẫn retrieval tối đa 100 candidate theo từng văn bản nhưng
chọn answer context cân bằng theo document: mặc định 4 evidence/document ở fast
path và 12 ở deep path. Đây không phải top-k evaluation: candidate pool vẫn giữ
trong audit, còn trace tách `candidate`/`selected`/`cited`. Serialized prompt có
guard 2.000.000 ký tự chỉ để từ chối input bệnh lý trước network. Verifier có audit
trên selected context và tối đa hai repair; fast path thất bại sẽ mở rộng context,
dùng thinking `high` và kiểm lại, không hạ gate.
`runtime.py` nối index Hybrid `standard-v1-3` + Graph v4.2
với DeepSeek workflow provider; không tự
chuyển sang Graph v5 khi manifest v5 chỉ đạt publish kỹ thuật. Năm response type
được API công bố ở [contract](../../../docs/specs/adaptive-workflow-api-v1.md).
Verifier deterministic chỉ đảm bảo citation label/node/metadata; semantic PASS
là judgment của cùng LLM, không phải phê duyệt độc lập hoặc gold.

Theo [ADR-0033](../../../docs/decisions/0033-prompt-va-can-cu-doc-duoc-cho-sinh-vien.md)
và [ADR-0034](../../../docs/decisions/0034-section-cau-hoi-va-tu-choi-ngoai-pham-vi.md),
grounded `ANSWER` được định dạng sau khi verifier `PASS`: giữ nguyên thứ tự và
nội dung các claim, kể cả phép tính; thân đáp án chỉ gắn nhãn `[E#]`. Tên quy chế
kèm năm lấy từ metadata khóa; Điều/Khoản/Điểm và trang PDF nằm trong citation
card. Câu 2–4 vế tường minh dùng section `Q1..Qn`; thiếu căn cứ cục bộ không xóa
section đã được xác minh, còn mọi section đều thiếu thì trả `ABSTENTION`.
General route trả từ chối cố định, không gọi provider/retrieval/verifier.
Clarification và Abstention không bị ép theo khung grounded. Trước semantic verifier,
`workflow/arithmetic.py` kiểm biểu thức số học có giới hạn bằng số chính xác,
đầu vào đã xuất hiện, kết quả và việc làm tròn có căn cứ; lỗi đi qua tối đa hai
repair. Kiểm này không tự chứng minh công thức/loại tín chỉ/quy chế áp dụng đúng.
Khi nguồn được dẫn đặt ngưỡng phần trăm, `100` là hằng số đổi đơn vị được phép
cho phép tính ngưỡng chính xác; ngưỡng và tổng tín chỉ vẫn phải có trong câu hỏi
hoặc chính nguồn dẫn. Generator nhận ánh xạ node–đoạn trích cho các Khoản/Điểm
có thể dẫn; semantic verifier kiểm từng claim theo đoạn trích của node thực sự
được dẫn, không lấy nội dung ở Điểm lân cận trong cùng Điều để hợp thức hóa
citation. Một lượt repair nhận cả `previousSections`, evidence, mã lỗi theo số
claim và hướng dẫn sửa; bản nháp không được coi là bằng chứng. Phép tính có
nhãn nhưng gộp trong văn xuôi bị trả về repair, không bỏ qua kiểm số học.
Prompt generator/verifier cho phép suy luận từ nhiều căn cứ cùng dữ kiện tình
huống, giữ điều kiện cần/đủ và quyền đề nghị khác quyền tự động được chấp thuận.
Verifier không chấm văn phong. PASS của cùng LLM chưa phải đánh giá pháp lý độc lập.

Ví dụ tổng quát không phụ thuộc tình huống nằm trong bốn system prompt `_SYSTEM`
của `workflow/{clarification,routing,grounded,verification}.py`; General không
dùng prompt vì là từ chối xác định. Phần JSON
user message được dựng trong từng method, không phải ví dụ cố định cho một câu.
`workflow/answer_format.py` gắn nhãn nguồn bằng code, không gọi thêm LLM.
Test offline: `uv run --no-sync pytest packages/rag_engine/tests/workflow -q`.

Sau khi cấu hình DeepSeek như `.env.example`, chạy smoke live (có gọi API):

```powershell
uv run edu-law-rag workflow-provider-smoke --confirm-live-api
```

Lệnh này gọi đúng một request nhỏ và không ghi raw model output vào terminal.

Sau smoke và khi người vận hành chấp thuận tối đa 18 lượt gọi mỗi run, báo cáo
T34 trên tập development đã review được tạo bằng:

```powershell
uv run edu-law-rag workflow-route-dev-report --confirm-18-live-calls
```

Runner kiểm hash/count/split, không đưa `expectedRoute` vào prompt và ghi
confusion/report ở `data/reports/workflow-route-dev-v1.json`. Không dùng pilot
gold hoặc route đúng làm quyết định runtime.
Run live 2026-09-14 từng đạt 18/18 expected route (Standard 12/12, Hierarchical
4/4, General 2/2; bốn case không có nhãn route được bỏ qua). Dataset SHA-256
`e07be417f5450d00c35ac1a3fcdf0ee5c6ab8bdfe3e9b740ff364072004ea819`;
report SHA-256
`e5e7cf09453eb186e826cdc25aede757eb6a3505e733de9577758063bf5971f3`.
Đây là **development sau điều chỉnh policy tại thời điểm đó**, không phải held-out
benchmark hay chứng cứ router sẽ đạt 100% trên câu hỏi mới. ADR-0026 ngày 16/09
đã đổi policy cho câu không nêu thời gian, nên report 18/18 chỉ còn là artifact
lịch sử; cần T58A rà lại nhãn trước khi chạy/báo cáo lại. Hai report 5/18 và 14/18 trước
sửa được giữ tại `output/archives/legacy-reports/workflow-route-dev-v1-pre-null-fix.json`
và `output/archives/legacy-reports/workflow-route-dev-v1-pre-policy.json` để audit.

## Graph v5 — gradient ER (ADR-0023) — ĐÃ GỠ 28/10/2026 (T165)

User bỏ nhánh thử nghiệm Graph v5 (chưa từng promote). Đã gỡ `graph/entities/gradient_*`,
`graph/publication/gradient_*`, `cli/gradient_commands.py` (lệnh `gradient-v5-*`), test `test_gradient_*`, config
`traversal-v5.yaml`/`hierarchical-v5-*.yaml`/`tree-expansion-v5.yaml`, extra `graph-v5` và model cache `graph-v5-v2`.
Artifact `data/processed/*-v5*`, `data/graph_extraction/bookrag-v5`, `data/reports/bookrag-v5` ở `D:\archive-KLTN\data\`.
Code cũ xem Git trước commit T165. `relation-*-v5.json` trong `data/graph_extraction/` là vòng relation của pipeline v4,
không thuộc nhánh này và vẫn giữ.

## Reranker cho cặp matched (ADR-0022)

`configs/retrieval/hierarchical-v4-2-v1-3-matched.yaml` dùng `tokenOverlapWeight: 0.0`
để bỏ hẳn rerank, giữ raw fusion score và không ghi trace `RERANK`. Cặp Standard
`standard-v1-3.yaml` vẫn disabled. Trọng số dương giữ hành vi cũ; config lịch sử
và v4.2 lịch sử không đổi. Comparative selector và structural ordering vẫn giữ;
matched reranker không phải ablation riêng của graph. Lệnh pilot ở README eval_harness.

## Bộ sửa lỗi review hiện hành (ADR-0019)

- Tree `data/processed/clean-tree-v1-1.json`; Graph/Mapping `*-v4-2.json`.
- Config runtime `configs/retrieval/hierarchical-v4-2-v1-3.yaml` và
  `standard-v1-3.yaml`; cặp v4.2/v1.2 cũ giữ cho tái lập.
- `sourceFragments` giữ thứ tự nguồn; resolver Điều trả aggregate cùng retrieval.
  `coveredNodeIds` cho biết node chứa trong evidence, không chứng minh câu trả lời đúng.
- Ba relation sai bị bác có audit `data/graph_extraction/review-correction-v4-2.json`.
  Không thêm quan hệ thay thế. Redirect v4.1 giữ nguyên vì entity identity không đổi.
- Bản v4.1 và các lệnh lịch sử bên dưới vẫn được giữ để so sánh; dùng config mới
  khi chạy bản sửa lỗi. Không ghi đè output/index cũ.
- Artifact v4.1/Tree gốc hiện ở `output/archives/legacy-processed/`, không còn
  trong `data/processed/`; config/R2 lock lịch sử giữ nguyên hash (ADR-0028).

```powershell
uv run python -c "from pathlib import Path; from edu_law_rag.graph.publication.correction_release import publish_review_correction; publish_review_correction(Path.cwd())"
uv run edu-law-rag build-index --config configs/retrieval/standard-v1-3.yaml
```

Publisher chỉ chấp nhận source hash đã review, chứng minh mọi trường node cũ giữ
nguyên (ngoài bổ sung fragment), và không ghi đè output khác byte. Candidate tạm
nằm dưới `tmp/review-correction/`. Chỉ manifest được ghi cuối cùng mới đánh dấu
bộ publication hoàn chỉnh. Review này là assistant review có phạm vi, không phải
kiểm chứng ngữ nghĩa toàn bộ graph hoặc phê duyệt R2 mới.

Package sở hữu các contract và implementation retrieval của hệ thống. Package chỉ
đọc clean Tree đã publish; không ghi hoặc sửa dữ liệu nguồn.

Source được tổ chức theo capability: `providers/`, `retrieval/`, `graph/` và
`cli/`. Bên trong `graph/` là `entities/`, `relations/`, `review/`, `publication/`
và `quality/`; test phản chiếu cùng cấu trúc. Graph v4.2 vẫn là baseline retrieval
hiện hành; Graph v5 là experiment riêng, chưa được chọn làm R2 mặc định. Hậu tố
phiên bản của nhánh baseline còn ở schema, config, manifest và artifact để giữ
khả năng đối chiếu kết quả cũ; marker `gradient_*` tách code Graph v5 theo ADR-0023.

## Public contracts

- `RetrievalRequest`: câu hỏi và tham số truy xuất bất biến.
- `Evidence`: node có provenance trang cùng phương pháp và trace truy xuất.
- `Retriever`: protocol bất đồng bộ dùng chung cho Standard và Hierarchical RAG.

JSON public dùng camelCase; Python dùng snake_case. Backend index không được làm rò
rỉ kiểu Qdrant/NetworkX qua các contract này.

## Standard RAG v1

- Mỗi retrieval unit là một Điều cộng toàn bộ Khoản/Điểm con.
- Qdrant local lưu dense multilingual MiniLM và sparse `Qdrant/bm25`.
- Weighted RRF kết hợp dense 1 và lexical 10; baseline không mở rộng graph.
- `SourceResolver` chỉ phân giải node về file canonical đã khóa trong clean Tree.

Rebuild chỉ mục từ clean Tree:

```powershell
uv run edu-law-rag build-index --config configs/retrieval/standard-v1.yaml
```

Graph contract định nghĩa bốn entity, sáu relation và serialization. Mọi
candidate entity/relation thật phải do LLM sinh từ T25–T26 và bắt đầu `UNREVIEWED`.

## Entity Extraction — closed coverage

Pipeline hiện hành dùng `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính
thức của DeepSeek và cấu hình
`configs/graph/entity-extraction-v4.yaml`. Lệnh chuẩn không mang hậu tố phiên bản;
phiên bản vẫn được ghi trong config, schema, manifest và artifact.


V4 bỏ trần tám entity/Điều bằng hai pass độc lập `PROVISION` và `CONCEPT`. Mỗi
`ARTICLE`/`CLAUSE`/`POINT` là một target và phải nhận đúng một disposition:
`PROPOSED_ENTITY`, `COVERED_BY_EXISTING_ENTITY`, `NO_ENTITY_REQUIRED` hoặc
`ENTITY_REVIEW`. Context có thể chia một Điều dài thành nhiều request nhưng không
được bỏ target. Smoke lấy một context khó của mỗi văn bản cho từng pass.

```powershell
uv run edu-law-rag prepare-entity-batch
uv run edu-law-rag extract-entity-smoke --env-file .env --confirm-live-api
uv run edu-law-rag extract-entities --env-file .env --confirm-live-api
uv run edu-law-rag retry-entity-failures --env-file .env --confirm-live-api
uv run edu-law-rag consolidate-entities
```

Cấu hình hiện hành dùng tối đa 12 target/context, 32.768 output token và bốn
request đồng thời. Đây là giới hạn vận hành của gateway, không phải giới hạn số
entity trong một Điều: mọi chunk của Điều đều được chạy và tổng coverage phải đạt
100%. Batch 24 target đã bị loại sau khi cùng context lặp HTTP 524; batch 16 cũng
bị loại khi full pilot có 8/43 context lỗi. Candidate và
disposition lần lượt nằm ở `entity-candidates-v4.json` và
`entity-dispositions-v4.json`; candidate vẫn `UNREVIEWED` cho tới review gate.
Retry kéo dài dùng split repair 6→3→1 target/request và chỉ ghép context cha khi
mọi target con hợp lệ. `PROVISION` được định danh theo tên cùng evidence node để
không gộp quy định cùng tên ở node/văn bản khác nhau. Semantic review dùng
`entity-review-v4.yaml`; proposal không có quyền publish canonical/Graph.

Sau semantic final review, chuẩn bị catalog identity v4 và review trùng danh tính:

```powershell
uv run edu-law-rag prepare-entity-disposition-review-v4
uv run edu-law-rag review-entity-dispositions-v4 --env-file .env --confirm-live-api
uv run edu-law-rag finalize-entity-disposition-review-v4 --confirm-review
uv run edu-law-rag prepare-entity-identity-source-v4
uv run edu-law-rag prepare-entity-resolution --config configs/graph/entity-resolution-v4.yaml
uv run edu-law-rag review-entity-identities --config configs/graph/entity-resolution-v4.yaml --env-file .env --confirm-live-api
```

Catalog staging chỉ giữ `DOCUMENT`, entity v2 được closed disposition tham chiếu
và candidate v4 đã duyệt. Manifest ghi rõ entity v2 retained/retired và số
disposition chưa khóa. Identity proposal phải qua final review, kiểm redirect cycle
và canonical publisher; không được chuyển sang Relation v4 khi
`unresolvedDispositionCount` còn lớn hơn 0.

Milestone hiện tại đã khóa đủ 20/20 disposition còn mở, tạo identity source 1.694
entity và publish xác định canonical v4 gồm 1.667 entity/27 redirect; số disposition
chưa giải quyết bằng 0.

## Trích xuất relation

Pipeline hiện hành chỉ nhận canonical entity catalog và dùng
`configs/graph/relation-extraction-v4.yaml`; relation context v1 không còn là đường
chạy của package. Các artifact v1–v3 vẫn được giữ để so sánh kết quả khóa luận.

Relation v4 dùng `configs/graph/relation-extraction-v4.yaml` và canonical entity v4.
Catalog mỗi request chỉ chứa entity cục bộ, ba `DOCUMENT` và provision thuộc Điều
được dẫn chiếu rõ. Context phức tạp được partition tại biên Tree; union các part phải
giữ đủ node/entity của context gốc. Bốn giới hạn vận hành (15 local entity, 24 cặp
concept–provision, 8 node và `node × provision <= 32`) không phải trần extraction:
mọi part đều được chạy. Do FPT gateway trả HTTP 524 khi concurrent, v4 chạy tuần tự
và checkpoint sau từng context:

```powershell
uv run edu-law-rag prepare-relation-batch --config configs/graph/relation-extraction-v4.yaml
uv run edu-law-rag extract-relation-smoke --config configs/graph/relation-extraction-v4.yaml --env-file .env --confirm-live-api
uv run edu-law-rag extract-relations --config configs/graph/relation-extraction-v4.yaml --env-file .env --confirm-live-api --limit 10
uv run edu-law-rag retry-relation-failures --config configs/graph/relation-extraction-v4.yaml --env-file .env --confirm-live-api
```

Smoke v4 đạt 5/5. Full report
`data/graph_extraction/relation-full-v4-workload-aware-sequential.json` đã đạt
405/405 và 0 failure. Hợp nhất tạo 2.406 candidate; second-pass review duyệt
2.388, bác 18 và precision sample phân tầng đạt 60/60 = 100%.

Chỉ full report 167/167, 0 failure mới được hợp nhất. Lệnh offline sau union evidence
trùng ID, giữ confidence nhỏ nhất và không tự phê duyệt candidate:

```powershell
uv run edu-law-rag consolidate-relations
```

Artifact v5 gồm `relation-full-v5.json`, `relation-candidates-v5.json` và review mẫu
`relation-review-sample-v5.json` trong `data/graph_extraction/`. Chúng là output local;
911 candidate vẫn `UNREVIEWED` và không được dùng cho retrieval trước review gate.

Relation extraction v2 dùng canonical entity set và prompt v6 có thêm `REGULATES`.
Live full report `relation-full-v6.json` đạt 167/167 context, 0 failure; bước hợp nhất
offline tạo `relation-candidates-v6.json` với 1.183 candidate `LLM`/`UNREVIEWED`.
Artifact này chỉ được publish vào Clean Graph v2 sau review gate T30F.

## Review gate và clean graph

Đường chạy hiện hành review entity/relation của Graph v4 bằng batch có checkpoint.
Lệnh live chỉ chạy khi có opt-in; proposal không có quyền tự publish:

```powershell
uv run edu-law-rag review-graph-candidates --config configs/graph/graph-review-v4.yaml --env-file .env --confirm-live-api
```

Sau khi proposal hoàn tất 100% và không còn failure, reviewer xác nhận final
manifest. File override riêng phải khớp SHA-256 của proposal report; publication
còn bị chặn bởi precision gate của `REGULATES`:

```powershell
uv run edu-law-rag finalize-graph-review --config configs/graph/graph-review-v4.yaml --confirm-review
uv run edu-law-rag prepare-regulates-precision-sample --config configs/graph/graph-review-v4.yaml
uv run edu-law-rag finalize-regulates-precision-review --config configs/graph/graph-review-v4.yaml --confirm-review
uv run edu-law-rag build-clean-graph --config configs/graph/graph-review-v4.yaml
```

Builder kiểm hash nguồn, exact decision coverage, evidence nguyên văn, relation
policy và endpoint được duyệt. Precision dưới 95% làm `build-clean-graph` dừng.
Artifact extraction/review vẫn giữ `UNREVIEWED` cho đến khi qua gate; chỉ Graph đã
publish chứa bản sao `APPROVED` dùng cho retrieval.

Graph/Mapping v1–v3 và các config tương ứng được giữ làm bằng chứng so sánh của khóa
luận, nhưng publisher source v1–v3 đã bị loại theo ADR-0018. Không dùng các config
lịch sử đó để tạo lại Graph bằng CLI hiện hành. Graph v4.1 là kết quả cuối sau bước
selective isolate cleanup; đường dẫn và hash của nó được khóa trong R2-v2.

## Graph traversal

T28 cung cấp `GraphTraverser` thuần offline. Config MVP nằm tại
`configs/graph/traversal-v1.yaml`: allowlist đúng năm relation, duyệt hai chiều,
mặc định 1 hop và tối đa 20 entity tính cả seed. Schema chặn cấu hình vượt 2 hop
hoặc 20 node.

Traversal chỉ đi qua entity/relation `APPROVED`, dùng BFS có thứ tự xác định, không
lặp entity khi graph có cycle và báo `NODE_LIMIT` khi fan-out bị cắt. Mỗi hit giữ
đầy đủ path gồm relation ID/type, hướng đi, hop và supporting tree node để T29 ánh
xạ sang evidence. `GraphTraverser` không làm lộ NetworkX qua public contract và
loader chỉ cho đọc graph nằm trong repository.

## Tree expansion và Hierarchical RAG

T29 dùng `TreeExpander` cho `PARENT`, `CHILDREN`, `SIBLINGS` và
`REFERENCED_NODES`. Ba operator cấu trúc chỉ đọc Clean Tree; referenced node chỉ
được resolve qua cạnh `REFERS_TO` đã `APPROVED`. Graph traversal và Tree expansion
đều có hard limit, trạng thái cắt và `limitReason` trong final trace.

`HierarchicalRetriever` lấy pool Standard, phân giải typed entity qua alias/rule,
duyệt graph, ánh xạ graph/tree về article aggregate rồi hợp nhất bằng weighted RRF
và token-overlap. Top-k được chọn theo relevance trước khi sắp context theo thứ tự
văn bản/cấu trúc. Cấu hình khóa ở `configs/retrieval/hierarchical-v1.yaml` và
`configs/retrieval/r2-lock-v1.json`.

Graph v4.1 dùng `hierarchical-v4-1.yaml`, `traversal-v4-1.yaml` và
`tree-expansion-v4-1.yaml`. Final selector chỉ bảo đảm document coverage khi câu hỏi
nêu trực tiếp ít nhất hai năm thuộc corpus; câu hỏi thường giữ nguyên ranking. Seed
`JUSTIFIED_RETRIEVAL_ONLY` chỉ resolve về Tree evidence, không semantic traversal.

## Quality audit Tree–Graph

T30A cung cấp quality gate offline, hash-bound cho bốn artifact đã publish:
`clean-tree.json`, `clean-graph.json`, `entity-tree-mapping.json` và
`clean-graph.manifest.json`.

```powershell
uv run edu-law-rag audit-graph-quality
```

Lệnh ghi báo cáo xác định vào
`output/archives/legacy-reports/processed-artifact-quality-v1.json`. Báo cáo
phân biệt Tree leaf với
orphan/isolate; tách Graph full connectivity, semantic connectivity (loại
`MAPPED_TO`) và entity chỉ có structural edge; đồng thời kiểm alias collision,
mapping/evidence, hash và manifest count. Chạy lại cùng input phải giữ nguyên byte
và SHA-256. Baseline ngày 27/08/2026 đạt `PASS`: 1.513 Tree node, 854 entity, 869
relation; 111 full isolate, 565 semantic isolate và 454 structural-only entity.

Graph v4.1 được audit bằng selective cleanup manifest cuối:

```powershell
uv run edu-law-rag audit-graph-quality `
  --graph output/archives/legacy-processed/clean-graph-v4-1.json `
  --mapping output/archives/legacy-processed/entity-tree-mapping-v4-1.json `
  --manifest output/archives/legacy-processed/selective-isolate-cleanup-v4-1.manifest.json `
  --output tmp/legacy-reports/processed-artifact-quality-v4-1.json
```

Report v4.1 đạt `PASS`: 1.664 entity/2.577 relation, ownership 1.250/1.250
`PROVISION`, 3 full isolate và 209 semantic isolate. Ba full isolate được giữ
retrieval-only có lý do; không dùng cạnh yếu để ép isolate về 0.

Sau isolate repair, quality gate phát hiện 10 ownership gap. Chúng được trích xuất
bằng LLM và review 10/10 trước khi publisher hash-bound tạo Graph/Mapping final:

```powershell
uv run edu-law-rag apply-ownership-repairs-v4 --confirm-publication
```

T30C chuẩn bị identity case hoàn toàn offline, sau đó mới cho phép live proposal
có opt-in:

```powershell
uv run edu-law-rag prepare-entity-resolution
uv run edu-law-rag review-entity-identities --env-file .env --confirm-live-api
```

Manifest gồm exact duplicate, near-duplicate và resolver phrase collision, khóa
hash Clean Tree/Graph. Runner có checkpoint, exact case/entity coverage, evidence
grounding, một repair schema có giới hạn và seed theo `caseId` khi cần chia batch.
Output chỉ là proposal; không được dùng để sửa alias/merge hoặc retrieval trước
final review và canonical publisher T30D.

T30D chạy offline, yêu cầu reviewer xác nhận và kiểm hash proposal/manifest/graph:

```powershell
uv run edu-law-rag finalize-entity-resolution `
  --reviewer project-owner-review-proxy/codex --confirm-review
uv run edu-law-rag publish-canonical-entities
```

Override có evidence nằm tại
`data/graph_extraction/entity-resolution-overrides-v1.json`; final review,
canonical set và redirect map lần lượt là `entity-resolution-final-v1.json`,
`canonical-entities-v2.json` và `entity-redirects-v2.json`. Publisher chỉ merge vào
ID đã tồn tại, flatten redirect, gộp evidence và loại entity bị reject. Phrase còn
mơ hồ được ghi trong `ambiguousPhrases`; resolver chỉ trả trọn nhóm nếu `limit` đủ,
không chọn một entity theo thứ tự ID.

## Trực quan hóa và chẩn đoán topology

Lệnh offline sau đọc Graph v4.1, mapping và Tree đã publish, đo connectivity theo
ba lớp rồi sinh bản đồ Canvas self-contained:

```powershell
uv run edu-law-rag visualize-graph `
  --graph output/archives/legacy-processed/clean-graph-v4-1.json `
  --clean-tree output/archives/legacy-processed/clean-tree.json `
  --mapping output/archives/legacy-processed/entity-tree-mapping-v4-1.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --report tmp/legacy-reports/clean-graph-v4-1-topology.json `
  --html tmp/legacy-reports/clean-graph-v4-1-visualization.html
```

Hai artifact cục bộ là `clean-graph-v4-1-topology.json` và
`clean-graph-v4-1-visualization.html`. HTML không gọi mạng; có tìm kiếm, lọc,
pan/zoom, participation status, redirect và chuyển `FULL`/`SEMANTIC`/`GROUNDING`.
Grounding sinh `PARENT_OF`/`SUPPORTED_BY` ảo từ Tree/mapping; hai cạnh này không
được ghi vào clean graph, dùng traversal hoặc tính vào semantic convergence. Nhãn
hội tụ chỉ là heuristic topology, không thay thế đánh giá độ đúng pháp lý.
Topology v4.1 có 4 component, 3 isolate và giant component 99,82%, được đánh giá
`CONVERGENT`.

Tương tự đối với Graph v4.2 và Graph v5:

```powershell
uv run edu-law-rag visualize-graph `
  --graph data/processed/clean-graph-v4-2.json `
  --clean-tree data/processed/clean-tree-v1-1.json `
  --mapping data/processed/entity-tree-mapping-v4-2.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --report data/reports/clean-graph-v4-2-topology.json `
  --html data/reports/clean-graph-v4-2-visualization.html

uv run edu-law-rag visualize-graph `
  --graph data/processed/clean-graph-v5.json `
  --clean-tree data/processed/clean-tree-v1-1.json `
  --mapping data/processed/entity-tree-mapping-v5.json `
  --redirects data/processed/entity-redirects-v5.json `
  --report data/reports/clean-graph-v5-topology.json `
  --html data/reports/clean-graph-v5-visualization.html
```

## Retrieval Tree–Graph v4.2 sau review BookRAG (T73)

Resolver lọc document trước seed limit và ambiguity, dùng word boundary Unicode,
và yêu cầu ngữ cảnh cho alias ký hiệu/locator ngắn. Traversal lọc cả endpoint lẫn
supporting evidence của cạnh trước quota; neighbor ưu tiên relevance câu hỏi.
Tree mapping giữ relevance source và không chọn DOCUMENT làm seed.

`TreeExpander.expand(..., article_only=True, document_ids=(...))` dành quota cho
Article mới sau projection/filter/dedup, ưu tiên approved references và sibling
gần nguồn. Runtime dùng mode này; caller bỏ keyword vẫn nhận raw Tree nodes.
Reference lookup bị giới hạn tối đa 20 entity và báo truncation; quota output
vẫn lấy từ config. Trace giữ raw mapping/provenance. Không sửa artifact v4.2.
Xem [ADR-0040](../../docs/decisions/0040-sua-scope-va-quota-tree-graph-v4-2.md).

## Kiểm tra

```powershell
uv run pytest packages/rag_engine/tests -q
uv run ruff check packages/rag_engine
uv run mypy packages/rag_engine/src
```
# Retrieval evaluation boundary

T86/ADR-0054: clarification required trước retrieval là pending. Router/nhánh
truy xuất chạy trước; gate sau retrieval phải dẫn slot/evidenceId/nodeId/quote
và xác nhận không trả hữu ích theo điều kiện được. Known slots/schema/grounding
không hợp lệ fail closed; thiếu evidence abstain. Bỏ ưu tiên tuyệt đối regex
limited-condition khi personal eligibility cũng có mặt, không thêm regex mới.
BookRAG selector nhận toàn merged union đã bounded theo subqueries trong budget.
`retrieve(..., router_only=True)` là diagnostic bỏ clarification, không production.
`run(..., retrieval_route=Route.HYBRID_RAG|Route.HIERARCHICAL_RAG)` ép nhánh
grounded cho answer evaluation, giữ router GENERAL guard/clarification/verifier;
fixed Hybrid không escalate. Không dùng những override này từ API chatbot.
Verification: `uv run --locked --offline pytest packages/rag_engine/tests
packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t86/pytest`;
tạo `tmp/t86` trước; Ruff và mypy Python 3.12 theo [plan T86](../../tasks/evidence-grounded-clarification-evaluation-plan.md).

T84 giữ Adaptive hai nhánh. BookRAG bổ sung lexical family candidates trong
scope, xếp proof trước support heading, chọn nguyên CLAUSE + toàn bộ POINT.
Evidence ghép theo source order, giữ node/trang/provenance; không cắt ngẫu nhiên
điểm hoặc lấy một phần family để lấp budget. Hai nhánh tính budget theo UTF-8
text (36.000 bytes), metadata được ghi riêng. Clarification phân biệt tra cứu
quy định/xét riêng điều kiện với áp dụng toàn hồ sơ cá nhân. Role LLM có schema
riêng; router fallback ghi nguyên nhân chuẩn hóa.

`hybrid_only=True` chỉ dành baseline evaluation, bỏ router/clarification/escalation;
không dùng cùng `bookrag_only`. `RetrievalRun.diagnostics` giữ plan, family ranks,
packing và grouped text bytes để audit. Các thay đổi này không bảo đảm mọi câu
đủ căn cứ; phải đo context thực và câu trả lời. Xem
[ADR-0053](../../docs/decisions/0053-evidence-first-adaptive-retrieval.md).

Generator nhiều văn bản dùng internal `documentCoverage` theo requested document:
`ANSWERED`/`CONDITIONAL` có `claimIndices` trỏ đến claims dẫn chính văn bản đó;
`INSUFFICIENT_EVIDENCE` có lý do và không tạo claim giả. Local validation có
feedback cụ thể trong retry bounded. `document_coverage.py` chỉ kiểm hợp đồng
này; citation/semantic verifier vẫn quyết định chấp nhận, public response không
thêm field. Lượt gọi một văn bản giữ wire sections cũ.
Sinh sections trước rồi ánh xạ claimIndices, maxItems theo số question parts;
local validator kiểm unique/bounds/citation của từng index. Không gửi
`uniqueItems` vì vLLM XGrammar không hỗ trợ; retry báo lỗi coverage cụ thể.

`AdaptiveWorkflow.retrieve(question, context, request_id=...)` dùng chung routing,
scope, selection và escalation với `run`, dừng trước generation/verification.
Trả `RetrievalRun`: selected evidence, candidate IDs, missing document IDs, status
và telemetry. `bookrag_only=True` là override chỉ dùng cho evaluation baseline,
bỏ clarification/router và giữ hierarchy retriever/planner production. Full chatbot
`run` không bật override này. Tests và verification: [T83](../../tasks/router-aware-retrieval-evaluation-plan.md).

## T99: Vietnamese cross-encoder (opt-in)

`RETRIEVAL_RERANKER=VIETNAMESE_REMOTE` requires process environment
`RERANKER_BASE_URL` and `RERANKER_TOKEN`. Default `DISABLED`; cannot run together
with T98. The scorer reorders intact final evidence in both branches after
selection/escalation, using the original question. Errors retain the original
order and record explicit fallback diagnostics. It does not invoke another RAG
branch. Host contracts and complete token windows live in `reranking/`;
HTTP client and evidence permutation live in `retrieval/cross_encoder.py`.
See [T99 plan](../../tasks/vietnamese-reranker-improvement-plan.md); the Modal reranker host was removed
on 28/10 (T165).

Saved T99 reduced Book/Adaptive Recall@5, with zero host failures and unchanged
full coverage. Keep DISABLED; fresh confirmation was skipped by the predeclared
gate. [Results](../../docs/operations/vietnamese-reranker-20261007.md).

## T100: facet-aware legal-family packing

`BOOKRAG_SELECTION_POLICY=FACET_COVERAGE` is an experimental alternative to
the default `FUSED` selector. It uses distinct planner subquery rankings to
choose complementary complete families within the existing UTF-8 budget.
The broad original question is excluded from facets; fewer than two facets
retain FUSED ordering. Required-document reservations and optional headings
are preserved. Rank coverage is a proxy, not a legal sufficiency judgment.
The flag is incompatible with T98/T99 reranking and is validated before
provider construction. `PaperStyleRetriever.select_from_trace` is the shared
production/offline selection boundary; it accepts no gold or benchmark IDs.
Verification and promotion gates: [T100](../../tasks/facet-evidence-selection-plan.md).

Saved T100 failed the gate: Book/Adaptive @5 declined by 2.87 percentage points,
with unchanged evidence sets/full coverage. Keep FUSED; no fresh/gap retrieval
was run. [Results](../../docs/operations/facet-evidence-selection-20261007.md).

## T101: rule requirements and support groups (experimental)

`BOOKRAG_SUPPORT_MODE=REQUIREMENT_SUPPORT` enables a question-only
`RequirementPlanner` and a separate SUPPORT call in the BookRAG branch.
Default `DISABLED`; use `REMOTE_LLM_PLANNER_MAX_TOKENS=2048` and
`REMOTE_LLM_SUPPORT_MAX_TOKENS=4096` for the experiment. Hybrid/router stay
unchanged. This mode cannot run with T98/T99 reranking or T100 facet policy.
Every requirement/requested-document assessment needs an intact AND-proof
group with visible quotes and qualifications checked. A complete proof union
of at most five units is prioritized in original FUSED order; all remaining
units stay intact. Missing/invalid/oversized support retains the old order.
This still changes evidence order, but uses no relevance scores/rank proxy.
Quote checks prove provenance only, not legal entailment; citation verification
remains required. Gaps are diagnostic, not permission for a second retrieval.
Contracts/tests/gates: [T101](../../tasks/requirement-support-plan.md).

Saved A completed with a small gain (Adaptive+0.38pp@5, Book+0.96pp), CI touching
zero; six APPLIED proof unions miss gold requirements. Fresh confirmation
completed300records with32planner errors; gateFAILED. Invalid planner output
causes retrieval ERROR in runtime; the saved
ablation's unchanged-context fallback does not establish end-to-end stability.
The default stays DISABLED. No prompt/schema changes were made after scores.
[Results/audits/cleanup](../../docs/operations/requirement-support-20261007.md).
