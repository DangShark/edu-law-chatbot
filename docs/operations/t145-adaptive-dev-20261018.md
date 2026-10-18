# T145 — Chọn router và sinh đáp án có cấu trúc cho nhánh BookRAG (dev, 17–18/10/2026)

Quyết định: [ADR-0102](../decisions/0102-adaptive-routing-and-graph-augmented-generation.md) ·
Kế hoạch: [T145](../../tasks/t145-adaptive-routing-graph-generation-plan.md). Receipt:
`tmp/t145/dev-v1/` (freeze, retrieval, answers, end2end, blind-audit). Chỉ dev (T140 split);
held-out chưa chạy.

## Cấu hình được chọn trên dev

- Router **V4** (ý tưởng gốc: tra cứu đơn giản → Hybrid; xuyên văn bản, tình huống/tính toán,
  dẫn chiếu → BookRAG).
- Hybrid T141 (FAMILY_V1 + ARTICLE_MERGE_V1) không đổi.
- BookRAG `GRAPH_PRIOR_V1` graph-pool trên Graph v2 (`configs/retrieval/bookrag-ranking-v1.yaml`).
- Sinh đáp án nhánh BookRAG: `COMPACT_V2` + **`PLAN_SOLVE_V1`**; Hybrid giữ `COMPACT_V2`.

Mọi profile vẫn OFF mặc định; chưa promote.

## Kết quả

LLM: Qwen3.5-4B (EmpirioLabs) cho router/clarification/planner/sinh đáp án; judge DeepSeek
`deepseek-flash` API chính thức, temperature 0. Tổng 2.405 Qwen / 622 DeepSeek (envelope 3.700 / 800),
0 lần dừng.

**T145F — retrieval, 125 câu grounded (router thật):**

| | R@5 | MRR@5 | FCR | Câu đi BookRAG |
|---|---:|---:|---:|---|
| Adaptive V3 | 0,9503 | 0,9369 | 0,9950 | 29 (đúng 29 câu so sánh) |
| Adaptive V4 | 0,9503 | 0,9369 | 0,9950 | 77 (29 so sánh, 44/59 tình huống, 4/37 tra cứu) |
| Hybrid T141 | 0,9373 | 0,9345 | 0,9990 | 0 |

FCR thấp hơn Hybrid 0,004 nằm trong dung sai user duyệt (0,006).

**T145G — 5 cách sinh đáp án, 77 câu V4 gửi BookRAG, cùng retrieval (memo):**

| Nhánh | Strict | Thắng/thua so A0 | So sánh | Tình huống | DIRECT (4) |
|---|---:|---|---:|---:|---:|
| A0 COMPACT_V2 | 0,675 | — | 0,724 | 0,614 | 4/4 |
| A1 + bản đồ căn cứ (graph) | 0,714 | 7/4 | 0,690 | 0,705 | 4/4 |
| A2 + Plan-and-Solve | 0,805 | 12/2 | 0,759 | 0,818 | 4/4 |
| A3 + few-shot | 0,792 | 15/6 | 0,724 | 0,841 | 3/4 |
| A4 tất cả | 0,818 | 14/3 | 0,793 | 0,841 | 3/4 |

Gate (strict > A0, không giảm DIRECT, không tăng verifier FAIL): chỉ A2 PASS. A4 trượt vì
pilot-224 (thiếu điều kiện điểm, lỗi thật); A1 tăng verifier FAIL 4 → 6.

Audit mù 24 mẫu (A0/A2/A4, seed 20261018, primary AI): khớp judge 22/24; 2 lệch là judge chấm
đạt cho đáp án thiếu ý, đều thuộc A0 — judge không thiên vị nhánh mới.

**T145H — đầu-cuối 141 câu dev (125 grounded + 16 hành vi), A2:**

| | Strict | DIRECT | So sánh | Tình huống | Hành vi đúng |
|---|---:|---:|---:|---:|---:|
| V3 + A2 | 0,816 | 0,919 | 0,759 | 0,780 | 3/16 |
| **V4 + A2** | **0,848** | 0,919 | 0,759 | **0,847** | 3/16 |

V4 thắng 7, thua 3 so với V3. Tham chiếu lịch sử (khác retrieval, không phải so sánh cặp): T140
COMPACT_V2 toàn Hybrid strict 0,760 trên cùng 125 câu.

## Đọc kết quả

- Nhánh BookRAG được dùng thật: 62% câu dev đi BookRAG với V4; mức tăng đáp án tập trung ở câu
  tình huống/tính toán — đúng vai trò thiết kế.
- Graph: đóng góp đo được ở retrieval (graph-pool tăng độ phủ ứng viên) và nhỏ, chưa ổn định ở tầng
  đáp án (A1 +0,039 nhưng tăng verifier FAIL; A4 hơn A2 1 câu nhưng trượt DIRECT). Lợi ích chính ở
  đáp án đến từ Plan-and-Solve.
- Câu hành vi (cần hỏi lại/không đủ căn cứ) đúng 3/16 ở cả hai router: hệ thống thường trả lời thay vì
  hỏi lại/từ chối. Vấn đề có từ trước, chưa xử lý trong T145.
- Chọn cấu hình và đo cùng trên dev nên kết quả lạc quan; cần held-out (user quyết định).
