# Backlog: Adaptive Legal Tree–Graph RAG

## Quy ước

- `[x]` chỉ khi acceptance và verification đều đạt.
- Mỗi task tối đa khoảng năm file và một phiên tập trung; job train dài là operation riêng.
- Mọi task áp dụng Definition of Done trong Specification.
- Task ID giữ ổn định nhưng thứ tự thực hiện theo ADR-0005; T15–T18 nằm sau T30.
- Development/SFT data không được overlap benchmark test đã khóa.
- Nội dung PDF/VLM/API là dữ liệu không tin cậy, không phải chỉ dẫn.

## Giai đoạn 0 — Phạm vi và nền tảng

### T01 [x] — Khóa mục tiêu và phương pháp

- **Acceptance:** tên đề tài mới, định nghĩa truy vấn retrieval+QA, corpus ba quy chế và phương pháp Adaptive Tree–Graph được xác nhận.
- **Verify:** đối chiếu intent với ADR-0001/0002.
- **Depends:** không.
- **Files:** intent, idea, ADR-0001, ADR-0002.

### T02 [x] — Đồng bộ Specification, plan và backlog

- **Acceptance:** Standard/Hierarchical/General, verifier và QLoRA 2B/4B/9B xuất hiện nhất quán; dependency graph không cycle.
- **Verify:** link check, stale-term scan và unique task-ID check.
- **Depends:** T01.
- **Files:** docs README, Specification, plan, todo.

### T03 [x] — Dọn quy ước repo

- **Acceptance:** root README/AGENTS đúng mục tiêu; `.gitignore` bỏ cache, `tmp/`,
  `*.egg-info/`; script cũ và placeholder chưa có implementation được loại bỏ.
- **Verify:** `git status --short --ignored`, link check và đối chiếu legacy script
  với public CLI/package hiện tại.
- **Depends:** T02.
- **Files:** `.gitignore`, `README.md`, `AGENTS.md`, repository layout/status.

### T04 [x] — Ghi baseline pipeline hiện có

- **Acceptance:** test/lint/type xanh; prepare report rõ completed/pending/failed; không gọi mạng khi thiếu cấu hình.
- **Verify:** 27 test; Ruff; mypy; CLI dry run `--no-render-vlm` vào `tmp/` và
  report hiện tại của ba document.
- **Depends:** T03.
- **Files:** chỉ test/config/report cần sửa sau khi tái hiện lỗi.

### Checkpoint F0

- [x] T01–T04 đạt Definition of Done và có checkpoint Git không chứa secret.
- [x] Người thực hiện đã cập nhật/duyệt Specification và plan trước khi triển khai mới.

## Giai đoạn 1 — Clean corpus và hierarchy tree

### T05 [x] — Clean-data schema và golden fixture

- **Acceptance:** schema có stable ID, `DOCUMENT_PART`, hierarchy, source/normalized
  text, canonical page/hash; fixture text/scan/support mapping hợp lệ.
- **Verify:** schema/golden tests pass và invalid provenance bị từ chối.
- **Depends:** T04.
- **Files:** schema module, fixture, expected output, tests.

### T05A [x] — Contract Qwen audit phát hiện ca đáng ngờ

- **Acceptance:** settings kiểm tra key/base/model trước network; Qwen chỉ trả finding
  `UNREVIEWED` có category/severity/confidence và evidence quote tồn tại trong context;
  output sai schema/evidence bị từ chối; không sửa clean node.
- **Verify:** test cấu hình, JSON mode, response lỗi/truncated và evidence hallucination
  bằng HTTP mock; unit test không gọi mạng.
- **Depends:** T05.
- **Files:** audit contract/provider, `.env.example`, tests và README.

### T06 [x] — Inventory và allowlist ba document

- **Acceptance:** đúng ba canonical + một support representation; role/hash/page/raw provenance đầy đủ; file lạ bị từ chối.
- **Verify:** corpus/inventory tests và manifest review.
- **Depends:** T05.
- **Files:** `corpus.py`, `inventory.py`, config và tests.

