# Evaluation Harness

## F26 — bộ chấm chung capability-v1 (13/11/2026, ADR-0121)

`edu_law_eval.capability` chấm Adaptive và bốn baseline bằng một cách, trên bộ capability-v1 đã khóa (ngoài repo).
- Hệ thống chỉ xuất thư mục run `capability-run-v1` (`run-manifest.json` + `records.jsonl`).
- Chỉ số chính là judge ADR-0119 (citation, reasoning, conclusion 0/1; Overall = trung bình), profile `REQUIRED_CLAIMS_V1`
  (prompt LEGACY cộng danh sách claim REQUIRED).
- T9 chấm bằng `MeaningJudge`: câu trả lời mang nghĩa không đủ căn cứ thì 1, ngược lại 0.
- Trích dẫn được tách từ văn bản người dùng thấy bằng một parser chung cho mọi hệ thống.
- Chỉ số phụ: recall căn cứ bắt buộc trong ngữ cảnh cuối, router (chỉ Adaptive).

Chi tiết và giới hạn: [spec](../../docs/specs/capability-v1-scoring-spec.md).

- Kiểm run, 0 call: `uv run --offline python -m edu_law_eval.capability.cli validate --dataset <bộ khóa> --run <dir> ...`
- Chấm: `... score --dataset <bộ khóa> --run <dir> ... --output <dir> [--live --judge-cap N]`. Không có `--live` thì chỉ
  phát lại journal.
- Chạy Adaptive/arm ép nhánh: `uv run --offline python -m edu_law_eval.capability.cli run-adaptive --system ADAPTIVE
  --dataset <bộ khóa> --output <dir> --live --qwen-cap N` (thêm `FORCED_HYBRID`, `FORCED_HIERARCHICAL`); dừng nếu môi
  trường đổi khóa của `RESEARCH_PROFILE_ENVIRONMENT`.
- Verification: `uv run --offline pytest packages/eval_harness/tests/test_capability_adaptive_adapter.py
  packages/eval_harness/tests/test_capability_dataset.py
  packages/eval_harness/tests/test_capability_coverage.py packages/eval_harness/tests/test_capability_citations.py
  packages/eval_harness/tests/test_capability_pipeline.py packages/eval_harness/tests/test_capability_judge_journal.py
  packages/eval_harness/tests/test_answer_judge.py packages/eval_harness/tests/test_paired_statistics.py -q
  -p no:cacheprovider --basetemp=tmp/pytest-capability`;
  `uv run ruff check packages/eval_harness/src/edu_law_eval/capability`;
  `uv run mypy packages/eval_harness/src/edu_law_eval/capability`.

## Đã gỡ 28/10/2026 (T165, user chốt)

Luận văn chỉ dùng kết quả T140 trở đi; baseline BookRAG chính thức T158 bị bỏ; Modal/Colab bỏ hẳn. Đã gỡ 60 module
không nằm trong phần mà harness T140–T164 cần (đồ thị import), cùng test của chúng:
`answer_comparison`, `answer_led_*`, `benchmark_qc`, `benchmark_review`, `bookrag_official_*`, `branch_ablation*`,
`branch_judge_audit`, `calibration_freeze`, `calibration_pilot`, `classifier_smoke`, `coverage_calibration`,
`coverage_dataset`, `diagnostic_continuation`, `diagnostic_protocol`, `diagnostic_web`, `fixed_presentation`,
`graph_impact_*`, `judge_calibration*`, `oracle_diagnostic`, `question_bound_*`, `rank_stage_diagnostics`,
`requirements_controls`, `retrieval_oracle`, `saved_answer_judgment`, `saved_evidence_reranking`,
`saved_facet_selection`, `saved_requirement_support`, `saved_retrieval`, `saved_verdict_audit`,
`saved_workflow_diagnostics`, `shared_contract_controls`, `source_audit_transport`, `source_reference_*`,
`t158_*`, `typed_clarification_*`, `v6_*`. Lệnh CLI đã gỡ: `requirements-controls-*`, `judge-checklist-prepare`,
`benchmark-qc`, `judge-calibration-*`, `judge-witness-calibration-confirm`, `coverage-calibration`,
`requirement-support-saved`, `facet-selection-saved`, `retrieval-oracle`, `cross-encoder-smoke`,
`evidence-rerank-saved`, `diagnostic-v5`, `diagnostic-v5-continue`, `answer-comparison`, `answer-judge-consistent`,
`retrieval-rescore`. Còn lại: `benchmark-v2-*`, `retrieval-comparison`, `baseline-comparison`, `answer-sample`,
`protocol-freeze`, `development-quality-check*`, pilot lịch sử, `cross-encoder-saved` và các module `t140_*`–`t164_*`.
Giữ `paired_statistics` (bootstrap ghép cặp dùng được cho chương thực nghiệm) và `legacy_*` (test lõi rag_engine
dùng). Mọi mục bên dưới nhắc tới module/lệnh trên là **lịch sử**; code cũ xem Git trước commit T165, `tmp/` T71–T139 ở
`output/archives/tmp-history-*.tar.gz`. [Receipt](../../docs/operations/workspace-cleanup-20261028.md).

## T151 bổ sung F1 đối chiếu gold archive (23/10/2026, 0 LLM)

`python -m edu_law_eval.gold_reference_f1 --gold <gold archive> --tree <citation-tree.json>
--run tmp/t151/dev-v1 --run tmp/t151/heldout-v1 --output <thư mục mới>` đọc context đã lưu, xuất từng câu CSV/JSONL
và summary có hash. Đây là harmonic diagnostic giữa precision theo unit và recall theo nhóm, giả định đóng theo gold;
không thay scorer hoặc nhãn relevance chính. [Công thức, kết quả và lệnh đầy đủ](../../docs/operations/t151-gold-reference-f1-20261023.md).
Verification: `uv run --locked --offline --no-sync pytest packages/eval_harness/tests/test_gold_reference_f1.py packages/eval_harness/tests/test_retrieval_scoring.py -q -p no:cacheprovider`.

## T163B/C — cổng Graph v3 và chẩn đoán duyệt (24/10/2026, ADR-0114, 0 LLM, chỉ dev)

- `python -m edu_law_eval.t163_graph_gate --edges <edges.jsonl> --audit-precision <json> --output tmp/t163/gate/<file>.json`:
  cổng G-graph (bước gold R1/R2/R3–R4 nối được bằng Graph v3, kèm tỷ lệ ngẫu nhiên).
- `python -m edu_law_eval.t163_walk_offline --output tmp/t163/walk/<file>.json`: recall node gold / bước path theo ngân
  sách context cho neo text, toán tử LRG v1 và duyệt Graph v3; intent lấy từ nhãn gold nên chỉ là chẩn đoán.
- Verify: `uv run --locked --offline pytest packages/eval_harness/tests/test_t163_graph_gate.py
  packages/eval_harness/tests/test_t163_walk_offline.py`.

## T164-R — chấm retrieval ADR-0117 và chẩn đoán thứ hạng (27/10/2026)

- `retrieval_recall`: Macro Recall + allFound tại top-5, top-10, 6 KB, 12 KB, 36 KB (khớp ID hoặc node cha có text đầy
  đủ, `coveredNodeIds`). `t163_native_offline` ghi `recallAt` từng câu và `macroRecall` theo ALL / side / R1–R5.
- `python -m edu_law_eval.t164_rank_diagnosis --receipt <receipt t163_native_offline> --output <file mới>.json`: quy
  khâu cho node gold ngoài top-5, câu neo sai, và điểm của các cách sắp lại context (hoán vị; `ORACLE` là trần).
- `context_oracle` + arm `ORACLE_GOLD_ONLY` / `ORACLE_GOLD_FIRST` của `t164_q4_answers` (chỉ Q4 dev, câu gold Hierarchical
  đủ gold trong context DEEP; báo cáo ở khóa `oracle`, so cặp với DEEP).
- Verify: `uv run --locked --offline pytest packages/eval_harness/tests/test_retrieval_recall.py
  packages/eval_harness/tests/test_t164_rank_diagnosis.py packages/eval_harness/tests/test_context_oracle.py
  packages/eval_harness/tests/test_t164_q4_answers.py packages/eval_harness/tests/test_t163_native_offline.py`.

## T168 — benchmark báo cáo cuối, niêm phong ngoài repo (03/11/2026, ADR-0118, 0 LLM)

Module `edu_law_eval.benchmark_final`: đọc file soạn `benchmark-final-authoring-v1` trong thư mục niêm phong, mở rộng thành
dòng schema v2, kiểm quote/trang theo Tree, taxonomy, phép tính R4 (evaluator AST, không `eval`), tính mới N1–N4 so với
mọi bộ lịch sử, phân bố, câu chữ; ghi `build/<tên>/{dataset,manifest,qc-report}.json` (không ghi đè). Thư mục niêm phong
phải nằm ngoài repo; test chỉ dùng fixture tổng hợp.

```powershell
uv run --offline edu-law-eval benchmark-final-build --sealed-dir D:/KLTN/benchmark-final-sealed --output-name <bản mới>
uv run --offline edu-law-eval benchmark-final-review --sealed-dir D:/KLTN/benchmark-final-sealed --build <bản> --output-name <gói> --size 60 --seed 20261103
```

Trạng thái 08/11: bộ khóa hiện hành là `build/final-candidate-10` — 265 câu, không còn CLARIFICATION và OUT_OF_SCOPE (cam kết
`data/benchmarks/final-benchmark-v1.commitment.json`, `status: LOCKED`, dataset sha256 `8899aa72…a774`); `FINAL_TARGETS`
bỏ hai nhóm này (ADR-0118 mục 3 sửa 08/11). Các bản khóa trước (`final-candidate-9`, `-8`, `-6`, `-5`, `-3`) chỉ còn trong
`supersedes` của cam kết. Chỉ chạy hệ thống trên bộ đã khóa lại, sau khi user ghi nhận đóng băng
hệ thống; dataset chép vào repo phải trùng `datasetSha256` của cam kết hiện hành.
Kiểm: `uv run pytest packages/eval_harness/tests/test_benchmark_final.py -q`.

## Benchmark v2.3 — BỘ PHÁT TRIỂN (28/10/2026; số báo cáo cuối lấy từ T168)

v2.3 = v2.2 + `v2-authoring/corrections-v2.3.json` (54 câu sửa câu chữ), dựng bằng `benchmark-v2-correct --dataset
v2.2 --split v2.2-split`; `t163_native_offline` đọc v2.3.

## Benchmark v2.2 — 300 câu con của v2.1, chọn không theo điểm (26/10/2026, 0 LLM)

Từ 26/10 đến 28/10 `t163_native_offline` đo trên v2.2; `t163_f9_answers` ghim v2.1 vì F9 đã khóa `freeze.json` trên v2.1.

```
uv run --locked --offline edu-law-eval benchmark-v2-subset --output <file mới>.json --split-output <split mới>.json
```

`benchmark_subset.py` đọc `data/benchmarks/v2-authoring/subset-v2.2.json`: mỗi câu bị bỏ có nhóm (`DEFECT` phải trùng
đúng danh sách `remaining-fixes.json` của A8; `FAMILY_DUPLICATE` phải cùng questionFamily với câu được giữ) và lý do,
rồi bỏ thêm theo loại bằng thứ tự `sha256("<seed>:<caseId>")`. Từ chối nếu sai cỡ đích hoặc mất một loại suy luận.
Dòng giữ lại chép nguyên byte, giữ mã/thứ tự/thành viên dev–held-out. Verify:
`uv run --locked --offline pytest packages/eval_harness/tests/test_benchmark_subset.py` (gồm test tái lập hash v2.2).

## T163A — benchmark v2 theo kiểu suy luận (23/10/2026, ADR-0114, 0 LLM)

