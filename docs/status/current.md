# Trạng thái hiện tại

Cập nhật: 2026-08-31.

## Đã khóa

- Đề tài: hệ thống truy vấn quy chế đào tạo đại học dựa trên RAG thích ứng.
- Corpus: đúng ba logical document 3079/2010, 5115/2014 và 3626/2022.
- Kiến trúc đích: Clarification, Standard RAG, Hierarchical Legal Tree–Graph RAG,
  General LLM, grounded answer và citation/applicability verifier.
- Nhánh nghiên cứu QLoRA: Qwen 2B/4B/9B.
- Tree theo ADR-0003 chỉ lưu `CONTAINS` và có `DOCUMENT_PART`. Ontology Graph v2
  theo ADR-0013 vẫn giữ bốn entity, bổ sung relation thứ sáu `REGULATES`, tách
  structural/semantic/grounding layer, canonical redirect và `RETRIEVAL_ONLY`.
- Theo ADR-0004, Qwen text LLM được dùng sau deterministic validation để phát hiện
  ca Tree đáng ngờ; LLM không sửa node và không thay human-review gate.
- Theo ADR-0006, audit được phép đổi model khi resume nhưng phải giữ model thật của
  từng node/failure và danh sách model của toàn batch.
- Theo ADR-0005, chỉ evaluation schema và development set 20–30 câu đi trước
  retrieval; benchmark test khoảng 150 câu được biên soạn/khóa sau checkpoint R2.
- Theo ADR-0007, toàn bộ candidate entity và relation phải do LLM sinh; rule chỉ
  validate/normalize output và không được tự tạo candidate.
- Theo ADR-0008, Standard RAG v1 dùng chunk cấp Điều đã aggregate descendants,
  multilingual MiniLM + `Qdrant/bm25` và weighted RRF dense 1/lexical 10.
- Theo ADR-0009, T25–T26 dùng `DeepSeek-V4-Flash` qua endpoint FPT Marketplace đã
  khóa; request non-streaming/bounded và mọi output phải qua grounding validator.
- Theo ADR-0010, relation có hướng/endpoint cố định, T26 dùng một Điều/context với
  catalog tham chiếu trong cùng logical document và ngân sách 16.384 output token.
- Theo ADR-0011, LLM vòng hai chỉ tạo review proposal; final decision/override phải
  được reviewer proxy xác nhận và khóa hash. Chỉ candidate `APPROVED` có evidence và
  endpoint hợp lệ được publish vào clean graph.
- Theo ADR-0016, Graph v4 final phải đóng ownership cho mọi `PROVISION`; isolate
  hợp lệ được giữ `JUSTIFIED_RETRIEVAL_ONLY`, còn document-coverage policy chỉ
  kích hoạt cho câu hỏi nêu rõ ít nhất hai năm thuộc corpus.

## Đã triển khai

- Package `packages/data_pipeline` có inventory allowlist, phân loại trang,
  extraction/routing, VLM client/batch có validation và ghép Markdown.
- CLI `uv run edu-law data ...` gọi package thay vì script rời.
- Kết quả hiện có tại `data/interim_markdown/` được giữ nguyên và không track Git.
- Report hiện tại đánh dấu đủ ba document/158 trang là `complete`, không còn
  `PENDING_VLM`, `FAILED` hay trang cần review.
- T05 đã có clean-data schema Pydantic cho stable node identity, hierarchy,
  source/normalized text và provenance canonical; golden fixture bao phủ
  `PDF_TEXT`, `QWEN_VL`, `SUPPORT_TEXT` cùng mapping scan/text 3626.
- T05A đã có contract/context, Qwen JSON-mode adapter và evidence validator cho
  suspicious finding. Unit test dùng HTTP mock; live audit ghi provenance thật cho
  `qwen3.7-max`, `qwen3.7-plus`, `qwen3.6-plus`, `qwen3.6-max-preview` và
  `qwen3.5-plus`.
- T06–T09 đã được đối chiếu trên artifact thật: inventory có đúng ba canonical và
  một support representation; 158/158 trang có route/reason, gồm 55 `PDF_TEXT`,
  52 `SUPPORT_TEXT` và 51 `QWEN_VL`; ba document đều `complete`.
