# T152 — Pilot tập bổ sung BookRAG: đo retrieval 15 câu (19/10/2026)

Quyết định: [ADR-0106](../decisions/0106-bookrag-stress-supplementary-set.md). Dữ liệu:
`data/benchmarks/bookrag-stress-pilot-v1.json` + `.manifest.json` (sha `cb023936…`). Receipt: `tmp/t152/pilot-v1/`.

**Kết luận:** ở trạng thái hiện tại, nhánh BookRAG gần như lấy cùng căn cứ với Hybrid, kể cả trên câu hỏi được
thiết kế cho thế mạnh cấu trúc. Mở rộng tập lên 60 câu lúc này chỉ xác nhận lại điều đó; điểm nghẽn nằm ở
retrieval của nhánh BookRAG, không ở bộ câu hỏi.

## Bộ câu pilot

- 15 câu `pilot-501…515`, 3 câu mỗi nhóm: STRUCTURE, CHANGE, REFERENCE, AGGREGATE, MULTIHOP (nhóm IMPLICIT được
  thay bằng STRUCTURE, xem ADR-0106).
- Trích dẫn lấy nguyên văn từ Tree bằng script; `benchmark-qc`: 15/15 schema, 51/51 trích dẫn LITERAL, 0 blocker,
  không trùng gold-300.
- Agent duyệt từng câu với nguyên văn và logic (`AGENT_REVIEWED`, không phải người duyệt độc lập). Sửa 3 lỗi khi
  duyệt (503, 505, 511); ghi chú từng câu trong manifest.

## Kết quả (30 call Qwen cho router/planner, 0 judge)

| Nhóm (n) | Hybrid T141 R@5 / FCR | BookRAG R@5 / FCR | V4 R@5 / FCR | V4 chọn |
|---|---|---|---|---|
| STRUCTURE (3) | 0,333 / 0,667 | 0,333 / 0,667 | 0,333 / 0,667 | Hybrid 3/3 |
| CHANGE (3) | 0,556 / 1,000 | **0,778** / 1,000 | **0,778** / 1,000 | BookRAG 3/3 |
| REFERENCE (3) | 1,000 / 1,000 | 1,000 / 1,000 | 1,000 / 1,000 | BookRAG 2, Hybrid 1 |
| AGGREGATE (3) | 0,583 / 1,000 | 0,583 / 0,917 | 0,583 / 1,000 | Hybrid 3/3 |
| MULTIHOP (3) | 1,000 / 1,000 | 1,000 / 1,000 | 1,000 / 1,000 | BookRAG 3/3 |
| **Tất cả (15)** | 0,694 / 0,933 | 0,739 / 0,917 | 0,739 / 0,933 | |

## Đọc kết quả

- **Top 5 của BookRAG trùng hoàn toàn với Hybrid ở 10/15 câu**, 5 câu còn lại trùng 3–4/5. Nhánh BookRAG trong
  V4 dùng Tree family hybrid và graph-pool với trọng số graph bằng 0 (T144), nên trên thực tế nó là Hybrid được
  xếp lại nhẹ. Khác biệt duy nhất có ý nghĩa: pilot-506 (CHANGE), BookRAG lấy đủ cả ba khoản của Điều 22/2022
  (R@5 0,33 → 1,00).
- **STRUCTURE thất bại ở cả ba phương pháp.** Câu hỏi "chương X gồm những điều nào" chỉ lấy về các khoản của một
  Điều (ví dụ pilot-502 chỉ lấy Điều 44). Không nhánh nào điều hướng theo Chương/Điều của cây.
- **REFERENCE và MULTIHOP đạt tối đa ở cả Hybrid.** Corpus nhỏ và đơn vị gộp theo Điều (ARTICLE_MERGE_V1) đủ để
  Hybrid lấy cả điều được dẫn chiếu. Ở retrieval, các nhóm này không phân biệt được hai nhánh; khác biệt (nếu có)
  sẽ nằm ở khâu sinh đáp án.
- **AGGREGATE** dừng ở R@5 0,58 cho mọi phương pháp: căn cứ rải ở 4 Điều, top 5 không đủ chỗ.
- Router V4 gửi toàn bộ câu STRUCTURE và AGGREGATE sang Hybrid.

## Hệ quả cho khóa luận

- Lập luận "BookRAG mạnh hơn ở câu cấu trúc/xuyên văn bản" **chưa được hệ thống hiện tại thể hiện**, kể cả trên
  câu hỏi thiết kế riêng. Phần thắng của nhánh BookRAG (T145, T151) đến từ cách sinh đáp án.
- Muốn thể hiện thế mạnh cấu trúc thì cần thay đổi retrieval của nhánh BookRAG, ví dụ: toán tử điều hướng cây
  (Chương → các Điều con), đi theo cạnh `REFERS_TO` và `CORRESPONDS_TO` của Legal Rule Graph. Đây là thay đổi kiến
  trúc retrieval (liên quan T150H), cần ADR và user duyệt.

## Bước tiếp theo (chờ user)

1. Viết ADR cho retrieval có cấu trúc ở nhánh BookRAG (STRUCTURE/AGGREGATE/CHANGE), đo lại trên chính 15 câu pilot
   (dev) trước khi mở rộng tập.
2. Hoặc mở rộng lên 60 câu như hiện trạng để có số liệu đầy đủ hơn cho chương đánh giá (cần envelope mới).
3. Hoặc ghi nhận pilot như kết quả âm có kiểm chứng.