### T07 [x] — Page classification và extraction routing

- **Acceptance:** mọi trang là TEXT/SCAN/MIXED/FAILED, có reason/method; không route bằng filename heuristic.
- **Verify:** fixture classification tests và route manifest review.
- **Depends:** T06.
- **Files:** routing module, pipeline wiring, tests và fixture.

### T08 [x] — Text extraction và mapping 3626

- **Acceptance:** text extraction xác định; support page ánh xạ canonical page; anchor đầu/giữa/cuối đạt.
- **Verify:** mapping tests, idempotence test và manual page spot-check.
- **Depends:** T07.
- **Files:** extraction module, mapping config, tests và report.

### T09 [x] — VLM extraction cho trang scan

- **Acceptance:** cấu hình được validation trước network; output resumable; uncertain/truncated result vào review/failed.
- **Verify:** fake-client tests, one-page opt-in smoke sau khi được phép.
- **Depends:** T07.
- **Files:** VLM client/batch, prompt/config và tests.

### T10 [x] — Normalization bảo toàn nghĩa

- **Acceptance:** Unicode/whitespace/header-footer được chuẩn hóa idempotent; số/điều/khoản/điểm không đổi.
- **Verify:** golden normalization tests và diff sample trên cả ba document.
- **Depends:** T08, T09.
- **Files:** normalization module, config, tests và fixture.

### T11 [x] — Segmentation, stable ID và hierarchy tree

- **Acceptance:** Document→DocumentPart→Chapter→Section→Article→Clause→Point giữ
  parent/order/page bằng cạnh `CONTAINS`; mục lục không sinh node trùng;
  cycle/orphan/duplicate bị từ chối.
- **Verify:** golden tree tests và stable-ID rerun.
- **Depends:** T10.
- **Files:** segmentation/tree modules, tests và expected tree fixture.

### T12 [x] — Qwen audit, human review, publish clean dataset và quality gate

- **Acceptance:** đúng ba document, không duplicate 3626, không pending/failed; chạy
  deterministic validator trước Qwen audit; mọi finding/ca bắt buộc review đã được
  người thực hiện xử lý; report có per-node model, danh sách model của batch, prompt,
  review count và hash. Model rotation chỉ tiếp tục target chưa xử lý khi
  candidate/manifest/prompt không đổi. Không finding không tự động đổi node thành
  `REVIEWED`.
- **Verify:** publish hai lần tương đương; full data validation, fake-provider audit
  integration và manual stratified sample.
- **Depends:** T11.
- **Files:** publisher, validator, CLI và tests/report schema.
- **Kết quả 2026-08-22:** [x] parser/footer và 19 ranh giới `TREE_SCOPE`
  được kiểm chứng; [x] candidate 1.513 node validation đạt; [x] audit cuối
  bao phủ 1.513/1.513 target, tái dùng 1.371 report Qwen cho context không
  đổi, chuyển 136 context invalidated và 6 invalid model output vào review;
  [x] review ủy quyền minh bạch 311 node/132 finding; [x] publish
  `data/processed/clean-tree.json`; [x] quality report `PASSED`, test/lint/type-check đạt.

### Checkpoint F1

- [x] Clean dataset/tree được duyệt; node mẫu mở đúng canonical page.
- [x] Dataset/audit/review hash được khóa trong quality report trước index.

## Giai đoạn 2A — Retrieval contract

### T19 [x] — Retrieval contracts

- **Acceptance:** immutable `RetrievalRequest`, `Evidence`, trace và `Retriever`
  protocol không phụ thuộc backend.
- **Verify:** fake Standard/Hierarchical retriever cùng qua contract tests; mypy strict.
- **Depends:** T12.
- **Files:** contracts module, package config/init và tests.
- **Kết quả 2026-08-23:** [x] `RetrievalRequest`, `Evidence`, trace và
  `Retriever` bất biến, không phụ thuộc backend; [x] fake Standard/Hierarchical
  cùng qua contract tests; [x] mypy strict đạt.

