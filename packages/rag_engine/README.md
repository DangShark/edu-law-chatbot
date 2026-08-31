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

### Entity Extraction v4 — closed coverage

V4 bỏ trần tám entity/Điều bằng hai pass độc lập `PROVISION` và `CONCEPT`. Mỗi
`ARTICLE`/`CLAUSE`/`POINT` là một target và phải nhận đúng một disposition:
`PROPOSED_ENTITY`, `COVERED_BY_EXISTING_ENTITY`, `NO_ENTITY_REQUIRED` hoặc
`ENTITY_REVIEW`. Context có thể chia một Điều dài thành nhiều request nhưng không
được bỏ target. Smoke lấy một context khó của mỗi văn bản cho từng pass.

```powershell
uv run edu-law-rag prepare-entity-batch-v4
uv run edu-law-rag extract-entity-smoke-v4 --env-file .env --confirm-live-api
uv run edu-law-rag extract-entities-v4 --env-file .env --confirm-live-api
uv run edu-law-rag retry-entity-failures-v4 --env-file .env --confirm-live-api
uv run edu-law-rag consolidate-entities-v4
```

Cấu hình hiện hành dùng tối đa 12 target/context, 32.768 output token và bốn
request đồng thời. Đây là giới hạn vận hành của gateway, không phải giới hạn số
entity trong một Điều: mọi chunk của Điều đều được chạy và tổng coverage phải đạt
100%. Batch 24 target đã bị loại sau khi cùng context lặp HTTP 524; batch 16 cũng
bị loại khi full pilot có 8/43 context lỗi. Candidate và
disposition lần lượt nằm ở `entity-candidates-v4.json` và
`entity-dispositions-v4.json`; candidate vẫn `UNREVIEWED` cho tới review gate.
Retry kéo dài dùng split repair 6→3→1 target/request và chỉ ghép context cha khi
mọi target con hợp lệ. `PROVISION` được định danh theo tên cùng evidence node để
không gộp quy định cùng tên ở node/văn bản khác nhau. Semantic review dùng
`entity-review-v4.yaml`; proposal không có quyền publish canonical/Graph.

Sau semantic final review, chuẩn bị catalog identity v4 và review trùng danh tính:

```powershell
uv run edu-law-rag prepare-entity-disposition-review-v4
uv run edu-law-rag review-entity-dispositions-v4 --env-file .env --confirm-live-api
uv run edu-law-rag finalize-entity-disposition-review-v4 --confirm-review
uv run edu-law-rag prepare-entity-identity-source-v4
uv run edu-law-rag prepare-entity-resolution --config configs/graph/entity-resolution-v4.yaml
uv run edu-law-rag review-entity-identities --config configs/graph/entity-resolution-v4.yaml --env-file .env --confirm-live-api
```

Catalog staging chỉ giữ `DOCUMENT`, entity v2 được closed disposition tham chiếu
và candidate v4 đã duyệt. Manifest ghi rõ entity v2 retained/retired và số
disposition chưa khóa. Identity proposal phải qua final review, kiểm redirect cycle
và canonical publisher; không được chuyển sang Relation v4 khi
`unresolvedDispositionCount` còn lớn hơn 0.

Milestone hiện tại đã khóa đủ 20/20 disposition còn mở, tạo identity source 1.694
entity và publish xác định canonical v4 gồm 1.667 entity/27 redirect; số disposition
chưa giải quyết bằng 0.

## Trích xuất relation

T26 dùng một Điều cùng toàn bộ Khoản/Điểm con cho mỗi request; phần quyết định có một
context riêng cho mỗi văn bản. Catalog gồm ba `DOCUMENT`, các `PROVISION` của cùng
logical document và entity cục bộ. Tạo batch offline:

```powershell
uv run edu-law-rag prepare-relation-batch --config configs/graph/relation-extraction-v1.yaml
```

Smoke và full run đều cần opt-in live API. Runner ghi checkpoint sau từng context và
retry riêng failure. Retry giữ lỗi request theo từng context rồi tiếp tục các failure
khác; rate-limit vẫn dừng batch để tránh gọi API ngoài kiểm soát:

```powershell
uv run edu-law-rag extract-relation-smoke --config configs/graph/relation-extraction-v1.yaml --env-file .env --confirm-live-api
uv run edu-law-rag extract-relations --config configs/graph/relation-extraction-v1.yaml --env-file .env --confirm-live-api
uv run edu-law-rag retry-relation-failures --config configs/graph/relation-extraction-v1.yaml --env-file .env --confirm-live-api
```

