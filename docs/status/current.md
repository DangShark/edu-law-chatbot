# Trạng thái hiện tại (14/11/2026)

## Hệ thống

- Hệ thống chính: Adaptive Tree–Graph RAG, cấu hình đóng băng `RESEARCH_PROFILE_ENVIRONMENT`
  ([ADR-0120](../decisions/0120-retrieval-reading-router-v10-1.md) + sửa nhận năm nhập học F22.1) cộng bước phạm vi
  văn bản regex + Qwen luôn cùng chạy (`QWEN_ALWAYS_V2`, [ADR-0122](../decisions/0122-scope-extraction-regex-and-qwen.md),
  14/11, sửa hai lỗi smoke F28.1) và router V10.1A ([ADR-0123](../decisions/0123-router-v10-1a-no-article-rule.md), 14/11:
  router không nêu Điều nào thì đi Hierarchical). Không tinh chỉnh thêm trước lượt chạy cuối.
- App (`apps/api`, `apps/web`) chạy đúng cấu hình này; mô tả trong
  [system-overview](../architecture/system-overview.md).

## Đánh giá cuối

- Benchmark **capability-v1**: 300 câu, khóa 13/11/2026 (sha256 `2202fbec…89f0`), nằm ngoài repo;
  commitment ở [data/benchmarks](../../data/benchmarks/README.md).
- Hệ thống so sánh: Adaptive, ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG, RAPTOR
  ([ADR-0121](../decisions/0121-capability-benchmark-and-final-baselines.md)).
- Bộ chấm chung `edu_law_eval.capability` đã viết và kiểm offline; judge live đã chạy thử 43 call (JSON hợp lệ 100%);
  adapter cho cả năm hệ thống đã viết và kiểm offline.
- Chưa chạy hệ thống nào trên bộ capability-v1.

## Bước kế

1. ~~Đóng băng~~: xong 14/11/2026, tag `freeze-20261114`, [manifest](../operations/freeze-20261114.md).
2. Chạy năm hệ thống đúng một lần trên bộ khóa, chấm bằng bộ chấm chung.
3. Ghi kết quả vào khóa luận.

## Dọn repo 13/11/2026

Lịch sử phát triển (harness thí nghiệm T140–T167, ADR lịch sử, nhật ký đo, bộ v2.x) nằm trong tag Git
`dev-history-20261113`; dữ liệu cục bộ đi kèm (thư mục `tmp/`, bản scan bộ cũ) được chuyển sang kho ngoài repo có
manifest sha256. Receipt: [repo-cleanup-20261113](../operations/repo-cleanup-20261113.md).

## Dọn repo 14/11/2026 (F30)

Mã thí nghiệm F28/F29 không chạy trong bản phục vụ (router V10.2/V10.2B, các biến thể bước phạm vi, công cụ đo và bộ
`scope-probe`) nằm trong tag Git `dev-history-20261114`; biên nhận `tmp/` F26–F29 ở `D:/archive-KLTN/edu-law-chatbot-dev-20261114/` có manifest sha256. Receipt:
[repo-cleanup-20261114](../operations/repo-cleanup-20261114.md).
