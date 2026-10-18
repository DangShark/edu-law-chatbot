# T149 — Kết quả trên benchmark chính (dataset T146) và điểm nghẽn (18/10/2026)

User chốt `data/benchmarks/gold-300-candidates-v1.json` bản sửa ngày 18/10 (T146, sha256 `5d94e440…`)
làm benchmark chính. Receipt: `tmp/t149/benchmark-rescore-v1/` (summary.json, rows.jsonl); module
`edu_law_eval.t149_benchmark_rescore`. Đáp án lấy từ receipt T147 (held-out) và T145 (dev). Không gọi
LLM, không sửa receipt hoặc báo cáo cũ (T140–T147 vẫn là hồ sơ lịch sử đo trên bản trước T146).

## Cách chấm lại retrieval (0 LLM)

- Điểm retrieval chỉ phụ thuộc vào nhóm căn cứ của câu và context hiển thị. Trong 268 câu grounded, chỉ
  4 câu đổi nhóm căn cứ: dev pilot-008 và pilot-014; held-out pilot-064 và pilot-204. Mọi câu khác dùng
  lại đúng điểm đã lưu.
- Bốn câu này được replay offline. Mỗi replay phải tái tạo đúng evidence đã lưu và, khi chấm bằng
  dataset cũ, phải ra đúng điểm đã lưu; sau đó mới chấm trên dataset mới.
  - Adaptive V4 dev dùng route và plan Qwen đã lưu của T145.
  - Adaptive T141 replay theo pipeline T141.
  - B2/B3 chạy lại native, có guard chặn mọi call LLM; số call thực tế là 0.
  - BookRAG native dùng plan đã lưu.
- Adaptive V4 held-out đã chạy trên dataset mới trong T147 nên không cần chấm lại.
- Tất cả parity đều đạt. Tổng hợp từ dữ liệu đã lưu trùng với các bảng T141/T145 đã báo.

## Retrieval — 268 câu grounded (dev 125 + held-out 143)

| Phương pháp | R@5 | MRR@5 | FCR | Held-out R@5 / MRR@5 / FCR |
|---|---:|---:|---:|---|
| **Adaptive V4** (Hybrid + BookRAG graph-pool; 63% câu sang BookRAG) | **0,9567** | **0,9253** | 0,9904 | 0,9625 / 0,9152 / 0,9860 |
| Adaptive T141 (router V2, mọi câu sang Hybrid) | 0,9429 | 0,9194 | 0,9884 | 0,9479 / 0,9062 / 0,9790 |
| B2 HybridRAG native | 0,9179 | 0,9101 | 0,9871 | 0,9328 / 0,9062 / 0,9907 |
| B3 GraphRAG native | 0,4945 | 0,4059 | 0,6727 | 0,5364 / 0,4615 / 0,7068 |
| BookRAG native (node) | 0,4736 | 0,2501 | 0,8921 | 0,4987 / 0,2561 / 0,8974 |
| BookRAG native (family view) | 0,6899 | 0,3699 | 0,8921 | 0,6814 / 0,3632 / 0,8974 |

- Trên dev, V4 đạt 0,9500 / 0,9369 / 0,9953, còn T141 đạt 0,9371 / 0,9345 / 0,9991.
- Dataset mới làm điểm lệch không quá ±0,004 so với bảng cũ. Thứ hạng giữa các phương pháp không đổi.

## Đáp án đầu-cuối (judge DeepSeek `deepseek-flash`, strict = cả ba điểm đều bằng 1)

**Held-out (đo trên dataset mới):**

| Tập | V4 + Plan-and-Solve | Mốc T141 + COMPACT_V2 |
|---|---:|---:|
| 143 câu grounded (mốc chỉ có 122 câu: dừng ở 138/159 do lỗi transport) | 0,748 | 0,689 |
| 119 câu cả hai nhánh đều có | 0,756 | 0,706 |
| DIRECT (40 câu) | 0,925 | 0,950 |
| SCENARIO_CALCULATION | 0,708 (72 câu) | 0,625 (48 câu Hybrid) |
| SYNTHESIS_COMPARISON (31 câu) | 0,613 | 0,516 |
| Câu hành vi đúng | 2/16 | 0/16 |

