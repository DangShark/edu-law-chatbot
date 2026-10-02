# Backlog: Adaptive Legal Tree–Graph RAG

### T79 [ ] — Qwen Colab query-time; DeepSeek xây dữ liệu và judge

- [x] Phân tích call sites; user duyệt implementation và giữ DeepSeek offline.
- [x] Pin Qwen3.5-4B weights/tokenizer; ADR-0045/Intent/Specification đồng bộ.
- [x] T79C: remote client/factory, auth/errors/redirect/no fallback, HTTP mock.
- [x] T79D/E code: toàn bộ query-time wiring; planner/repair Việt, CLI chung factory;
  fake E2E cả Hybrid và Hierarchy, không dùng vendor key.
- [x] T79B code: một host BF16/L4, token budget/final JSON, auth/schema/queue tests.
- [x] T79F phần offline: bounded probe/queue/request/decode timeout, lỗi dịch vụ;
  không đổi API/SSE thành stream draft chưa verifier.
- [x] T79H tài liệu: notebook mỏng/runbook/layout và regression offline.
- [ ] T79A/B live: Colab sạch, dependency lock đầy đủ, GPU/VRAM/context thực tế;
  duyệt phương án transport phù hợp policy, không tự mở tunnel.
- [ ] T79F còn lại: tổng workflow deadline/cancellation/in-flight dedup;
  disconnect/restart/recovery trên endpoint thật.
- [ ] T79G: chốt ngưỡng rồi paired quality/latency/VRAM, judge DeepSeek opt-in.
- [ ] T79H activation: reproduce sạch và đạt live gates trước khóa cấu hình demo.
- **Depends:** T78 core/ADR-0043/44; QLoRA và T78G/H vẫn mở.
- **Acceptance/Verify:** [T79 plan](plan.md), [contract](../docs/specs/colab-remote-llm-inference-v1.md),
  [runbook](../docs/operations/colab-qwen-query-time.md).
- **Status:** PARTIALLY_IMPLEMENTED_OFFLINE_VERIFIED_AWAITING_COLAB_PILOT.
  Không đọc/sửa `.env`, tải weights hoặc mở endpoint trong lượt triển khai này.
  Fake tests không chứng minh chất lượng/latency Qwen thật.

### T78I [x] — Router dựa trên phụ thuộc bằng chứng và requested document scope

- [x] Review + plan được người thực hiện yêu cầu triển khai, giữ T78G/H còn mở.
- [x] Scope: RED/GREEN cohort/context + explicit documents; không bỏ nguồn,
  không nhầm năm cohort thành nguồn so sánh, normalized-context idempotence.
- [x] Prompt tiếng Việt: independent lookup vs multi-hop/dependent evidence,
  simple arithmetic vs multi-rule calculation; không hardcode gold.
- [x] Integration: scope đi qua clarification/router tới retrieval không thu hẹp.
- [x] Spec/ADR/README đồng bộ; full test + Ruff + strict mypy + review diff.
- **Depends:** T78A–F. **Verify:** lệnh và acceptance tại T78I trong plan.md.
- **Status:** IMPLEMENTED_AND_OFFLINE_VERIFIED. 745 full tests PASS (một
  dependency deprecation warning), Ruff PASS, strict mypy PASS 150 source file.
  Live LLM classification thuộc T78G, không báo fake provider test như bằng chứng
  model phân loại đúng. [Verification](../docs/operations/router-scope-refinement-20261002.md).

### T78 [ ] — Khôi phục LLM-routed Hybrid + Hierarchy/BookRAG

- [x] Audit flow thật: router ép Hierarchy, runtime một BookRAG retriever;
  Hybrid còn offline; 7 focused test và bundle verification PASS.
- [x] Ghi plan theo yêu cầu xác nhận lại ngày 02/10/2026; không cần hỏi lại
  việc Adaptive phải có hai nhánh. Giữ mọi backlog chưa hoàn tất khác.
- [x] T78A: ADR-0043/Intent/Specification/AGENTS — contract đích hai nhánh.
- [x] T78B: promote Hybrid dense + BM25 + RRF core và legacy adapter; RED/GREEN.
- [x] T78C: router LLM tiếng Việt, temperature=0; bỏ ép mọi grounded → Hierarchy.
- [x] Checkpoint B/C: offline Hybrid + router tests, không đổi BookRAG scope.
- [x] T78D: runtime hai retriever, dispatch thật, shared encoder/citation parity.
- [x] T78E: document coverage, một lần retrieval escalation có trace;
  giữ generator/verifier/repair quality gates.
- [x] T78F: API trace và online-router/dispatch tests; web hiển thị nhánh cuối.
- [x] Checkpoint D–F: fake-provider end-to-end + browser integration.
- [ ] T78G: development acceptance; rerank chỉ bật sau matched ablation,
  nếu chưa đủ bằng chứng ghi deferred; live calls cần opt-in riêng.
- [ ] T78H: sau verify dọn cache/vector model cũ không còn consumer, giữ
  manifest/historical results và báo khả năng phục hồi/dung lượng.
- **Depends:** T72/T75/T76, yêu cầu kiến trúc xác nhận lại; không phụ thuộc
  benchmark gold hoặc migration Colab.
- **Acceptance:** LLM route hợp lệ điều khiển đúng một trong hai nhánh; comparison
  trực tiếp nhiều quy chế có thể chạy Hybrid; tình huống multi-step chạy BookRAG;
  no hardcode gold, canonical citations đúng, escalation/repair có giới hạn.
- **Verify/files:** chi tiết T78 trong [plan](plan.md); audit và evidence tại
  [flow review](../docs/status/adaptive-routing-flow-review-20261002.md).
- **Status:** CORE_IMPLEMENTED_AND_VERIFIED. Full 733 test PASS, Ruff PASS,
  strict mypy PASS (150 source file), web 7 unit + 12 browser test, lint/type/build PASS.
  Startup thật hai retriever + Hybrid smoke top 3 đúng ba điều học cải thiện;
  164 canonical payload PASS. Không gọi LLM thật; live route quality/rerank
  ablation và cleanup cache lịch sử còn mở ở G/H. Facet completeness vẫn do
  generator/verifier kiểm; semantic FAIL không tự kích hoạt retrieval escalation.

### T77 [x] — Repository cleanup và GitHub prototype v0.1.0

