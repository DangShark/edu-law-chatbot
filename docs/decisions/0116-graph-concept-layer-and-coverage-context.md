# ADR-0116: Sửa lớp khái niệm, quan hệ DEFINES, truy vấn thuộc tính quy tắc, context theo độ phủ graph, router V8 (T164)

Trạng thái: ACCEPTED (user 26/10/2026, D1–D10). Bổ sung [ADR-0115](0115-text-free-hierarchical-retrieval.md); ranh giới
"nhánh Hierarchical không truy vấn văn bản quy chế" giữ nguyên. ADR-0113 (mặc định app) không đổi tới khi cấu hình mới
qua cổng và lượt chạy cuối. Task: T164 trong `tasks/todo.md`.

## Bối cảnh

Retrieval v14 (Tree v1-2) trên 137 câu gold Hierarchical của benchmark v2.2: recall 0,9217 / đủ căn cứ 0,8613 (cổng
0,95 / 0,90). Phân tích 31 node mất theo tầng (`tmp/t163/f/v14-v22-miss-analysis.txt`): Link / lớp khái niệm ~20 (thiếu
khái niệm cho thuộc tính pháp lý như "trường hợp đặc biệt"; khái niệm trùng nghĩa `grade_f`/`fail_grade`, 50 id hậu tố;
gắn sai; 63/1.212 Khoản/Điểm chỉ mang khái niệm chung), Graph ~7 (cạnh có nhưng walk một chiều, chỉ từ cửa sổ đầu; thiếu
quan hệ tới Khoản định nghĩa), Tree ~10 (gói nguyên Điều bị cắt ở 36 KB; tiêu đề Điều chung → chọn sai Điều). F1 retrieval
~0,11 do context luôn đầy 36 KB. Router V7 đưa 53/137 câu gold Hierarchical sang Hybrid.

## Quyết định

1. **Cổng (D1):** 137 câu gold Hierarchical v2.2 (dev + held-out, theo `expectedRoute`), context cuối 36 KB, recall ≥ 0,95,
   đủ ≥ 0,90; báo dev/held-out riêng. Không hạ ngưỡng.
2. **Thứ tự (D2):** P3 → P2 → P5 (0 LLM) → P1 → P4; mỗi bước giữ nếu không kém bản đang giữ trên cổng.
   - **P3 Graph walk:** dẫn chiếu/ngoại lệ đi cả hai chiều cho câu tra cứu/dẫn chiếu; xuất phát từ mọi neo (Điều/section
     đã chọn), không chỉ cửa sổ đầu.
   - **P2 quan hệ DEFINES:** suy tất định từ rule `DEFINITION`/`COMPUTATION` của LRG v1 (khái niệm → Khoản định nghĩa);
     khái niệm đặc hiệu được nối kéo theo Khoản định nghĩa của nó trong quy chế được hỏi.
   - **P5 Tree:** unit Điều gộp chỉ giữ tiêu đề + Khoản/Điểm có điểm.
   - **P1 lớp khái niệm (D3):** release bất biến mới (không sửa LRG v1 / Graph v3): lớp tương đương khái niệm, sửa gắn sai,
     bổ sung khái niệm chính cho Khoản chỉ mang khái niệm chung. DeepSeek (`deepseek-flash`) đề xuất/xác nhận; audit mẫu
     bởi agent được ủy quyền, ngưỡng ≥ 0,90. Ca nhập nhằng được ghi ra file riêng để agent user ủy quyền (GPT 6.1 sol)
     quyết định; không tự đoán.
   - **P4 truy vấn thuộc tính quy tắc (D4):** câu liệt kê/cấu trúc hỏi theo thuộc tính của quy tắc (thẩm quyền, ngoại lệ,
     thời hạn, ngưỡng, hệ quả) → liệt kê rule có thuộc tính đó trong quy chế được hỏi. Năng lực chung, không quy tắc nhắm
     vào câu benchmark; giới hạn khớp quá được ghi trong báo cáo.
3. **Context theo độ phủ graph (D5, Q2):** Hierarchical dừng khi đã phủ đủ Điều/section đã chọn, khái niệm đặc hiệu, đích
   walk, đối ứng phiên bản (6–36 KB). Hybrid giữ nguyên. Báo F1 retrieval và F1 căn cứ được trích dẫn trong câu trả lời
   (*27/10: phần F1 retrieval bị thay bởi [ADR-0117](0117-retrieval-recall-only-node-or-ancestor.md) — chỉ chấm recall*).
   Cổng retrieval vẫn đo ở 36 KB; chấp nhận nếu đủ căn cứ không giảm quá 1 điểm %.
4. **Router (D6, Q3):** (A) leo thang Hybrid → Hierarchical theo tín hiệu Graph trên top-k Hybrid; (B) router V8 chọn nhánh
   trước, có ví dụ đối chứng không lấy từ held-out; (C) đo giá đi nhầm sang Hierarchical trên câu L1/L2. Đánh giá bằng đúng
   nhánh (đích ≥ 0,90) và điểm cuối.
