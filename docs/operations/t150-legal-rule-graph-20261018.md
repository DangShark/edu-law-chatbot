# T150 — Legal Rule Graph v1 (Graph v3): build, audit và đo dev (18/10/2026)

Quyết định: [ADR-0104](../decisions/0104-legal-rule-graph-v1.md). Schema:
[legal-rule-graph-v1-schema](../specs/legal-rule-graph-v1-schema.md).

**Kết luận:**
- Graph v3 đạt chất lượng và đã publish.
- Profile `RULE_GRAPH_V1` **không đạt Gate A trên dev**, nên giữ OFF và không chạy held-out (T150J).
- Profile `RULE_CHECK_V1` (verifier số, T150K) **cũng không đạt Gate A trên dev**, giữ OFF, không chạy held-out.

## Build (DeepSeek V4.1 Flash, khoảng 2.590 call, ledger `data/reports/t150-legal-rule-graph/ledger.jsonl`)

**Từ vựng khái niệm**
- 164 Điều → 1.199 thuật ngữ → 888 khái niệm sau khi rà.
- Khóa `concepts-v1.json`.
- Không dùng câu hỏi gold.

**Rule card**
- 719/726 family hợp lệ (99,0%).
- Validator so khớp trích dẫn từng byte và kiểm số, đơn vị, thang điểm, mốc thời hạn, chủ thể và bảng.

**Dẫn chiếu**
- Regex tất định cho ra 65 mention; DeepSeek phân loại.
- Không có lỗi.

**Mapping phiên bản**
- Bắt buộc có cặp câu neo; `UNCHANGED` chỉ được gán khi hai văn bản sau chuẩn hóa giống nhau ≥ 0,90.
- 660/666 đơn vị hợp lệ.

**Điểm dừng**
- 13 lần dừng. Lần nào cũng điều tra và ghi RESUME có ghi chú.
- Điều tra tìm ra 6 lỗi pipeline và đã sửa đúng gốc:
  - Câu dẫn của Điều được phép trích.
  - Khoảng trắng do ngắt trang và dấu `|` của bảng.
  - Rule gắn N0 bị loại ra.
  - Câu neo đo bằng độ phủ từ.
  - Bỏ số hiệu "Điều N" khi so phiên bản.
  - Tiêu đề ngắn.
- Quy tắc dừng được tinh chỉnh: chỉ đếm lỗi transport và đơn vị còn hỏng sau retry. User đồng ý 18/10 (phụ lục ADR-0104).

## Audit (agent rà, mẫu phân tầng, ngưỡng ADR-0104)

| | Lần 1 | Lần 2 (sau sửa v2) | Ngưỡng |
|---|---:|---:|---:|
| Rule card (120) | 0,883 | **0,975** | 0,90 |
| Mapping (80) | 0,900 | **0,975** | 0,95 |
| Dẫn chiếu (65) | 0,985 | **0,985** | 0,95 |

**Lần 1 không đạt**, có hai nhóm lỗi:
- Đơn vị và thang điểm sai: điểm thưởng ghi POINT_10, "3 tiết" ghi CREDIT.
- Mốc thời hạn sai, chủ thể không đúng, ghép phiên bản sai vấn đề.

Các lỗi này được chặn bằng kiểm tra tất định. Kiểm offline trên v1, các kiểm tra bắt được 13/14 bản ghi WRONG và chỉ chặn nhầm 3/106 bản ghi OK. Ngưỡng audit không đổi.

**Release `data/indexes/legal-rule-graph-v1-20261018`** (bất biến, manifest hash):
- 888 khái niệm, 1.941 rule, 64 dẫn chiếu, 571 cặp phiên bản. Bản ghi bị chấm WRONG đã bị loại.
- Không có node DOCUMENT.
- STOP theo bậc: student, training_unit, vnu.
- Bậc lớn nhất sau STOP là 142 (graph cũ có hub 1.439). Thành phần liên thông lớn nhất có 3.811 node.

## Đo dev T150I (77 câu dev do V4 gửi sang BookRAG; Qwen3.5-4B EmpirioLabs, judge deepseek-flash `7025b82b…`)

| | Strict chung | So sánh (29) | Tình huống (44) | Tra cứu trực tiếp (4) | Verifier FAIL |
|---|---:|---:|---:|---:|---:|
| PLAN_SOLVE_V1 (mốc, dataset T146) | 0,792 | 0,724 | 0,818 | 4/4 | 4 |
| RULE_GRAPH_V1 | 0,779 | **0,793** | 0,773 | 3/4 | 4 |

