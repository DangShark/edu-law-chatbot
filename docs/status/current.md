# Trạng thái hiện tại

Cập nhật: 2026-08-25.

## Đã khóa

- Đề tài: hệ thống truy vấn quy chế đào tạo đại học dựa trên RAG thích ứng.
- Corpus: đúng ba logical document 3079/2010, 5115/2014 và 3626/2022.
- Kiến trúc đích: Clarification, Standard RAG, Hierarchical Legal Tree–Graph RAG,
  General LLM, grounded answer và citation/applicability verifier.
- Nhánh nghiên cứu QLoRA: Qwen 2B/4B/9B.
- Ontology MVP theo ADR-0003: cây chỉ lưu `CONTAINS`, có `DOCUMENT_PART`; graph
  kích hoạt bốn entity và năm relation, trong đó có `REFERS_TO`.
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
- Quality gate toàn repo: 188 test, Ruff và mypy đều đạt ngày 2026-08-25. Pytest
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

## Chưa triển khai

- Adaptive workflow, answer generator và citation verifier.
- Benchmark khoảng 150 câu, QLoRA, API và web demo.

Không tạo placeholder cho các phần này. Specification mô tả thiết kế đích;
`tasks/todo.md` quyết định thứ tự triển khai.

## Bước tiếp theo

T25–T30 và Checkpoint R2 đã hoàn tất. Bước tiếp theo theo ADR-0005 là T15–T18: biên
soạn, review và khóa benchmark khoảng 150 câu theo sampling/rubric đã định. Benchmark
chỉ được dùng cho final evaluation; không dùng output test để tune retrieval, graph
hoặc cấu hình đã khóa tại R2.