## Giai đoạn 2B — Evaluation contract và development set nhỏ

### T13 [x] — Benchmark schema và leakage validator

- **Acceptance:** case có behavior/route/reference/evidence/citation/review; overlap development/SFT bị báo.
- **Verify:** schema tests và duplicate/near-duplicate fixtures.
- **Depends:** T12.
- **Files:** benchmark schema, validator, tests và manifest schema.
- **Kết quả 2026-08-23:** [x] schema typed cho behavior/route/evidence/citation/
  review; [x] exact và token-Jaccard near-duplicate leakage bị từ chối.

### T14 [x] — Development set và route rubric

- **Acceptance:** khoảng 20–30 câu có Standard/Hierarchical/General/Clarification/
  Abstention cases; không thuộc benchmark test và được phép dùng để tune.
- **Verify:** review toàn bộ set và route-rubric consistency check.
- **Depends:** T13.
- **Files:** development JSONL, manifest, rubric và validator config.
- **Kết quả 2026-08-23:** [x] 22 câu gồm 12 Standard, 4 Hierarchical, 2
  General, 2 Clarification, 2 Abstention; [x] mọi evidence node tồn tại trong
  Clean Tree; [x] manifest khóa SHA-256 dữ liệu và Clean Tree.

### Checkpoint D1

- [x] Evaluation schema/leakage validator đạt và development set nhỏ được review.
- [x] Development set tách khỏi benchmark test và SFT.

## Giai đoạn 2C — Standard RAG

### T20 [x] — Pilot chunking, embedding, sparse và reranker

- **Acceptance:** so sánh trên development set; chọn stack bằng quality/latency/complexity; không dùng benchmark.
- **Verify:** reproducible pilot report có config/hash và ADR quyết định.
- **Depends:** T14, T19.
- **Files:** pilot runner, configs, report và ADR.
- **Kết quả:** khóa `ARTICLE_ONLY` aggregate descendants, multilingual MiniLM +
  `Qdrant/bm25`, weighted RRF 1:10; Recall@5 0,7708 trên 16 grounded development
  cases. Token-overlap reranker bị loại vì không cải thiện; xem ADR-0008.

### T21 [x] — Index builder idempotent

- **Acceptance:** dense/sparse payload có tree path/page; chỉ ba document; rebuild không duplicate.
- **Verify:** temporary-index integration test hai lần và manifest count/hash.
- **Depends:** T20.
- **Files:** indexing module, CLI, config và integration test.
- **Kết quả:** `edu-law-rag build-index` dựng 164 dense/sparse point của đúng ba
  document; rebuild integration test giữ nguyên count/hash, manifest ghi đầy đủ
  clean Tree/config/content/model/dimension.

### T22 [x] — Standard retriever dense+lexical/RRF

- **Acceptance:** không graph expansion; trace rank/method/score; empty result xử lý đúng contract.
- **Verify:** fusion unit tests và direct development retrieval report.
- **Depends:** T21.
- **Files:** standard retriever, fusion utility, config và tests.
- **Kết quả:** retriever query hai named vector rồi weighted RRF, không graph
  expansion; Evidence có method/rank/score trace. Direct report đạt Recall@5
  0,7708 và MRR 0,4885.

### T23 [x] — Source resolver và citation metadata

- **Acceptance:** node ID phân giải document number/path/excerpt/canonical page; path tùy ý bị từ chối.
- **Verify:** resolver tests cho cả ba document và 3626 canonical mapping.
- **Depends:** T22.
- **Files:** source resolver, citation model, tests và fixture.
- **Kết quả:** resolver phân giải 1.513 node về document number/title/excerpt/trang
  canonical và từ chối path ngoài corpus; 3626 luôn mở bản scan canonical.

### Checkpoint R1

- [x] Standard RAG config được khóa làm đối chứng.
- [ ] Direct development cases lấy đúng node top-k và mở đúng source.