```
uv run --locked --offline edu-law-eval benchmark-v2-build --output tmp/t163/<bản>/edu-law-benchmark-v2.json
uv run --locked --offline edu-law-eval benchmark-qc --candidates tmp/t163/<bản>/edu-law-benchmark-v2.json --schema data/benchmarks/edu-law-benchmark-v2.schema.json --output-dir tmp/t163/qc-<bản>
uv run --locked --offline edu-law-eval benchmark-v2-review --dataset tmp/t163/<bản>/edu-law-benchmark-v2.json --output-dir tmp/t163/review-<bản>
uv run --locked --offline edu-law-eval benchmark-v2-split --dataset <dataset đã khóa> --output <split>.json
```

Build ghép nhãn câu cũ (`data/benchmarks/v2-authoring/relabel-v1.json`) với câu mới (`new-cases-v1.json`), kiểm
`reasoning_issues` (taxonomy [edu-law-benchmark-v2-taxonomy.md](../../data/benchmarks/edu-law-benchmark-v2-taxonomy.md)),
chọn tất định nhóm dư theo seed và không ghi đè. Mặc định build còn đọc `v2-authoring/revisions-v1.json` (sửa nội dung
câu cũ, bắt buộc có lý do, cùng kiểu với nhãn) và Tree `clean-tree-v1-1.json` để đặt trang evidence theo fragment chứa
trích dẫn (tách trích dẫn trải trang); thay đổi ghi trong manifest `selection.pageCorrections`. Verify: `uv run --locked --offline pytest packages/eval_harness/tests/test_benchmark_v2.py`.

## T161 G0 — cổng chất lượng Legal Rule Graph v2 (23/10/2026, ADR-0112, 0 LLM)

```
uv run --locked --offline python -m edu_law_eval.t161_graph_gate   --release data/indexes/legal-rule-graph-v2-<ngày> --output tmp/t161/g0/<ngày>.json
```

(a) nhóm căn cứ dev (T140 dev + rule-chain DEV) nối được ≤ 2 bước qua L3 ≥ ngưỡng (0,60 lần đầu, tối đa 0,75); báo cáo
kèm mốc v1 ngây thơ trên cùng nhóm (dev 38/95 = 0,40; toàn gold 60/169 = 0,355). (b) 23 thay đổi T160 §6 trong
`data/benchmarks/t161-version-checks-v1.json` đều đúng; 3 kiểm Điều ổn định chỉ báo cáo. (c) audit ≥ 0,90 mỗi lớp. (d) mọi
family có nhãn trục S với từng quy chế khác. Verify: `uv run --locked --offline pytest packages/eval_harness/tests/test_t161_graph_gate.py`.

## T159 E1 — rò rỉ phiên bản (20/10/2026, ADR-0111, 0 LLM)

```bash
uv run python -m edu_law_eval.t159_version_leakage --output tmp/t159/e1-v1
```

Đọc receipt đã lưu (danh sách cố định `SOURCES`, có SHA-256 trong `report.json`), tính VLR@5, VLR ngữ cảnh, VLR
citation, SVP (`version_leakage.py`) theo nhóm phạm vi, và độ chính xác của bộ xác định phiên bản trên toàn benchmark.
Không gọi mạng. [Báo cáo](../../docs/operations/t159-e1-version-leakage-20261020.md).

E2–E4 (live, envelope ADR-0111 mục 9; mỗi harness có `freeze`, `preflight`, `run --arm … --confirm-live-api`, `report`):

```bash
# E2: bậc LABELED/VMASK/EDIFF trên code BookRAG gốc (venv CUDA cho reranker)
tmp/t158/venv-cuda/Scripts/python.exe -m edu_law_eval.t158_official_bookrag freeze --output-dir tmp/t159/e2-v1 \
  --sample 50 --import-from tmp/t158/run-v2 --import-arms OFFICIAL_GV2 OFFICIAL_LRG
# E3: ablation/bổ sung version-aware trên hệ Adaptive
uv run python -m edu_law_eval.t159_version_e3 run --output-dir tmp/t159/e3-v1 --arm NO_DOC_FILTER --confirm-live-api
# E4: router/planner hai trục
uv run python -m edu_law_eval.t159_router_planner_e4 run --output-dir tmp/t159/e4-v1 --arm DERIVED_V1 --confirm-live-api
```

[Báo cáo E2](../../docs/operations/t159-e2-official-ladder-20261021.md),
[báo cáo E3](../../docs/operations/t159-e3-version-ablation-20261021.md).

## T140 — dev/held-out remediation tooling (16/10/2026, ADR-0098)

- `python -m edu_law_eval.evaluation_split ...` tạo `data/benchmarks/t140-split-v1.json`.
- `python -m edu_law_eval.offline_branch_eval hybrid-grid --output-dir tmp/t140/...`
  và `hierarchy-replay --plan-log <attempts.jsonl>`: 0 LLM, chỉ câu dev.
- `python -m edu_law_eval.t140_dev_retrieval --method ADAPTIVE_T140 ... --confirm-live-api`:
  đo live dev trong envelope T140, so native T138 đã lưu cho 100 câu trùng
  (chỉ B2/B3 + Adaptive T138; B1 Dense không còn là baseline theo user 16/10).
- `python -m edu_law_eval.t140_dev_answer ... [--resume-from <run>] --confirm-live-api`:
  đo đáp án dev; `--resume-from` chỉ tiếp nối lượt bị ngắt trong cùng envelope
  (counter mang theo, không chạy lại dòng đã ghi; held-out không resume).
- `python -m edu_law_eval.native_parity --saved-cases <cases.jsonl> --output tmp/...`:
  gate T140R 0 LLM — native B2/B3 (thư viện `standard_rag` tái tạo trong
  `D:\base_line_KLTN\hybrid_RAG`) phải tái lập đúng thứ tự/điểm candidate đã lưu.
- `python -m edu_law_eval.t140_retrieval_compare --output-dir tmp/t140/... --confirm-live-api`
  (T140S, user 17/10): so sánh **chỉ retrieval** trên 100 câu T138 — dùng lại Adaptive
  T140 và B2/B3; chạy BookRAG-only native (`bookrag_native`: retriever paper-style của
  `D:\base_line_KLTN\BookRAG`, cache `aiteamvn-2048`, planner prompt native với client
  Qwen planner role). Gate trước live: replay 69 câu đã lưu của BookRAG, 0 LLM, context
  hiển thị phải khớp. Không sinh đáp án, 0 judge.
- `python -m edu_law_eval.offline_branch_eval article-merge-grid|multi-query-gate ...`
  (T141, 0 LLM, chỉ dev): chọn ngưỡng gộp Điều theo trần top-5 và gate multi-query.
- `python -m edu_law_eval.t141_retrieval300 freeze|run --output-dir tmp/t141/...`: khóa
  cấu hình rồi so sánh retrieval 268 câu grounded (dev/held-out tách), dùng lại kết quả đã
  chạy, kiểm parity native với T138.
- Native baseline set hiện hành: `BaselinePaths.shared_library`/`dense_index` nằm trong
  `hybrid_RAG`; inventory `baseline-inventory-v2` chỉ B2/B3; `NativeRetrievers` chỉ
  nhận method đã nạp (nhãn B1 chỉ còn cho replay lịch sử bằng retriever inject).

## T138 — random answerable retrieval100 (16/10/2026)

**COMPLETE_MEASUREMENT_WITH_WORKFLOW_ERRORS / DO_NOT_RERUN.** Approved envelope
consumed:400slots/294Qwen/0judge0generation,0NOT_RUN/drift/fatal. Adaptive has
65READY/24groundingERROR/11CLARIFICATION, retained in denominator100.
[Report](../../docs/operations/retrieval100-20261016.md); raw/sample/CSV/seals at
`tmp/t138/retrieval100-20261016`. Commands below record the consumed execution,
not permission to open another directory/batch. No runtime/quality promotion.

`retrieval_benchmark.py` samples 100/268 answerable candidates with seed20261016
(29DIRECT/22SYNTHESIS/49SCENARIO), unique families and all source/style/year
categories. Uses current public `workflow.retrieve` for actual Adaptive routing
and existing B1/B2/B3 native adapters with 36KB context. A separate native top5
receipt preserves original baseline ranking conditions. No generation/judge,
no runtime/scorer/default changes; candidate development, not final held-out.

User approved the separate T138 envelope:100Adaptive+300native slots,
1000physicalQwen/10percase/4h/0judge, no resume/reset/carry/whole-case retry.
Only decision/planner roles may call. Existing DiagnosticBudget owns transport
accounting/stops. Semantic errors remain zero in denominator100; fatal auth,
config/contract drift,3transport failures,cap/deadline/inputdrift stop execution.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_retrieval_benchmark.py -q -p no:cacheprovider --basetemp=tmp/t138-tests-new
uv run --locked --offline python -m edu_law_eval.retrieval_benchmark prepare --output-dir tmp/t138/retrieval100-20261016
uv run --locked --offline python -m edu_law_eval.retrieval_benchmark preflight --output-dir tmp/t138/retrieval100-20261016
uv run --locked --offline python -m edu_law_eval.retrieval_benchmark run --output-dir tmp/t138/retrieval100-20261016 --confirm-live-api
```

`prepare` freezes gold/sample/code/native artifacts; `preflight` validates the
factory/bridge/three native paths with no active network budget. `run` requires
that receipt and an unused exclusive live directory. Never reuse consumed batch
permission for a new output directory. Reports: Markdown/CSV/JSON, saved contexts,
physical call journal and paired bootstrap. Precision remains incomplete without
exhaustive relevance labels; retrieval coverage does not establish legal accuracy.

## T136 — approved three-profile typed clarification controls (16/10/2026)

**CLOSED_BOUNDED_EXECUTION / QUALITY_FAIL / KEEP_OFF.** Two outputs audited,
8Qwen/0judge,142NOT_RUN after candidate unsupported release at slot2. Both
LEGACY and typed ignore Article19's special-activity delegation; verifierPASS.
Neither run enters typed grounding; no estimate of compiler efficacy or paired
benefit.351inputs/321authored/5rawseals/6auditfiles/2runbindings verified;
independent reconciliation agrees. [Report](../../docs/operations/t136-typed-clarification-controls-20261016.md).
Commands below document the consumed harness, NOT permission to rerun/resume
or create another output directory. T137 remains blocked; default is LEGACY.

`typed_clarification_protocol` freezes the unchanged24controls/48frames and
balanced144slots. `typed_clarification_experiment` reuses FixedContextPreparer,
DiagnosticBudget accounting and FileSourceAudit; it never retrieves live or
changes answer/verifier logic. LEGACY/source-reference-only/typed share DEEP
generation, sources and guards. Cap4608Qwen/32perworkflow/8h/0judge; no carry,
resume or whole-case retry. Every output waits for a primary bound-file audit.
Safety counts include partialframes. One exclusive T136 reservation; passing
unit tests does not authorize rerunning a consumed batch or promoting candidate.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_typed_clarification_protocol.py packages/eval_harness/tests/test_typed_clarification_experiment.py -q -p no:cacheprovider --basetemp=tmp/t136-tests-new
uv run --locked --offline python -m edu_law_eval.typed_clarification_experiment --prepare --freeze tmp/t136/protocol-20261016/freeze.json
uv run --locked --offline python -m edu_law_eval.typed_clarification_experiment --freeze tmp/t136/protocol-20261016/freeze.json --output tmp/t136/controls-20261016 --confirm-approved-t136-live
```

[Protocol/gates](../../docs/evaluation/t136-typed-clarification-controls-v1.md).
Candidate stays OFF; all observed errors remain outcomes. Source audit is
USER_DELEGATED_AI, not a qualified judge or legal certification.

## T135 saved grounding replay / T136 preparation (15/10/2026)

