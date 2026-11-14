# ADR-0120: Router đọc câu hỏi + retrieval trước khi chọn nhánh (V10.1)

Trạng thái: ACCEPTED và ĐÃ PROMOTE (user 09/11/2026, sau khi xem số đo bên dưới). **Profile phục vụ đã được
[ADR-0123](0123-router-v10-1a-no-article-rule.md) thay bằng `V10_1A` ngày 14/11/2026** (V10.1 + một luật code); phần
dưới đây là hồ sơ của V10.1. `RESEARCH_PROFILE_ENVIRONMENT` dùng router V10.1;
cấu hình router V7 giữ tên `RESEARCH_PROFILE_V7_ENVIRONMENT`. ADR này thay phần router của mục 1 và mục 6 của ADR-0119. Không đổi
kiến trúc Adaptive, hai nhánh, corpus, gold, judge, benchmark niêm phong. Task: F21 trong `tasks/todo.md`.

## Bối cảnh

Router V7 đạt 77,6% đúng nhánh trên 245 câu có căn cứ của v2.3, user cần số dễ bảo vệ hơn. Lỗi chủ yếu do thông tin cần để phân
loại nằm trong quy chế, không nằm trong câu hỏi. Các hướng đã đo trên v2.3 (chỉ đúng nhánh, 0 judge):

| Hướng | Đúng nhánh | Held-out | Ghi chú |
|---|---|---|---|
| V7: LLM + câu hỏi | 0,776 | 0,746 | hiện hành |
| V9: LLM + câu hỏi + 1.000 byte mỗi Điều | 0,833 | 0,836 | ngoài phạm vi 17/20 |
| Sau trả lời: Hybrid trả lời trước, kiểm tra phụ thuộc có thinking + luật số mới | 0,873 (mô phỏng) | 0,861 | trả lời thử; câu chuyển nhánh trả lời hai lần |
| Kiểm tra hai chiều sau trả lời | 0,869 | 0,852 | 125/245 câu sang Hierarchical |
| V10 đúng thiết kế (có `certain`) | 0,539 | 0,492 | `certain` vô nghĩa, 129/245 câu về Hybrid mặc định |
| V10 bỏ qua `certain` | 0,837 | 0,803 | ngoài phạm vi 20/20 |

Mục tiêu 90% do user đặt không đạt ở phương án nào. Trần phân tích: 17/34 câu sai của phương án sau trả lời có câu trả lời Hybrid
đúng với một Điều nên không để lại dấu hiệu; nhãn gold đo kiểu suy luận, lệch số Điều gold ở 36/245 câu (R4 27).

## Quyết định

1. **Luồng:** câu hỏi → retrieval Hybrid (không gọi LLM) → router → một nhánh → trả lời. User chọn luồng này thay phương án sau
   trả lời, chấp nhận số thấp hơn vì đúng kiến trúc khóa luận mô tả. Khóa luận nêu cả hai con số.
2. **Router V10.1** (`RouterProfile.V10_1`), một lượt LLM có thinking, đọc nguyên văn top 8 Điều trong context Hybrid 24 KB.
   Output: `outOfScope`, `neededArticles`, `needsCalculation`, `reasoningType`.
3. **Code quyết nhánh:** ngoài phạm vi → `GENERAL_LLM` (qua `ADAPTIVE_SCOPE_GUARD`); Hierarchical khi kiểu R1–R5, hoặc cần tính,
   hoặc LLM nêu từ hai Điều; còn lại Hybrid.
4. **Trường hợp xấu nhất về Hybrid:** output lỗi, lỗi provider, retrieval rỗng. Không có mục "không chắc" vì đã đo là vô nghĩa,
   giống confidence tự khai.
5. **Đồ thị không quyết nhánh trong router:** cạnh nối giữa các Điều LLM nêu chỉ ghi trace (`neededArticlesJoined`). Đo trên 103 câu
   LLM nêu từ hai Điều: lọc bằng cạnh trực tiếp loại 24 câu gold Hierarchical để tránh 6 câu gold Hybrid. Đồ thị vẫn là lõi nhánh
   Hierarchical.