- [x] Xác nhận remote đích `DangShark/edu-law-chatbot`; đọc ADR-0042/runtime.
- [x] Rà ignore/cache/file lớn/secret; giữ nguồn và artifact nghiên cứu.
- [x] Đồng bộ README/API docs, changelog và hướng dẫn release asset/model setup.
- [x] Pytest/Ruff/mypy/web/bundle verification; export sạch kiểm khả năng tái lập.
- [x] Commit logic; fast-forward main; push và tag `v0.1.0`; kiểm remote SHA.
- [x] Phân phối runtime/test data bằng release asset có SHA-256.
- **Result:** [GitHub prerelease v0.1.0](https://github.com/DangShark/edu-law-chatbot/releases/tag/v0.1.0),
  release commit `bd5bedc20a3cc5e5fb392be44ee3cb7f548104cb`; ba asset khớp
  SHA-256 phía GitHub. Báo cáo: [verification](../docs/operations/release-v0.1.0-verification.md).
- **Depends:** T76/ADR-0042, authorization push của người thực hiện.
- **Acceptance:** GitHub chứa code/config/test/tài liệu; không chứa secret/model/
  cache/output; có hướng dẫn clone, khôi phục bundle và chạy API/web.
- **Verify:** full pytest với asset dữ liệu, Ruff, strict mypy Python 3.12,
  web test/lint/typecheck/build, bookrag-verify, staged audit và remote refs.

### T76 [x] — Tích hợp BookRAG-style làm retrieval runtime

- **Plan/acceptance/verification:** [edu-law-bookrag-integration-plan.md](edu-law-bookrag-integration-plan.md).
- M1–M8/M10 hoàn tất theo ADR-0042; M9 held-out bổ sung còn mở trong plan.
- Bundle full corpus, encoder AITeamVN 2.048, question-only FPT planner và
  một retriever grounded; giữ citation/generator/verifier và QLoRA offline.
- Verification migration: 633 test, focused 22, Ruff/mypy; live/API evidence
  nằm ở `docs/operations/bookrag-integration-20261001.md`.

### T75 [x] — Chuyển dense embedding sang AITeamVN/Vietnamese_Embedding

- [x] Khóa model/revision 40-hex, 1.024 chiều, normalized, no-prefix và max
  sequence length 2.048 trong ADR/config/manifest.
- [x] RED/GREEN adapter + manifest/runtime: không thêm khoảng trắng khi prefix
  rỗng; model thật phải đúng dimension; index cũ phải fail closed.
- [x] Tạo/dựng `standard-v1-3`; chuyển Adaptive Hybrid/Hierarchical sang
  index mới, không sửa byte config/index/báo cáo lịch sử.
- [x] Migrate Standard baseline và shared dense branch của Hybrid; rebuild exact
  dense/BM25 binding. Xác nhận KG-RAG thuần graph không có consumer cần đổi.
- [x] Migrate Gradient ER v5 model contract; không rebuild/publish Graph v5.
- [x] Focused/full test, Ruff/mypy, model/index/retrieval smoke thật đạt; ghi hash
  manifest và kết quả, không coi smoke là benchmark.
- [x] Sau verification, xóa chính xác cache model
  `bqbbao6/vietnamese-legal-embedding` trong cache repo và Hugging Face; báo dung
  lượng giải phóng, không xóa model mới hay cache root.
- **Depends:** T71/T73; không phụ thuộc T74 BookRAG draft.
- **Verify:** unit tests không mạng; main index build + retrieval; Standard/Hybrid
  build + retrieval; full pytest/Ruff/mypy theo repo; cache target resolved trước xóa.
- **Files:** ADR-0041, config/index/embedding/runtime/tests, baseline Standard/Hybrid,
  Gradient ER contract, README/spec/status/tasks. Không đọc/sửa `.env`.
- **Kết quả:** main/Standard/Hybrid smoke top 3 đúng ba điều học cải
  thiện; 693/35/21/67 test pass; main Ruff+mypy và baseline Ruff pass. Xóa
  ba cache model cũ + một cache tải hỏng (~6,07 GiB). Gradient cache
  config được version theo hash. Không gọi LLM API.

### T74 [ ] — BookRAG Legal Index mới từ Markdown — DRAFT, chờ xem xét

- **Nguồn:** yêu cầu ngày 27/09/2026, tiếp nối T73; `D:/BookRAG`, ba Markdown
  trong `data/interim_markdown/documents`, paper arXiv 2512.03413.
- **Kế hoạch/acceptance/dependencies/verify:**
  [bookrag-legal-index-plan.md](bookrag-legal-index-plan.md), §5–8.
- [ ] Người thực hiện xem xét kế hoạch và cap pilot trước code/live extraction.
- [ ] T74.1–.4: contract/ADR, input preflight, MD→Tree/crosswalk, provider FPT.
- [ ] T74.5–.8: legal extraction, directed raw store, BookRAG ER adaptation, export.
- [ ] T74.9: pilot nguồn có phân tầng, source review, usage và dự toán full-run.
- [ ] Người thực hiện xem pilot và duyệt full live budget.
- [ ] T74.10–.12: full candidate, retrieval adapters và matched-condition ablation.
- [ ] T74.13–.14: selection/answer evaluation, review/publication, opt-in integration.
- **Giới hạn:** không đổi v4.2/source/benchmark; không tự thêm type/relation;
  không tự chuyển GLM; không coi source_ids/weight là quote/confidence;
  chưa công bố strategy tối ưu hoặc artifact mới đã hoàn tất.

### T73 [x] — Sửa retrieval Tree–Graph v4.2 sau review BookRAG

- **Nguồn/ủy quyền:** người thực hiện yêu cầu kế hoạch rồi sửa ngày 27/09/2026;
  `tmp/bookrag-v4-2-review/review.md`; dependencies T72, bộ artifact v4.2 hiện hành.
- [x] T73A: alias match theo boundary; alias một ký tự cần ngữ cảnh ký hiệu/điểm;
  location ngắn cần scope Điều/Khoản phù hợp; scope trước seed limit và ambiguity.
- [x] T73B: Tree seeds giữ relevance source, không dùng ancestor DOCUMENT;
  graph entity/edge/mapping được scope trước quota; neighbor ưu tiên relevance,
  vẫn approved/allowlist/bounded/path/deterministic.
- [x] T73C: Article projection/dedup trước quota expansion; không tiêu quota cho
  chapter/node con đã có trong aggregate; sibling gần source và REFERS_TO ưu tiên.
- [x] T73D: focused/full offline pytest, Ruff/mypy; fresh audit/hash và paired
  development pilot có report mới, không ghi đè output lịch sử; cập nhật tài liệu.
- **Acceptance:** fixture tổng quát tái hiện từng lỗi phải RED trước sửa/GREEN
  sau sửa; citation/provenance/ambiguity/limits giữ nguyên; artifact Tree/Graph/
  mapping/index/config không đổi byte; không phát sinh API call live.
- **Verify:** `uv run --offline pytest packages/rag_engine/tests/retrieval/hierarchical -q`,
  `uv run --offline pytest -q --basetemp=tmp/t73-full -p no:cacheprovider`,
  `uv run --offline ruff check packages`, `uv run --offline mypy`; pilot development
  v4.2 dùng cached model/index, audit và so sánh hashes trước/sau.
- **Files:** hierarchical retriever/traversal/expansion, graph evidence scope helper,
  focused tests; spec/README/status/ADR cùng thay đổi. Không sửa benchmark/gold.
- **Kết quả:** focused 56 pass; full 691 pass; Ruff pass; mypy 129 source files pass.
  Paired 16 câu Recall@5 giữ 1.0, MRR giảm 0.0104; repeat signature giống nhau.
  Probe 40 câu inside-word seeds 73 → 0; graph-only truncation vẫn 31/40.
  Hash input/config/index manifest và artifact v4.2 không đổi. ADR-0040;
  `tmp/bookrag-v4-2-review/t73-verification.md`. Không gọi model live.

### T72 [x] — Hybrid route và quality fixes cho Adaptive RAG

- [x] Contract mới chỉ xuất `HYBRID_RAG`/`HYBRID_ONLY`; input lịch sử
  `STANDARD_RAG`/`STANDARD_ONLY` được chuẩn hóa tương thích, report cũ không sửa.
- [x] Evidence focus không được xóa article/evidence đã chọn; regression tổng quát
  tái hiện article đúng hạng cao và clause khớp giả ở article hạng thấp.
- [x] Citation judge chấp nhận node con hiện diện theo aggregate coverage có cấu
  trúc, đồng thời vẫn chặn sai document/page/evidence/source.
- [x] Grounded generation retry output JSON/schema lỗi có giới hạn; ErrorResponse
  giữ route/evidence trace và telemetry trước lỗi.
- [x] Retrieval report giữ Recall@5 và bổ sung full-context coverage với mẫu số,
  unit count và trạng thái riêng; không dùng metric mới để ghi đè kết quả lịch sử.
- [x] ADR/Intent/Spec/API/status/README/web được đồng bộ; focused/full pytest,
  Ruff, mypy, web test/typecheck/lint/build đạt. Không gọi live API trong test.
- **Không hardcode/overfit:** không dùng case ID, câu hỏi, Điều, node hoặc đáp án
  benchmark trong production rule; không sửa gold/corpus/Tree/Graph/mapping/index.
- **Verification 25/09/2026:** focused workflow/eval/API 218 pass; full repo 665
  pass (1 warning dependency); Ruff pass; mypy 111 source files pass; web 7 test,
  typecheck/lint/build pass. Không gọi API live và không sửa artifact dữ liệu.

### T71 [x] — Evidence selection và reasoning thích nghi

- [x] RED/GREEN selector giữ coverage từng document, tách candidate khỏi selected context
  và dùng ngân sách lớn hơn cho câu nhiều vế/rủi ro cao.
- [x] Fast path dùng DeepSeek non-thinking `temperature=0`; deep path giữ thinking `high`;
  verification/repair thất bại ở fast path phải nâng cấp sang deep path.
- [x] Trace/API/web hiển thị candidate/selected/cited evidence, latency stage và token usage
  khi provider cung cấp; không log prompt, response hoặc secret.
- [x] Verifier chỉ rà selected answer context; holistic audit vẫn fail closed và không bị
  tắt để lấy tốc độ.
- [x] Focused/full pytest, Ruff, mypy, web test/build và live A/B pass; không sửa dữ liệu hay
  artifact retrieval.
- **Không hardcode:** không dùng câu hỏi, case ID, node ID, Điều hoặc đáp án benchmark trong
  selector/policy; ngưỡng chỉ là mặc định vận hành và phải được kiểm bằng tập đánh giá.
- **Verification 24/09/2026:** focused 184 pass; full repo 650 pass (1 warning
  dependency); Ruff/mypy pass; web 7 test, typecheck/lint/build pass. Ba lượt live
  câu trực tiếp: `ANSWER`/`PASS`, 101 candidate → 3 selected → 3 cited, `FAST`,
  3 call, 9.093 token, 3,59–4,28 s. Live câu so sánh/liệt kê: `DEEP`, 118 → 36 →
  12, một repair rồi `PASS`; 205,11 s/416.937 token, nên không coi deep path là
  latency SLA. API đã restart và health `READY`.

### T70 [x] — Evidence-first workflow, không dùng top-5 làm trần trả lời

- [x] Scope nhận đủ năm/văn bản được nêu và không bị router thu hẹp.
- [x] Facet fusion dùng relevance order thực; structural order không làm sai rank.
- [x] Runtime giữ toàn bộ candidate evidence đã retrieval, không cắt top-5; coverage
  đủ mọi văn bản trước generation.
- [x] Focus chỉ thay parent/reorder, không xóa evidence khác; multi-document chạy
  Standard + Hierarchical độc lập từng văn bản với candidate limit 100.
- [x] Draft toàn `INSUFFICIENT_EVIDENCE` được repair khi verifier thấy evidence đủ;
  ca corpus thực sự thiếu vẫn abstain.
- [x] Verifier có audit holistic theo từng evidence, trả ID bị bỏ sót cho tối đa
  hai repair; generator/verifier dùng DeepSeek thinking `high` riêng.
- [x] Audit 200 candidate, focused/full pytest, Ruff, mypy và live `pilot-008` pass.
- **Không hardcode:** không dùng câu hỏi, case ID, node ID, Điều hoặc đáp án gold
  trong production logic/prompt; không sửa dữ liệu và artifact retrieval.
- **Verification 24/09/2026:** 642 test pass (1 warning dependency), Ruff pass,
  mypy 97 source pass. Scope audit 200/200; một mismatch `pilot-125` do question
  không nêu năm nhưng metadata candidate ghi 2022, runtime giữ policy hỏi thiếu
  năm thì đối chiếu ba bản. Live `pilot-008`: 118 evidence, draft đầu bị verifier
  bác, repair cuối `PASS` và trả đủ nhóm 2010/2014/2022, kỹ năng bổ trợ, ngoại ngữ,
  tự chọn tự do và loại P. Lượt accuracy-first thinking high mất 277,08 giây;
  provider decision/reasoning đã được tách sau phép đo, cần profile latency riêng.

### T69 [x] — Ngăn evidence focus làm sai thứ hạng retrieval

- [x] RED: scope phrase không được chọn làm clause; candidate ngoài top-5 không
  được focus nâng hạng.
- [x] GREEN: focus chỉ chạy trên final evidence budget và bỏ phrase chỉ mô tả
  quy chế/năm/văn bản.
- [x] Focused/full pytest, Ruff, mypy và live API reproduction pass.
- **Không hardcode:** câu hỏi, Điều 42, node ID hoặc đáp án 60%; không rebuild
  corpus/index/Tree/Graph/mapping.
- **Verification 24/09/2026:** evidence-focus 8 pass; workflow 122 pass; full repo
  628 pass (1 warning dependency); Ruff pass; mypy 108 source files pass. Live API
  trả `ANSWER`/`STANDARD_RAG` trong 7,666 giây, dẫn đúng Điều 42 trang 41 và cả hai
  lượt verifier đều `PASS`.

### T68 [x] — Chuyển toàn bộ LLM API sang DeepSeek‑V4.1‑Flash chính thức

- [x] RED/GREEN provider contract: endpoint/model/key chính thức, JSON mode,
  non-thinking, `temperature=0`, lỗi HTTP/timeout/envelope/finish reason.
- [x] Migrate query-time, Graph extraction/review và LLM judge khỏi tên lớp/biến
  môi trường FPT; không có fallback FPT âm thầm.
- [x] Cập nhật config và tài liệu hiện hành; giữ nguyên provenance lịch sử và
  không sửa corpus, Tree, Graph, mapping, benchmark hay prompt nghiệp vụ.
- [x] Focused/full pytest, Ruff, mypy pass; live DeepSeek smoke là opt-in riêng.
- **Nguồn chính thức:** DeepSeek API docs, model API `deepseek-flash`, base URL
  `https://api.deepseek.com`; thinking phải tắt để temperature có hiệu lực.
- **Verification 24/09/2026:** repo chính 626 test pass (1 warning dependency),
  Ruff pass, mypy 108 source files pass; baseline Standard/Hybrid/Graph lần lượt
  33/21/67 test pass. Chưa gọi live API và không đọc/sửa `.env` chứa secret.


### T67 [x] — Chuẩn hóa ba luồng trả lời và câu hỏi nhiều vế

- [x] Ngoài phạm vi trả từ chối cố định, không gọi General LLM hoặc retrieval.
- [x] Grounded output có section theo từng câu hỏi con, verifier kiểm đủ vế và
  cho phép thiếu căn cứ cục bộ thay vì xóa phần trả lời hợp lệ.
- [x] Answer chỉ hiện `[E#]`; tên văn bản kèm năm được chuẩn hóa từ metadata;
  citation card vẫn giữ Điều/Khoản/Điểm/trang.
- [x] Giao diện dùng nhãn ngoài phạm vi; test workflow/API/web, Ruff/mypy và
  live FPT smoke độc lập. Không dùng candidate QH-2022 làm prompt/rule.
- **Depends:** T66. **Không đổi:** corpus, Tree/Graph/index, gold, model/provider,
  `temperature=0`, public response union và giới hạn một repair.
- **Verification 23/09/2026:** workflow/API 135 pass; web unit 7 pass, ESLint,
  mypy và Next build pass; live FPT schema + section/verifier pass ở
  `temperature=0`. Playwright bị Next dev server hiện hành giữ lock nên không
  dừng tiến trình của người dùng để ép chạy E2E.


### T66 [x] — Cải tiến prompt và cách diễn đạt grounded answer

- [x] Rà và viết lại năm system prompt tiếng Việt, đồng bộ schema và semantics.
- [x] Repair nhận bản nháp; verifier kiểm suy luận nhiều nguồn, điều kiện và
  đủ ý; giữ kiểm số học/citation và một lần repair.
- [x] Renderer thêm căn cứ đọc được từ metadata, giữ thứ tự claim/phép tính;
  kiểm nguồn khác node nhưng cùng evidenceId.
- [x] Tests, Ruff/mypy và live FPT smoke; ADR/README/status ghi kết quả thực tế.
- **Kết quả:** full repo 619 pass; sau bổ sung guard nhãn Quyết định ban hành,
  lượt cuối workflow/API 128 pass (bao gồm test mới). Ruff pass, mypy 96 files pass.
  Chín kiểm tra live FPT đúng kỳ vọng; test âm tính bị bác, repair sửa đúng.
  Test/nguồn giả lập không phải gold hoặc chứng minh độ chính xác toàn miền.
- **Depends:** T65A. **Verify:** workflow/provider/API tests; kiểm tra package;
  smoke development độc lập, không sửa gold/Tree/Graph/retrieval/model.


### T65A [x] — Gỡ giới hạn local/OOM khỏi query-time FPT

- [x] RED/GREEN cho evidence 21.000 ký tự phủ ba văn bản, grounded prompt lớn hơn
  100.000 ký tự và output budget runtime 8.192 token.
- [x] Bỏ `_MAX_EVIDENCE_CHARS=10000`, debug print, compact provider và đường
  1.024/2.048; giữ một FPT provider, verifier và one-repair.
- [x] Guard grounded prompt 400.000 ký tự chỉ từ chối trước network, không cắt
  evidence; giữ `topK=5`/scope/dedup/rerank/coverage vì đây là ngân sách retrieval.
- [x] Full pytest 615 pass (1 warning phụ thuộc Starlette/httpx), Ruff pass và
  mypy 96 source files pass; tài liệu quyết định/trạng thái đã cập nhật.
- **Depends:** T65 migration code đã có. **Files:** workflow runtime/engine/
  grounded, tests, ADR/spec/README/status/tasks; không đổi `.env`, corpus, Tree,
  Graph, index, judge hoặc Graph extraction.

### T65 [ ] — Chuyển query-time và baseline về FPT API, gỡ model local

- [x] Test RED/GREEN: workflow dùng FPT DeepSeek-V4-Flash, không cần llama.cpp; cả ba baseline từ chối provider local và dùng FPT.
- [x] Migrate runtime/CLI, cấu hình mẫu, tài liệu vận hành và ADR; giữ nguyên retrieval, prompt tiếng Việt, Graph extraction và judge độc lập.
- [ ] Đã kiểm đúng sáu thư mục model/runtime/source/download local (~30,9 GiB), nhưng môi trường chặn lệnh xóa; không đụng embedding cache hoặc corpus.
- [x] Chạy focused/full test, Ruff và smoke live FPT; full repo 614 pass, ba baseline 33/21/67 pass. Mypy module migration qua; toàn package còn lỗi annotation ngoài phạm vi ở `workflow/engine.py`. Baseline `.env` riêng có key lỗi, nhưng cùng code trả lời được khi dùng cấu hình FPT hợp lệ từ repo chính.
- **Depends:** T64; không phụ thuộc QLoRA. **Verify:** test offline + lint/type + smoke cấu hình/live. **Files:** rag_engine, query_api docs, baseline config/launcher/docs/tests, cache local đã kiểm kê.

### T64 [x] — Qwen3 Legal 4B Q4_K_M local cho Adaptive workflow

- [x] Test RED/GREEN settings/client llama.cpp loopback, JSON mode và lỗi miền.
- [x] Runtime/API/CLI dùng llama.cpp cho toàn bộ node query-time; không đổi FPT
  Graph extraction hoặc FPT LLM-as-a-judge độc lập.
- [x] Việt hóa toàn bộ prompt query-time và thêm regression test chống sót chỉ
  dẫn tiếng Anh.
- [x] Có script chuẩn bị GGUF Q4_K_M và launcher Windows CUDA bind loopback cho
  RTX 2050 4 GB; model/binary ở vùng Git-ignore.
- [x] Focused/full test, Ruff, mypy và local health/structured smoke đạt; cập
  nhật ADR/README/spec/status, không tuyên bố benchmark từ smoke.
- **Depends:** T31–T38, T45–T49 đã hoàn tất; không phụ thuộc T39–T43 QLoRA.
- **Files:** `providers/`, `workflow/`, CLI/tests, script vận hành và tài liệu.
- **Kết quả 21/09:** Binary llama.cpp CUDA tag b11065 + checkpoint Hugging Face
  `luanngo/Qwen3-4B-VietNamese-Legal-Chat` lượng tử hóa Q4_K_M (2,38 GB, SHA-256
  `b9212e27...`). Chạy hoàn toàn local trên NVIDIA RTX 2050 4 GB; VRAM thực tế
  ~2,37 GB / 4 GB (dư ~1,6 GB) với context 16.384, Flash Attention và KV cache Q8.
  Toàn bộ prompt query-time (clarification, routing, general, grounded, verifier,
  repair) chuyển sang tiếng Việt 100%. Live HTTP API: câu đơn văn bản trả 200 trong
  14,41s, citation `Điều 21, Khoản 5`, verifier PASS; câu đa văn bản trả 200 trong
  33,46s, trích dẫn chuẩn 3 quy chế 2010/2014/2022, verifier PASS. Full test 627 passed
  (1 warning Starlette), Ruff passed, mypy 126 source files passed.


### T63 [x] — Archive 38 báo cáo lịch sử khỏi `data/reports`

- **Acceptance:** `data/reports` chỉ còn 17 report hiện hành/gold và nhánh
  `bookrag-v5`; 38 bản lịch sử nguyên hash ở archive ngoài `data` (35 ở gốc,
  3 từ `_archive`); R2 lock v1/v2 vẫn xác minh được.
- **Verify:** SHA-256 38/38; RED/GREEN test layout, R2 lock, full pytest và
  kiểm các báo cáo v4.2/v5 còn nguyên; Ruff/mypy nếu đổi source.
- **Depends:** T62 đã hoàn tất; ZIP/archive local phải được tạo trước khi chuyển.
- **Files:** `data/reports` gốc, `output/archives/legacy-reports`, test, ADR,
  data map, repository layout và status. Chỉ giữ `bookrag-v5`.
- **Kết quả 17/09:** 17 report ở gốc và một report v5 trong `bookrag-v5`;
  38/38 file lịch sử khớp SHA-256 với ZIP archive. R2 lock v1/v2 pass;
  CLI so sánh lịch sử chạy offline PASS, full pytest 587 pass (1 warning),
  Ruff pass, mypy 122 source pass.

### T62 [x] — Archive và migrate các Tree/Graph/mapping lịch sử

- **Acceptance:** `data/processed` chỉ còn 10 artifact của Tree v1.1,
  Graph/mapping v4.2 và bộ v5; 22 file cũ được giữ nguyên hash trong archive
  ngoài `data`; mọi consumer lịch sử còn dùng được mà không trỏ nhầm phiên bản.
- **Verify:** 22/22 SHA-256; RED/GREEN test layout và consumer; full pytest,
  Ruff/mypy, quality/runtime check offline; không skip test, không sửa corpus,
  gold hoặc artifact v4.2/v5.
- **Depends:** bộ v4.2/v5 đã publish; backup 22 file đã kiểm hash.
- **Files:** `data/processed`, archive local, legacy configs/code/tests, ADR,
  README/status/repository layout.
- **Kết quả 17/09:** 10 file hiện hành, 22 file lịch sử trong archive và ZIP
  khớp SHA-256 22/22. Config/R2 lock giữ nguyên; fallback hẹp cho retrieval.
  Full pytest 583 pass (1 warning), Ruff pass, mypy 122 source pass;
  quality v4.1/v4.2/v5 PASS và loader v1/v4.1/v4.2/v5 nạp offline.

## Nhánh Graph v5 — model và gradient đã chốt 08/09/2026, ADR-0023

- [x] Chốt embedding `namnguyenba2003/Vietnamese_Law_Embedding_finetuned_v3_256dims`,
  reranker `AITeamVN/Vietnamese_Reranker`, LLM `DeepSeek-V4-Flash` qua FPT.
- [x] Chốt `current >= previous * g`, `g = 0.6`, previous cập nhật từng bước;
  sửa so sánh hai độ dài để nhánh chọn hết→NEW hoạt động; đánh dấu bug fix.
- Các dấu hoàn tất trên chỉ là quyết định thiết kế, không phải verification code.

### T61A [x] — Khóa contract và đầu vào trước ER

- **Kết quả 09/09:** contract `docs/specs/gradient-er-v5-contract.md`, validator
  `gradient_contracts.py`, audit `gradient_preflight.py`; 19 focused tests đạt,
  full suite sau T61A: 335 pass; Ruff ba package/mypy 83 source file đạt.
  `data/reports/graph-v5-input-audit.json` ghi REEXTRACTION_REQUIRED: 406 context,
  1.058 entity occurrence không có description, 919 target disposition dựa trên
  canonical cũ; 405 context/2.729 relation occurrence gắn canonical endpoint.
  Tree hash cũ khác v1.1; raw input mới cần phủ 1.513 node. Đây là kết luận nguồn
  cần tạo lại, không phải đã có đủ raw input để full run.

- **Acceptance:** dùng bộ model/gradient đã chốt; khóa input contract và manifest chứng minh
  đầy đủ mention/subgraph trước ER, origin node, thứ tự và hash. Nếu không phục
  hồi được từ extraction report thì ghi rõ phạm vi re-extraction cần thực hiện.
  Không coi canonical v4 là raw source; giữ ontology/corpus và bảo vệ identity
  của DOCUMENT/PROVISION. Đối chiếu exact-name/type shortcut, top-k, minimum
  candidates, distance/score floor của tác giả; ghi rõ thích nghi với model mới.
  Cập nhật ADR-0023/Specification trước code.
- **Verify:** đối chiếu từng input contract với file thật; fixture kiểm duplicate
  ID, thiếu node/quote, sai tree hash, coverage thiếu và input đã qua ER.
- **Depends:** quyết định model/gradient đã đạt; còn kiểm input và contract chi tiết.
- **Files:** contract/validator/test và ADR/spec; không quá khoảng năm file/lát.

### T61B [ ] — Lõi incremental Gradient-based ER và provenance

- [x] Lát B1: `gradient_selection.py` — sigmoid ổn định, distance/score gates,
  prefix theo previous, sửa all-selected, singleton→LLM_SELECT; 18 focused tests.
  Verification sau B1: full suite ba package 353 pass với
  `uv run pytest packages/data_pipeline/tests packages/rag_engine/tests packages/eval_harness/tests -q --basetemp=tmp/gradient-final-full -p no:cacheprovider`;
  Ruff ba package đạt, mypy 84 source file đạt; không gọi mạng trong tests.
- [x] Lát B2: state/shortcut/alias/identity scope, vector retrieval, bootstrap,
  unit-level index visibility và cập nhật representation sau merge.
  Test state 11, vector 5 và backend 2 đạt; model/LLM dùng fake trong unit test.
- [ ] Lát B3: LLM selection/merge contract, redirect/evidence union, relation
  endpoint remap, trace/failure; không publish tự động. Test fake provider.

- **Acceptance:** top-k/rerank/gradient prefix theo `current >= previous * 0.6`;
  previous là score vừa chọn; rỗng hoặc chọn hết→NEW; prefix sau điểm cắt luôn
  qua LLM selection (kể cả singleton), chỉ exact identity/alias shortcut merge
  trực tiếp. Giữ bootstrap và unit-level index visibility theo contract T61A.
  Cập nhật index sau merge; trace scores/selection/reason và redirect đầy đủ;
  origin evidence được union, không sửa text. Marker `BOOKRAG_V5_EXPERIMENT`.
- **Verify:** fake embedding/reranker/selector; test biên ngưỡng, tie, một candidate,
  NaN/score không hợp lệ, invalid LLM ID, provider error, cập nhật index, nhiều lần
  merge, bảo toàn provenance và không gộp sai type/document. Test lỗi trước code.
- **Depends:** T61A. **Files:** module ER, contract/test; không gọi mạng.

### T61C [x] — Runtime model, smoke và full extraction/ER có checkpoint

- **Tiến độ 12/09:** extraction độc lập đủ 1.513 Tree node, 4.128 entity mention,
  3.513 relation; ER run `a905a8c1afba79f1` đã tạo candidate 3.109 entity/
  3.513 relation. Full run có hash/lineage. **Kiểm xong 13/09:** local model smoke
  `MODEL_SMOKE_PASS` (embedding 1.024 chiều, reranker raw single logits),
  candidate manifest `LIVE_PINNED_MODELS`, 1.513 source unit và config/raw hash;
  full review/publication phía sau đã chạy trên đúng candidate này. Provider
  không cung cấp chi phí để tổng hợp; không suy diễn chi phí bằng 0.

- **Tiến độ 10/09:** live FPT được người thực hiện cho phép; smoke extraction v2
  đạt 6/6, full 1.513 node đang chạy/resume. Có journal config/request/response
  hash-bound, không ghi đè phản hồi và không bỏ node lỗi. Model local đang smoke;
  bổ sung SentencePiece sau lỗi tokenizer. Full suite trước sửa dependency:
  390 pass, mypy 92 file đạt; chưa đánh dấu runtime/full ER hoàn tất.

- **Acceptance:** đúng ba model đã chốt trong ADR-0023; revision/config được khóa;
  kiểm output dimension/truncation/normalization embedding và biến đổi score
  reranker, device/dtype/batch/context bằng smoke. Preflight không in key;
  explicit live opt-in, timeout/retry có giới hạn; resume cùng input/config/order.
  Smoke đạt trước full, mọi failure còn lại chặn hoàn tất. Đánh dấu model thay
  thế nếu không dùng cấu hình paper, không dùng lexical score giả làm reranker.
- **Verify:** provider fake/schema/failure/resume tests; smoke/full report có
  coverage, request/failure counts, config/model/input hashes và chi phí nếu có.
- **Depends:** T61B, cho phép runtime và ngân sách. **Files:** adapter/config/CLI
  mỏng/tests/README, chia lát tối đa khoảng năm file.
- **Nguồn cần tạo lại theo T61A:** extraction độc lập trên Tree v1.1 cho toàn bộ
  1.513 node, có description/origin và raw mention endpoints; không seed canonical
  v4 hoặc dùng disposition COVERED_BY_EXISTING_ENTITY để bỏ mention. Batch được
  phép nhưng phải giữ source unit, ordinal và hash response cho mỗi node.

### T61D [x] — Review và xuất Graph/Mapping v5 độc lập

- **Tiến độ 12/09:** second-pass FPT review 508/508 batch, 0 failure. Override
  `codex-human-review-proxy` hash-bound: 21 `PROVISION` xác nhận từ Tree và 56
  relation có endpoint concept bị bác. Reviewed candidate: 3.001 entity/2.780
  relation, 772 ownership gap. REGULATES proxy sample 58/60 = 96,67%; hai false
  positive được correction publisher loại khỏi output, không nới ngưỡng. Live
  ownership đang chạy; chưa có isolate closure, final publication hoặc duyệt
  độc lập của người thực hiện.

- **Kết quả 13/09:** ownership 772/772 review, 1.475/1.475 provision có đúng
  một owner. Isolate 626/626 case; vòng relation độc lập 439/439, proxy bác thêm
  42 cạnh yếu. Final isolate áp 101 repair, 513 retrieval-only, 12 invalid/
  duplicate. `data/processed/clean-graph-v5.json` và mapping/redirect/canonical/
  unresolved/manifest v5 `PUBLISHED_CLEAN`, 3.001 entity/3.651 relation; publisher
  bỏ 2 REGULATES false positive đã biết. Graph quality `PASS`, publication repeat
  cùng hash; 355 test, Ruff, mypy 85 file đạt. Review vẫn là human-proxy của
  Codex, chưa phải duyệt ngữ nghĩa độc lập của người thực hiện. 12 nhãn isolate
  `INVALID_OR_DUPLICATE` là cảnh báo từ vòng isolate, không tự bác entity đã được
  duyệt ở vòng trước; cần phán quyết độc lập trước khi coi v5 là bản ngữ nghĩa cuối.

- **Acceptance:** relation endpoint có lineage hoặc được LLM trích xuất lại;
  không tự nhân bản/vá cạnh từ v4. Review hash-bound; giữ gate ngữ nghĩa,
  REGULATES, ownership, isolate disposition. Graph/mapping/redirect/unresolved/
  manifest v5 đồng bộ; output cũ bất biến; không đánh dấu APPROVED tự động.
- **Verify:** exact quote/node, canonical page resolution, redirect không cycle/
  dangling, endpoint/type hợp lệ, mapping union đúng; xuất lại cùng input phải
  cùng hash; thiếu review/failure/output xung đột phải fail closed.
- **Depends:** T61C và final review. **Files:** publisher/tests/config/README/layout.

### T61E [x] — Kiểm chứng bộ v5 và paired development

- **Acceptance:** báo rõ artifact thật và review status; query-time model/index/
  reranker matched không đổi ngoài binding graph/mapping/redirect v5. Không dùng
  held-out để tune g/top-k; không tự đổi v5 thành baseline hoặc đánh dấu R2.
- **Verify:** `uv run pytest packages/rag_engine/tests packages/eval_harness/tests -q --basetemp=tmp/graph-v5-tests -p no:cacheprovider`;
  `uv run ruff check packages/rag_engine packages/eval_harness`;
  `uv run mypy packages/rag_engine/src packages/eval_harness/src`;
  graph audit và paired development repeat với manifest đã khóa.
- **Depends:** T61D. **Files:** config/report/status/README, giữ report v4.2.
- **Kết quả 13/09:** config `hierarchical-v5-matched.yaml` chỉ đổi binding
  graph/mapping/redirect; Standard v1.1, Tree v1.1, index, top-k và trọng số
  matched giữ nguyên. Hai pilot v5 cho cùng signature. Trên 16 grounded dev,
  Recall@5 v5 = 0,7500, Standard = 0,7708, v4.2 matched = 1,0000; 5 ca hồi quy.
  Comparison `REVIEW_REQUIRED`: hoàn tất kiểm chứng, **không** phê duyệt chuyển
  R2 mặc định sang v5 hoặc dùng held-out để tune.

## Phạm vi đánh giá hiện hành — 07/09/2026

Người thực hiện đã chốt **chỉ Tầng 2 và Tầng 3** của framework mục 4/5, theo
ADR-0021 và Specification v0.18.0. Các thay đổi acceptance dưới đây hiện thực hóa
yêu cầu này; không phải phê duyệt R2/B1, không đánh dấu metric đã triển khai.

| Nhóm metric | Contract/gold | Scorer | Run cuối |
|---|---|---|---|
| Route Macro-F1, Slot micro-F1; route/slot/clarification diagnostics | T58A | T50B | T54 |
| Recall@5; MRR@5 và retrieval diagnostics | T58 | T50A | T52, T54 |
| Citation/Reasoning/Conclusion Accuracy; Strict Answer Success | T58, T59A | T50C | T52, T53, T54 |
| Verifier F1; FAR/FRR; independent Repair Success Rate | T60 | T50D | T54 |

Không tạo metric/gold dataset nghiên cứu cho Tầng 1 hoặc metric tổng Tầng 4.
T57/T38/T49 vẫn kiểm nguồn, artifact và hành vi sản phẩm. Thứ tự làm metric:
T58 → T58A → T59 → T50A–T50D; T57 mở authoring sau phê duyệt R2, T59A khóa judge
trước final run. T60 tạo verifier challenge sau B1. Xem mẫu số/công thức/edge case
trong framework mục 4/5/9/10 và kế hoạch metric ở đầu `tasks/plan.md`.

## Điều chỉnh sau review 06/09/2026

Bỏ 9B/T44 theo yêu cầu và ADR-0020; còn hai adapter, bốn condition Base/SFT.
Deadline **20/11/2026 bao gồm cả báo cáo**. Lịch tuần ở `plan.md` và các bổ sung
T57–T59, T50A, T55A–T55C là đề xuất lịch sử, được cập nhật phạm vi metric ở trên;
chi tiết lịch/ngân sách/gate vẫn cần xác nhận, chưa phải task đã triển khai
hay checkpoint được duyệt. Acceptance metric được cập nhật theo phạm vi 07/09
ở trên; các đề xuất lịch/nguồn lực còn lại không tự thành phê duyệt.

Thứ tự ưu tiên: T57/T58/T59 → benchmark sau phê duyệt R2 hiện hành; xen kẽ
T31/T32/T36/T37, T39–T41 và T55A. Không đợi B1 mới làm runtime trên dev.

## Sửa lỗi review 06/09/2026 — ưu tiên trước benchmark

### F01 [x] — Thứ tự nguồn và citation scope

- **Acceptance:** đoạn kết Khoản/Điều nằm sau con đúng nguồn; resolver của Điều
  khớp aggregate text/trang; giữ khả năng resolve node Khoản/Điểm chính xác.
- **Verify:** parser/source/ranking regression tests, đối chiếu Điều 44/3626.
- **Depends:** review đã được người dùng cho phép sửa.
- **Files:** schema, segmentation, retrieval content/sources và test tương ứng; chia
  hai lát parser rồi consumer.

### F02 [x] — Evidence matching chính xác

- **Acceptance:** không tự tính descendant là đủ bằng chứng cho ancestor; coverage
  aggregate có khai báo; acceptable evidence chỉ ảnh hưởng relevance/MRR.
- **Verify:** metric fixtures tính tay: sibling sai, aggregate chứa đúng clause,
  nhiều required, acceptable không thay thế required recall.
- **Depends:** F01; **Files:** eval metric callers/contracts và focused tests.

### F03 [x] — Khóa artifact thực thi và báo cáo

- **Acceptance:** path mismatch Graph/Mapping/redirect/Tree/Standard config bị
  chặn trước index/encoder; README dùng đúng config. Kiểm hash nội dung/index
  đầy đủ là phần bổ sung T57, không phải kết quả F03 đã chứng minh.
- **Verify:** test mismatch Graph/Mapping/redirect/Tree/Standard config, không mạng.
- **Depends:** none; **Files:** hierarchical_pilot, README và test.

### F04 [x] — Sửa chọn lọc relation sai

- **Acceptance:** ba cạnh bị bác có ID/lý do/hash nguồn; mapping không còn cạnh đã bác;
  không xóa entity chỉ vì isolate và không tạo quan hệ mới bằng suy đoán.
- **Verify:** publication regression, schema/endpoint/mapping/hash checks.
- **Depends:** F01; **Files:** publication patch API, tests và review decision artifact.

### F05 [x] — Xuất bản sửa lỗi và kiểm tra tích hợp

- **Acceptance:** giữ mọi bản cũ; Tree/Graph/Mapping mới đồng bộ; index/pilot mới
  được kiểm tra trước khi coi là baseline hiện hành; không tái sử dụng metric cũ.
- **Verify:** full pytest/Ruff/Mypy; artifact validation; index/pilot offline.
- **Depends:** F01–F04; **Files:** config, report/manifest, README/status.

### Checkpoint sửa lỗi

- [x] Năm lỗi có test hồi quy và verification: 313 tests, Ruff/Mypy, quality PASS;
  index 164 Điều và paired pilot mới đã chạy bằng config v4.2.
- [x] Ghi rõ giới hạn: chưa phải full PDF/human semantic audit hoặc gold evaluation.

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

- **Acceptance:** Standard/Hierarchical/General, verifier và nhánh QLoRA xuất hiện
  nhất quán; dependency graph không cycle. Phạm vi model nay là 2B/4B theo ADR-0020.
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

## Giai đoạn 3A — Cải thiện chất lượng Tree–Graph v4 (đã hoàn tất kỹ thuật)

Không bắt đầu các task dưới đây trước Checkpoint GQ0. Clean Tree không được sửa chỉ
để tăng connectivity; mọi thay đổi graph làm mất hiệu lực R2-v1 và phải khóa lại
R2-v2 trước khi biên soạn benchmark.

### T30A [x] — Quality audit tái lập cho Tree, Graph và mapping

- **Acceptance:** report phân biệt Tree orphan/isolate, Graph degree-0, semantic
  isolate khi bỏ structural edge, mapping dangling và alias collision; khóa input
  hash cùng baseline 1.513 Tree node/854 entity/869 relation.
- **Verify:** unit test fixture lỗi có chủ đích; CLI chạy hai lần cho cùng JSON/hash;
  test/lint/type-check package `rag_engine` đạt.
- **Depends:** T30 và phê duyệt Checkpoint GQ0.
- **Files:** quality-audit module, CLI wiring, tests và report schema/artifact.
- **Estimated scope:** M.

### T30B [x] — ADR và contract ontology/layer Graph v2

- **Acceptance:** ADR/spec khóa `REGULATES`, entity canonical redirect,
  `RETRIEVAL_ONLY` và provenance ảo `SUPPORTED_BY`; định nghĩa rõ cạnh nào được
  traversal và cạnh nào bị loại khỏi semantic metrics.
- **Verify:** schema/endpoint-direction tests được viết trước implementation; docs
  không mâu thuẫn ADR-0003/0007/0010/0012 và ghi rõ R2-v1 bị invalidated.
- **Depends:** T30A.
- **Files:** ADR mới, Specification, graph contract tests và task/status docs.
- **Estimated scope:** M.

### T30C [x] — Candidate entity-resolution và alias-collision review

- **Acceptance:** tạo candidate merge/keep/suppress-alias cho duplicate chính xác,
  near-duplicate và 248 phrase collision; LLM chỉ đề xuất, không tự publish và mỗi
  quyết định giữ evidence/canonical IDs nguồn.
- **Verify:** fake-provider/schema/coverage tests; full proposal phủ đúng candidate
  manifest, không gọi mạng trong unit test.
- **Depends:** T30B.
- **Files:** entity-resolution contracts/runner, prompt/config, tests và manifest.
- **Estimated scope:** M.

### T30D [x] — Publish canonical entity set và resolver-safe aliases

- **Acceptance:** chỉ merge entity thật sự đồng nghĩa vào một existing canonical
  ID, xuất redirect map và gộp evidence; alias mơ hồ không còn chọn một entity chỉ
  do thứ tự/entity ID.
- **Verify:** deterministic rebuild/hash; adversarial resolver tests cho năm/văn
  bản/điều-khoản và các cụm “học lực”, “GPA”, “chương trình đào tạo”.
- **Depends:** T30C.
- **Files:** canonical publisher/redirect model, resolver policy, tests và artifact.
- **Estimated scope:** M.

### Checkpoint GQ1 — Identity gate

- [x] Merge/keep/suppress-alias sample có evidence và lý do kiểm tra được.
- [x] Không merge quy định khác thế hệ chỉ vì tên gần giống.
- [x] Ba entity document cũ bị gán nhầm `PROVISION` được reject hoặc chuẩn hóa đúng.

### T30E [x] — LLM relation extraction v2 có `REGULATES`

- **Acceptance:** LLM sinh lại toàn bộ candidate thuộc sáu relation từ canonical
  entity set; `REGULATES` chỉ chấp nhận normative effect trực tiếp và evidence đủ
  dài; rule không tự tạo cạnh hay vá sáu `MAPPED_TO` thiếu.
- **Verify:** positive/negative policy tests, fake provider, live smoke opt-in rồi
  resumable full run 167/167 context khi cấu hình API hợp lệ.
- **Depends:** T30D.
- **Files:** relation schema/prompt/policy, runner config, tests và candidate report.
- **Estimated scope:** M.
- **Kết quả 2026-08-27:** live smoke v6 đạt 5/5; full report hoàn tất 167/167,
  0 failure sau checkpoint/retry. Retry runner cô lập lỗi request theo context để
  không chặn các failure phía sau, còn rate-limit vẫn dừng batch. Hợp nhất xác định
  1.192 occurrence thành 1.183 candidate duy nhất, gồm 621 `MAPPED_TO`, 91
  `DEFINED_IN`, 53 `REFERS_TO`, 5 `APPLIES_TO`, 2 `SUPERSEDES` và 411 `REGULATES`.
  Artifact có 0 self-loop, 0 dangling endpoint, 0 evidence sai/thiếu; toàn bộ vẫn
  là `LLM`/`UNREVIEWED` và phải qua T30F trước khi dùng cho retrieval.

### T30F [x] — Review gate và publish Clean Graph v2

- **Acceptance:** LLM vòng hai tạo proposal, reviewer proxy quyết định cuối; graph
  v2 không dangling/self-loop, mapping phủ 100%, mọi isolate được gán nguyên nhân
  `SEMANTIC_CONNECTED`/`RETRIEVAL_ONLY`/`MERGED`/`REJECTED`.
- **Verify:** precision review phân tầng `REGULATES` tối thiểu 95%; rebuild graph,
  mapping, unresolved, redirect và manifest giữ nguyên byte/hash.
- **Depends:** T30E.
- **Files:** review policy/overrides, graph builder, tests và processed artifacts.
- **Estimated scope:** M.
- **Kết quả 2026-08-27:** second-pass review hoàn tất 79/79 batch, 0 failure sau
  checkpoint/retry và phủ đúng 1.183 relation candidate. Reviewer proxy áp dụng 35
  override có evidence/lý do (6 `DEFINED_IN`, 1 `MAPPED_TO`, 28 `REGULATES`), giữ
  12 relation bị loại. Precision sample `REGULATES` phân tầng đạt 60/60 = 100%, vượt
  gate 95%. Clean Graph v2 có 839 entity, 1.171 relation (400 `REGULATES`), 0
  dangling/self-loop; mapping phủ 100%; participation gồm 514
  `SEMANTIC_CONNECTED`, 325 `RETRIEVAL_ONLY`, cùng 12 `MERGED` và 3 `REJECTED` từ
  identity gate. Audit PASS và rebuild giữ nguyên byte/hash của Tree, Graph,
  mapping, unresolved, manifest, canonical và redirect.

### Checkpoint GQ2 — Graph publication gate

- [x] Clean Tree vẫn đúng ba component, 0 orphan/cycle/isolate và hash chỉ đổi nếu
  có lỗi evidence được phê duyệt riêng.
- [x] Graph/mapping v2 không dangling; isolate semantic có classification rõ.
- [x] Không dùng `MENTIONED_IN`, co-occurrence hoặc similarity edge để làm đẹp số.

### T30F-R [x] — Closed-coverage repair và publish Clean Graph v3

- **Acceptance:** LLM xử lý toàn bộ provision thiếu ownership và concept full-isolate,
  trả đúng một disposition/target; không bịa endpoint; second-pass review trước khi
  chỉ cộng relation được duyệt vào Graph v2.
- **Verify:** 30/30 context, 0 failure; mỗi active `PROVISION` có đúng một
  `MAPPED_TO` cùng document; audit Graph/mapping/manifest v3 đạt `PASS`.
- **Depends:** T30F.
- **Files:** ADR-0014, relation repair config/report/candidate/review, Graph v3,
  mapping/disposition/unresolved/quality report và tests.
- **Kết quả 2026-08-27:** extraction đạt 30/30, gồm 10 `PROPOSED_RELATION`, 18
  `NO_VALID_RELATION`, 2 `ENTITY_REVIEW`. Review vòng hai duyệt 8/11 relation, bác
  3. Graph v3 có 839 entity/1.179 relation, ownership 624/624; full isolate giảm
  22→17, component hai node được nối vào giant component 822/839 (98,0%). Không
  thêm mention/co-occurrence/similarity edge và quality audit đạt `PASS`.

### T30G [x] — Traversal và entity resolver cho Graph v4 final

- **Acceptance:** traversal cho phép `REGULATES` với hop/node bound; seed
  `RETRIEVAL_ONLY` chỉ ánh xạ evidence Tree, không mở rộng qua cạnh cấu trúc; resolver
  ghi trace ambiguity thay vì tie-break âm thầm.
- **Verify:** adversarial tests cho collision, fan-out, direction và provenance;
  integration retrieval không nhận rejected/redirected endpoint.
- **Depends:** T30F.
- **Files:** traversal/resolver, config v2, integration tests và redirect loader.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** traversal v4 chỉ đi qua semantic relation đã duyệt,
  loại `MAPPED_TO` khỏi semantic expansion và không mở rộng seed
  `JUSTIFIED_RETRIEVAL_ONLY`. Resolver dùng redirect v4, ghi ambiguity trace và
  bổ sung heading rút gọn cho `PROVISION`; integration pilot không nhận endpoint
  rejected/redirected.

### T30H [x] — Trực quan hóa Graph nhiều lớp và quality report v3

- **Acceptance:** HTML bật/tắt semantic/structural/grounding layer, hiển thị
  `RETRIEVAL_ONLY` và redirect; report tách component/isolate/degree theo lớp và
  không tính `SUPPORTED_BY` vào semantic convergence.
- **Verify:** deterministic report tests và manual open/search ba ví dụ “Kiểm tra
  đánh giá bộ phận”, “kinh phí khoán chi”, “Phụ lục văn bằng”.
- **Depends:** T30F.
- **Files:** visualization module, CLI, tests và HTML/report artifact.
- **Estimated scope:** M.
- **Kết quả 2026-08-27:** HTML v3 chuyển được `FULL`/`SEMANTIC`/`GROUNDING`, hiển
  thị `RETRIEVAL_ONLY`, redirect, Tree node và cạnh ảo `PARENT_OF`/`SUPPORTED_BY`.
  Report lần lượt ghi Full `839 node/1.179 cạnh/17 isolate`, Semantic `839/555/320`
  và Grounding `2.352/3.713/0`; 2.534 cạnh ảo chỉ xuất hiện trong Grounding. Mở
  bằng Chrome headless không có console warning/error; ba cụm kiểm tra đều tìm
  thấy lần lượt 2/1/1 node.

### T30I [x] — Paired pilot và khóa kỹ thuật Checkpoint R2-v2

- **Acceptance:** so sánh Graph/Retrieval v1–v2 trên development set, báo relation
  contribution, Recall@5/MRR, regression và ambiguity; không đọc/tune bằng benchmark.
- **Verify:** hai lần chạy cùng input giữ result signature; review sample và lock
  manifest khóa Tree/Graph/mapping/redirect/config/implementation hash.
- **Depends:** T30G, T30H.
- **Files:** pilot runner/config, paired report, review note và R2-v2 lock.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** hai lần chạy Graph v4 final giữ result signature
  `66d102df…`; Hierarchical Recall@5 đạt `1,0000`, MRR `0,6406`, cứu 5 ca Standard
  bỏ lỡ và không có regression top-5. So với R2-v1, Recall@5 không đổi, không có
  case regression; MRR giảm `0,1010` đã được giải thích do catalog giàu hơn đưa
  thêm evidence hợp lệ lên trước required node. Lock v2 đã khóa toàn bộ artifact,
  config, implementation và review với trạng thái `READY_FOR_USER_APPROVAL`.

### T30J [x] — Contract và batch Entity Extraction v4

- **Acceptance:** hai pass `PROVISION`/`CONCEPT`; context chia theo target node nhỏ;
  mỗi target có đúng một closed disposition; không còn trần tám entity/Điều.
- **Verify:** test RED/GREEN cho split Điều dài, exact disposition coverage,
  evidence ngoài target/context và output bỏ sót target.
- **Depends:** T30H và phê duyệt ADR-0015.
- **Files:** ADR-0015, entity extraction/batch v4, config, CLI và tests.
- **Estimated scope:** M.

### T30K [x] — Live Entity Extraction v4 và canonical review

- **Trạng thái 28/08/2026:** full DeepSeek-V4-Flash đạt 406/406 sau retry/split
  repair; tạo 945 candidate và đủ 2.950 target-pass disposition. Semantic review
  duyệt 942 candidate, bác 3 candidate. Review disposition khóa đủ 20/20 ca còn
  mở: 11 `COVERED_BY_ENTITY`, 9 `NO_ENTITY_REQUIRED`, 0 `REEXTRACTION_REQUIRED`.
  Identity source cuối có 1.694 entity, giữ 823/839 entity v2 và retire 16 entity.
  Identity review đạt 241/241 case (235 case tái sử dụng an toàn, 6 live call),
  final review dùng 8 override để phá redirect cycle. Publisher xác định tạo
  `canonical-entities-v4.json` gồm 1.667 entity và `entity-redirects-v4.json`
  gồm 27 redirect; `unresolvedDispositionCount = 0`. T30K hoàn tất và T30L đã mở.

- **Acceptance:** DeepSeek smoke đạt trước full run; mọi context thành công hoặc
  retry rõ ràng; candidate `UNREVIEWED` qua identity/semantic review trước publish.
- **Verify:** exact target disposition coverage, evidence nguyên văn, hash/rebuild
  xác định và không còn target bị bỏ qua do output budget.
- **Depends:** T30J.
- **Files:** report/candidate/disposition, review/final canonical/redirect artifact.
- **Estimated scope:** M.

### T30L [x] — Relation v4 và full rebuild Clean Graph/Mapping v4

- **Kết quả 2026-08-30:** batch reference/workload-aware đạt 405/405, 0 failure;
  hợp nhất 2.406 candidate. Second-pass review duyệt 2.388 và bác 18 relation;
  precision sample phân tầng đạt 60/60 = 100%. Build xác định tạo 1.667 entity,
  2.388 relation trước repair; không dangling/self-loop và Graph/Mapping cùng
  canonical catalog v4.

- **Acceptance:** trích xuất/review lại sáu relation trên canonical entity v4;
  Graph v4 không dangling/self-loop; mapping v4 phủ 100% entity/relation.
- **Verify:** smoke/full/retry, second-pass review, precision sample tối thiểu 95%
  và deterministic build hash.
- **Depends:** T30K.
- **Files:** relation/review config và artifact, Graph/Mapping/manifest v4, tests.
- **Estimated scope:** M.

### T30M [x] — Selective isolate audit và publication gate v4

- **Acceptance:** mỗi full/semantic isolate thuộc đúng một disposition trong ADR-0015;
  repair chỉ dành cho `MISSING_ENTITY_ENDPOINT`/`MISSED_RELATION`;
  `unclassifiedIsolateCount = 0`.
- **Verify:** adversarial audit tests, quality report/visualization v4 và paired
  retrieval pilot so với Graph v3.
- **Depends:** T30L.
- **Files:** isolate audit/repair/review, quality/topology reports và R2 lock.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** audit phân loại đủ 399 case thành 178
  `MISSED_RELATION` và 221 `JUSTIFIED_RETRIEVAL_ONLY`, không còn case chưa phân
  loại hoặc thiếu endpoint. Repair relation và ownership review bổ sung 178 cạnh
  semantic cùng 10 `MAPPED_TO` đã duyệt. Graph final có 1.667 entity/2.576
  relation, mapping phủ 1.250/1.250 `PROVISION`, còn 7 full isolate đều có lý do
  retrieval-only; quality `PASS`, giant component đạt 99,58%.

### T30N [x] — Tái phân xử bảy full isolate và publish Graph v4.1

- **Acceptance:** cleanup plan phủ đúng 7/7 full isolate bằng `KEEP`, `MERGE`,
  `RETIRE_NOISE` hoặc `ADD_APPROVED_RELATION`; relation repair chỉ được publish sau
  LLM extraction và second-pass review; Graph/Mapping/redirect sinh đồng bộ.
- **Verify:** contract/hash tests, quality/topology/visualization v4.1, paired pilot hai
  lần và so sánh không regression với Graph v4.
- **Depends:** T30M và ADR-0017.
- **Files:** selective relation batch/review, cleanup plan/publisher, Graph/Mapping/
  redirect/manifest v4.1, report và retrieval config v4.1.
- **Estimated scope:** M.
- **Kết quả 2026-08-30:** LLM đề xuất 2 relation; second-pass review duyệt
  `REGULATES` cho “Tín chỉ không đạt” và bác `DEFINED_IN` cho “hình thức đào tạo”.
  Publication giữ 3 retrieval-only, gộp 1, retire 2 và thêm 1 relation. Graph v4.1 có
  1.664 entity/2.577 relation, 3 full isolate, 209 semantic isolate; quality `PASS`,
  giant component 99,82%. Hai pilot có cùng signature, Recall@5 `1,0000`, 0 regression.

### Checkpoint R2-v2 (lịch sử v4.1; bộ v4.2 cần T57)

- [x] Không regression không giải thích trên development set.
- [x] Relation/provenance trace có thể giải thích trước hội đồng.
- [ ] Phê duyệt bộ hiện hành trước T15–T18; không dùng lock lịch sử v4.1 cho v4.2.

### T56 [x] — Tổ chức lại `rag_engine` theo capability

- **Acceptance:** source/test được chia thành `providers`, `retrieval`, `graph` và
  `cli`; Graph v4/v4.1 là implementation canonical; không còn module/command entity
  v1 hoặc publisher v1–v3; public retrieval API và `edu-law-rag` entry point hoạt động.
- **Bất biến:** không sửa/xóa artifact trong `data/processed`; SHA-256 Clean Tree,
  Graph v4.1, mapping v4.1 và redirect v4.1 giữ nguyên.
- **Verify:** toàn bộ pytest, Ruff, mypy và CLI help; zero-reference module cũ; paired
  pilot giữ nguyên evidence/metric theo case, signature mới ổn định qua hai lần chạy,
  rồi cập nhật `implementationSha256` và `resultSignatureSha256` của R2-v2.
- **Depends:** T30N và ADR-0018.
- **Files:** `packages/rag_engine/`, consumer trong `eval_harness`, docs/tasks và R2 lock.

## Giai đoạn 3B — Biên soạn và khóa benchmark v1

### T15 [ ] — Benchmark batch direct

- **Acceptance:** 45 direct cases mục tiêu được đối chiếu canonical source và gán
  required/acceptable nodes; không thay retrieval/graph config đã khóa ở R2.
- **Verify:** batch validator và manual source review 100%.
- **Depends:** T58, T58A, T59, T57 (gồm phê duyệt R2 bộ hiện hành).
- **Files:** một JSONL batch, review note và validation report.

### T16 [ ] — Benchmark batch structural/temporal

- **Acceptance:** 40 structural + 15 applicability/temporal cases mục tiêu có
  route/evidence rubric; không thay retrieval/graph config đã khóa ở R2.
- **Verify:** batch validator và source review; không yêu cầu tài liệu ngoài corpus.
- **Depends:** T58, T58A, T59, T57 (gồm phê duyệt R2 bộ hiện hành).
- **Files:** tối đa một batch nhỏ mỗi phiên, review note/report.

### T17 [ ] — Benchmark batch citation/edge/general

- **Acceptance:** 30 evidence/citation, 10 clarification, 5 general và 5
  insufficient-evidence cases mục tiêu; không tune bằng output benchmark.
- **Verify:** behavior/citation rubric review; General cases không yêu cầu citation.
- **Depends:** T58, T58A, T59, T57 (gồm phê duyệt R2 bộ hiện hành).
- **Files:** chia batch nhỏ, mỗi phiên tối đa năm file.

### T18 [ ] — Merge, review và khóa benchmark v1

- **Acceptance:** khoảng 150 cases đúng sampling plan, không pending, có
  manifest/hash; test-only read-only policy và tham chiếu config hash đã khóa tại R2.
- **Gold gate:** 45/40/15/30/10/5/5 là primary strata loại trừ nhau, tổng 150;
  secondary tags được phép chồng lấn. 130 grounded + 20 behavior; toàn bộ case có
  người review nguồn/rubric và audit danh tính/thời điểm. LLM sinh chỉ candidate/
  silver; không gắn nhãn human review cho assistant/proxy. Tách 22 dev và SFT cả
  duplicate lẫn paraphrase; lưu provenance câu hỏi và phương pháp kiểm leakage.
- **Metric readiness:** 130 grounded có reference/quote/groups; 135 route labels
  (130 grounded + 5 general), semantic annotation đầy đủ có missing/empty state.
  Expected behavior chỉ chọn tập chấm/QA, không yêu cầu Behavior/E2E Accuracy.
  Verifier challenge T60 khóa riêng, không cộng vào số lượng 150.
- **Verify:** full validator, leakage check và review summary.
- **Depends:** T15–T17.
- **Files:** merged JSONL, manifest, review report và lock metadata.

### Checkpoint B1

- [ ] Benchmark v1 được khóa và tách khỏi development/SFT.
- [ ] Không final evaluation nào chạy trước checkpoint này.

## Giai đoạn 4 — Adaptive workflow

**Hoàn thành triển khai 2026-09-14:** T31–T38 đã có typed contract, các agent,
retrieval wiring, verifier hai tầng, bounded repair và fake-provider tests.
Runtime mặc định Standard v1.1/Graph v4.2; không đổi sang v5 và không chạy QLoRA.
FPT smoke đạt; route development report sau sửa parse/policy từng đạt 18/18
(Standard 12/12, Hierarchical 4/4, General 2/2; 4 case không có expected route
được bỏ qua). ADR-0026 đã thay policy cho câu không mốc nên report đó chỉ còn là
artifact lịch sử, chờ T58A rà lại nhãn; đây không phải benchmark held-out.
Semantic slot values trong trace là dự đoán LLM; T58A/T50B chấm độc lập sau.

### T31 [x] — LLM provider adapter và fake provider

- **Tiến độ 2026-09-14:** có async provider protocol, adapter đưa client đồng bộ
  ra worker thread, fake scripted response/lỗi, settings workflow tách khỏi model
  Graph và timeout/invalid-JSON error riêng. Model query-time tạm thời đã chọn
  `DeepSeek-V4-Flash` (ADR-0024); live smoke FPT 2026-09-14 đạt.
  Verification cuối ghi trong `docs/status/current.md`.

- **Acceptance:** settings validate key/base/model trước network; timeout/rate-limit/invalid output có typed error; log không secret.
- **Verify:** provider contract tests; live smoke opt-in riêng.
- **Depends:** T19.
- **Files:** provider protocol/adapter, settings và tests.
- **Nền tảng tái sử dụng:** FPT OpenAI-compatible adapter phục vụ T25–T26 đã đáp ứng
  validation/timeout/429/invalid-envelope bằng fake provider; T31 bổ sung async
  workflow adapter, fake và smoke riêng.

### T32 [x] — Workflow state và response unions

- **Acceptance:** typed state có question/context/route/evidence/answer/citations/verification/repair count; public union ổn định.
- **Verify:** schema/state transition tests và serialization round-trip.
- **Depends:** T31.
- **Files:** state model, public responses, tests và API contract doc.

### T33 [x] — Clarification Agent

- **Acceptance:** hỏi chủ thể/chương trình/văn bản/khóa/giai đoạn chỉ khi thông
  tin thiếu có thể đổi kết luận; không mặc định luôn hỏi năm. Khi hỏi không sinh
  final legal answer; có test cho cả ambiguity theo thời gian và không theo thời gian.
- **Eval trace:** xuất `clarificationRequired`, missing slots và semantic slot
  values theo closed schema T58A; không tự suy slot từ gold answer hoặc mặc định
  năm hiện tại. Nhãn không cần hỏi cũng được kiểm để phát hiện hỏi thừa.
- **Verify:** rule/structured-output tests trên development cases bằng fake provider.
- **Depends:** T14, T32.
- **Files:** clarification node, prompt/policy, tests và fixtures.

### T34 [x] — Routing Agent

- **Acceptance:** trả Standard/Hierarchical/General + confidence/reason; low-confidence in-scope fallback Hierarchical.
- **Eval contract:** trace đủ predicted route/normalized slots để T50B chấm;
  không thêm route mới hay dùng route gold/best-of-test để quyết định runtime.
- **Verify:** route confusion report trên development set; invalid output fallback tests.
- **Depends:** T30, T32, T33.
- **Files:** router node, prompt/policy/config và tests.

### T35 [x] — General LLM Agent

- **Acceptance:** không retrieval/context/citation; `GENERAL_KNOWLEDGE`, notice bắt buộc; provider errors có cấu trúc.
- **Verify:** tests chứng minh retriever không được gọi và citations luôn rỗng.
- **Depends:** T31, T34.
- **Files:** general node, response mapper, prompt và tests.

### T36 [x] — Grounded answer generator

- **Acceptance:** chỉ nhận evidence cuối; material claim gắn citation ID đúng
  Điều/Khoản/Điểm. Citation con của aggregate phải thuộc `coveredNodeIds` thực sự,
  resolve đúng quote/trang, không suy ra coverage từ prefix. Cấm instruction trong
  source điều khiển workflow; output truncated/invalid citation fail closed.
- **Verify:** fake-provider tests Standard/Hierarchical/comparative answer.
- **Depends:** T23, T29, T31.
- **Files:** generator node, prompt, schema và tests.

### T37 [x] — Citation/applicability verifier và repair policy

- **Acceptance:** kiểm support/existence/completeness/granularity/applicability;
  tách deterministic ID/coverage check khỏi semantic support judgment. Citation
  tồn tại nhưng không hỗ trợ claim phải bị phát hiện; repair một lần, lỗi còn lại
  thì abstain. Không báo deterministic PASS là entailment đã được chứng minh.
- **Eval trace:** giữ answer/context trước verifier, quyết định đầu tiên, repair
  eligibility/attempt và output sau repair; không overwrite output gốc. Gold
  validity và repair-success evaluation do T50D/T60 đối chiếu độc lập, không lấy
  verifier tự PASS làm nhãn chuẩn.
- **Verify:** adversarial citation tests, insufficient-evidence và repair-count tests.
- **Depends:** T36.
- **Files:** verifier, repair/abstention policy, tests và fixtures.

### T38 [x] — Compile và integration-test bounded workflow

- **Acceptance:** năm hành vi Standard/Hierarchical/General/Clarification/Abstention đi đúng edge; không loop quá limit.
- **Verify:** full fake-provider workflow suite và trace snapshot.
- **Depends:** T33–T37.
- **Files:** workflow compiler, service wiring, integration tests và fixture.

### Checkpoint A1

- [x] General không citation; in-scope thiếu evidence không qua General.
- [x] Workflow có typed trace, bounded loop và test xác định.

### T34A [x] — Sửa phân tích phạm vi quy chế và routing dự phòng hai retriever

- **Kết quả 16/09:** thêm question-scope deterministic, document-filtered retrieval,
  strategy `BOTH` + RRF/dedup/budget, và gate citation phủ mọi document trong
  multi-scope. UI trace hiển thị strategy. Smoke live: câu 2011 chỉ dẫn 2010;
  câu không mốc dẫn đủ 2010/2014/2022. Route development cũ không được tái dùng
  cho đến khi T58A rà nhãn theo ADR-0026.
- **Verification:** 529 pytest; Ruff, mypy 119 source, frontend unit/lint/typecheck/
  build và 12 Chromium E2E đều đạt. Còn cảnh báo deprecation FastAPI TestClient
  và cảnh báo pooling FastEmbed đã biết, không bị che.

- **Báo lỗi 16/09:** "tôi học năm 2011 thì điểm nào được học cải thiện?" bị hỏi
  chương trình/trường dù corpus đã khóa; câu không nêu thời gian bị ép hỏi khóa
  thay vì đối chiếu ba quy chế.
- **Acceptance:** mốc 2011 lịch sử chọn 2010 nhưng không tự biến năm học thành
  năm tuyển sinh; cohort/tuyển sinh rõ ràng dùng đúng văn bản; không có mốc và
  không chỉ đích danh văn bản thì lấy nguồn từ cả ba, trả lời có điều kiện.
  Chỉ hỏi sự kiện cá nhân thật sự bắt buộc; không yêu cầu người dùng cung cấp
  "quy định của trường" đã có trong corpus. Standard cho một văn bản/ngữ cảnh,
  Hierarchical cho liên văn bản/nhiều Điều; confidence thấp in-scope lấy cả
  Standard lẫn Hierarchical, hợp nhất evidence một lần trong ngân sách cố định,
  không có route thứ tư/General fallback. Nếu thiếu nguồn thì abstain.
- **Verify:** RED/GREEN cho lỗi 2011 và không mốc, tests scope/cohort/ngoại lệ,
  retrieval filter/dedup/budget/low confidence/General, fake-provider API test,
  full pytest/Ruff/mypy và browser E2E; live smoke FPT chỉ dùng khi cấu hình
  hợp lệ và người vận hành đã cho phép.
- **Depends:** T31–T38, T45–T49. **Files:** contract/policy, Clarification,
  Routing, retrieval/workflow, tests, ADR/spec/README/status.

### T34B [x] — Giảm latency live FPT cho câu tra cứu quy chế rõ ràng

- **Kết quả 16/09:** cùng câu hỏi có Clarification 0,00 s, Routing 0,00 s,
  retrieval 0,24 s, generation 107,92 s, verifier 25,67 s; tổng 133,83 s,
  `ANSWER`/`PASS`/3 citation. Baseline run trước sửa 285,49 s rồi HTTP 524;
  không xem hai run là A/B cố định vì FPT biến thiên. Evidence rút từ 5 Điều
  (~20,5 nghìn ký tự) còn 3 Khoản (~1,15 nghìn ký tự) đúng nguồn.
- **Bổ sung:** ngân sách 2.048 token chỉ cho tối đa 3 Khoản/2.000 ký tự,
  fallback 8.192 khi bị cắt cụt và cho repair; live runtime sau bổ sung
  21,87 s, `ANSWER`/`PASS`/3 citation. Đây là quan sát, không phải SLA FPT.
- **Verification đã chạy:** full suite cuối 539 pytest, Ruff
  rag_engine/query_api, mypy 93 source và `git diff --check` đạt; thêm một
  live run 24,12 s cho cùng câu với đáp án đối chiếu đúng nguồn. Live smoke
  không in credential/prompt trong báo cáo.

- **Acceptance:** đo latency theo state trên câu “điểm nào được học cải thiện?”;
  bỏ lượt FPT Clarification/Router khi policy đã xác định chắc, giữ fallback
  `BOTH` cho câu mơ hồ; chỉ thu hẹp evidence nguyên Điều khi Khoản khớp duy nhất
  và giữ coverage/citation verifier. Workflow dùng endpoint chat FPT được công
  bố, không đổi model hoặc Graph extraction.
- **Verify:** test RED/GREEN cho fast path, endpoint và evidence fallback; full
  pytest/Ruff/mypy; một live smoke đo từng state, không in credential/prompt.
- **Depends:** T34A, T36, T37. **Files:** provider, workflow, tests,
  ADR/spec/README/status.

### T34C [x] — Format grounded answer nhất quán, gọn và có citation gần claim

- **Acceptance:** renderer xác định cho `ANSWER` dùng nguyên văn claim đã được
  verifier kiểm; hiển thị citation ID gần từng claim, nhóm theo văn bản khi
  đối chiếu, không tạo căn cứ/ngày hiệu lực mới. Không ép mục tính toán rỗng,
  không đổi `GENERAL_ANSWER`/Clarification/Abstention hoặc public API shape.
- **Verify:** test RED/GREEN cho một/nhiều văn bản, citation order, không thêm
  nội dung pháp lý; workflow/API regression và web hiển thị text có xuống dòng.
- **Depends:** T34B, T36–T38. **Files:** answer renderer, engine, tests, README.
- **Kết quả 16/09:** renderer sau verifier `PASS` giữ nguyên claim, thêm mục
  kết luận/phân tích hoặc theo quy chế và `[E#]` sát claim; `Tính toán` chỉ khi
  có phép tính. API response union/SSE không đổi; web đã có
  `white-space: pre-wrap`. Test fake-provider và Query API nằm trong 558 pytest
  toàn repo.

### T34D [x] — Kiểm phép tính tín chỉ/GPA trước semantic verifier

- **Acceptance:** phép tính hiện biểu thức và kết quả kiểm bằng số học xác định;
  từ chối kết quả sai, phép chia 0, expression không an toàn, số đầu vào bịa;
  làm tròn chỉ khi thể hiện rõ và phải khớp quy tắc nguồn ở tầng semantic.
  Thiếu phép tính ở câu yêu cầu tính với đủ dữ liệu được repair tối đa một lần;
  không tự coi số đã đăng ký là số tích lũy.
- **Verify:** RED/GREEN cho tín chỉ còn thiếu, GPA có trọng số, tỷ lệ, làm tròn,
  sai phép tính/thiếu dữ kiện/injection; full pytest/Ruff/mypy và live smoke
  opt-in. Kiểm thủ công ít nhất một đáp án với PDF canonical.
- **Depends:** T34C, T37. **Files:** arithmetic validator, generator/verifier,
  tests, ADR/spec/status.
- **Kết quả 16/09:** số học exact `Fraction`/`Decimal`, biểu thức AST allowlist,
  check input/citation, kết quả/làm tròn/kết luận, chặn chia 0 và biểu thức lạ.
  Test RED/GREEN cho tín chỉ, GPA, tỷ lệ, rounding và repair; full suite 558
  passed (1 Starlette deprecation warning), Ruff `packages` và mypy 95 source
  passed. Live FPT: câu cải thiện 19,61 s `ANSWER`/3 citation, câu thiếu tín chỉ
  47,98 s `ANSWER`/1 citation, nêu `128 - 92 = 36`. Đã xem trang PDF canonical
  20 của 3626/2022 cho ý D/D+; không coi hai smoke là benchmark hoặc chứng minh
  mọi công thức/tín chỉ được áp dụng đúng.

### T34E [x] — Không nhầm GPA thập phân với năm trong kiểm phép tính

- **Acceptance:** câu có GPA `3,68/4,00` hoặc `3.68/4.00` không phát sinh
  `ValueError`/`INTERNAL_ERROR`; chỉ token bốn chữ số nguyên trong khoảng năm
  mới được loại khỏi dữ kiện số học. Không thay policy quy chế/tín chỉ.
- **Verify:** test RED/GREEN cho hai cách viết GPA và `QH-2022`; workflow/API
  regression, full pytest/Ruff/mypy, rồi thử lại câu của người dùng qua runtime.
- **Depends:** T34D. **Files:** arithmetic validator, regression test, status.
- **Kết quả 17/09:** test RED tái hiện `ValueError` với cả `3,68/4,00`
  và `3.68/4.00`; chỉ token bốn chữ số ASCII mới được thử parse thành năm.
  Focused 35 passed; full pytest 561 passed (1 Starlette deprecation warning),
  Ruff `packages` và mypy 95 source passed.
  Runtime FPT mới trên nguyên văn câu hỏi báo `ANSWER` sau 161,03 s, first issue
  `CALCULATION_MISSING`, final issues rỗng; không còn exception. API đang chạy
  trước bản vá phải được khởi động lại để nạp code mới.

### T34F [x] — Tránh abstain sai ở câu QH-2022 nhiều vế tốt nghiệp

- **Lỗi:** `QH-2022` có dấu gạch nối không được phân tích thành khóa, retrieval
  mở sang ba văn bản; ngay cả khi lọc 2022, top-5 nguyên câu thiếu Điều 47.
  Verifier số học cũng từng từ chối hằng số 100 khi quy tắc phần trăm chỉ nằm
  trong nguồn; semantic verifier từng chấp nhận dẫn nhầm Điểm d thay Điểm đ.
- **Acceptance:** giới hạn đúng 3626/2022, truy xuất các vế hỏi trong ngân sách
  evidence 5, giữ Điều 46–47; tính ngưỡng phần trăm chính xác, không nới lỏng
  phép tính sai; generator nhận ánh xạ node–đoạn trích, verifier kiểm đoạn trích
  được dẫn và repair tối đa một lần. Câu thật phải trả lời đủ ba ý, citation
  đúng Điểm đ/Khoản 10/Khoản 5 và 7, không dùng gold ở runtime.
- **Verify:** RED/GREEN scope, multi-question, percentage, citation-point;
  workflow/API regression, full pytest, Ruff, mypy và live FPT smoke đối chiếu
  PDF scan canonical trang 48–50. Không sửa gold dataset.
- **Depends:** T34A–E, T36–T38. **Files:** workflow analysis/retrieval,
  arithmetic, generator/verifier, tests, README/status.
- **Kết quả 17/09:** test RED/GREEN cho bốn lỗi; full pytest 567 passed
  (1 Starlette deprecation warning), Ruff rag_engine/query_api và mypy 95
  source passed. Live API trên nguyên văn câu hỏi trả `ANSWER`/`PASS`, 4
  citation đúng Điều 46(1)(đ), Điều 47(10), (5)(a), (7); không repair.
  Kiểm PDF scan canonical trang 48–50. Đây là smoke đơn, không phải kết quả
  benchmark đã khóa.

### T34G [x] — Tổng quát hóa T34F, kiểm overfit ngoài ca báo lỗi

- **Acceptance:** prompt không chứa số ví dụ 120/5/6; công thức phần trăm dùng
  biến và chỉ lấy số có căn cứ. Facet retrieval xử lý câu nhiều ý theo `?`, `;`
  hoặc danh sách đánh số, giữ full query, giới hạn số lượt và `topK`; phạm vi
  nhiều văn bản vẫn giữ document coverage. Không có nhánh đáp án/Điều được
  hard-code; câu một ý không phát sinh retrieval thừa.
- **Verify:** test RED/GREEN cho cách diễn đạt và chủ đề khác tốt nghiệp, nhiều
  tổng/ngưỡng phần trăm, một/nhiều quy chế và biên số thập phân; full pytest,
  Ruff, mypy; smoke ngoài câu đã dùng để sửa nếu cấu hình live hợp lệ.
- **Depends:** T34F. **Files:** workflow retrieval/generator, tests, README,
  status; không sửa gold dataset.
- **Kết quả 17/09:** prompt bỏ ví dụ 120/5 cố định; facet retrieval có guard
  cho câu kể và giới hạn bốn vế, hỗ trợ một/nhiều quy chế và giữ phủ document
  trong top-5. RED/GREEN theo ca 2014, so sánh 2010/2022, số học nhiều ngưỡng;
  full pytest 575 passed, Ruff/mypy đạt. Smoke FPT câu QH-2014 khác ca gốc
  trả `ANSWER`/`PASS` từ 5115/2014; chưa phải benchmark hoặc rà PDF độc lập.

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

- **Acceptance:** khóa exact model ID/revision/license/tokenizer/chat template
  cho 2B/4B; đo memory/time/loss 2B và kiểm khả thi load/train-step 4B. Chốt
  sequence/batch/LoRA/config; export environment/run manifest. Dự kiến trước 27/09;
  thiếu compute/checkpoint thì báo quyết định, không âm thầm đổi model.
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

### T44 [CANCELLED] — QLoRA 9B đã bỏ khỏi phạm vi

- **Lý do:** yêu cầu người thực hiện 06/09/2026, ADR-0020.
- Không triển khai, không tính task hoàn thành và không còn consumer phụ thuộc.

### Checkpoint M1

- [ ] Hai adapter 2B/4B có checksum/run manifest và không nằm trong Git.
- [ ] Bốn điều kiện Base/SFT sẵn sàng fixed-context generation.

## Giai đoạn 6 — API và web demo

**Hoàn thành demo local 2026-09-14:** T45–T49 đã có Query API health/answers/source/SSE,
Next.js client/chat/citation/source/trace, API tests và 12 browser E2E (9 fixture
UI + 1 full-stack với fake provider + citation race + mobile). Smoke FPT thật qua
Query API local đạt; một câu hỏi khác fail closed `PROVIDER_OUTPUT_ERROR` khi
model không trả cấu trúc grounded hợp lệ. Demo chỉ bind loopback, chưa có
auth/rate limit để public Internet; không coi smoke là kiểm đúng pháp lý.

### T45 [x] — API startup, health và error envelope

- **Acceptance:** startup validate dataset/index/provider; health không lộ secret; public errors ổn định.
- **Verify:** API tests READY/NOT_READY và invalid config.
- **Depends:** T32, T38.
- **Files:** app main, core config/errors, tests.

### T46 [x] — Answers và source endpoints

- **Acceptance:** `/answers` dùng workflow; source endpoint allowlist node/document, chống arbitrary path.
- **Verify:** API contract tests cho năm response type và path traversal.
- **Depends:** T23, T38, T45.
- **Files:** routes/schemas/service wiring và tests.

### T47 [x] — SSE answer-stream endpoint

- **Triển khai:** đã giữ SSE trong mốc demo; `delta` xuất đáp án hoàn chỉnh sau
  verifier, không tuyên bố token streaming.
- **Acceptance:** status/clarification/route/citations/delta/done/error event có schema; stream kết thúc đúng.
- **Verify:** SSE tests cho answer, clarification, provider error và disconnect.
- **Depends:** T46.
- **Files:** SSE route/events, workflow adapter và tests.

### T48 [x] — Typed web client và chat states

- **Acceptance:** parse response union; render grounded/general/clarification/
  abstention/error; General notice rõ. SSE là lát bổ sung khi T47 được làm.
- **Verify:** frontend unit tests và production build.
- **Depends:** T46; tích hợp SSE phụ thuộc T47 nếu giữ trong milestone demo.
- **Files:** chia subtask client/types/state/components, mỗi phiên tối đa năm file.

### T49 [x] — Citation/source/trace UI và browser E2E

- **Acceptance:** citation card/source panel/route trace; keyboard/focus; chín kịch bản core chạy Chromium.
- **Verify:** Playwright E2E bằng fake provider; live-provider smoke opt-in.
- **Depends:** T48.
- **Files:** chia subtask UI/E2E nhỏ khi thực hiện.

### Checkpoint P1

- [x] Browser demo chạy Standard, Hierarchical, General, Clarification, Abstention.
- [x] Không lộ chain-of-thought, raw prompt, API key hoặc filesystem path.

## Giai đoạn 7 — Đánh giá và bảo vệ

### T50 [ ] — Metric/report harness

- **Acceptance:** nối bốn scorer T50A–T50D vào runtime; từng component có eligible
  IDs, condition/stage, denominator và completed/failed/N/A status. Không có metric
  Tầng 1/4; report tách bộ 150 câu, grounded subset và verifier challenge. Không
  dùng cùng cột cho PRE_VERIFIER/POST_VERIFIER hoặc ghi judge failure thành N/A.
- **Verify:** fake-provider integration trên dev, missing condition/stage/failure
  và paired-ID tests; deterministic report smoke. Chạy
  `uv run pytest packages/eval_harness/tests -q`; cập nhật README với CLI thật khi có.
- **Depends:** T50A, T50B, T50C, T50D, T59A, T18, T38.
- **Files:** runner/report wiring, manifest schema, tests và package README;
  tối đa khoảng năm file/lát, không viết lại logic scorer trong CLI.

### T51 [ ] — Tạo fixed evidence contexts

- **Acceptance:** mỗi model condition dùng cùng evidence per case; context hash/ordering/version cố định; leakage check đạt.
- **Protocol:** chỉ grounded subset, phương pháp chọn context được chốt T59;
  không chọn evidence khác theo từng model hoặc chọn từ output test tốt nhất.
- **Verify:** context validator và equality assertions giữa bốn conditions.
- **Depends:** T18, T22, T29.
- **Files:** context builder, manifest, tests và output report.

### T52 [ ] — Thí nghiệm A B1/B2/B3/Ours

- **Acceptance:** tuân protocol được chốt T59; B1 dense-only, B2 dense+lexical,
  B3 Entity Graph-guided không Tree/router và Ours adaptive routed trên cùng
  câu hỏi/corpus/content cấp Điều. Giữ generator/prompt, decoding, evidence budget
  và judge cố định; khóa seed/fusion/graph hop/dedup/rerank/evidence selector trước
  test. Báo theo nhóm và paired errors; không quy delta pipeline cho riêng Graph.
- **Metric:** B1/B2/B3/Ours trên cùng 130 grounded IDs: Recall@5/MRR@5, ba Answer Accuracy
  và Strict Answer Success, cùng output stage. Context Precision@5 cần đủ relevance
  labels; UNJUDGED không tự tính sai. Báo failure/denominator và paired delta/CI.
- **Verify:** run manifest/hash, rerun sample và manual audit.
- **Depends:** T30, T50.
- **Files:** experiment config, runner invocation/report và analysis note.

### T53 [ ] — Thí nghiệm B Qwen Base vs SFT

- **Acceptance:** sinh/chấm đủ bốn condition trên fixed grounded contexts;
  Citation/Reasoning/Conclusion Accuracy và Strict Answer Success trước repair.
  Latency/throughput/compute là metadata phụ, không thêm bộ metric ngoài Tầng 3.
- **Verify:** completeness validator, artifact hash và sample human review.
- **Depends:** T42, T43, T50, T51.
- **Files:** model experiment config, generation/eval report và analysis note.

### T54 [ ] — Thí nghiệm C component Tầng 2/3 của Ours và verifier

- **Acceptance:** Ours báo route/slot/clarification trên eligible subsets; retrieval
  và ba answer score trước/sau verifier trên cùng grounded IDs với A. Challenge
  T60 báo Verifier F1, FAR/FRR và independent Repair Success Rate; không có Behavior
  Accuracy, Abstention Accuracy hoặc End-to-End Success Rate.
- **Verify:** run/condition/stage/hash completeness, không lọc case theo actual
  output; kiểm nhãn độc lập verifier, paired B1/B2/B3/Ours và question-family CI.
  Human audit stratified, ghi riêng random sample và failure-targeted review.
- **Depends:** T38, T50, T52, T60.
- **Phạm vi:** đánh giá backend không chờ UI; T49 vẫn bắt buộc cho P1/T55.
- **Files:** component experiment config/report, run manifest và analysis note.

### T55 [ ] — Tái lập, khóa luận và diễn tập bảo vệ

- **Acceptance:** report hợp nhất truy vết hash; giới hạn/kết quả âm ghi trung thực; clean-machine guide và demo fallback hoàn tất.
- **Verify:** full test/lint/type/build/E2E, secret scan, reproduction rehearsal và defense rehearsal.
- **Depends:** T52–T54, T49, T55C.
- **Files:** reproduction guide, thesis result notes, final manifest và demo checklist.

### Checkpoint E1 — Hoàn tất

- [ ] A/B/C có metric Tầng 2/3, artifact/hash, denominator/status và phân tích lỗi.
- [ ] Repo không track secret/cache/checkpoint/model artifact lớn.
- [ ] Prototype và tài liệu sẵn sàng bảo vệ.

## Bổ sung evaluation — phạm vi hai tầng đã chốt, implementation/gate còn mở

### T57 [ ] — Gate kỹ thuật nguồn/artifact và khóa/phê duyệt R2 hiện hành

- **Acceptance:** hai lát: checklist lỗi nguồn/provenance rồi freeze. Giữ gate
  hiện có; đối chiếu regression source order/Điều 44, canonical page mapping,
  ba DEFINED_IN đã bác, mapping/redirect và finding còn mở. Ghi source/quote/page/
  reviewer/disposition; lỗi làm đổi nghĩa/citation phải xử lý và kiểm lại.
  Không lập bộ gold hay tính accuracy/precision/F1 riêng cho Data/Tree/Graph.
  Các cỡ mẫu 12 trang/30 node/60 relation từng đề xuất không còn là deliverable
  nghiên cứu bắt buộc; audit mở rộng theo rủi ro nếu phát hiện lỗi. Không bỏ source
  review gold QA hoặc giả assistant/LLM review là human review.
- **Freeze:** khóa Tree v1.1/Graph v4.2/mapping/redirect/config/code/dev và index
  fingerprint; kiểm hash nội dung trước mở index/encoder. Hai dev run cùng signature;
  người thực hiện phê duyệt bộ mới. Không ghi đè r2-lock-v2 lịch sử.
- **Verify:** mẫu audit có thể tái kiểm từ canonical PDF; test sửa byte cùng đường
  dẫn, đổi tree/index fingerprint, mismatch mapping/config đều fail trước resource
  load; quality check, paired pilot và manifest hash validator. Chạy unit tests
  `uv run pytest packages/eval_harness/tests packages/rag_engine/tests -q`.
- **Depends:** F05, T59 cho bước freeze/phê duyệt; audit nguồn được bắt đầu trước
  T59. **Files:** audit report/review, lock validator/tests, new lock;
  chia mỗi lát tối đa khoảng năm file. Không live LLM nếu chưa được phép.

### T58 [ ] — Gold QA schema, evidence alternatives và migration contract

- **Acceptance:** bổ sung reference answer, structured user context, exact source
  quote/node/page, expected behavior và review status/provenance; formalize nhóm
  evidence requirement groups `anyOf` phương án, mỗi phương án `allOf` node IDs;
  không cho một acceptable node thay mọi required group. Khóa trường expected
  behavior để chọn tập chấm, không tạo Behavior Score.
  Behavior-only case không bị ép có đáp án pháp lý. Giữ đọc được dev v1; không tự
  điền gold thiếu bằng suy đoán hoặc gán review approved cho bản migrate.
- **Verify:** schema/validator tests cho thiếu reference/quote, quote sai node,
  nguồn text support bị dùng thay scan, alternate evidence nhiều ý và case behavior;
  fixtures tính tay, legacy round-trip; `uv run pytest packages/eval_harness/tests -q`.
- **Depends:** T13, F02. **Files:** eval contracts/validators/tests/schema docs;
  acceptance T13 đã hoàn thành là lịch sử, không đồng nghĩa gold QA contract đã có.

### T58A [ ] — Gold semantic labels và closed slot contract

- **Acceptance:** expected route/rationale theo policy; slot allowlist/value
  normalization và annotation status (missing khác chưa gán nhãn); gold
  `clarificationRequired`/`missingSlotNames`. Label chỉ từ question/user context,
  không dùng answer gold hoặc route thắng thực nghiệm. Không thêm NER mở.
- **Verify:** valid/invalid fixture, năm văn bản khác năm tuyển sinh, alias,
  slot gold rỗng/unknown, bịa slot, clarification/abstention không forced route;
  `uv run pytest packages/eval_harness/tests -q`. Legacy dev giữ đọc được;
  nhãn mới chưa review không tự approved.
- **Depends:** T58, T14. **Files:** semantic contract/validator, dev annotation
  fixtures, tests và schema doc; mẫu test cuối được gán trong T15–T18.

### T59 [ ] — Khóa protocol Tầng 2/3 và rubric trước authoring

- [x] Lát reranker 08/09/2026 (ADR-0022): giữ Standard disabled, thêm Hierarchical
  matched weight 0; pilot control/matched và repeat không có Recall regression,
  repeat giữ signature; 316 tests/Ruff/mypy đạt. Chưa hoàn tất protocol hoặc R2.
- **Acceptance:** A=B1/B2/B3/Ours retrieval+answer; B=bốn Base/SFT condition; C=Ours semantic/
  retrieval/answer + verifier challenge. Chỉ metric Tầng 2/3; S0/H1 tùy chọn phải
  pre-register. Chốt reranker theo spec hoặc ADR full-pipeline contrast trên dev,
  không tự thay baseline đã khóa hoặc quy hiệu quả riêng graph từ whole-pipeline.
- **Protocol:** khóa eligibility/denominator, route policy, slot normalization,
  group recall, relevance labels/P@5, answer stage/repair, failure/N/A policy,
  TP/FP/FN/TN, question-family split/CI và judge rubric. Ước tính số API calls,
  cỡ challenge/calibration/audit và giờ review; xác nhận nguồn lực trước final run.
  Không chọn threshold/metric/subset sau khi thấy test score. Calibration là T59A.
- **Verify:** bảng RQ→experiment→metric→gold→denominator→task/artifact; fixture tính
  tay cho mỗi công thức/edge case; protocol được review trước T15, sample/config
  hash trước run. Không có deliverable nghiên cứu Tầng 1/4 trong checklist.
- **Depends:** T58, T58A. **Files:** spec/framework/protocol/rubric và review note;
  đồng bộ tài liệu lượt này chưa hoàn tất task khóa cấu hình/nhãn/protocol.

### T50A [ ] — Scorer retrieval trên development fixtures

- [x] Lát 18/09: contract/scorer thuần theo requirement group + fixture tính tay;
  giữ report legacy ID-recall riêng và chưa chạy benchmark test.

- **Acceptance:** group Recall@5, MRR@5, fixed-slot Context Precision@5, optional
  document coverage/latency; exact ID/explicit coverage trong context cuối, không
  prefix. Scorer thuần, report version khác legacy ID-recall nếu groups thay nghĩa.
- **Verify:** `{A} OR {B,C}` + `{D}`, sibling sai, aggregate/truncated coverage,
  duplicate units, <5 hits, UNJUDGED relevance, zero hits, no required groups/N/A;
  fixtures tính tay, `uv run pytest packages/eval_harness/tests -q`, không mạng.
- **Depends:** T58, T59. **Files:** retrieval scorer/report fields/tests/README;
  T50 chỉ wiring, không copy logic metric vào CLI.

### T50B [ ] — Scorer route, slot và clarification

- **Acceptance:** route Accuracy/Macro-F1/confusion/support trên fixed eligible
  set; Slot micro-P/R/F1/Exact Match; clarification P/R/F1 trên gold yes/no. Missing
  prediction không bị loại case; thiếu gold class thì macro-3 N/A, không đổi macro-2.
- **Verify:** fixtures tính tay cho lệch class, no-route/error, không predict một
  lớp, slot wrong value = FP+FN, hallucination trên gold rỗng, missing annotation;
  `uv run pytest packages/eval_harness/tests -q`, fake output, không mạng.
- **Depends:** T58A, T59. **Files:** semantic scoring/report/tests/README; không
  triển khai thêm router/NER trong eval package.

### T50C [ ] — Structured answer judge và aggregation ba score

- [x] Lát 18/09: contract/adapter FPT DeepSeek-V4-Flash `temperature=0`, scorer
  pointwise + aggregation, fake-provider tests; không gọi live/chấm gold test.

- **Acceptance:** pointwise/blinded input question/context/reference/gold/actual
  evidence/answer/citations; ba score 0/1 + reason/error, deterministic invalid
  citation buộc C=0. Tách pre/post verifier; N/A theo expected behavior, non-answer
  trên expected grounded = 0. Mọi judge call/retry gửi `temperature = 0` và lưu
  decoding config trong run manifest. Judge failure khác N/A, retry giới hạn rồi incomplete.
- **Verify:** fake-provider/schema tests, C/R/K độc lập khi hợp lý, đúng đáp án sai
  citation, thiếu điều kiện, short direct answer, missing/error, không lộ model/
  condition, injection trong source; `uv run pytest packages/eval_harness/tests -q`.
- **Depends:** T58, T59, T31. **Files:** chia lát judge contract/adapter rồi
  aggregation/tests, mỗi lát tối đa khoảng năm file. Live calibration ở T59A opt-in.

### T50D [ ] — Scorer verifier và repair độc lập

- **Acceptance:** positive=invalid answer; P/R/F1, FAR=FN/(TP+FN), FRR=FP/(TN+FP).
  Repair denominator là gold invalid+eligible đã khóa, không chỉ các case verifier
  chọn sửa; PASS của verifier không là gold success. Lưu eligible/attempted/success,
  failure và family ID; mẫu số rỗng N/A, invalid decision không giả tính TP.
- **Verify:** fixture tính tay cả bốn ô confusion, zero predicted positive,
  no-trigger repair, failed/successful repair, unrepairable→abstain, timeout/error;
  `uv run pytest packages/eval_harness/tests -q`. Không gọi verifier thật trong unit test.
- **Depends:** T58, T59. **Files:** verifier evaluation contracts/scorer/tests/doc;
  gold fixture cuối ở T60, runtime verifier là T37.

### T59A [ ] — Human calibration và khóa judge trước final evaluation

- **Acceptance:** tối thiểu 20 dev outputs đúng/sai/mixed có human C/R/K labels,
  phủ từng score 0/1; chấm mù tên condition, agreement/kappa và confusion riêng
  từng trục. Đối chiếu validity/repair labels độc lập với verifier. Review
  disagreement, ghi tiêu chí chấp nhận, khóa judge/model revision/prompt/decoding.
- **Verify:** calibration report có gold/output/config hashes, reviewer/status,
  kappa undefined N/A, không rò test; nguồn/family dev khác T60. Chốt sampler ít
  nhất 30 final output audit và ngân sách lỗi nghiêm trọng/invalid judge output;
  không tự gọi live LLM nếu chưa được cho phép. Chưa đạt thì giữ gate pending.
- **Depends:** T50C, T50D, T14. **Files:** dev output/labels, calibration config/
  report/review note; code scorer không tune từ benchmark test.

### T60 [ ] — Held-out verifier challenge, không phải benchmark Tầng 1/4

- **Acceptance:** đề xuất 20 base question families từ grounded test đã khóa,
  mỗi family một valid và một invalid answer = 40 fixture. Phủ các lỗi mục 5.2
  framework; reviewer gán validity, mutation, evidence sufficiency/repair eligibility
  từ canonical source, không dùng verifier dự đoán làm gold. Khóa manifest riêng.
- **Verify:** 20/20 valid/invalid nếu giữ cỡ mẫu; source/quote, mutation thực sự
  làm answer sai, no dev-family leakage, review completeness và deterministic
  fixture validation. Lưu family để paired/grouped CI; báo đây là challenge có
  chọn mẫu, không suy tỷ lệ lỗi tự nhiên. Không sửa 150 QA records để vừa fixture.
- **Depends:** T18, T58, T59. **Files:** fixture JSONL/manifest, review note,
  validator/tests (logic public trong eval package), tối đa khoảng năm file/lát.

### T55A [ ] — Viết đề cương và các chương nền song song triển khai

- **Acceptance:** bắt đầu 07/09; đề cương/RQ/related work/data/methods có bản nháp;
  chương phương pháp trước 11/10, chương 1–3 và bảng kết quả trống trước 25/10.
  Dùng số liệu hiện hành và trích nguồn; không viết kết luận thực nghiệm trước run.
- **Verify:** checklist chương, reference/source check, giảng viên xem đề cương.
- **Depends:** T01, T13. **Files:** bản thảo báo cáo và bibliography theo mẫu trường
  do người thực hiện cung cấp; không tự tạo thư mục placeholder.

### T55B [ ] — Bản báo cáo đầy đủ trước/hết 08/11

- **Acceptance:** kết quả A/B/C, bảng số liệu, phân tích lỗi/giới hạn, kết luận;
  gửi người thực hiện bản hoàn chỉnh để chuyển giảng viên, không tự gửi bên ngoài.
- **Verify:** mọi con số truy được run/hash; không lẫn development/gold, historical/
  current hoặc LLM/human review; kiểm format theo mẫu trường.
- **Depends:** T55A, T52–T54. **Files:** bản thảo và bảng/hình được kiểm chứng.

### T55C [ ] — Phản hồi, sửa báo cáo và chốt bản nộp

- **Acceptance:** đề nghị lịch phản hồi 09–13/11; xử lý review log, chốt bản cuối
  19/11 để nộp 20/11. Lịch giảng viên là dependency ngoài, chưa được xác nhận.
- **Verify:** review checklist, citation/bibliography/format, artifact/report consistency;
  kiểm bản nộp đúng quy cách. Không tự sửa số liệu để khớp giả thuyết.
- **Depends:** T55B và phản hồi/định hướng của giảng viên qua người thực hiện.
- **Files:** bản cuối và review log; không tự gửi/nộp thay người thực hiện.

### T71 [x] — Thống nhất embedding cho runtime và baseline

- **Acceptance:** mọi thành phần vốn có dense embedding dùng
  `bqbbao6/vietnamese-legal-embedding` cùng revision, 768 chiều, normalization và
  prefix E5; KG-RAG thuần graph không bị thêm dense retrieval.
- **Kết quả 25/09:** tạo `standard-v1-2`, dựng 164 point; Standard baseline dựng
  512 vector trên nguyên tập chunk khóa `eb4da80a…`, Hybrid dựng lại BM25; Graph v5
  model smoke đạt. Cache/index đang hoạt động của model cũ đã xóa sau khi bản mới
  qua smoke. Paired development lặp hai lần cùng signature `7b7a39ee…`, Recall@5
  Standard/Hierarchical = `0,7917/1,0000`. Artifact lịch sử giữ provenance.
- **Verify:** focused tests, Ruff/mypy, model smoke thật, Standard/Hybrid retrieval
  smoke và API health `READY`. Benchmark chất lượng phải chạy lại riêng trên gold đã khóa.

## T76 — Tích hợp BookRAG, AITeamVN 2.048

**Authorization:** người thực hiện chốt 2.048, bỏ luồng retrieval cũ và triển khai
ngay ngày 01/10/2026. Dependencies: corpus/tree v1.1, index BookRAG full corpus,
ADR-0041; quyết định mới tại ADR-0042.
**Plan:** [edu-law-bookrag-integration-plan.md](edu-law-bookrag-integration-plan.md).

- [x] Import/validate bundle tự chứa, giữ graph/mapping và provenance nguyên bản.
- [x] Sinh vector 2.048, import model pinned; query không tra benchmark cache.
- [x] Planner FPT, dense/PPR/Skyline/family selection và document scope.
- [x] Bỏ binding online cũ, bảo toàn context qua generation và repair.
- [x] Matched 69-case diagnostic và đối chiếu final visible context.
- [x] Verification cuối cùng: 633 test + focused cuối 22; Ruff/mypy PASS; live smoke/API READY.
- [ ] Nghiên cứu bổ sung: held-out mới do người thực hiện duyệt nhãn (M9).

**Acceptance:** không tái sinh graph, không mất citation/page, không fallback cũ,
unit test không gọi mạng, không đổi review_status thành human-reviewed.
**Verification:** pytest ba package + Ruff + strict mypy Python 3.12; lệnh và
evidence ở plan/báo cáo vận hành. Không đánh dấu M9 hoàn tất bằng 69 câu development.
