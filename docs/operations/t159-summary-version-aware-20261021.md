# T159 — Tổng hợp: Version-Aware Adaptive RAG (E1–E4, 20–21/10/2026)

Quyết định: [ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md). Báo cáo thành phần:
[E1](t159-e1-version-leakage-20261020.md) · [E2](t159-e2-official-ladder-20261021.md) ·
[E3](t159-e3-version-ablation-20261021.md) · [E4](t159-e4-router-planner-20261021.md).
Tài liệu này gom kết luận cho chương thực nghiệm của khóa luận. Mọi số liệu là đo trên dev hoặc mẫu phát triển; held-out
không dùng thêm vì không ứng viên nào đạt gate.

## Câu hỏi nghiên cứu

*Vì sao RAG có cấu trúc (BookRAG) thất bại trên quy chế đào tạo nhiều phiên bản (2010/2014/2022), và cần thành phần nào để
trả lời đúng?*

## C1 — Rò rỉ phiên bản là cơ chế thật, đo được

| Hệ | Câu có đơn vị sai quy chế trong top 5 | Câu con "theo Quy chế X" lấy đúng X |
|---|---:|---:|
| BookRAG gốc + Graph v2 (50 câu) | 64% | 42% |
| BookRAG gốc + Legal Rule Graph v1 (50 câu) | 74% | 40% |
| BookRAG paper-style (168 câu) | 20% (59% ở câu chỉ nêu khóa) | — |
| Adaptive của đề tài (309 câu) | 0,6% (2 câu, đã sửa bug) | — |

Cơ chế (kiểm trên paper và code `sam234990/BookRAG`): ER "trên một tài liệu" gộp khái niệm của ba quy chế thành một entity,
GT-Link chiếu entity về cây **không lọc phiên bản**, evidence **không mang nhãn** quy chế, và không có bước suy quy chế áp
dụng từ khóa/năm tuyển sinh. Đổi graph không giảm rò rỉ.

## C2 — Thành phần version-aware và tác dụng đo được

Mô hình: `B_V = (T_V, G, M, E_diff)` + bộ xác định phiên bản `R(q) → (V_q, mode)` + mặt nạ `M_V(e | V_s)` + nhãn phiên bản
+ ghép cặp `E_diff`.

**Thêm vào BookRAG gốc (E2, 50 câu, điểm kết luận của judge):**

| Bậc | Kết luận | Nhóm so sánh | Rò rỉ top 5 | Câu con đúng quy chế |
|---|---:|---:|---:|---:|
| Gốc + LRG | 0,48 | 0,18 | 0,43 | 0,40 |
| + nhãn phiên bản | **0,54** | **0,35** | 0,38 | 0,59 |
| + mặt nạ phiên bản | 0,44 | 0,35 | **0** | **1,00** |
| + ghép cặp E_diff | 0,50 | 0,24 | 0 | 1,00 |
| Adaptive của đề tài | 0,90 | 0,88 | ≈ 0 | — |

**Bỏ khỏi hệ của đề tài (E3, dev):**

| Ablation | Strict mốc → ablation | Rò rỉ top 5 | R@5 |
|---|---|---|---|
| Bỏ lọc quy chế ở retrieval (129 câu) | 0,868 → 0,822 (thắng 4/thua 10) | 0 → 0,58 | 0,91 → 0,84 |
| Bỏ suy quy chế từ khóa/năm (40 câu) | 0,900 → 0,900 | 0 → 0,63 | 0,91 → 0,80 |

**Kết luận C2:**

1. Mặt nạ phiên bản loại bỏ hoàn toàn rò rỉ ở BookRAG gốc nhưng **không tự làm tăng điểm đáp án**.
2. **Nhãn phiên bản trên evidence là thành phần có tác dụng rõ nhất** — ở code gốc (nhóm so sánh 0,18 → 0,35) và ở hệ của đề
   tài (bỏ suy quy chế làm retrieval lẫn 63% đơn vị sai quy chế nhưng bộ sinh vẫn chọn đúng phiên bản; citation sai quy chế
   ≈ 0).