Trạng thái: source gate đạt; retrieval lấy được evidence đúng cho 13/16 grounded
case. Ba ca miss được giữ để đánh giá mức cải thiện của Hierarchical RAG.

## Giai đoạn 3 — Entity graph và Hierarchical RAG

### T24 [x] — Graph schema và serialization

- **Acceptance:** bốn entity `DOCUMENT`/`PROVISION`/`LEGAL_CONCEPT`/`COHORT_PERIOD`,
  năm relation `MAPPED_TO`/`DEFINED_IN`/`REFERS_TO`/`APPLIES_TO`/`SUPERSEDES`,
  supporting node, confidence/review; JSON version nạp được NetworkX.
- **Verify:** schema/round-trip/cycle-independent tests.
- **Depends:** T23.
- **Files:** graph contracts, serializer, tests và fixture.
- **Kết quả:** schema giới hạn đúng bốn entity/năm relation; evidence,
  confidence/review/model/prompt bắt buộc; candidate chỉ có extraction method
  `LLM`; JSON round-trip nạp được `NetworkX MultiDiGraph` kể cả graph có chu trình.

### T25 [x] — Entity extraction và alias normalization

- **Acceptance:** LLM sinh toàn bộ candidate thuộc bốn entity allowlist từ clean
  Tree; typed entity có canonical name/alias/evidence/model/prompt; mọi candidate
  bắt đầu `UNREVIEWED`; deterministic normalization không tự tạo entity mới.
- **Verify:** golden entity tests và manual sample review.
- **Depends:** T24.
- **Files:** entity extractor/normalizer, config, tests và fixture.
- **Kết quả 2026-08-24:** [x] adapter FPT/DeepSeek có typed settings/errors và fake
  HTTP tests; [x] prompt/schema/grounding validator; [x] dry-run sinh xác định 167
  context từ clean Tree; [x] live smoke prompt v3 đạt 5/5 context, 0 failure, 14
  candidate `UNREVIEWED`, đã kiểm tra loại entity và evidence; [x] full runner có
  checkpoint/retry hoàn tất 167/167 context, 0 failure; [x] hợp nhất xác định 1.033
  occurrence thành 860 candidate mà không tạo entity mới; [x] 1.034 evidence đều
  nguyên văn trong clean Tree và đủ 167 source context; [x] review mẫu toàn bộ ba
  `DOCUMENT` và tám `COHORT_PERIOD` phát hiện bốn false positive. Candidate vẫn
  `UNREVIEWED`; chỉ quyết định `APPROVED` ở review gate mới được dùng cho retrieval.

### T26 [x] — Relation extraction có evidence

- **Acceptance:** LLM sinh toàn bộ candidate thuộc năm relation allowlist; mỗi
  relation có model/prompt/confidence và supporting tree node nguyên văn; output
  sai schema/evidence bị từ chối và chỉ relation `APPROVED` được dùng retrieval.
- **Verify:** positive/negative relation tests và sample review.
- **Depends:** T25.
- **Files:** relation extractor, policy/config, tests và fixture.
- **Kết quả:** ADR-0010 khóa hướng/endpoint của năm relation và context theo từng
  Điều. Live smoke đạt 5/5; full runner checkpoint/retry đạt 167/167 context, 0
  failure. 923 occurrence được hợp nhất xác định thành 911 candidate `UNREVIEWED`
  (622 `MAPPED_TO`, 215 `DEFINED_IN`, 62 `REFERS_TO`, 10 `APPLIES_TO`, 2
  `SUPERSEDES`). Mọi endpoint/evidence đều qua allowlist và kiểm tra quote nguyên văn.
  Review phân tầng 39 candidate chấp nhận 35, loại 4 false positive; artifact vẫn
  chưa được tự động `APPROVED` và chưa được dùng cho retrieval.

### T27 [x] — Entity–tree mapping và graph build manifest