**Theo nhánh (V4 held-out):**

| Nhánh | Số câu | Strict | DIRECT | Tình huống / tính toán | So sánh |
|---|---:|---:|---:|---:|---:|
| Hybrid | 51 | 0,882 | 0,931 (29) | 0,818 (22) | — |
| BookRAG | 92 | 0,674 | 0,909 (11) | 0,660 (50) | 0,613 (31) |

Router đưa câu khó hơn sang BookRAG, nên đây là tác động của phân luồng, không phải so sánh nhân quả
giữa hai nhánh. So sánh nhân quả nằm ở bảng trên: trên cùng câu hỏi, V4 hơn mốc toàn Hybrid ở nhóm so
sánh và tình huống. Độ trễ trung vị là 12,5 giây cho Hybrid và 19,4 giây cho BookRAG.

**Dev (T145):**
- Được chấm trên dataset cũ. 8 câu dev đã sửa ở T146 chưa được chấm lại; chấm lại cần call DeepSeek
  mới, chưa được duyệt.
- V4 đạt 0,848 trên 125 câu. Bỏ 4 câu grounded đã sửa thì còn 0,851 trên 121 câu; câu hành vi 3/16.
- Từ dev sang held-out, strict giảm 0,10 (0,848 → 0,748). So sánh: 0,759 → 0,613. Tình huống:
  0,847 → 0,708.

## Điểm nghẽn

1. **Suy luận và sinh đáp án, không phải retrieval.**
   - Held-out có 36 câu trượt strict; 34 câu trong số đó đã có đủ căn cứ trong context cuối (FCR = 1),
     30 câu đủ ngay ở top 5.
   - Loại lỗi: 15 câu sai cả ba tiêu chí, 10 câu sai suy luận và kết luận, 8 câu sai kết luận, 3 câu
     chỉ sai trích dẫn.
   - 30/36 câu trượt nằm ở nhánh BookRAG, chủ yếu là câu tình huống/tính toán và so sánh.
2. **Câu hành vi** (cần hỏi lại hoặc không đủ căn cứ): 2/16 trên held-out, 3/16 trên dev.
   - Phần lớn vẫn trả lời ANSWER: 10/11 câu cần ABSTENTION và 3/5 câu cần CLARIFICATION.
   - Gate APPLICABILITY_V1 chỉ kiểm quy chế/khóa, không kiểm dữ kiện cá nhân còn thiếu. Đây là T148.
3. **Gửi câu tra cứu sang BookRAG.** V4 gửi 11/40 câu DIRECT held-out sang BookRAG. pilot-238 sai kết
   luận ở đó, làm A2 trượt và cấu hình chưa được promote.
4. **Khoảng cách dev → held-out.** Cấu hình được chọn trên dev; held-out thấp hơn khoảng 0,10 strict.
   Held-out đã dùng hai lần (T141, T147), nên không còn tập test mới cho vòng chỉnh tiếp.
5. **Đóng góp của graph vẫn nhỏ.**
   - Graph v2 và mapping CORRESPONDS_TO có tác dụng ở graph-pool: chúng mở rộng ứng viên và giữ FCR
     của nhánh BookRAG.
   - Chúng có trong evidenceMap của đáp án; augmentation A1 tăng 0,675 → 0,714 nhưng trượt gate. Cấu
     hình chọn chỉ dùng Plan-and-Solve.
   - Trọng số graph trong xếp hạng top 5 là 0 vì grid T144 không cho thấy lợi ích.
6. **Chi phí và độ ổn định.**
   - BookRAG thêm call planner và chậm hơn khoảng 7 giây trung vị.
   - Lỗi transport của provider làm nhánh mốc held-out dừng ở 138/159.
7. **Judge và gold.** Judge là LLM; audit mù dev khớp 22/24. Gold là candidate do agent rà, chưa được
   chuyên gia pháp lý duyệt.

## Giới hạn

- Chấm lại retrieval dựa trên evidence đã lưu và parity. Không có lần chạy live mới.
- Đáp án dev chưa chấm lại trên dataset mới.
- Nhánh mốc held-out thiếu 21 câu tình huống: chưa chạy vì envelope dừng, không chạy bù.
