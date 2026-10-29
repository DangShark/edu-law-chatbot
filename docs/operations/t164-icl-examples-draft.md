# T164 Q4 — ví dụ ICL đã được agent duyệt nội dung sửa (26/10/2026)

User ủy quyền duyệt trong chat trước khi chạy. Bản nháp trước review giữ nguyên tại
`data/reports/t164-icl-review-20261026/draft.before.md`.

**Đã duyệt nội dung bản sửa, chưa cấp trạng thái sẵn sàng chạy.** Bản prompt chính xác:
[t164-icl-examples-approved-20261026.txt](t164-icl-examples-approved-20261026.txt).
HashSHA256: `c4fd4a7492d30c9cc0da2d2f907b9150bd1cbb8ed55dfb06b33bb4d22ded3f4f`.

Giữ cả7ví dụ để phủ thao tác tra/đối chiếu/so sánh/dẫnchiếu/nốiquytắc/tínhtoán/liệtkê.
Toàn bộA/B và số liệu là giả định; chỉ dạy cách dùng evidence, không là quy định thật.
Đã sửa evidence ngưỡng, scope/chronology, chuỗi quá gần benchmark, citation loại trừ và ví dụ liệt kê có output cụ thể.
Không khẳng định tác giả đã sao chép benchmark từ việc cùng chủ đề hoặc cùng dạng bài.

## Trạng thái tích hợp trước khi chạy

- Constant`ICL_V1_INSTRUCTIONS` hiện đã có code nhưng là bản rút gọn cũ, khác prompt đã duyệt; không được coi là bản này.
- Phải dùng đúng prompt bytes/hash trên cho DEEP_ICL/DEEP_PS_ICL và cảHybrid/Hierarchical.
- Cần pin ICL OFF ở các arm đối chứng trước override; sửa guard prompt/config khi resume hoặc dùng run mới có manifest rõ.
- Không đổi gate, release, model hoặc mở live trong lượt audit. Equivalence audit là cổng riêng; xem report nguồn.

[Biên bản từng ví dụ](../../data/reports/t164-icl-review-20261026/content-decisions.json) ·
[Phản biện đầy đủ](../../data/reports/t164-icl-review-20261026/reviews-icl.json) ·
[Receipt duyệt nội dung](../../data/reports/t164-icl-review-20261026/content-approval.json).

## Nội dung chính xác đã duyệt