- **Acceptance:** retrieval entity/relation map về tree evidence; graph hash ổn định; unresolved report đầy đủ.
- **Verify:** mapping/round-trip tests và rebuild hash check.
- **Depends:** T26.
- **Files:** mapper, graph builder, tests và manifest/report.
- **Kết quả:** ADR-0011 khóa review gate hai lớp. Proposal v3 hoàn tất 104/104
  batch, 0 failure và phủ đủ 1.771 candidate; 66 override của
  `codex-human-review-proxy` được khóa bằng hash proposal. Final review chấp nhận
  854/860 entity và 869/911 relation. Builder chỉ publish `APPROVED`, kiểm hash,
  evidence và endpoint; clean graph có 854 node/869 edge, đúng ba document, không
  dangling endpoint và nạp được bằng NetworkX. Mapping có 854 entity/869 relation;
  unresolved report giữ 6 entity/42 relation bị loại. Bốn artifact rebuild ổn định;
  SHA-256 clean graph là `8727f4a03133cba7fd1e90bcd57eaf36804dc41208ee67ed6b92bcaf65f9fd95`.

### T28 [x] — Graph traversal allowlist/hop limit

- **Acceptance:** traversal bỏ unresolved/rejected, tối đa hop/node config, giữ explanation trace.
- **Verify:** adversarial graph tests cho cycle, fan-out và rejected edge.
- **Depends:** T27.
- **Files:** traversal module, config, tests và fixture.
- **Kết quả:** `GraphTraverser` dùng BFS xác định trên clean graph, chỉ đi qua
  entity/relation `APPROVED` thuộc allowlist. Config v1 duyệt hai chiều, mặc định
  1 hop/20 node; schema hard-cap 2 hop/20 node và tính cả seed. Mỗi hit giữ path
  relation ID/type, hướng, hop và supporting node; fan-out bị cắt có `NODE_LIMIT`.
  Fixture đối kháng xác nhận cycle không lặp, rejected edge/entity và relation ngoài
  allowlist không lọt qua, fan-out được cắt xác định. Smoke trên ba document có bậc
  lớn nhất đều dừng đúng 20 entity/1 hop và không gọi LLM API.

### T29 [x] — Tree expansion và Hierarchical retriever

- **Acceptance:** parent/children/siblings suy từ cây và referenced nodes suy từ
  `REFERS_TO`, tất cả có limit; hợp nhất hybrid candidates; final Evidence contract.
- **Verify:** operator tests và integration retrieval trên structural fixtures.
- **Depends:** T22, T28.
- **Files:** expansion module, hierarchical retriever, config và tests.
- **Kết quả:** `TreeExpander` suy bốn operator có hard limit; referenced node chỉ
  qua `REFERS_TO` đã duyệt. `HierarchicalRetriever` phân giải entity có kiểu, giữ
  seed priority, ánh xạ traversal về article aggregate, hợp nhất Standard/Graph/
  Tree bằng weighted RRF + token-overlap và sắp context cuối theo cấu trúc. Trace
  giữ entity/relation/mapping/operator cùng trạng thái giới hạn; child/parent chiếu
  về chính article nguồn bị loại để không tự cộng điểm.

### T30 [x] — Hierarchical pilot fail-fast

- **Acceptance:** Standard–Hierarchical report trên development set có retrieval/citation trace và error categories.
- **Verify:** rerun cùng config/hash cho kết quả tương đương; human review sample.
- **Depends:** T29.
- **Files:** pilot runner/config, paired report và review note.
- **Kết quả:** paired report trên 16 grounded development case đạt Standard/
  Hierarchical Recall@5 `0,7708/1,0000`, relevance MRR `0,4885/0,7417`; cứu 5 ca,
  0 regression. Runner fail-closed với split khác `DEVELOPMENT`, tách relevance MRR
  khỏi structural-context MRR, khóa config/index/implementation hash và giữ chữ ký
  retrieval ổn định qua hai lần chạy. Review mẫu proxy đã chấp nhận tại
  `docs/status/r2-pilot-review.md`.

### Checkpoint R2

- [x] Mọi hierarchical evidence có supporting tree node và bounded trace.
- [x] Người thực hiện duyệt pilot trước khi khóa graph/route config.

