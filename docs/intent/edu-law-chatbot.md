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

- **LLM hiện hành (02/10/2026, ADR-0045):** toàn bộ query-time LLM dùng
  `Qwen/Qwen3.5-4B` self-host trên Colab Pro/L4; DeepSeek chính thức giữ cho
  xây dữ liệu/extraction/review và LLM-as-a-judge offline. Query-time wiring đã
  có code, chưa activation trên phiên L4. Không fallback thương mại. Greedy
  temperature=0, non-thinking mặc định; deep thinking chỉ opt-in để đánh giá.
  Không thay Adaptive hai nhánh, embedding, dữ liệu hoặc QLoRA. Các policy
  query-time DeepSeek/high bên dưới là lịch sử, được ADR-0045 supersede.

- **Phạm vi đánh giá (07/09/2026, ADR-0021):** chỉ Tầng 2 — hiểu câu hỏi/retrieval
  và Tầng 3 — sinh/kiểm tra câu trả lời. Không yêu cầu metric nghiên cứu riêng
  cho dữ liệu/Tree/Graph hoặc điểm tổng end-to-end; quality gate và test sản phẩm
  vẫn giữ nguyên. Nhánh QLoRA được đánh giá bằng metric answer của Tầng 3.
- **Người dùng:** Sinh viên cần hỏi và tra cứu quy chế đào tạo đại học của Đại học
  Quốc gia Hà Nội (ĐHQGHN).
- **Corpus:** Đúng ba quy chế đào tạo đại học ban hành theo Quyết định 3079/2010,
  5115/2014 và 3626/2022.
- **RAG thích ứng (02/10/2026, ADR-0043):** LLM router chọn `HYBRID_RAG`
  (dense AITeamVN + BM25 + RRF) hoặc `HIERARCHICAL_RAG` (BookRAG-style).
  BookRAG chỉ thay nhánh Hierarchy, không thay toàn workflow. So sánh trực tiếp
  nhiều quy chế có thể dùng Hybrid; scope không tự quyết định route.
  ADR-0044 làm rõ: multi-hop là phụ thuộc giữa căn cứ, không phải số văn bản;
  requested scope không bị cohort/context làm mất nguồn cần đối chiếu.
  Giữ Clarification, `GENERAL_LLM`, Citation Verifier và QLoRA offline.
- **Đầu ra:** Câu trả lời ngắn gọn, bám bằng chứng và có citation có thể kiểm tra.
- **Đánh giá retrieval (15/09/2026, ADR-0025):** So sánh B1 Standard Dense RAG,
  B2 Hybrid RAG, B3 Knowledge-Graph RAG và Ours Adaptive Legal Tree–Graph RAG
  trên cùng grounded subset, corpus, mô hình sinh và benchmark đã khóa.
- **Đánh giá model:** Fine-tune Qwen 3.5 Base 2B và 4B bằng QLoRA, rồi so sánh
  Base/SFT trên cùng fixed evidence context. Nhánh này phục vụ thực nghiệm offline,
  không thay thế retrieval và không phải dependency của demo.
- **Ngoài phạm vi corpus (23/09/2026, ADR-0034):** Giữ route `GENERAL_LLM` để
  tương thích kiến trúc, nhưng câu hỏi kiến thức tổng quát được từ chối lịch sự;
  không gọi LLM, không retrieval, không citation ĐHQGHN và có nhãn rõ ràng.
- **Sản phẩm:** Một prototype có API và giao diện chat tối giản, đủ để chạy thực
  nghiệm, demo và giải thích trước hội đồng.
- **LLM API hiện hành (24/09/2026, ADR-0035):** DeepSeek‑V4.1‑Flash qua API
  chính thức của DeepSeek cho query-time, Graph extraction/review và LLM judge;
  tên model API là `deepseek-flash`, non-thinking, `temperature=0`. Prompt tự
  nhiên dùng tiếng Việt; không thay thí nghiệm QLoRA offline.
- **Suy luận query-time thích nghi (24/09/2026, ADR-0037):** giữ candidate
  retrieval rộng nhưng chỉ gửi context đã chọn theo từng văn bản. Câu tra cứu trực
  tiếp dùng non-thinking ở `temperature=0`; câu nhiều bước/rủi ro dùng thinking
  `high`, và fast path không qua verifier tự nâng lên deep path.
- **Dense embedding hiện hành (30/09/2026, ADR-0041):**
  `AITeamVN/Vietnamese_Embedding` revision `dea33aa1...`, 1.024 chiều,
  L2-normalized, không prefix, max sequence length 2.048; mọi index mới phải
  khóa contract này và không ghi đè provenance lịch sử.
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