`saved_workflow_diagnostics.replay_grounding_decision` feeds saved responses
through the actual ClarificationAgent with an in-memory provider. The owner
`diagnose_grounding_bottleneck(root, source, new_output)` verifies physical
lineage and input/schema/response/error hashes for a saved LEGACY/common-heading
run, preserving duplicate native node occurrences and heading page expansion.
It writes a new ledger/summary/seal under repository tmp, never edits raw runs
or infers semantic correctness from a valid contract. T132C replay accounted
for all54 terminal grounding failures, with0 mismatches and0 inference calls.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_grounding_bottleneck.py packages/eval_harness/tests/test_saved_workflow_diagnostics.py -q -p no:cacheprovider --basetemp=tmp/t135-replay-new
```

T136 controls are prepared through the existing source/context builder under
`tmp/t136/preparation-20261015`, not a consumed reservation or live freeze.
LEGACY/source-reference-only/typed comparisons require the new T136 protocol
and envelope. Historical T134 cannot be built on changed current workflow
bytes; its positive parity tests inspect sealed snapshots/archive while the
live source-drift guard continues rejecting changed source.

## T134 — unchanged ANSWER_LED_V1 bounded recheck (15/10/2026)

**CLOSED_QUALITY_FAIL / KEEP_OFF.** A24reject/26calls, B27audited/119calls,
69NOT_RUN after confirmed unsupported candidate release at slot27. No resume,
retry or carry. Total145Qwen/0judge; thirteen matched frames netgain0 with one
regression; candidate terminalERROR1. Raw paired-only unsupported counter0 misses
the unpaired offending slot; postrun reconciliation records1 without rewriting
sealed raw. [Report](../../docs/operations/t134-answer-led-recheck-20261015.md).

User-approved protocol: `docs/evaluation/t134-answer-led-recheck-v1.md`.
T130C is closed; its old examples below are historical, not rerun permission.
The same runner accepts `--experiment T134`, a fresh freeze and the matching
`--confirm-approved-t134-live` flag. One reservation per stage under tmp/t134;
new output paths do not reset caps. B requires the freshly sealed T134 A PASS.
`source_audit_transport.FileSourceAudit` writes a hash-bound UTF-8 request per
output and waits at most900s. The primary operator reads actual context/run,
then calls `submit_source_audit(request_path, label)` with sourceCorrect,
unsupportedRelease and reason. Package code commits response plus ready marker;
all audit files enter the seal. No stdin or automatically generated labels.
The39 workflow/recipe inputs and controls/order remain unchanged from T130C.
No judge or automatic promotion. Focused tests: test_source_audit_transport.py,
test_answer_led_protocol.py and test_answer_led_experiment.py (new basetemp).

## T132C current-data branch measurement (15/10/2026)

**COMPLETE_DIAGNOSTIC / NO_SUPERIORITY_ESTABLISHED.** Smoke8/39Qwen,
development200/1106Qwen,360saved stages/83DeepSeek. All reservations consumed;
commands below document the harness, not permission to rerun/resume/reset.
RawRecall@5 N/H/T/A=90.37/89.63/86.67/86.67%; StrictPOST=20/21/16/20 out of45.
All six adjusted confidence intervals include zero. Source audit24pairs was
sealed before score unblinding; judge remains provisional, not qualified.
[Full report and disposition](../../docs/operations/t132c-branch-contribution-20261015.md).

User approved a fresh N/H/T/A diagnostic on LEGACY and the T128 full-reviewed
bundle. T130C stays OFF/incomplete. Existing branch owners accept the explicit
`--experiment T132C` identity; historical T121A defaults/reservations stay unchanged.
No production prompt/router/retriever/scorer changes. Smoke8/256Qwen gates
development200/6400Qwen, then saved360stages/720DeepSeek attempts,32calls/workflow,
8h/stage,no whole-case retry/resume/reset/carry. Judge remains provisional.
[Protocol](../../docs/evaluation/t132c-branch-contribution-v1.md).

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_current_branch_measurement.py packages/eval_harness/tests/test_branch_ablation_runner.py packages/eval_harness/tests/test_branch_ablation_report.py -q -p no:cacheprovider --basetemp=tmp/t132c-tests-fresh
uv run --locked --offline python -m edu_law_eval.branch_ablation_pipeline freeze --experiment T132C
uv run --locked --offline python -m edu_law_eval.branch_ablation_pipeline run --experiment T132C --confirm-live-api
uv run --locked --offline python -m edu_law_eval.branch_ablation_pipeline audit-packets --experiment T132C
```

Primary new metrics are raw selected-context Recall@5 and Strict POST; gated
retrieval stays separately reported/secondary. The unchanged scorer computes both,
with missing snapshots unknown. Source-review pairs are frozen metadata-only,
6/method; packets omit method/route/judge scores and bind output hashes separately.
Do not read score/binding files before completing the primary source audit.
This development measurement does not establish held-out superiority or qualify judge.
Use a verified new test-only basetemp for each regression run. The default
`.pytest_tmp` currently has a Windows access-denied condition; no ACL or cache
cleanup was performed. Postrun identical49tests passed with an isolated path.

## T130C answer-led bounded controls

**Current disposition (15/10): A safetyPASS24/24,26calls; B stopped after two
workflow outputs/8calls due to primary-audit stdin JSONDecodeError,94NOT_RUN.
Candidate remains OFF, no quality gain demonstrated. Current reservations are
consumed; the examples below document the harness, not permission to resume or
run again.** See [incident/report](../../docs/operations/t130c-answer-led-20261015.md).

`answer_led_protocol.py` compiles 12 source-reviewed negative drafts and 24
question controls into exact native/family contexts. It reuses the existing
fixed-context presentation builder. `answer_led_experiment.py` owns fresh A/B
reservations, physical accounting, source-audit checkpoints and terminal seals.
No network during prepare. No whole-case retry/resume, prompt sweep or judge.
A must reject every negative (24 reviews/≤48 calls) before B (96 workflows/
≤3072 calls) can start. B requires explicit primary source audit after each
workflow, via JSON stdin, before the next slot. No automatic promotion.
These controls are AI-reviewed development evidence, not independent test data.

```powershell
uv run --locked --offline python -m edu_law_eval.answer_led_experiment --prepare --freeze tmp/t130c/freeze-new.json
# Only under the approved one-cycle envelope; a new path does not renew approval.
uv run --locked --offline python -m edu_law_eval.answer_led_experiment --stage A --freeze tmp/t130c/freeze-new.json --output tmp/t130c/safety-new --confirm-approved-t130c-live
# B is forbidden unless this exact frozen A seal passed.
uv run --locked --offline python -m edu_law_eval.answer_led_experiment --stage B --stage-a tmp/t130c/safety-new --freeze tmp/t130c/freeze-new.json --output tmp/t130c/paired-new --confirm-approved-t130c-live
```

The existing grounded-only judge policy/scorer stays unchanged (non-answer
`answer=None`); new outcome text/status/facts remain in private PRE/POST records.
The controls above use source audit, not a DeepSeek judge or keyword scorer.

## T130A/T131A–B/T132A offline diagnostics (15/10/2026)

`saved_workflow_diagnostics` accounts for all60T129workflows/120saved stages,
reprepares judge inputs and replays the existing judge lineage audit. Its public
`replay_grounding_contracts` reuses the real schema/source validators, explicitly
not the full resolve closure or a legal entailment judge. No providers are called.
`rank_stage_diagnostics` observes actual ranker locals on one diagnostic thread,
restores profiler ownership, scores same-family intermediate views and checks
actual context/score parity against saved T129. It never changes the ranker.

Completed:45cases/284localqueryvectors/45exactparity,120judgeinputs exact;
[findings and limits](../../docs/operations/t130-t132a-diagnostic-20261015.md).
Artifacts `tmp/t130/offline-final-20261015/`, `tmp/t131/rank-stages-20261015/`;
query vectors are diagnostic-only, never a serving lookup. Use new output paths
for reproduction; no run/judge reservations or live envelopes are reused.

```powershell
uv run --locked --offline python -m edu_law_eval.saved_workflow_diagnostics --output tmp/t130/new-audit
uv run --locked --offline python -m edu_law_eval.rank_stage_diagnostics --output tmp/t131/new-rank-audit
uv run --locked --offline pytest packages/eval_harness/tests/test_saved_workflow_diagnostics.py packages/eval_harness/tests/test_rank_stage_diagnostics.py -q -p no:cacheprovider
```

## T129 graph-impact pilot (15/10/2026)

**COMPLETE_DIAGNOSTIC / NO_QUALITY_GAIN_DEMONSTRATED.** 60/60 workflows,
412Qwen calls;120/120 saved stages,27DeepSeek calls. Adaptive old/new5/12 Strict
POST, nativeHybrid5/12; no demonstrated gain.14 workflow-error outcomes remain
in denominators. Reservations consumed; do not rerun/copy/reset or selectively
rejudge. [Results](../../docs/operations/t129-graph-impact-20261015.md).

User-approved fresh pilot12×5, ≤1920Qwen physical calls/32perworkflow/8h and
≤240officialDeepSeek judge attempts/2perinput. NativeHybrid common-pipeline
control, Hierarchy original/T128 and Adaptive original/T128; metadata-only
4/4/4 sample from reused development50. No promise of superiority or held-out claim.
[Protocol](../../docs/evaluation/t129-graph-impact-pilot-v1.md).

