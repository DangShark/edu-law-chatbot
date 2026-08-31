# Bản đồ artifact dữ liệu

Tài liệu này là điểm vào để phân biệt dữ liệu đang dùng, bộ so sánh và artifact
lịch sử. Không coi mọi file JSON trong `data/` là đầu vào runtime.

## Bảo vệ tuyệt đối

- `main_data/`: ba nguồn canonical và một bản extraction support; không sửa/xóa.
- `processed/clean-tree.json`: Clean Tree chính thức mà Graph, mapping và R2 lock
  cùng tham chiếu bằng SHA-256.
- `interim_markdown/tree_candidates/candidate-tree.json`: Tree trước publication,
  giữ để truy vết.
- Mọi `processed/entity-tree-mapping*.json`: mapping đi kèm các Graph so sánh.

## Bộ đang dùng — Graph v4.1

- Graph: `processed/clean-graph-v4-1.json`.
- Mapping: `processed/entity-tree-mapping-v4-1.json`.
- Redirect: `graph_extraction/entity-redirects-v4-1.json`.
- Publication manifest: `processed/selective-isolate-cleanup-v4-1.manifest.json`.
- Quality/topology/visualization/pilot: các file có hậu tố `v4-1` trong `reports/`.
- Khóa kỹ thuật: `../configs/retrieval/r2-lock-v2.json`.

## Bộ giữ để so sánh

Các mốc `clean-graph.json`, `clean-graph-v2.json`, `clean-graph-v3.json`,
`clean-graph-v4-final.json` và mapping/manifest/report tương ứng được giữ. Các
file `clean-graph-v4.json` và `clean-graph-v4-repaired.json` là stage nội bộ phục
vụ tái lập v4-final, không phải Graph demo.

## Provenance v4.1 cần giữ

Giữ `clean-graph-v4-final*`, `entity-tree-mapping-v4-final.json`,
`canonical-entities-v4.json`, `entity-redirects-v4.json`, toàn bộ nhóm
`relation-selective-cleanup-*-v4-1`, `graph-selective-cleanup-review-*-v4-1` và
`selective-isolate-cleanup-plan-v4-1.json`.

## Archive và file tạm

- `graph_extraction/_archive/` và `reports/_archive/` chứa lịch sử không còn
  consumer trực tiếp. Không dùng chúng làm input runtime; xem
  `inventory-before.json` để phục hồi đường dẫn/hash khi cần.
- `tmp/_pending-delete-2026-08-30/` là vùng cách ly output test/cache chờ xóa vật
  lý. `tmp/retrieval-lab-stage/` không thuộc đợt dọn này.
- `model_cache/` và `indexes/` có thể tái tạo nhưng hiện được giữ để tránh tải lại
  model và rebuild Standard RAG trước demo.

## Quy tắc dọn tiếp theo

Không xóa Tree, Graph v4.1, mapping, redirect, manifest hoặc artifact có trong
R2 lock. Với output LLM chưa track Git, ưu tiên archive kèm hash thay vì xóa.
