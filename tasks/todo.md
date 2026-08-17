# Backlog: Adaptive Legal Tree–Graph RAG

## Quy ước

- `[x]` chỉ khi acceptance và verification đều đạt.
- Mỗi task tối đa khoảng năm file và một phiên tập trung; job train dài là operation riêng.
- Mọi task áp dụng Definition of Done trong Specification.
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

### T05 [ ] — Clean-data schema và golden fixture

- **Acceptance:** schema có stable ID, hierarchy, source/normalized text, canonical page/hash; fixture text/scan/support mapping hợp lệ.
- **Verify:** schema/golden tests pass và invalid provenance bị từ chối.
- **Depends:** T04.
- **Files:** schema module, fixture, expected output, tests.

### T06 [ ] — Inventory và allowlist ba document

- **Acceptance:** đúng ba canonical + một support representation; role/hash/page/raw provenance đầy đủ; file lạ bị từ chối.
- **Verify:** corpus/inventory tests và manifest review.
- **Depends:** T05.
- **Files:** `corpus.py`, `inventory.py`, config và tests.

### T07 [ ] — Page classification và extraction routing

- **Acceptance:** mọi trang là TEXT/SCAN/MIXED/FAILED, có reason/method; không route bằng filename heuristic.
- **Verify:** fixture classification tests và route manifest review.
- **Depends:** T06.
- **Files:** routing module, pipeline wiring, tests và fixture.

### T08 [ ] — Text extraction và mapping 3626

- **Acceptance:** text extraction xác định; support page ánh xạ canonical page; anchor đầu/giữa/cuối đạt.
- **Verify:** mapping tests, idempotence test và manual page spot-check.
- **Depends:** T07.
- **Files:** extraction module, mapping config, tests và report.

### T09 [ ] — VLM extraction cho trang scan

- **Acceptance:** cấu hình được validation trước network; output resumable; uncertain/truncated result vào review/failed.
- **Verify:** fake-client tests, one-page opt-in smoke sau khi được phép.
- **Depends:** T07.
- **Files:** VLM client/batch, prompt/config và tests.

### T10 [ ] — Normalization bảo toàn nghĩa

- **Acceptance:** Unicode/whitespace/header-footer được chuẩn hóa idempotent; số/điều/khoản/điểm không đổi.
- **Verify:** golden normalization tests và diff sample trên cả ba document.
- **Depends:** T08, T09.
- **Files:** normalization module, config, tests và fixture.

### T11 [ ] — Segmentation, stable ID và hierarchy tree

- **Acceptance:** Document→Chapter→Section→Article→Clause→Point giữ parent/order/page; cycle/orphan/duplicate bị từ chối.
- **Verify:** golden tree tests và stable-ID rerun.
- **Depends:** T10.
- **Files:** segmentation/tree modules, tests và expected tree fixture.

### T12 [ ] — Publish clean dataset và quality gate

- **Acceptance:** đúng ba document, không duplicate 3626, không pending/failed; report có review count/hash.
- **Verify:** publish hai lần tương đương; full data validation và manual stratified sample.
- **Depends:** T11.
- **Files:** publisher, validator, CLI và tests/report schema.

### Checkpoint F1

- [ ] Clean dataset/tree được duyệt; mọi node mẫu mở đúng canonical page.
- [ ] Dataset/config hash được khóa trước index và benchmark authoring.

## Giai đoạn 2A — Benchmark foundation

### T13 [ ] — Benchmark schema và leakage validator

- **Acceptance:** case có behavior/route/reference/evidence/citation/review; overlap development/SFT bị báo.
- **Verify:** schema tests và duplicate/near-duplicate fixtures.
- **Depends:** T12.
- **Files:** benchmark schema, validator, tests và manifest schema.

### T14 [ ] — Development set và route rubric

- **Acceptance:** có Standard/Hierarchical/General/Clarification/Abstention cases; không thuộc benchmark test.
- **Verify:** review toàn bộ set và route-rubric consistency check.
- **Depends:** T13.
- **Files:** development JSONL, manifest, rubric và validator config.

### T15 [ ] — Benchmark batch direct

- **Acceptance:** 45 direct cases mục tiêu được đối chiếu canonical source và gán required/acceptable nodes.
- **Verify:** batch validator và manual source review 100%.
- **Depends:** T13.
- **Files:** một JSONL batch, review note và validation report.

### T16 [ ] — Benchmark batch structural/temporal

- **Acceptance:** 40 structural + 15 applicability/temporal cases mục tiêu có route/evidence rubric.
- **Verify:** batch validator và source review; không yêu cầu tài liệu ngoài corpus.
- **Depends:** T13.
- **Files:** tối đa một batch nhỏ mỗi phiên, review note/report.

### T17 [ ] — Benchmark batch citation/edge/general

- **Acceptance:** 30 evidence/citation, 10 clarification, 5 general và 5 insufficient-evidence cases mục tiêu.
- **Verify:** behavior/citation rubric review; General cases không yêu cầu citation.
- **Depends:** T13.
- **Files:** chia batch nhỏ, mỗi phiên tối đa năm file.

### T18 [ ] — Merge, review và khóa benchmark v1

