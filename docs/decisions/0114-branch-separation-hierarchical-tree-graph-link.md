# ADR-0114: Phân vai nhánh rõ ràng — Hierarchical RAG duyệt Tree + Graph + Link; benchmark v2 theo kiểu suy luận (T163)

Trạng thái: ACCEPTED (user 23/10/2026). Thay hướng "chờ user nêu lại" của [ADR-0113](0113-best-profile-deployment-default.md)
mục 3 và trọng tâm "nhận biết phiên bản" của [ADR-0111](0111-version-aware-adaptive-bookrag.md): phiên bản trở thành một
nhóm câu (R1) trong hướng mới, không còn là luận điểm duy nhất. ADR-0113 mục 1–2 (app dùng cấu hình tốt nhất, factory
LEGACY) giữ hiệu lực tới khi nhánh mới đạt gate. Task: T163 trong `tasks/todo.md`.

## Bối cảnh

User nêu lại mục tiêu đề tài *Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng*:
LLM router đưa câu hỏi vào một trong ba nhánh, **nhánh nào làm việc của nhánh đó**:

| Nhánh | Việc | Thuật toán |
|---|---|---|
| 0 `GENERAL_LLM` | Câu ngoài quy chế đào tạo | Từ chối nhẹ nhàng |
| 1 `HYBRID_RAG` | Tra cứu đơn thuần hoặc không quá khó | Retrieval thật: BM25 + dense + RRF trên đơn vị phẳng |
| 2 `HIERARCHICAL_RAG` | Suy luận cao hơn, xuyên văn bản, chuỗi liên kết, tính toán | Tree + Graph thực thể/quan hệ + Link graph↔tree; trả thêm quan hệ (dẫn chiếu, hệ quả, điều kiện, phiên bản) hỗ trợ sinh đáp án |

Nhánh 2 trước đây gọi là BookRAG; user đổi tên thành Hierarchical RAG vì làm đúng paper BookRAG không hợp dữ liệu quy chế.
Nhánh 2 **được** dùng BM25/dense/RRF, nhưng phải phát huy Tree + Graph + Link. Phần xử lý sau retrieval (chuẩn bị prompt,
sinh, verifier, repair) dùng chung.

Bằng chứng repo hiện tại lệch mục tiêu (23/10, 0 LLM):

1. `configs/retrieval/bookrag-ranking-v1.yaml`: `graphWeight 0`, `correspondenceWeight 0` — top 5 của nhánh 2 do dense +
   BM25 + RRF quyết định, graph chỉ thêm đuôi ngoài top 24. Pilot T152: top 5 trùng Hybrid 10/15 câu.
2. `PLAN_SOLVE_V1` chỉ bật cho nhánh 2 (`ADAPTIVE_BOOKRAG_ANSWER_PROFILE`) → phần tăng điểm của nhánh 2 đến từ prompt
   sinh, trái nguyên tắc "sinh đáp án dùng chung".
3. LRG v1 có node tốt (888 concept, 1.941 rule card, audit 0,975) nhưng cạnh quy tắc–quy tắc gần như không có: 63
   `REFERS_TO`, 1 `EXCEPTION_TO`; không có hệ quả/điều kiện tiên quyết/tham số. Graph bị dùng làm tín hiệu xếp hạng cạnh
   tranh với text (PPR/Skyline, hub) nên luôn thua.
4. Benchmark 360 câu: 255 câu chỉ một văn bản; `caseType` phân theo hành vi, không theo kiểu suy luận; khoảng 6% câu cần
   chuỗi thật (T161); không có câu ngoài phạm vi để đo nhánh 0.
5. Bài học T161: dựng sẵn "chuỗi" bằng LLM trượt (L3 audit 0,767, nối 0,453); lớp L2 ontology (0,929) và L4 phiên bản
   (0,925) đạt audit.

## Quyết định

### Đã chốt bởi user (23/10)

1. Giữ ba nhánh như bảng trên; nhánh 2 tên chính thức `HIERARCHICAL_RAG` / Hierarchical RAG.
2. Deadline khoảng 20–25/11/2026.
3. Model không đổi: query-time Qwen3.5-4B qua EmpirioLabs (được bật thinking khi cần); DeepSeek V4.1 Flash
   (`deepseek-flash`, được bật reasoning/thinking cho việc khó) **chỉ** dùng xây graph và judge.
4. User tự duyệt khoảng 100 câu của benchmark mới.
5. Khóa luận báo cáo kết quả trên kiến trúc và benchmark mới; số đo T140–T161 là hồ sơ lịch sử.
6. Benchmark cũ chuyển vào archive (không xóa hẳn) khi benchmark mới đã khóa.

### Hướng triển khai (agent đề xuất 23/10, user trả lời các câu hỏi mở; điều chỉnh được trong T163)

