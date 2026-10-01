# ADR-0034: Section theo vế hỏi và từ chối ngoài phạm vi

## Bối cảnh

Hợp đồng claim phẳng không bảo đảm mô hình trả lời đủ từng vế của câu tình
huống. Khi một vế thiếu căn cứ, workflow cũng có thể loại bỏ cả các kết luận đã
được xác minh. Ngoài ra, route `GENERAL_LLM` từng gọi mô hình để trả lời kiến
thức tổng quát, không phù hợp với phạm vi chatbot chỉ tra cứu ba quy chế. Cách
renderer của ADR-0033 lặp lại Điều/Khoản/Điểm trong thân đáp án dù giao diện đã
có thẻ nguồn.

## Quyết định

- Giữ ba route công khai để không phá hợp đồng API, nhưng `GENERAL_LLM` với
  `OUTSIDE_DOMAIN` trả một lời từ chối cố định bằng tiếng Việt. Nhánh này không
  gọi LLM, retrieval hay citation verifier. `GENERAL_ANSWER` và
  `answerMode=GENERAL_KNOWLEDGE` tạm giữ để tương thích client v1; UI phải ghi
  rõ `NGOÀI PHẠM VI HỖ TRỢ`.
- Workflow tách tối đa bốn vế hỏi thành `questionParts` có ID `Q1..Qn`, đồng
  thời vẫn truy xuất bằng toàn câu để giữ dữ kiện chung. Generator phải trả đúng
  một `section` theo đúng thứ tự cho mỗi ID. Không có rule hay ví dụ nghiệp vụ
  riêng cho một loại tình huống trong prompt.
- Section dùng `ANSWERED`, `CONDITIONAL` hoặc `INSUFFICIENT_EVIDENCE`. Hai trạng
  thái đầu cần claim có citation. Trạng thái cuối không có claim và phải nói rõ
  phần còn thiếu. Verifier nhận cả question parts, sections và toàn bộ evidence;
  một section thiếu căn cứ hợp lệ không làm mất section khác đã được xác minh.
  Khi mọi section đều thiếu căn cứ, public response vẫn là `ABSTENTION`.
- Thân đáp án chỉ gắn nhãn ngắn `[E#]`. Tên văn bản được chuẩn hóa từ document
  ID khóa thành dạng `Quy chế <số hiệu> (<năm>)` khi số hiệu chưa có năm. Thẻ
  nguồn tiếp tục hiển thị Điều/Khoản/Điểm và trang PDF canonical.
- DeepSeek-V4-Flash qua FPT tiếp tục chạy `temperature=0`, output budget 8.192
  token và tối đa một repair. Không sửa corpus, Tree, Graph, index hoặc benchmark.

## Hệ quả và giới hạn

Contract section là nội bộ; public response union không đổi. Heuristic tách vế
chỉ nhận 2–4 vế tường minh, nên câu diễn đạt quá mơ hồ vẫn dùng một section.
`INSUFFICIENT_EVIDENCE` là nhận định ngữ nghĩa của cùng LLM và vẫn có rủi ro sai;
verifier phải bác khi evidence thực tế đã đủ. Việc đổi prompt/format không tự
chứng minh độ chính xác benchmark hoặc giảm latency.

ADR này thay phần hành vi General và renderer trong ADR-0033; các quyết định còn
lại của ADR-0033 vẫn giữ nguyên.
