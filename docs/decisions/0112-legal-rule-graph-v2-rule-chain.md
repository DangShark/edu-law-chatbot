# ADR-0112: Legal Rule Graph v2 và Rule-Chain BookIndex — graph dựng chuỗi lập luận, không xếp hạng (T161)

Trạng thái: ACCEPTED (user chốt hướng 22/10/2026; **duyệt envelope mục 9 và bộ nhãn hai trục ngày 22/10**). Mọi
profile mới OFF mặc định tới gate. Bộ câu chuỗi T161B phải được kiểm lại độ chính xác/logic trước khi dùng (user 22/10). Kế thừa
[ADR-0104](0104-legal-rule-graph-v1.md) (LRG v1), [ADR-0109](0109-bookindex-v3-paper-bookrag.md),
[ADR-0111](0111-version-aware-adaptive-bookrag.md). Task: T161 trong [todo](../../tasks/todo.md).

## Bối cảnh

1. **Graph và mapping không đóng góp trong nhánh HIERARCHICAL_RAG hiện tại.** Cấu hình tốt nhất đặt `graphWeight: 0.0`,
   `correspondenceWeight: 0.0`; thứ tự ngữ cảnh do dense + BM25 + RRF trên family quyết định — giống Hybrid `FAMILY_V1`.
   Nguyên nhân thiết kế: graph được dùng như **tín hiệu xếp hạng cạnh tranh với text** (S_T + S_G, Skyline) trong khi text đã
   đưa căn cứ vào ngữ cảnh ở 99,4% câu dev BookRAG. Lỗi còn lại chủ yếu là "đủ căn cứ nhưng kết luận sai" (5/9).
2. **LRG v1 không được xây cho việc nối chuỗi** (đo 22/10, 0 LLM):
   - Không có cạnh quy tắc → quy tắc. Suy cạnh "hệ quả(A) ∩ điều kiện(B)" từ thẻ quy tắc: 828/1.941 quy tắc không nối đi đâu;
     **chỉ 36% (60/169) nhóm căn cứ gold** (cùng câu, cùng quy chế, ≥ 2 đơn vị) nối được trong 2 bước; 18 nhóm có đơn vị
     không có thẻ quy tắc.
   - Khái niệm phẳng: 793 khái niệm, không quan hệ cha-con; 475 cặp nhãn lồng nhau không được nối (ví dụ "học lại" và
     "đăng ký học lại" tách rời nên chuỗi "điểm F ⇒ học lại ⇒ hạ hạng" của 2022 Đ21.4.a → Đ47.7 bị đứt).
   - Lớp phiên bản: xem [T161A](../operations/t161-version-taxonomy-20261022.md) — mức Điều UNCHANGED cho 37/42 cặp
     2014–2022 kể cả cặp đổi thực chất; 0 nhãn ADDED/REMOVED dù 86 + 21 Khoản không cặp; không có mức Điểm; nhãn nhị phân
     không tách "cùng nghĩa khác chữ" với "đổi ngắn nhưng thực chất".
3. Lớp đã tốt và giữ: thẻ quy tắc phủ 98% Khoản, 97% Điểm, audit 0,975; phát hiện thay đổi lớn ở mức Khoản khớp T160.
4. User cung cấp DeepSeek V4.1 Flash qua API chính thức platform.deepseek.com — tên model API `deepseek-flash`, chính là
   provider đã cấu hình (`.env.example`) để dựng LRG v1 và làm judge.

## Quyết định

### 1. LRG v2 = LRG v1 + ba lớp (không xây lại từ đầu)

