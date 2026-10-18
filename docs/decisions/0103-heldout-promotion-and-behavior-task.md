# ADR-0103: Held-out một lần cho cấu hình T145, promote khi đạt; tách task câu hành vi (T147/T148)

Trạng thái: ACCEPTED (user duyệt 18/10/2026). Kế thừa [ADR-0102](0102-adaptive-routing-and-graph-augmented-generation.md).

## Bối cảnh

T145 chọn trên dev: router V4 + Hybrid T141 + BookRAG `GRAPH_PRIOR_V1` graph-pool (Graph v2) + sinh đáp
án nhánh BookRAG `COMPACT_V2` + `PLAN_SOLVE_V1`. Chọn và đo cùng trên dev nên cần held-out. Câu hành
vi (cần hỏi lại / không đủ căn cứ) đúng 3/16 trên dev, có từ trước T145.

## Quyết định

1. **T147 — held-out một lần** (159 câu held-out của `t140-split-v1`: 143 grounded + 16 hành vi). Đây là
   lần dùng thứ hai của 143 câu grounded (lần đầu: retrieval T141); báo cáo phải ghi rõ. Cấu hình khóa
   bằng hash và phải trùng freeze dev T145.
   - Retrieval: Adaptive V4 (router Qwen thật) trên 143 câu grounded; mốc = Adaptive T141 held-out đã lưu
     (Hybrid FAMILY_V1 + ARTICLE_MERGE_V1; router V2 gửi mọi câu sang Hybrid).
   - Đáp án đầu-cuối trên 159 câu: ứng viên = cấu hình T145; mốc = cấu hình T141 + `COMPACT_V2`. Judge
     DeepSeek `deepseek-flash` API chính thức, temperature 0, prompt hash đã khóa.
2. **Tiêu chí đạt (khóa trước khi chạy):**
   - R1: R@5 và MRR@5 của ứng viên ≥ mốc; FCR ≥ mốc − 0,006 (dung sai ADR-0101).
   - A1: strict đáp án (143 câu grounded) của ứng viên > mốc.
   - A2: strict nhóm DIRECT của ứng viên ≥ mốc.
   - A3: số câu hành vi đúng của ứng viên ≥ mốc.
   Đạt khi R1, A1, A2, A3 cùng đúng. Báo thêm paired bootstrap (mô tả, không thay tiêu chí).
3. **Promote khi đạt (user chốt):** cấu hình T145 thành mặc định runtime; giữ đường quay về bằng một biến
   môi trường đưa toàn bộ profile về hành vi cũ. Không đạt → giữ OFF, báo cáo, không chạy lại held-out.
4. **T148 — câu hành vi** là task riêng, làm sau T147: phân tích + thiết kế + đo chỉ trên dev; không dùng
   held-out để chỉnh. Có ADR riêng khi chọn giải pháp.
5. **Envelope T147:** ≤ 1.700 Qwen (retrieval ≤ 300; đáp án ≤ 1.400), ≤ 350 DeepSeek; ≤ 20 Qwen/câu;
   không retry cả câu, không reset counter; dừng khi lỗi auth/config hoặc 3 lỗi transport liên tiếp.

## Bổ sung 18/10/2026 — dataset đã sửa bởi T146 (rà gold, user duyệt)

Mã T146 đã dùng cho việc rà nội dung bộ 300 câu (sửa 16 câu tại chỗ, hash `ada60627…` → `5d94e440…`,
caseId/split không đổi; user chốt các phép đo tiếp theo dùng dataset mới và không chấm lại T140–T145).
Vì vậy held-out đổi mã thành T147, câu hành vi thành T148. Freeze vẫn bắt code/cấu hình trùng freeze
dev T145; dữ liệu được kiểm theo chuỗi sửa đổi đã ghi (lock = hash mới, split.sourceRevision trỏ hash
dev). Mốc retrieval T141 held-out được **chấm lại trên dataset mới** từ evidence đã lưu (0 LLM), sau
khi kiểm parity: chấm bằng dataset cũ phải trùng điểm đã lưu từng câu. Tiêu chí R1/A1–A3 không đổi.

## Kết quả 18/10/2026

R1 đạt; A2 không đạt (DIRECT 37/40 vs 38/40, cố định dù nhánh mốc dừng ở 138/159 vì lỗi transport).
Theo quyết định 3: không promote, không chạy lại held-out. [Báo cáo](../operations/t147-heldout-20261018.md).

## Hệ quả

- Không đổi corpus, gold, scorer, model, embedding, Graph v2, Tree.
- Kết quả held-out là lần đo cuối cho cấu hình này; mọi thay đổi sau (T148) cần tập đánh giá mới hoặc chỉ
  báo trên dev.

[Task plan T147/T148](../../tasks/t147-heldout-promotion-plan.md)