**A. Benchmark v2** — thêm trục kiểu suy luận độc lập với `caseType`; mỗi câu có `expectedRoute`, số bước, số văn bản và
đường suy luận gold (node theo thứ tự + quan hệ) để đo path recall. Phân bố mục tiêu khoảng 350 câu:

| Nhóm | Mô tả | Nhánh kỳ vọng | Số câu |
|---|---|---|---:|
| OUT_OF_SCOPE | ngoài quy chế | GENERAL_LLM | 20 |
| CLARIFICATION / INSUFFICIENT_EVIDENCE | thiếu dữ kiện / không có căn cứ | (hành vi) | 15 + 20 |
| L1 LOOKUP | 1 khoản/điều, 1 văn bản | HYBRID_RAG | 70 |
| L2 LIGHT_REASONING | vài khoản, áp một điều kiện | HYBRID_RAG | 50 |
| R1 CROSS_DOCUMENT | so sánh/thay đổi qua 2–3 quy chế | HIERARCHICAL_RAG | 45 |
| R2 REFERENCE_EXCEPTION | dẫn chiếu, ngoại lệ | HIERARCHICAL_RAG | 30 |
| R3 MULTI_HOP_CHAIN | điều kiện → hệ quả → hệ quả (2–3 bước) | HIERARCHICAL_RAG | 35 |
| R4 CALCULATION | GPA, tín chỉ, thời hạn, quy đổi | HIERARCHICAL_RAG | 40 |
| R5 STRUCTURE_AGGREGATE | liệt kê theo chương, đếm, tổng hợp | HIERARCHICAL_RAG | 25 |

Tận dụng 360 + 45 (stress v2) + 25 (rule-chain) câu cũ bằng gán lại nhãn và kiểm lại gold; soạn mới phần thiếu (chủ yếu R2,
R3, OUT_OF_SCOPE). Split dev/held-out mới theo seed. Gold do agent soạn/rà, user duyệt khoảng 100 câu (ưu tiên câu mới và
nhóm R).

**B. Graph v3 = LRG v1 (node, GT-Link) + cạnh nguyên tử độ chính xác cao**, không dựng sẵn chuỗi:
`REFERS_TO`/`EXCEPTION_TO` (ưu tiên tất định bằng mẫu dẫn chiếu), `LEADS_TO` (hệ quả), `REQUIRES` (điều kiện tiên quyết),
`PARAMETER_OF` (ngưỡng/công thức cho câu tính toán), `CORRESPONDS_TO` phiên bản (tái dùng L4 T161 đã đạt audit), quan hệ
khái niệm L2. Tree và Link giữ nguyên. L3 T161 không tái dùng.

**C. Retriever Hierarchical duyệt đồ thị, không xếp hạng phẳng:** neo (dense/BM25 trên node graph/tree) → mặt nạ quy chế áp
dụng → duyệt cạnh theo kiểu câu (R1 phiên bản, R2 dẫn chiếu/ngoại lệ, R3 hệ quả/tiên quyết ≤ k bước, R4 gom tham số, R5 chọn
section trên Tree) → Link về Khoản/Điểm, nâng Điều cha → evidence + đồ thị con lập luận. Mỗi evidence phải ghi operator đã
đưa nó vào. Duyệt ưu tiên tất định; Qwen chỉ phân loại câu/chọn neo.

**D. Sinh đáp án dùng chung:** bỏ prompt riêng theo nhánh; nếu dùng Plan-and-Solve thì gate theo kiểu câu, như nhau cho cả
hai nhánh. Nhánh 2 chỉ khác ở dữ liệu đầu vào (khối quan hệ của đồ thị con).

**E. Đánh giá:** các arm Hybrid-only, Hierarchical-only, Adaptive (router), Oracle-router; báo cáo theo từng nhóm. Kỳ vọng và
được chấp nhận báo cáo trung thực: Hierarchical-only có thể thua Hybrid ở L1/L2 — đó là lý do cần router.

### Envelope live — ĐÃ DUYỆT (user 23/10/2026)

| Việc | Model | Trần | Bước |
|---|---|---:|---|
| Xây cạnh Graph v3 `LEADS_TO`/`REQUIRES`/`PARAMETER_OF` (pilot + đủ + retry) | DeepSeek `deepseek-flash`, thinking high | 1.500 call | T163B |
| Judge đáp án + audit mù | DeepSeek `deepseek-flash` | 1.500 call | T163D |
| Router/planner/sinh/verifier dev + held-out | Qwen3.5-4B | 6.000 call | T163D |

Không chuyển ngân sách dư giữa các dòng; không reset bộ đếm.

### Cổng chất lượng Graph v3 (G-graph) — ĐÃ DUYỆT (user 23/10/2026), chốt trước khi dựng