## Giai đoạn 3B — Biên soạn và khóa benchmark v1

### T15 [ ] — Benchmark batch direct

- **Acceptance:** 45 direct cases mục tiêu được đối chiếu canonical source và gán
  required/acceptable nodes; không thay retrieval/graph config đã khóa ở R2.
- **Verify:** batch validator và manual source review 100%.
- **Depends:** T13, T30.
- **Files:** một JSONL batch, review note và validation report.

### T16 [ ] — Benchmark batch structural/temporal

- **Acceptance:** 40 structural + 15 applicability/temporal cases mục tiêu có
  route/evidence rubric; không thay retrieval/graph config đã khóa ở R2.
- **Verify:** batch validator và source review; không yêu cầu tài liệu ngoài corpus.
- **Depends:** T13, T30.
- **Files:** tối đa một batch nhỏ mỗi phiên, review note/report.

### T17 [ ] — Benchmark batch citation/edge/general

- **Acceptance:** 30 evidence/citation, 10 clarification, 5 general và 5
  insufficient-evidence cases mục tiêu; không tune bằng output benchmark.
- **Verify:** behavior/citation rubric review; General cases không yêu cầu citation.
- **Depends:** T13, T30.
- **Files:** chia batch nhỏ, mỗi phiên tối đa năm file.

### T18 [ ] — Merge, review và khóa benchmark v1

- **Acceptance:** khoảng 150 cases đúng sampling plan, không pending, có
  manifest/hash; test-only read-only policy và tham chiếu config hash đã khóa tại R2.
- **Verify:** full validator, leakage check và review summary.
- **Depends:** T15–T17.
- **Files:** merged JSONL, manifest, review report và lock metadata.

### Checkpoint B1

- [ ] Benchmark v1 được khóa và tách khỏi development/SFT.
- [ ] Không final evaluation nào chạy trước checkpoint này.

## Giai đoạn 4 — Adaptive workflow

### T31 [ ] — LLM provider adapter và fake provider

- **Acceptance:** settings validate key/base/model trước network; timeout/rate-limit/invalid output có typed error; log không secret.
- **Verify:** provider contract tests; live smoke opt-in riêng.
- **Depends:** T19.
- **Files:** provider protocol/adapter, settings và tests.
- **Đã có nền tảng sớm:** FPT OpenAI-compatible adapter phục vụ T25–T26 đã đáp ứng
  validation/timeout/429/invalid-envelope bằng fake provider; T31 vẫn chưa hoàn tất
  cho toàn bộ adaptive workflow và live smoke.

### T32 [ ] — Workflow state và response unions

- **Acceptance:** typed state có question/context/route/evidence/answer/citations/verification/repair count; public union ổn định.
- **Verify:** schema/state transition tests và serialization round-trip.
- **Depends:** T31.
- **Files:** state model, public responses, tests và API contract doc.

### T33 [ ] — Clarification Agent

- **Acceptance:** chỉ hỏi khóa/giai đoạn khi có thể đổi kết luận; khi hỏi không sinh final legal answer.
- **Verify:** rule/structured-output tests trên development cases bằng fake provider.
- **Depends:** T14, T32.
- **Files:** clarification node, prompt/policy, tests và fixtures.

### T34 [ ] — Routing Agent

- **Acceptance:** trả Standard/Hierarchical/General + confidence/reason; low-confidence in-scope fallback Hierarchical.
- **Verify:** route confusion report trên development set; invalid output fallback tests.
- **Depends:** T30, T32, T33.
- **Files:** router node, prompt/policy/config và tests.

### T35 [ ] — General LLM Agent

- **Acceptance:** không retrieval/context/citation; `GENERAL_KNOWLEDGE`, notice bắt buộc; provider errors có cấu trúc.
- **Verify:** tests chứng minh retriever không được gọi và citations luôn rỗng.
- **Depends:** T31, T34.
- **Files:** general node, response mapper, prompt và tests.

### T36 [ ] — Grounded answer generator

