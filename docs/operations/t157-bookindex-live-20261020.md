# T157K — BookIndex v3: Gate R và Gate A trên dev (live, 20/10/2026)

Quyết định: [ADR-0109](../decisions/0109-bookindex-v3-paper-bookrag.md). Tiêu chí, envelope và luật chọn ứng viên Gate A
ghi trong `tasks/todo.md` (T157K) trước mọi call. Harness `edu_law_eval.t157_bookindex_live`; receipt
`tmp/t157/live-v1/` (freeze, `retrieval*.json*`, `answers*`, budget journals; không commit). Chỉ dùng câu dev.

**Kết luận: Gate R trượt và Gate A trượt. Mọi profile BookIndex v3 / MAP_REDUCE_V1 giữ OFF; không chạy held-out.**
Cấu hình tốt nhất vẫn là V4 + `GRAPH_PRIOR_V1` + `PLAN_SOLVE_V1` + thinking DEEP.

Tổng call: Gate R 228/350 Qwen, 0 judge; Gate A 523/1.800 Qwen, 122/200 judge. Không lần dừng nào.

## Gate R — retrieval, ép BookRAG, 155 câu dev có căn cứ

Mốc PAPER_V1 phát lại 92 plan v1 đã lưu (đúng request) và gọi live 63. Ứng viên BookIndex v3: planner v3 +
Select_by_Section trên vai trò DEEP (thinking), fusion TEXT_FIRST_POOL, quan hệ theo intent.

| | Gold-300 (125) R@5 / MRR / FCR | Stress (30) R@5 | STRUCTURE (6) R@5 |
|---|---|---|---|
| Mốc PAPER_V1 | 0,950 / 0,937 / 0,995 | 0,694 | 0,317 |
| BookIndex v3 (ERROR = 0 điểm) | 0,838 / 0,825 / 0,878 | 0,708 | 0,583 |

- Trượt cả 5 tiêu chí. Nguyên nhân chính: **17/155 câu ứng viên ERROR** ở planner v3 (9 output sai schema sau
  repair, 8 timeout 240 s khi chạy thinking).
- Chẩn đoán trên 138 câu không lỗi (không thay gate): gold-300 top 5 bằng mốc (R@5 0,944 = 0,944, MRR 0,929 = 0,929,
  FCR 0,995 → 0,989); stress R@5 0,691 → 0,787; STRUCTURE 0,28 → 0,70; AGGREGATE 0,54 → 0,63; CHANGE, MULTIHOP,
  REFERENCE không đổi. Select_by_Section có tác dụng thật với câu cấu trúc; điểm yếu là độ tin cậy của planner.
- Receipt `retrieval-summary.json` ghi `replayHits` = 0 do bộ đếm đọc lớp memo; journal xác nhận mốc chỉ gọi 63 lần.
  Harness đã sửa cho Gate A.

## Gate A — đáp án đầu-cuối, 171 câu dev, router V4, thinking DEEP

Theo luật ghi trước: Gate R trượt → ứng viên = `MAP_REDUCE_V1` trên retrieval PAPER_V1 (graph chỉ ở khâu trả lời:
Map theo vế/quy chế + rule card + versionDiff + Plan-and-Solve). Mốc = V4 + PAPER_V1 + PLAN_SOLVE_V1 + thinking: 140
dòng T151 (cùng cấu hình, cùng judge `7025b82b…`) + 31 câu chạy mới (pilot-057, 30 stress dev). Router/clarification/
planner phát lại đúng request của mốc (120 + 107 lần), nên route và evidence giống hệt; ứng viên trả lời 107 câu mốc
gửi BookRAG, câu Hybrid dùng lại dòng mốc.

| | Mốc | MAP_REDUCE_V1 | Tiêu chí |
|---|---:|---:|---|
| Strict nhóm mục tiêu (118) | 0,847 | 0,856 | ≥ +0,03 — **trượt** |
| Thắng / thua (nhóm mục tiêu) | — | 4 / 3 | thắng > thua — đạt |
| Strict 30 câu stress | 0,633 | 0,567 | (báo cáo) |
| Strict DIRECT (37) | 0,892 | 0,919 | không giảm — đạt |
| Câu hành vi đúng (16) | 6 | 5 | không giảm — **trượt** |
| Verifier FAIL | 7 | 4 | ≤ mốc + 2 — đạt |
| Lỗi provider | 1 | 3 | ≤ mốc + 2 — đạt |

- Map chạy ở 105/107 câu BookRAG (322 lượt Map). Chỉ 11 câu đổi kết quả. Thắng: pilot-012, 060, 074 (so sánh),
  212 (tình huống, ABSTENTION → đúng), 224 (DIRECT). Thua: pilot-149, 505, 551 (so sánh; 505 và 551 là stress).
  Hành vi: pilot-246 từ chối đúng → trả lời; pilot-019, 099 thành lỗi provider.
- Chi phí: call DEEP của ứng viên trung vị 17,8 s, p90 30,5 s; khoảng 3,8 call DEEP mỗi câu BookRAG (mốc khoảng 1–2).

## Đọc kết quả

1. **Tree giúp retrieval ở câu cấu trúc khi planner chạy ổn** (STRUCTURE 0,28 → 0,70 trên câu không lỗi), nhưng
   planner v3 có thinking chưa ổn định (11% lỗi), nên toàn bộ cấu hình trượt gate.
2. **Graph ở khâu trả lời (Map/Reduce + rule card) gần như không đổi chất lượng** (+0,008 strict nhóm mục tiêu), giảm
   verifier FAIL (7 → 4) nhưng làm chậm khoảng 2–3 lần và mất một câu hành vi. Trên câu stress còn kém hơn.
3. Cùng với T144 (graph trong xếp hạng), T145 A1 (bản đồ căn cứ), T150 (rule card, chưa có thinking), kết quả nhất
   quán: trên corpus 3 quy chế này, text retrieval + Plan-and-Solve + thinking đã đạt gần trần; Tree/Graph/Mapping chỉ
   tạo khác biệt đo được ở nhóm câu cấu trúc/tổng hợp, và chỉ khi chọn mục đúng.

## Hướng có thể làm tiếp (PROPOSED, chờ user)

- Planner v3 chạy trên vai trò planner không thinking (hoặc timeout/repair riêng), giữ Select_by_Section; đo lại Gate R
  (cần envelope mới khoảng 200–350 Qwen). Nếu đạt, có thể chỉ bật cho intent STRUCTURE/ENUMERATE.
- Hoặc dừng, và báo cáo trong khóa luận: BookIndex v3 theo paper đã được triển khai đầy đủ và đo có kiểm soát; mức
  đóng góp của graph/mapping là âm hoặc không đáng kể, Tree có ích cho câu cấu trúc.