Đo trên **dev** của benchmark v2 (`edu-law-benchmark-v2-split-v1.json`), không dùng held-out; đường suy luận gold soạn độc
lập với graph.

| Tiêu chí | Ngưỡng |
|---|---:|
| Độ chính xác cạnh dẫn chiếu/ngoại lệ tất định (audit mẫu) | ≥ 0,95 |
| Độ chính xác cạnh do DeepSeek dựng (audit mẫu) | ≥ 0,90 |
| Bước `REFERS_TO`/`EXCEPTION_TO` của câu R2 dev được graph nối | ≥ 0,90 |
| Bước chuỗi/tính toán của câu R3, R4 dev nối được trong ≤ 2 cạnh graph | ≥ 0,60 |
| Bước `CORRESPONDS_TO` của câu R1 dev được graph nối | ≥ 0,85 |

Trượt: tối đa 2 lần dựng lại; vẫn trượt thì dừng và báo user, không hạ ngưỡng.

**Cách đo (agent chốt 23/10, trước mọi call model; code `eval_harness/t163_graph_gate.py`):** một bước gold "được nối" khi
Graph v3 có đường đơn giữa hai đầu, trong đó mỗi đầu được neo vào node gold, cây con của nó hoặc tổ tiên pháp lý
(Điểm ↔ Khoản ↔ Điều), và điểm cuối phải khác điểm đầu (không tính đường vòng sang văn bản khác rồi quay lại cùng
Điều). R2: bước `REFERS_TO`/`EXCEPTION_TO`, 1 cạnh thuộc hai loại đó. R1: bước `CORRESPONDS_TO`, 1 cạnh `CORRESPONDS_TO`.
R3/R4: mọi bước khác `SAME_PARENT`, ≤ 2 cạnh loại bất kỳ; quan hệ cây không tính là cạnh. Receipt kèm tỷ lệ ngẫu nhiên
(nguồn bước ghép với đích của bước thuộc câu khác cùng nhóm, cùng văn bản) để graph dày không qua cổng nhờ nối tràn.
Audit: toàn bộ cạnh dẫn chiếu tất định; cạnh model lấy mẫu theo seed, tối đa 15 mỗi nhãn. Cạnh model dùng thêm nhãn
`EXCEPTION_TO` trong cùng call (không thêm call). Nền 0 LLM (dẫn chiếu tất định 95 cạnh + L4 1.044 cạnh): R2 18/19 =
0,947, R1 35/36 = 0,972, R3/R4 3/35 = 0,086; tỷ lệ ngẫu nhiên 0,042 / 0 / 0.

## Hệ quả

- Hướng Version-Aware (ADR-0111) và Rule-Chain (ADR-0112) là lịch sử; tư liệu L2/L4 được tái dùng có kiểm.
- Runtime mặc định không đổi tới khi nhánh mới đạt gate; profile mới đặt sau cờ, OFF.
- Benchmark mới đổi consumer của harness (`caseType` có giá trị `OUT_OF_SCOPE`, khối `reasoning`): cần test hợp đồng.
- Quay về: giữ cấu hình ADR-0113; bundle/graph cũ không bị sửa.

## Kết quả T163B (24/10/2026)

Graph v3 đạt G-graph sau 2 lần dựng lại (trong giới hạn 2). Vòng 1: audit model 0,867 trượt (đích sai Khoản, nối tắt,
sai phạm vi). Vòng 2: thêm bước kiểm cạnh với toàn văn Điều đích → R3/R4 0,543 trượt vì định nghĩa nhãn của prompt chặt
hơn taxonomy. Vòng 3: định nghĩa nhãn theo nguyên văn taxonomy §3 → R2 1,0 / R1 0,972 / R3–R4 0,80 (ngẫu nhiên 0,233),
audit dẫn chiếu 92/92 (kế thừa vòng 1), model 56/60 = 0,933 (agent được user ủy quyền, không phải người duyệt độc lập).
Release `legal-rule-graph-v3-20261024` (1.753 cạnh, bỏ 4 cạnh audit sai, cổng đo lại vẫn đạt). Dùng 439/1.500 call
DeepSeek (+1 call không vào ledger do sự cố đã ghi). Giới hạn: LEADS_TO 13/15 trong mẫu; các cạnh nối kỷ luật phòng thi
→ hạ hạng tốt nghiệp chưa có căn cứ phạm vi (pilot-572 vẫn GOLD_UNRESOLVED) và đã bị bỏ khỏi release.

## Kết quả T163C (24/10/2026, đang làm; mọi profile OFF)

Đã có sau cờ (0 LLM khi test): `ADAPTIVE_BOOKRAG_PROFILE=GRAPH_V3_WALK` (neo text + GT-Link + section, duyệt cạnh Graph v3
theo intent của planner v3), khối quan hệ Graph v3 cho prompt sinh (`GRAPH_V3_MAP_V1` / `GRAPH_V3_MAP_PLAN_V1`), router
`V7` (Qwen phân loại kiểu suy luận, route suy ra tất định). Mặc định app (ADR-0113) không đổi.

