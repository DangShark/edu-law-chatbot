# ADR-0133: Router V14 — V11 không thấy Điều quyết định thì bỏ phiếu Hybrid (C3)

Trạng thái: **REVERTED (user 19/11/2026, sau F53.4)**. Profile phục vụ quay về luật của ADR-0131/0132
và code hệ thống về tag `freeze-20261118-k3` + gỡ Qdrant (user 19/11): biến `ADAPTIVE_ROUTER_NO_DIRECT`,
`NoDirectRoute` và các test C3 đã gỡ; bản code C3 lưu ở `D:/KLTN/backup-before-freeze-revert-20261119/`. Lý do: lượt Adaptive live
200 câu với C3 cho Overall 0,858 / recall 0,870 so với 0,857 / 0,890 của luật cũ; đánh giá router theo quyết định live
0,830 (luật cũ 0,837); router live lệch luật C3 phát lại 35/200 câu nên lợi ích phát lại (+0,018) không giữ được.

Trạng thái trước đó: ACCEPTED (user 19/11/2026). Sửa một luật của router V14_ENSEMBLE trong profile phục vụ của
[ADR-0132](0132-router-v14-ensemble-6kb-graph-r4e.md); thay luật "không có Điều trực tiếp → Hierarchical" của V11 trong
[ADR-0131](0131-cost-quality-criterion-and-branch-contract.md). Không đổi corpus, model, ngữ cảnh 6 KB, Graph v3 r4e, K3,
judge, bộ test-v2 r1 (khóa).

## Bối cảnh

- test-v2 200 câu (F52): 22 câu A0 (quy chế không quy định), router gửi 21 câu sang Hierarchical; ép Hybrid 0,909, ép
  Hierarchical 0,773 trên nhóm này, chi phí Hierarchical khoảng 2,4 lần.
- Chạy lại riêng router phục vụ trên 200 câu test-v2 (600 Qwen) và dev-100 (309 Qwen), ghi đầu ra thô của V11/V13 (F53):
  V11 "không thấy Điều quyết định" có ở 20/22 câu A0 test-v2 nhưng chỉ 9/178 câu có căn cứ; V13 `asked = NONE` chỉ ở 7/22.

## Quyết định

1. `ADAPTIVE_ROUTER_NO_DIRECT = HYBRID_V1` (`NoDirectRoute`, `routing.py`): khi V11 không chọn Điều nào trong gói Hybrid,
   V11 bỏ phiếu Hybrid (lý do `DIRECT_PROVISION`, `neededArticleCount = 0`, để nhánh chạy như khi ép) thay vì
   Hierarchical. V13_TOC giữ nguyên: Điều mục lục nêu ra không có trong gói hoặc dữ kiện không được quy định vẫn gửi
   Hierarchical; quy tắc gộp V14 không đổi.
2. `HIERARCHICAL` là luật cũ (ADR-0131/0132), cách một biến. Cờ chỉ hợp lệ với V11_BINARY/V14_ENSEMBLE.
3. Báo cáo chính dùng đánh giá router (quyết định router áp lên câu trả lời của arm ép, user chốt 19/11), kèm lượt
   Adaptive live chạy lại với luật này.

## Bằng chứng (đánh giá router, 0 judge)

| | test-v2 200 | dev-100 (arm ép F45.6) |
|---|---|---|
| Overall: luật cũ → C3 | 0,832 → 0,850 | 0,913 → 0,903 |
| Câu chuyển Hier → Hybrid | 12 (10 A0 +3,00; 2 có căn cứ +0,67) | 5 A0 (−1,00) |
| Call/câu | 7,82 → 7,42 | 6,29 → 5,95 |
| Recall | không đổi | không đổi |

test-v2 với C3: Overall − ép Hybrid +0,032 [−0,002; +0,067], − ép Hier +0,045 [+0,003; +0,090]; recall − ép Hybrid
+0,041 [+0,005; +0,082]. Biến thể theo V13 `asked = NONE` (C1/C2) không đổi điểm; bỏ qua V13 khi V11 không thấy Điều
(C4) mất điểm ở câu có căn cứ trên cả hai bộ — không chọn. Số liệu: `D:/KLTN/test-v2-runs/router-replay-200/f53-rules.txt`,
`D:/KLTN/dev100-f44/router-replay-f53/f53-rules.txt`; kế hoạch F53 trong `tasks/plan.md`.

## Hệ quả

- Lợi chủ yếu là chi phí ở câu không được quy định; điểm gộp hai bộ +2,67 trên 300 câu, không mất câu có căn cứ nào.
- Phần còn hở so với oracle chủ yếu là dao động truy xuất của Hierarchical và nhiễu bước sinh (F51/F53), router không
  sửa được.