- T10–T11 đã có normalization idempotent, parser cấu trúc pháp lý, stable ID và
  deterministic Tree validator. Candidate có 1.513 node thuộc đúng ba document;
  report validation đạt và stable rerun cho cùng SHA-256. Parser loại footer hành
  chính và hỗ trợ annotation `TREE_SCOPE` đã review cho đoạn không đánh số. 19
  annotation được khóa bằng SHA-256 allowlist trong front matter; parser từ chối
  annotation không được duyệt để output PDF/VLM không thể điều khiển cấu trúc Tree.
- T12 đã có workflow/CLI cho manifest audit, batch Qwen có thể chạy tiếp, human
  review gắn hash và publisher xác định. Manifest offline trên dữ liệu thật bao phủ
  1.513/1.513 node và chọn 80 node bắt buộc review. Prompt v6 dùng non-thinking,
  `subjectNodeId`, một repair retry và target order SHA-256 để lấy mẫu trải đều.
- Lượt review đã sửa ba nhóm lỗi có bằng chứng canonical: footer/chữ ký lọt
  vào node pháp lý; điểm `d)` thứ hai của 5115/2014 thực tế là `đ)`; và đoạn
  nối trang Điều 35 bị VLM lặp/suy diễn. 19 annotation phạm vi được thêm để
  citation không gắn quy định chung vào điểm cuối.
- Audit cuối bao phủ 1.513/1.513 target: tái dùng 1.371 report Qwen chỉ cho
  context không đổi; 136 context bị vô hiệu hóa sau hiệu đính và 6 output model
  không hợp lệ được chuyển thành failure bắt buộc review. Không tạo kết quả
  LLM giả khi API trả HTTP 403 do hết quota.
- `human-review.json` ghi minh bạch reviewer được người dùng ủy quyền, đã xử lý
  311 node review và 132 finding review. Clean Tree đã publish tại
  `data/processed/clean-tree.json`; quality report `PASSED` tại
  `data/reports/clean-tree-quality.json` với đúng ba document/1.513 node.
- Quality gate toàn repo: 320 test, Ruff và mypy toàn bộ ba package đều đạt ngày
  2026-08-30. Pytest
  phải dùng basetemp dưới `repo/tmp` để các test allowlist artifact T25–T26 chạy
  đúng ranh giới an toàn.
- T19 đã có package `rag_engine` và contract bất biến `RetrievalRequest`,
  `Evidence`, retrieval trace, `Retriever`; fake Standard/Hierarchical dùng chung
  interface và không làm lộ backend index.
- T13–T14 đã có package `eval_harness`, schema/leakage validator và development
  set 22 câu tại `data/benchmarks/development-v1.jsonl`; manifest khóa hash dữ
  liệu và Clean Tree, không phải benchmark test 150 câu.
- T20 pilot đã so sánh 10 biến thể trên 16 grounded development case. Cấu hình
  được chọn đạt Recall@5 0,7708; token-overlap reranker không cải thiện nên không
  được đưa vào baseline.
- T21–T23 đã có Qdrant local index builder/CLI idempotent, Standard Retriever
  dense+lexical weighted RRF và Source Resolver khóa canonical path. Index thật có
  164 Điều thuộc đúng ba document; direct report đạt Recall@5 0,7708, MRR 0,4885,
  median latency 93,98 ms và lấy được evidence đúng cho 13/16 grounded case.
- T24 đã có graph schema/JSON serializer nạp được NetworkX `MultiDiGraph`. Contract
  giới hạn đúng bốn entity/năm relation, yêu cầu evidence/model/prompt/review và
  chỉ cho phép extraction method `LLM`; fixture chỉ dùng kiểm thử, chưa phải graph
  trích xuất từ corpus.
- T25 đã có provider adapter FPT/DeepSeek, typed settings/errors, prompt JSON-only,
  entity grounding validator và full runner có checkpoint/retry. Live extraction v3
  ngày 2026-08-24 hoàn tất 167/167 context, 0 failure. Artifact hợp nhất có 1.033
  occurrence và 860 candidate duy nhất; 1.034/1.034 evidence đều tồn tại và nguyên
  văn trong clean Tree, đủ cả 167 source context, hash report khớp và mọi candidate
  vẫn là `LLM`/`UNREVIEWED`.
