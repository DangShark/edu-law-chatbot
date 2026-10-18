# ADR-0102: Chọn router bằng thực nghiệm và sinh đáp án có graph cho nhánh BookRAG (T145)

Trạng thái: ACCEPTED (user chốt hướng 17/10/2026); mọi profile mới OFF tới khi đạt gate dev.
Kế thừa [ADR-0100](0100-graph-v2-structured-upgrade.md), [ADR-0101](0101-bookrag-graph-usage-and-ranking.md).

## Bối cảnh

- Ý tưởng gốc của đề tài: Hybrid xử lý câu tra cứu đơn giản; BookRAG (Hierarchy) xử lý câu xuyên
  văn bản, nhiều liên kết, suy luận/tính toán. Hiện router V2 gửi 268/268 câu sang Hybrid.
- T144D2 (dev, 0 LLM mới): BookRAG mới (text-first, subquery chỉ mở rộng ứng viên) cho kết quả trùng
  từng câu với Hybrid ở câu một văn bản (DIRECT 37, SCENARIO 59) và hơn Hybrid ở câu xuyên văn bản
  (SYNTHESIS R@5 .889 vs .833). Biến thể graph-pool bằng R@5/MRR và FCR cao hơn → chọn (user: chọn
  nếu là bản tốt nhất).
- Graph không giúp xếp hạng top-5 (β, λ không có lợi); vai trò đo được là mở rộng ứng viên.
- Tầng đáp án là nút thắt lớn hơn: T140 dev (COMPACT_V2, judge DeepSeek) strict .674 tổng, DIRECT
  .892, SYNTHESIS .621, SCENARIO .746 trong khi R@5 ≈ .94.
- Mentor gợi ý đưa graph/mapping/entity vào prompt sinh đáp án và dùng kỹ thuật prompt như
  in-context learning, Plan-and-Solve.

## Quyết định

1. **Retrieval BookRAG:** `GRAPH_PRIOR_V1` với graph-pool (β 0, subquery 0, λ 0, pool) ghi vào
   `configs/retrieval/bookrag-ranking-v1.yaml`; Graph v2 bundle cho nhánh BookRAG khi chạy profile.
2. **Router chọn bằng thực nghiệm, không định trước:** ứng viên V3 (chỉ câu so sánh nhiều quy chế →
   BookRAG) và V4 (theo ý tưởng gốc: tra cứu đơn giản → Hybrid; xuyên văn bản, nhiều quy định, tình
   huống/tính toán, dẫn chiếu → BookRAG). Chọn theo đầu-cuối trên dev (retrieval không giảm quá dung
   sai ADR-0101 so Hybrid T141, rồi điểm đáp án judge cao hơn). Router vẫn là LLM (Qwen); nhãn loại
   câu của gold chỉ dùng để chấm/phân tích, không vào runtime.
3. **Sinh đáp án nhánh BookRAG có cấu trúc (profile mới, OFF):**
   - `GRAPH_CONTEXT`: khối "bản đồ căn cứ" dựng tất định từ Graph v2 + mapping, chỉ gồm quan hệ có cả
     hai đầu nằm trong context: bảng đối chiếu phiên bản (`CORRESPONDS_TO`), ngoại lệ/phạm vi
     (`EXCEPTION_TO`, `APPLIES_TO`), dẫn chiếu (`REFERS_TO`), định nghĩa (`DEFINED_IN`); mỗi dòng
     trỏ mã bằng chứng E#; có giới hạn số dòng; ghi rõ là gợi ý cấu trúc, chỉ văn bản gốc là căn cứ.
   - `PLAN_SOLVE`: các bước xác định quy chế áp dụng → liệt kê điều kiện/ngưỡng → tính (dòng
     "Phép tính:" để verifier số học có sẵn kiểm tra) → kết luận có trích dẫn.
   - `FEW_SHOT`: 1–2 ví dụ ngắn mỗi dạng, tự viết, không lấy từ held-out.
   Nhánh Hybrid giữ prompt hiện hành. Baseline đáp án A0 = `COMPACT_V2` (ADR-0098).
4. **Đánh giá đáp án:** Qwen3.5-4B (EmpirioLabs) cho router, planner, sinh đáp án; judge là
   DeepSeek V4.1 Flash qua API chính thức (`deepseek-flash`, temperature 0, prompt hash đã khóa,
   `edu_law_eval.judge_provider`). Judge vẫn là provisional (đã ghi nhận false PASS): kèm audit nguồn
   mẫu ngẫu nhiên mù tên biến thể. Thêm kiểm tất định (trích dẫn hợp lệ, phép tính đúng).
5. Chọn trên dev; held-out chạy một lần sau khi khóa, cần user duyệt riêng.

## Gate

- Đáp án: biến thể được nhận khi strict judge trên dev (nhóm câu đi BookRAG) cao hơn A0, không giảm
  ở DIRECT, không tăng lỗi trích dẫn tất định; báo theo trục citation/reasoning/conclusion.
- Router: không giảm retrieval quá dung sai ADR-0101 so Hybrid T141; giữa V3/V4 chọn bản có strict
  judge đầu-cuối cao hơn trên dev, hòa thì chọn bản gần ý tưởng gốc hơn (V4) nếu không kém metric nào.

## Hệ quả

- Graph/mapping có vai trò ở hai chỗ đo được riêng: mở rộng ứng viên (retrieval) và bản đồ căn cứ
  cho LLM (generation). Báo cáo tách đóng góp từng phần.
- Không fine-tune, không ACD, không đổi corpus/gold/scorer/embedding/Hybrid.

[Task plan T145](../../tasks/t145-adaptive-routing-graph-generation-plan.md)
