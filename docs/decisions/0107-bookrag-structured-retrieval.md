# ADR-0107: Retrieval có cấu trúc cho nhánh BookRAG (T153)

Trạng thái: ACCEPTED (user chọn hướng ngày 19/10/2026); chưa triển khai. Kế thừa
[ADR-0101](0101-bookrag-graph-usage-and-ranking.md), [ADR-0104](0104-legal-rule-graph-v1.md),
[ADR-0106](0106-bookrag-stress-supplementary-set.md). Không đổi model, corpus, gold-300, scorer hay judge.

## Bối cảnh

Pilot T152 (15 câu, [báo cáo](../operations/t152-bookrag-stress-pilot-20261019.md)):
- Top 5 của nhánh BookRAG trùng hoàn toàn với Hybrid ở 10/15 câu. Nhánh này dùng Tree family hybrid và PPR
  graph-pool với trọng số graph bằng 0 (T144), nên trên thực tế là Hybrid xếp lại nhẹ.
- Câu "Chương X gồm những điều nào" thất bại ở mọi phương pháp (R@5 0,33): retrieval chỉ lấy các khoản của
  một Điều, không điều hướng theo cây.
- Câu liệt kê (AGGREGATE) dừng ở R@5 0,58: top 5 bị chiếm bởi nhiều khoản của cùng một Điều.
- Router V4 gửi toàn bộ câu STRUCTURE và AGGREGATE sang Hybrid.

Graph v3 (Legal Rule Graph, release `legal-rule-graph-v1-20261018`) đã có 64 cạnh dẫn chiếu
(`REFERS_TO`/`EXCEPTION_TO`) và 571 cặp phiên bản (`CORRESPONDS_TO` có `changeType`) đã audit, nhưng chưa được
retrieval dùng.

## Quyết định

1. **Bốn toán tử tất định, chỉ ở nhánh BookRAG, profile `STRUCTURED_V1` (OFF mặc định).** Chạy sau retrieval
   BookRAG hiện có, trước bước gộp Điều và giới hạn context. Không gọi LLM, không đọc gold.
   - **CHAPTER_EXPAND** (ý định cấu trúc, ví dụ "gồm những điều nào"): chọn Chương trong các văn bản có mặt ở
     top 5 theo độ trùng từ nội dung với tiêu đề Chương; nếu không đủ trùng thì lấy Chương chứa nhiều kết quả
     top 5 nhất. Đưa các Điều con lên đầu theo thứ tự: cả Điều nếu ngắn, nếu dài thì khoản đầu tiên.
   - **REFERENCE_FOLLOW**: với đơn vị trong top 5, đi theo cạnh `REFERS_TO`/`EXCEPTION_TO` của Graph v3 tới
     điều khoản đích chưa có trong context, chèn ngay sau đơn vị nguồn (tối đa 3).
   - **VERSION_ALIGN** (câu nêu từ hai quy chế trở lên): đi theo `CORRESPONDS_TO` tới điều khoản tương ứng ở
     các quy chế được hỏi, chèn ngay sau đơn vị nguồn (tối đa 3).
   - **ARTICLE_DIVERSITY** (ý định liệt kê, ví dụ "những trường hợp nào"): trong 5 vị trí đầu, mỗi Điều tối đa
     một đơn vị; đơn vị bị đẩy ra vẫn giữ ở phần sau của context.
2. **Router:** profile router `V5` = V4 + quy tắc tất định gửi câu có ý định cấu trúc hoặc liệt kê sang
   BookRAG. V4 vẫn là mặc định.
3. **Thứ tự triển khai (ràng buộc từ T151):** held-out T151 yêu cầu code/config trùng từng byte với freeze dev
   T151 (`engine.py`, `runtime.py`, `routing.py`, các file BookRAG). Vì vậy:
   - Toán tử viết trong module mới `retrieval/bookrag/structure.py` và đo offline bằng harness (áp toán tử lên
     evidence BookRAG thật, planner phát lại từ log đã lưu, 0 call LLM).
   - Nối vào engine/runtime/router chỉ sau khi held-out T151 chạy xong (hoặc user bỏ held-out).
4. **Gate, đặt trước khi đo:**
   - **G1 (pilot 15 câu, dev):** R@5 của BookRAG + STRUCTURED_V1 ≥ BookRAG + 0,10; nhóm STRUCTURE R@5 ≥ 0,67;
     không nhóm nào giảm R@5 hoặc FCR so với BookRAG.
   - **G2 (gold-300 dev, 125 câu grounded, nhánh BookRAG ép buộc):** R@5 và MRR@5 không giảm quá 0,005; FCR
     không giảm quá 0,006 (dung sai ADR-0101).
   - **G3 (sau khi nối):** Adaptive V5 trên gold-300 dev không thua V4 theo cùng dung sai, và trên pilot ≥ V4.
   - **G4 (xác nhận):** phần held-out của tập bổ sung mở rộng (soạn và khóa hash trước khi đo, theo
     ADR-0106), cần user duyệt envelope riêng.