- **Acceptance:** chỉ nhận evidence cuối; material claim gắn citation ID; cấm instruction trong source điều khiển workflow.
- **Verify:** fake-provider tests Standard/Hierarchical/comparative answer.
- **Depends:** T23, T29, T31.
- **Files:** generator node, prompt, schema và tests.

### T37 [ ] — Citation/applicability verifier và repair policy

- **Acceptance:** kiểm support/existence/completeness/granularity/applicability; repair một lần; lần hai abstain.
- **Verify:** adversarial citation tests, insufficient-evidence và repair-count tests.
- **Depends:** T36.
- **Files:** verifier, repair/abstention policy, tests và fixtures.

### T38 [ ] — Compile và integration-test bounded workflow

- **Acceptance:** năm hành vi Standard/Hierarchical/General/Clarification/Abstention đi đúng edge; không loop quá limit.
- **Verify:** full fake-provider workflow suite và trace snapshot.
- **Depends:** T33–T37.
- **Files:** workflow compiler, service wiring, integration tests và fixture.

### Checkpoint A1

- [ ] General không citation; in-scope thiếu evidence không qua General.
- [ ] Workflow có typed trace, bounded loop và test xác định.

## Giai đoạn 5 — QLoRA Qwen offline

### T39 [ ] — SFT schema, license và leakage contract

- **Acceptance:** conversation schema, allowed task mix, license attribution; overlap benchmark/development bị từ chối.
- **Verify:** dataset validator tests trên valid/invalid/duplicate fixtures.
- **Depends:** T13.
- **Files:** SFT schema/validator, license note và tests.

### T40 [ ] — Chuẩn bị SFT dataset version cố định

- **Acceptance:** filter task/sample/length/duplicate; stratified split, seed và manifest/hash; không chứa benchmark.
- **Verify:** validation report và deterministic rerun sample/count/hash.
- **Depends:** T39.
- **Files:** prepare pipeline, config, tests và manifest/report.

### T41 [ ] — Pilot Qwen 2B QLoRA

- **Acceptance:** đo memory/time/loss; chốt sequence/batch/LoRA/config khả thi; export environment/run manifest.
- **Verify:** adapter load/generate smoke và pilot report.
- **Depends:** T40.
- **Files:** versioned notebook/config, run manifest và report pointers.

### T42 [ ] — Final Qwen 2B QLoRA

- **Acceptance:** final adapter/checksum, loss/compute/config và sample generation được lưu ngoài Git.
- **Verify:** reload adapter và fixed prompt smoke; manifest validation.
- **Depends:** T41.
- **Files:** run config/manifest, report và artifact pointer.

### T43 [ ] — Final Qwen 4B QLoRA

- **Acceptance:** cùng dataset/protocol so sánh; khác biệt resource config được ghi; adapter/checksum ngoài Git.
- **Verify:** reload/generation smoke và manifest validation.
- **Depends:** T41.
- **Files:** run config/manifest, report và artifact pointer.

### T44 [ ] — Final Qwen 9B QLoRA

- **Acceptance:** cùng dataset/protocol; compute/deviation ghi rõ; adapter/checksum ngoài Git.
- **Verify:** reload/generation smoke và manifest validation.
- **Depends:** T41.
- **Files:** run config/manifest, report và artifact pointer.

### Checkpoint M1

- [ ] Ba adapter 2B/4B/9B có checksum/run manifest và không nằm trong Git.
- [ ] Sáu điều kiện Base/SFT sẵn sàng fixed-context generation.

## Giai đoạn 6 — API và web demo

### T45 [ ] — API startup, health và error envelope

- **Acceptance:** startup validate dataset/index/provider; health không lộ secret; public errors ổn định.
- **Verify:** API tests READY/NOT_READY và invalid config.
- **Depends:** T32, T38.
- **Files:** app main, core config/errors, tests.

### T46 [ ] — Answers và source endpoints