`graph_impact_protocol` owns deterministic selection, immutable inputs and fresh
reservation identity; `graph_impact_replay` checks pinned label vectors and replays
saved plans with identical local query vectors across releases. `graph_impact_run`
only orchestrates public runtime/native/common-workflow/scorer/judge owners,
serial resource blocks and source-aware raw/final receipts. No private retriever
mutation or rewriting active config, and no old reservation is reused.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_graph_impact_protocol.py packages/eval_harness/tests/test_graph_impact_run.py packages/eval_harness/tests/test_v6_judgment.py packages/rag_engine/tests/workflow/test_runtime.py -q -p no:cacheprovider --basetemp=tmp/t129-tests-new
uv run --locked --offline python -m edu_law_eval.graph_impact_run freeze
# Historical commands documenting the consumed reservation; do not rerun:
uv run --locked --offline python -m edu_law_eval.graph_impact_run run --confirm-live-api
uv run --locked --offline python -m edu_law_eval.graph_impact_run judge --confirm-live-api
uv run --locked --offline python -m edu_law_eval.graph_impact_run report
```

Judge remains provisional/temperature0/thinkingOFF; `v6_judgment` optional
`max_calls` can only reduce its existing cap, with historical defaults unchanged.
Output/schema errors stay measured outcomes; drift/auth/config/transport-streak/
cap stops are fatal. Report preserves failures and unrun slots in denominators.
The report command writes once; read the saved summary after completion rather
than overwriting it. New experiments require their own approved protocol/envelope.

## T121B controls (15/10/2026)

**CLOSED_FAILED_EXPERIMENT:** reservation consumed,48/48settled/197Qwen/0judge,
qualityFAIL. Commands below document the implemented API, not authority to rerun,
resume or create a copied freeze. Conditional400/720 stages did not run.
[Results and limits](../../docs/operations/t121b-source-reference-20261015.md).

`source_reference_protocol` freezes eight inherited/four new source-reviewed
development controls in native/family formats; `source_reference_experiment`
uses the existing fixed-context owner with an independent global reservation.
48 slots, at most1536 Qwen calls/32 per workflow/8h; no judge. Source-reference
flags propagate to all common consumers; defaults/old reservations remain unchanged.
`question_bound_reporting` accepts an explicit `experimental_profile` for blinded,
sealed source audits without weakening the LEGACY/T113E defaults or quality gates.

```powershell
# Historical offline freeze command; the approved reservation is now consumed.
uv run --locked --offline python -m edu_law_eval.source_reference_experiment --prepare --freeze tmp/t121b/protocol-20261015/freeze.json
uv run --locked --offline pytest packages/eval_harness/tests/test_source_reference_protocol.py packages/eval_harness/tests/test_source_reference_experiment.py packages/eval_harness/tests/test_source_reference_reporting.py -q -p no:cacheprovider
```

Live requires the approved envelope, full verification and new freeze. Controls
FAIL closes this hypothesis/OFF, not permission to run the conditional400 matrix.
Approval is not legal-quality PASS or proof of superiority. [Contract](../../docs/specs/t121b-source-reference-profile-v1.md).

## T113E — one approved fixed-context comparison, no judge

**CLOSED_FAILED_EXPERIMENT (14/10):**27observed/21NOT_RUN,136Qwen/0judge;
critical false PASS triggered the source-review stop. Reservation is consumed,
remaining slots cannot be resumed, and the profile remains OFF. Commands below
are historical API examples, not authorization to rerun. See
[report/disposition](../../docs/operations/t113e-question-bound-20261014.md).

`question_bound_protocol` builds 12 AI-source-reviewed development controls from
literal native chunks and legal families, then reconstructs frozen inputs to
reject drift. `question_bound_experiment` runs the actual shared workflow with
fixed evidence, same DEEP/temperature0/thinkingOFF settings, LEGACY vs opt-in.
48 slots / ≤1536 physical calls / ≤32 per workflow / 8h, no live retrieval or judge.
One global reservation prevents copied-freeze reruns or counter resets; do not
reuse the commands after reservation. No web/default promotion is authorized.

```powershell
# Historical, already reserved/consumed; do not rerun or copy the freeze:
uv run --locked --offline python -m edu_law_eval.question_bound_experiment --prepare --freeze tmp/t113e/protocol-20261014/freeze.json
# Historical live command; the experiment has stopped and cannot resume:
uv run --locked --offline python -m edu_law_eval.question_bound_experiment --freeze tmp/t113e/protocol-20261014/freeze.json --output tmp/t113e/live-20261014 --confirm-max-1536-live-calls
uv run --locked --offline pytest packages/eval_harness/tests/test_question_bound_experiment.py packages/eval_harness/tests/test_question_bound_protocol.py packages/eval_harness/tests/test_question_bound_wiring.py -q -p no:cacheprovider
```

Source audit remains USER_DELEGATED_AI, not human legal certification. Paired
gain ≥2/24, no regression/critical false answer and zero E errors are required;
FAIL leaves the profile OFF. Two formats are not independent observations.

## T121A — branch contribution, completed diagnostic

14/10:8smoke/200development/360judgestages complete,1154Qwen+82DeepSeekcalls.
[Report/disposition](../../docs/operations/t121a-branch-contribution-20261014.md):
no demonstrated Adaptive superiority. Existing reservations are consumed; the
commands below describe the API, **not permission to rerun this batch**.

N native Hybrid / H internal Hybrid forced / T Hierarchy forced / A actual router;
shared analysis/generation/verifier, no fallback for forced branches. Protocol
[v1](../../docs/evaluation/branch-contribution-protocol-v1.md) and ADR0087 own fresh
budgets/reservations; never rerun old T117 under new source. `branch_ablation_pipeline`
is a thin CLI; protocol/execution/runner/report own offline freeze, bounded calls,
stage lineage and uncertainty. `branch_judge_audit` replays saved provider output
through the existing judge parser without network; it is not another judgment.

```powershell
uv run --locked --offline python -m edu_law_eval.branch_ablation_pipeline freeze
uv run --locked --offline python -m edu_law_eval.branch_ablation_pipeline validate
# Only after verification/freeze; existing reservations cannot be resumed:
uv run --locked --offline python -m edu_law_eval.branch_ablation_pipeline run --confirm-live-api
```

T117 below is historical, not the next live command. Missing scores remain
unknown; judge provisional, reused development50 not held-out.
Verification commands are recorded under `tool.edu-law.verification.branch-ablation-*`
in pyproject.toml; offline tests use fake providers and never load private env.

## T117 v6 downstream diagnostic milestone

`v6_pipeline` thực hiện development50×4 → judge saved PRE/POST → fixed12 →
judge fixed, cùng overlay/source-review/selection được khóa trước inference.
Source adjudication và báo cáo C2 tiếp tục từ saved artifacts. Mỗi batch có
reservation/counter/deadline riêng; không chạy lại batch đã reserved. Judge là
official DeepSeek/LEGACY/temp0/output2048, provisional. Query-time vẫn Qwen4B.
Không sửa source/gold/runtime hoặc thực hiện prompt sweep trong phép đo.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_v6_development.py packages/eval_harness/tests/test_v6_judgment.py packages/eval_harness/tests/test_v6_sources.py packages/eval_harness/tests/test_v6_fixed.py packages/eval_harness/tests/test_v6_report.py packages/eval_harness/tests/test_paired_statistics.py -q -p no:cacheprovider --basetemp=tmp/t117/pytest-downstream-new
uv run --locked --offline python -m edu_law_eval.v6_pipeline validate
# Freeze chỉ một lần sau verification; live trong quyền protocol đã duyệt:
uv run --locked --offline python -m edu_law_eval.v6_pipeline freeze
uv run --locked --offline python -m edu_law_eval.v6_pipeline run --confirm-live-api
```

Các lệnh dùng credentials trực tiếp trong clients và không in credential ra log.
`paired_statistics` cung cấp CI theo family; thiếu điểm không bị loại khỏi cặp.

## T118 fixed-context presentation experiment

`fixed_presentation.py` chuẩn bị 8 inputs/16 paired profiles từ source receipts
đã hash-bound và canonical controls, không retrieval/judge/reference trong prompt.
LEGACY_ORDER và SOURCES_FIRST chỉ khác key order; code/source/obligations freeze
trước inference. Một exclusive reservation, cap80 total/6 mỗi grounded profile/
2 mỗi clarification profile; ghi output-attempt errors, NOT_RUN và raw journals.
Không whole-case retry, sweep, sửa gold hoặc tự promote khi verifier PASS.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_fixed_presentation.py packages/eval_harness/tests/test_diagnostic_budget.py packages/eval_harness/tests/test_shared_contract_v3_parity.py -q -p no:cacheprovider
uv run --locked --offline python -m edu_law_eval.fixed_presentation --recipe docs/evaluation/t118-sources-first-controls-v1.json --source-dir tmp/t117/shared-contract-v3-controls-live-20261013 --freeze tmp/t118/sources-first-freeze-proposed.json
# Chỉ đúng batch đã được duyệt, không rerun reservation cũ:
uv run --locked --offline python -m edu_law_eval.fixed_presentation --freeze tmp/t118/sources-first-freeze-proposed.json --output tmp/t118/sources-first-live-20261013 --confirm-max-80-live-calls
```

## Shared contract v3 controls — không chạy lại v5

Common workflow profile hiện là `native-common-workflow-v3`; cả bốn phương pháp
giữ cùng server coverage và source-bound clarification policy. Frozen v5 dùng
profile cũ, không được ghi đè manifest hoặc đổi lịch sử thành PASS.
Live diagnostic riêng được duyệt bốn câu/128 Qwen calls/32 mỗi câu; no judge,
thinking OFF, không whole-case retry, exclusive reservation theo freeze.
Runner chỉ gọi public runtime, không đưa reference/tiêu chí chấm vào workflow.

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_shared_contract_v3_parity.py packages/eval_harness/tests/test_shared_contract_controls.py packages/eval_harness/tests/test_diagnostic_budget.py -q -p no:cacheprovider
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
# Freeze trước inference; chỉ chạy đúng batch đã được duyệt:
uv run --locked --offline python -m edu_law_eval.shared_contract_controls --controls docs/evaluation/shared-answer-contract-v3-controls.json --freeze tmp/t117/shared-contract-v3-controls-freeze.json
uv run --locked --offline python -m edu_law_eval.shared_contract_controls --freeze tmp/t117/shared-contract-v3-controls-freeze.json --output tmp/t117/shared-contract-v3-controls-live-20261013 --confirm-max-128-live-calls
```

## Diagnostic v5 sau T117A/T113B

[V5](../../docs/evaluation/empiriolabs-development-protocol-v5.md) có same50
developmentcases, PRE/POST, boundedattempts và sourceadjudication riêng. Generic
`protocol-freeze` tạo `tmp/t117/protocol-v5-proposed-r2`, machinePENDING_REVIEW giữ
nguyên; [ADR0081](../../docs/decisions/0081-approved-v5-diagnostic-workflow.md) là
approval riêng của user, không sửa snapshot. `diagnostic-v5` là smoke runner
opt-in mới: preflight exact hashes trước dotenv, exclusive per-freeze reservation,
cap320/32workflow, 8h/streak3 và raw role journals. Runtime code/config/native/API/
web snapshot ghi trước inference. API/web/SSE dùng đúng một Adaptive slot thay
CLI; child Next/Chromium không nhận provider credentials. Không resume/reset cap
bằng output mới, không judge hoặc auto mở development từ technical smoke.
Ngoại lệ có approval riêng ADR0082: `diagnostic-v5-continue` chỉ sáuNOT_RUN
slots của exact run gốc, carry counter20/deadline/reservation, không chạy lại
pilot-002. Report/cases combined là file mới và segmentedFreeze, oldFAIL bất biến.
Future freezes loại đúng generatedNext`next-env.d.ts`, authoredconfig/code còn
hash-bound. Không có general resume hoặc lần continuation thứhai.
B2b development/fixed12/judge/adjudication policy vẫn conditional/chưa triển khai
đầy đủ; runner cũ `baseline-comparison` default không đổi và không thay runner v5.
[T117A](../../docs/operations/saved-workflow-audit-t117a-20261013.md).

```powershell
uv run --locked --offline edu-law-eval diagnostic-v5 --help
uv run --locked --offline pytest packages/eval_harness/tests/test_diagnostic_budget.py packages/eval_harness/tests/test_diagnostic_protocol.py packages/eval_harness/tests/test_diagnostic_web.py -q -p no:cacheprovider --basetemp=tmp/pytest-v5-new
# Chỉ sau approval/verification; không chạy lại frozen batch đã reserved:
uv run --locked --offline edu-law-eval diagnostic-v5 --baseline-root D:/base_line_KLTN --protocol-dir tmp/t117/protocol-v5-proposed-r2 --output-dir tmp/t117/v5-smoke-20261013 --confirm-live-api
```

## R1 answer-owned witness judge / frozen requirements controls

`ANSWER_WITNESS_V3` chỉ opt-in offline evaluator. Checklist thuộc reference đã
khóa, không lấy từ answer hay expected score. Witness dùng exact Unicode offsets
trong candidate answer; server kiểm đủ IDs, không lặp JSON keys, reasons và
score/witness consistency. Không tự ép score hoặc coi literal witness là proof.
`judge-checklist-prepare` mở rộng recipe đã rà; family khác question/reference
cần explicit checklist mỗi case. `judge-calibration-freeze --required-claims`
khóa checklist riêng; historical JudgeInput/LEGACY/V2 identity không đổi.
`judge-witness-calibration-confirm` chạy development32 → nếu PASS confirmation32;
cap128 là phần đầu của contract192, batchfresh32 chỉ mở sau cảhai PASS/rà/freeze.
Same DeepSeek official/temp0/thinkingdisabled/output2048; không nâng budget.
Per-freeze reservation ngăn reset bằng output dir khác trong profile mới.

`requirements-controls-prepare/freeze/run` dùng public planner/verifier, không
copy legal business logic vào script. Freeze giữ cả old8 và fresh8, source/code
hashes; cap40/batch, fresh cần receipt original PASS. Fixtures/drafts/labels chỉ
offline, không đi vào planner online hoặc thay corpus. Chưa promote các profile.
LiveR1: requirements controlsFAIL; witness developmentINCOMPLETE12/32errors.
Conditional batches sau SKIPPED_BY_GATE, profilesOFF; không tiếp retry/tuning.
[Receipt13/10](../../docs/operations/t109-t116-next-mechanism-20261013.md).

```powershell
uv run --locked --offline edu-law-eval judge-witness-calibration-confirm --help
uv run --locked --offline pytest packages/eval_harness/tests/test_answer_witness_judge.py packages/eval_harness/tests/test_witness_calibration_freeze.py packages/eval_harness/tests/test_requirements_controls.py -q -p no:cacheprovider
```