- **Acceptance:** khoảng 150 cases đúng sampling plan, không pending, có manifest/hash; test-only read-only policy.
- **Verify:** full validator, leakage check và review summary.
- **Depends:** T15–T17.
- **Files:** merged JSONL, manifest, review report và lock metadata.

### Checkpoint B1

- [ ] Benchmark v1 được khóa và tách khỏi development/SFT.
- [ ] Không final evaluation nào chạy trước checkpoint này.

## Giai đoạn 2B — Standard RAG

### T19 [ ] — Retrieval contracts

- **Acceptance:** immutable `RetrievalRequest`, `Evidence`, trace và `Retriever` protocol không phụ thuộc backend.
- **Verify:** fake Standard/Hierarchical retriever cùng qua contract tests; mypy strict.
- **Depends:** T12.
- **Files:** contracts module, package config/init và tests.

### T20 [ ] — Pilot chunking, embedding, sparse và reranker

- **Acceptance:** so sánh trên development set; chọn stack bằng quality/latency/complexity; không dùng benchmark.
- **Verify:** reproducible pilot report có config/hash và ADR quyết định.
- **Depends:** T14, T19.
- **Files:** pilot runner, configs, report và ADR.

### T21 [ ] — Index builder idempotent

- **Acceptance:** dense/sparse payload có tree path/page; chỉ ba document; rebuild không duplicate.
- **Verify:** temporary-index integration test hai lần và manifest count/hash.
- **Depends:** T20.
- **Files:** indexing module, CLI, config và integration test.

### T22 [ ] — Standard retriever dense+lexical/RRF

- **Acceptance:** không graph expansion; trace rank/method/score; empty result xử lý đúng contract.
- **Verify:** fusion unit tests và direct development retrieval report.
- **Depends:** T21.
- **Files:** standard retriever, fusion utility, config và tests.

### T23 [ ] — Source resolver và citation metadata

- **Acceptance:** node ID phân giải document number/path/excerpt/canonical page; path tùy ý bị từ chối.
- **Verify:** resolver tests cho cả ba document và 3626 canonical mapping.
- **Depends:** T22.
- **Files:** source resolver, citation model, tests và fixture.

### Checkpoint R1

- [ ] Standard RAG config được khóa làm đối chứng.
- [ ] Direct development cases lấy đúng node top-k và mở đúng source.

## Giai đoạn 3 — Entity graph và Hierarchical RAG

### T24 [ ] — Graph schema và serialization

- **Acceptance:** entity/relation allowlist, supporting node, confidence/review; JSON version nạp được NetworkX.
- **Verify:** schema/round-trip/cycle-independent tests.
- **Depends:** T11, T19.
- **Files:** graph contracts, serializer, tests và fixture.

### T25 [ ] — Entity extraction và alias normalization

- **Acceptance:** typed entities có canonical name/alias/evidence; unresolved không tự thành accepted.
- **Verify:** golden entity tests và manual sample review.
- **Depends:** T24.
- **Files:** entity extractor/normalizer, config, tests và fixture.

### T26 [ ] — Relation extraction có evidence

- **Acceptance:** chỉ relation allowlist; mỗi relation có supporting tree node hoặc unresolved/rejected.
- **Verify:** positive/negative relation tests và sample review.
- **Depends:** T25.
- **Files:** relation extractor, policy/config, tests và fixture.

### T27 [ ] — Entity–tree mapping và graph build manifest

- **Acceptance:** retrieval entity/relation map về tree evidence; graph hash ổn định; unresolved report đầy đủ.
- **Verify:** mapping/round-trip tests và rebuild hash check.
- **Depends:** T26.
- **Files:** mapper, graph builder, tests và manifest/report.

### T28 [ ] — Graph traversal allowlist/hop limit

- **Acceptance:** traversal bỏ unresolved/rejected, tối đa hop/node config, giữ explanation trace.
- **Verify:** adversarial graph tests cho cycle, fan-out và rejected edge.
- **Depends:** T27.
- **Files:** traversal module, config, tests và fixture.

### T29 [ ] — Tree expansion và Hierarchical retriever

- **Acceptance:** parent/children/siblings/referenced operators có limit; hợp nhất hybrid candidates; final Evidence contract.
- **Verify:** operator tests và integration retrieval trên structural fixtures.
- **Depends:** T22, T28.
- **Files:** expansion module, hierarchical retriever, config và tests.

### T30 [ ] — Hierarchical pilot fail-fast

- **Acceptance:** Standard–Hierarchical report trên development set có retrieval/citation trace và error categories.
- **Verify:** rerun cùng config/hash cho kết quả tương đương; human review sample.
- **Depends:** T29.
- **Files:** pilot runner/config, paired report và review note.

### Checkpoint R2

- [ ] Mọi hierarchical evidence có supporting tree node và bounded trace.
- [ ] Người thực hiện duyệt pilot trước khi khóa graph/route config.

## Giai đoạn 4 — Adaptive workflow

### T31 [ ] — LLM provider adapter và fake provider

- **Acceptance:** settings validate key/base/model trước network; timeout/rate-limit/invalid output có typed error; log không secret.
- **Verify:** provider contract tests; live smoke opt-in riêng.
- **Depends:** T19.
- **Files:** provider protocol/adapter, settings và tests.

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
