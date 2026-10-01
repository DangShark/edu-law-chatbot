# Changelog

## 0.1.0 — 2026-10-01

### Added

- Prototype hỏi đáp tiếng Việt trên ba quy chế đào tạo ĐHQGHN 2010/2014/2022,
  với hỏi làm rõ, xác định phạm vi, trả lời có citation và kiểm chứng bằng chứng.
- BookRAG-style retrieval: lập kế hoạch câu hỏi, dense entity/family retrieval,
  typed PageRank, Skyline, multi-query fusion và chọn tree family.
- API FastAPI và web Next.js để chat, đọc đoạn nguồn và xem citation.
- Scorer retrieval và LLM judge cùng các adapter baseline offline.
- Bundle serving và dữ liệu regression được phân phối riêng qua release asset;
  embedding AITeamVN được khóa revision, 1.024 chiều và 2.048 token/text.

### Known limitations

- Kết quả development hiện có chưa thay thế đánh giá held-out được người biên
  soạn phê duyệt. QLoRA offline và calibration judge vẫn còn trong kế hoạch.
- Câu suy luận nhiều bước có thể chậm ở generator/verifier; demo chỉ dùng local.