- Nhóm mục tiêu (so sánh + tình huống) bằng nhau: 0,781 = 0,781. Thắng 7, thua 7 (chưa tính câu tra cứu trực tiếp).
- Gate A: tăng ≥ 0,03 **trượt**; thắng > thua **trượt**; tra cứu trực tiếp không giảm **trượt**; verifier đạt.
- 99 Qwen + 150 DeepSeek trong lượt cuối; tổng T150I 499 Qwen / 150 judge, trong envelope.
- Nhóm so sánh tăng 2 câu, có vẻ nhờ `versionDiff`. Nhóm tình huống giảm 2 câu.

**Câu bị thua, lỗi nằm ở suy luận của model 4B, không ở dữ liệu graph:**
- pilot-180: rule card ghi đúng "> 24 tín chỉ", nhưng model vẫn kết luận "đúng 24 là đã vượt".
- pilot-293: tính đúng 34 tín chỉ (năm thứ nhất), rồi bịa thêm "năm thứ hai".
- pilot-224: chỉ nêu một điều kiện, bỏ sót các điều kiện khác.

Chênh lệch giữa hai arm nằm trong mức dao động giữa các lần chạy, vì có 7 thắng và 7 thua.

## Đo dev T150K — verifier số `RULE_CHECK_V1` (cùng 77 câu, freeze `tmp/t150/dev-v2`)

Profile: Plan-and-Solve + khối `ruleChecks` (code so giá trị trong câu hỏi với ngưỡng rule card của evidence, ghi
THỎA/KHÔNG THỎA) + kiểm mâu thuẫn sau sinh: nhận định nêu cả hai số mà kết luận ngược → FAIL → một lượt repair.
Trước khi chạy live, replay offline trên hàng T150I (0 LLM) tìm và sửa 4 lỗi (số thập phân trước dấu phẩy, "đã bị vượt",
số nhắc lại quy định bị coi là dữ kiện — pilot-242 bị cờ nhầm, cận trên mở "đến dưới").

| | Strict chung | Nhóm mục tiêu (73) | Tra cứu trực tiếp (4) | Verifier FAIL |
|---|---:|---:|---:|---:|
| PLAN_SOLVE_V1 (chạy lại) | 0,805 | 0,795 | 4/4 | 4 |
| RULE_CHECK_V1 | 0,792 | 0,781 | 4/4 | 5 |

- Thắng 7, thua 8. Gate A: tăng ≥ 0,03 **trượt**; thắng > thua **trượt**; tra cứu trực tiếp đạt; verifier đạt.
- 509 Qwen + 149 DeepSeek, không dừng. Envelope T150I đã dùng 1.008/2.000 Qwen, 299/490 judge.
- Baseline chạy lại khớp 76/77 câu với lần T150I → chênh lệch giữa hai arm không phải do judge.

**Cơ chế hoạt động đúng nơi nó chạm tới, nhưng chạm tới quá ít câu:**
- Phép so chỉ xuất hiện ở khoảng 14–16/77 câu (câu hỏi phải có số kèm đơn vị và evidence phải có rule card ngưỡng).
- Trong các câu đó: thắng 2 (pilot-091 nhờ repair khi bản nháp mâu thuẫn; pilot-179), thua 1 (pilot-295).
- pilot-295: phép so "25 > 24 tín chỉ → THỎA" đúng, nhưng model coi đó là kết luận và bỏ điều kiện "đơn vị chỉ dùng tiêu
  chí GPA". Phép so số không thay được suy luận về điều kiện áp dụng.
- 12/15 câu đổi kết quả không có phép so nào: đó là dao động sinh do prompt thay đổi, lớn hơn hiệu ứng cần đo
  (Gate A cần lãi ròng ≥ 3 câu).

## Đọc kết quả

- Graph v3 tốt hơn hẳn graph cũ về cấu trúc: khái niệm dùng chung, ngưỡng có cấu trúc, mapping có loại thay đổi, không có hub.
- Đưa graph vào prompt không làm Qwen 4B suy luận tốt hơn. Đây là giới hạn của bộ sinh đáp án, không phải của dữ liệu.
- Verifier số (`RULE_CHECK_V1`) sửa đúng lỗi kiểu pilot-180/091 khi có phép so, nhưng chỉ phủ ~20% câu dev và không
  thắng được dao động sinh trên 73 câu mục tiêu.
- Hướng còn mở, user quyết định:
  - **Đóng T150, báo cáo như một kết quả âm có kiểm chứng** (khuyến nghị): graph v3 là dữ liệu có cấu trúc đã audit,
    nhưng hai cách đưa vào bộ sinh 4B không vượt Gate A.
  - Chạy thêm biến thể trên cùng dev: còn ~990 Qwen/190 judge trong envelope, nhưng tinh chỉnh lặp trên 77 câu dev có
    nguy cơ overfit dev.
  - **Mở rộng retrieval** theo khái niệm và mapping (T150H, mục tiêu phụ).
