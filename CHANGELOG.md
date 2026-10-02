# Changelog

## Unreleased — 2026-10-02

- Chuyển toàn bộ query-time LLM sang Qwen3.5-4B remote factory; DeepSeek giữ
  cho xây dữ liệu và LLM-as-a-judge offline, không fallback thương mại.
- Thêm host BF16/L4 có auth/schema/context/queue bounds, pinned revision,
  notebook và runbook. Chưa activation Colab/transport hoặc đánh giá chất lượng live.

- Router phân biệt tra cứu độc lập với multi-hop theo phụ thuộc giữa căn cứ;
  tình huống cá nhân, nhiều văn bản hoặc phép tính đơn giản không tự ép Hierarchy.
- Bảo toàn phạm vi văn bản được yêu cầu khi có cohort/context, không nhầm năm
  nhập học với năm quy chế và không thu hẹp scope ở lượt phân tích lại.
- Khôi phục Adaptive với LLM router chọn Hybrid dense/BM25/RRF hoặc Hierarchy/BookRAG.
- So sánh trực tiếp nhiều quy chế không tự bị ép Hierarchy; trace ghi escalation.
- Dùng chung pinned AITeamVN encoder, kiểm payload Hybrid theo canonical content.
- Giữ citation/semantic gates và revision v0.1.0 bất biến; chưa chấm live-router/rerank.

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
