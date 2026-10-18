# ADR-0101: BookRAG dùng graph như prior có giới hạn và liên kết phiên bản (T144)

Trạng thái: ACCEPTED (user chọn hướng (a) ngày 17/10/2026); profile mới OFF tới khi đạt gate.
Bổ sung [ADR-0100](0100-graph-v2-structured-upgrade.md) (giữ Graph v2 làm dữ liệu).

## Bối cảnh

T143 FAIL (dev 125, 0 LLM): thêm 1.104 cạnh `CORRESPONDS_TO` gần như không đổi BookRAG. Phân
rã theo khâu (MRR của family gold đầu tiên, Graph v2):

| Khâu | Tất cả | DIRECT | So sánh |
|---|---:|---:|---:|
| Xếp theo text câu hỏi (dense + BM25) | 0,933 | 0,968 | 0,883 |
| Skyline text × graph | 0,854 | 0,809 | 0,847 |
| Gộp subquery planner (trọng số bằng nhau) | 0,825 | 0,818 | 0,773 |
| Bộ chọn theo phủ văn bản | 0,829 | 0,818 | 0,790 |
| Hybrid T141 (tham chiếu) | 0,944 | 1,000 | 0,884 |

Skyline coi điểm PPR là trục ngang hàng với text nên hub không liên quan lên đầu (vd.
"phạm vi điều chỉnh" có graph = 1,0); gộp subquery bằng nhau làm loãng câu hỏi gốc.

## Quyết định

Thêm profile `BookRAGRankingProfile` cho nhánh Hierarchy (mặc định `SKYLINE_LEGACY`):

1. **Fusion có prior graph:** điểm family = text (dense + BM25, như hiện có) + β·graph
   (PPR đã chuẩn hóa), thay Pareto skyline; β chọn trên dev từ lưới cố định.
2. **Câu hỏi gốc trọng số cao hơn subquery** khi gộp các truy vấn của planner.
3. **Toán tử liên kết phiên bản** (dùng trực tiếp cạnh `CORRESPONDS_TO` của Graph v2) cho câu
   so sánh nhiều quy chế: family được cộng điểm đồng thuận λ·(điểm text tốt nhất của bản
   tương ứng trong các quy chế đích), để quy định đúng ở quy chế này kéo bản tương ứng ở
   quy chế khác. λ chọn trên dev từ lưới cố định, có thể bằng 0 nếu không có lợi.
4. Hybrid giữ nguyên. Router chỉ đổi khi gate dev đạt (ADR-0100, mục 6).

Gate giữ như ADR-0100 (G2: BookRAG mới ≥ BookRAG T128 trên dev, tăng R@5 nhóm so sánh;
G3: Adaptive mô phỏng ≥ Hybrid T141 mọi metric, cao hơn ở nhóm so sánh). Báo riêng phần
đóng góp của graph (β, λ) so với chỉ sửa fusion, để không nhận vơ lợi ích của graph.

## Bổ sung 17/10/2026 — sau grid T144D (user duyệt)

Grid 24 cấu hình không có cấu hình đạt luật chọn: mọi cấu hình có FCR thấp hơn skyline cũ, mất
ở 2 câu so sánh (pilot-008, pilot-012) vì xếp text-first cắt các family do graph tìm ra khỏi pool.
User quyết định:

1. **T144D2:** thêm tùy chọn `graph_pool` cho `GRAPH_PRIOR_V1` — mỗi truy vấn lấy top text-first
   rồi nối thêm các family nằm trong top skyline (do graph tìm ra) mà chưa có; text quyết định
   thứ tự đầu, graph mở rộng pool. Lưới cố định: β {0; 0,25} × subquery {0,25; 0} × λ {0; 0,5}.
2. **Dung sai FCR:** R@5 và MRR@5 vẫn không được thấp hơn mốc; FCR được thấp hơn mốc tối đa
   0,006 trên dev (tương đương 2 câu / 125), áp dụng cho cả G2 (so BookRAG cũ) và G3 (Adaptive mô
   phỏng so Hybrid T141), và cho luật chọn cấu hình. Luật chọn xét cả 24 cấu hình T144D và 8 cấu
   hình T144D2. Đây là đổi tiêu chí do user quyết định sau khi thấy số; báo cáo phải ghi rõ.

## Hệ quả

- Không đổi Tree, Graph v2, gold, scorer, model, embedding. Chọn tham số chỉ trên dev; held-out
  cần user quyết định.
- Quay về: profile `SKYLINE_LEGACY` là hành vi hiện tại.

[Task plan T144](../../tasks/t144-bookrag-graph-ranking-plan.md)
