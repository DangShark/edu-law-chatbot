# T153 — Retrieval có cấu trúc cho nhánh BookRAG: đo offline G1/G2 (19/10/2026)

Quyết định: [ADR-0107](../decisions/0107-bookrag-structured-retrieval.md). Code: `retrieval/bookrag/structure.py`,
harness `edu_law_eval.t153_structured_offline`. Receipt cuối: `tmp/t153/offline-v3/` (không commit).

**Kết luận: đạt G1, G2 và G3 offline.** Toán tử đã nối vào engine (profile `STRUCTURED_V1`) và router V5, OFF mặc định.

## Cách đo (0 call LLM)

- Chạy retrieval BookRAG thật (`retrieve(bookrag_only=True)`, cấu hình như pilot T152), planner phát lại từ log đã
  lưu; áp bốn toán tử STRUCTURED_V1 lên evidence trong harness rồi chấm.
- **Parity:** top 5 BookRAG phát lại trùng 15/15 với lượt live của pilot T152.
- Không thiếu plan nào cho 15 câu pilot và 125 câu gold-300 dev grounded.

## Kết quả

| | BookRAG R@5 / FCR | BookRAG + STRUCTURED_V1 R@5 / FCR |
|---|---|---|
| Pilot – STRUCTURE (3) | 0,33 / 0,67 | **1,00 / 1,00** |
| Pilot – CHANGE (3) | 0,78 / 1,00 | 0,78 / 1,00 |
| Pilot – REFERENCE (3) | 1,00 / 1,00 | 1,00 / 1,00 |
| Pilot – AGGREGATE (3) | 0,58 / 0,92 | 0,67 / 0,92 |
| Pilot – MULTIHOP (3) | 1,00 / 1,00 | 1,00 / 1,00 |
| **Pilot – tất cả (15)** | 0,74 / 0,92 | **0,89 / 0,98** |
| Gold-300 dev (125) | 0,950 / 0,9953 (MRR 0,9369) | 0,950 / 0,9973 (MRR 0,9369) |

- **G1 đạt:** +0,15 R@5 (ngưỡng +0,10); STRUCTURE 1,00 (ngưỡng 0,67); không nhóm nào giảm.
- **G2 đạt:** gold-300 dev không đổi top 5 ở 125/125 câu; FCR tăng nhẹ.
- Câu đổi trên pilot: 501, 502, 503 (CHAPTER_EXPAND đưa đủ các Điều của Chương lên đầu), 511 (ARTICLE_DIVERSITY).

## Lần đo đầu trượt G2 và cách sửa (ghi lại để minh bạch)

- **Lần 1:** REFERENCE_FOLLOW và VERSION_ALIGN chèn đơn vị ngay sau đơn vị nguồn trong top 5. G1 đạt nhưng G2 trượt:
  R@5 gold-300 dev 0,950 → 0,931. Có 5 câu giảm, không câu nào tăng: pilot-008, 012, 060, 149 do VERSION_ALIGN,
  pilot-300 do REFERENCE_FOLLOW. Đơn vị chèn vào đẩy căn cứ đúng ra khỏi top 5.
- **Sửa theo nguyên tắc, không theo case:**
  - Điều khoản được dẫn chiếu là căn cứ bổ trợ, nên đặt ngay sau top 5.
  - VERSION_ALIGN chỉ lấp khoảng trống: nếu một quy chế được hỏi không có đơn vị nào trong top 5 thì đưa đơn vị
    tương ứng vào vị trí cuối của top 5; các trường hợp khác đặt sau top 5.
- **Lần 2 và lần 3** (code cuối, chỉ khác định dạng): G1 và G2 đều đạt như bảng trên.
- Receipt lần 1 và 2 (`tmp/t153/offline-v1`, `-v2`) đã bị xóa nhầm khi dọn thư mục tạm; số liệu lần 1 ghi ở đây và
  trong `tasks/todo.md`. Lần 3 giữ đầy đủ.

## G3 — Adaptive V4 so với V5 + STRUCTURED_V1 (sau held-out T151, `tmp/t153/g3-v1/`)

Engine/runtime/router đã nối (T153C). Router, clarification và planner được phát lại từ journal các lượt live
(692 phản hồi, khóa theo messages + schema; V5 dùng đúng prompt V4), 0 call LLM; không thiếu phản hồi nào. Route V4
phát lại khớp lượt live (dev 48 Hybrid/77 BookRAG; pilot 7/8).

| | V4 R@5 / MRR / FCR | V5 + STRUCTURED_V1 R@5 / MRR / FCR |
|---|---|---|
| Gold-300 dev (125) | 0,950 / 0,937 / 0,9953 | 0,952 / 0,937 / 0,9973 |
| Pilot (15) | 0,739 / 0,817 / 0,933 | **0,889 / 0,950 / 0,983** |

- **G3 đạt.** Gold-300 dev: không câu nào kích hoạt quy tắc V5 (route giống hệt), chỉ pilot-012 đổi top 5 nhờ
  VERSION_ALIGN lấp quy chế vắng mặt (R@5 0,75 → 1,00).
- Pilot: V5 gửi 14/15 câu sang BookRAG (V4: 8/15). STRUCTURE 0,33 → 1,00; AGGREGATE R@5 0,58 → 0,67 nhưng FCR
  1,00 → 0,92 (pilot-512 sang BookRAG thiếu một căn cứ mà Hybrid có) — đánh đổi cần theo dõi ở G4.

## Tách đóng góp từng toán tử (19/10, 0 LLM, nhánh BookRAG ép buộc)

| Toán tử (nguồn dữ liệu) | Pilot 15 câu: câu đổi | Gold-300 dev 125 câu: câu đổi |
|---|---|---|
| CHAPTER_EXPAND (Tree) | 501, 502, 503: R@5 → 1,00 | 0 |
| ARTICLE_DIVERSITY (Tree) | 511: R@5 0,50 → 0,75 | 0 |
| REFERENCE_FOLLOW (Graph v3 `REFERS_TO`) | 0 | 0 |
| VERSION_ALIGN (Graph v3 `CORRESPONDS_TO`) | 0 | 012: FCR 0,75 → 1,00 (trong engine V5 cả R@5 0,75 → 1,00) |

Toàn bộ phần tăng trên pilot đến từ cấu trúc cây (Chương → Điều). Graph v3 chỉ đóng góp 1 câu gold-300 dev qua
mapping phiên bản; dẫn chiếu chưa đổi kết quả nào, vì Hybrid đã lấy được điều được dẫn chiếu (corpus nhỏ, đơn vị gộp
theo Điều) và các quy chế được hỏi thường đã có mặt trong top 5.

## Giới hạn

- Toán tử được thiết kế sau khi xem 15 câu pilot; quy tắc chung (mẫu câu, tiêu đề Chương, cạnh Graph v3), không
  theo case ID, nhưng vẫn cần xác nhận trên tập held-out soạn sau (G4).
- Đo offline áp toán tử sau xử lý của engine; G3 (sau khi nối vào engine, router V5) sẽ xác nhận.
- CHANGE chưa tăng trên pilot (0,78), vì các quy chế được hỏi đã có mặt trong top 5; điểm hụt nằm ở khoản đúng của
  từng quy chế, không ở việc thiếu văn bản.

## Bước tiếp theo

1. ~~Nối vào engine/router, G3~~ (xong).
2. G4: mở rộng tập bổ sung (phần held-out soạn và khóa trước khi đo), đo retrieval và đáp án; cần user duyệt envelope.