3. Lọc theo quy chế ở retrieval vẫn cần: bỏ đi thì căn cứ đúng bị đẩy khỏi ngữ cảnh và strict giảm ~0,05.
4. Nhận biết phiên bản là **điều kiện cần nhưng không đủ**: phần lớn khoảng cách 0,48 → 0,90 giữa BookRAG gốc và hệ đề tài
   nằm ở chất lượng retrieval (R@5 0,25 so với 0,92) và bộ sinh có trích dẫn + kiểm chứng.

## C3 — Đánh giá có kiểm soát: kết quả âm được báo trung thực

| Ứng viên (OFF) | Kết quả | Lý do |
|---|---|---|
| Mặt nạ theo câu con (`SUBQUERY_V1`) | Trượt | Hệ đã không rò; strict 0,682 = 0,682 |
| + ghép cặp E_diff (`SUBQUERY_EDIFF`) | Trượt | Nhóm so sánh +0,042 nhưng 4 câu hành vi lỗi JSON (Qwen 4B) |
| Planner suy category từ router (`DERIVED_V1`) | Trượt | Planner không bỏ được lần nào; strict −0,012 |
| Router + planner một call (`UNIFIED_V1`) | Trượt | Chất lượng giữ nguyên; call trước bước sinh −38% nhưng tổng call −14,6% < 20% |

Graph thực thể (T144–T157) đóng góp ≈ 0 hoặc âm ở xếp hạng; graph hữu ích hơn ở vai ràng buộc cấu trúc (mặt nạ phiên bản,
ghép cặp phiên bản), nhưng ghép cặp gặp giới hạn định dạng của mô hình 4B.

**Về luận điểm "router và planner chồng trục"** (E4): đúng ở mức thiết kế — cả hai phân loại cùng trục độ phức tạp; ở cấu
hình đề tài, phần chồng chỉ là `category` (quyết định chế độ DEEP) vì router đã gửi câu tra cứu trực tiếp sang Hybrid. Gộp hai
lớp thành một call khả thi mà không mất chất lượng; lợi ích chi phí khiêm tốn.

## Thay đổi runtime trong T159

- Sửa bug "vào trường năm X" không được nhận là năm tuyển sinh (user duyệt 21/10): chỉ đổi pilot-204/210 (held-out, ghi là
  đã bị chạm). Ngoài ra cấu hình tốt nhất **không đổi**: V4 + `GRAPH_PRIOR_V1` + `PLAN_SOLVE_V1` + thinking DEEP.
- Mọi profile mới đều OFF: `ADAPTIVE_BOOKRAG_VERSION_SCOPE`, `ADAPTIVE_BOOKRAG_EDIFF`, `ADAPTIVE_PLAN_PROFILE`.

## Chi phí

E2 (bậc 0–3): 1.237 Qwen; E3: 476 Qwen / 235 judge; E4: 892 Qwen / 242 judge; cộng judge E2 ≤ 209. Trong envelope ADR-0111
mục 9. Không lượt nào dừng do cap.

## Giới hạn chung

- Mẫu dev/phát triển; nhiều so sánh cặp không có ý nghĩa thống kê (sign test p 0,18–0,63); không hiệu chỉnh đa so sánh.
- Qwen3.5-4B, reranker 0.6B (thay 4B của paper), sinh có thinking nên có dao động giữa lần chạy.
- Gold do agent soạn, chưa có chuyên gia pháp lý duyệt; held-out đã dùng 4 lần trước T159.
- Một phần số call E4 được khôi phục sau sự cố (độ nhạy cho cùng kết luận).

## Đề xuất còn mở (chờ user)

- Chẩn đoán lỗi `INVALID_JSON` khi prompt có khối `versionDiff` (ví dụ chỉ gửi khi có cặp thật trong top 5); nếu sửa được,
  E_diff có thể qua gate nhóm so sánh. Cần chạy live thêm.
