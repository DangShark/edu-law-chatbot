# T159 E1 — Rò rỉ phiên bản trên receipt đã lưu (20/10/2026, 0 LLM)

Quyết định: [ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md) mục 5–6. Harness
`edu_law_eval.t159_version_leakage` (chỉ số thuần trong `edu_law_eval.version_leakage`, bộ xác định phiên bản
`edu_law_rag.workflow.version_plan`). Receipt `tmp/t159/e1-v1/report.json` (không commit; inventory có SHA-256 của từng
file nguồn, dataset `gold-300-candidates-v1.json` và split T140). Không gọi LLM, không chạy lại gì.

## Chỉ số

`A(q)` = các quy chế câu hỏi nêu (`requestedRegulationYears`), nếu không nêu thì các văn bản của căn cứ gold; câu không
có căn cứ không tính. **VLR@5** = tỉ lệ đơn vị trong top 5 (5 đơn vị đầu không trùng, như scorer) thuộc văn bản ngoài
`A(q)`; **Câu rò @5** = tỉ lệ câu có ít nhất một đơn vị như vậy; **VLR ngữ cảnh** = tương tự trên toàn ngữ cảnh đưa vào
sinh; **SVP** = với câu con nêu đúng một quy chế, tỉ lệ đơn vị của câu con thuộc quy chế đó (chỉ có ở trace code gốc).

## Kết quả chính

| Hệ (receipt) | Số câu | VLR@5 | Câu rò @5 | VLR ngữ cảnh | SVP |
|---|---:|---:|---:|---:|---:|
| BookRAG gốc `OFFICIAL_GV2` (T158, 50 câu) | 50 | **0,416** | **64%** | 0,428 | **0,42** (58 câu con) |
| BookRAG gốc `OFFICIAL_LRG` (13/50 câu, dở dang) | 13 | 0,169 | 38% | 0,158 | 0,42 (27 câu con) |
| BookRAG paper-style (baseline T141) | 168 | 0,158 | 20% | 0,191 | — |
| Adaptive cấu hình tốt nhất (V4 + PLAN_SOLVE + thinking) | 309 | 0,0045 | 0,65% | 0,0042 | — |
| BookRAG ép buộc của mình `PAPER_V1` / `BOOKINDEX_V3` (T157) | 155 | 0 | 0% | 0 | — |
| Hybrid baseline B2 / Graph baseline B3 (T141) | 268 | 0,005 / 0,002 | 0,75% / 0,38% | 0,005 / 0,003 | — |

Cùng 50 câu mẫu T158: Adaptive cấu hình tốt nhất VLR@5 = 0, không câu nào rò; code gốc 0,416 và 64%.

Theo nhóm phạm vi (VLR@5 / câu rò @5):

| Nhóm | BookRAG gốc GV2 | BookRAG paper-style | Adaptive tốt nhất |
|---|---|---|---|
| Nêu 1 quy chế | 0,343 / 71% (7 câu) | 0 / 0% (71) | 0 / 0% (141) |
| Nêu 2–3 quy chế | 0,167 / 28% (18) | 0 / 0% (39) | 0 / 0% (76) |
| Chỉ nêu khóa/năm tuyển sinh | **0,616 / 88%** (25) | **0,459 / 59%** (58) | 0,015 / 2,2% (92) |

**Bộ xác định phiên bản `R`** (luật tất định của `question_scope`, ngữ cảnh rỗng như các lượt chạy benchmark) trên 339
câu có căn cứ: 336 khớp đúng `A(q)`, 3 `UNRESOLVED`, **0 câu xác định sai**. Ban đầu có 7 câu "theo ba quy chế" bị xếp
`UNRESOLVED` dù phạm vi đã đúng (cả ba); đã sửa ở `version_plan` (chỉ đổi `mode` thành COMPARE, không đổi phạm vi và
không đụng runtime). Kiểm `A(q)` của nhóm chỉ nêu khóa/năm: căn cứ gold luôn nằm trong một quy chế (0 ngoại lệ).

## Phát hiện