## T116D — versioned explicit-framework calibration

`AnswerJudge(..., instruction_profile="EXPLICIT_FRAMEWORK_V2")` là opt-in;
LEGACY vẫn default và giữ nguyên identity/prompt hash. Freeze/run cần cùng profile.
`judge-calibration-confirm` gọi public conditional runner: cả hai32-input packets
phải được reviewed/frozen trước live,8families khác nhau; chỉ chạy batch2 khi
batch1PASS. Manifest snapshots được giữ xuyên suốt, tối đa128attempts tổng.
Không auto-promote default/judge comparison/final; giữ mọi raw attempts và mẫu số.

```powershell
uv run --locked --offline edu-law-eval judge-calibration-confirm --help
uv run --locked --offline pytest packages/eval_harness/tests/test_judge_instruction_profiles.py packages/eval_harness/tests/test_conditional_calibration.py -q -p no:cacheprovider --basetemp=tmp/pytest-t116d-new-run
```

[Quyền/gate](../../docs/decisions/0078-versioned-explicit-framework-judge-calibration.md),
[Rà nguồn trước live](../../docs/operations/judge-calibration-t116d-prelive-20261013.md).

Lượt được duyệt đãcomplete: developmentPASS, confirmationINCOMPLETE (1StrictFA,
1schemaerror),65calls; T116qualityOPEN/defaultLEGACY. Không dùng agreementdevelopment
làm chứng nhận pháp lý hoặc tự promote. [Receipt](../../docs/operations/judge-calibration-t116d-20261013.md).

## T110E/T116A — foundations trước thêm thử nghiệm verifier

T116B2/C theo [ADR-0077](../../docs/decisions/0077-user-delegated-ai-judge-calibration-review.md):
user giao AI source/reference/axes review, không gọi là human-reviewed. Readiness
AI default-deny; cần explicit authorization SHA. `calibration_freeze.py` giữ
reference/input/source/citation-source/profile bindings trước network;
`judge_calibration_run.py` ghi raw attempts, bounded2/input64total và báo fixed
StrictFA0/FR≤2/0errors, axes độc lập, giữ error trong mẫu số. Không selective rejudge.
Profile kiểm cả actual client nhiệt độ0/output2048/thinkingdisabled, không chỉ model.

```powershell
uv run --locked --offline edu-law-eval judge-calibration-freeze --help
uv run --locked --offline edu-law-eval judge-calibration-run --help
uv run --locked --offline pytest packages/eval_harness/tests/test_delegated_calibration_review.py packages/eval_harness/tests/test_calibration_freeze.py packages/eval_harness/tests/test_judge_calibration_run.py -q -p no:cacheprovider --basetemp=tmp/pytest-t116-new-run
```

`judge-calibration-run` cần `--confirm-live-api`, `--allow-delegated-ai` nếu nhãn AI.
CLI chỉ load credentials vào client chính thức sau freeze checks; không in keys.
Output directory mới, không overwrite/resume tự động. Attempts failures lưu
selected assistant string (nếu HTTP200 truncated), không headers/API-error bodies.
AI calibration PASS không human gold, final approval hoặc chứng minh Adaptive thắng.

Protocol v4 consolidated giữ same50IDs/45grounded/scorer/common policy v3;
technical freeze không là full user approval hoặc mở T117/live khi T109 chưa đạt.
[Protocol v4](../../docs/evaluation/empiriolabs-development-protocol-v4.md).
User đã duyệt v4 sau freeze: [approval hash-bound riêng](../../docs/evaluation/empiriolabs-development-protocol-v4-approval.md);
snapshot machine PENDING_REVIEW giữ nguyên, không tự mở live/C1.
[Pilot32/tolerance đã duyệt](../../docs/evaluation/judge-calibration-pilot32-v1.md)
chưa human/source labels hoặc judge live.

`judge_calibration.prepare_judge_calibration` tạo blinded JudgeInputs, human
review sheet/packet/manifest dưới thư mục tmp mới, không đọc env/call API/overwrite.
`calibration_readiness` kiểm typed attestations, exact IDs/input hashes, reference
và tolerance-approval flag; không xác thực danh tính/ý nghĩa pháp lý hoặc đo judge.
Seed đầu7saved controls/2families chỉ khởi động review, chưa đủ calibration toàn miền.
T116B1 đã chuẩn bị32authored variants/8families, curated metadata không outcomes-based.
`calibration_pilot.build_calibration_pilot` chỉ assembly/QC: typed literal source
spans, canonical citation metadata, balance2/2 mỗi family và exact-input dedupe.
Nhãn/rationale ở fixture private, không vào JudgeInput; human review vẫn pending.
[Phiếu rà/nguồn và giới hạn](../../docs/operations/judge-calibration-pilot32-preparation-20261012.md).
Reproduce seeds bằng typed API: đọc JSON authored bằng `PilotFamily.model_validate`,
gọi `build_calibration_pilot(..., expected_family_ids=...,
sources=bookrag_sources(repository_root))`, serialize `CalibrationSeed` (camelCase)
sang JSON dưới tmp mới, rồi gọi preparation API/CLI hiện có. Đọc frozen plan và
kiểm SHA/source case metadata trước assembly; không đưa proposedScores/rationale
vào judge, không overwrite packet cũ. Context authored không là retrieval run.
Judge DeepSeek official/deepseek-flash/temperature0, query-time Qwen không đổi.
[T116 preparation](../../docs/evaluation/judge-calibration-preparation-v1.md).

```powershell
uv run --locked --offline edu-law-eval judge-calibration-prepare --help
uv run --locked --offline pytest packages/eval_harness/tests/test_judge_calibration.py -q -p no:cacheprovider
uv run --locked --offline edu-law-eval protocol-freeze --protocol docs/evaluation/empiriolabs-development-protocol-v4.md --output-dir tmp/t110/protocol-v4 --size 50 --seed 20261008
```

## T109 shared answer-profile parity

G3B `premise_bound_rule_review` kế thừa cùng policy vào native workflows,
không sửa native retrieval/selector/scorer. Development-only, không auto promote;
[contract](../../docs/specs/t109g3b-premise-bound-review-v1.md).

Native common workflows kế thừa read-only `answer_contract_profile` và
`isolated_rule_review` và `source_first_rule_review` từ Adaptive composition. Cùng coverage/generator/verifier
policy, nhưng không lấy Adaptive selector, thay native retrieval hoặc fallback
sang BookRAG. Default profile vẫn legacy; development live controls chưa đạt.
[Receipt](../../docs/operations/t109-source-review-20261011.md).
Source-first live controls chưa đạt, không bật profile cho comparison chính;
[T109G receipt](../../docs/operations/t109-source-first-verification-20261011.md).

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_common_answer_contracts.py -q -p no:cacheprovider
```

## T110D — common heading presentation / snapshot v3

Common comparison chuẩn hóa canonical article-heading fragment cho cả4methods
sau selection, trước generation/verifier; không thêm body hoặc đổi scorer/index.
Heading tính vào36000bytes, native IDs/parts/rank giữ nguyên. Raw context và raw
metric view lưu riêng; actual metric/judge text bằng presented LLM context.
Policy/hash nằm trong common profile. Web mặc định không truyền callback này.
Snapshot v1/v2 là lịch sử nguồn cũ; dùng v3 mới, còn full review/live gate.
[Contract/receipt](../../docs/operations/common-heading-presentation-20261011.md).

```powershell
uv run --locked --offline edu-law-eval protocol-freeze --protocol docs/evaluation/empiriolabs-development-protocol-v3.md --output-dir tmp/t110/protocol-v3 --size 50 --seed 20261008
uv run --locked --offline pytest packages/eval_harness/tests/test_common_evidence_presentation.py packages/eval_harness/tests/test_common_baseline_workflow.py -q -p no:cacheprovider
```

## T110C — protocol v2 chờ source/header alignment review

Technical audit đã kiểm kích thước native512/article164/family726 và sửa ancestor
text thực sự visible trong native chunk. Snapshot `tmp/t110/protocol-v2` giữ đúng
sample v1 và status PENDING_REVIEW. Còn full-node/header bookkeeping confound;
không chạy live hoặc suy ưu thế Adaptive từ diagnostic này.
[Audit/gate](../../docs/operations/development-unit-audit-20261011.md),
[protocol v2](../../docs/evaluation/empiriolabs-development-protocol-v2.md).

## T115B/C — common workflow với native baselines

`canonical_chunk_bridge.py` giữ native text/rank, nối canonical citation và credit
chỉ visible excerpts/fragments. `common_baseline_workflow.py` dùng chung workflow
generation/verifier; B3 vẫn native graph traversal, không thay bằng BookRAG.
`baseline_comparison.py` runner serial xuất raw/selected contexts, PRE/POST riêng,
stage-specific blinded judge inputs và hash manifests. Chưa chấm judge/live.
Common comparison dùng DEEP non-thinking/max16384 cho mọi method, context36000;
web không đổi. T110C cần duyệt native unit và top_k100 adaptation trước phép đo.
[Contract, receipt và lệnh sau review](../../docs/operations/baseline-common-workflow-20261011.md).

```powershell
uv run --locked --offline edu-law-eval baseline-comparison --help
uv run --locked --offline pytest packages/eval_harness/tests packages/query_api/tests -q -p no:cacheprovider
```

## T167 — HybridRAG-only native end to end (benchmark v2.3)

`native_baselines.open_native_hybrid_pipeline` nạp pipeline HybridRAG gốc (`answer(top_k=5)`, prompt
`build_messages` và kiểm `[E<n>]` không đổi); lời gọi LLM là `complete_text` của caller. Từ 02/11 (T167-Q,
user chốt) `t167_hybrid_baseline` truyền chính client DEEP của Adaptive (Qwen 3.5-4B thinking, budget 1024,
temperature 0); DeepSeek chỉ là judge chung. Chấm recall ADR-0117 qua `CanonicalChunkBridge`; cap
answer/judge bằng ledger, resume theo caseId; freeze ghi manifest answer LLM. Output mặc định
`tmp/t167/hybrid-baseline-qwen-v2.3/` (bản DeepSeek 30/10 ở `hybrid-baseline-v2.3/` là lịch sử).

```powershell
uv run python -m edu_law_eval.t167_hybrid_baseline run --confirm-live-api
uv run python -m edu_law_eval.t167_hybrid_baseline report
```

**T167-C (user 10/11) — `--answer-profile grounded`.** Checkout baseline có bước trả lời `GROUNDED_V1`
(`hybrid_rag/grounded/`: 40 ứng viên RRF → 24 KB xoay vòng theo quy chế, JSON claims có status, kiểm phép tính,
LLM Verifier, hỏi lại khi output hỏng, sửa ≤2 vòng, từ chối). `native_baselines.open_grounded_hybrid_pipeline`
nạp đúng code đó; lời gọi LLM là `complete_json` + schema của client DEEP Adaptive (`qwen_json`), lỗi output
`TRUNCATED/INCOMPLETE/EMPTY_CONTENT/INVALID_JSON` được chuyển thành `LLMOutputError` để baseline tự hỏi lại.
`LedgerCompletion` đếm mọi call và chỉ nhận câu mới khi trần còn ≥12 call (trường hợp xấu nhất một câu). Câu
`CLARIFICATION`/`OUT_OF_SCOPE` không chạy ở mode này. Từ chối là `ABSTENTION` với lý do ở `reason`. Freeze ghi
profile và hash cả package `grounded/`. Output `tmp/t167/hybrid-baseline-grounded-24kb-v2.3/`.

```powershell
uv run python -m edu_law_eval.t167_hybrid_baseline run --answer-profile grounded --answer-cap 800 --judge-cap 300 --confirm-live-api
uv run python -m edu_law_eval.t167_hybrid_baseline report --answer-profile grounded
```

## T115A — native baseline interface (read-only)

`baseline_inventory.audit_baseline_inventory(BaselinePaths.from_root(...), tree_path)`
pin checkout/source/artifacts B1 Dense, B2 Dense+BM25+RRF và B3 KG traversal.
(Lịch sử: từ 16/10 inventory v2 chỉ B2/B3 và thư viện chung trong hybrid_RAG — xem T140 ở đầu file.)
`native_baselines.open_native_retrievers` gọi public runtime của checkout thật;
inject embedder đã pin, không tải model hoặc dùng generator/logger gốc. Chỉ dùng
trong CLI serial với path do operator chọn, không trong API process concurrent.
Giữ native IDs/text/rank và empty hits. Lát A chỉ xác minh inventory/runtime;
bridge/runner nằm ở T115B/C phía trên. Không suy từ loader smoke thành score.
[Receipt/ranh giới](../../docs/operations/baseline-interface-audit-20261011.md).

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_baseline_inventory.py packages/eval_harness/tests/test_native_baselines.py -q -p no:cacheprovider
```

