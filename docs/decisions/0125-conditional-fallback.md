# ADR-0125: Adaptive + Conditional Fallback

Trạng thái: B4 PROMOTED, B5/B6/B8 KHÔNG PROMOTE (user 16/11/2026, [ADR-0130](0130-configuration-e-promoted.md)).
B4 (`ADAPTIVE_STRUCTURAL_PACKING`) phục vụ; code B5/B6/B8 (`sufficiency.py`, `ADAPTIVE_CONDITIONAL_FALLBACK`) đã gỡ khỏi
main, giữ ở tag cục bộ `dev-history-20261116` (commit `fc776b3`). Thiết kế gốc (15/11): triển khai sau flag, OFF tới khi đo trên dev. Bổ sung
[ADR-0123](0123-router-v10-1a-no-article-rule.md): router, hai nhánh và verifier giữ nguyên.

## Bối cảnh (đo offline trên capability-v1, 0 call)

- Trên 100 câu có cả hai nhánh, hợp gold của hai nhánh chỉ tăng allFound 75 → 78/90; oracle chọn câu trả lời tốt hơn
  0,700 → 0,747. Trần lợi ích của việc chuyển nhánh nhỏ.
- 126 đơn vị gold bị thiếu (52 câu): 58 là Khoản anh em của một Điều đã lấy, 9 là phần cha, 3 bị dẫn chiếu, 56 không
  liên hệ cấu trúc.
- Luật "còn Khoản chưa lấy" kích hoạt 268/270 câu → không dùng được làm trigger.
- Mở trọn 3 Điều đầu trong 24 KB: +13 câu đủ gold, −3. Đặt chúng ở **đầu** ngữ cảnh đẩy gold xuống sâu ở 105/168 câu
  đang đúng; câu sai có gold sâu hơn câu đúng (sau 6 KB: 43% so với 15%), nên phải nối vào **cuối**.
- Số lượt Qwen hiện tại: Hybrid 3–8 (điển hình 4), Hierarchical 8–16 (điển hình 12).

## Quyết định

1. **B4 đóng gói cấu trúc (luôn bật khi flag ON, cả hai nhánh):** sau khi nhánh chọn xong ngữ cảnh, nối vào cuối các
   đơn vị láng giềng của 3 Điều đứng đầu (phần dẫn của Điều, Khoản anh em, Điều được dẫn chiếu tường minh) chưa có
   trong ngữ cảnh; cắt đuôi để giữ trần 24 KB. 0 call.
2. **B5 kiểm đủ (1 lượt Qwen planner, không thinking, JSON):** liệt kê điều kiện/khái niệm trong câu hỏi và căn cứ chưa
   được chứng minh, căn cứ được dẫn chiếu mà chưa có; cộng tín hiệu tất định: Điều trong `neededArticles` của router
   chưa có trong ngữ cảnh. Không dùng điểm RRF làm tín hiệu chính.
3. **B6 bổ sung nhánh còn lại (tối đa 1 lần):** đang Hierarchical → gộp đầu gói Hybrid (đã có từ bước trước router,
   0 call); đang Hybrid → chạy Hierarchical (~5 call). Gộp trong cùng 24 KB: giữ đầu gói nhánh chính, xen đầu gói nhánh
   phụ, khử trùng theo cây.
4. **B8:** verifier FAIL vì claim không có căn cứ và B6 chưa chạy → chạy B6 một lần rồi sinh lại.
5. B4 là bước dùng chung: áp như nhau cho Adaptive và hai nhánh ép. B5/B6/B8 chỉ áp cho Adaptive, vì nhánh ép
   theo định nghĩa chỉ dùng một nhánh (sửa 15/11 khi triển khai). LightRAG/RAPTOR giữ nguyên.
6. Đo offline B4 trên dev (phát lại ngữ cảnh lượt 14/11, khớp gold bằng bộ chấm, bỏ T7/T8/T9, 225 câu): mở 3 Điều
   đầu, có cắt đuôi cho láng giềng cục bộ → +10/−4 câu đủ gold; chỉ thêm Điều được dẫn chiếu khi còn chỗ (không cắt
   đuôi vì nó) → **+8/−2**. Chọn biến thể sau. Flag: `ADAPTIVE_STRUCTURAL_PACKING=OFF|V1`,
   `ADAPTIVE_CONDITIONAL_FALLBACK=OFF|V1`.

## Đo và chuyển đổi

- Trên dev: Adaptive gốc, +B4, +B4+B5/B6/B8, ép Hybrid +B4, ép Hierarchical +B4; cùng 24 KB. Chỉ số riêng: tỉ lệ kích
  hoạt, độ chính xác kích hoạt (lượt đầu thật sự thiếu gold), mức tăng, số câu đúng bị làm sai, call và độ trễ.
- Cần user duyệt ngân sách riêng cho lượt đo này (toàn dev ~3.000 Qwen + 300 judge mỗi arm).
- Chi phí dự kiến: +1 call mọi câu; Hybrid kích hoạt fallback ~10 call; xấu nhất ~17–18 call.
- Quay về: flag OFF.

## Kết quả đo dev F35.4 (15/11/2026)

- 100 câu phân tầng (seed 20261114), chạm trần 1.100 Qwen ở 96 câu; chấm 81 câu sau khi bỏ T7/T8
  ([ADR-0128](0128-drop-t7-t8-from-evaluation.md)). Overall 0,794 → 0,864 so với Adaptive 14/11 (+0,070, CI95 bootstrap
  theo câu [+0,016; +0,132], 10 lên/4 xuống); hơn ép Hybrid (+0,078) và ép Hierarchical (+0,099) trên cùng câu.
- B5 báo thiếu 70/81 câu (86%), nên B6 gần như luôn chạy; Qwen ×1,42 (11,1 so với 7,8 call/câu).
- Chưa promote: chờ user; chốt trên test-v1. CI chưa gồm nhiễu chạy lại.
