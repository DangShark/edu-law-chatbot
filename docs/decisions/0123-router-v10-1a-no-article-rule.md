# ADR-0123: Router V10.1A — router không nêu Điều nào thì đi Hierarchical (F29)

Trạng thái: ACCEPTED (user 14/11/2026). Thay phần router của [ADR-0120](0120-retrieval-reading-router-v10-1.md):
profile phục vụ đổi từ `V10_1` sang `V10_1A`. Prompt, schema, client có thinking và mọi luật khác của V10.1 giữ nguyên.
Bước phạm vi giữ theo [ADR-0122](0122-scope-extraction-regex-and-qwen.md). Không đổi hai nhánh, corpus, bộ chấm hay
capability-v1.

## Bối cảnh

- V10.1 chỉ được nêu `neededArticles` trong ≤ 8 Điều đầu của gói Hybrid. Router lỗi, không chắc hoặc không có bằng chứng
  thì về Hybrid. Câu có một Điều quyết định mà Hybrid xếp thấp vì thế dễ đi Hybrid, đúng nhánh vừa bỏ sót căn cứ.
- Đo 0 call trên v2.3: Điều gold nằm trong danh sách router ở 233/245 câu. Viết lại 48 câu tránh từ của Điều gold chỉ đẩy
  gold ra ngoài ở 2 câu, nên không lập được bộ "căn cứ khó tìm" tự nhiên.
- V10.1 thật trên 14 câu ẩn gold: 12 câu vẫn đi Hierarchical nhờ luật ≥ 2 Điều. 2 câu đi Hybrid sai, trong đó một câu
  router nêu 0 Điều.
- Phép thử đối chứng: 50 câu v2.3 nhãn Hybrid có một Điều gold, cố ý bỏ Điều gold khỏi truy xuất. Kết quả trong
  `D:/archive-KLTN/edu-law-chatbot-dev-20261114/tmp/f29/counterfactual*/` ([F30](../operations/repo-cleanup-20261114.md)).

| Router | Đối chứng → Hierarchical | v2.3: tỉ lệ Hybrid | Ngoài phạm vi giữ | Gate |
|---|---|---|---|---|
| V10.1 | 30% | 43,0% | 19/20 | — |
| V10.2 (tiêu đề hạng 9–30 + "Điều quyết định có trong danh sách"), có thinking | 90% / 86% | 50,9% (+7,9) | 18/20 | G1, G2 đạt; G3 trượt |
| V10.1A (luật code, mô phỏng trên output V10.1) | 44% | 43,0% (0 câu đổi) | 19/20 | không hồi quy |

- Hierarchical lấy được Điều gold bị Hybrid bỏ sót ở 13/14 câu tự nhiên (G2).
- V10.2 trượt G3 vì nêu ít Điều hơn: ở 20/21 câu nhãn Hierarchical bị chuyển sang Hybrid, V10.2 nêu ít Điều hơn V10.1.
- Lượt V10.2 và V10.2B đầu tiên chạy nhầm client không thinking (lỗi F29.B, đã sửa bằng `THINKING_PROFILES`). Số của hai
  lượt đó chỉ là hồ sơ.

## Quyết định

1. `RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] = "V10_1A"`.
2. V10.1A = V10.1, thêm một luật trong code: câu trong phạm vi mà router không nêu Điều nào (`neededArticles` rỗng), và
   V10.1 đã chọn Hybrid, thì đi Hierarchical (`reason = STRUCTURAL_CONTEXT`, trace `neededArticleCount = 0`).
3. V10.1 giữ trong code làm đường quay về (một biến môi trường). V10.2, V10.2B và công cụ đo `router_reach`,
   `router_counterfactual` nằm trong tag Git `dev-history-20261114` (F30), không còn trong `main`.

## Hệ quả và giới hạn

- Luật chỉ bắt kiểu lỗi "router nêu 0 Điều". Không bắt kiểu "router nêu nhầm một Điều không chứa quy định" (bench-232).
- Đối chứng là mô phỏng (bỏ gold khỏi truy xuất), không phải phân bố câu tự nhiên. v2.3 đã được dùng nhiều lần cho router.
- Chưa đo độ dao động của V10.1 giữa hai lần chạy. Kiểm live 14/11 cho thấy một câu smoke (q2) đổi nhánh giữa hai lần chạy
  mà không liên quan luật mới.
- Kiểm live profile phục vụ (10 call): câu tự nhiên viết lại từ bench-065 chuyển sang Hierarchical; q1, q3, q4 không đổi.
- Tổng call F29: 1.529 (ngân sách user duyệt: 800 + 400 + 400).