| Lớp | Nội dung | Ghi chú |
|---|---|---|
| L0 Tree | Citation tree serving, giữ nguyên (`treeSha256` `fd8e0d00…`) | — |
| L1 Rule cards | Giữ thẻ quy tắc v1; chỉ bù đơn vị còn thiếu thẻ khi một lớp mới cần | Không sửa thẻ đã audit |
| **L2 Ontology khái niệm** | `SYNONYM` (cùng khái niệm, khác từ, gồm xuyên phiên bản), `BROADER/NARROWER` (loại–con), `RELATED_PROCESS` (ví dụ "đăng ký học lại" → "học lại"); bản đồ `TERM_EQUIVALENT` dùng chung với L4 | Có kiểu, có trích dẫn định nghĩa/ngữ cảnh khi có |
| **L3 Chuỗi quy tắc** (trong cùng quy chế, có hướng) | `TRIGGERS` (hệ quả/nghĩa vụ của A thỏa điều kiện của B), `EXCEPTION_OF`, `REQUIRES` (A chỉ áp dụng khi B), `DEFINES` (A định nghĩa khái niệm B dùng), cùng `REFERS_TO` v1 | Mỗi cạnh có câu trích dẫn hai đầu chứng minh mắt nối |
| **L4 Phiên bản** | Bộ nhãn hai trục của [T161A](../operations/t161-version-taxonomy-20261022.md): trục S (`SAME_SLOT`, `RENUMBERED`, `MOVED`, `SPLIT`, `MERGED`, `ADDED`, `REMOVED`, `DELEGATED`) × trục N (`IDENTICAL`, `REWORDED{lý do}`, `AMENDED{aspect, direction, trước/sau}`, `UNCERTAIN`) | Mức Khoản và Điểm; nhãn Điều tổng hợp tất định từ con |

Mọi record mới đi qua quy trình của v1: ứng viên sinh tất định → DeepSeek điền cấu trúc → validator tất định (trích dẫn là
chuỗi con của `normalizedText`, offset và số liệu khớp, ID tồn tại trong cây, nhãn thuộc enum) → record không qua bị loại,
không sửa tay → audit mẫu → release bất biến `legal-rule-graph-v2-<ngày>` với manifest hash. v1 giữ nguyên cho mọi profile
cũ và làm đường quay về.

**Nguồn ứng viên:** cặp đơn vị từ alignment v1 + ma trận T160 (gồm tách/chuyển) + tương đồng embedding/khái niệm; cặp khái
niệm từ nhãn lồng nhau, alias và đồng xuất hiện; cặp quy tắc cho L3 từ trùng khái niệm (sau L2) giữa hệ quả/`about` của A và
điều kiện của B trong cùng quy chế. **Bộ dựng graph không đọc gold, benchmark hay bộ câu chuỗi.**

### 2. Rule-Chain BookIndex trong nhánh HIERARCHICAL_RAG (profile `RULE_CHAIN_V1`, OFF)

```
(1) Text (dùng chung code Hybrid/family hiện có) → đơn vị neo trong phạm vi phiên bản
(2) Mapping ngược (cây → thẻ quy tắc) → quy tắc neo
(3) L3: duyệt có hướng, có kiểu, ≤ 2 bước (cấu hình), trong mặt nạ phiên bản; L2 nối khái niệm đồng nghĩa/loại–con
(4) L4: với câu COMPARE, thêm đối ứng phiên bản và bảng thay đổi (REWORDED/AMENDED có trích dẫn)
(5) Tree: nguyên văn từng đơn vị trên chuỗi + ngoại lệ cùng Điều; xếp theo chuỗi; ngân sách ngữ cảnh cấu hình (8–36 KB)
(6) Bộ sinh hiện có (Plan-and-Solve + DEEP) nhận ngữ cảnh + khối chuỗi; verifier kiểm mọi mắt xích được trích dẫn
```

Graph **không** cộng điểm vào xếp hạng text. Đơn vị graph thêm được ghi nguồn gốc (`CHAIN`, `EXCEPTION`, `VERSION`) trong
trace để đo đóng góp. Router V4, Hybrid, clarification, verifier, phạm vi phiên bản (`version_plan`) không đổi.

### 3. Bộ câu chuỗi quy tắc (đo đúng việc graph làm)

