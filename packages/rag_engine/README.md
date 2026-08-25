# Rag Engine

Package sở hữu các contract và implementation retrieval của hệ thống. Package chỉ
đọc clean Tree đã publish; không ghi hoặc sửa dữ liệu nguồn.

## Public contracts

- `RetrievalRequest`: câu hỏi và tham số truy xuất bất biến.
- `Evidence`: node có provenance trang cùng phương pháp và trace truy xuất.
- `Retriever`: protocol bất đồng bộ dùng chung cho Standard và Hierarchical RAG.

JSON public dùng camelCase; Python dùng snake_case. Backend index không được làm rò
rỉ kiểu Qdrant/NetworkX qua các contract này.

## Standard RAG v1

- Mỗi retrieval unit là một Điều cộng toàn bộ Khoản/Điểm con.
- Qdrant local lưu dense multilingual MiniLM và sparse `Qdrant/bm25`.
- Weighted RRF kết hợp dense 1 và lexical 10; baseline không mở rộng graph.
- `SourceResolver` chỉ phân giải node về file canonical đã khóa trong clean Tree.

Rebuild chỉ mục từ clean Tree:

```powershell
uv run edu-law-rag build-index --config configs/retrieval/standard-v1.yaml
```

Graph contract hiện chỉ định nghĩa bốn entity, năm relation và serialization. Mọi
candidate entity/relation thật phải do LLM sinh từ T25–T26 và bắt đầu `UNREVIEWED`.

## Chuẩn bị entity extraction

T25 dùng `DeepSeek-V4-Flash` qua FPT Marketplace. Tạo batch context offline — lệnh
này không đọc API key và không gửi request:

```powershell
uv run edu-law-rag prepare-entity-batch --config configs/graph/entity-extraction-v1.yaml
```

Khai báo secret cục bộ theo `.env.example`: `FPT_LLM_API_KEY`,
`FPT_LLM_BASE_URL=https://mkp-api.fptcloud.com/v1` và
`FPT_LLM_MODEL=DeepSeek-V4-Flash`. Adapter cố định HTTPS host/path, dùng
non-streaming JSON response và kiểm tra evidence nguyên văn trước khi tạo candidate
`UNREVIEWED`.

Live smoke chỉ gọi đúng năm context đã khóa trong config, cần opt-in rõ ràng và có
thể resume mà không gọi lại context đã xử lý:

```powershell
uv run edu-law-rag extract-entity-smoke --config configs/graph/entity-extraction-v1.yaml --env-file .env --confirm-live-api
```

Prompt v3 giới hạn tối đa tám entity cho mỗi Điều, không coi năm học/học kỳ thông
thường là `COHORT_PERIOD`, và dùng trần 8.192 output token. Kết quả smoke nằm trong
`data/graph_extraction/entity-smoke-v3.json` và không được commit.

Sau khi smoke đạt, full runner xử lý tuần tự 167 context, ghi checkpoint sau từng
response và không gọi lại context đã hoàn tất:

```powershell
uv run edu-law-rag extract-entities --config configs/graph/entity-extraction-v1.yaml --env-file .env --limit 10 --confirm-live-api
uv run edu-law-rag retry-entity-failures --config configs/graph/entity-extraction-v1.yaml --env-file .env --confirm-live-api
```

Chỉ report full `COMPLETED` và không còn failure mới được hợp nhất offline. Lệnh sau
chỉ gộp cùng `entityId`, union alias/evidence/source context, lấy confidence nhỏ nhất
và không tạo entity mới hoặc tự đổi `UNREVIEWED` thành `APPROVED`:

```powershell
uv run edu-law-rag consolidate-entities
```

Artifact hiện tại là `data/graph_extraction/entity-full-v3.json` và
`data/graph_extraction/entity-candidates-v3.json`; cả hai là output local, không được
commit. Review gate vẫn bắt buộc trước khi candidate được dùng trong graph retrieval.

## Trích xuất relation

T26 dùng một Điều cùng toàn bộ Khoản/Điểm con cho mỗi request; phần quyết định có một
context riêng cho mỗi văn bản. Catalog gồm ba `DOCUMENT`, các `PROVISION` của cùng
logical document và entity cục bộ. Tạo batch offline:

```powershell
uv run edu-law-rag prepare-relation-batch --config configs/graph/relation-extraction-v1.yaml
```

