# ADR-0111: Version-Aware Adaptive RAG — V-BookRAG, đổi trọng tâm luận điểm, thí nghiệm E1–E4 (T159)

Trạng thái: ACCEPTED hướng và trọng tâm luận điểm (user chốt ngày 20/10/2026). Code offline được phép; **mọi lượt
chạy live (Qwen/judge) cần user duyệt envelope ở mục 9 trước khi gọi**. Default runtime không đổi tới khi có gate và
quyết định promote của user. Kế thừa [ADR-0109](0109-bookindex-v3-paper-bookrag.md) (BookIndex v3, LRG v1, GT-Link) và
[ADR-0110](0110-official-bookrag-comparison.md) (chạy code BookRAG gốc). Task: T159 trong [todo](../../tasks/todo.md).

## Bối cảnh

1. **Graph thực thể gần như không đóng góp** vào chất lượng trên corpus 3 quy chế: T144 (trọng số graph tối ưu = 0 trong
   top 5), T145 A1, T150 (rule card), T157 (Skyline trên PPR LRG làm giảm R@5; Map/Reduce + rule card +0,008 strict).
   Text retrieval + Plan-and-Solve + thinking DEEP đã gần trần (gold-300 dev R@5 0,95). Tree có ích ở câu cấu trúc
   (STRUCTURE R@5 0,28 → 0,70 khi planner chạy ổn).
2. **BookRAG gốc không xử lý được corpus đa phiên bản** (user nêu 20/10, đã kiểm trên paper, code và số đo):
   - Paper: Gradient ER *"operating on a single document (clean ER)"*; BookRAG giả định một cuốn sách.
   - Code `D:\BookRAG` (commit `5ddf9eb`): không có khái niệm phiên bản/hiệu lực; ER gộp entity theo (tên, TYPE), nên
     khái niệm của 2010/2014/2022 thành một entity và GT-Link trỏ cả ba phiên bản; evidence chỉ có `Type/Page/Content`.
   - T158 (`OFFICIAL_GV2`, 50 câu): câu con "theo Quy chế X" chỉ 37% node đúng văn bản X; kết luận 0,34 (gốc) vs 0,90
     (nhánh mình); nhóm so sánh 0,06 vs 0,88; pilot-059/063 có đủ căn cứ nhưng kết luận "không thay đổi".
3. **Hai lớp phân loại chồng nhau**: router Adaptive giao câu suy luận/xuyên văn bản cho BookRAG, rồi planner BookRAG
   lại phân loại độ phức tạp (`simple/complex/global`). T158: planner gốc xếp 50/50 câu `complex`; T157: planner v3 có
   thinking lỗi 17/155 câu (11%). Hai bộ phân loại LLM nối tiếp cộng dồn lỗi và độ trễ.
4. **Hệ của mình đã có phần lớn thành phần nhận biết phiên bản** nhưng chưa được hình thức hóa hay đo riêng:
   cây theo văn bản; `question_scope.py` (số quyết định / năm quy chế / khóa QH / năm tuyển sinh → quy chế); clarification
   khi chưa rõ quy chế áp dụng; nhãn văn bản trong evidence và citation; Hybrid xếp hạng riêng từng quy chế rồi xen kẽ
   (`FamilyHybridRetriever.rank`); LRG `CORRESPONDS_TO` 571 cặp có `changeType`. **Khoảng trống đo được:** nhánh BookRAG
   lọc phạm vi theo **hợp** các quy chế của cả câu hỏi (`PaperStyleRetriever.query_scope`), không theo từng câu con; PPR
   chạy trên toàn đồ thị rồi mới lọc.
5. Benchmark 360 câu (`0f00dd14…`): 158 câu nêu một quy chế, 82 câu nêu 2–3 quy chế, 112 câu chỉ nêu khóa/năm tuyển sinh,
   8 câu không có. Căn cứ gold của mọi câu nêu quy chế đều nằm trong các quy chế được nêu (kiểm 20/10, 0 ngoại lệ).

## Quyết định

### 1. Trọng tâm luận điểm (user chốt 20/10)

Câu hỏi nghiên cứu chính đổi từ *"Tree + Graph giúp RAG trả lời quy chế tốt hơn không?"* sang *"Vì sao RAG có cấu trúc
(BookRAG) thất bại trên văn bản pháp quy nhiều phiên bản, và cần những thành phần nào để đúng?"*. Tên đề tài đã xác nhận
(RAG thích ứng) không đổi. Đóng góp dự kiến:

- **C1** — chỉ ra và đo hiện tượng rò rỉ phiên bản (version leakage) của BookRAG gốc, kèm cơ chế gây lỗi.
- **C2** — V-BookRAG: hình thức hóa BookIndex có phiên bản, phép chiếu GT-Link có mặt nạ phiên bản, router và planner
  quyết định trên hai trục khác nhau; tích hợp trong Adaptive (Hybrid / V-BookRAG / Clarification / `GENERAL_LLM`).
- **C3** — đánh giá có kiểm soát: chỉ số rò rỉ phiên bản, thang ablation, kết luận trung thực về đóng góp của từng thành
  phần (kể cả kết quả âm của graph thực thể).

Tên gọi: toàn hệ là **Version-Aware Adaptive RAG**; nhánh `HIERARCHICAL_RAG` là **V-BookRAG**. User có thể đổi tên mà
không cần ADR mới.

### 2. Mô hình hình thức

- **BookIndex có phiên bản** `B_V = (T_V, G, M, E_diff)`:
  - `T_V = {T_v}`: cây trích dẫn hiện hành theo từng quy chế `v ∈ {2010, 2014, 2022}`; mỗi node có `ver(n)`.
  - `G`: Legal Rule Graph v1 (`legal-rule-graph-v1-20261018`). Khái niệm **dùng chung** giữa các phiên bản, không tách.
  - `M`: GT-Link khái niệm → node cây (dựng tất định từ rule card như ADR-0109).
  - `E_diff`: cạnh `CORRESPONDS_TO` giữa các phiên bản, có `changeType`.
- **Bộ xác định phiên bản** `R(q, ctx) → (V_q, mode)`, `mode ∈ {APPLY, COMPARE, UNRESOLVED}`. Dùng lại luật tất định
  của `question_scope.py`; `UNRESOLVED` đi theo clarification hiện có. Không đọc gold.
- **Gắn phiên bản cho câu con**: `V_s` = các quy chế được nêu trong câu con `s` nếu có, ngược lại `V_s = V_q`.
- **Phép chiếu có mặt nạ** `M_V(e | V_s) = { n ∈ M(e) : ver(n) ∈ V_s }`. Áp cho Select_by_Entity, danh sách mục của
  Select_by_Section, tập ứng viên text, và đồ thị con của Graph_Reasoning (đồ thị cảm sinh trên node thuộc `V_s` cộng các
  node khái niệm, nên cạnh `CORRESPONDS_TO` không kéo điểm sang phiên bản khác).
- **Nhãn phiên bản**: mọi evidence đưa vào bộ sinh mang nhãn quy chế (số quyết định, năm) và vị trí.
- **Ghép cặp E_diff (COMPARE)**: với node đã lấy của phiên bản `v`, thêm node tương ứng ở `v' ∈ V_q` qua `E_diff`, gắn nhãn
  phiên bản và `changeType`, đặt sau evidence gốc; bộ sinh nhận bảng cặp. Đơn vị thêm vào không đẩy căn cứ trực tiếp ra
  khỏi top 5 (bài học T153B), trừ ngoại lệ đã đo ở T153B: một quy chế được hỏi chưa có đơn vị nào trong cửa sổ top 5
  thì node tương ứng lấp ô cuối của cửa sổ (`align_versions`, dùng lại nguyên trong hệ của mình).

Nhận định cốt lõi để kiểm: gộp entity xuyên phiên bản **không phải** lỗi (khái niệm dùng chung giúp ghép phiên bản); lỗi
nằm ở chiếu về cây **không có mặt nạ** và evidence **không có nhãn**.

### 3. Vai của graph và mapping

Graph đổi vai từ **tín hiệu xếp hạng** sang **ràng buộc cấu trúc**: `M_V` quyết định node nào được phép dùng; `E_diff` ghép
cặp cho câu so sánh/thay đổi; `REFERS_TO`/`EXCEPTION_TO` đi theo dẫn chiếu/ngoại lệ (đã có ở ADR-0109). PPR trong xếp
hạng top 5 không được tối ưu thêm; ablation `w/o Graph_Reasoning` được báo cáo trung thực.

### 4. Router và planner trên hai trục

- Router (lớp ngoài) quyết định **ở đâu và có trả lời không**: ngoài phạm vi, clarification, Hybrid hay V-BookRAG, và
  `(V_q, mode)`.
- Planner (lớp trong) quyết định **làm thế nào**: chuỗi toán tử; không tự phân loại lại độ phức tạp.
- Hai phương án được đo ở E4: `DERIVED_V1` (category suy tất định từ route + `mode`; COMPARE sinh câu con theo từng
  phiên bản; planner LLM chỉ còn tách câu con/entity khi cần) và `UNIFIED_V1` (một call trả route + `mode` + câu con +
  entity, thay router + planner). Mốc: router V4 + planner hiện hành.