1. **C1 được xác nhận trên số đo:** BookRAG gốc rò phiên bản nặng (64% câu có đơn vị sai quy chế trong top 5; câu con
   "theo Quy chế X" chỉ 42% đơn vị đúng X — T158 ghi 37% theo phép đếm riêng của harness T158, SVP ở đây là trung bình
   theo câu con theo ADR-0111). Nặng nhất ở câu chỉ nêu khóa: code gốc không có bước suy quy chế áp dụng.
2. **Tách được hai cơ chế:** baseline paper-style (bản viết lại có lọc theo tên quy chế) hết rò khi câu nêu tên quy chế,
   nhưng vẫn rò 59% câu chỉ nêu khóa. Vậy cần **cả** lọc theo quy chế được nêu **và** suy quy chế từ khóa/năm tuyển sinh.
3. **Hệ của mình gần như không rò** nhờ `question_scope` dùng chung cho mọi nhánh. Nghĩa là phần đóng góp của version-aware
   trong hệ mình phải được chứng minh bằng ablation "bỏ bớt" (E3: `NO_DOC_FILTER`, `NO_APPLICABILITY`), vì thang "thêm"
   không còn chỗ để giảm rò.
4. **Lỗi thật của runtime (2 câu):** pilot-204 ("Em **vào trường** năm 2018") và pilot-210 ("Em vào trường năm 2022")
   không được nhận là năm tuyển sinh (regex chỉ có "tuyển sinh / nhập học / khóa"), nên runtime xét cả 3 quy chế. Đây
   đúng là 2 câu rò duy nhất của cấu hình tốt nhất (VLR@5 0,8 và 0,6) và **cả hai có điểm kết luận 0**. Cả hai thuộc
   held-out: nếu sửa thì 2 câu này phải được ghi là đã bị chạm trong phát triển. Đề xuất sửa (PROPOSED, chờ user) ghi
   trong [todo T159B](../../tasks/todo.md).
5. Câu con trong nhánh BookRAG của mình chưa có trace theo câu con trong receipt answer, nên SVP của nhánh mình sẽ đo
   ở E3 (trace mới).

## Cập nhật 21/10 — đã sửa bug "vào trường năm X" (user duyệt)

Regex năm tuyển sinh của `question_scope` nhận "vào trường". Trên 360 câu chỉ pilot-204 và pilot-210 đổi phạm vi (cả 3 quy
chế → đúng một quy chế); không câu dev nào đổi. Hai câu này thuộc held-out và từ nay được ghi là **đã bị chạm trong phát
triển**. Receipt `tmp/t159/e1-v2`: bộ xác định phiên bản khớp 338/339 (pilot-194 "theo quy chế VNU", không nêu khóa, là
UNRESOLVED hợp lệ). Bảng VLR ở trên không đổi vì tính trên dòng đã lưu trước khi sửa.

## Giới hạn

- Receipt khác nhau về tập câu: T141 trên bản 300 câu trước sửa pilot-057; T158 chỉ 50 câu mẫu; `OFFICIAL_LRG` mới 13 câu.
- Baseline paper-style lưu `visibleNodeIds` (các node hiển thị của ngữ cảnh) thay cho danh sách evidence; top 5 lấy 5
  node đầu, nên chỉ xấp xỉ top 5 của scorer.
- VLR chỉ đo đơn vị sai quy chế, không đo đơn vị đúng quy chế nhưng sai nội dung; không thay cho R@5/FCR/judge.
- Gold do agent soạn, chưa có chuyên gia pháp lý duyệt.

## Kiểm thử

`uv run pytest packages/rag_engine/tests/workflow packages/eval_harness/tests/test_version_leakage.py
packages/eval_harness/tests/test_t159_version_leakage.py -q` → 1.404 PASS (gồm hồi quy `question_scope`,
clarification). `uv run ruff check packages/rag_engine packages/eval_harness` sạch. `uv run mypy --python-version 3.12`
sạch (327 file); `uv run mypy` theo config (`python_version = 3.11`) đang bị chặn bởi stub numpy 2.4.6 dùng cú pháp
3.12 — lỗi môi trường có trước, không do thay đổi này.
