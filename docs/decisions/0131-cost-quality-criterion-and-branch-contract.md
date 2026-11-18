# ADR-0131: Tiêu chí chất lượng theo chi phí, hợp đồng hai nhánh và hướng sửa router (F44)

Trạng thái: ACCEPTED (user 17/11/2026) cho mục 1, 2, 4, 6; mục 3 (ngân sách) và 5 (router nhị phân) là thí nghiệm,
chọn sau khi đo. Sửa phần cấu hình của [ADR-0130](0130-configuration-e-promoted.md): B4 chỉ còn áp cho nhánh
Hierarchical. Không đổi corpus, model sinh, judge ADR-0119, LightRAG/RAPTOR.

## Bối cảnh

Phân tích dev-100 (tập con 100 câu test-v1 r5, nay là bộ dev theo F43; `D:/KLTN/test-v1-subset100/analysis-*.md`, 0 call):

- Adaptive 0,893 / 7,9 Qwen call / 91 s; ép Hybrid 0,853 / 4,25 / 58 s; ép Hierarchical 0,890 / 12,2 / 147 s.
  Adaptive − ép Hybrid +0,040 CI95 [−0,007; +0,092]; chọn nhánh theo router (điểm arm ép) 0,850 ≈ luôn Hybrid.
- Ở 24 KB Hybrid đủ căn cứ 83/89 câu, hợp hai nhánh 84; ở 6 KB 74 / 75 / hợp 80. Một quy chế 91–166 KB, nên 24 KB
  ≈ 15–26% quy chế áp dụng.
- Hai nhánh trùng chức năng: B4 (ADR-0125) đưa Khoản lân cận, phần dẫn và Điều được dẫn chiếu của 3 Điều đầu vào
  cả Hybrid; Hierarchical dùng 6 family đầu của Hybrid làm mồi (F38.2): 154/169 căn cứ Hierarchical tìm được nằm
  trong mồi, nhưng bỏ mồi chỉ mất 1–2/45 câu đủ căn cứ (F42).
- Router V10.1A chọn nhánh theo `reasoningType` L1–R5, `needsCalculation`, số Điều; 47% câu đi Hierarchical, không
  thêm điểm. Planner Hierarchical dùng `category`/`intent` kiểu BookRAG; intent quyết định cạnh graph được đi.

## Quyết định

1. **Tiêu chí thắng** của Adaptive là chất lượng theo chi phí. Chất lượng: Overall (judge ADR-0119) và recall căn cứ.
   Chi phí: số call Qwen, thời gian mỗi câu và kích thước ngữ cảnh trả lời. Mục tiêu: chất lượng hơn ép Hybrid với
   chi phí cao hơn, ngang ép Hierarchical với chi phí thấp hơn.
2. **Hợp đồng nhánh.** Hybrid = xếp hạng phẳng (dense + BM25 + RRF) trên đơn vị chia theo cấu trúc: giữ FAMILY_V1
   (Khoản kèm Điểm) và ARTICLE_MERGE_V1 (Điều ngắn nguyên Điều), không mở rộng. Hierarchical = điều hướng: B4, cây,
   dẫn chiếu, graph, giữ mồi F38.2. Cờ `ADAPTIVE_STRUCTURAL_PACKING=V1` từ nay chỉ áp cho nhánh Hierarchical.
3. **Ngân sách ngữ cảnh** của hệ thống chọn lại sau khi quét offline Hybrid ở 6/8/12/24 KB (F44 S2) và đo live; ghi
   quyết định bằng ADR riêng. LightRAG và RAPTOR **giữ 24 KB** (user: hệ thống dùng ngữ cảnh nhỏ hơn mà vẫn hơn là
   luận điểm mạnh hơn); báo cáo ghi rõ kích thước ngữ cảnh của từng hệ thống.
4. **Log** output router, kế hoạch planner (category/intent), mồi F38.2 và nguồn dense/BM25 của đơn vị ngữ cảnh vào
   bản ghi đo, không đổi hành vi.
5. **Router nhị phân** (thí nghiệm, profile mới, mặc định giữ V10.1A cho tới khi đo): router hỏi gói Hybrid có Điều
   nào quy định trực tiếp điều được hỏi không; không có thì Hierarchical, mặc định Hybrid. Nhãn đo: "ở ngân sách B,
   gói Hybrid thiếu căn cứ quyết định" sinh offline từ gold.
6. **Planner**: log trước; đổi intent hoặc bỏ cổng intent chỉ sau khi có số.
7. Self-consistency K3 (`USC_K3_V1`, 3 bản nháp + 1 call chọn) trên Hierarchical: **giữ bật** (user 17/11); không
   chạy lượt tắt K3.

## Hệ quả

- Ép Hybrid mất phần mở rộng B4: recall ép Hybrid giảm (F42 trên capability-v1, bỏ cả gộp Điều và B4: đủ căn cứ
  43 → 40/45); các câu đó là chỗ router phải chọn Hierarchical. Ép Hybrid là ablation của chính hệ thống, ranh giới
  chốt trước khi đo; LightRAG/RAPTOR không đổi.
- Số dev-100 cũ (cấu hình E) là hồ sơ; mọi so sánh sau đổi phải chạy lại ba hệ thống cùng cấu hình mới.
- Quay về: đặt lại B4 cho mọi nhánh bằng một cờ (mục Quay về trong code), router `V10_1A`.