### 5. Chỉ số mới (E1, 0 LLM)

Tập phiên bản áp dụng theo gold `A(q)`: các năm trong `applicability.requestedRegulationYears` nếu khác rỗng, ngược lại
các văn bản của căn cứ gold. Câu không có căn cứ (INSUFFICIENT_EVIDENCE, CLARIFICATION) không tính. Chỉ dùng để chấm.

- **VLR@5 / VLR_ctx**: tỉ lệ đơn vị trong top 5 / toàn ngữ cảnh đưa vào sinh thuộc văn bản ngoài `A(q)`.
- **VLR_cite**: tỉ lệ citation của đáp án thuộc văn bản ngoài `A(q)` (chỉ nhánh có citation có cấu trúc).
- **Subquery Version Purity (SVP)**: với câu con nêu đúng một quy chế, tỉ lệ đơn vị của câu con đó thuộc quy chế ấy.
- **Applicability Resolution Accuracy (ARA)**: `V_q` của `R` khớp `A(q)` (khớp đúng / thừa / thiếu / UNRESOLVED).
- Báo cáo theo nhóm: một quy chế được nêu, nhiều quy chế, chỉ nêu khóa/năm tuyển sinh. Đơn vị được thêm có chủ đích qua
  `E_diff` (gắn nguồn gốc) báo cáo tách riêng, không tính là rò rỉ trong SVP.

### 6. Thí nghiệm

Chỉ dev, trừ khi ghi rõ. Luật đọc kết quả ghi trước khi đo. Không đổi gold, scorer, judge (`7025b82b…`), split T140.

- **E1 — đo rò rỉ trên dữ liệu đã lưu (0 LLM).** Tính các chỉ số mục 5 trên receipt đã có: Adaptive cấu hình tốt nhất
  (T151 dev/held-out, T157 Gate A), BookRAG ép buộc (T157 Gate R), Hybrid (T141), code gốc (T158). Kiểm ARA của `R` trên
  360 câu. Inventory receipt và hash ghi trong freeze E1. Chỉ báo cáo, không gate.
- **E2 — thang bổ sung trên code BookRAG gốc** (cùng 50 câu T158, seed 20261020; graph LRG v1 vì `E_diff` có `changeType`
  nằm ở LRG). Mỗi bậc thêm đúng một thành phần, thuật toán gốc giữ nguyên, thay đổi chỉ ở biên adapter:
  - Bậc 0 `OFFICIAL_LRG`: hoàn tất 37 câu còn lại trên freeze `run-v2` **trước khi đổi code harness**.
  - Bậc 1 `OFFICIAL_LRG_LABELED`: nội dung node có nhãn `[Quy chế <năm> – <số QĐ>]` + vị trí.
  - Bậc 2 `OFFICIAL_LRG_VMASK`: + mặt nạ theo câu con (lọc node liên kết, mục ứng viên, phạm vi đồ thị con).
  - Bậc 3 `OFFICIAL_LRG_VMASK_EDIFF`: + ghép cặp `E_diff` cho câu có `|V_q| ≥ 2`.
  - Chỉ số: kết luận (judge), VLR, SVP, quote recall; **tỉ lệ lấp khoảng cách** = (bậc − bậc 0)/(nhánh mình − bậc 0).
  - Luật đọc: một bậc "có đóng góp" nếu nhóm so sánh (17 câu) tăng ≥ 0,10 điểm kết luận và thắng > thua so với bậc
    trước; SVP bậc 2 ≥ 0,95. N nhỏ: báo cáo kèm sign test, không tuyên bố ý nghĩa thống kê nếu không đạt.
- **E3 — ablation và bổ sung trên hệ của mình** (Adaptive V4 + `GRAPH_PRIOR_V1` + `PLAN_SOLVE_V1` + thinking DEEP; dòng mốc
  đã lưu, router/planner phát lại journal khi request trùng):
  - Bỏ bớt (mong đợi giảm, chỉ báo cáo): `NO_DOC_FILTER` (bỏ lọc/phân phạm vi theo quy chế ở cả Hybrid và BookRAG),
    `NO_APPLICABILITY` (retrieval không thu hẹp theo quy chế suy từ khóa/năm tuyển sinh; clarification giữ nguyên) —
    đo trên các câu nhạy phiên bản. (`NO_DOC_LABEL` đã bỏ ngày 21/10, xem mục 10.)
  - Thêm (ứng viên, OFF): `SUBQUERY_V1` (mặt nạ theo câu con trong nhánh BookRAG, cả profile `PAPER_V1` và `BOOKINDEX_V3`
    qua một module dùng chung) và `SUBQUERY_V1 + EDIFF_PAIRS_V1`.
  - Gate cho ứng viên (dev, đầu-cuối): strict nhóm so sánh (SYNTHESIS_COMPARISON ∪ stress CHANGE dev) ≥ mốc + 0,03 và
    thắng > thua; strict toàn dev không giảm quá 0,01; DIRECT và câu hành vi không giảm; verifier FAIL ≤ mốc + 2; lỗi
    provider ≤ mốc + 2; VLR_ctx không tăng.
