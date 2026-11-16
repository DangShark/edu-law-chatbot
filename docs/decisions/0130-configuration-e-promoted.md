# ADR-0130: Cấu hình E là cấu hình chính thức để đóng băng và chấm test-v1

Trạng thái: ACCEPTED (user 16/11/2026). Sửa profile phục vụ của [ADR-0120](0120-retrieval-reading-router-v10-1.md) /
[ADR-0123](0123-router-v10-1a-no-article-rule.md); promote F38.1–F38.3 của
[ADR-0127](0127-f38-retrieval-graph-and-condition-fixes.md); giữ Graph v3 r4b của
[ADR-0129](0129-frozen-graph-v3-r4b.md).

## Bối cảnh

Đo 50 câu dev capability-v1 (bỏ T7/T8, seed 20261115, judge ADR-0119; `D:/KLTN/capability-v1-f38-50/comparison.md`):

| Lượt | Cấu hình | Overall | Recall căn cứ | Qwen/câu |
|---|---|---|---|---|
| Adaptive 14/11 | profile phục vụ cũ, graph r3 | 0,800 | 0,922 | 8,3 |
| A (2 lần) | ép Hierarchical + F38.1/F38.2/B4, r3 | 0,873 | 0,961 | ~12 |
| B | Adaptive + F38.1/F38.2/B4 + F38.5 + calculator V2, r3 | 0,793 | 0,967 | 8,7 |
| E | Adaptive + F38.1/F38.2/B4, r4b | 0,860 | 0,978 | 8,1 |

Mọi khác biệt cặp của E có CI95 chứa 0 (E − Adaptive 14/11 +0,060 [−0,033; +0,160]). Căn cứ chọn E: ba sửa đều 0 call
và có cơ chế riêng (recall tăng; A trên r3 cũng tăng so với ép Hierarchical cũ), không nhóm câu nào giảm có ý nghĩa,
và chi phí thấp hơn ép Hierarchical khoảng một phần ba. Phân tích F38.8/F38.9 (todo): router không phải nguyên nhân
mất điểm; 6/7 điểm E mất nằm ở câu đã đủ căn cứ (lỗi suy luận của model sinh 4B); user chấp nhận trần bước sinh, giữ
router V10.1A.

## Quyết định

1. `RESEARCH_PROFILE_ENVIRONMENT` (profile phục vụ, dùng cho app và cho cả ba arm Adaptive / ép Hybrid / ép
   Hierarchical) ghi ba khóa `CONFIGURATION_E_KEYS`:
   - `ADAPTIVE_RETRIEVAL_QUERY=APPLICABILITY_STRIPPED_V1` (F38.1);
   - `ADAPTIVE_HIER_TEXT_SEEDS=HYBRID_SEEDS_V1` (F38.2);
   - `ADAPTIVE_STRUCTURAL_PACKING=V1` (F38.3 = B4 của ADR-0125).
   Các bước đã đo, không promote — F38.5 (`ADAPTIVE_CONDITION_CHECK`), máy tính server (`ADAPTIVE_CALCULATOR`),
   conditional fallback B5/B6/B8 (`ADAPTIVE_CONDITIONAL_FALLBACK`), trích cặp cạnh DeepSeek F38.4 — user 16/11 chọn
   gỡ khỏi main, giữ ở tag cục bộ `dev-history-20261116` (commit `fc776b3`); runtime không còn đọc ba biến này. Trace B4 đổi tên `conditionalFallback.packing` →
   `structuralPacking`. Dấu vân tay runtime phục vụ (mọi prompt/flag, 0 call) trùng trước/sau khi gỡ, chỉ mất hai
   thuộc tính vốn `None`.
2. Graph v3 giữ r4b (user 16/11 chọn phương án giữ và công bố nguồn gốc, xem ADR-0129 mục phát hiện F38.10).
3. Router V10.1A, model sinh `qwen3-5-4b`, ngữ cảnh 24 KB, prompt sinh/kiểm, self-consistency chỉ nhánh Hierarchical:
   không đổi.
4. `RESEARCH_PROFILE_V7_ENVIRONMENT` không đặt sáu khóa này (mặc định OFF) → các arm V7 lịch sử không đổi.
5. Sửa kèm (F39.2): `config_sha256` của run manifest chỉ băm khóa của profile và các biến `ADAPTIVE_*`, không băm cả
   `os.environ` (đổi shell trước đây làm đổi hash và chặn resume). Hash của các run trước 16/11 dùng công thức cũ.

## Hệ quả

- Số đo trên capability-v1 là số trên tập đã dùng để chỉnh (dev); kết luận cuối chỉ lấy từ test-v1 r4.
- So E với Adaptive 14/11 gộp ba sửa và graph r4b; tác dụng riêng của sửa đo bằng A (r3) so với ép Hierarchical cũ.
- Đường quay về: bỏ ba khóa khỏi profile (hoặc đặt từng khóa về `OFF`) và đặt `ADAPTIVE_GRAPH_V3_RELEASE` về r3.
- Tái lập arm B, Fallback F35.4, calculator: checkout tag `dev-history-20261116`.
- Kiểm: test hợp đồng profile (`test_router_v10_1`, test từng flag), dựng runtime phục vụ offline 0 call xác nhận
  query lọc, B4 và bộ mồi Hybrid được nối, calculator/sufficiency tắt.