Relation v4 dùng `configs/graph/relation-extraction-v4.yaml` và canonical entity v4.
Catalog mỗi request chỉ chứa entity cục bộ, ba `DOCUMENT` và provision thuộc Điều
được dẫn chiếu rõ. Context phức tạp được partition tại biên Tree; union các part phải
giữ đủ node/entity của context gốc. Bốn giới hạn vận hành (15 local entity, 24 cặp
concept–provision, 8 node và `node × provision <= 32`) không phải trần extraction:
mọi part đều được chạy. Do FPT gateway trả HTTP 524 khi concurrent, v4 chạy tuần tự
và checkpoint sau từng context:

```powershell
uv run edu-law-rag prepare-relation-batch --config configs/graph/relation-extraction-v4.yaml
uv run edu-law-rag extract-relation-smoke --config configs/graph/relation-extraction-v4.yaml --env-file .env --confirm-live-api
uv run edu-law-rag extract-relations --config configs/graph/relation-extraction-v4.yaml --env-file .env --confirm-live-api --limit 10
uv run edu-law-rag retry-relation-failures --config configs/graph/relation-extraction-v4.yaml --env-file .env --confirm-live-api
```

Smoke v4 đạt 5/5. Full report
`data/graph_extraction/relation-full-v4-workload-aware-sequential.json` đã đạt
405/405 và 0 failure. Hợp nhất tạo 2.406 candidate; second-pass review duyệt
2.388, bác 18 và precision sample phân tầng đạt 60/60 = 100%.

Chỉ full report 167/167, 0 failure mới được hợp nhất. Lệnh offline sau union evidence
trùng ID, giữ confidence nhỏ nhất và không tự phê duyệt candidate:

```powershell
uv run edu-law-rag consolidate-relations
```

Artifact v5 gồm `relation-full-v5.json`, `relation-candidates-v5.json` và review mẫu
`relation-review-sample-v5.json` trong `data/graph_extraction/`. Chúng là output local;
911 candidate vẫn `UNREVIEWED` và không được dùng cho retrieval trước review gate.

Relation extraction v2 dùng canonical entity set và prompt v6 có thêm `REGULATES`.
Live full report `relation-full-v6.json` đạt 167/167 context, 0 failure; bước hợp nhất
offline tạo `relation-candidates-v6.json` với 1.183 candidate `LLM`/`UNREVIEWED`.
Artifact này chỉ được publish vào Clean Graph v2 sau review gate T30F.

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

Graph v2 review lại riêng toàn bộ relation v6 trên canonical entity set; 839 entity
đã qua identity gate không bị gửi lại cho LLM. Sau khi reviewer-proxy khóa final
manifest, publication còn bị chặn bởi mẫu `REGULATES` phân tầng theo ba văn bản và
ba dải confidence. Mẫu và kết quả review đều khóa SHA-256 với candidate/final review;
precision dưới 95% làm `build-clean-graph` dừng:

```powershell
uv run edu-law-rag review-graph-candidates --config configs/graph/graph-review-v2.yaml --env-file .env --confirm-live-api
uv run edu-law-rag finalize-graph-review --config configs/graph/graph-review-v2.yaml --confirm-review
uv run edu-law-rag prepare-regulates-precision-sample --config configs/graph/graph-review-v2.yaml
uv run edu-law-rag finalize-regulates-precision-review --config configs/graph/graph-review-v2.yaml --confirm-review
uv run edu-law-rag build-clean-graph --config configs/graph/graph-review-v2.yaml
```

Reviewer điền đủ candidate trong
`data/graph_extraction/regulates-precision-judgments-v1.json`; không được mặc định
approve hoặc bỏ qua mẫu khó. Output v2 dùng tên riêng (`clean-graph-v2.json`,
`entity-tree-mapping-v2.json`, `graph-unresolved-v2.json`) nên không ghi đè baseline
v1.

Kết quả T30F: review 79/79 batch, 0 failure; precision sample 60/60 = 100%; Graph
v2 có 839 entity và 1.171 relation, gồm 400 `REGULATES`. Audit xác nhận 0 dangling,
0 self-loop, mapping phủ 100% và rebuild giữ nguyên byte/hash.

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

Graph v4.1 dùng `hierarchical-v4-1.yaml`, `traversal-v4-1.yaml` và
`tree-expansion-v4-1.yaml`. Final selector chỉ bảo đảm document coverage khi câu hỏi
nêu trực tiếp ít nhất hai năm thuộc corpus; câu hỏi thường giữ nguyên ranking. Seed
`JUSTIFIED_RETRIEVAL_ONLY` chỉ resolve về Tree evidence, không semantic traversal.

## Quality audit Tree–Graph

T30A cung cấp quality gate offline, hash-bound cho bốn artifact đã publish:
`clean-tree.json`, `clean-graph.json`, `entity-tree-mapping.json` và
`clean-graph.manifest.json`.