- Review mẫu có chủ đích bao phủ toàn bộ 3 `DOCUMENT` và 8 `COHORT_PERIOD`: ba
  document hợp lệ; bốn cohort theo QH2010/QH2014/khóa tuyển sinh 2022/2024 hợp lệ;
  bốn false positive là khái niệm “khóa học/khóa tuyển sinh” chung và sinh viên năm
  thứ hai/thứ ba. Kết quả này xác nhận review gate là bắt buộc; artifact extraction
  không bị sửa hoặc tự động phê duyệt.
- T26 đã có prompt/policy năm relation, batch/smoke/full runner có checkpoint/retry,
  mã lỗi chẩn đoán an toàn và bước hợp nhất offline. Live extraction v5 hoàn tất
  167/167 context, 0 failure; 923 occurrence hợp nhất thành 911 candidate duy nhất,
  gồm 622 `MAPPED_TO`, 215 `DEFINED_IN`, 62 `REFERS_TO`, 10 `APPLIES_TO` và 2
  `SUPERSEDES`. Toàn bộ candidate giữ `LLM`/`UNREVIEWED`.
- Review T26 phân tầng 39 relation (ba mẫu/mỗi document cho `MAPPED_TO`,
  `DEFINED_IN`, `REFERS_TO` và toàn bộ `APPLIES_TO`/`SUPERSEDES`) chấp nhận 35,
  loại 4 false positive. Kết quả lưu tại
  `data/graph_extraction/relation-review-sample-v5.json`; review gate đầy đủ vẫn bắt
  buộc trước graph retrieval.
- T27 đã có review runner batch/checkpoint/retry, exact-coverage gate, override set
  hash-bound, entity–tree mapper và clean graph builder xác định. Proposal v3 hoàn
  tất 104/104 batch, 0 failure và phủ đủ 1.771 candidate. Review cuối có 66 hiệu
  chỉnh minh bạch của `codex-human-review-proxy`, chấp nhận 854/860 entity và
  869/911 relation; 6 entity cùng 42 relation bị giữ trong unresolved report.
- `data/processed/clean-graph.json` có 854 node/869 edge, đúng ba `DOCUMENT`, mọi
  item đều `APPROVED`, không có dangling endpoint và nạp được bằng NetworkX.
  `entity-tree-mapping.json`, unresolved report và build manifest đã được xuất;
  rebuild giữ nguyên byte/hash. Candidate artifact và clean Tree vẫn giữ trạng thái
  nguồn riêng, nên `reviewStatus: UNREVIEWED` trong `clean-tree.json` không phải lỗi
  của graph review.
- T28 đã có `GraphTraverser`, typed config/result/trace và repository-safe loader.
  Traversal BFS xác định chỉ dùng entity/relation `APPROVED` trong allowlist, không
  lặp cycle, mặc định 1 hop và hard-cap 2 hop/20 node tính cả seed. Trace giữ cạnh,
  hướng, hop và supporting tree node; fan-out bị cắt báo `NODE_LIMIT`. Fixture đối
  kháng và smoke trên clean graph thật đều đạt, không gọi LLM API.
- T29 đã có `TreeExpander` và `HierarchicalRetriever`. Bốn tree operator có giới
  hạn; reference chỉ resolve qua `REFERS_TO` đã duyệt. Typed entity resolution giữ
  alias/rule provenance, graph/tree được ánh xạ về article aggregate, hợp nhất với
  Standard bằng weighted RRF + token-overlap rồi sắp context theo cấu trúc. Mọi
  graph/tree trace giữ bound/truncation; child/parent chiếu về article nguồn không
  được tự cộng điểm.
- T30 và Checkpoint R2 đã đạt. Paired pilot trên 16 grounded development case đạt
  Recall@5 Standard/Hierarchical `0,7708/1,0000`, relevance MRR
  `0,4885/0,7417`, cứu 5 ca và không regression. Runner từ chối split benchmark,
  hai lần chạy giữ result signature `290522e6cd3d1af4f81b6698a94ff2332aef4b303d00fce5a11319e1c9983072`.
  Review mẫu proxy được lưu tại `docs/status/r2-pilot-review.md`; cấu hình/hash khóa
  tại `configs/retrieval/r2-lock-v1.json` theo ADR-0012.
- Chẩn đoán hậu R2 có lệnh offline `uv run edu-law-rag visualize-graph`. Clean graph
  đầy đủ có 112 weak component nhưng đúng một giant component 743/854 node
  (`87,0%`) và 111 node cô lập; 106/111 node cô lập là `LEGAL_CONCEPT`. Khi bỏ
  cạnh cấu trúc `MAPPED_TO`, giant component giảm còn 28 node (`3,3%`), cho thấy
  graph hội tụ mạnh về cấu trúc tài liệu nhưng quan hệ ngữ nghĩa liên khái niệm còn
  thưa. Artifact xem tương tác và báo cáo nằm trong `data/reports/` và không thay
  đổi graph/config đã khóa tại R2.
