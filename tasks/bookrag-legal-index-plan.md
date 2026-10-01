# T74 — BookRAG Legal Index từ Markdown quy chế đào tạo

Ngày: 27/09/2026. Trạng thái: **DRAFT — chờ người thực hiện xem xét**.

Luồng được yêu cầu: **phân tích → kế hoạch → người thực hiện xem xét → thực hiện**.
Hiện chỉ hoàn thành phân tích và kế hoạch. Chưa sửa code BookRAG/runtime,
chưa gọi extraction API, chưa tạo hoặc thay thế graph/tree/mapping.

## 1. Mục tiêu và ranh giới

Dùng code BookRAG gốc làm nền cho pipeline tạo mới Tree, Graph và GT-Link/mapping
phù hợp ba quy chế đào tạo. Đưa artifact đã kiểm chứng về Edu-Law qua contract
rõ ràng và tìm cấu hình retrieval phù hợp bằng thực nghiệm development.

- Baseline bất biến: Tree v1.1 + Graph/mapping v4.2 + runtime sau T73.
- Candidate mới có tên riêng `bookrag-legal-v1`; không ghi đè hoặc đổi tên v5 đã có.
- Corpus vẫn đúng 3079/2010, 5115/2014, 3626/2022. Text hỗ trợ 3626 không phải
  document thứ tư; citation phải trỏ về PDF scan canonical.
- Giữ Adaptive gồm Hybrid, Hierarchical, Clarification và Citation Verifier;
  GENERAL_LLM và QLoRA theo ADR hiện hành không bị thay thế.
- Không khẳng định tương đương BookRAG nguyên bản: pipeline này điều chỉnh đầu
  vào, ontology, provenance và giới hạn workflow cho quy chế tiếng Việt.
- Quality gate dữ liệu phục vụ sản phẩm; không tự mở rộng phạm vi nghiên cứu
  ngoài Tầng 2/3 đã thống nhất trong intent và ADR-0021.

## 2. Phân tích đã thực hiện

### 2.1 Đầu vào thực tế

Thư mục đúng là `D:/edu-law-chatbot/data/interim_markdown/documents`.
Đã đọc front matter, marker trang, annotation scope và lấy SHA-256 bằng đọc file:

| Markdown | Bytes | Marker trang | SUPPORT_TEXT | SHA-256 |
|---|---:|---:|---:|---|
| vnu_qd_3079_2010.md | 180228 | 55 | 0 | 6c179597030c9abcee37598d3956b9fc2047e3aa6030977d26cf7b4fd257d12d |
| vnu_qd_5115_2014.md | 109988 | 50 | 0 | 9cbdf71fb43397afabd8e0f8b3409557adb7b9bcbfe27e640def692c0812bcc0 |
| vnu_qd_3626_2022.md | 139065 | 53 | 52 | d576f5d96f0c932853099930d433179af07f81c6bc151514da59293cdbf0da83 |

Front matter có logical document, canonical PDF/hash, total_pages và status;
body có PAGE/METHOD/SUPPORT_PAGE/SOURCE_TEXT_SHA256. Đây là đầu vào đã có
provenance, không cần MinerU/VLM/OCR lại trong phương án Markdown.
Số marker và status complete chưa chứng minh nội dung đúng toàn bộ; preflight
phải kiểm manifest trang và hash PDF. Không parse cây chỉ theo số dấu `#`:
Markdown có tiêu đề lặp đầu trang, số Điều lặp giữa quyết định và quy chế đính
kèm, và văn bản tiếp nối qua trang.

### 2.2 BookRAG gốc

Checkout `D:/BookRAG` sạch tại commit
`5ddf9eb4b4806cddf3c2a98e195f72866b1ab694` khi kiểm tra.

