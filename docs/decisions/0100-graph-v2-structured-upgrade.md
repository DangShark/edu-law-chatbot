# ADR-0100: Graph v2 — nâng cấp có cấu trúc: liên kết giữa phiên bản và khái niệm dùng chung (T143)

Trạng thái: ACCEPTED (user duyệt hướng ngày 17/10/2026); profile/bundle mới OFF cho tới
khi đạt gate dev. Bổ sung [ADR-0092](0092-full-source-reviewed-bookrag-graph.md),
[ADR-0098](0098-adaptive-bottleneck-remediation.md), [ADR-0099](0099-article-merge-and-multi-query-hybrid.md).

> Cập nhật 18/10/2026: "cách 2 — xây lại graph" đã được user duyệt thành
> [ADR-0104 — Legal Rule Graph v1](0104-legal-rule-graph-v1.md). Graph v2 giữ làm mốc tới khi có quyết định promote.

## Bối cảnh

Rà Graph/Tree/mapping ngày 17/10 (0 LLM):

- Tree T128 sạch: đánh số Điều/Khoản/Điểm liên tục, không rơi nội dung pháp lý, 541/541
  quote gold nằm đúng node, vector family khớp text (cos ≥ 0,9998). Tree/mapping giống
  hệt byte qua ba bundle (gốc, T127, T128).
- Graph T128 rời rạc: 1.221 thành phần liên thông (lớn nhất 118 node); 1.867/2.183 entity
  khái niệm/phạm vi chỉ nối một Khoản; 1.091/1.475 PROVISION không chia sẻ khái niệm với
  PROVISION khác; 285 khái niệm cùng tên ở 2–3 quy chế là entity rời; chỉ 2 cạnh
  `SUPERSEDES` cấp văn bản. PPR vì vậy gần như không lan truyền.
- Hệ quả đo được: trên 82 câu dev, BookRAG (graph T128) không thắng Hybrid ở câu nào về
  R@5; router V2 (ADR-0098) chọn Hybrid 268/268 ở T141. Adaptive suy biến thành Hybrid,
  trái với phương pháp của khóa luận (LLM router + HybridRAG + BookRAG).
- Chỗ Hybrid yếu nhất là câu so sánh nhiều quy chế (60/268 câu, R@5 0,845). Pilot ghép
  phiên bản tự động (chưa rà) cho thấy 48/60 câu so sánh có bộ gold đúng là một cụm "cùng
  quy định ở các phiên bản"; Hybrid tìm từng quy chế độc lập nên không dùng được cấu trúc
  này. Ghép tên Điều 2014→2022 khớp ≥ 0,9 ở 40/47 Điều.

## Quyết định

1. **Cách 1 trước — nâng cấp có cấu trúc** trên bundle T128 (giữ Tree, citation, family
   vectors, 3.661 entity và 2.540 cạnh đã rà). Nếu đo lại không đạt kỳ vọng thì chuyển
   **cách 2 — xây lại graph** (task riêng, ADR riêng). User chốt thứ tự này ngày 17/10.
2. Thêm một relation ngữ nghĩa mới **`CORRESPONDS_TO`** (cạnh hai chiều trong traversal)
   giữa hai entity cùng loại thuộc **hai quy chế khác nhau**:
   - `PROVISION ↔ PROVISION` ở mức Điều và Khoản: cùng một quy định qua các phiên bản
     2010/2014/2022 (giữ nguyên, sửa đổi hoặc đổi số Điều/Khoản).
   - `LEGAL_CONCEPT ↔ LEGAL_CONCEPT` và `APPLICABILITY_SCOPE ↔ APPLICABILITY_SCOPE`: cùng
     khái niệm/phạm vi ở các quy chế (khái niệm dùng chung).
   Entity vẫn thuộc một văn bản (không merge ID), nên lọc theo văn bản và citation không
   đổi; liên kết xuyên văn bản chỉ đi qua cạnh này.
