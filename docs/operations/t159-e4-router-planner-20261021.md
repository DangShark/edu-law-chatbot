# T159 E4 — Router và planner BookRAG trên hai trục (21/10/2026, dev)

Quyết định: [ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md) mục 4, 6. Harness
`edu_law_eval.t159_router_planner_e4`; receipt `tmp/t159/e4-v2/` (nhập `tmp/t159/e4-v1` sau sự cố, SHA-256 trong freeze;
không commit). Định nghĩa đo và gate ghi trong `tasks/todo.md` (T159E) trước mọi call.

## Thiết kế

- **Mốc:** dòng đã lưu của cấu hình tốt nhất (router V4 → planner BookRAG phân loại `category` + tách câu con), 171 câu dev.
  Ở `PAPER_V1`, `category` của planner chỉ quyết định bật DEEP — cùng trục với `reason` của router.
- **`DERIVED_V1`:** category suy tất định từ `reason` + `mode` phiên bản; planner chỉ tách câu con; câu tra cứu trực tiếp một
  quy chế (`DIRECT_PROVISION` + APPLY) bỏ planner. Chạy lại 107 câu mốc có retrieval BookRAG (router phát lại).
- **`UNIFIED_V1`:** một call router trả route + câu con + entity; không gọi planner nếu kế hoạch hợp lệ. Chạy lại 171 câu.
- **Số call** = tổng call LLM logic mỗi câu (router + planner + sinh/kiểm/sửa, tính cả call phát lại).
- **Gate:** strict dev ≥ mốc − 0,01; nhóm mục tiêu (SYNTHESIS ∪ SCENARIO ∪ stress) ≥ mốc − 0,01; DIRECT và câu hành vi
  không giảm; call/câu giảm ≥ 20% (hoặc lỗi router/planner giảm ≥ 50% — mốc có 0 lỗi nên nhánh này không thể đạt).

## Kết quả

| | Mốc | `DERIVED_V1` | `UNIFIED_V1` |
|---|---:|---:|---:|
| Câu chạy lại | — | 107 | 171 |
| Strict toàn dev (171) | 0,778 | 0,766 ✗ | **0,778** ✓ |
| Strict nhóm mục tiêu (118) | 0,847 | 0,822 ✗ | 0,839 ✓ |
| Strict DIRECT (37) | 0,892 | 0,919 ✓ | 0,919 ✓ |
| Câu hành vi đúng (16) | 6 | 6 ✓ | 6 ✓ |
| Thắng / thua (câu chạy lại) | — | 4 / 6 | 7 / 7 |
| Call trước bước sinh / câu (router + planner) | 1,63 | 1,70 | **1,00** |
| Tổng call / câu | 3,85 | 4,04 (+4,7%) ✗ | 3,29 (−14,6%) ✗ |
| Số câu bỏ planner | — | 0 | 101 |
| Lỗi router/planner | 0 | 0 | 0 |
| Route khớp mốc | — | 100% | 95,3% |
| **Gate** | | **Trượt** | **Trượt** |

Chi phí: `DERIVED_V1` 376 Qwen / 90 judge; `UNIFIED_V1` 516 Qwen / 152 judge (cap 500/150 và 900/250). Không lượt nào
dừng do cap.

## Sự cố và cách xử lý

`UNIFIED_V1` bị tắt ở câu 125/171 cùng phiên Claude Code (21/10 17:58). Dòng đáp án/judge còn nguyên; bộ đếm call (chỉ ghi
khi arm kết thúc) bị mất. Đã sửa harness để chạy tiếp (thư mục budget mới, freeze `e4-v2` nhập `e4-v1`) và chạy 46 câu còn
lại với bộ đếm live. Số call của 125 câu được **khôi phục** (lệch định nghĩa gốc, ghi trước khi chạy tiếp): router 1;
planner 1 nếu câu có retrieval BookRAG và kế hoạch router không dùng được (đọc từ phản hồi router lưu trong journal); call
bước sinh = call live trong journal nếu câu đi BookRAG, = của mốc nếu câu đi Hybrid. Độ nhạy: giảm tổng call 16,9% trên 46
câu đếm live và 13,7% trên 125 câu khôi phục — cả hai dưới 20%, kết luận không đổi. Phần call trước bước sinh (1,63 →
1,00) là chính xác tuyệt đối.

## Đọc kết quả

1. **Chồng trục giữa router và planner là có thật nhưng nhỏ về chi phí**: ở cấu hình này router đã gửi mọi câu tra cứu
   trực tiếp sang Hybrid, nên `DERIVED_V1` không bỏ được planner lần nào; thứ chồng nhau chỉ là `category` (quyết định DEEP).
2. **Gộp router + planner (`UNIFIED_V1`) giữ nguyên chất lượng** (strict dev bằng mốc, nhóm mục tiêu −0,008 trong dung sai,
   thắng 7/thua 7) và bỏ 38% call trước bước sinh, nhưng tổng call chỉ giảm 14,6% vì bước sinh/kiểm/sửa chiếm phần lớn → trượt
   ngưỡng 20% đã đặt trước. Giữ OFF.
3. Cho khóa luận: luận điểm "hai lớp phân loại chồng nhau" được xác nhận ở mức thiết kế; về đo lường, gộp hai lớp thành một
   call là khả thi mà không mất chất lượng, nhưng lợi ích chi phí khiêm tốn so với tổng pipeline.

## Giới hạn

- Chỉ dev; một phần số call được khôi phục (đã nêu độ nhạy); gold do agent soạn.
- `UNIFIED_V1` đổi prompt router nên 4,7% câu đổi route; so sánh là đầu-cuối, không tách riêng tác động của route.
