# T159 E3 — Ablation và bổ sung version-aware trên hệ Adaptive của mình (21/10/2026, dev)

Quyết định: [ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md) mục 6 và mục 10 (bỏ arm `NO_DOC_LABEL`).
Harness `edu_law_eval.t159_version_e3`; receipt `tmp/t159/e3-v1/` (freeze, `*/cases.jsonl`, `*-budget/`, `runs.jsonl`,
`report.json`; không commit). Chỉ dùng câu dev.

## Thiết kế

- **Mốc:** dòng đã lưu của cấu hình tốt nhất (router V4 + `GRAPH_PRIOR_V1` + `PLAN_SOLVE_V1` + thinking DEEP), 171 câu dev
  (T151 dev + dòng mốc chạy mới ở T157 Gate A).
- **Chọn câu tất định trước call:** mỗi arm chỉ chạy lại các câu mà request retrieval có thể đổi; câu khác giữ dòng mốc.
  Router/clarification/planner/DEEP trùng request được phát lại từ journal, nên đầu vào không đổi cho ra đúng đầu ra mốc.
- **Arm:**

| Arm | Thay đổi | Câu chạy lại |
|---|---|---:|
| `NO_DOC_FILTER` | bỏ phạm vi quy chế ở retrieval (Hybrid và BookRAG, cả bộ lọc theo tên quy chế của BookRAG) | 129 câu có căn cứ, phạm vi hẹp hơn 3 quy chế |
| `NO_APPLICABILITY` | retrieval không thu hẹp theo quy chế suy từ khóa/năm tuyển sinh | 40 câu chỉ nêu khóa/năm |
| `SUBQUERY_V1` | mặt nạ phiên bản theo câu con ở nhánh BookRAG | 44 câu mốc gửi BookRAG, ≥ 2 quy chế |
| `SUBQUERY_EDIFF` | `SUBQUERY_V1` + `EDIFF_PAIRS_V1` (node tương ứng + khối `versionDiff`) | như trên |

Hai ablation chỉ đổi phạm vi retrieval; clarification, yêu cầu đủ từng quy chế của bước sinh/verifier và ngữ cảnh khóa/năm
gửi bộ sinh giữ nguyên.

## Kết quả

| Arm | Câu | Strict mốc → arm | Kết luận mốc → arm | Thắng / thua (p) | VLR@5 mốc → arm | VLR ngữ cảnh | VLR citation |
|---|---:|---|---|---|---|---|---|
| `NO_DOC_FILTER` | 129 | 0,868 → **0,822** | 0,892 → 0,853 | 4 / 10 (0,18) | 0 → **0,58** | 0 → 0,64 | 0 → 0,008 |
| `NO_APPLICABILITY` | 40 | 0,900 → 0,900 | 0,900 → 0,925 | 0 / 0 | 0 → **0,63** | 0 → 0,68 | 0 → 0 |
| `SUBQUERY_V1` | 44 | 0,682 → 0,682 | 0,682 → 0,705 | 3 / 3 | 0 → 0 | 0 → 0 | 0 → 0 |
| `SUBQUERY_EDIFF` | 44 | 0,682 → 0,727 | 0,682 → 0,727 | 3 / 1 (0,63) | 0 → 0 | 0 → 0 | 0 → 0 |

Retrieval (scorer của repo, mốc → arm): `NO_DOC_FILTER` R@5 0,912 → 0,835, FCR 0,987 → 0,949; `NO_APPLICABILITY` R@5
0,908 → 0,796, FCR 1,000 → 0,942.

`NO_DOC_FILTER` theo nhóm phạm vi (strict mốc → arm): nêu 1 quy chế (79 câu) 0,835 → 0,785; nêu nhiều quy chế (9) 1,00 →
1,00; chỉ nêu khóa/năm (41) 0,902 → 0,854. Lỗi provider không đổi.

**Gate ứng viên (ADR-0111 mục 6, toàn 171 câu dev):**