24–30 câu mới cần ≥ 2 quy tắc nối nhau (như "điểm F có bị hạ hạng tốt nghiệp không"), gồm câu so sánh phiên bản có thay
đổi thực chất. **Soạn và khóa hash trước khi dựng L3**, từ đọc văn bản nguồn và T160 mục 6 — không từ cạnh của LRG v2 — để
tránh vòng lặp "graph tự chấm graph". Theo schema gold hiện hành; chia dev/held-out theo seed; user rà trước khi khóa. Gold do
agent soạn là hạn chế được ghi rõ.

### 4. Cổng kiểm tra (luật đọc ghi trước khi đo)

| Cổng | Tiêu chí | Chi phí |
|---|---|---|
| **G0 — chất lượng graph (bắt buộc trước mọi call Qwen/judge của T161)** | (a) tỉ lệ nhóm căn cứ gold dev nối được ≤ 2 bước trên L2+L3 **≥ 0,60** (mốc v1: 0,36); (b) 100% thay đổi T160 mục 6 được gán `AMENDED` đúng đơn vị và khía cạnh; (c) độ chính xác nhãn `REWORDED`/`AMENDED` và cạnh L3 trên mẫu audit phân tầng ≥ 0,90; (d) không đơn vị nào thiếu nhãn trục S | 0 LLM (audit có review) |
| **Nâng dần G0** | Mỗi lần phát hành lại LRG v2 phải đạt ngưỡng (a) cao hơn lần trước ít nhất 0,05 tới khi chạm 0,75, và không giảm (b)–(d). Ngưỡng 0,60 cho lần đầu (user chốt) | 0 LLM |
| **G1 — nén ngữ cảnh (offline)** | Ở ngân sách 12 KB trên dev BookRAG: FCR Rule-Chain ≥ text-only cùng 12 KB + 0,03 và ≥ text-only 36 KB − 0,02; báo cáo đường cong 8/12/16/24/36 KB | 0 LLM |
| **G2 — đầu-cuối (dev, live)** | Ở ngân sách chọn từ G1: strict dev ≥ mốc − 0,01; DIRECT và hành vi không giảm; verifier FAIL ≤ mốc + 2; lỗi provider ≤ mốc + 2; trên bộ câu chuỗi dev: strict ≥ mốc và tỉ lệ đáp án trích dẫn đủ mọi mắt xích ≥ mốc + 0,10 | envelope |
| **Held-out** | Một lần khi G2 đạt, cùng tiêu chí; lần dùng thứ 5 của 159 câu cũ, thứ 3 của 30 câu stress mới, thứ 1 của phần held-out bộ câu chuỗi | envelope |

G0(a) chỉ tính trên dev; con số held-out báo cáo một lần cuối. Trượt cổng nào thì giữ OFF, báo cáo trung thực, không nới
tiêu chí.

### 5. Judge và độ trôi của model

LRG v1 và judge đều dùng tên API `deepseek-flash`; user cho biết DeepSeek vừa ra bản mới dưới cùng tên. Vì vậy **trước mọi
so sánh đáp án trong T161**: chấm lại 40 dòng đã lưu cố định (seed, phân tầng; prompt judge `7025b82b…` giữ nguyên) và so với
điểm cũ. Đồng thuận strict ≥ 0,90 → dùng điểm mốc đã lưu; thấp hơn → chấm lại mốc bằng judge hiện tại trên mọi câu so sánh để
hai bên cùng một judge, và ghi rõ trong báo cáo. Dựng graph dùng cùng model là chấp nhận được vì graph không chấm đáp án; ghi
model + phiên bản phản hồi (`model` trong response) vào ledger.

### 6. Ownership code

- `rag_engine/retrieval/rule_graph/`: hợp đồng schema `legal-rule-graph/2.0` (mở rộng `contracts.py`, giữ đọc được 1.0),
  validator, sinh ứng viên, ledger DeepSeek dùng lại `calls.py`, release. Module mới theo trách nhiệm: `ontology.py` (L2),
  `chains.py` (L3), `versioning.py` (L4 + tổng hợp nhãn Điều). CLI `edu-law rule-graph …` chỉ gọi API công khai.