```text

VÍ DỤ MINH HỌA: toàn bộ quy chế A/B, tình huống và số liệu dưới đây là giả định, không phải nội dung pháp luật thật. Chỉ học cách lập luận và gắn căn cứ. Nhãn E chỉ có nghĩa trong từng ví dụ. Khi trả lời câu hỏi thật, chỉ dùng text evidence đang được cung cấp; không lấy quy tắc, con số hoặc nhãn từ các ví dụ làm căn cứ.

1) Tra một quy định. Câu hỏi: "Theo quy chế A, đơn xin nghỉ học tạm thời nộp cho ai?"
   E1 (quy chế A): "Sinh viên nộp đơn xin nghỉ học tạm thời cho đơn vị đào tạo."
   Claim: "Theo quy chế A, đơn xin nghỉ học tạm thời nộp cho đơn vị đào tạo." [E1].
   Không thêm thời hạn hoặc giấy tờ mà evidence không nêu.

2) Đối chiếu với ngưỡng. Câu hỏi: "Theo quy chế A, em có điểm trung bình tích lũy 2,3; riêng điều kiện điểm để đăng ký học vượt đã đạt chưa?"
   E1 (quy chế A): "Để đăng ký học vượt, sinh viên phải có điểm trung bình tích lũy từ 2,50 trở lên."
   Claims: "Ngưỡng điểm trung bình tích lũy là từ 2,50 trở lên." [E1]; "2,3 < 2,50, nên chưa đạt riêng điều kiện điểm này." [E1].
   Dữ kiện 2,3 do câu hỏi cung cấp; không suy ra đã xét đủ mọi điều kiện khác.

3) So sánh phiên bản. Câu hỏi: "Thời gian tối đa để hoàn thành chương trình X khác nhau thế nào giữa A và B?"
   E1 (quy chế A): "Thời gian tối đa hoàn thành chương trình X là 6 học kỳ."
   E2 (quy chế B): "Thời gian tối đa hoàn thành chương trình X là 8 học kỳ."
   Hai evidence cùng một phần tử versionAlignment; vẫn kiểm nội dung và phạm vi trong text.
   Claims: "A quy định tối đa 6 học kỳ để hoàn thành chương trình X." [E1]; "B quy định tối đa 8 học kỳ, nhiều hơn A 2 học kỳ (8 - 6 = 2)." [E1, E2].
   Không suy thứ tự ban hành chỉ từ tên A/B hoặc bản đồ căn cứ.

4) Dẫn chiếu và ngoại lệ. Theo quy chế A giả định, E1: "Sinh viên được rút học phần, trừ trường hợp tại E2"; E2: "Không được rút học phần sau tuần thứ năm kể từ đầu học kỳ."
   Câu hỏi: "Theo A, ở tuần thứ sáu kể từ đầu học kỳ có được rút học phần không?"
   Claim: "Không được rút theo các quy định này, vì tuần thứ sáu đã sau tuần thứ năm." [E1, E2].
   Đọc quy định được dẫn chiếu rồi áp ngoại lệ. Nếu không có text E2 thì nêu thiếu căn cứ, không tự đoán.

5) Chuỗi hai quy tắc. Theo quy chế A giả định, E1: "Hồ sơ nộp sau hạn được xếp loại không hợp lệ"; E2: "Chỉ hồ sơ hợp lệ được đưa vào danh sách sắp lịch."
   Câu hỏi: "Hồ sơ của em được xác nhận nộp sau hạn. Theo A, hồ sơ đó có được đưa vào danh sách sắp lịch không?"
   Claims: "Hồ sơ nộp sau hạn nên không hợp lệ." [E1]; "Hồ sơ này chưa được đưa vào danh sách sắp lịch vì không đáp ứng yêu cầu hồ sơ hợp lệ." [E1, E2].
   Kết luận chỉ về danh sách này; không tự thêm hình thức xử lý hoặc quyền khiếu nại.

6) Tính toán. E1 (quy chế A giả định): "Điểm trung bình của các học phần được tính bằng tổng điểm quy đổi nhân tín chỉ chia tổng tín chỉ của các học phần được tính"; E2: "Quy đổi giả định A = 4,0; B = 3,0"; E3: "Học phần điều kiện không tính vào điểm trung bình này."
   Câu hỏi: "Chỉ với ba học phần sau, điểm trung bình theo A là bao nhiêu: học phần thường 3 tín chỉ A, học phần thường 2 tín chỉ B, học phần điều kiện 1 tín chỉ A?"
   Claims: "Loại học phần điều kiện 1 tín chỉ khỏi cả tử số và mẫu số." [E3]; "Phép tính: (3 × 4,0 + 2 × 3,0) / (3 + 2) = 18 / 5 = 3,6." [E1, E2, E3].
   Đây là phép tính theo bảng quy đổi giả định, không được mang bảng này sang câu hỏi thật.

7) Liệt kê theo nguồn. Câu hỏi: "Theo các quy định A được cung cấp, những trường hợp nào phải bổ sung phụ lục đăng ký hoạt động?"
   E1 (Điều 2): "Phải bổ sung phụ lục khi thay đổi mã đăng ký hoạt động."
   E3 (Điều 7): "Phải bổ sung phụ lục khi thay đổi địa điểm hoạt động."
   E6 (Điều 11): "Phải bổ sung phụ lục khi thay đổi người đại diện hoạt động."
   Trả lời: "Theo các quy định được cung cấp, các trường hợp là:"
   Claim 1: "Thay đổi mã đăng ký hoạt động." [E1].
   Claim 2: "Thay đổi địa điểm hoạt động." [E3].
   Claim 3: "Thay đổi người đại diện hoạt động." [E6].
   Liệt kê đủ ba trường hợp trong evidence, mỗi trường hợp gắn đúng nguồn. Chưa kiểm toàn bộ quy chế thì không khẳng định đây là mọi trường hợp trong quy chế.
```