| | `SUBQUERY_V1` | `SUBQUERY_EDIFF` |
|---|---|---|
| Strict nhóm mục tiêu (47: SYNTHESIS_COMPARISON ∪ stress CHANGE) | 0,745 → 0,745 ✗ | 0,745 → 0,787 ✓ (+0,042) |
| Thắng > thua (nhóm mục tiêu) | 3 / 3 ✗ | 3 / 1 ✓ |
| Strict toàn dev ≥ mốc − 0,01 | ✓ | ✓ |
| DIRECT không giảm | ✓ | ✓ |
| Câu hành vi không giảm | ✗ | ✗ |
| Verifier FAIL ≤ mốc + 2 | ✓ | ✓ |
| Lỗi provider ≤ mốc + 2 | ✓ | ✗ |
| VLR ngữ cảnh không tăng | ✓ | ✓ |
| **Kết quả** | **Trượt** | **Trượt** |

`SUBQUERY_EDIFF` trượt vì 4 câu hành vi (pilot-019, 020, 100, 197; thiếu căn cứ/cần hỏi lại) thành ERROR: Qwen sinh
`INVALID_JSON` ở bước sinh/sửa khi prompt có thêm khối `versionDiff`. Theo luật ghi trước (ERROR = 0, không chạy lại,
không nới gate), cả hai ứng viên giữ OFF; không chạy held-out.

Chi phí: `NO_DOC_FILTER` 262 Qwen / 126 judge; `NO_APPLICABILITY` 88 / 39; `SUBQUERY_V1` 26 / 35; `SUBQUERY_EDIFF` 100 / 35;
tổng 476 Qwen / 235 judge (cap 2.000 / 520). Không lượt nào dừng.

## Đọc kết quả

1. **Lọc theo quy chế ở retrieval có đóng góp đo được** (C3): bỏ hẳn bộ lọc làm 58% đơn vị top 5 thuộc sai quy chế và
   strict giảm 0,047 (thắng 4/thua 10; p 0,18 — xu hướng nhất quán nhưng chưa có ý nghĩa thống kê).
2. **Bộ sinh của mình chịu được rò rỉ khi biết quy chế áp dụng:** bỏ bước suy quy chế từ khóa/năm làm 63% đơn vị top 5
   sai quy chế nhưng strict không đổi; citation sai quy chế gần 0 ở cả hai ablation. Ngữ cảnh khóa/năm + nhãn quy chế trên
   từng evidence đủ để bộ sinh chọn đúng phiên bản — cùng kết luận với E2 (nhãn là thành phần giúp rõ nhất ở code gốc).
   Khi retrieval bị bỏ phạm vi (`NO_DOC_FILTER`), điểm giảm cùng chiều với R@5/FCR (căn cứ đúng bị đẩy khỏi ngữ cảnh),
   trong khi citation sai quy chế vẫn gần 0 — tức bộ sinh hiếm khi trích sai phiên bản. Ở `NO_APPLICABILITY`, R@5 cũng
   giảm (0,91 → 0,80) mà strict giữ nguyên: ngữ cảnh 36 KB vẫn còn đủ căn cứ (FCR 0,94).
3. **Thêm thành phần không còn chỗ tăng:** hệ đã không rò (VLR mốc = 0), nên mặt nạ theo câu con không đổi điểm.
   E_diff tăng nhóm so sánh +0,042 nhưng làm Qwen 4B hỏng JSON ở câu thiếu căn cứ.

## Giới hạn

- Chỉ dev; tập câu từng arm nhỏ (40–129); p-value sign test, không hiệu chỉnh đa so sánh.
- Ablation chỉ đổi retrieval; đóng góp của nhãn quy chế trong prompt được đo ở E2 bậc 1, không ở E3 (mục 10 ADR-0111).
- Gold do agent soạn, chưa có chuyên gia pháp lý duyệt.
