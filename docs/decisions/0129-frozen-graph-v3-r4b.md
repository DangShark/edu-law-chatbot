# ADR-0129: Graph v3 r4b (r3 + cạnh user) là bản đóng băng cho dev và test

Trạng thái: ACCEPTED (user 16/11/2026). Sửa đổi ADR-0119/ADR-0120 ở đúng một biến của profile phục vụ
(`ADAPTIVE_GRAPH_V3_RELEASE`). Bổ sung [ADR-0127](0127-f38-retrieval-graph-and-condition-fixes.md) (F38.4).

## Bối cảnh

- Cạnh F38.4 do DeepSeek đề xuất (472 cạnh) không qua audit (43/60 = 0,717 < 0,90). User tạm bỏ hẳn nhánh này.
- User soạn hai file quan hệ liên Điều. Mỗi cạnh được kiểm máy (id, cùng văn bản, khác Điều), so với graph hiện có
  (trùng / cùng cặp khác nhãn / đã có ở node cha của đích → bỏ qua) và đọc với toàn văn Tree:
  - `D:/KLTN/VNU_node_relations.md` (58 cạnh): nhận 20, loại 4, bỏ qua 34 → r4a (15/11).
  - `D:/KLTN/report_quan_he.md` (74 cạnh): nhận 31, bỏ qua 43; một `CORRESPONDS_TO` cùng văn bản đổi thành `LEADS_TO`
    vì nhãn đó dành cho lớp phiên bản → r4b (16/11).
- User xác nhận 15/11 và 16/11: hai file không lấy từ test-v1 hay từ bộ dev capability-v1, nên dùng được cho cả hai.

## Quyết định

1. `data/indexes/legal-rule-graph-v3-curated-r4b-20261116` (1.724 cạnh = r3 1.673 + 51 `CURATED`) là Graph v3 duy nhất
   cho mọi lượt dev và test từ 16/11. `RESEARCH_PROFILE_ENVIRONMENT` (profile phục vụ, cũng là profile của các arm
   Adaptive / ép Hybrid / ép Hierarchical) đọc `GRAPH_V3_FROZEN`; router V10.1A (ArticleLinks) và walk của nhánh
   Hierarchical cùng đọc bản này.
2. Đóng băng bộ Tree–Graph–Link: Tree (bundle `bookrag-aiteamvn-2048-v1-full-reviewed-20261026`, sha `76d8a9df…`),
   Graph v3 r4b, Legal Rule Graph v1 r3, GT-Link repair v3 r3, concept aliases v2 r3, concept equivalence v3 r3. Băm
   từng file ở [freeze-20261116-graph](../operations/freeze-20261116-graph.md). Không thêm/bớt cạnh hay đổi release trong
   phạm vi này khi chưa có quyết định mới của user.
3. `RESEARCH_PROFILE_V7_ENVIRONMENT` giữ r3 để tái lập các con số đã đo trên router V7. Các lượt trước 16/11 (kể cả
   F38.6 A/B) đo trên r3; so với lượt mới phải ghi rõ khác graph.
4. Đường quay về: đặt `ADAPTIVE_GRAPH_V3_RELEASE=data/indexes/legal-rule-graph-v3-curated-r3-20261030`.

## Hệ quả

- (Đính chính 16/11) Router V10.1A nạp ArticleLinks từ graph v3 nhưng chỉ ghi `neededArticlesJoined` vào trace;
  prompt router không chứa liên kết và nhánh được chọn không phụ thuộc graph (`routing.focused_decision`). Đổi graph
  chỉ đổi nhánh Hierarchical (graph walk).
- Cạnh DeepSeek (`data/reports/f38-legal-rule-graph-pairs/pairs-raw.jsonl`, audit) giữ làm hồ sơ, không vào graph.
- (Phát hiện 16/11, chờ user) 31/31 cạnh từ `report_quan_he.md` khớp đúng cặp nguồn→đích trong `evidence`/
  `reasoning.path` của `capability-v1-300.json` (bộ dev; chạm 40 câu dev). Tiêu đề file ghi "benchmark 300 câu",
  "evidence và reasoning.path" — đúng schema capability-v1. `VNU_node_relations.md`: 1/20 trùng. Hệ quả: số dev đo
  trên r4b lạc quan ở 40 câu này (T5C của lượt E: 4/5 câu có cạnh như vậy). test-v1 không lấy từ các file này,
  nhưng luận văn phải ghi nguồn gốc cạnh. r4b vẫn phục vụ/đóng băng tới khi user quyết (giữ và công bố, hoặc quay
  về r4a = r3 + 20 cạnh).
- 16/11 USER CHỌN: giữ r4b và công bố nguồn gốc (luận văn ghi 31 cạnh soạn từ chú thích bộ dev; số dev trên r4b là
  lạc quan). Xem [ADR-0130](0130-configuration-e-promoted.md).
- Manifest release giữ nguyên (bất biến; r4b ghi `CANDIDATE_NOT_SERVED` lúc dựng); việc phục vụ do ADR này quy định.
