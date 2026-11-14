# ADR-0122: Xác định phạm vi văn bản bằng regex và Qwen luôn cùng chạy (F28)

Trạng thái: ACCEPTED (user 14/11/2026). Bổ sung `RESEARCH_PROFILE_ENVIRONMENT` của
[ADR-0120](0120-retrieval-reading-router-v10-1.md) + F22.1 bằng bước phạm vi mới. Thay câu "đóng băng đúng
`RESEARCH_PROFILE_ENVIRONMENT` (ADR-0120 + F22.1), không chỉnh thêm" ở [ADR-0121](0121-capability-benchmark-and-final-baselines.md)
mục 1: hệ thống đóng băng là profile đó cộng bước phạm vi của ADR này. Không đổi router V10.1 (prompt, schema, luật chọn
nhánh), hai nhánh, corpus, cây văn bản, bộ chấm hay capability-v1.

## Bối cảnh

- Smoke live F28.1 (13/11, 4 câu tự viết, không dùng capability-v1) gặp hai lỗi ở `analyze_question`, bước chạy trước
  router và quyết định quy chế nào áp dụng:
  - "quy chế đào tạo đại học năm 2022" không khớp regex → phạm vi 3 quy chế → lỗi 503;
  - câu có hai năm nhập học (2012 và 2023) chỉ lấy năm đầu → từ chối sai.
- Regex chỉ bắt được cách viết đã biết. User yêu cầu sửa tổng quát, không overfit bộ cũ, dùng thêm một lượt Qwen khi regex
  không đủ, rồi chốt (13/11) regex và Qwen luôn cùng chạy.

## Quyết định

1. Profile `ADAPTIVE_SCOPE_EXTRACTION=QWEN_ALWAYS_V2` trong `RESEARCH_PROFILE_ENVIRONMENT`: mỗi câu hỏi có đúng một lượt
   Qwen vai planner (không thinking, khoảng 1,4 s), prompt `FULL_V1`, chạy cùng regex.
2. Qwen chỉ trích các nhắc đến quy chế, năm nhập học và năm đang học, kèm đoạn trích nguyên văn. Code kiểm và ánh xạ:
   - đoạn trích phải nằm trong câu hỏi và chứa giá trị;
   - bỏ năm học dạng 2022–2023;
   - cách gọi không số chỉ nhận cho bản mới nhất (3626/2022) hoặc bản cũ nhất (3079/2010);
   - một đoạn trích gán cho từ hai quy chế trở lên ("cả ba quy chế") không gán cho quy chế nào;
   - năm nhập học → quy chế theo F22.1; mọi năm đang học trong 2010–2013 → 3079/2010.
3. Kết quả kiểm được hợp với kết quả regex; Qwen lỗi hoặc output hỏng → giữ kết quả regex (`FALLBACK`). Phạm vi này dùng chung
   cho làm rõ, router, truy xuất, sinh câu trả lời và cả hai arm ép nhánh.
4. Trong `main` chỉ còn `QWEN_ALWAYS_V2` và `OFF` (chỉ regex, đường quay về). Các biến thể đã đo (`QWEN_V1` gọi khi regex
   còn dấu hiệu chưa rõ với `HELPER_V1`; `QWEN_ALWAYS_V1` với `FULL_V2` bỏ ví dụ, v4 30/40), công cụ đo `scope_probe` và
   bộ `scope-probe-v1…v4.json` nằm trong tag Git `dev-history-20261114` (F30).

## Bằng chứng (bộ câu thử agent tự viết từ corpus, khóa sha256 trước khi đo)

| Bộ | Regex | QWEN_ALWAYS_V2 |
|---|---|---|
| scope-probe-v4 (40) | 21 | 38 (sai câu không dấu "hien hanh" và v4-18, đáp án có thể tranh luận) |
| scope-probe-v3 (43) | 16 | 40 (chấm lại 0 call từ output đã lưu) |
| v2.3 (245) | 245 | 245, không câu nào sai đi (chấm lại 0 call) |

So sánh cùng v4: FULL_V2 không thinking 30, FULL_V2 có thinking 33. Bỏ ví dụ là nguyên nhân chính, thinking không giúp.
Receipt: `D:/archive-KLTN/edu-law-chatbot-dev-20261114/tmp/f28/` (`scope-probe-v4-always/`, `diag-v4-*`, `rescore-fullv1-always.json`), manifest
`SHA256SUMS.tsv` cùng thư mục ([F30](../operations/repo-cleanup-20261114.md)).

## Giới hạn

- Prompt `FULL_V1` được chọn sau khi đo trên v4 nên v4 không còn là phép thử độc lập.
- Số v3 và v2.3 chấm lại từ output cũ, giả định `PROMPT_FULL_V1` không đổi từ F28.2j.
- Mỗi câu thêm một call. Câu viết không dấu vẫn có thể bị bỏ sót.
- Router vẫn chỉ thấy 8 Điều đầu của gói Hybrid; rủi ro căn cứ nằm ngoài danh sách đó xử lý một phần ở
  [ADR-0123](0123-router-v10-1a-no-article-rule.md).