5. Đạt G1–G3 thì STRUCTURED_V1/V5 vẫn là opt-in; bật mặc định chờ G4 và quyết định của user. Trượt thì giữ OFF
   và báo cáo, không nới gate.

## Hệ quả

- Module mới `edu_law_rag.retrieval.bookrag.structure` (hàm thuần trên TreeIndex, SourceLookup, RuleGraph) và
  test offline; harness `edu_law_eval.t153_structured_offline`.
- Runtime về sau phải nạp release Graph v3 cho profile STRUCTURED_V1 (đã có loader kiểm hash).
- **Rủi ro:**
  - Toán tử được thiết kế sau khi xem 15 câu pilot, nên có nguy cơ khớp riêng dev. Giảm bằng quy tắc chung
    (không theo case ID hay số Điều), G2 trên gold-300 dev và G4 trên tập held-out soạn sau.
  - Chèn thêm đơn vị làm tăng độ dài context; giữ giới hạn byte hiện có.
  - Ý định cấu trúc/liệt kê nhận bằng mẫu câu tiếng Việt, có thể bỏ sót cách hỏi khác.

## Kết quả offline 19/10/2026 (T153B)

Lần đo đầu trượt G2: REFERENCE_FOLLOW/VERSION_ALIGN chèn đơn vị ngay sau nguồn trong top 5, đẩy căn cứ đúng ra ngoài
(R@5 gold-300 dev 0,950 → 0,931). **Sửa quyết định 1:** điều khoản được dẫn chiếu đặt ngay sau top 5; VERSION_ALIGN
chỉ đưa đơn vị vào vị trí cuối top 5 khi một quy chế được hỏi vắng mặt hoàn toàn khỏi top 5, còn lại đặt sau top 5.
Sau sửa: pilot R@5 0,74 → 0,89 (STRUCTURE 0,33 → 1,00, AGGREGATE 0,58 → 0,67), gold-300 dev top 5 không đổi 125/125 (FCR 0,9953 → 0,9973); parity replay 15/15; 0 call LLM → **G1 và G2 đạt**. G3/G4 chưa đo. [Báo cáo](../operations/t153-structured-retrieval-offline-20261019.md).

## G3 19/10/2026 (T153C)

Đã nối vào engine/runtime (`ADAPTIVE_BOOKRAG_STRUCTURE_PROFILE=STRUCTURED_V1`) và router V5. G3 (offline, 0 LLM, replay khớp V4 live): gold-300 dev R@5 0,950 → 0,952, MRR 0,9369 = 0,9369, FCR 0,9953 → 0,9973 (route không đổi, chỉ pilot-012 đổi top 5: 0,75 → 1,00); pilot R@5 0,739 → 0,889, FCR 0,933 → 0,983 (STRUCTURE 0,33 → 1,00; AGGREGATE R@5 0,58 → 0,67 nhưng FCR 1,00 → 0,92). **G3 đạt.** G4 chưa đo.

## Tiêu chí G4 cố định trước khi đo (19/10/2026)

Tập đo: 30 câu held-out `pilot-516…560` (6 câu/nhóm, chia trước khi chạy, ADR-0108). So sánh Adaptive V4 + T141
(STRUCTURED OFF) với Adaptive V5 + STRUCTURED_V1, cùng planner/router (V5 dùng prompt V4, phản hồi router/planner
dùng chung bộ đệm). Envelope user duyệt 19/10: retrieval ≤ 150 Qwen, 0 judge; đáp án ≤ 400 Qwen, ≤ 100 judge.

- **G4-R (retrieval):** R@5 của V5 + STRUCTURED_V1 ≥ V4 + 0,05; FCR không thấp hơn V4 quá 0,006; không nhóm nào
  giảm R@5.
- **G4-A (đáp án, thinking DEEP bật — mặc định mới):** chỉ chấm các câu held-out mà route hoặc top 5 evidence của hai
  arm khác nhau (câu giống hệt đầu vào tính hòa). Strict của V5 + STRUCTURED_V1 không thấp hơn V4, số câu thắng ≥
  số câu thua, verifier FAIL không tăng quá 2.
- Đạt cả G4-R và G4-A thì đề xuất bật STRUCTURED_V1 + router V5 làm mặc định (user quyết định). Trượt thì giữ OFF,
  báo cáo, không nới tiêu chí. 15 câu dev mới chỉ báo cáo tham khảo.

## Kết quả G4 19/10/2026

G4-R trượt (30 câu held-out: R@5 V4 0,81 → V5 + STRUCTURED_V1 0,80, REFERENCE 0,89 → 0,83, FCR 0,97 = 0,97; 49 Qwen); G4-A đạt (7 câu khác nhau, thinking DEEP: strict 6 = 6, thắng 1/thua 1; 44 Qwen/15 judge) → G4 không đạt, giữ OFF. Nguyên nhân chính: kích hoạt bằng mẫu câu không tổng quát hóa cho cách hỏi khác; quy tắc 'liệt kê' của V5 đẩy nhầm câu dẫn chiếu sang BookRAG. [Báo cáo](../operations/t153-g4-heldout-20261019.md).
