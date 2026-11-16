# ADR-0126: Máy tính phía server cho câu cần tính (R1)

Trạng thái: ĐÃ ĐO, KHÔNG PROMOTE (user 16/11/2026, [ADR-0130](0130-configuration-e-promoted.md)); code
(`calculator.py`, `ADAPTIVE_CALCULATOR`) đã gỡ khỏi main, giữ ở tag cục bộ `dev-history-20261116` (commit `fc776b3`). Gốc: ACCEPTED để triển khai và đo
(user 15/11/2026, ngân sách đo dev đã duyệt). Flag
`ADAPTIVE_CALCULATOR`, mặc định OFF; chỉ promote khi đo trên dev đạt. Model, router, hai nhánh, verifier giữ nguyên.

## Bối cảnh

- Model trả lời là Qwen 4B. Trên capability-v1, 35 câu (không tính T7/T8) có đủ gold mà vẫn sai; khoảng 14 câu sai vì
  lập phép tính hoặc tính sai: nhân thẳng tín chỉ thay vì quy đổi giờ (cap-031), bỏ/thêm sai môn khỏi mẫu số (086, 090),
  không loại tín chỉ ngoại ngữ (108, 125, 151), tính sai trung bình có trọng số (194), cộng sai (195).
- 63/77 câu trả lời cần tính không ghi dòng "Phép tính:", nên kiểm phép tính tất định hiện có không chạy.
- Đã thử và không hiệu quả: prompt rút gọn cho 4B, Plan-and-Solve, ICL, checklist do LLM tự rà; self-consistency +0,03.
- Quy chế chủ yếu cần phép tính đơn giản (tín chỉ, giờ, điểm trung bình, tỷ lệ, số ngày).

## Quyết định

