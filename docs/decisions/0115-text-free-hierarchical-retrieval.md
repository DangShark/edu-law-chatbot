# ADR-0115: Nhánh Hierarchical không truy vấn văn bản quy chế — neo bằng Graph + Tree + Link (T163F)

Trạng thái: ACCEPTED (user 25/10/2026). Sửa [ADR-0114](0114-branch-separation-hierarchical-tree-graph-link.md) mục C
(bước "neo"): nhánh Hierarchical không còn dense + BM25 + RRF trên văn bản quy chế. Các mục khác của ADR-0114 (ba nhánh,
benchmark v2, Graph v3, envelope, cổng G-graph) giữ hiệu lực. ADR-0113 (mặc định app) không đổi tới khi nhánh mới đạt gate.
Task: T163F trong `tasks/todo.md`.

> 15/11/2026: [ADR-0127](0127-f38-retrieval-graph-and-condition-fixes.md) F38.2 thêm tùy chọn (flag OFF) cho nhánh nhận
> 6 family đầu của xếp hạng Hybrid làm mồi; khi flag OFF quyết định ở đây giữ nguyên.

## Bối cảnh

- T163D dev: Hierarchical (GRAPH_V3_WALK, neo text + GT-Link + section) 0,814 > Hybrid 0,745, nhưng tìm neo vẫn là
  dense + BM25 + RRF trên đoạn quy chế — về bản chất có một Hybrid bên trong; đi cạnh Graph v3 thêm unit ở 107/143 câu mà
  0 unit là gold vì text đã tìm trước (todo D1b).
- Bỏ text (0 LLM, plan Qwen phát lại): trên 62 câu router đưa vào Hierarchical recall 0,995 → 0,825; trên 29 câu gold
  Hierarchical bị router đưa sang Hybrid 0,965 → 0,671 (R4 0,31, R5 0,46). Khâu hỏng của node gold bị mất: không khái niệm
  0; Link không nối được khái niệm 25; nối được nhưng bị xếp hạng/cắt 42 (khái niệm chung chung làm ngập ứng viên, PPR mức
  Điều quá thô); R1 có 13 node mất dù có cạnh CORRESPONDS_TO tới node đã tìm. GT-Link phủ 163/164 Điều; 793 khái niệm, 0,33
  alias/khái niệm; 60% node gold mang khái niệm nối được từ câu hỏi.

## Quyết định (user 25/10/2026)

1. **Ranh giới:** trong nhánh Hierarchical không dense/BM25/RRF trên văn bản quy chế (đoạn, family, rule card). Được dùng
   dense/BM25/RRF trên **đỉnh của graph** (khái niệm). Cho phép so khớp từ trên tiêu đề Tree khi gắn tiêu đề Điều cha vào
   context (metadata cấu trúc, như hiện có).
2. **Link — nối khái niệm (P4c):** khớp nguyên văn nhãn/alias (như hiện có) ∪ dense bằng model embedding đã pin `AITeamVN/Vietnamese_Embedding` (cùng revision với hai nhánh, không model mới)
   trên biểu diễn thuần graph của mỗi khái niệm (nhãn, alias, nhãn khái niệm kề); gộp RRF mức khái niệm, ngưỡng + top-k.
   Alias DeepSeek (P4a) chỉ làm thêm nếu đo xong vẫn sót nhiều và user duyệt ngân sách.
3. **Chấm điểm (P1 + P2):** điểm của Khoản/Điểm = tổng trọng số khái niệm đã nối mà chính quy tắc của node nói tới, nhân
   độ đặc hiệu (nghịch theo số Điều chứa khái niệm); cộng dồn theo Tree; PPR trên LRG chỉ phá hòa.
4. **Graph (P3 + P6):** đi cạnh có chiều theo nhu cầu lập luận (quy định đang xét → thứ nó cần) và chặn nút trung tâm;
   câu so sánh/≥ 2 quy chế đóng đủ đối ứng CORRESPONDS_TO cho mọi quy chế được hỏi.
5. **Tree (P5):** chọn Chương/Điều theo mục lục cả khi router V7 gán R5 (không chỉ khi planner gán intent cấu trúc).
6. **Neo yếu → chuyển nhánh:** không nối được khái niệm đặc hiệu nào và không có section thì câu được chuyển sang nhánh
   Hybrid ở tầng điều hướng (như chiều Hybrid → Hierarchical đã có), ghi lý do trong trace; nhánh Hierarchical tự nó không
   chạy text.
7. **Cổng retrieval (trước mọi live):** trên toàn bộ câu gold Hierarchical của dev (theo `expectedRoute`, không phụ thuộc
   router), không dùng text: gold recall ≥ 0,95 và tỷ lệ câu đủ mọi node gold ≥ 0,90 trên context cuối (36 KB). Không đạt
   thì cải tiến tiếp hoặc dừng báo user; không hạ ngưỡng.
8. **Thứ tự:** sửa retrieval Hierarchical (0 LLM, đo offline) → cổng → sửa router V7 → live dev (đo lại Plan-and-Solve (a)
   OFF và (b) bật cho nhóm R ở cả hai nhánh) → held-out một lần.

## Hệ quả

- Profile mới sau cờ, mặc định OFF; GRAPH_V3_WALK (neo text) giữ làm hồ sơ T163C/D. Nhánh Hybrid không đổi.
- Chống khớp quá vào dev: chỉ sửa theo nguyên tắc chung; không thêm alias/quy tắc nhắm vào câu benchmark; held-out một lần.
- Ngân sách: offline 0 call; live dùng phần T163D còn lại (dev còn ~1.604 Qwen / ~335 judge; held-out 2.400 / 650).
- Quay về: bỏ biến profile; số đo T163D giữ nguyên.

## Bổ sung (user 25/10/2026): Link bằng LLM — A + B, ngân sách đã duyệt

F1 (0 LLM) dừng ở recall 0,900 / đủ 0,819 (cổng 0,95 / 0,90); lỗi lớn nhất là Link theo nghĩa. User chọn:

- **B — alias khái niệm bằng DeepSeek** (`deepseek-flash`, như T163B): mỗi call đọc ~10 khái niệm kèm vài câu quy tắc
  nói tới nó, sinh tối đa 5 cách nói khác cùng nghĩa; không đọc câu hỏi benchmark. Bỏ alias trùng nhãn/alias của khái
  niệm khác, alias một âm tiết. Release bất biến dưới `data/indexes/concept-aliases-v1-<ngày>/`; mẫu audit được lập để user
  duyệt trước held-out. Ngân sách: ≤ 150 call, tính trong trần chung 1.500 của dòng xây graph (đã dùng 440).
- **A — Qwen chọn khái niệm**: sau planner, một call Qwen (vai `planner`, không thinking) chọn ≤ 8 khái niệm câu hỏi nói
  tới từ danh sách ứng viên ≤ 30 (khớp nguyên văn + dense trên đỉnh khái niệm + khái niệm anh em, chỉ khái niệm có quy
  tắc). Lỗi output → dùng Link tất định như cũ. Ngân sách: trong phần Qwen dev còn lại của T163D (~1.600).
- Đo lại F1 với B và với A + B trên toàn bộ câu gold Hierarchical dev; cổng không đổi.