- Checkpoint GQ0 đã được người thực hiện duyệt ngày 27/08/2026. T30A có lệnh offline
  `uv run edu-law-rag audit-graph-quality` và report hash-bound
  `data/reports/processed-artifact-quality-v1.json`. Baseline đạt `PASS`: Tree 1.513
  node/0 isolate; Graph 854 entity/869 relation, 111 full isolate, 565 semantic
  isolate, 454 structural-only; mapping và manifest đều nhất quán; 248 alias phrase
  collision ảnh hưởng 468 entity. Hai lần chạy giữ nguyên SHA-256
  `dd5eaddadfb46cca83f37882cb933a574792cba18c965dee48349364bc0d5f97`.
- T30B đã ghi ADR-0013 và Specification v0.10.0, thêm contract `REGULATES`
  (`PROVISION → LEGAL_CONCEPT`), relation layer, virtual `SUPPORTED_BY` và trạng thái
  tham gia `SEMANTIC_CONNECTED`/`RETRIEVAL_ONLY`. Pipeline extraction v1 vẫn dùng
  allowlist năm relation riêng để artifact lịch sử tiếp tục nạp/tái lập được.
- T30C đã tạo manifest xác định 253 identity case từ Clean Graph v1: đúng 248
  phrase collision, 2 exact-canonical duplicate và 5 near-duplicate. LLM proposal
  `entity-resolution-v6` hoàn tất 64/64 batch, 0 failure sau checkpoint/retry và phủ
  chính xác 253/253 case. Proposal có 18 merge group, 484 alias suppression và một
  nguồn redirect bị đề xuất tới hai canonical ID; artifact này được giữ nguyên làm
  proposal và đã qua reconciliation/final review ở T30D.
- T30D đã khóa final review 253/253 case bằng override có hash/evidence. Hai nhóm
  redirect xung đột được quy về canonical nhất quán; ba merge quá rộng được đổi
  thành keep-separate/suppress-alias; ba document mention bị gán nhầm `PROVISION`
  bị reject. Artifact `canonical-entities-v2.json` có 839 entity, 12 redirect gộp
  evidence và 5 phrase mơ hồ khác loại được khai báo tường minh. Resolver không cắt
  một nhóm mơ hồ chỉ theo `limit`/entity ID. Rebuild giữ nguyên SHA-256 của final
  review/canonical/redirect lần lượt là `16239695…`, `6e6f81cf…`, `f1592eff…`.
- T30E đã hoàn tất live full run v6: smoke đạt 5/5, full report đạt 167/167 context
  và 0 failure sau checkpoint/retry. Retry runner cô lập lỗi request theo context
  nhưng vẫn dừng khi rate-limit. Hợp nhất xác định 1.192 occurrence thành 1.183
  candidate, gồm 621 `MAPPED_TO`, 91 `DEFINED_IN`, 53 `REFERS_TO`, 5 `APPLIES_TO`,
  2 `SUPERSEDES` và 411 `REGULATES`; 0 self-loop, 0 dangling endpoint và 0 evidence
  sai/thiếu.
- T30F và Checkpoint GQ2 đã hoàn tất. Second-pass review đạt 79/79 batch, 0 failure
  sau retry; reviewer proxy khóa 35 override và loại 12 relation. Precision review
  `REGULATES` phân tầng đạt 60/60 = 100% (gate 95%). Clean Graph v2 có 839 entity,
  1.171 relation, trong đó 400 `REGULATES`; 514 entity `SEMANTIC_CONNECTED`, 325
  `RETRIEVAL_ONLY`, 12 `MERGED`, 3 `REJECTED`. Graph/mapping có 0 dangling,
  0 self-loop, coverage 100%; audit PASS và rebuild deterministic. Clean Tree vẫn
  1.513 node, ba component, 0 isolate và giữ SHA-256 `81f58a9d…`.
