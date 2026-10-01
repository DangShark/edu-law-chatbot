# Question analysis và routing fallback — contract demo local

Trạng thái: thiết kế T34A, 2026-09-16. Corpus chỉ có ba logical document
3079/2010, 5115/2014, 3626/2022. Đây là scope **truy xuất**; không chứng minh
mọi trường hợp cá nhân áp dụng một văn bản nếu còn ngoại lệ hoặc dữ kiện thiếu.

## Phân tích câu hỏi

1. Context/document được người dùng chỉ rõ thắng dự đoán LLM. Khóa tuyển sinh
   QH2010–QH2013 dùng 2010, QH2014–QH2021 dùng 2014, tuyển sinh từ 2022
   dùng 2022 (giữ ngoại lệ Điều 51/2022 cho answer/verifier). "Học năm 2011"
   là mốc lịch sử trước 2014: truy 2010, lưu là thời kỳ hỏi chứ **không** gán
   `admissionYear=2011` khi người dùng chưa nói nhập học năm đó.
2. Không nêu thời gian/văn bản -> scope cả ba; câu nêu hai văn bản -> chỉ hai.
   Mốc năm học 2014 trở đi mà không nói khóa tuyển sinh không đủ để tự chọn
   một quy chế: truy các văn bản thích hợp và trả điều kiện/phạm vi, không hứa
   quyết định áp dụng cá nhân.
3. Clarification chỉ hỏi dữ kiện cá nhân thật sự không thể trả lời dưới dạng
   quy tắc có điều kiện. Không hỏi "trường bạn" hay "quy định của trường" vì
   nguồn ĐHQGHN đã khóa. LLM output không được thay scope nguồn do user nêu.
4. Câu tra cứu quy chế rõ ràng, không phụ thuộc chương trình được policy quyết
   định `required=false` trước khi gọi LLM Clarification. Với scope nhiều văn
   bản đã xác định, Routing chọn Hierarchical theo policy; các câu còn mơ hồ
   vẫn đi qua router và có thể dùng `BOTH` khi confidence thấp.

## Retrieval và output

- Public route là `HYBRID_RAG`, `HIERARCHICAL_RAG`, `GENERAL_LLM`. Nhánh Hybrid
  dùng Dense + BM25 + weighted RRF. Scope
  liên văn bản bắt buộc Hierarchical; một document/provision tin cậy có thể
  Hybrid. Low-confidence in-scope mang strategy `BOTH`: gọi hai retriever,
  dedup theo node/document, chọn evidence có trace/provenance trong budget,
  chỉ **một** lượt generator/verifier sau fusion. Không lấy "hai answer rồi
  bỏ phiếu" vì cùng LLM có thể xác nhận lỗi của chính nó.
- Scope nhiều văn bản phải query có filter cho từng document, không chỉ lọc
  top-k toàn corpus sau retrieval. Answer phải có ít nhất một claim/citation cho
  từng document được yêu cầu; verifier kiểm coverage xác định, cho repair một lần,
  rồi abstain nếu vẫn thiếu. Không tạo claim cho văn bản không có evidence.
- Câu nhiều vế tường minh được truy xuất cả nguyên câu lẫn tối đa bốn vế tách
  theo dấu hỏi, chấm phẩy có từ hỏi/yêu cầu, hoặc mục đánh số có từ hỏi/yêu cầu. RRF gộp vào
  cùng `topK`; nếu ứng viên chứa các văn bản thuộc scope thì chọn để giữ phủ
  văn bản trong budget, không thay đổi scope hoặc bỏ coverage gate. Câu một ý
  không thêm lượt retrieval. Đây là decomposition heuristic, không phải suy
  luận rằng mọi vế/căn cứ đã được tìm hết.
- Không dùng nhãn route/answer của gold hoặc final benchmark ở runtime.
  Development label cũ `dev-017` (CLARIFICATION vì thiếu cohort) cần được
  đối chiếu lại theo policy này, không âm thầm đổi dữ liệu đã review.
- Có thể thu hẹp evidence nguyên Điều xuống Khoản đầy đủ khi cụm trong câu hỏi
  khớp duy nhất ở từng văn bản được yêu cầu, metadata trang/nguồn nhất quán và
  Khoản không có điểm con. Mọi trường hợp thiếu hoặc mơ hồ giữ evidence gốc.
  Thu hẹp chỉ giảm context gửi model, không đổi document coverage/citation gate.
- Runtime chỉ dùng ngân sách đầu ra compact (1.024 token) nếu evidence thật sự
  được thu hẹp xuống tối đa ba Khoản, tổng text không quá 2.000 ký tự. Trường
  hợp còn lại giữ 2.048 token. Output compact bị cắt cụt phải được thử lại với
  ngân sách đầy đủ; semantic `FAIL` vẫn đi qua một repair như trước.