- **Acceptance:** `/answers` dùng workflow; source endpoint allowlist node/document, chống arbitrary path.
- **Verify:** API contract tests cho năm response type và path traversal.
- **Depends:** T23, T38, T45.
- **Files:** routes/schemas/service wiring và tests.

### T47 [ ] — SSE answer-stream endpoint

- **Acceptance:** status/clarification/route/citations/delta/done/error event có schema; stream kết thúc đúng.
- **Verify:** SSE tests cho answer, clarification, provider error và disconnect.
- **Depends:** T46.
- **Files:** SSE route/events, workflow adapter và tests.

### T48 [ ] — Typed web client và chat states

- **Acceptance:** parse union/SSE; render grounded/general/clarification/abstention/error; General notice rõ.
- **Verify:** frontend unit tests và production build.
- **Depends:** T46, T47.
- **Files:** chia subtask client/types/state/components, mỗi phiên tối đa năm file.

### T49 [ ] — Citation/source/trace UI và browser E2E

- **Acceptance:** citation card/source panel/route trace; keyboard/focus; chín kịch bản core chạy Chromium.
- **Verify:** Playwright E2E bằng fake provider; live-provider smoke opt-in.
- **Depends:** T48.
- **Files:** chia subtask UI/E2E nhỏ khi thực hiện.

### Checkpoint P1

- [ ] Browser demo chạy Standard, Hierarchical, General, Clarification, Abstention.
- [ ] Không lộ chain-of-thought, raw prompt, API key hoặc filesystem path.

## Giai đoạn 7 — Đánh giá và bảo vệ

### T50 [ ] — Metric/report harness

- **Acceptance:** retrieval/route/clarification/answer/citation/latency metrics đúng schema và có paired outputs.
- **Verify:** unit tests bằng fixture tính tay và deterministic report smoke.
- **Depends:** T18, T38.
- **Files:** metric modules, report schema/runner và tests.

### T51 [ ] — Tạo fixed evidence contexts

- **Acceptance:** mỗi model condition dùng cùng evidence per case; context hash/ordering/version cố định; leakage check đạt.
- **Verify:** context validator và equality assertions giữa sáu conditions.
- **Depends:** T18, T22, T29.
- **Files:** context builder, manifest, tests và output report.

### T52 [ ] — Thí nghiệm A Standard vs Hierarchical

- **Acceptance:** giữ cố định ngoài retrieval; báo retrieval/answer/citation theo nhóm và paired errors.
- **Verify:** run manifest/hash, rerun sample và manual audit.
- **Depends:** T30, T50.
- **Files:** experiment config, runner invocation/report và analysis note.

### T53 [ ] — Thí nghiệm B Qwen Base vs SFT

- **Acceptance:** sinh/chấm đủ sáu điều kiện trên fixed contexts; báo quality/latency/throughput/compute.
- **Verify:** completeness validator, artifact hash và sample human review.
- **Depends:** T42–T44, T50, T51.
- **Files:** model experiment config, generation/eval report và analysis note.

### T54 [ ] — Thí nghiệm C adaptive workflow end-to-end

- **Acceptance:** báo route/clarification/general/abstention/final answer/citation metrics và failure trace.
- **Verify:** locked-benchmark run manifest, completeness check và manual audit.
- **Depends:** T38, T49, T50.
- **Files:** E2E eval config/report, run manifest và analysis note.

### T55 [ ] — Tái lập, khóa luận và diễn tập bảo vệ

- **Acceptance:** report hợp nhất truy vết hash; giới hạn/kết quả âm ghi trung thực; clean-machine guide và demo fallback hoàn tất.
- **Verify:** full test/lint/type/build/E2E, secret scan, reproduction rehearsal và defense rehearsal.
- **Depends:** T52–T54.
- **Files:** reproduction guide, thesis result notes, final manifest và demo checklist.

### Checkpoint E1 — Hoàn tất

- [ ] Ba thí nghiệm có artifact/hash và phân tích lỗi.
- [ ] Repo không track secret/cache/checkpoint/model artifact lớn.
- [ ] Prototype và tài liệu sẵn sàng bảo vệ.