1. Khi router báo `needsCalculation = true` (cả Adaptive và nhánh ép), trước bước sinh chạy **một lượt Qwen (vai deep)
   lập kế hoạch tính**: không trả lời, không tự tính; trả JSON gồm các đại lượng cần tính, mỗi đại lượng có đầu vào
   (tên, giá trị, nguồn = câu hỏi hoặc E#, đoạn trích chứa số), mục bị loại kèm căn cứ, biểu thức theo tên đầu vào, đơn
   vị, và phép so với ngưỡng trong căn cứ.
2. **Code kiểm và tính** (`workflow/calculator.py`): đoạn trích phải có trong câu hỏi/căn cứ và chứa số đó (hỗ trợ số
   viết bằng chữ một–mười, dấu phẩy thập phân, dấu chấm hàng nghìn); biểu thức chỉ gồm tên đầu vào, kết quả trước đó,
   hằng 0/1/100, + − × ÷ và ngoặc; tính bằng phân số chính xác; so ngưỡng tất định. Mục không hợp lệ bị bỏ, ghi trace.
3. Kết quả hợp lệ vào payload bước sinh (`serverCalculations`, dẫn căn cứ bằng nodeId để không phụ thuộc thứ tự) cùng
   luật: kiểm đầu vào/mục loại có đúng quy định; đúng thì dùng nguyên kết quả và viết "Phép tính:" theo biểu thức;
   sai thì bỏ phép tính đó và tự tính theo quy định. Áp cho bản nháp đầu, các bản self-consistency và vòng sửa.
4. Kế hoạch lỗi/không hợp lệ → không có khối tính, luồng như cũ.

## Đo

- Dev: các câu capability-v1 có phép tính trong đáp án tham chiếu (80 câu), arm `ADAPTIVE_CALCULATOR=SERVER_V1`, so với
  lượt Adaptive 14/11 cùng code (`b609e87`) và cùng cấu hình; judge ADR-0119. Báo theo năng lực, số câu lên/xuống, call,
  độ trễ, tỉ lệ kế hoạch hợp lệ. Giới hạn: nhiễu sinh lại của nhánh Hierarchical ~19% câu khó, nên kết luận cần cả số câu
  lên/xuống, không chỉ trung bình.
- Chi phí: +1 call cho câu cần tính (~+10–30 s).

## Kết quả đo F35.2 (15/11/2026) và phiên bản 2

- Lượt `SERVER_V1` trên 80 câu dev có phép tính (908 call Qwen, 76 judge; cùng code `b609e87+dirty`, cấu hình phục
  vụ + `ADAPTIVE_CALCULATOR=SERVER_V1`; `D:/KLTN/capability-v1-runs/calculator-80/`, chấm
  `D:/KLTN/capability-v1-calculator/score/`): router báo cần tính ở 49 câu; bước tính **FALLBACK 32** (mỗi câu ~144 s =
  2 lượt bị cắt ở giới hạn token: model 4B lặp khi sinh JSON dài theo schema), REJECTED 7 (số tự tính sẵn, nguồn "C1"),
  EMPTY 2, COMPUTED 7.
- So theo cặp với lượt 14/11: toàn bộ 0,456 → 0,451 (13 lên / 9 xuống); bỏ T7/T8 0,520 → 0,520. Nhóm COMPUTED (7 câu)
  0,571 → 0,810 (4 lên / 1 xuống). Nhóm không chạy bước tính (31 câu) 5 lên / 3 xuống = nhiễu chạy lại.
  Kết luận: V1 không đánh giá được (thất bại vận hành), có tín hiệu tốt ở nhóm tính được nhưng n quá nhỏ.
- Chẩn đoán 5 call: vai fast (không thinking, 8.192 token) vẫn TRUNCATED ở cap-189; dạng gọn (chỉ biểu thức số + ngưỡng)
  chạy 11–12 s/câu, đúng cap-031 (90/45 tiết) và cap-189 (7.500.000 đ), **vẫn sai cap-086** (bỏ môn F khỏi mẫu số, so
  ngưỡng 1,00 thay 1,10): code tính đúng không sửa được lỗi lập phép tính.
- **`SERVER_V2`** (đã cài, OFF): chỉ biểu thức số + phép so; mọi số phải có trong câu hỏi/căn cứ; code tính phân số;
  ngưỡng không có trong nguồn thì bỏ phép so. V1 giữ để tái lập lượt đo. Đo V2 cần ngân sách mới (~650 Qwen + ~50 judge
  cho 49 câu router báo cần tính).

## Kết quả đo F35.2b `SERVER_V2` (15/11/2026)

- 49 câu router báo cần tính ở lượt V1 (`D:/KLTN/capability-v1-calculator/subset-calc49.json`), cấu hình phục vụ +
  `ADAPTIVE_CALCULATOR=SERVER_V2`; chạm trần 650 Qwen ở 48/49 câu (cap-269 chưa chạy); 49 judge, judgeFailed 0
  (`D:/KLTN/capability-v1-runs/calculator-49/`, chấm `D:/KLTN/capability-v1-calculator/score-v2/`).
- Vận hành: COMPUTED 29, REJECTED 13 (10 do phần trăm "25%" → 0.25, đã sửa sau lượt đo), EMPTY 3, FALLBACK 2; V1 có
  FALLBACK 32/49. Dạng gọn giải quyết được lỗi bị cắt token.
- Chất lượng, so theo cặp 48 câu: với lượt 14/11 0,521 → 0,556 (9 lên / 11 xuống); với lượt V1 0,514 → 0,556 (10/10).
  Nhóm COMPUTED so với 14/11 0,494 → 0,517 (5 lên / 6 xuống). Nhóm REJECTED (chạy như không có bước tính) +0,077
  (3/3) = mức nhiễu chạy lại. reasoning 0,479 → 0,542, conclusion 0,500 → 0,562, citation 0,583 → 0,562.
- Đọc câu đổi điểm: máy tính sửa được lỗi số học khi phép tính lập đúng (086, 098, 151, 194 lên 1,0), nhưng cũng làm
  bước sinh dùng nguyên phép tính lập sai (123 cộng cả hai giải trái Khoản 3; 031 thiếu Khoản 2 nên tính 3×2; 096 bỏ
  môn F; 195, 198). Lỗi lập phép tính và thiếu căn cứ vẫn là nút thắt; code tính đúng không thay được.
- Kết luận: không có cải thiện phân biệt được với nhiễu; KHÔNG promote, flag giữ OFF. Đề xuất (chờ user): không chi
  thêm cho bước tính, trừ khi user muốn đo lại 10 câu phần trăm (~130 Qwen + 10 judge) để đóng hồ sơ.

## Đo lại sau sửa phần trăm F35.2c (15/11/2026)

- 10 câu REJECTED do phần trăm + cap-269, `SERVER_V2` có bản sửa (`source_numbers` nhận n/100 cho "n%"); 138 Qwen,
  11 judge (`D:/KLTN/capability-v1-runs/calculator-11-pct/`, chấm `score-v2-pct/`). 9/10 câu thành COMPUTED; cap-186
  REJECTED vì biểu thức có phần tử không cho phép.
- 11 câu: 14/11 0,667 → 0,788 (2 lên / 1 xuống); so với V2 trước khi sửa (10 câu) 0,800 → 0,867 (2/1).
- Gộp đủ 49 câu (38 câu lượt V2 + 11 câu lượt này; `score-v2-merged-49.jsonl`): so với 14/11 0,510 → 0,558 (+0,048;
  9 lên / 11 xuống); so với V1 0,503 → 0,558 (10/8). Kết luận giữ nguyên: số câu lên/xuống ngang nhau, không phân biệt
  được với nhiễu chạy lại; KHÔNG promote, flag OFF.
