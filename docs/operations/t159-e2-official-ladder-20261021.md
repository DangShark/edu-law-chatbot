# T159 E2 — Thang version-aware trên code BookRAG gốc (21/10/2026)

Quyết định: [ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md) mục 6. Kế thừa harness T158
([ADR-0110](../decisions/0110-official-bookrag-comparison.md)): code gốc `sam234990/BookRAG` commit `5ddf9eb`, chạy nguyên
văn lớp thuật toán; Qwen3.5-4B (thinking cho call sinh văn bản, ngân sách 1024; JSON không thinking); reranker
`Qwen3-Reranker-0.6B`; judge DeepSeek ghim `7025b82b…`. Adapter bậc thang: `edu_law_eval.bookrag_official_version`
(bọc phương thức trên instance, không sửa file nào của checkout). Receipt `tmp/t159/e2-v1/` (freeze, journal, `*/cases.jsonl`,
`*/judged.jsonl`, `report.json`; không commit). Freeze `e2-v1` nhập bậc 0 và journal từ `tmp/t158/run-v2` (cùng 50 câu,
seed 20261020; SHA-256 từng file nhập ghi trong freeze).

## Thiết kế

50 câu (25 tình huống, 17 so sánh, 4 DIRECT, 4 stress) trong các câu cấu hình tốt nhất gửi sang BookRAG. Graph: Legal
Rule Graph v1 + GT-Link (`E_diff` có `changeType` nằm ở LRG). Mỗi bậc thêm đúng một thành phần:

| Bậc | Arm | Thêm |
|---|---|---|
| 0 | `OFFICIAL_LRG` | (code gốc) |
| 1 | `OFFICIAL_LRG_LABELED` | nhãn `[Quy chế <năm> – <số QĐ>] <vị trí>` trong nội dung node |
| 2 | `OFFICIAL_LRG_VMASK` | + mặt nạ theo câu con `M_V(e \| V_s)` (node liên kết, mục ứng viên, bộ lọc global) |
| 3 | `OFFICIAL_LRG_EDIFF` | + node tương ứng qua `CORRESPONDS_TO` cho câu so sánh, có nhãn `changeType` |

`V_q`/`V_s` lấy từ `edu_law_rag.workflow.version_plan` (luật tất định, không đọc gold).

## Kết quả

Đáp án (judge, 50 câu dùng chung; ANSWER_TOO_LARGE = 0 điểm, xem dưới):

| | Kết luận | Lập luận | So sánh (17) | Tình huống (25) | DIRECT (4) |
|---|---:|---:|---:|---:|---:|
| Code gốc + Graph v2 (`OFFICIAL_GV2`) | 0,34 | 0,32 | 0,06 | 0,52 | 0,25 |
| Bậc 0 · code gốc + LRG | 0,48 | 0,44 | 0,18 | 0,68 | 0,75 |
| Bậc 1 · + nhãn | **0,54** | 0,56 | **0,35** | 0,72 | 0,50 |
| Bậc 2 · + mặt nạ | 0,44 | 0,46 | 0,35 | 0,56 | 0,50 |
| Bậc 3 · + E_diff | 0,50 | 0,44 | 0,24 | 0,72 | 0,75 |
| Nhánh BookRAG của mình (dòng đã lưu) | 0,90 | 0,88 | 0,88 | 0,92 | 1,00 |

Rò rỉ phiên bản và retrieval (chỉ số ADR-0111 mục 5; scorer của repo):

| | VLR@5 | Câu rò @5 | VLR ngữ cảnh | Độ thuần câu con | R@5 | FCR |
|---|---:|---:|---:|---:|---:|---:|
| `OFFICIAL_GV2` | 0,416 | 64% | 0,428 | 0,42 | 0,19 | 0,55 |
| Bậc 0 | 0,432 | 74% | 0,424 | 0,40 | 0,25 | 0,62 |
| Bậc 1 | 0,384 | 66% | 0,377 | 0,59 | 0,25 | 0,67 |
| Bậc 2 | **0** | **0%** | **0** | **1,00** | 0,27 | 0,72 |
| Bậc 3 | 0 | 0% | 0 | 1,00 | 0,27 | 0,74 |
| Nhánh của mình | ≈ 0 | — | ≈ 0 | — | 0,92 | 0,97 |

