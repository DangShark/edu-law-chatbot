# Ý định đề tài: Edu Law Chatbot

## Trạng thái

Đã được người thực hiện khóa luận xác nhận ngày 17/08/2026.

## Tên đề tài

**Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG
thích ứng.**

## Cách hiểu từ “truy vấn”

Trong đề tài này, “truy vấn” là một luồng hoàn chỉnh, không chỉ là tìm kiếm:

1. Nhận và phân tích câu hỏi của người dùng.
2. Truy xuất đúng văn bản và đúng đoạn bằng chứng cần thiết trong corpus.
3. Dùng bằng chứng đã truy xuất để sinh câu trả lời hỏi–đáp bằng tiếng Việt.
4. Trả kèm nguồn để người dùng kiểm chứng tới văn bản, điều, khoản, điểm và trang
   khi dữ liệu có cấu trúc tương ứng.

Một hệ thống chỉ trả danh sách tài liệu, hoặc chỉ để LLM trả lời mà không truy xuất
được bằng chứng phù hợp, đều chưa đạt mục tiêu đề tài.

## Ý định đã xác nhận

- **Người dùng:** Sinh viên cần hỏi và tra cứu quy chế đào tạo đại học của Đại học
  Quốc gia Hà Nội (ĐHQGHN).
- **Corpus:** Đúng ba quy chế đào tạo đại học ban hành theo Quyết định 3079/2010,
  5115/2014 và 3626/2022.
- **RAG thích ứng:** Workflow có giới hạn thực hiện Clarification và Routing để
  chọn `STANDARD_RAG`, `HIERARCHICAL_RAG` hoặc `GENERAL_LLM`. Hierarchical RAG
  sử dụng Legal Tree–Graph Index đã thống nhất.
- **Đầu ra:** Câu trả lời ngắn gọn, bám bằng chứng và có citation có thể kiểm tra.
- **Đánh giá retrieval:** So sánh Standard RAG với Hierarchical Tree–Graph RAG
  trong cùng corpus, cùng mô hình sinh và cùng benchmark đã khóa.
- **Đánh giá model:** Fine-tune Qwen 3.5 Base 2B, 4B và 9B bằng QLoRA, rồi so sánh
  Base/SFT trên cùng fixed evidence context. Nhánh này phục vụ thực nghiệm offline,
  không thay thế retrieval và không phải dependency của demo.
- **Ngoài phạm vi corpus:** Câu hỏi kiến thức tổng quát có thể đi qua
  `GENERAL_LLM`, không retrieval, không citation ĐHQGHN và phải có nhãn rõ ràng.
- **Sản phẩm:** Một prototype có API và giao diện chat tối giản, đủ để chạy thực
  nghiệm, demo và giải thích trước hội đồng.
- **Ràng buộc:** Dự án cá nhân, ưu tiên khả năng hoàn thành, tái lập và debug trong
  thời gian khóa luận hơn số lượng công nghệ hoặc tính năng.

## Ranh giới dữ liệu

- Ba file canonical trong `data/main_data/canonical/` là toàn bộ nguồn được index.
- Bản text của 3626/2022 trong `data/main_data/extraction_support/` chỉ hỗ trợ
  trích xuất; nó phải ánh xạ về bản scan canonical và không phải tài liệu thứ tư.
- `data/raw/` và `data/main_data/` là nguồn bất biến.
- Không tự mở rộng sang quy chế sau đại học, nhân sự, đầu tư, hành chính hoặc văn
  bản khác chỉ vì chúng có sẵn trong dữ liệu thô.

## Ngoài phạm vi hiện tại

- Xây dựng knowledge graph pháp luật đầy đủ.
- Workflow agent tự do, tự ủy quyền hoặc nhiều vòng không giới hạn.
- Dùng model QLoRA làm knowledge base hoặc làm dependency của demo trực tiếp.
- Huấn luyện mô hình nền từ đầu.
- Authentication, lưu hội thoại dài hạn hoặc giao diện cầu kỳ.

Legal Tree–Graph trong dự án chỉ giới hạn ở ba quy chế và các loại thực thể/quan
hệ đã định nghĩa trong Specification; không phải knowledge graph pháp luật toàn diện.
