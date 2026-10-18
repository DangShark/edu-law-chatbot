# Bản đồ artifact dữ liệu

## Hiện hành 15/10/2026 — serving bundle full review T128

Runtime đọc `configs/retrieval/bookrag-v1.yaml`, hiện trỏ
`data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`:

- `citation-tree.json` và `source/trees/*/{legal-records,tree}.json`: Tree nhập
  BookRAG tương thích `processed/clean-tree-v1-1.json`.
- `source/graph.json`: rà đủ 3.667 node/2.726 cạnh ngữ nghĩa; sửa 38 node,
  ngừng dùng 6 node, loại thêm 179 cạnh và đổi loại/hướng 3 cạnh. Serving còn
  3.661 node/2.540 semantic edges; raw giữ rejected records để audit.
- `source/full-review.json`, `source/full-review-notes.json`, `manifest.json`:
  ledger 10.057 records, quyết định primary AI review và lineage/hash.
- `source/vector-review.json`/`vectors.npz`: re-embed 28 label rows bằng pinned
  AITeamVN2048; mọi family/remaining entity rows giữ nguyên. Mapping/crosswalk
  giữ nguyên; Hybrid vẫn `standard-v1-3`.

Parent T127 `bookrag-aiteamvn-2048-v1-reviewed-20261015` và original
`bookrag-aiteamvn-2048-v1` giữ nguyên cho lịch sử/rollback. Mục v4.2/v5
bên dưới là danh mục processed lịch sử, **không còn là pointer runtime**.
[ADR0092](../docs/decisions/0092-full-source-reviewed-bookrag-graph.md),
[báo cáo T128](../docs/operations/t128-full-graph-review-20261015.md).
Đây là rà nghĩa theo nguồn do AI thực hiện, không chứng nhận pháp lý hoặc tăng
điểm đã đo. Source caveats/literal variants giữ trong report; audit/review T127
được copy nguyên byte là hồ sơ lịch sử, không phải count/coverage T128.

## Benchmark gộp T95 (06/10/2026)

`benchmarks/gold-300-candidates-v1.json` thay ba dataset riêng: 1–200 pilot v2,
201–250 v8, 251–300 scenario v9. Chỉ đổi caseId của hai nhóm 50, giữ nội dung;
268 grounded/11 clarification/21 insufficient. [Danh mục](benchmarks/README.md)
và [mapping nguồn](../docs/operations/gold-300-merge-20261006.manifest.json).
Lock v8 lưu lịch sử trong archive; mục T94 bên dưới là snapshot trước gộp.

## Benchmark sau T94 (06/10/2026)

`benchmarks/` giữ pilot200 v2, gold50 v8, scenario50 v9, JSON Schema/standards,
framework/approval lock và development fixture đang dùng. [README](benchmarks/README.md)
là danh mục active. 24 hồ sơ và dataset lịch sử được chuyển nguyên byte sang
`output/archives/benchmark-history-20261006/`; kế hoạch tiến độ sang `tasks/`.
[Receipt giữ/chuyển/xóa](../docs/operations/benchmark-cleanup-20261006.manifest.json)
cung cấp mapping/hash. Không chuyển điểm cũ sang gold mới hoặc đổi approval.

`data/main_data/` là corpus canonical bất biến. `data/interim_markdown/`,
`data/graph_extraction/`, `data/reports/` và `data/indexes/` có provenance riêng;
không coi chúng là cache chỉ vì là dữ liệu dẫn xuất.

## `data/processed/` — bộ đã lưu, lịch sử trước serving bundle

Thư mục này chỉ giữ 10 file của hai bộ sau:

- Bộ mặc định lịch sử: `clean-tree-v1-1.json`, `clean-graph-v4-2.json`,
  `entity-tree-mapping-v4-2.json`, `review-correction-v4-2.manifest.json`.
- Graph v5 thử nghiệm: `clean-graph-v5.json`, `entity-tree-mapping-v5.json`,
  `canonical-entities-v5.json`, `entity-redirects-v5.json`,
  `graph-unresolved-v5.json`, `graph-build-v5.manifest.json`.

Ở thời điểm hồ sơ lịch sử này, Graph v5 đã publish kỹ thuật nhưng chưa thay v4.2. Không tráo Tree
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