```powershell
uv run edu-law-rag audit-graph-quality
```

Lệnh ghi báo cáo xác định vào
`data/reports/processed-artifact-quality-v1.json`. Báo cáo phân biệt Tree leaf với
orphan/isolate; tách Graph full connectivity, semantic connectivity (loại
`MAPPED_TO`) và entity chỉ có structural edge; đồng thời kiểm alias collision,
mapping/evidence, hash và manifest count. Chạy lại cùng input phải giữ nguyên byte
và SHA-256. Baseline ngày 27/08/2026 đạt `PASS`: 1.513 Tree node, 854 entity, 869
relation; 111 full isolate, 565 semantic isolate và 454 structural-only entity.

Graph v4.1 được audit bằng selective cleanup manifest cuối:

```powershell
uv run edu-law-rag audit-graph-quality `
  --graph data/processed/clean-graph-v4-1.json `
  --mapping data/processed/entity-tree-mapping-v4-1.json `
  --manifest data/processed/selective-isolate-cleanup-v4-1.manifest.json `
  --output data/reports/processed-artifact-quality-v4-1.json
```

Report v4.1 đạt `PASS`: 1.664 entity/2.577 relation, ownership 1.250/1.250
`PROVISION`, 3 full isolate và 209 semantic isolate. Ba full isolate được giữ
retrieval-only có lý do; không dùng cạnh yếu để ép isolate về 0.

Sau isolate repair, quality gate phát hiện 10 ownership gap. Chúng được trích xuất
bằng LLM và review 10/10 trước khi publisher hash-bound tạo Graph/Mapping final:

```powershell
uv run edu-law-rag apply-ownership-repairs-v4 --confirm-publication
```

T30C chuẩn bị identity case hoàn toàn offline, sau đó mới cho phép live proposal
có opt-in:

```powershell
uv run edu-law-rag prepare-entity-resolution
uv run edu-law-rag review-entity-identities --env-file .env --confirm-live-api
```

Manifest gồm exact duplicate, near-duplicate và resolver phrase collision, khóa
hash Clean Tree/Graph. Runner có checkpoint, exact case/entity coverage, evidence
grounding, một repair schema có giới hạn và seed theo `caseId` khi cần chia batch.
Output chỉ là proposal; không được dùng để sửa alias/merge hoặc retrieval trước
final review và canonical publisher T30D.

T30D chạy offline, yêu cầu reviewer xác nhận và kiểm hash proposal/manifest/graph:

```powershell
uv run edu-law-rag finalize-entity-resolution `
  --reviewer project-owner-review-proxy/codex --confirm-review
uv run edu-law-rag publish-canonical-entities
```

Override có evidence nằm tại
`data/graph_extraction/entity-resolution-overrides-v1.json`; final review,
canonical set và redirect map lần lượt là `entity-resolution-final-v1.json`,
`canonical-entities-v2.json` và `entity-redirects-v2.json`. Publisher chỉ merge vào
ID đã tồn tại, flatten redirect, gộp evidence và loại entity bị reject. Phrase còn
mơ hồ được ghi trong `ambiguousPhrases`; resolver chỉ trả trọn nhóm nếu `limit` đủ,
không chọn một entity theo thứ tự ID.

## Trực quan hóa và chẩn đoán topology

Lệnh offline sau đọc Graph v4.1, mapping và Tree đã publish, đo connectivity theo
ba lớp rồi sinh bản đồ Canvas self-contained:

```powershell
uv run edu-law-rag visualize-graph `
  --graph data/processed/clean-graph-v4-1.json `
  --clean-tree data/processed/clean-tree.json `
  --mapping data/processed/entity-tree-mapping-v4-1.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --report data/reports/clean-graph-v4-1-topology.json `
  --html data/reports/clean-graph-v4-1-visualization.html
```

Hai artifact cục bộ là `clean-graph-v4-1-topology.json` và
`clean-graph-v4-1-visualization.html`. HTML không gọi mạng; có tìm kiếm, lọc,
pan/zoom, participation status, redirect và chuyển `FULL`/`SEMANTIC`/`GROUNDING`.
Grounding sinh `PARENT_OF`/`SUPPORTED_BY` ảo từ Tree/mapping; hai cạnh này không
được ghi vào clean graph, dùng traversal hoặc tính vào semantic convergence. Nhãn
hội tụ chỉ là heuristic topology, không thay thế đánh giá độ đúng pháp lý.
Topology v4.1 có 4 component, 3 isolate và giant component 99,82%, được đánh giá
`CONVERGENT`.

## Kiểm tra

```powershell
uv run pytest packages/rag_engine/tests -q
uv run ruff check packages/rag_engine
uv run mypy packages/rag_engine/src
```