Chẩn đoán C5 (dev v2, 145 câu có evidence, intent lấy từ nhãn gold — **không phải điểm hệ thống**, chưa có planner/section
thật; receipt `tmp/t163/walk/c5-dev-oracle-intent-budgets.json`). Recall node gold theo ngân sách context:

| Arm | 6 KB | 12 KB | 18 KB | 36 KB (engine) |
|---|---:|---:|---:|---:|
| Neo text (không bước quan hệ) | 0,867 | 0,925 | 0,945 | 0,961 |
| Toán tử quan hệ LRG v1 (BOOKINDEX_V3) | 0,864 | 0,928 | 0,947 | 0,964 |
| Duyệt Graph v3 theo intent | 0,831 | 0,922 | 0,947 | 0,964 |

Ở 36 KB neo text đã phủ đủ gold của L1/L2/R3/R4 (1,0); R2 0,979 cả ba arm; duyệt chỉ thêm ở R1 (0,967 → 0,978, như LRG
v1); R5 0,787 vì chưa có Select_by_Section. Duyệt thêm 404 unit, 10 unit là gold; ở 6 KB các unit chuỗi APPLY đẩy gold
ra ngoài (R4 0,957 → 0,766). Nhận định: trên dev, giá trị đo được của Graph v3 không nằm ở việc tìm thêm căn cứ (text đã
tìm được) mà phải được kiểm ở khâu sinh/kiểm (khối quan hệ nối các bước) trong T163D; giữ ngân sách 36 KB, không thu nhỏ
context cho nhánh này khi chưa đo.

## Kết quả T163D dev (24/10/2026; held-out chưa chạy)

| Arm (dev 173 câu, strict trên 145 câu có căn cứ, lỗi = 0) | L1 | L2 | R1 | R2 | R3 | R4 | R5 | Tất cả |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hybrid-only (a) | 1,00 | 0,88 | 0,77 | 0,80 | 0,50 | 0,55 | 0,25 | 0,745 |
| Hybrid-only (b) | 1,00 | 0,88 | 0,73 | 0,93 | 0,44 | 0,50 | 0,25 | 0,738 |
| Hierarchical-only (a) | 0,91 | 0,96 | 0,73 | 0,87 | 0,69 | 0,80 | 0,50 | 0,814 |
| Hierarchical-only (b) | 0,91 | 0,92 | 0,64 | 0,87 | 0,69 | 0,85 | 0,67 | 0,814 |
| Adaptive router V7 (a) | 1,00 | 0,92 | 0,73 | 0,80 | 0,44 | 0,70 | 0,42 | 0,772 |
| Adaptive router V7 (b) | 1,00 | 0,88 | 0,64 | 0,80 | 0,44 | 0,75 | 0,58 | 0,772 |
| Oracle-router (a) | 1,00 | 0,88 | 0,73 | 0,87 | 0,69 | 0,80 | 0,50 | 0,821 |
| Oracle-router (b) | 1,00 | 0,88 | 0,64 | 0,87 | 0,69 | 0,85 | 0,67 | 0,828 |
| Hierarchical trước sửa planner (hồ sơ) | 0,83 | 0,84 | 0,73 | 0,67 | 0,44 | 0,50 | 0,50 | 0,683 |

(a) = Plan-and-Solve OFF; (b) = bật cho câu router V7 gán R1–R5 ở cả hai nhánh. PS theo cặp trên 62 câu R: Hybrid
thắng 3 / thua 4, Hierarchical thắng 5 / thua 5 — không có hiệu ứng ròng. Router V7: đúng nhánh 0,774 (120/155), đúng kiểu
0,509; lỗi chính là câu R bị gán L1/L2 (đi Hybrid). Hành vi: OOS 10/10 mọi arm; CLARIFICATION 0–1/8, INSUFFICIENT 1–3/10
(pipeline dùng chung; một phần do `documentCoverage` mâu thuẫn với section → ERROR). Đã dùng dev 1.996/3.600 Qwen,
515/850 judge (gồm 6 + 2 của lần chạy void). Report `tmp/t163/d/dev/report-dev.json`. Adaptive ghép từ hàng ép nhánh,
escalation xấp xỉ (xem harness).
Planner v3 ban đầu cắt cụt 31/173 plan (schema `json_schema strict` ép thứ tự khóa khác mẫu prompt → model sinh khoảng
trắng tới trần token); user chọn sửa thứ tự khóa + fallback tất định theo kiểu câu router V7, sau sửa 163/163 plan bình
thường, 0 lần fallback. Số đo dev chỉ dùng để chọn cấu hình; kết quả báo cáo là held-out.