| Nguồn code | Nhận xét ảnh hưởng triển khai |
|---|---|
| Core/pipelines/doc_tree_builder.py:66 | Entry point PDF/MinerU, không phải importer bộ Markdown pháp lý này. Cần thêm đường MD. |
| Core/Index/Tree.py:14 | Node ROOT/TITLE/TEXT/TABLE/IMAGE/EQUATION, ID int; chưa có legal type/identity/provenance như Edu-Law. |
| Core/Index/Graph.py:18,44,77 | Entity/relation có source_ids; graph dùng nx.Graph. Cạnh giữa cùng cặp có thể ghi đè; hướng quan hệ không được topology bảo toàn. |
| Core/pipelines/kg_extractor.py | Có LLM extraction theo loại node, nhưng prompt/type tổng quát và source_ids chưa đủ quote evidence pháp lý. |
| Core/pipelines/kg_builder.py:182 | Extraction → basic/advanced refiner → refine_entities/refine_relation. Phải kiểm mọi bước tránh merge hoặc rewrite làm mất bằng chứng. |
| Core/pipelines/kg_refiner.py:490 | `len(sel_entities) == ranked_results` so int với list: nhánh all-selected không hoạt động như comment. Cần test RED rồi sửa ở bản làm việc. |
| Core/provider/llm.py:115,170 | Có Qwen-specific extra_body và beta structured parse; không mặc định tương thích FPT. |
| Core/rag/gbc_retrieval.py:60,124 | Text dài bị lấy chunk đầu; graph rank có PageRank và thêm semantic similarity links. Cần giữ coverage và phân biệt ranking links với factual relations. |
| Core/Index/GBCIndex.py:35 | Entity vector index cần embedding; advanced ER còn cần reranker. Có LLM không đồng nghĩa đủ toàn bộ dependency. |

Không chỉ sửa tên file/schema sau khi chạy: thông tin có thể đã mất tại bước
ghi graph/refinement. Phải lưu raw mentions, directed relation candidates và
merge lineage **trước** bước có thể mất thông tin.

### 2.3 Paper và cách truy vấn