3. **Sinh ứng viên tất định, quyết định bằng rà nguồn.** Ứng viên Điều: độ giống tên Điều +
   cosine vector trung bình family của Điều (cùng AITeamVN đã pin), lấy cặp tốt nhất hai
   chiều. Ứng viên Khoản: trong cặp Điều đã nhận, cosine vector family + số thứ tự. Ứng
   viên khái niệm: trùng tên sau chuẩn hóa. Mỗi ứng viên chỉ vào graph khi có quyết định
   rà nguồn `ACCEPT` (primary AI được user ủy quyền, như T128); có thể `REJECT` hoặc
   `ADD` cặp bị bỏ sót. Ledger khóa hash bundle cha, ứng viên và quyết định.
   Đây là thay thế có phạm vi cho INDEX-011/INDEX-021/INDEX-033 ("rule không tự tạo
   candidate") và INDEX-003 (danh sách relation): chỉ áp dụng cho `CORRESPONDS_TO`, vì đây
   là quan hệ cấu trúc giữa các phiên bản, không phải trích xuất ngữ nghĩa trong một
   văn bản; rule chỉ đề xuất, không tự publish. INDEX-018 (không `SAME_AS` để merge
   đồng nghĩa) giữ nguyên: `CORRESPONDS_TO` không merge entity và không dùng trong cùng
   một văn bản.
4. **Publish bất biến** `data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017` qua
   publisher nguyên tử dùng chung; không đổi vector (không có entity mới hay đổi tên),
   không kích hoạt config. Bundle cũ đọc được như trước (không có cạnh mới).
5. **Dùng trong BookRAG theo cơ chế sẵn có**: cạnh mới đi vào PPR (trọng số riêng, hai
   chiều). Chỉ thêm toán tử mới nếu đo dev cho thấy cần, và toán tử đó phải có profile
   OFF riêng. Hybrid giữ nguyên dense + BM25 + RRF, không dùng graph.
6. **Router**: chỉ sửa sau khi BookRAG v2 thắng Hybrid ở nhóm câu so sánh trên dev; khi
   đó router V3 gửi câu so sánh nhiều quy chế sang `HIERARCHICAL_RAG`. Profile OFF tới khi
   đạt gate dev live.

## Gate (chỉ dev, 0 LLM trước; held-out cần user quyết định riêng)

- G1 dữ liệu: loader/audit PASS; mọi cạnh mới khác văn bản, cùng loại endpoint, có
  quyết định rà; bundle T128 và Tree/mapping/vector giữ nguyên byte.
- G2 BookRAG v2 so BookRAG T128 trên 125 câu dev (plan đã lưu): không giảm R@5, MRR@5,
  FCR toàn dev; cải thiện R@5 nhóm câu so sánh.
- G3 Adaptive mô phỏng (câu so sánh ≥ 2 quy chế → BookRAG v2, còn lại Hybrid T141) không
  thấp hơn Adaptive T141 ở metric nào trên dev, và cao hơn ở R@5 hoặc MRR nhóm so sánh.
- Không đạt G2/G3 → giữ OFF, báo cáo kết quả âm, chuyển cách 2.

## Hệ quả và giới hạn

- Tree, scorer, gold, corpus, model, embedding không đổi. Rà phiên bản là do AI được ủy
  quyền, không phải chứng nhận pháp lý.
- Held-out 143 câu đã dùng ở T141; pilot ngày 17/10 còn vô tình in số held-out của một
  biến thể bị bác (xếp hạng theo cụm). Không dùng các số đó để chọn thiết kế. Mọi đo
  held-out mới phải được user quyết định và ghi là lần dùng lại.
- Quay về: không đổi `configs/retrieval/bookrag-v1.yaml`; thí nghiệm truyền
  `BookRAGConfig` riêng. Bundle T128 vẫn là mặc định.

[Task plan T143](../../tasks/t143-graph-v2-structured-upgrade-plan.md)
