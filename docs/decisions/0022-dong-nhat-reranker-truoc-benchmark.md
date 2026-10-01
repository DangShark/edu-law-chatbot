# ADR-0022: Đồng nhất reranker trước benchmark

## Trạng thái

Ngày 08/09/2026, người thực hiện đồng ý giữ yêu cầu cùng reranker và kiểm lại
development trước pipeline sinh benchmark. Đây là quyền triển khai/kiểm tra,
không phải phê duyệt kết quả R2 hoặc gold benchmark.

## Quyết định

- Giữ Standard `standard-v1-1.yaml` nguyên trạng với `reranker: DISABLED`.
- Dùng `hierarchical-v4-2-matched.yaml` cho bước kiểm chứng và freeze tiếp theo.
  Config chỉ đổi `tokenOverlapWeight` từ 0.15 thành 0.0 so với v4.2.
- Trọng số 0 bỏ hẳn token-overlap rerank: giữ điểm/thứ tự fusion, không thêm
  trace `RERANK`. Default 0.15 và config lịch sử không đổi.
- Giữ Tree/Graph/mapping/index, candidate limits, fusion weights, resolver,
  comparative document-coverage selector và structural context ordering.
  So sánh vẫn đo hai chiến lược retrieval; không quy delta riêng cho graph.
- Không thêm reranker vào Standard, không đổi embedding hoặc tune tham số để
  tối ưu kết quả lần này. Không chọn lại cấu hình bằng benchmark test.

## Verification và giới hạn

Pilot matched trên 16 grounded development case: Standard Recall@5 0.770833,
Hierarchical 1.0; relevance MRR@5 lần lượt 0.488542 và 0.651042.
Control v4.2 trên cùng implementation có Hierarchical MRR@5 0.640625;
matched không có Recall regression. Hai matched run có cùng result signature
`cda559d3928032d2f5c2cb67d2107da5dc766bbd42f598b17623d6e796c4c039`.
Đây không phải answer accuracy hoặc held-out benchmark.

Report nằm trong `data/reports/hierarchical-rag-pilot-v4-2-matched.json`,
`*-matched-repeat.json`, `*-control.json`, `*-matched-comparison.json`.
Các report cũ không bị ghi đè. Full hash preflight/source gate T57, gold contract
T58/T58A và phần còn lại của protocol T59 vẫn chưa hoàn tất; chưa mở authoring.

Verification: 316 tests pass với
`uv run pytest packages/data_pipeline/tests packages/rag_engine/tests packages/eval_harness/tests -q --basetemp=tmp/matched-reranker-tests -p no:cacheprovider`;
Ruff đạt cả ba package; mypy đạt 81 source file. Windows khóa thư mục pytest mặc
định; thư mục thử ngoài `tmp/` bị output allowlist từ chối đúng thiết kế.
Không nới output guard hoặc sửa test để bỏ qua lỗi. FastEmbed 0.8.0 cảnh báo
mean pooling so với bản cũ; không đổi dependency/model trong lượt này, Standard
control/matched giữ cùng config/index và kết quả. T57 vẫn cần khóa fingerprint.