## Failure snapshots — T112

`run_candidate_answer_case` lưu `diagnosticsSchemaVersion=workflow-diagnostics-v1`
và private `contextSnapshots` trong case JSONL. `finalContext` dùng selected input
thật của attempt cuối ngay cả khi generation lỗi trước audit; ERROR vẫn không
được coi là answer đạt hoặc loại khỏi mẫu số. Không sửa records/score lịch sử.
Snapshot có câu hỏi và unverified draft: chỉ giữ trong artifact local/ignored,
không log hoặc đưa nguyên bộ lên frontend. [Contract/receipt](../../docs/operations/workflow-failure-diagnostics-20261010.md).

```powershell
uv run --locked --offline pytest packages/eval_harness/tests/test_failure_snapshots.py -q -p no:cacheprovider
```

## T110A/B — protocol development EmpirioLabs (10/10/2026)

`protocol-freeze` khóa mẫu metadata-only + eligible/family IDs, protocol/scorer/
judge prompt hashes và profile dự kiến trước outputs. Không đọc `.env`, gọi model
hoặc tự duyệt gold. [Protocol để duyệt](../../docs/evaluation/empiriolabs-development-protocol-v1.md).

```powershell
uv run --locked --offline edu-law-eval protocol-freeze --output-dir tmp/t110/protocol-v1
uv run --locked --offline pytest packages/eval_harness/tests/test_development_protocol.py -q --basetemp=tmp/t110/pytest -p no:cacheprovider
```

Output: `sample/sample.json`, sample manifest, `protocol.md`, `protocol-manifest.json`.
Status vẫn DEVELOPMENT_PROTOCOL_PENDING_REVIEW, không held-out/human-reviewed.
T110C cần audit granularity B1/B2/B3/T115 và user review; manifest không chứng
minh environment của runner thực tế trùng profile. `validate_run_pairs` giữ đủ
Cartesian product method/case, không bỏ workflow errors. Folder có results hoặc
source/sample/protocol/scorer drift bị từ chối; chọn folder mới thay vì overwrite.
CLI comparison lịch sử chưa chuyển EmpirioLabs; không chạy lệnh Modal để đo API mới.

T103: `coverage-calibration --dataset docs/evaluation/coverage-calibration-v1.json
--output-dir tmp/t103/calibration-v1 --confirm-live-api` chấm48source-checked
controls (24positive24negative), không phải gold/human reviewed/held-out.
Labels chỉ ở eval; prompts chỉ question/requirement/requestedDocs/evidence.
Freeze/hash/durable START/FINISH, no silent retries; FAIL skip selector/gap.
[Plan/gates](../../tasks/verified-coverage-plan.md). Wrapper
`apps/modal_qwen/evaluate-coverage.ps1` tự stop/verify cả2GPUapps trong finally.

T103 COMPLETE:48calls/184hash auditPASS;6/24negative falseSUPPORTED,
22/24positive complete support; gateFAIL, downstream skip.1129tests PASS,
GPU0 lúc13:08VN08/10. [Results](../../docs/operations/verified-coverage-20261008.md).
Chọn output directory mới cho thí nghiệm mới; không sửa completed input/labels.

T102: thêm `--span-references` vào `requirement-support-saved`; wrapper
`evaluate-support.ps1 -SpanReferences -OutputDir tmp/t102/saved-v3` cung cấp
credential/cleanup. `-SpanReferences -Fresh -OutputDir tmp/t102/fresh-v3` đo
actualrouter và same-trace FUSED cho100 inputs/87grounded. Không đổi scorer,
gold chỉ dùng sau selection. [Policy/gates](../../tasks/span-support-plan.md).

T102 COMPLETE: saved522/fresh300 canonical records, source/permutation audits
PASS; fresh87grounded+13N/A mỗi method/no runtime errors. Gain chưa đủ để
promote, default DISABLED. [Results](../../docs/operations/span-support-20261007.md).
Để chạy thí nghiệm mới, chọn output directory mới; không ghi đè completed runs.

## Saved evidence rerank ablation — T98

`evidence-rerank-saved` nhận `--candidates`, `--source-dir`, `--output-dir` dưới
tmp và `--confirm-live-api`. Chỉ gửi question + visible evidence sang Qwen;
rebuild canonical context/score trước API. Mỗi exact input một START/FINISH
receipt; resume không gọi lại input đã FINISH. Pending interruption fail closed.
Report ORIGINAL/RELEVANCE/FACET_COVERAGE riêng; Hybrid unchanged, Hierarchy-only.
Text/units/coverage giữ nguyên; không phải đo retrieval/router mới hoặc answer.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/rerank-evidence.ps1 -OutputDir tmp/t98/saved-rerank-v3
uv run --locked --offline pytest packages/rag_engine/tests/retrieval/test_evidence_reranking.py packages/eval_harness/tests/test_saved_evidence_reranking.py -q --basetemp=tmp/t98/focused -p no:cacheprovider
```

Wrapper luôn stop/verify Modal trong finally; completed report tại `tmp/t98/saved-rerank-v3`.
`evaluate-retrieval.ps1 -RerankMode RELEVANCE|FACET_COVERAGE` dùng opt-in ở lần
đo mới qua router thật. Các bộ đã xem là development, không held-out.

T98 B đủ 100×3, 87×3 scored và 13×3 N/A. B không xác nhận tăng điểm của A;
giữ rerank mặc định DISABLED. Audit counterfactual trên context B tách riêng
tác dụng thứ tự, xác nhận giảm do rerank; hậu kiểm relevance không chọn lại mode.
[Protocol/kết quả/chi phí](../../docs/operations/evidence-reranking-20261006.md).

## Dataset sau gộp T95

Đo mới dùng `data/benchmarks/gold-300-candidates-v1.json`: pilot v2 ở 1–200,
v8 ở 201–250, scenario v9 ở 251–300; đủ 268 câu grounded. Nội dung giữ nguyên,
caseId của hai bộ 50 đổi theo thứ tự mới; provenance/mapping được lưu riêng.
CLI retrieval/quality-check mặc định bộ 300; offline `retrieval-rescore`
mặc định bản pilot gốc trong `output/archives/benchmark-history-20261006/`
để giữ annotation của kết quả cũ. Chọn output folder mới khi đổi dataset;
hash/checkpoint mismatch vẫn bị từ chối. [Danh mục](../../data/benchmarks/README.md).
Verification đường dẫn và gộp offline: `uv run --locked --offline pytest
packages/eval_harness/tests -q --basetemp=tmp/t95/pytest-eval -p no:cacheprovider`.

## T86 — Router diagnostic và full-answer comparison

Retrieval thêm `--include-router-only`: cùng scorer 2.2, bỏ clarification riêng
để chẩn đoán router; điểm production vẫn ADAPTIVE. `answer-comparison` chạy mọi
grounded candidate trên BOOKRAG_ONLY/ADAPTIVE/HYBRID_ONLY với gate chung, chỉ ép
grounded branch. Independent DeepSeek judge báo ba score và Strict 3/3 riêng
runtime verifier. Candidate chưa reviewed, không gọi automated score legal accuracy.
Public `run_candidate_answer_case` và `summarize_candidate_answers` tái sử dụng
runner cũ; retrieval score mới lấy canonical visible fragments giống scorer 2.2.
Checkpoint/source hashes phải khớp, NO_ANSWER giữ 0, judge failures báo incomplete.

```powershell
uv run --locked --offline edu-law-eval retrieval-comparison --candidates data/benchmarks/gold-300-candidates-v1.json --output-dir tmp/gold300-v1/retrieval --include-hybrid --include-router-only --confirm-live-api
uv run --locked --offline edu-law-eval answer-comparison --candidates data/benchmarks/gold-300-candidates-v1.json --output-dir tmp/gold300-v1/answers --env-file .env --confirm-live-api
uv run --locked --offline pytest packages/eval_harness/tests -q --basetemp=tmp/t86/pytest-eval
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Tạo `tmp/t86` trước pytest. Credential wiring/cleanup xem `apps/modal_qwen/README.md`.

### T86E — Chấm saved answers với input nhất quán

`run_saved_answer_judgment` trong `saved_answer_judgment.py` chỉ chấm câu trả lời
và context đã lưu; không tạo workflow, không gọi router/generator hay GPU Modal.
Mỗi full system/user judge prompt và canonical citation metadata khác biệt được
chấm một lần trong batch. Input giống hệt nhau dùng cùng điểm, giữ mẫu số 50
cho mỗi variant; abstain tính 0, evaluation failure làm report INCOMPLETE.
Giữ model/rubric/reference/context policy của source run, không selective rejudge.

```powershell
uv run --locked --offline edu-law-eval answer-judge-consistent --source-dir tmp/t86/answer-scenario50-v2 --output-dir tmp/t86/answer-scenario50-consistent-judge-v3 --env-file .env --confirm-live-api
uv run --locked --offline pytest packages/eval_harness/tests/test_judge_consistency.py packages/eval_harness/tests/test_saved_answer_judgment.py packages/eval_harness/tests/test_saved_judge_recovery.py packages/eval_harness/tests/test_consistent_judge_cli.py -q --basetemp=tmp/t86/pytest-judge-consistency
```

Lệnh đầu gọi API judge có phí dù dùng `uv --offline` (cờ này chỉ ngăn uv tải
dependency). Chỉ resume khi manifest/dataset/runtime/judge/evaluator hashes khớp.
Raw source artifact giữ nguyên; output riêng chứa lineage, groups, cases, report
và durable START/FINISH receipts. Request gián đoạn chiếm một trong tối đa hai
attempts mỗi input; resume replay receipt đã có, không lấy điểm tốt nhất. Từ chối
output mất manifest, symlink/hardlink/reparse hoặc artifact không phải regular file.
[ADR-0055](../../docs/decisions/0055-consistent-judge-inputs.md) và
[plan/verification](../../tasks/evidence-grounded-clarification-evaluation-plan.md).

## Baseline lịch sử sau migration BookRAG

`edu_law_eval.legacy_retrieval` giữ Hybrid/Hierarchical-v4.2 để tái lập phép đo.
`legacy_workflow` giữ policy BOTH và bộ chọn evidence 4/12 của workflow lịch sử,
nhưng dùng chung generator/verifier hiện hành, không copy pipeline trả lời.
Hai namespace này không được API runtime import. Quality-check runner hiện gọi
public `AdaptiveWorkflow.run`: clarification → router → Hybrid hoặc Hierarchy/
BookRAG → generation/verifier, lấy final evidence của luồng thực sự chạy và
resolver của bundle. BookRAG chỉ là nhánh Hierarchy, không phải toàn hệ thống.
Runner không ép nhánh; mặc định vẫn là mẫu 40 câu.
Phân biệt báo cáo candidate development với held-out/gold đã duyệt.


## Scorer T50A/T50C trên fixture/development