- `rag_engine/retrieval/bookrag/rule_chain.py`: toán tử Anchor → Chain → Assemble; dùng chung text scoring/packing hiện có.
- `rag_engine/workflow`: nối profile `RULE_CHAIN_V1` và khối chuỗi trong prompt BookRAG (dùng lại `answer_augmentation`).
- `eval_harness`: `t161_graph_gate.py` (G0, G1 offline), `t161_live.py` (G2, held-out), dùng lại harness T159.

### 7. Profile và đường quay về

`ADAPTIVE_BOOKRAG_PROFILE=RULE_CHAIN_V1` + `ADAPTIVE_RULE_GRAPH_BUNDLE=data/indexes/legal-rule-graph-v2-<ngày>` +
`ADAPTIVE_BOOKRAG_CONTEXT_BYTES` (mặc định giữ 36.000). Tất cả OFF. Mốc và đường quay về: V4 + `GRAPH_PRIOR_V1` +
`PLAN_SOLVE_V1` + thinking DEEP trên LRG v1/Graph v2 như hiện hành. Promote chỉ khi held-out đạt và user quyết định.

### 8. Lịch (3 tuần, viết khóa luận song song — user chốt)

| Tuần | Việc |
|---|---|
| 1 (22–28/10) | T161A bộ nhãn (xong); T161B bộ câu chuỗi + khóa hash; T161C schema/validator/ứng viên offline + test; T161D kiểm trôi judge; T161E dựng L2 → L4 → L3 bằng DeepSeek + audit; G0 |
| 2 (29/10–04/11) | T161F toán tử Rule-Chain + G1 offline; T161G lặp dựng graph nếu cần (nâng G0) |
| 3 (05–11/11) | T161H G2 live dev; T161I held-out (có điều kiện); T161J báo cáo + tư liệu khóa luận |

Điểm dừng: G0 trượt sau 2 lần dựng → dừng phần live, viết kết quả L4/L2 như đóng góp phân tích.

### 9. Envelope (user duyệt 22/10/2026)

| Bước | DeepSeek | Qwen | Ghi chú |
|---|---:|---:|---|
| T161D kiểm trôi judge | ≤ 60 | 0 | 40 dòng + retry |
| T161E dựng L2 | ≤ 300 | 0 | gói nhiều cặp mỗi call |
| T161E dựng L4 | ≤ 900 | 0 | ~435 cặp Khoản + Điểm + đơn vị không cặp |
| T161E dựng L3 | ≤ 1.200 | 0 | sau L2; gói theo quy tắc nguồn |
| T161G dựng lại (tối đa 2 lần, chỉ phần lỗi) | ≤ 600 | 0 | |
| T161H G2 dev | ≤ 450 judge | ≤ 1.500 | gồm bộ câu chuỗi dev |
| T161I held-out | ≤ 300 judge | ≤ 1.200 | chỉ khi G2 đạt |

Dừng: hết cap; lỗi cấu hình/auth; 5 lỗi transport liên tiếp; ERROR tính 0 điểm, không retry cả case, không chuyển budget dư.

## Hệ quả

- **Không đổi:** corpus, Tree, LRG v1, embedding, gold-360, scorer, prompt judge, split T140, router V4, Hybrid, default runtime.
- **Thêm:** release LRG v2; bộ câu chuỗi (dataset mới có manifest/hash); profile `RULE_CHAIN_V1`.
- **Rủi ro:** strict gold-300 có thể chỉ hòa vì retrieval đã chạm trần — giá trị cần chứng minh nằm ở G1 (nén), bộ câu chuỗi
  (đủ mắt xích) và câu so sánh phiên bản; Qwen 4B có thể hỏng JSON khi prompt thêm khối (bài học EDIFF T159) — khối chuỗi
  phải gọn, có ngân sách ký tự, và đo lỗi provider; lịch 3 tuần sát.
