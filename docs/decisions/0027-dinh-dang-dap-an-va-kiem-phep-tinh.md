# ADR-0027: Định dạng đáp án đã kiểm và chặn lỗi số học

## Trạng thái

Được chọn ngày 16/09/2026 cho grounded `ANSWER` của demo local. Không đổi route,
corpus, model, response union hay quy trình duyệt gold.

## Bối cảnh

Prompt tự do tạo các đáp án có bố cục khác nhau; đặc biệt phép tính tín chỉ/GPA
có thể sai dù citation đúng. Mẫu tiêu chuẩn trả lời do người thực hiện cung cấp
nhấn mạnh đúng quy chế, citation gần nhận định, phân biệt loại tín chỉ và trình
bày đầu vào–phép tính–kết quả. Khung sáu mục bắt buộc lại làm câu hỏi đơn giản dài
không cần thiết, còn phạm vi pháp luật rộng hơn ba quy chế vượt ngoài corpus.

## Quyết định

1. Generator trả các claim có reference như hiện hành; verifier kiểm claim và
   citation trước. Sau `PASS`, renderer xác định chỉ thêm nhãn mục và citation
   từ metadata đã resolve, giữ nguyên nội dung claim. Một văn bản có kết luận
   ngắn và phân tích nếu cần; nhiều văn bản được nhóm theo quy chế. Mục tính
   toán chỉ có khi answer thực sự có phép tính. Không áp format này cho General,
   Clarification hoặc Abstention; không đổi HTTP schema.
2. Claim tính toán phải có biểu thức và kết quả hiển thị. Verifier chạy kiểm tra
   số học xác định trước lời gọi kiểm ngữ nghĩa: grammar cộng–trừ–nhân–chia có
   giới hạn, `Fraction`/`Decimal`, không dùng `eval`; kiểm toán hạng có mặt
   trong câu hỏi hoặc evidence được chính claim dẫn, phép chia 0, kết quả,
   quy tắc làm tròn được nêu và con số kết luận tín chỉ/GPA. Lỗi được đưa vào
   nhánh repair một lần hiện có; không sửa được thì abstain.
3. Prompt nhắc rõ không trộn tín chỉ đăng ký, đã học, đạt, tích lũy, học lại,
   loại trừ; không dùng công thức của quy chế khác hay tự điền số thiếu. Semantic
   verifier vẫn phải kiểm ý nghĩa đầu vào, công thức, tính áp dụng và citation.

## Hệ quả và giới hạn

- Bố cục ổn định hơn mà không buộc mọi câu có sáu mục hoặc dòng “không phát sinh
  phép tính”. Chuỗi `answer` thay đổi hiển thị nhưng các field của response
  union, citation list và SSE không đổi; client hiện render xuống dòng.
- Kiểm số học không chứng minh loại tín chỉ, giá trị đầu vào hay công thức đúng
  về pháp lý. Câu biểu thức ngoài grammar, làm tròn không rõ quy tắc hoặc thiếu
  evidence phải fail closed, không khẳng định có đáp án đã kiểm.
- `PASS` của verifier cùng model vẫn không thay đánh giá/human review độc lập ở
  giai đoạn benchmark; không dùng candidate gold để tune tính năng này.