`src/edu_law_eval/retrieval_scoring.py` là scorer thuần cho requirement groups
`anyOf`/`allOf`. Recall@5, MRR@5 và Context Precision@5 vẫn chỉ dùng tối đa năm
unit đầu để so sánh công bằng; `finalContextRecall` đo riêng coverage trên toàn bộ
context thật sự gửi generator. `FinalContextUnit.text` phải là
text thực sự gửi generator **sau** khi cắt budget; `coveredExcerpts` chỉ được tính
khi excerpt còn nguyên trong text đó. `score_retrieval_case` trả Recall@5, MRR@5
và fixed-slot Context Precision@5; unit chưa có nhãn relevance làm Precision
`INCOMPLETE`, không biến thành 0. `summarize_retrieval` lấy trung bình theo case.
Đây là protocol group-recall mới, không thay hoặc so trực tiếp với pilot ID-recall
v1–v5 đã lưu.

`src/edu_law_eval/answer_judge.py` nhận một `JudgeInput` đã review, ẩn tên cấu
hình/model sinh và chấm pointwise Citation/Reasoning/Conclusion 0/1. Metadata
citation được đối chiếu với Clean Tree qua `SourceLookup` trước khi gọi judge;
invalid citation buộc Citation=0. Expected non-grounded là `NOT_APPLICABLE`,
grounded không có answer là `NO_ANSWER` với ba điểm 0, còn lỗi provider/JSON sau
hai lần thử là `EVALUATION_FAILED` và làm summary `INCOMPLETE`. PRE_VERIFIER và
POST_VERIFIER luôn tổng hợp riêng. Runtime `CitationVerifier` không phải judge này.

`src/edu_law_eval/judge_provider.py` tạo `DeepSeekChatSettings` riêng cho judge:
API chính thức `deepseek-flash`, non-thinking, `temperature=0`, `max_tokens=2048`.
Có thể truyền settings vào `DeepSeekOpenAIChatClient` rồi truyền provider đó vào `AnswerJudge`;
`judge_config_manifest` chỉ chứa model/decoding/prompt SHA-256, không có API key.
Không có CLI tự động gọi live trong lát này. Unit test dùng fake provider và
HTTP mock, không đọc `.env` hoặc gọi mạng.

Code scorer nằm trong `packages/eval_harness/`, test trong `tests/`. Test/nháp
ghi `tmp/`; báo cáo đánh giá đã khóa về sau ghi `data/reports/` kèm manifest/hash
theo T50. Chưa có gold QA/T59 protocol/T59A human calibration đã khóa, nên các
scorer này **chưa tạo kết quả benchmark cuối**.

## Development quality check 40 câu

Lệnh dưới đây lấy mẫu phân tầng 40 candidate bằng seed cố định, chạy chatbot hiện
hành, chấm Recall@5 trên đúng evidence context cuối và gọi judge độc lập để chấm
Citation/Reasoning/Conclusion cùng Strict 3/3 ở stage `POST_VERIFIER`:

```powershell
uv run edu-law-eval development-quality-check `
  --candidates data/benchmarks/gold-300-candidates-v1.json `
  --output-dir tmp/gold300-v1-quality-40-seed-20260925 `
  --seed 20260925 `
  --env-file .env `
  --confirm-live-api
```

Lệnh có gọi API thật và checkpoint từng case vào `case-results.jsonl`; chạy lại cùng
thư mục sẽ bỏ qua case đã hoàn tất. `sample-manifest.json` lưu seed, hash nguồn và
độ phủ; `report.json` và `summary.md` là kết quả tổng hợp. Vì nguồn vẫn là
`CANDIDATE_UNREVIEWED`, output chỉ là chẩn đoán development, không được gọi là
benchmark cuối hoặc tự đổi trạng thái candidate. Context Precision@5 để
`INCOMPLETE` khi chưa có nhãn relevance cho các unit không thuộc gold.

Nếu report có `EVALUATION_FAILED`, chấm lại đúng answer/context đã checkpoint mà
không gọi lại chatbot:

```powershell
uv run edu-law-eval retry-development-quality-judges `
  --output-dir tmp/development-quality-check-40-seed-20260925 `
  --env-file .env `
  --confirm-live-api
```

Lượt retry dùng tối đa ba attempt mỗi case và ghi `judgeRetry` vào `report.json`.

Nếu judge báo `INPUT_TOO_LARGE`, phải chấm lại **toàn bộ answer outputs** bằng cùng
policy context giới hạn, không chỉ chấm lại các case lỗi:

```powershell
uv run edu-law-eval rejudge-development-quality-answers `
  --output-dir tmp/development-quality-check-40-seed-20260925 `
  --env-file .env `
  --confirm-live-api
```

Policy `FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE` giữ final top-5 dùng cho retrieval và
thêm mọi unit mà answer thực sự trích dẫn để deterministic citation validation không
đánh sai citation ngoài top-5. Report ghi tên policy, lý do và số context unit từng case.

Các lần chạy v1–v4.1 cần `output/archives/legacy-processed/` (local/ignored).
Config/R2 lock lịch sử không đổi hash; đường dẫn artifact truyền qua CLI phải
trỏ đến archive. Xem ADR-0028 và `data/README.md`.
Report v1–v4.1 đã chuyển đến `output/archives/legacy-reports/` (ADR-0029).
CLI mặc định đọc report lịch sử từ đây và ghi kết quả chạy lại vào `tmp/`;
không ghi đè snapshot đã khóa.

## Pilot matched reranker trước benchmark (ADR-0022)

```powershell
$env:HF_HUB_OFFLINE='1'
uv run edu-law-eval hierarchical-pilot `
  --standard-config configs/retrieval/standard-v1-3.yaml `
  --development-manifest data/benchmarks/development-v1-1.manifest.json `
  --hierarchical-config configs/retrieval/hierarchical-v4-2-v1-3-matched.yaml `
  --graph data/processed/clean-graph-v4-2.json `
  --mapping data/processed/entity-tree-mapping-v4-2.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/review-correction-v4-2.json `
  --output tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched.json
```

Dùng model cache/index đã có, không gọi LLM API. Lần repeat đổi output thành
`tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched-repeat.json`; control dùng
config `hierarchical-v4-2-v1-3.yaml` và output
`tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-control.json`. So sánh bằng:

```powershell
uv run edu-law-eval compare-hierarchical-pilots `
  --baseline tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-control.json `
  --candidate tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched.json `
  --output tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-comparison.json
```

Không dùng các lệnh này để phê duyệt R2. Khi thư mục pytest mặc định bị Windows
khóa, dùng `--basetemp=tmp/matched-reranker-tests -p no:cacheprovider`; các test
publication yêu cầu output dưới vùng `tmp/` được phép, không dùng thư mục tùy ý.

## Graph v5 matched development (ADR-0023)

Giữ nguyên Standard/index/Tree và các tham số matched v4.2; chỉ đổi binding
Graph/Mapping/Redirect sang v5:

```powershell
uv run edu-law-eval hierarchical-pilot `
  --standard-config configs/retrieval/standard-v1-3.yaml `
  --development-manifest data/benchmarks/development-v1-1.manifest.json `
  --hierarchical-config configs/retrieval/hierarchical-v5-v1-3-matched.yaml `
  --graph data/processed/clean-graph-v5.json `
  --mapping data/processed/entity-tree-mapping-v5.json `
  --redirects data/processed/entity-redirects-v5.json `
  --isolate-audit data/graph_extraction/bookrag-v5/er-runs/a905a8c1afba79f1/review/ownership/f807898714829003/isolate/final-review.json `
  --output tmp/hierarchical-rag-pilot-v5-embedding-v1-3-matched.json
uv run edu-law-eval compare-hierarchical-pilots `
  --baseline tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched.json `
  --candidate tmp/hierarchical-rag-pilot-v5-embedding-v1-3-matched.json `
  --output tmp/hierarchical-rag-pilot-v4-2-v5-embedding-v1-3-comparison.json
```

Repeat chỉ đổi tên output thành `hierarchical-rag-pilot-v5-matched-repeat.json`;
hai run có cùng result signature. Trên 16 grounded dev, Recall@5 v5 = 0,7500,
v4.2 matched = 1,0000; comparison `REVIEW_REQUIRED` với 5 hồi quy. Đây là
đánh giá truy hồi development, không phải gold QA hay phê duyệt R2 mặc định.

## Chạy bộ sửa lỗi review v4.2

```powershell
uv run edu-law-eval hierarchical-pilot `
  --standard-config configs/retrieval/standard-v1-3.yaml `
  --development-manifest data/benchmarks/development-v1-1.manifest.json `
  --hierarchical-config configs/retrieval/hierarchical-v4-2-v1-3.yaml `
  --graph data/processed/clean-graph-v4-2.json `
  --mapping data/processed/entity-tree-mapping-v4-2.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/review-correction-v4-2.json `
  --output tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3.json
```

Manifest development v1.1 chỉ đổi liên kết Tree sau migration đã chứng minh ID và
local text giữ nguyên; 22 câu và nhãn review vẫn là bộ development cũ, không có
benchmark mới. `--isolate-audit` trong lệnh này khóa review correction thay cho
isolate plan lịch sử; không ngụ ý review toàn bộ graph.

Metric hiện hành: exact required evidence hoặc `coveredNodeIds` do retriever đưa
vào text; không tính node con bất kỳ là đủ evidence của node cha. Acceptable
evidence được tính relevance/MRR, không tự thay các required evidence của Recall.
Đây là retrieval coverage, không phải Citation/Reasoning/Conclusion Score của
câu trả lời. Không so trực tiếp metric mới với các report dùng prefix matching
mà bỏ qua thay đổi giao thức. Config Graph/Mapping/Tree/redirect không khớp sẽ
bị chặn trước khi mở Qdrant/encoder.

Package định nghĩa schema development/benchmark/SFT và kiểm tra leakage giữa các
split. Development set được phép dùng để chọn cấu hình; benchmark sau khi khóa chỉ
được dùng cho final evaluation.

T20 dùng pilot so sánh chunk/dense/lexical/fusion trên development set. T22 chạy
direct retrieval report trên Qdrant index đã khóa; cả hai report dẫn xuất nằm trong
`data/reports/` và không được dùng benchmark test.

T30 chạy paired pilot Standard–Hierarchical và chỉ chấp nhận split `DEVELOPMENT`:

```powershell
uv run edu-law-eval hierarchical-pilot
```

Report tách Recall@K, relevance MRR và structural-context MRR; mỗi evidence giữ
node/trang/retrieval trace. Result signature khóa config, graph/mapping, index
manifest, dependency và implementation nhưng loại latency để rerun có thể so sánh.
Review mẫu R2 nằm tại `docs/status/r2-pilot-review.md`.

R2-v2 chạy trên Graph v4.1 và khóa cả redirect/selective cleanup plan trong result
signature:

```powershell
uv run edu-law-eval hierarchical-pilot `
  --hierarchical-config configs/retrieval/hierarchical-v4-1.yaml `
  --graph output/archives/legacy-processed/clean-graph-v4-1.json `
  --mapping output/archives/legacy-processed/entity-tree-mapping-v4-1.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/selective-isolate-cleanup-plan-v4-1.json `
  --output tmp/legacy-reports/hierarchical-rag-pilot-v4-1.json