- Coverage repair theo ADR-0014 đã hoàn tất: full run đạt 30/30 context, 0 failure,
  gồm 10 `PROPOSED_RELATION`, 18 `NO_VALID_RELATION`, 2 `ENTITY_REVIEW`. LLM
  second-pass duyệt 8/11 relation và bác 3; publisher additive tạo Clean Graph v3
  với 839 entity/1.179 relation và ownership đúng 624/624 `PROVISION`. Audit
  Tree/Graph/mapping/manifest v3 đạt `PASS`; full isolate giảm 22→17, component hai
  node không còn, giant component đạt 822/839 (98,0%).
- T30H đã hoàn tất trên Graph v3. HTML self-contained có ba lớp `FULL`, `SEMANTIC`,
  `GROUNDING`, hiển thị participation/redirect/Tree provenance. Semantic view có
  555 cạnh, 320 isolate; Grounding có 2.352 node và 2.534 cạnh ảo nhưng các cạnh
  `PARENT_OF`/`SUPPORTED_BY` không đi vào clean graph, traversal hoặc semantic
  metric. Chrome headless mở trang, tìm đủ ba ví dụ task và không có console lỗi.
- T30J đã hoàn tất contract/batch Entity Extraction v4 theo ADR-0015. Hai pass
  `PROVISION`/`CONCEPT` tạo 406 context và bắt buộc disposition cho đủ 1.475 target
  ở mỗi pass; không còn trần tám entity/Điều. Smoke cân bằng ba văn bản đạt 6/6
  sau retry. Batch 24 target bị loại vì cùng context lặp HTTP 524; batch 16 bị
  loại vì full pilot có 8/43 context lỗi. Cấu hình khóa 12 target/context, 32.768
  output token, concurrency 4. Full run T30K đạt 406/406 và 0 failure sau retry
  cùng split repair chọn lọc 6→3→1 target; không có candidate nào do rule sinh.
  Hợp nhất 1.058 occurrence thành 945 candidate và đủ 2.950 disposition. ID
  `PROVISION` đã được scope bằng evidence node sau khi phát hiện 10 collision do
  cùng tên khác node/văn bản. Semantic review đạt 48/48 batch, 0 failure, phủ
  945/945 (942 approve, 3 reject) và đã được final bằng reviewer proxy. Review
  disposition tiếp theo khóa đủ 20/20 ca còn mở: 11 `COVERED_BY_ENTITY`, 9
  `NO_ENTITY_REQUIRED`, 0 `REEXTRACTION_REQUIRED`. Catalog identity cuối giữ
  823/839 entity v2, retire 16 và hợp nhất thành source 1.694 entity. DeepSeek
  identity review đạt 241/241 case; 235 case được tái sử dụng chỉ khi payload case
  trùng tuyệt đối và 6 case gọi live. Final review dùng 8 override có evidence để
  phá redirect cycle và publish `canonical-entities-v4.json` gồm 1.667 entity cùng
  `entity-redirects-v4.json` gồm 27 redirect. Rebuild lặp lại cho cùng byte/hash và
  `unresolvedDispositionCount = 0`; T30K hoàn tất.
- T30L đã hoàn tất. Relation v4 đạt 405/405 context, 0 failure và hợp nhất 2.406
  candidate; second-pass review duyệt 2.388, bác 18. Precision sample phân tầng
  đạt 60/60 = 100%; build Graph/Mapping v4 lặp lại giữ cùng byte/hash.
- T30M đã hoàn tất selective isolate audit. Trong 399 case, final review phân loại
  178 `MISSED_RELATION` và 221 `JUSTIFIED_RETRIEVAL_ONLY`; không còn isolate chưa
  phân loại hoặc endpoint thiếu. Repair publish thêm 178 semantic relation.
- Quality gate sau repair phát hiện 10 `PROVISION` mới thiếu ownership. Mười context
  được gửi DeepSeek-V4-Flash, review vòng hai duyệt 10/10 `MAPPED_TO`; publisher
  final kiểm lại đúng 1.250/1.250 provision thuộc một document cùng nguồn.
- Graph v4 final tại `data/processed/clean-graph-v4-final.json` có 1.667 entity và
  2.576 relation; mapping final đồng bộ. Quality report `PASS`: Clean Tree 1.513
  node/0 isolate, Graph còn 7 full isolate và 213 semantic isolate, trong đó 206
  structural-only. Bảy full isolate đều là `LEGAL_CONCEPT` đã được final
  `JUSTIFIED_RETRIEVAL_ONLY`, không bị ép nối bằng cạnh yếu.