- **E4 — router/planner hai trục**: `DERIVED_V1` và `UNIFIED_V1` so với mốc trên 171 câu dev.
  - Chỉ số: số call LLM/câu, tỉ lệ lỗi planner/router (sai schema, timeout), độ trễ, strict, route khớp mốc.
  - Gate (không kém hơn): strict toàn dev ≥ mốc − 0,01; nhóm mục tiêu ≥ mốc − 0,01; DIRECT và hành vi không giảm; và
    (call LLM/câu giảm ≥ 20% **hoặc** lỗi planner/router giảm ≥ 50%).
- **Held-out** (chỉ khi một ứng viên E3/E4 đạt gate dev): một lần, cùng tiêu chí. Đây là lần dùng thứ 5 của 159 câu
  held-out gốc và lần thứ 3 của 30 câu held-out mới; ghi rõ trong báo cáo.

### 7. Ownership code (không sao chép logic)

- `rag_engine`: module dùng chung `VersionPlan`/`resolve_version_plan` (bọc `question_scope`, thêm gắn phiên bản cho câu
  con) là nguồn duy nhất cho `R` và `V_s`; được dùng bởi `PaperStyleRetriever`, `BookIndexOperators`, phương án E4 và
  adapter E2. Ablation E3 là tham số cấu hình (mặc định tắt), không phải nhánh code song song.
- `eval_harness`: chỉ số rò rỉ là hàm thuần trong module riêng; harness E1–E4 chỉ gọi API công khai. Adapter E2 mở rộng
  `bookrag_official_index`/`bookrag_official_runtime` ở biên (bọc phương thức trên instance), không sửa file của checkout.

### 8. Profile và đường quay về

Tất cả OFF mặc định: `ADAPTIVE_BOOKRAG_VERSION_SCOPE=QUESTION` (hiện hành) | `SUBQUERY_V1`;
`ADAPTIVE_BOOKRAG_EDIFF=OFF` | `EDIFF_PAIRS_V1`; `ADAPTIVE_PLAN_PROFILE=PLANNER_V1` (hiện hành) | `DERIVED_V1` |
`UNIFIED_V1`. Ablation E3 chỉ đặt được qua cấu hình harness. Cấu hình tốt nhất và đường quay về: V4 + `GRAPH_PRIOR_V1` +
`PLAN_SOLVE_V1` + thinking DEEP. Promote chỉ khi đạt held-out và do user quyết định.

### 9. Envelope (user duyệt cả bảng ngày 21/10/2026)

Duyệt 21/10 cho E1–E4. Held-out vẫn có điều kiện: chỉ chạy khi một ứng viên đạt gate dev, trong cap dưới đây.

| Bước | Qwen | Judge | Ghi chú |
|---|---:|---:|---|
| E1 | 0 | 0 | Offline |
| E2 bậc 0 (37 câu còn lại) | ≤ 500 | ≤ 50 | Envelope T158 `OFFICIAL_LRG` ≤ 1.000 còn hiệu lực về số, cần user xác nhận chạy tiếp |
| E2 bậc 1–3 | ≤ 2.100 (≤ 700/bậc) | ≤ 160 | Planner/entity phát lại journal khi prompt trùng |
| E3 (5 arm) | ≤ 2.000 | ≤ 600 | Câu không đổi input dùng lại điểm judge (ADR-0055) |
| E4 (2 arm) | ≤ 1.400 | ≤ 400 | |
| Held-out (có điều kiện) | ≤ 1.200 | ≤ 300 | Chỉ khi có ứng viên đạt gate dev |

Dừng: hết cap; lỗi cấu hình/auth; 5 lỗi transport liên tiếp; mỗi câu ≤ 60 call (vượt → ERROR). ERROR = 0 điểm, không retry
cả câu, không chuyển budget dư giữa bước.

### 10. Quyết định bổ sung của user (21/10/2026)