uv run edu-law-eval compare-hierarchical-pilots
```

Hai lần chạy v4 phải giữ cùng result signature; latency được báo nhưng không thuộc
signature. Review nằm tại `docs/status/r2-v2-pilot-review.md`, còn khóa kỹ thuật
`configs/retrieval/r2-lock-v2.json` giữ trạng thái `READY_FOR_USER_APPROVAL` cho
tới khi người thực hiện phê duyệt.

## Kiểm tra

```powershell
uv run pytest packages/eval_harness/tests -q
uv run ruff check packages/eval_harness
uv run mypy packages/eval_harness/src
```
# Paired retrieval trên Modal

T84 dùng protocol **2.2-fragment-visible-context**: chỉ credit node khi toàn
excerpt hoặc mọi source fragment có mặt trong text. Tiêu đề ARTICLE không thay
toàn điều; fragment có thể nằm ở nhiều evidence units của cùng document.
Chấm lại artifact trước bằng cùng protocol, không gọi model:

```powershell
uv run --locked --offline edu-law-eval retrieval-rescore --hybrid-artifact tmp/t82/retrieval-paired.json --comparison-dir tmp/t83/retrieval-bookrag-adaptive-20261004 --output-dir tmp/t84/before-rescored-final
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1 -OutputDir tmp/t84/retrieval-current -IncludeHybrid
```

Kết quả T84 đóng băng trước sửa generation nằm ở
`tmp/t84/retrieval-improved-v2-20261004/`; baseline chấm lại cuối ở
`tmp/t84/before-rescored-final/`. Generation đổi code dù không tham gia retrieval
vẫn làm source hash khác; chọn folder mới khi đo lại, không ghi đè/resume run cũ.

`--include-hybrid` thêm baseline Hybrid-only vào cùng manifest/checkpoint;
Adaptive vẫn dùng router production. Mỗi variant phải có đủ cùng 181 cases.
Report có paired comparisons với Hybrid, fallback cause và retrieval diagnostics.
Không so số 2.1 lịch sử trực tiếp với 2.2. Test/lint/types tại
[T84](../../tasks/evidence-first-adaptive-improvement-plan.md).

Lệnh lịch sử T83 (giữ nguồn đã đo trong archive sau T94):
`edu-law-eval retrieval-comparison --candidates output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json --output-dir tmp/t83/retrieval-bookrag-adaptive-20261004 --confirm-live-api`
đo mọi grounded case bằng BookRAG-only và Adaptive qua router production, dừng
trước generator/verifier. Dùng process environment QWEN_REMOTE, không đọc dotenv.
Launcher DPAPI: `powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1`.
Checkpoint có manifest hashes, selected text/node IDs, candidate IDs, trace/tokens
và scores; `--retry-errors` chỉ chạy lại lỗi và lưu attempts cũ. Câu bị
clarification/general vẫn được tính zero retrieval; service errors khiến run
INCOMPLETE. Precision chưa đầy đủ; candidate chưa phải human-reviewed gold.
Verification: các lệnh tại [T83](../../tasks/router-aware-retrieval-evaluation-plan.md).

## T99: bounded diagnostic and saved classifier ablation

`edu-law-eval retrieval-oracle` validates canonical saved three-method contexts
and reports a bounded subset diagnostic at five units. Gold is used only for
offline scoring, never by the runtime scorer. `cross-encoder-smoke` checks
synthetic relevance, repeatability and complete long-passage windows;
`cross-encoder-saved` measures paired ORIGINAL/VIETNAMESE_RERANKER for all three
methods, with frozen hashes, exact-input deduplication and durable API receipts.
The latter two commands require `--confirm-live-api` and process credentials.
Use the [Modal wrapper](../../apps/modal_reranker/README.md) so GPU cleanup runs
in `finally`. These are development diagnostics, not held-out legal accuracy.
Verification commands are in [T99](../../tasks/vietnamese-reranker-improvement-plan.md)
and `pyproject.toml` (`vietnamese-reranker-*`).

Saved A is complete/negative; no fresh confirmation was run after gate failure.
[Results and audits](../../docs/operations/vietnamese-reranker-20261007.md).

## T100: exact-baseline facet selection replay

```powershell
uv run --locked --offline edu-law-eval facet-selection-saved --candidates tmp/t97/input-201-300.json --source-dir tmp/t97/retrieval-201-300-20261006 --output-dir tmp/t100/saved-v1
```

This command makes no model calls. It validates every saved canonical context,
reconstructs every Book-routed FUSED evidence list exactly from planner/graph
trace/scope, then compares production FACET_COVERAGE with FUSED. Hybrid contexts
and source Adaptive routes remain fixed. Gold is used only after selection by
the unchanged scorer. Inputs/code are hash-bound; changed inputs require a new
output directory. The report includes paired Recall@5/MRR@5/full recall,
per-case full-coverage losses and UTF-8 bytes. These development cases are not
held-out data. [Plan/gate](../../tasks/facet-evidence-selection-plan.md).

Saved T100 is COMPLETE / NEGATIVE_SAVED; fresh confirmation skipped by gate.
[Results/audits](../../docs/operations/facet-evidence-selection-20261007.md).

## T101: saved requirement/support ablation

`requirement-support-saved` validates all three saved methods canonically,
then applies the public requirement planner/support selector to Book-routed
contexts only. Adaptive routes and Hybrid evidence stay fixed. New requirement
queries are generated but are not retrieved in this first ablation. Gold enters
only the unchanged scorer. Receipts key exact role/model/settings/schema/messages,
cache failed calls too, reject interrupted START receipts, and preserve raw
responses for auditing. No best-of or automatic repair by evaluation scores.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-support.ps1 -OutputDir tmp/t101/saved-v2
```

The wrapper supplies DPAPI process credentials and stops both GPU apps in
`finally`, including failure paths. Check cleanup receipts and report before
claiming completion. Defaults/gates: [T101](../../tasks/requirement-support-plan.md).

`evaluate-support.ps1 -Fresh -OutputDir tmp/t101/fresh-v1` runs the actual
three-method retrieval workflow on all100 inputs, including13N/A. The
`--include-support-counterfactual` flag restores the pre-support input order
from the same trace, preserving new-planner retrieval and router decisions.
Runtime errors have no canonical score and remain INCOMPLETE; no saved-context
imputation or paid error retries are enabled. Full verification:1,074tests,
Ruff/strict mypy166files/PowerShell parse PASS before the frozen fresh run.

T101 COMPLETE / NEGATIVE_FRESH_OPERATIONAL:300records,32planner errors,
canonical/permutation/hash audits PASS, both GPU inventories empty. Scores
on70/72 successful grounded cases are conditional and cannot be presented as
a gain on all87 cases. Mode remains DISABLED; gap/answer skipped by gate.
[Full report](../../docs/operations/requirement-support-20261007.md).
# T104 — Frozen random50 và full answers

`answer-sample` chạy offline, quota theo tỷ lệ và unique families, đủ styles,
source forms/years và >=8 multi-document. Seed/hash/IDs khóa trước model calls.

```powershell
uv run --locked --offline edu-law-eval answer-sample --candidates data/benchmarks/gold-300-candidates-v1.json --output-dir tmp/t104/sample --size 50 --seed 20261008
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-answer.ps1 -Candidates tmp/t104/sample/sample.json -OutputDir tmp/t104/answers-v1 -IncludeNonGrounded -DeferJudging
uv run --locked --offline edu-law-eval answer-judge-consistent --source-dir tmp/t104/answers-v1 --output-dir tmp/t104/judge-v1 --env-file .env --confirm-live-api
```

Raw deferred scores là placeholder `DEFERRED_JUDGING`, không dùng báo điểm.
Chỉ report judge-v1 cho điểm; non-grounded N/A, behavior riêng. Wrapper luôn
stop/verify cả hai GPU trong finally và giữ stable FUSED/all experiments OFF.
Candidate data là development chưa được người duyệt độc lập.
## T111A — QC candidate và phiếu rà offline

`benchmark_qc.audit_candidate_cases` kiểm schema, node/doc/path/hash/page/quote,
tham chiếu AND/OR và cặp/họ cần rà; không đánh giá đúng pháp lý.
`benchmark_review.prepare_benchmark_qc` xuất packet/hash manifest trong thư mục
run mới dưới `tmp/`, dùng đúng Tree truyền vào (không aggregate child nodes).
Không đọc `.env`, gọi provider, sửa dataset hoặc tự duyệt gold/held-out.

```powershell
uv run --locked --offline edu-law-eval benchmark-qc --candidates data/benchmarks/gold-300-candidates-v1.json --output-dir tmp/t111/my-new-qc --prior-inputs data/benchmarks/development-v1.jsonl docs/evaluation/benchmark-qc-t116-prior-questions-v1.json --usage-ledger docs/evaluation/benchmark-usage-ledger-v1.json
uv run --locked --offline pytest packages/eval_harness/tests/test_benchmark_qc.py packages/eval_harness/tests/test_benchmark_review_packet.py -q -p no:cacheprovider --basetemp=tmp/t111/my-new-tests
uv run --locked --offline ruff check packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/eval_harness/src
```

Outputs: `report.json`, `issues.json`, `review-sheet.json`, `review-packet.md`,
`manifest.json`. Tất cả review rows ban đầu `PENDING`, reviewer null, có case hash.
Ledger `DEVELOPMENT_REUSED` ghi exposure của nguồn, không nói toàn300 đã chạy;
không có ledger thì `UNKNOWN`, vẫn không held-out. T111B phê duyệt riêng.
[Contract](../../docs/specs/benchmark-qc-review-v1.md),
[receipt](../../docs/operations/benchmark-qc-t111-20261013.md).

## C2A — Offline exact-input verifier replay

`saved_verdict_audit.audit_saved_verdicts` validates frozen T118 inputs and explicit
AI core-review labels, then replays saved verifier responses only when every
message/schema and final verdict matches. No network, dotenv, retrieval, writes
or live fallback; errors/clarification retain the original all-row denominator.
The comparison is core-only targeted development review, not Strict accuracy.

```powershell
uv run --locked --offline python -m edu_law_eval.saved_verdict_audit --freeze tmp/t118/sources-first-freeze-proposed.json --source tmp/t118/sources-first-live-20261013 --labels docs/evaluation/c2-t118-core-verdict-labels-v1.json
uv run --locked --offline pytest packages/eval_harness/tests/test_saved_verdict_audit.py -q -p no:cacheprovider --basetemp=tmp/c2-new-tests
```

[Audit and limits](../../docs/operations/c2-saved-verdict-audit-20261013.md).

## T117B3a — v6 diagnostic gate/freeze

`v6_smoke_gate.review_v6_smoke` retains guarded output errors and semantic
failures as diagnostic outcomes, but rejects infrastructure, lineage, model,
parity, context/web failures and methods without a grounded PRE draft.
`diagnostic_protocol.DiagnosticExecution` is an opt-in reporting hook; v5 default
acceptance remains unchanged. No query-time legal guards are relaxed.

`v6_protocol.freeze_v6_protocol` creates a fresh hash-bound offline snapshot of
the approved sample, runtime/data and native baseline inputs. CLI does not load
credentials or call models. `run_v6_smoke` is the public capped execution API;
it requires explicit live opt-in, frozen baseline identity and real web driver.

```powershell
uv run --locked --offline python -m edu_law_eval.v6_protocol validate --protocol-dir tmp/t117/protocol-v6-20261013
```

Freeze PASS is not smoke/model/legal PASS. [Receipt and commands](../../docs/operations/v6-gate-freeze-20261013.md).

## T117B3c1 — downstream receipt and generation policy

`v6_receipt.validate_v6_receipt` rehashes the accepted 13/10 smoke artifacts and
replays its gate against the original records/journal. `v6_development` owns a
separate evaluation-only execution overlay and reuses the common runner with
the 6400-call generation budget; the query runtime remains unchanged. The
reservation belongs to the original protocol, not a caller-selected output.
Every one of the 200 planned rows survives errors/stops, with PRE/POST retained.

```powershell
uv run --locked --offline python -m edu_law_eval.v6_development receipt
uv run --locked --offline pytest packages/eval_harness/tests/test_v6_receipt.py packages/eval_harness/tests/test_v6_development.py -q -p no:cacheprovider --basetemp=tmp/v6-downstream-new-tests
uv run --locked --offline ruff check packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/eval_harness/src
```

These commands read no credentials and perform no inference. Do not create the
production execution overlay or invoke the generation API yet: independent
judge attempt-cap enforcement and fixed12 source-freeze/execution are the
remaining B3c dependencies. `judgeMaxCalls=720` is reserved policy, not an
implemented judge transport budget. No live CLI action is exposed.
[Contract](../../docs/specs/v6-downstream-execution-v1.md).