6. **Không thêm reranker** (giữ ADR-0119 mục 5): Điều gold đã có trong danh sách ở 96% số câu.

## Số đo và giới hạn

- Luật V10.1 ghép từ output V10 đã lưu: 213/245 = 0,869 (dev 0,894; held-out 0,844), sai 12, sót 20. Luật được chọn sau khi đã xem cả
  held-out, prompt rút gọn chưa đo. **Đây chưa phải số của V10.1.** Số v2.3 thật lấy từ arm `FULL_V10_1`, số báo cáo lấy từ bộ niêm
  phong theo ADR-0118.
- Chỉ đo một lượt; độ lặp lại của LLM chưa đo. Prompt viết từ taxonomy, nhưng người viết đã đọc các câu sai trên v2.3.
- Không có bằng chứng router làm tăng điểm câu trả lời: ép toàn bộ Hybrid đạt Overall 0,9415 so với V7 0,917; 34 câu sai nhánh của
  phương án sau trả lời vẫn Overall 0,961. Câu hỏi "sao cần router" vẫn phải trả lời trong khóa luận.
- Chi phí đo ở V10: khoảng 11 giây router cho mọi câu, khoảng 6.000 token mỗi lượt. Thinking từng chạy tới 16.384 token, khoảng 145
  giây ở một prompt khác (3/245 câu), chưa gặp ở V10; khi đó router về Hybrid.

## Kết quả đo arm `FULL_V10_1` (09/11/2026, prompt `3bb755e0…`)

| | V7 | V10.1 | Ép Hybrid |
|---|---|---|---|
| Đúng nhánh (245) | 190 = 0,776 | **216 = 0,882** | 108 = 0,441 |
| Dev / held-out | 0,805 / 0,746 | 0,886 / 0,877 | |
| Overall | 0,917 | 0,9224 | 0,9415 |
| Strict | 0,8939 | 0,898 | 0,9184 |
| End-to-End (265) | 0,9044 | 0,9132 | 0,9233 |
| Thiếu căn cứ (20) | 15 | 16 | 14 |

- So V7 về nhánh: đúng thêm 39, mất 13, p=0,0004. Mục tiêu 90% không đạt, thiếu 5 câu. 0 fallback trên 265 câu.
- Không có bằng chứng router làm tăng điểm: strict 4/3, p=1,0. Chênh Overall so V7 đến từ 2 câu lỗi API của V7; bỏ 2 câu đó 0,9218 so với 0,9246.
- Chi phí: router 10,6 giây, ~5.830 token mỗi lượt (V7 1,1 giây). Ước tính request thật ~70–75 giây, ~7 Qwen (V7 ~55 giây, ~6), chưa đo trọn vì phần lớn câu trả lời phát lại từ journal.
- Ngoài phạm vi: bộ 265 câu không có nhóm này, 0 câu báo nhầm. Đo riêng 20 câu cũ qua router thật: 19/20 vào `GENERAL_LLM` (V7 20/20). bench-019 do LLM giữ lại, đi Hybrid; câu trả lời cuối chưa đo.
- Chưa đo: độ lặp lại. Nhãn kiểu của LLM khớp gold 154/245, không chọn R3 lần nào; nhánh đúng chủ yếu nhờ luật từ hai Điều.

## Hệ quả

- Sau V10.1 không tinh chỉnh router trên v2.3 nữa.
- V9, V10, tầng hai sau trả lời, kiểm tra hai chiều giữ làm thí nghiệm, mặc định OFF, để tái lập số đo; không thuộc cấu hình phục vụ.
- Các arm `FULL_SYSTEM`, `FULL_SYSTEM_V2`, `FULL_HYBRID_ONLY`, `FULL_TWO_TIER` và harness phụ thuộc giữ router V7 qua `RESEARCH_PROFILE_V7_ENVIRONMENT`; `freeze.json` đã lưu vẫn khớp định nghĩa.
- Quay về: `ADAPTIVE_ROUTER_PROFILE=V7`. Bước kế: user tuyên bố đóng băng (T164-R), rồi chạy benchmark niêm phong theo ADR-0118.