- **Sửa bug runtime "vào trường năm X"** (phát hiện ở E1): regex năm tuyển sinh của `question_scope` nhận thêm cụm "vào
  trường". Đây là thay đổi default runtime đã được duyệt. pilot-204/pilot-210 (held-out) được ghi là đã bị chạm trong
  phát triển; mọi câu có kết quả đổi do sửa này phải được chạy lại ở mốc của thí nghiệm nào dùng chúng.
- **mypy:** `python_version` trong `[tool.mypy]` nâng lên `3.12` (stub numpy 2.4.6 dùng cú pháp 3.12).
- **Bỏ arm `NO_DOC_LABEL` khỏi E3:** danh tính quy chế nằm cả trong `documentId`, `nodeId`/`citableSources` mà mô hình
  dùng để trích dẫn, nên bỏ nhãn sẽ lẫn lỗi định dạng trích dẫn. Tác dụng của nhãn được đo bằng bậc 1 `LABELED` của E2.
  E3 còn 4 arm: `NO_DOC_FILTER`, `NO_APPLICABILITY`, `SUBQUERY_V1`, `SUBQUERY_V1 + EDIFF_PAIRS_V1`; envelope E3 giữ
  nguyên cap (≤ 2.000 Qwen / ≤ 600 judge), không chuyển phần dư sang bước khác.

## Hệ quả

- **Không đổi:** corpus, Tree, LRG release, embedding, gold, scorer, judge, split, Hybrid, router V4, các profile cũ.
  Default runtime chỉ đổi đúng một điểm đã duyệt ở mục 10.
- **Kế hoạch thời gian** (khoảng 1 tháng, tới ~20/11/2026): E1 + code E2 (21–23/10) → E2 live (24–27/10) → E3 (28/10–04/11)
  → E4 (05–10/11) → held-out có điều kiện, báo cáo tổng hợp và tư liệu khóa luận (11–20/11).
- **Rủi ro:** N nhỏ ở E2 (17 câu so sánh); hệ của mình đã có phần lớn thành phần phiên bản nên E3 "thêm" có thể không
  tăng — khi đó kết quả ablation "bỏ bớt" là bằng chứng chính cho C3; held-out đã dùng nhiều lần; gold do agent soạn, chưa
  có chuyên gia pháp lý duyệt; reranker 0.6B và Qwen 4B ở E2 lệch config gốc (ghi rõ như ADR-0110).
- Mục "Hướng có thể làm tiếp" của T157 và bước T158D–F được thay bằng T159 (xem todo).

## Kết quả E1–E3 (20–21/10/2026)

- **E1** ([báo cáo](../operations/t159-e1-version-leakage-20261020.md), 0 LLM): BookRAG gốc VLR@5 0,42 (64% câu rò);
  paper-style rò 59% câu chỉ nêu khóa; Adaptive tốt nhất 2/309 câu (bug "vào trường năm X", đã sửa theo mục 10).
- **E2** ([báo cáo](../operations/t159-e2-official-ladder-20261021.md), 50 câu): kết luận bậc 0 → 3: 0,48 → 0,54 → 0,44 →
  0,50 (nhánh mình 0,90); mặt nạ đưa VLR về 0 và độ thuần câu con về 1,00 nhưng không tăng điểm; nhãn giúp nhóm so sánh
  0,18 → 0,35; không cặp bậc nào có ý nghĩa thống kê. Nhận biết phiên bản là điều kiện cần nhưng không đủ.
- **E3** ([báo cáo](../operations/t159-e3-version-ablation-20261021.md), dev): `NO_DOC_FILTER` strict 0,868 → 0,822 (thắng
  4/thua 10), VLR@5 0 → 0,58; `NO_APPLICABILITY` VLR@5 0 → 0,63 nhưng strict không đổi; `SUBQUERY_V1` và
  `SUBQUERY_EDIFF` trượt gate (EDIFF: nhóm mục tiêu +0,042 nhưng 4 câu hành vi lỗi `INVALID_JSON`) → giữ OFF, không
  held-out.
- **E4** ([báo cáo](../operations/t159-e4-router-planner-20261021.md), dev): `DERIVED_V1` trượt (strict dev −0,012, call
  +4,7%, planner không bỏ được lần nào vì router V4 đã gửi tra cứu trực tiếp sang Hybrid); `UNIFIED_V1` giữ chất lượng
  (strict dev bằng mốc, thắng 7/thua 7), call trước bước sinh 1,63 → 1,00 nhưng tổng call chỉ −14,6% < 20% → trượt. Cả hai
  OFF; không held-out (T159F không kích hoạt).