So từng cặp bậc liền kề (điểm kết luận theo câu, sign test hai phía):

| Cặp | Thắng / thua | p | Nhóm so sánh thắng / thua |
|---|---|---:|---|
| Bậc 0 → 1 | 7 / 4 | 0,55 | 4 / 1 |
| Bậc 1 → 2 | 2 / 7 | 0,18 | 1 / 1 |
| Bậc 2 → 3 | 5 / 2 | 0,45 | 0 / 2 |

Tỉ lệ lấp khoảng cách (bậc − bậc 0)/(nhánh mình − bậc 0) trên điểm kết luận: bậc 1 +0,14, bậc 2 −0,10, bậc 3 +0,05.

**Đáp án quá dài cho judge** (> 12.000 ký tự, ghi `EVALUATION_FAILED`/`ANSWER_TOO_LARGE`, 0 điểm): bậc 0 pilot-221; bậc 1
pilot-237, 296, 560; bậc 2 pilot-296; bậc 3 pilot-251. Độ nhạy khi bỏ 5 câu này khỏi mọi arm (45 câu): GV2 0,38, bậc 0
0,49, bậc 1 0,60, bậc 2 0,47, bậc 3 0,53 — thứ tự không đổi.

Planner gốc xếp 50/50 câu `complex` ở mọi arm. Chi phí: bậc 1 343, bậc 2 328, bậc 3 211 Qwen (cap 700/bậc; planner/entity
phát lại từ journal 242–364 lần mỗi bậc); judge 49/50 (bậc 0) và ≤ 160 (bậc 1–3). Không lượt nào dừng.

## Đọc kết quả

1. **Rò rỉ phiên bản là cơ chế thật và đo được** (C1): code gốc có 64–74% câu lẫn đơn vị sai quy chế trong top 5; câu con
   "theo Quy chế X" chỉ 40% đơn vị đúng X. Đổi graph (Graph v2 → LRG) không giảm rò rỉ.
2. **Mặt nạ phiên bản loại bỏ rò rỉ hoàn toàn** (VLR 0, độ thuần câu con 1,00) và tăng FCR 0,67 → 0,72, nhưng **không
   tăng điểm đáp án** (bậc 1 → 2: thắng 2/thua 7, p 0,18 — không có ý nghĩa thống kê).
3. **Nhãn phiên bản là thành phần giúp rõ nhất**: nhóm so sánh 0,18 → 0,35; nhưng cũng làm đáp án dài hơn (3 câu vượt
   giới hạn judge).
4. **Phần lớn khoảng cách tới nhánh của mình không do rò rỉ**: ba bậc chỉ lấp −10% … +14%. Khoảng cách nằm ở retrieval
   (R@5 0,25–0,27 so với 0,92; ngữ cảnh ~8 KB so với ~35 KB) và bộ sinh (prompt chung, không trích dẫn, không
   clarification/verifier).
5. Kết luận cho khóa luận: nhận biết phiên bản là **điều kiện cần** (không có nó, BookRAG lẫn quy chế ở 2/3 số câu) nhưng
   **không đủ**; BookRAG gốc còn thiếu retrieval đủ rộng và bộ sinh có căn cứ.

## Giới hạn

- N = 50 (17 câu so sánh); không cặp bậc nào có ý nghĩa thống kê; sinh có thinking nên có dao động giữa lần chạy.
- Lệch config gốc như ADR-0110: reranker 0.6B thay 4B, temperature 0, thinking cho call sinh văn bản, ngân sách JSON
  1.024 token, không VLM.
- Trục citation của code gốc = 0 theo cấu tạo (không có citation có cấu trúc); so sánh dựa trên kết luận/lập luận.
- Mẫu chủ yếu là câu đã dùng trong phát triển; gold do agent soạn, chưa có chuyên gia pháp lý duyệt.