- Topology v4 có 8 component, giant component 99,58% và kết luận `CONVERGENT`.
  HTML self-contained nằm tại `data/reports/clean-graph-v4-visualization.html`.
- T30G/T30I đã hoàn tất trên Graph v4 final. Hai pilot độc lập giữ result signature
  `66d102df…`; Hierarchical Recall@5 đạt `1,0000`, MRR `0,6406`, cứu 5 case Standard
  bỏ lỡ và không regression top-5. So với R2-v1, Recall@5 không đổi; MRR giảm
  `0,1010` đã được giải thích do catalog giàu hơn đưa thêm evidence hợp lệ lên
  trước required node, không phải mất evidence khỏi top-5.
- `configs/retrieval/r2-lock-v2.json` đã khóa kỹ thuật Tree, development set,
  index, Graph/Mapping final, redirect, audit, report, config và implementation.
  Trạng thái là `READY_FOR_USER_APPROVAL`; chưa được coi là người thực hiện đã duyệt.
- T30N đã hoàn tất theo ADR-0017. Batch hash-bound gửi đúng 2 ca relation repair tới
  DeepSeek-V4-Flash; extraction đạt 2/2, second-pass review duyệt `REGULATES` cho
  “Tín chỉ không đạt” và bác `DEFINED_IN` cho “hình thức đào tạo”. Quyết định bị bác
  không được ép publish.
- Cleanup plan phủ đúng 7/7 full isolate của Graph v4 final: giữ 3 retrieval-only,
  gộp “hình thức chính quy” vào “Đào tạo chính quy”, retire 2 cụm mô tả và thêm 1
  relation đã duyệt. Graph v4.1 tại `data/processed/clean-graph-v4-1.json` có 1.664
  entity/2.577 relation; mapping và redirect v4.1 đồng bộ.
- Quality v4.1 `PASS`: Tree 1.513 node/0 isolate, ownership 1.250/1.250 `PROVISION`,
  3 full isolate và 209 semantic isolate (206 structural-only). Topology `CONVERGENT`,
  giant component 99,82%; HTML tại `data/reports/clean-graph-v4-1-visualization.html`.
- Hai paired pilot v4.1 trước refactor giữ cùng signature `528e1d59…`, Recall@5 `1,0000`, MRR
  `0,6406`, không regression so với v4. R2 lock đã trỏ tới đầy đủ artifact v4.1 và
  đang chờ người thực hiện phê duyệt.
- T56 đã hoàn tất theo ADR-0018. `rag_engine` được tổ chức theo `providers`,
  `retrieval`, `graph` và `cli`; Graph tách tiếp entity/relation/review/publication/
  quality, còn test phản chiếu cùng capability. Entity v1, relation context v1 và
  graph publisher v1–v3 đã bị loại khỏi code; Graph v4/v4.1 là implementation
  canonical. CLI giữ entry point cũ nhưng `main.py` chỉ còn wiring, command
  registration/dispatch nằm trong module capability. Toàn repo đạt 297 test, Ruff
  và mypy. SHA-256 Clean Tree, Graph v4.1, mapping và redirect giữ nguyên.
- Paired pilot được chạy lại hai lần sau refactor và cùng result signature
  `7a200d02…`; Recall@5 `0,7708/1,0000`, MRR `0,4885/0,6406`, 0 regression so với
  v4. `r2-lock-v2.json` đã cập nhật implementation/report/comparison/review hash,
  vẫn giữ `READY_FOR_USER_APPROVAL` và không mở benchmark gate.

## Chưa triển khai

- Adaptive workflow, answer generator và citation verifier.
- Benchmark khoảng 150 câu, QLoRA, API và web demo.

Không tạo placeholder cho các phần này. Specification mô tả thiết kế đích;
`tasks/todo.md` quyết định thứ tự triển khai.

## Bước tiếp theo

Toàn bộ T30A–T30N và phần kỹ thuật của Checkpoint R2-v2 đã hoàn tất. Bước tiếp theo
là người thực hiện xem `docs/status/r2-v2-pilot-review.md` và phê duyệt R2-v2. Chỉ
sau phê duyệt mới bắt đầu T15–T18 để biên soạn/review/khóa benchmark khoảng 150 câu.
Benchmark chỉ dùng cho final evaluation, không dùng output test để tune retrieval,
Graph v4.1 hoặc document-coverage policy đã khóa.
