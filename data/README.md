# Bản đồ artifact dữ liệu

`data/main_data/` là corpus canonical bất biến. `data/interim_markdown/`,
`data/graph_extraction/`, `data/reports/` và `data/indexes/` có provenance riêng;
không coi chúng là cache chỉ vì là dữ liệu dẫn xuất.

## `data/processed/` — bộ hiện hành

Thư mục này chỉ giữ 10 file của hai bộ sau:

- Runtime mặc định: `clean-tree-v1-1.json`, `clean-graph-v4-2.json`,
  `entity-tree-mapping-v4-2.json`, `review-correction-v4-2.manifest.json`.
- Graph v5 thử nghiệm: `clean-graph-v5.json`, `entity-tree-mapping-v5.json`,
  `canonical-entities-v5.json`, `entity-redirects-v5.json`,
  `graph-unresolved-v5.json`, `graph-build-v5.manifest.json`.

Graph v5 đã publish kỹ thuật nhưng chưa thay v4.2 làm mặc định. Không tráo Tree
v1.1 vào thí nghiệm lịch sử vì hash và nội dung nguồn khác nhau.

## Bản lịch sử và khôi phục

22 Tree/Graph/mapping/manifest cũ được chuyển nguyên byte đến
`../output/archives/legacy-processed/`; ZIP dự phòng là
`../output/archives/legacy-processed-pre-v4-2-2026-09-17.zip`. Hai vị trí này
được Git bỏ qua, phải sao lưu cùng workspace nếu cần tái lập R2/v1–v4.1.
Đã đối chiếu SHA-256 từng file trong thư mục với ZIP: 22/22 khớp.

Các config và R2 lock lịch sử vẫn giữ nguyên byte/hash và có thể tiếp tục ghi
đường dẫn `data/processed/...` cũ. Retrieval loader chỉ chuyển đường dẫn cũ
thuộc danh sách cho phép sang archive khi bản gốc vắng mặt; manifest/report lịch
sử không bị sửa lại. Lệnh CLI cũ nên truyền đường dẫn archive một cách tường
minh. Nếu cần kiểm thử đúng đường dẫn gốc, có thể chép **đúng file cần dùng**
từ ZIP về `data/processed/` rồi dọn lại sau; không dùng nhầm chúng làm mặc định.

## Báo cáo hiện hành và lịch sử

`reports/` chỉ giữ 17 file ở gốc: quality/topology/HTML v4.2–v5, pilot và
comparison v4.2–v5, input audit v5, route dev hiện hành và
`gold-pilot-20-candidates-qc-v1.md` do người biên soạn quản lý. Nhánh
`reports/bookrag-v5/` vẫn giữ report precision v5. Không đổi gold candidate.

38 report lịch sử (35 file ở gốc và 3 file từ `_archive/` cũ) nằm nguyên byte
trong `../output/archives/legacy-reports/`; ZIP dự phòng là
`../output/archives/legacy-reports-complete-2026-09-17.zip`. SHA-256 khớp
38/38. R2 lock v1/v2 vẫn kiểm đúng hash các report được chuyển; nội dung khóa
không thay. Archive bị Git bỏ qua: mang theo khi tái lập thí nghiệm cũ.

`data/graph_extraction/_archive/` là archive khác, không thuộc đợt dọn report.
Không xóa corpus, gold, artifact hiện hành hay archive khi chưa kiểm consumer
và hash. Xem ADR-0028 và ADR-0029.