5. **Bước trả lời (D7, Q4):** context đóng băng, route oracle; arm FAST, DEEP, DEEP+PS, DEEP+ICL, DEEP+PS+ICL; ví dụ ICL
   soạn từ quy chế (user duyệt), không dùng câu benchmark; dev trước, held-out xác nhận arm chọn. Kết quả chốt một chính
   sách sinh chung hai nhánh.
6. **Điểm dừng (D8):** xong P1–P5 mà chưa qua cổng, hoặc hết 31/10 → giữ cấu hình tốt nhất, báo trung thực, sang Q2.
7. **Ngân sách (D9):** theo quyền T163F (dùng hợp lý, ghi counter); DeepSeek tính chung trần 1.500 của dòng xây graph.
8. **Lịch (D10):** retrieval 27–31/10; Q2 + Q3 1–4/11; Q4 5–10/11; chạy cuối 300 câu 11–14/11; viết từ 15/11.

## Hệ quả

- Mọi thay đổi sau cờ, mặc định OFF; profile v14 (`ANCHORED_V1`) giữ làm bản quay về.
- Held-out đã được xem ở mức node mất; số trên 137 câu là số phát triển, không gọi là test mù.
- Quay về: bỏ biến môi trường mới; release mới chỉ được đọc khi cờ bật.

## Kết quả (26/10/2026)

Cổng retrieval (mục 1) **đạt**: 137 câu gold Hierarchical v2.2, 36 KB, recall **0,9571** / đủ căn cứ **0,9124**
(v14: 0,9217 / 0,8613). Dev 0,9691 / 0,9062; held-out 0,9455 / 0,9178. Receipt `tmp/t164/native-p4c.json`.

| Bước | Recall / đủ | Call |
|---|---|---|
| v14 tái lập | 0,9217 / 0,8613 | 0 |
| P3 walk: tham chiếu hai chiều, đi từ Điều đã chọn trước, giữ hai đầu cạnh | 0,9293 / 0,8832 | 0 |
| P2 DEFINES (DEFINITION trước COMPUTATION, hạng 5, không cần đặc hiệu) | 0,9293 / 0,8905 | 0 |
| P5 Điều dài do walk/đối ứng → tiêu đề + phần dẫn | 0,9343 / 0,8978 | 0 |
| P1 lớp tương đương (65 DeepSeek) + GT-Link khái niệm chung (16 DeepSeek) | 0,9394 / 0,9051 | 171 Qwen |
| P4 truy vấn thuộc tính rule + "điểm 0" | 0,9495 / 0,9124 | 137 Qwen |
| P4 chủ đề hẹp → bỏ lọc; rule đủ facet trước | **0,9571 / 0,9124** | 0 |

Q2 (context theo độ phủ) đo offline: mọi quy tắc dừng/lọc thử đều làm đủ căn cứ giảm 7–14 điểm → giữ OFF (kết quả
âm). Q3(A) leo thang theo tín hiệu graph trên top-k Hybrid không phân biệt được nhánh → không triển khai; Q3(B) router
V8 đang đo. Giới hạn: số đo không phải test mù (held-out đã xem ở mức node mất); `concept-equivalence-v1-20261026`
chờ audit (≥ 0,90) trước lượt chạy cuối.

### Cập nhật 27/10/2026

`concept-equivalence-v1-20261026` FAIL audit (39/55 = 0,7091) nên dòng P1/P4 ở bảng trên không dùng được cho lượt
chạy cuối. Thay bằng `concept-equivalence-v2-verified-20261026` (audit 27/30 = 0,90 PASS):

| Cấu hình | Recall / đủ | Call |
|---|---|---|
| P1–P5, không lớp tương đương | 0,9444 / 0,8832 | 137 Qwen |
| P1–P5 + v2-verified | **0,9520 / 0,8978** (123/137, thiếu 1 câu cho 0,90) | 112 Qwen |

Q3: router V7 giữ mặc định; V8 và V7-DEEP âm; lượt chạy cuối đo V7 và V7 + L2 → Hierarchical. Q4 dev (123 câu):
DEEP 0,886 = DEEP+PS 0,886 > DEEP+PS+ICL 0,870 > DEEP+ICL 0,846 > FAST 0,699 → trả lời bằng DEEP, PS/ICL OFF; held-out
xác nhận với cấu hình retrieval chốt.

User 27/10: bỏ 3 link audit false → `concept-equivalence-v3-20261027`; mở rộng P5 cho mọi Điều do walk thêm.

| Cấu hình | Recall / đủ | Call |
|---|---|---|
| P1–P5 + v3 | 0,9495 / 0,8905 (mất bench-269, đúng nhờ link E15 sai) | 0 |
| **P1–P5-V2 + v3 (chốt)** | **0,9520 / 0,8978** (123/137; cổng FAIL thiếu 1 câu) | 0 |

Q5 (gợi ý mentor): `ADAPTIVE_RELATION_MAP=ALL_V1` thêm Tree (`sameArticle`) và Link (`sharedConcepts`) vào khối Graph v3
cho cả hai nhánh; đo ablation trên dev rồi mới chọn, mặc định OFF.