Smoke và full run đều cần opt-in live API. Runner ghi checkpoint sau từng context và
retry riêng failure:

```powershell
uv run edu-law-rag extract-relation-smoke --config configs/graph/relation-extraction-v1.yaml --env-file .env --confirm-live-api
uv run edu-law-rag extract-relations --config configs/graph/relation-extraction-v1.yaml --env-file .env --confirm-live-api
uv run edu-law-rag retry-relation-failures --config configs/graph/relation-extraction-v1.yaml --env-file .env --confirm-live-api
```

Chỉ full report 167/167, 0 failure mới được hợp nhất. Lệnh offline sau union evidence
trùng ID, giữ confidence nhỏ nhất và không tự phê duyệt candidate:

```powershell
uv run edu-law-rag consolidate-relations
```

Artifact v5 gồm `relation-full-v5.json`, `relation-candidates-v5.json` và review mẫu
`relation-review-sample-v5.json` trong `data/graph_extraction/`. Chúng là output local;
911 candidate vẫn `UNREVIEWED` và không được dùng cho retrieval trước review gate.

## Review gate và clean graph

T27 phản biện đủ 860 entity và 911 relation bằng batch có checkpoint. Lệnh live chỉ
chạy khi có opt-in; proposal không có quyền tự publish:

```powershell
uv run edu-law-rag review-graph-candidates --config configs/graph/graph-review-v1.yaml --env-file .env --confirm-live-api
```

Sau khi proposal hoàn tất 100% và không còn failure, reviewer xác nhận final
manifest. File override riêng phải khớp SHA-256 của proposal report:

```powershell
uv run edu-law-rag finalize-graph-review --config configs/graph/graph-review-v1.yaml --confirm-review
uv run edu-law-rag build-clean-graph --config configs/graph/graph-review-v1.yaml
```

Builder kiểm hash nguồn, exact decision coverage, evidence nguyên văn, relation
policy và endpoint được duyệt. Artifact T25–T26 vẫn giữ `UNREVIEWED`; chỉ
`data/processed/clean-graph.json` chứa bản sao `APPROVED` dùng cho retrieval.
`data/reports/graph-unresolved.json` lưu mọi candidate bị loại.

Kết quả hiện tại: proposal 104/104 batch, 0 failure; clean graph có 854 entity và
869 relation, unresolved có 6 entity và 42 relation. Graph nạp được bằng NetworkX,
không có dangling endpoint và rebuild giữ nguyên byte/hash.

## Graph traversal

T28 cung cấp `GraphTraverser` thuần offline. Config MVP nằm tại
`configs/graph/traversal-v1.yaml`: allowlist đúng năm relation, duyệt hai chiều,
mặc định 1 hop và tối đa 20 entity tính cả seed. Schema chặn cấu hình vượt 2 hop
hoặc 20 node.

Traversal chỉ đi qua entity/relation `APPROVED`, dùng BFS có thứ tự xác định, không
lặp entity khi graph có cycle và báo `NODE_LIMIT` khi fan-out bị cắt. Mỗi hit giữ
đầy đủ path gồm relation ID/type, hướng đi, hop và supporting tree node để T29 ánh
xạ sang evidence. `GraphTraverser` không làm lộ NetworkX qua public contract và
loader chỉ cho đọc graph nằm trong repository.

## Tree expansion và Hierarchical RAG

T29 dùng `TreeExpander` cho `PARENT`, `CHILDREN`, `SIBLINGS` và
`REFERENCED_NODES`. Ba operator cấu trúc chỉ đọc Clean Tree; referenced node chỉ
được resolve qua cạnh `REFERS_TO` đã `APPROVED`. Graph traversal và Tree expansion
đều có hard limit, trạng thái cắt và `limitReason` trong final trace.

`HierarchicalRetriever` lấy pool Standard, phân giải typed entity qua alias/rule,
duyệt graph, ánh xạ graph/tree về article aggregate rồi hợp nhất bằng weighted RRF
và token-overlap. Top-k được chọn theo relevance trước khi sắp context theo thứ tự
văn bản/cấu trúc. Cấu hình khóa ở `configs/retrieval/hierarchical-v1.yaml` và
`configs/retrieval/r2-lock-v1.json`.

## Kiểm tra

```powershell
uv run pytest packages/rag_engine/tests -q
uv run ruff check packages/rag_engine
uv run mypy packages/rag_engine/src
```
