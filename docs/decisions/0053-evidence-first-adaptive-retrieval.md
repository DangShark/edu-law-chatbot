# ADR-0053 — Cải tiến Adaptive theo nhóm căn cứ nguyên vẹn

Ngày 04/10/2026. ACCEPTED theo yêu cầu triển khai của người dùng; bổ sung
ADR-0043/0044/0052, giữ Adaptive Hybrid + BookRAG và nhánh QLoRA.

## Vấn đề

[Audit T83](../operations/retrieval-hybrid-gap-diagnosis-20261004.md) xác nhận
clarification chặn nhầm, packing mất căn cứ đã có trong candidates, substring
scorer không nhận fragments xen điểm, và budget hai nhánh khác accounting.

## Quyết định

- Version metric kiểm mọi visible source fragment cho covered child ở cả
  top-5/toàn context; không credit metadata-only hoặc candidates.
- Phân biệt tra cứu quy định/xét riêng điều kiện với áp dụng toàn hồ sơ trong
  clarification. Schema theo role không thay citation/semantic gates.
- BookRAG chọn khoản + các điểm nguyên vẹn; ngân sách 36.000 UTF-8 text bytes
  giống Hybrid. Giữ metadata/provenance và không cắt text để vừa. Rank nhóm
  căn cứ trực tiếp trước support ancestors; không gọi heading là full article.
- Lexical family lookup bổ sung dense/graph trên Tree/index đã khóa, theo
  question/subquery thật và scope. Không chạy cả hai retriever thường trực
  hoặc dùng gold chọn nhánh; escalation bounded có trace.
- Lưu validated planner, family ranks/selected/deferred và normalized nguyên
  nhân fallback; không lưu secret hoặc raw service failure body.
- Đo ba biến thể cùng metric/context contract; điểm hệ thống theo nhánh thực
  tế. Không tuyên bố thắng baseline chỉ từ đổi metric hoặc retrieval recall.
- Với generation nhiều văn bản, internal JSON có `documentCoverage` theo
  từng requested document, ánh xạ claim index đến citation của chính văn bản
  đó. Local validation và retry có feedback cụ thể phát hiện bỏ sót văn bản
  trước verifier; cho phép khai báo nguồn thực sự thiếu. Giữ sections, public
  response và citation/semantic gates; coverage không chứng minh nội dung đúng.
  Sinh sections/claims trước rồi ánh xạ indices có thật; giới hạn độ dài theo
  số vế hỏi. Giữ strict unique/bounds local và không gửi `uniqueItems` cho
  XGrammar vì backend không hỗ trợ keyword đó.
  Quyết định này xuất phát từ live smoke có đủ căn cứ 2014/2022 nhưng generator
  bỏ citation 2014. Áp dụng sau khi retrieval benchmark đã đóng băng hoàn tất.

Đây là legal adapter ứng dụng, không tuyên bố tái lập nguyên bản
[Adaptive-RAG](https://arxiv.org/abs/2403.14403) hoặc
[BookRAG](https://arxiv.org/abs/2512.03413). Hai paper hỗ trợ lựa chọn chiến lược
thích ứng và khai thác cấu trúc; hiệu quả corpus này phải kiểm chứng thực tế.

[Task/acceptance T84](../../tasks/evidence-first-adaptive-improvement-plan.md).
Pilot đã dùng debug tiếp tục là development; baseline winner cuối cần test
held-out reviewed và answer/citation evaluation. Không sửa corpus/graph/model.