[Paper gốc](https://arxiv.org/pdf/2512.03413), §4–5: BookIndex liên kết tree,
entity graph và mapping. Entity resolution dùng vector candidates, reranking
và gradient selection; retrieval chọn scope qua entity/section, xếp hạng bằng
graph và text, kết hợp Skyline, và phân rã câu phức tạp.

Đây là các cơ chế cần thử, không phải bằng chứng chúng tối ưu trên ba quy chế.
Pseudo-code ER và phép tính gradient trong checkout cần đối chiếu, ghi rõ quy
tắc thực thi và test; không sao chép công thức mà không kiểm trường hợp biên.

### 2.4 Repo khóa luận

- `parse_legal_markdown` trong data_pipeline đã hiểu front matter, marker trang,
  legal scope và provenance. Tận dụng API này để rederive cây từ MD, không copy
  parser và không lấy clean-tree cũ làm kết quả build mới.
- `graph/models.py` dùng typed directed relations và supporting quote;
  ontology hiện hành có 4 entity type và 6 relation type.
- Runtime đang cố định `hierarchical-v4-2.yaml`; provider hiện hành chỉ chấp
  nhận DeepSeek chính thức. Yêu cầu mới dùng FPT phải được thể hiện bằng adapter
  và ADR/config riêng; không sửa allowlist provider cũ thành chấp nhận mọi URL.
- T73 sửa boundary/scope/quota, nhưng graph-only paraphrase còn yếu và thường
  chạm budget. Vector entity lookup, scope selection và graph rank là ứng viên
  phù hợp để thử; chưa có bằng chứng chọn PPR/Skyline làm default.

## 3. Kiến trúc đề xuất

```text
3 Markdown + page manifests + canonical PDF hashes
  → preflight + legal segmentation từ MD
  → BookRAG DocumentTree với legal metadata + canonical-node crosswalk
  → BookRAG LLM extraction đã điều chỉnh cho quy chế
  → raw entities/relations/evidence journal
  → BookRAG advanced ER với scope/type/identity guards
  → typed directed multigraph + alias/redirect/merge lineage
  → entity↔Tree và relation↔evidence mapping
  → validation + semantic review + manifest
  → candidate bundle cho Edu-Law
  → retrieval experiments → cấu hình được chọn → publication
```

Chạy BookRAG trong worktree riêng dự kiến
`D:/BookRAG-worktrees/legal-v1`, tạo sau khi kế hoạch được duyệt. `D:/BookRAG`
giữ bản gốc để đối chiếu. Pipeline phải thực sự gọi lớp/hàm BookRAG; không dựng
pipeline độc lập rồi chỉ đặt tên BookRAG. Thay đổi upstream được ghi thành patch
manifest, giữ attribution/license header và commit nền.

Business logic bên BookRAG đặt trong `Core/pipelines/legal_*` và contract liên
quan; Edu-Law importer/retrieval nằm trong `packages/rag_engine/src/` và tests
tương ứng. CLI chỉ orchestration qua API công khai. Không tạo package placeholder.

### 3.1 Tree mới

- Rebuild từ MD và manifest qua parser legal hiện có, tạo Legal Tree mới và
  BookRAG tree tương ứng. Nếu cây mới bằng cây hiện tại thì báo đúng sự tương
  đương; không ép thay đổi cấu trúc để chứng minh đã xây mới.
- Giữ DOCUMENT → DOCUMENT_PART → CHAPTER → ARTICLE → CLAUSE → POINT.
  BookRAG nhận TITLE/TEXT cùng metadata legal type; bảng nếu có giữ nguyên nội
  dung và vị trí, không ép thành thực thể pháp lý mới.
- ID canonical có document/part/location; ID int BookRAG chỉ nội bộ, namespace
  theo document. Crosswalk giữ cả mapping nhiều–nhiều khi block được partition.
- Nội dung nguồn và text aggregate tách riêng, tránh đếm lặp parent/child;
  summary là navigation hint, không phải citation evidence.

### 3.2 Thực thể và quan hệ

Giữ ontology hiện hành để tương thích và đo riêng tác động pipeline mới:

| Entity | Identity/điều kiện |
|---|---|
| DOCUMENT | Logical document canonical, không gộp các năm/quy chế. |
| PROVISION | Quy định gắn location cụ thể; không merge qua document hoặc location chỉ vì nội dung tương tự. |
| LEGAL_CONCEPT | Khái niệm dùng để tìm bằng chứng; alias có nghĩa, không biến cả câu thành nhiều concept tùy tiện. |
| COHORT_PERIOD | Khóa/thời kỳ/đối tượng áp dụng có căn cứ; không suy năm tuyển sinh từ năm học hoặc năm ban hành. |

| Relation | Hướng / điều kiện |
|---|---|
| MAPPED_TO | PROVISION → DOCUMENT cùng nguồn, đúng một ownership mỗi active provision. |
| DEFINED_IN | LEGAL_CONCEPT → PROVISION thực sự định nghĩa khái niệm. |
| REGULATES | PROVISION → LEGAL_CONCEPT có quyền/nghĩa vụ/điều kiện/ngưỡng/thủ tục/thời hạn/cách tính/hệ quả trực tiếp. |
| REFERS_TO | PROVISION → PROVISION được dẫn chiếu; xử lý context location, không match số Điều đơn lẻ. |
| APPLIES_TO | PROVISION → COHORT_PERIOD có bằng chứng áp dụng. |
| SUPERSEDES | DOCUMENT → DOCUMENT có bằng chứng thay thế. |

Mỗi target có disposition đóng: extracted / no-relevant-entity / review-required
với lý do; không đồng nhất “output rỗng” với “xử lý thành công”. LLM sinh entity
và relation candidate; rule chỉ validate, cấp identity và map evidence, không
tự tạo cạnh. Bằng chứng mỗi cạnh phải kiểm được ở node và ngữ cảnh pháp lý;
quote substring đúng chưa đủ chứng minh entailment.

Điều kiện, ngoại lệ, phủ định, tỷ lệ, đối tượng và thời gian phải được giữ trong
source text/evidence và metadata candidate. Không tự mở ontology AMENDS,
EXCEPTION_TO, ORGANIZATION hoặc predicate tính toán. Nếu pilot chứng minh thiếu
ontology thì lập đề xuất ADR/spec riêng trước khi triển khai phần mở rộng.

### 3.3 Entity resolution và mapping

- Tái sử dụng advanced ER của BookRAG sau test/fix; embedding/reranker chỉ tìm
  candidate, similarity không phải quyền tự merge.
- Filter type/scope/identity trước selection. Provision/document không merge
  xuyên nguồn; concept cross-document chỉ hợp nhất khi cùng identity sau review,
  giữ evidence/applicability từng nguồn. Trong pilot xử lý ER theo document trước.
- Merge union evidence/alias, cập nhật cả endpoint, vector index và mapping;
  lưu redirect/lineage và mọi raw candidate. Không overwrite cạnh song song.
- Graph chuẩn là directed multigraph; graph undirected/weighted phục vụ ranking
  là projection dẫn xuất, không dùng để suy hướng hoặc publish relation.
- Lưu entity↔node, relation↔node/quote/span và node↔entity. Mapping phải 100%
  referential integrity; quote hỗ trợ phải có thật và citation 3626 về scan.

### 3.4 Model, provider và tài nguyên

- Primary dự kiến: DeepSeek v4 Flash qua FPT theo yêu cầu mới. Endpoint/model ID
  thực tế cần xác nhận lúc cấu hình; chưa đọc `.env`, chưa kiểm API live.
- GLM 5.2 là lựa chọn sau nếu pilot chứng minh primary không đáp ứng; không tự
  chuyển model hoặc trộn output hai model không có run manifest riêng.
- Provider adapter hỗ trợ JSON/schema của endpoint thực tế; tách Qwen-only
  extra parameters. Timeout/429/truncated/schema failure phải ghi lỗi, không
  âm thầm trả output rỗng. Repair tối đa một lượt/request rồi review-required.
- Tái sử dụng embedding pháp lý revision đã khóa nếu wrapper đáp ứng interface;
  kiểm tokenization/normalization/truncation trước khi dùng cho entity VDB.
- Reranker cần khảo sát cache/hardware và backend hiện có trong cả hai repo,
  chọn model hỗ trợ tiếng Việt và dùng cùng model ở các retrieval arm có rerank.
  Chưa mặc định yêu cầu Qwen reranker 4B trên GPU, chưa tải model mới.
- Pilot đề xuất max_workers=2, temperature=0, hard cap 200 API requests kể cả
  retry và mọi pass; cap 2 triệu input tokens/200 nghìn output tokens. Đây là
  giới hạn dự kiến để duyệt, không phải ước tính chi phí hay yêu cầu chạy đủ.
  Nếu vượt cap thì dừng với artifact có trạng thái chưa hoàn tất.
- Full-run cap/chi phí lập từ workload và usage pilot, duyệt ở checkpoint trước
  full extraction. Không hứa giá hoặc thời gian khi chưa có tokenizer/rate limit.

## 4. Truy vấn cho bundle mới

Giữ workflow ngoài và answer/verifier hiện tại; thêm strategy bên trong nhánh
HIERARCHICAL_RAG, không thêm route thứ ba hoặc agent tự do.

1. Xác định document/cohort scope bằng contract hiện có; thiếu năm của câu tra
   cứu thì giữ ba document và trả có điều kiện, không tự áp “quy chế mới nhất”.
2. Alias/location exact + lexical + vector entity candidates; kiểm scope và
   ambiguity. Có thể LLM chọn từ candidate IDs có hạn, không sinh ID mới.
3. Chọn subtree bằng mapping entity; fallback bằng Hybrid/section khi entity
   không đủ. Giới hạn theo Điều/nhóm Điều, không lấy cả Chương mặc định.
4. So sánh traversal BFS bounded với graph ranking PageRank trên subgraph đã
   filter. Mapping graph score về evidence unit; giữ direction trong graph chuẩn.
5. Hợp nhất text/graph/tree, thử RRF và Skyline theo cùng reranker/context budget.
   Nếu Skyline còn nhiều node thì cap có coverage policy và trace; không cấp
   context vô hạn hoặc loại cả một document cần cho so sánh.
6. Câu nhiều vế có decomposition giới hạn tối đa 4 subquery, cùng tổng budget
   và scope. Không sinh đáp án trung gian rồi dùng chúng làm evidence.
7. Context render giữ nguồn theo document/cấu trúc; citation từ original text.

Không nhập semantic similarity links của BookRAG vào factual graph hoặc dùng
chúng như căn cứ pháp lý. Primary strategy không dùng links này; có thể đo một
arm ranking-only riêng với nhãn rõ ràng nếu cần đối chiếu upstream.

### So sánh để chọn strategy, chưa tuyên bố tối ưu

Hai bước để tách tác động index và thuật toán:

| Thử nghiệm | Điều kiện |
|---|---|
| A: v4.2 so với bundle mới | Cùng retriever sau T73, embedding/reranker/top-k/context/model. |
| B0 | Hybrid text-only trên evidence units của tree mới. |
| B1 | Hybrid + Tree. |
| B2 | Hybrid + Graph, tắt structural expansion. |
| B3 | Hybrid + Tree + Graph bằng BFS/RRF. |
| B4 | B3 + vector entity lookup. |
| B5 | Giữ B4, thay graph BFS ranking bằng scoped PageRank. |
| B6 | Giữ B5, thay fusion bằng Skyline. |

Mỗi arm phải dùng cùng điều kiện reranker; nếu thêm reranker mới cho B4–B6 thì
chạy cả control B0–B3 với cùng reranker. Ghi riêng decomposition on/off sau khi
chọn retrieval; không thay mọi thứ cùng lúc rồi gán lợi ích cho graph.

Đo Recall@5/MRR ở relevance order, candidate recall và final-context coverage,
recovery/regression từng case, scope errors, token/latency/calls. Answer evaluation
chỉ chạy sau selection và khi được duyệt live budget. Context Precision@5 chỉ
công bố khi có relevance labels đầy đủ; candidate chưa review không gọi là gold.
Tập 16 câu cũ là smoke; mẫu 40 câu lịch sử là diagnostic. Chọn development rộng
hơn và human-reviewed trước tuning; giữ evaluation cuối độc lập, không sửa nhãn
để làm candidate thắng. Không hardcode case/node/Điều benchmark trong production.

## 5. Task theo dependency

Mỗi task tối đa khoảng 3–5 file code/test; nếu implementation lớn hơn thì chia
tiếp trước khi sửa. Test offline dùng fake provider; test thực sự tái hiện lỗi.

| Task | Dependency / phạm vi file dự kiến | Acceptance | Verification |
|---|---|---|---|
| T74.1 Khóa contract | Sau duyệt; ADR-0041, spec, config/index contract | Schema/output/provider/ontology/paths và source commit rõ ràng; status candidate khác published. | Contract review + schema fixtures. |
| T74.2 Preflight inputs | .1; Core/pipelines/legal_inputs.py + tests + CLI adapter | Đủ 3 document, manifest page/PDF hashes, complete status; không đổi input. | Fake missing/hash/page/support failure tests; inventory offline. |
| T74.3 MD → Tree | .2; Core/pipelines/legal_tree_builder.py + contract/test | Tree legal rederived, crosswalk BookRAG/canonical, đúng part/location/page; không lỗi title lặp. | Cross-page/decision-vs-regulation fixtures, cycle/orphan/order/provenance check. |
| T74.4 Provider FPT | .1; Core/provider legal adapter/config + tests | Request contract đúng endpoint, validate trước network; bounded repair/resume/journal không lộ secret. | Fake endpoint timeout/429/refusal/invalid/truncated tests; smoke live trong cap đã duyệt. |
| T74.5 Legal extraction | .3,.4; kg_extractor extension + legal prompt/schema/tests | Dùng extractor BookRAG; 4 type/6 relation, local/ancestor context, quote spans và closed dispositions. | Fixtures điều kiện/ngoại lệ/phủ định/reference; không bỏ đuôi context dài. |
| T74.6 Raw relation store | .5; legal graph model/store + tests | Directed multi-relations không mất trước refine; stable ID/source mapping/raw journal. | Hai chiều/đa cạnh/evidence union/roundtrip tests. |
| T74.7 ER adaptation | .6; kg_refiner + scoped adapter/tests | All-selected bug RED/GREEN; type/scope guards, evidence/endpoint/VDB/mapping nhất quán sau merge. | Synthetic score/threshold/empty/tie/chain-merge tests, đối chiếu paper và code. |
| T74.8 Candidate export | .7; Edu-Law graph/bookrag import + tests | Tree/graph/mapping/redirect/hash bundle tải được, không fake confidence/review; không auto-approve. | Export/import roundtrip, dangling/source/ownership/quote failures bị chặn. |
| T74.9 Pilot + review | .8; run config + report + evidence samples | Khoảng 12–20 Điều phân tầng từ 3 document, không dùng QA final để chọn mẫu; đo missing entities/relations và false merge. | Source review; audit rare relations toàn bộ trong pilot và REGULATES phân tầng theo nguồn. |
| T74.10 Full candidate | Checkpoint pilot; runner/config | Dự toán/cap duyệt; full 3-doc dispositions đóng, 0 failed request chưa xử lý; resume cache khóa hash/model/prompt. | Full integrity + scope/ownership + semantic review; không publish khi gap. |
| T74.11 Retrieval adapter | .8,.9; resolver + graph strategy + tests, chia lát | Entity vector IDs scope đúng; BFS/PPR projection truy vết về evidence; schema/API citations giữ nguyên. | Generic paraphrase/scope/ambiguity/coverage/provenance/limit tests offline. |
| T74.12 Ablation runner | .10,.11; eval_harness contract/runner/tests, chia lát | A và B0–B6 matched-condition, logs per-case và hash manifests; không đổi benchmark/gold. | Determinism, no-model/unit tests, paired development reports. |
| T74.13 Selection + live answer | .12; selected config + report | Chọn theo evidence completeness/accuracy/cost; báo regression; không thắng thì giữ v4.2. | Paired answer/judge cùng model/split khi live budget được duyệt; source review độc lập. |
| T74.14 Publish + integration | .13 và review đạt; runtime + docs/tests | Manifest pin bundle/strategy; explicit config chọn artifact, rollback v4.2; no silent switch. | Full offline tests/lint/type; API smoke/citation/UI contract; replay representative queries. |

Dependency chính: .1→.2→.3; .1→.4; (.3,.4)→.5→.6→.7→.8→.9.
Sau .9: .10 và .11 có thể phát triển độc lập nhưng chưa chạm shared runtime;
(.10,.11)→.12→.13→.14. Không cần nhiều agent để thực hiện kế hoạch này.

## 6. Checkpoint và quality gates

**C0 — người thực hiện duyệt kế hoạch hiện tại:** cho phép code/test/pilot theo
scope và cap trong §3.4; chưa đồng nghĩa duyệt full-run budget hoặc đổi default.

**C1 — sau .3/.4:** Tree/crosswalk và provider fake tests đúng; smoke chỉ gọi API
trong cap đã duyệt. Nếu cần model mới chưa có/hạ tầng khác, trình cấu hình và
chi phí cụ thể trước khi thêm dependency.

**C2 — sau .9:** trình artifact pilot + từng lỗi source review + usage + dự toán
full corpus. Người thực hiện xem xét trước full live run. GLM chỉ đưa vào khi có
failure evidence và thông tin endpoint/model rõ ràng, không gọi vì tên model lớn.

**C3 — trước publication:** mọi integrity gate đạt, REGULATES precision review
phân tầng tối thiểu 95% theo INDEX-021; rare relation/source scope được review.
Ghi sampling/denominator/uncertainty, không tuyên bố precision toàn graph từ mẫu
nhỏ. Mapping/quotes/ownership/hashes 100% valid; 0 unresolved critical error,
0 source out-of-scope. LLM second review không được gọi là human approval.

**C4 — trước đổi default:** development reports và answer evidence đủ để người
thực hiện chấp thuận candidate. Không giảm quality gate, sửa nhãn hoặc tune
final-test để thắng. Có regression thì trình rõ tradeoff hoặc giữ baseline.

## 7. Artifact và reproducibility

Sau duyệt mới tạo run directory, đề xuất
`D:/BookRAG-worktrees/legal-v1/output/bookrag-legal-v1/<run-id>/`:

- input/source manifest, upstream commit + patch hash, config/prompt/model hashes;
- BookRAG native tree và graph projection để đối chiếu;
- `legal-tree.json`, `legal-graph.json`, `entity-tree-mapping.json`,
  `node-crosswalk.json`, `entity-redirects.json`;
- raw mentions/relations, dispositions, merge ledger và review decisions;
- embedding/reranker revision, entity-index manifest, vectors/cache khi cần;
- per-call status/token usage/latency/retry và reports. Không ghi API key.

Edu-Law nhận bản candidate có version riêng theo config/ADR ở `data/processed/`
và `data/indexes/`; experimental reports ở `tmp/bookrag-legal-v1/`. Không ghi
artifact vào source directories, không commit cache/vector DB/generated output.
Tree mới đổi hash thì rebuild cả Article dense/BM25 index phù hợp; không ghép
graph mới vào index cũ nếu evidence unit/coverage/citation metadata đã thay đổi.

## 8. Lệnh verify dự kiến

Các path/lệnh BookRAG mới sẽ được thêm thật ở T74.1–.4; hiện chưa phải CLI đã có:

```powershell
# Bản làm việc BookRAG: offline tests cho importer/provider/extraction/ER
python -m pytest tests/legal -q

# Edu-Law: focused tests mới trong package, rồi checks hiện có
uv run --offline pytest packages/data_pipeline/tests -q --basetemp=tmp/t74-data
uv run --offline pytest packages/rag_engine/tests -q --basetemp=tmp/t74-rag
uv run --offline pytest -q --basetemp=tmp/t74-full -p no:cacheprovider
uv run --offline ruff check packages
uv run --offline mypy
```

Environment BookRAG riêng, không pip install dependencies của nó vào `.venv`
Edu-Law. CLI build/review/export/ablation có dry-run, run manifest và explicit
live flag; exact lệnh/cap được chốt trước run, không chạy example-index.sh tổng
quát với config mặc định.

## 9. Những gì cần người thực hiện xem xét

1. Có đồng ý adaptation từ BookRAG, giữ ontology 4/6 và legal citation canonical,
   thay vì chạy PDF/layout pipeline nguyên trạng không?
2. Có đồng ý DeepSeek FPT làm primary và pilot cap §3.4; GLM chưa là default?
3. Có đồng ý pilot → báo cáo/duyệt full-run → ablation → duyệt đổi default?

Thông tin provider/model/budget full chưa có không ngăn hoàn thiện code/test
offline; nhưng là điều kiện cần trước bước live tương ứng. Không cần gửi API
key trong chat. Tại thời điểm lập kế hoạch chưa có kết quả khẳng định graph mới
tốt hơn v4.2 hoặc strategy nào tối ưu.
