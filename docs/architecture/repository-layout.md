# Quy chuẩn tổ chức repository

## F26 — bộ chấm chung capability-v1 (13/11/2026, ADR-0121)

Không thêm package. Gói con `eval_harness/src/edu_law_eval/capability/`:
- `dataset.py`: nạp bộ khóa, kiểm sha256 với `data/benchmarks/capability-v1.commitment.json`, suy gold F08/F10, cặp ẨN/LỘ.
- `run_contract.py`: contract đầu ra `capability-run-v1` cho năm hệ thống.
- `evidence_coverage.py`: recall căn cứ trong ngữ cảnh cuối, theo văn bản, đúng quy chế.
- `legal_location.py`, `citations.py`: vị trí pháp lý và parser trích dẫn dùng chung.
- `tree_index.py`: đổi trích dẫn thành node, tìm node mà mỗi đơn vị ngữ cảnh chứa.
- `answer_scoring.py`: điểm từng câu bằng `AnswerJudge` (profile `REQUIRED_CLAIMS_V1`, thêm vào `answer_judge.py`), riêng
  T9 bằng `MeaningJudge`.
- `judge_journal.py`: journal, trần call, phát lại.
- `report.py`: tổng hợp theo năng lực và so ghép cặp.
- `pipeline.py`: điều phối chấm và ghi file.
- `cli.py`: CLI mỏng `python -m edu_law_eval.capability.cli`.

Test ở `packages/eval_harness/tests/test_capability_*.py` (fixture `capability_fixture.py` dùng văn bản node thật của cây,
không chứa nội dung bộ câu). [Spec](../specs/capability-v1-scoring-spec.md).

## T166 — thí nghiệm graph chia vùng theo quy chế: đã gỡ (29/10/2026)

Kết quả âm (`tasks/plan.md` T166), user yêu cầu gỡ: không còn module `graph_partition.py`, cờ
`ADAPTIVE_GRAPH_PARTITION` hay harness `t166_graph_partition.py`. Receipt đo giữ ở `tmp/t166/partition/` (không
commit).

## T165 — dọn code/data đã bỏ (27–28/10/2026, user chốt)

Không thêm package. Đã gỡ: `apps/modal_qwen`, `apps/modal_reranker`, `rag_engine/serving/`,
`rag_engine/reranking/{host,windows,classifier}.py`, `configs/llm/`, Graph v5 (`graph/entities/gradient_*`,
`graph/publication/gradient_*`, `cli/gradient_commands.py`, config `*-v5*.yaml`) và 60 module eval T82–T139/T158 ngoài
phần harness T140–T164 cần. `apps/` còn `api/`, `web/`. `rag_engine/reranking/` chỉ còn `contracts.py` (client
`retrieval/cross_encoder.py`). Dữ liệu không dùng chuyển sang `D:\archive-KLTN\data\` (ngoài repo); `tmp/` T71–T139 nén
trong `output/archives/tmp-history-*.tar.gz`. Các mục bên dưới nhắc tới những đường dẫn này là lịch sử.
[Receipt](../operations/workspace-cleanup-20261028.md), [data/README](../../data/README.md).

T151 bổ sung offline (23/10/2026): `eval_harness/gold_reference_f1.py` chứa metric tham chiếu gold và CLI mỏng
`python -m edu_law_eval.gold_reference_f1`; test tại `packages/eval_harness/tests/test_gold_reference_f1.py`.
Đầu ra riêng ở `tmp/t151/gold-reference-f1-20261023-verified/`; không sửa scorer/relevance chính hoặc runtime.

Tổng quan hệ thống, workflow và hai nhánh truy xuất (ảnh chụp 20/10/2026):
[system-overview.md](system-overview.md).

## T163C — nhánh Hierarchical duyệt Graph v3 (24/10/2026, ADR-0114)

Không thêm package. Module mới `rag_engine/retrieval/bookrag/graph_walk.py` (toán tử duyệt cạnh Graph v3 theo intent,
profile `GRAPH_V3_WALK`). Đổi trong module sẵn có: `bookrag/structure.py` (`insert_units`, `covered_nodes`,
`fill_versions` dùng chung), `bookrag/relations.py` (`mark_added`), `rule_graph/graph_v3.py`
(`GraphIndex.ordered_anchors`), `rule_graph/graph_v3_release.py` (`tree_sha256`), `workflow/answer_augmentation.py`
(`build_graph_v3_map`, profile `GRAPH_V3_MAP_*`), `workflow/routing.py` (router `V7`, từ 09/11 profile phục vụ dùng `V10_1` theo ADR-0120; `TAXONOMY_ROUTES`),
`workflow/contracts.py` (`ReasoningType`, `RouteDecision.reasoning_type`), `workflow/runtime.py`/`engine.py` (nối
profile). Chẩn đoán offline `eval_harness/t163_walk_offline.py`; receipt dưới `tmp/t163/walk/`.

## T163B — Legal Rule Graph v3 (24/10/2026, ADR-0114)

Không thêm package. Gói `rag_engine/retrieval/rule_graph/`: `graph_v3.py` (contract `GraphEdge`, cạnh dẫn chiếu tất
định, nhập L4, `GraphIndex.connected`, mẫu audit), `graph_v3_links.py` (đề xuất cạnh bằng model, 1 call/Điều),
`graph_v3_verify.py` (kiểm cạnh với toàn văn Điều đích, rubric `strict`/`taxonomy`), `graph_v3_release.py` (publish/nạp
release bất biến). CLI mỏng `cli/rule_graph_v3_commands.py` (`edu-law-rag rule-graph-v3-*`). Cổng 0 LLM:
`eval_harness/t163_graph_gate.py`. Build dưới `data/reports/t163-legal-rule-graph-v3/` (vòng 1 ở gốc, vòng N ở
`round-N/`), release dưới `data/indexes/legal-rule-graph-v3-<ngày>/` (cả hai gitignore).

## T163A — benchmark v2 (23/10/2026, ADR-0114)

Không thêm package. `eval_harness/benchmark_v2.py` (kiểm hợp đồng taxonomy, chuyển v1 → v2, chọn tất định, split
phân tầng, gói duyệt) + CLI `edu-law-eval benchmark-v2-build|review|split`. Dữ liệu nguồn của benchmark v2:
`data/benchmarks/edu-law-benchmark-v2-taxonomy.md`, `edu-law-benchmark-v2.schema.json` và thư mục
`data/benchmarks/v2-authoring/` (`relabel-v1.json` nhãn câu cũ, `new-cases-v1.json` câu mới, `revisions-v1.json` sửa
nội dung câu cũ có lý do). Build đọc Tree để đặt trang evidence theo fragment. Bản nháp dựng dưới
`tmp/t163/`; bản khóa ở `data/benchmarks/edu-law-benchmark-v2.json` (+ manifest, lock, split-v1). Bộ v1 ở
`data/benchmarks/archive/v1/` (giữ byte); đường dẫn tập trung ở `eval_harness/benchmark_paths.py`.
v2.1 (`benchmark_corrections.py`, `benchmark-v2-correct`) sửa câu có lý do trên v2; v2.2 (`benchmark_subset.py`,
`benchmark-v2-subset`, selection `v2-authoring/subset-v2.2.json`) là tập con 300 câu của v2.1, giữ nguyên dòng/split.
v2.3 (`benchmark-v2-correct` trên v2.2 với `v2-authoring/corrections-v2.3.json`) sửa câu chữ 54 câu. **v2.3 là benchmark hiện
hành** (user 28/10); `t163_native_offline` đọc v2.3, F9 ghim v2.1 theo freeze, graph_gate giữ v2.

## T161 — Legal Rule Graph v2 + Rule-Chain (22/10/2026, ADR-0112)

Không thêm package. Mở rộng gói `rag_engine/retrieval/rule_graph/` (đọc được release 1.0):

- `contracts_v2.py`: record schema `legal-rule-graph/2.0` — L2 `ConceptRelation`, L3 `RuleLink`, L4 `VersionEdge`
  hai trục S/N (ADDED/REMOVED ghi `counterpartDocument`), `aggregate_normative`.
- `ontology.py`: L2 — cặp ứng viên tất định (lồng nhãn, khớp hệ quả→điều kiện), gán nhãn theo lô, bỏ chu trình NARROWER.
- `versioning.py`: L4 — nhãn bề mặt bằng code, đơn vị gọi model, Điểm suy ra, ADDED/REMOVED, tổng hợp nhãn Điều.
- `chains.py`: L3 — đơn vị family nguồn → quy tắc đích qua khái niệm + L2, trích nguyên văn hai đầu.
- `release_v2.py`: collect (kiểm lại mọi record), mẫu audit phân tầng, publish bất biến (sao nguyên file cha), loader.
- CLI: `cli/rule_graph_v2_commands.py` (`edu-law-rag rule-graph-v2-*`), chỉ gọi API công khai; output build dưới
  `data/reports/t161-legal-rule-graph-v2/`, release dưới `data/indexes/legal-rule-graph-v2-<ngày>/`.
- Cổng G0 (0 LLM): `eval_harness/t161_graph_gate.py` với fixture `data/benchmarks/t161-version-checks-v1.json`;
  kiểm trôi judge: `eval_harness/t161_judge_drift.py`. Bộ câu chuỗi: `data/benchmarks/rule-chain-v1.json` + manifest.

## T159 — Version-Aware Adaptive RAG / V-BookRAG (20/10/2026, ADR-0111)

Không thêm package. Module mới, mỗi module một trách nhiệm:

- `rag_engine/workflow/version_plan.py`: bộ xác định phiên bản `R(q) → (V_q, mode)` và gắn `V_s` cho câu con; bọc
  `question_scope` (hàm `requested_documents` nay là public), là nguồn duy nhất cho mọi consumer phiên bản.
- `eval_harness/version_leakage.py`: chỉ số rò rỉ phiên bản (hàm thuần).
- `eval_harness/t159_version_leakage.py`: harness E1 đọc receipt đã lưu, output dưới `tmp/t159/`.

- `rag_engine/workflow/plan_axes.py`: E4 — `PlanProfile`, category suy từ `reason` của router + `mode` phiên bản.
- `eval_harness/bookrag_official_version.py`: E2 — bậc LABELED/VMASK/EDIFF bọc `bookrag_official_runtime`.
- `eval_harness/t159_version_e3.py`, `eval_harness/t159_router_planner_e4.py`: harness E3/E4, output dưới `tmp/t159/`.

Đổi trong module sẵn có (cùng trách nhiệm): `retrieval/contracts.py` (`PlannerHint`), `bookrag/planner.py`
(`QueryPlanner.decompose`), `bookrag/retriever.py` (`_plan`), `bookrag/operators.py` (`document_filter`,
`subquery_scope`), `workflow/routing.py` (`route_with_plan`), `workflow/engine.py` / `runtime.py` (cờ
`ADAPTIVE_BOOKRAG_VERSION_SCOPE`, `ADAPTIVE_BOOKRAG_EDIFF`, `ADAPTIVE_PLAN_PROFILE`, tham số `version_ablation`),
`eval_harness/t158_official_bookrag.py` (arm bậc thang, `--import-from`).

## T157 — BookIndex v3, BookRAG theo paper (20/10/2026, ADR-0109)

Không thêm package. Module mới trong `rag_engine/retrieval/bookrag/`, mỗi module một trách nhiệm:

- `bookindex.py`: BookIndex v3 = Tree + Legal Rule Graph v1 + GT-Link, đồ thị duyệt LRG, mục lục.
- `concept_linking.py`: toán tử Extract (câu hỏi/entity → concept).
- `bookindex_operators.py`: Selector, Graph_Reasoning, Skyline, Filter_Range, arm ablation; dùng chung
  `text_scores`/`query_scope`/`select_from_trace` của `operators.py`.
- `relations.py`: dẫn chiếu, mapping phiên bản, mở rộng Chương, đa dạng Điều theo intent (dùng lại `structure.py`).
- `planner.py`: thêm `BookIndexPlanner` (planner v3 + Select_by_Section) và `complete_with_repair`.

Phía workflow: `workflow/map_reduce.py` (bước Map), profile `MAP_REDUCE_V1` trong `answer_augmentation.py`,
router `V6` trong `routing.py`, nối `ADAPTIVE_BOOKRAG_PROFILE` trong `runtime.py`. Đo offline:
`eval_harness/t157_bookindex_offline.py`, output dưới `tmp/t157/`.

## T150 — Legal Rule Graph v1 (18/10/2026, ADR-0104)

Không thêm package. Gói con mới `rag_engine/retrieval/rule_graph/`, mỗi module một trách nhiệm:

- Nền tảng:
  - `contracts.py`: record của schema `legal-rule-graph/1.0`.
  - `numbers.py`: đọc số tiếng Việt trong trích dẫn.
  - `tree.py`: view chỉ đọc của Tree, family dùng lại `EvidenceFamilyIndex`, phạm vi được trích.
  - `validation.py`: kiểm quote, số, ID theo Tree.
  - `calls.py`: ledger DeepSeek, retry và điểm dừng, `RESUME` có ghi chú.
- Các bước build:
  - `vocabulary.py`: khái niệm dùng chung.
  - `rules.py`: rule card theo family.
  - `references.py`: dẫn chiếu và ngoại lệ.
  - `alignment.py`: mapping phiên bản.
- Release:
  - `release.py`: biên dịch, STOP theo bậc, mẫu audit, publish bất biến, loader kiểm hash.
  - `audit_sheet.py`: bảng audit dễ đọc.
- Phía workflow:
  - `workflow/rule_context.py`: khối `ruleGraph` cho profile `RULE_GRAPH_V1`, chỉ ở nhánh BookRAG.
  - `workflow/rule_check.py`: phép so ngưỡng tất định và kiểm mâu thuẫn cho profile `RULE_CHECK_V1` (T150K).
  - Biến môi trường `ADAPTIVE_RULE_GRAPH_BUNDLE`.
- CLI: `cli/rule_graph_commands.py` (`edu-law-rag rule-graph-*`), chỉ gọi API công khai.
- Đo dev: `eval_harness/t150_rule_graph_dev.py` (`--candidate RULE_GRAPH_V1|RULE_CHECK_V1`).
- Output build ghi dưới `data/reports/t150-legal-rule-graph/`; release ghi dưới
  `data/indexes/legal-rule-graph-v1-<ngày>/`.
- Schema: [legal-rule-graph-v1-schema](../specs/legal-rule-graph-v1-schema.md).

## T151–T152 — thinking DEEP và tập bổ sung BookRAG (19/10/2026, ADR-0105/0106)

- `eval_harness/t151_thinking_dev.py`: đo cặp thinking OFF/ON (chỉ DEEP) trên dev; `diagnostic_budget.py` có
  `allow_deep_thinking` (mặc định vẫn từ chối provider có thinking).
- `eval_harness/t152_stress_pilot.py`: đo retrieval Hybrid/BookRAG/V4 trên tập bổ sung.
- `eval_harness/t151_heldout.py`: held-out một lần cho T151 (freeze phải trùng freeze dev).
- `rag_engine/retrieval/bookrag/structure.py`: toán tử STRUCTURED_V1 (ADR-0107); `eval_harness/t153_structured_offline.py`
  đo offline G1/G2.
- `eval_harness/t153_g3_offline.py` (G3, 0 LLM) và `eval_harness/t153_g4.py` (G4 trên held-out mới).
- Dữ liệu: `data/benchmarks/bookrag-stress-v2.json` + `.manifest.json` (45 câu đã gộp vào benchmark chính, ADR-0108).
- Dữ liệu: `data/benchmarks/bookrag-stress-pilot-v1.json` và `.manifest.json` (nhóm câu, DEV, hash, ghi chú duyệt).
  Gold-300 không đổi.

## T140 — khắc phục điểm nghẽn Adaptive (16/10/2026, ADR-0098)

Không thêm package. Module mới, mỗi module một trách nhiệm:

- `rag_engine/retrieval/family_hybrid.py`: Hybrid FAMILY_V1 (dense + BM25 + RRF
  trên legal family của bundle T128), `HybridProfile`, settings
  `configs/retrieval/family-hybrid-v1.yaml`.
- `rag_engine/retrieval/bookrag/families.py`: thêm `is_bare_article_title`;
  `selection.py`: `HierarchyOrder` (RELEVANCE_V1 OFF, không promote).
- `rag_engine/workflow/clarification.py` + `clarification_grounding.py`:
  `ClarificationProfile.APPLICABILITY_V1`; `routing.py`: `RouterProfile.V2`;
  `grounded.py`: `GroundedAnswerProfile.COMPACT_V2`. Runtime đọc profile qua
  `ADAPTIVE_*_PROFILE`/`ADAPTIVE_HIERARCHY_ORDER`, mặc định giữ bản cũ.
- `eval_harness/evaluation_split.py` (split dev/held-out),
  `offline_branch_eval.py` (grid Hybrid / replay Hierarchy, 0 LLM, chỉ dev),
  `t140_dev_retrieval.py` (đo live dev), `t140_dev_answer.py` (đo đáp án dev),
  `native_parity.py` (gate T140R, 0 LLM), `bookrag_native.py` (nạp BookRAG native từ
  checkout ngoài, client planner Qwen) và `t140_retrieval_compare.py` (so sánh
  retrieval 100 câu T140S), `t141_retrieval300.py` (freeze + so sánh 300 câu T141;
  artifact dưới `tmp/t141/`). `rag_engine/workflow/article_merge.py` sở hữu gộp Điều
  ngắn (ADR-0099). Artifact T140 chỉ ghi dưới `tmp/t140/`;
  manifest split ở `data/benchmarks/t140-split-v1.json`.

## T139 — maintenance và bỏ training/ACD (16/10/2026)

ADR0097 loại khỏi phạm vi các module/thí nghiệm training và ACD; không thêm
package thay thế. `scripts/maintenance/cleanup-workspace-20261016.ps1` là công
cụ vận hành inventory → exact-target delete → protected hashes/receipt, không
chứa RAG business logic. Receipt tại `tmp/t139/`; delete/move failures gom
`_delete-manually-20261016/` kèm manifest gốc nếu không di chuyển được.
Model/index/raw experiment không được phân loại rác chỉ vì kích thước lớn.

## T138 — retrieval-only report at evaluation boundary (16/10/2026)

`eval_harness/retrieval_benchmark.py` owns the answerable sample freeze, offline
preflight, approved bounded orchestration and report export for native B1/B2/B3
and actual routed Adaptive. Reuses sampler/native adapter/citation bridge,
DiagnosticBudget and scorer owners; never generates answers or modifies serving
paths. Tests in eval_harness/tests, all generated artifacts under tmp/t138.

## T136 — fixed controls at evaluation boundary (16/10/2026)

`typed_clarification_protocol.py` owns the new exclusive freeze/approved144slot
order. `typed_clarification_experiment.py` owns orchestration and all-observed
safety/three-profile gate; reuses fixed-context, physical budget, source-audit
owners rather than answer logic. Tests live under eval_harness/tests. No new
app, runtime/env/HTTP flag, retriever or model. T135 remains experimental OFF.

## T135 — typed clarification at existing workflow boundary (15/10/2026)

`rag_engine/workflow/typed_clarification.py` owns a private wire and deterministic
mode/source/caller-reference compiler. It reuses source_references and existing
grounded clarification guards. Agent/engine/factory default OFF; common native
baselines copy the same trusted option. No new app/provider/HTTP configuration.

`eval_harness/saved_workflow_diagnostics.py` also owns full offline clarification
replay/accounting; artifacts go to tmp/t135. T136 source packet preparation
reuses question_bound_protocol.build_fixed_control_contexts; no new retrieval
or annotation pipeline. Active T128 bundle and gold/scorer remain unchanged.

## T134 — bound-file audit, existing controls runner (15/10/2026)

`eval_harness/source_audit_transport.py` owns UTF-8 request/response/ready hashes
and explicit operator submission; it never generates correctness labels.
Existing answer_led_protocol/experiment owners accept only the approved T134
identity in addition to historical T130C. No second workflow or provider client.
New reservations/raw audits/freeze stay under tmp/t134; default runtime LEGACY
and the39 workflow/recipe inputs remain byte-identical to the T130C freeze.

## T133 — offline mapping review owner (15/10/2026)

`rag_engine/retrieval/bookrag/mapping_audit.py` accounts for forward/reverse/
native-global pairs and replays the existing T128 node/source review. It reuses
data_audit/full_review/bundle owners; no serving branch, model or publisher.
Raw inventory/priority packets go to data/reports/t133-mapping-review-20261015;
primary authored review notes live in configs/data/bookrag-mapping-review-20261015.json.
The auditor never labels matching as fresh semantic approval. Tests live in
rag_engine/tests/retrieval/test_mapping_audit.py. T128 mapping stays unchanged
unless a source-confirmed defect warrants a separately recorded correction.

## T132C — current-data measurement, existing evaluation owners (15/10/2026)

Branch protocol/runner/execution/report/CLI owners now accept the allowlisted
T132C experiment identity; T121A remains the historical default. No alternate
generation/retrieval business logic. Artifacts/reservations live only in tmp/t132c;
the report rescoring raw snapshots reuses the canonical retrieval scorer, and
method-blind source audit packets are separate from private bindings. No API or
serving layout change. Commands/tests live in eval_harness README and pyproject.

## T130C — experimental common answer decision owners (15/10/2026)

`rag_engine/workflow/answer_led.py` owns typed four-status drafts, shared-source
compilation and presentation; `answer_led_review.py` owns a combined decision
review; `answer_led_execution.py` owns bounded repair/outcome aggregation.
Engine/factory opt-in stays LEGACY by default, same profile for native baselines.
`diagnostics.py` dispatches tagged private drafts. Existing source/citation and
arithmetic validators remain authoritative, not copied into a new validator.
`eval_harness/answer_led_protocol.py` owns fresh controls/freeze;
`answer_led_experiment.py` owns stage A/B accounting/source-audit gates.
Fixed-context builder/preparer are public extractions from existing eval owners.
Generated artifacts stay in tmp/t130c; authored controls in docs/evaluation.
REST/SSE/web share the additive missingFacts contract; no new HTTP profile switch.

## T130/T131/T132A — read-only diagnostic owners (15/10/2026)

`eval_harness/saved_workflow_diagnostics.py` owns saved case/call-stage accounting,
shared judge-input re-preparation and schema/source replay. It reuses the existing
judge lineage auditor rather than adding a scorer or provider client.
`rank_stage_diagnostics.py` owns bounded diagnostic profiling and same-family
rank views; actual selection/scoring remain with production owners. New tests
live in eval_harness/tests; generated receipts/query vectors stay under tmp/t130
and tmp/t131. No runtime/gate/index change; candidate implementation remains open.

## T129 — data-impact measurement, no answer-pipeline change (15/10/2026)

`eval_harness/graph_impact_protocol.py` owns metadata-only sample/freeze;
`graph_impact_replay.py` owns local source-vector validation and saved-plan replay;
`graph_impact_run.py` owns fresh bounded orchestration using existing public
factories/native/common workflow/scorer/judge. Artifacts only `tmp/t129/`.
`workflow/runtime.py` accepts an optional trusted typed BookRAG config, preserving
the default and all guards. `v6_judgment.py` permits only a lower explicit cap.
Package-local tests and README commands cover new contracts; no business logic
in one-off scripts, no model/architecture/prompt changes or legacy batch resume.

## T128 — exhaustive source review and immutable vector overlay (15/10/2026)

`rag_engine/retrieval/bookrag/full_review.py` owns source packets, explicit
primary decisions, per-record hash/coverage validation and allowlisted graph
patches. It does not automatically judge semantics. `full_release.py` owns scope
integrity, local pinned entity-vector overlays and full-review publication.
`data_review.publish_review_release` is the shared atomic staging/validation/
rename owner for both T127 and T128, not a second publisher implementation.
Tests: `test_full_graph_review.py`, `test_full_graph_release.py` and existing
data-review/data-audit tests; no provider or benchmark IDs in runtime logic.

Authored notes: `configs/data/bookrag-full-review-20261015-notes.json`.
Receipts/packets/ledger/seal: `data/reports/t128-full-graph-review-20261015/`.
Active immutable bundle: `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`.
Parent/original preserved; activation is only the retrieval YAML pointer (ADR0092).

## T127 — historical scoped audit, active pointer superseded by T128

`rag_engine/retrieval/bookrag/data_audit.py` owns pure all-record integrity and
Unicode-aware source alignment; `bundle_audit.py` binds the actual immutable
release/citation/native tree to review packets. `data_review.py` applies an
explicit source-bound review ledger and stages/validates/renames a new release;
it does not edit the old bundle or activate config itself. Tests are package-local.
Receipts/ledger live in `data/reports/t127-tree-graph-audit-20261015/`, PDF renders
in ignored `tmp/pdfs/t127-20261015/`. No provider, gold IDs or runtime legal rules.
T127 release history and old consumer limits are documented in ADR0091; ADR0092
and the section above own the current pointer/full review coverage.

## T113E shared profile and bounded comparison (14/10/2026)

The newer opt-in T121B modules (15/10) are `workflow/source_reference_models.py`,
`source_references.py`, `source_reference_resolution.py`: wire/compiled types,
request-local catalogs and two-attempt adapter. Private capture/reader remains
in `diagnostics.py`; engine/runtime propagate the flag, not public API schemas.
Eval `source_reference_protocol.py` and `source_reference_experiment.py` reuse
fixed-context execution/budget/reporting owners with explicit profile and old
defaults preserved. Tests are package-local; generated snapshots/freezes/journals
stay under `tmp/t121b/`. No benchmark IDs or legal annotations enter runtime.

`rag_engine/workflow/question_bound.py` owns one Vietnamese question/fact/source
policy and pure request-local frame; `source_catalog.py` reuses source witnesses.
`retrieval/sources.py:resolve_own` preserves intrinsic nodes before presentation
aggregation, without changing resolve/selection. Engine/runtime and common native
workflows inherit the same opt-in, default OFF; no eval imports into query-time.
`eval_harness/question_bound_protocol.py` owns literal controls/freeze reconstruction;
`question_bound_experiment.py` owns exclusive bounded execution and pure audit/gate.
Its module CLI only calls package APIs; tests stay in their package test folders,
recipe in docs/evaluation, generated freezes/journals under ignored tmp/t113e.

## T121A branch-contribution harness (14/10/2026)

`eval_harness/branch_ablation.py` owns experimental identities and forced dispatch;
`branch_ablation_protocol.py` freezes authored/untracked source and immutable inputs;
`branch_ablation_execution.py` owns bounded serial call accounting;
`branch_ablation_runner.py` binds reservations and sealed generation/judge artifacts;
`branch_judge_audit.py` replays saved wire output through the existing judge locally;
`branch_ablation_report.py` preserves unknowns and shared paired statistics.
`branch_ablation_pipeline.py` only orchestrates public APIs. Tests stay in
eval_harness/tests, raw artifacts ignored under tmp/t121a. No eval imports into
query-time runtime, no duplicate retriever/generator/scorer implementation.

## T113D shared source boundary (14/10/2026)

`rag_engine/workflow/source_witness.py` là owner của bounded evidence index,
canonical identity/page và visible-frame proof; clarification/generation/verifier/
arithmetic tái dùng, không sao chép guard hoặc import eval vào runtime.
`providers/diagnostics.py` giữ safe source reason qua exception adapters. Không
thêm package/provider/retriever hoặc đổi Tree/Graph/Mapping. Primary assembly
và secondary full-fragment visibility không thay literal own-node quote contract.
[Contract](../specs/t113d1-shared-source-boundary-v1.md).

## T113C source witnesses (14/10/2026)

`rag_engine/workflow/source_witness.py` sở hữu literal whitespace matcher và
canonical ownership binding. `clarification_grounding.py` giữ typed requirements/
release và private proof spans; `clarification.py` nối callback, không đưa witness
vào public response. `providers/diagnostics.py` chứa safe constraint exceptions và
rejection events; `workflow/structured.py` giữ tối đa hai attempts. Không thêm
retriever, provider, package hoặc script business logic; tests synthetic trong
`rag_engine/tests/workflow/`, replay/receipt dẫn xuất ở ignored `tmp/t113c/`.
[Contract](../specs/t113c-source-witness-v1.md).

## V6 downstream evaluation (14/10/2026)

B3c2 bổ sung `v6_sources.py` cho metadata selection/literal packet;
`v6_fixed.py` cho một initial draft+verifier trên12contexts;
`v6_judgment.py` cho saved-input LEGACY judge/caps/dedupe;
`paired_statistics.py` cho bootstrap theo family, `v6_report.py` cho aggregate
giữ mẫu số; `v6_pipeline.py` là entrypoint nối các public package APIs.
Tests offline trong eval_harness/tests, sources/raw/journals ignored dưới tmp/t117;
source review receipt ở docs/operations. Không sửa business logic query-time.

`eval_harness/v6_receipt.py` kiểm identity và replay accepted smoke, không chấm
chất lượng đáp án. `v6_development.py` sở hữu execution overlay evaluation-only,
preflight/reservation/generation policy; tái dùng common runner/diagnostic budget.
Không sửa runtime snapshot đã qua smoke. CLI chỉ gọi offline package APIs;
tests ở eval package, production overlay/reservation chưa tạo trước khi hoàn tất
judge/fixed12 dependencies. Không tạo package hay thư mục placeholder mới.
[Contract](../specs/v6-downstream-execution-v1.md).

## V6 diagnostic gate/freeze (13/10/2026)

`eval_harness/v6_smoke_gate.py` giữ acceptance thuần, riêng với legal quality.
`v6_protocol.py` quản lý approved doc/sample/runtime snapshots, preflight và
exclusive bounded smoke API; CLI chỉ gọi offline freeze/validate API.
Existing `diagnostic_protocol.py` nhận reporting hook opt-in, v5 default giữ.
Không đổi business logic query-time hoặc copy common/native workflow.
Tests ở eval package; artifacts ignored dưới `tmp/t117/protocol-v6-20261013`.
[Contract](../evaluation/empiriolabs-development-protocol-v6.md).

## C2A saved verifier replay (13/10/2026)

`eval_harness/saved_verdict_audit.py` sở hữu read-only hash/lineage validation và
offline exact-input response replay; CLI module chỉ gọi package API. Không nối
live provider hoặc sửa online workflow. Explicit AI core labels ở
`docs/evaluation/c2-t118-core-verdict-labels-v1.json`, report ignored dưới `tmp/c2/`.
Tests trong eval package; original T118 artifacts/freeze không ghi đè.
[Receipt](../operations/c2-saved-verdict-audit-20261013.md).

## T118 fixed-context presentation (13/10/2026)

`rag_engine/workflow/source_presentation.py` là serializer thuần lossless; không
chọn nguồn hoặc quyết định support. Các role/runtime/common chỉ nối Python
opt-in default OFF. `eval_harness/fixed_presentation.py` quản lý typed case stage,
same-context freeze, serial paired order và exclusive reservation; tái dùng
diagnostic budget/journals, không gọi retrieval hoặc judge. CLI module chỉ nối
package API. Recipe/obligations ở `docs/evaluation/t118-sources-first-controls-v1.json`,
raw artifacts ở ignored `tmp/t118/`; tests không mạng.
[Spec](../specs/t118-sources-first-presentation-v1.md).

## Shared contract v3 controls (13/10/2026)

`rag_engine/workflow/clarification_grounding.py` sở hữu typed release/provenance
contract; clarification, generator và verifier dùng chung conditional policy.
Runtime/common baseline chỉ nối policy, không thêm nhánh retrieval hoặc public
response type. `eval_harness/shared_contract_controls.py` freeze/run bốn câu
được duyệt bằng public runtime và diagnostic budget riêng 128/32; CLI module
chỉ orchestration. Câu/tiêu chí ở `docs/evaluation/shared-answer-contract-v3-controls.json`,
raw receipts và exclusive reservation dưới `tmp/t117/` (ignored).
Không đưa reference/expected answer vào online generation, không chạy lại v5.
[Contract](../specs/shared-answer-contract-v3.md).

## V5 diagnostic execution (13/10/2026)

`eval_harness/diagnostic_budget.py` đếm physical attempts trước transport, giữ
role/input/schema/selected assistant/usage receipts và typed stop. Module
`diagnostic_protocol.py` sở hữu approved hash-bound policy, per-freeze reservation,
serial pair order, runtime/input freeze và error/NOT_RUN denominators; generic
baseline comparison chỉ thêm injectable execution hooks, default không đổi.
`diagnostic_web.py` nối đúng một slot Adaptive qua API loopback và trình duyệt,
không nạp runtime khác hoặc gọi thêm request. `apps/web/live-e2e/` và
`playwright.live.config.ts` tách khỏi fake E2E; artifacts ignored trong tmp/t117.
CLI mỏng `diagnostic-v5` gọi package API; tests không mạng trong eval package.
`diagnostic_continuation.py` là explicitADR0082 six-slot receipt linkage, chỉ đọc
hash-bound original và giữ counter/deadline; không phải general resume/best-of.
[Approval](../decisions/0081-approved-v5-diagnostic-workflow.md).

## R1 frozen obligations / answer-owned judge witnesses (13/10/2026)

`rag_engine/workflow/answer_requirements.py` giữ typed target/dependency/anchor
catalog, immutable request ledger, planner và review contract thuần theo nguồn.
Engine/generator/verifier/runtime chỉ nối Python opt-in, không runtime gold.
`diagnostics.py` giữ ledger và raw caller trong private snapshot, không public API.
`eval_harness/answer_witness.py` kiểm checklist IDs, exact answer offsets/JSON;
`answer_judge.py` giữ versioned V3 prompt; freeze/run modules bind checklist và
bounded journals, không đổi historical JudgeInput. `requirements_controls.py`
là public offline fixture/freeze/replay API, CLI chỉ orchestration.
Authored recipes/checklists ở `docs/evaluation/t109-*` và `t116-witness-*`;
outputs/locks/attempt journals ignored dưới `tmp/t109` và `tmp/t116`, không
commit model/cache/gold shortcuts. Tests ở đúng workflow/eval package.
[Contract](../specs/t109-t116-next-mechanism-v1.md).

## T111A — offline candidate QC / review preparation

`eval_harness/benchmark_qc.py` là API thuần typed kiểm schema/evidence/reference
và duplicate proxies; `benchmark_review.py` quản lý safe paths, explicit Tree
resolver, usage provenance, hash snapshots và PENDING review packet. CLI
`benchmark-qc` chỉ orchestration; tests ở `test_benchmark_qc.py` và
`test_benchmark_review_packet.py`. Schema gốc vẫn ở `data/benchmarks/`; usage và
prior-question ledgers ở `docs/evaluation/`; artifact generated ignored dưới
`tmp/t111/`. Không nối QC vào chatbot runtime, không gọi provider hay promotegold.
[Contract](../specs/benchmark-qc-review-v1.md).

## T116D — instruction profile và conditional confirmation

Versioned generic prompt/consistency nằm trong `eval_harness/answer_judge.py`;
không đổi LEGACY default. `calibration_freeze.py` bind profile và
`judge_calibration_run.py` quản lý hai batch có điều kiện, manifest snapshot và
raw journals; CLI chỉ gọi public API. Tests thêm `test_judge_instruction_profiles.py`
và `test_conditional_calibration.py`. Fresh plan/fixture lưu trong
`docs/evaluation/judge-calibration-fresh-family-plan-v1.json` và
`judge-calibration-authored-fresh32-v1.json`; artifact vẫn ignored dưới `tmp/t116/`.
[Rà nguồn/gate](../operations/judge-calibration-t116d-prelive-20261013.md).

## T116B2/C — review freeze và calibration runner

`eval_harness/calibration_freeze.py` quản lý source/reference/approval/profile
bindings. `judge_calibration_run.py` giữ attempt journal và fixed-gate report;
CLI chỉ orchestration. ReviewerKind/AI_REVIEWED trong `judge_calibration.py` tách
ủy quyền AI khỏi HUMAN_REVIEWED, default deny. Tests nằm trong ba file
`test_delegated_calibration_review.py`, `test_calibration_freeze.py`,
`test_judge_calibration_run.py`. Artifact ignored dưới `tmp/t116/`; adjudication
trước outputs tại `docs/evaluation/judge-calibration-adjudication-20261012.json`.
Provider thuộc rag_engine chỉ thêm readonly decoding metadata và selected failed
assistant content cho private calibration journal, không thay decoding/runtime.

## Offline judge calibration preparation — T116A (12/10/2026)

`packages/eval_harness/src/edu_law_eval/judge_calibration.py` giữ typed seed/review
models, immutable blinded packet preparation và human-attestation/input-hash
readiness checks. Không gọi provider hoặc nằm trong runtime chatbot.
CLI `judge-calibration-prepare` chỉ gọi public preparation API; tests nằm trong
`packages/eval_harness/tests/test_judge_calibration.py`, packets dưới `tmp/t116/`.
Protocol/labels/threshold/live opt-in tách riêng, không lấy verifier PASS làm gold.
[Contract](../evaluation/judge-calibration-preparation-v1.md).

`calibration_pilot.py` chứa typed authored families/variants và public offline
assembly/QC; test `test_calibration_pilot.py`. Curated metadata và authored private
fixture nằm trong `docs/evaluation/judge-calibration-*-v1.json`; không runtime
lookup theo caseId. Packet sinh dưới `tmp/t116/review-pilot32-v1/`, proposed labels
tách khỏi blinded inputs và human review sheet. Không thêm retriever/model/nhánh.

## T109G3B premise-bound review (12/10/2026)

`rag_engine/workflow/premise_review.py` giữ indexed verbatim RULE/FACT catalog,
typed local review/schema và validators. `verification.py` chỉ orchestration/
projection về existing result; runtime/engine/common_baseline_workflow nối opt-in
development/defaultOFF. Tests ở package workflow và common contract parity;
không tạo nguồn mới hoặc sửa citation/scoring units.
[Contract](../specs/t109g3b-premise-bound-review-v1.md).

## T109 source-aware development (11/10/2026)

`rag_engine/workflow/source_selection.py` chọn nguyên Evidence từ candidate pool;
không chứa đáp án hoặc luật cố định. `verification.py` giữ rule quote binding.
`runtime.py` và `development_smoke_runtime.py` chỉ nối profile opt-in ADR-0066–0068;
default web chưa đổi. IDs/indices được caller kiểm ownership; scanning, isolated
review và private repair feedback không tạo nguồn hoặc đáp án. `engine.py` giữ
clarification-before-answer-focus boundary; native baseline preparers không dùng
Adaptive selector. Test synthetic độc lập ở `rag_engine/tests/workflow/` và
shared-contract parity ở `eval_harness/tests/`. [Receipt](../operations/t109-source-review-20261011.md).

## Bounded workflow/web smoke T109B (11/10/2026)

`rag_engine/workflow/development_smoke.py` giữ hard counter/journal/providers;
`development_smoke_runtime.py` giữ runtime composition/private WorkflowRun
receipts. `apps/api/development_smoke.py` chỉ opt-in/config wiring vào API hiện
có; không business logic hoặc production policy mới. Tests thuộc rag_engine và
query_api; artifacts/tmp ignored. [Receipt](../operations/provider-workflow-web-smoke-20261011.md).

## Role-schema smoke T109A (11/10/2026)

`rag_engine/workflow/provider_smoke.py` điều phối public agents hiện có và giới hạn
inference/receipt metadata; không chứa logic retrieval hoặc đáp án pháp lý riêng.
`rag_engine/cli/workflow_commands.py` chỉ cấp source canonical/provider rồi lưu
receipt mới dưới `tmp/` hoặc `data/reports/`. Test runner và CLI nằm tại package
rag_engine; command live opt-in không được gọi từ unit tests.

## Common heading presentation T110D (11/10/2026)

`eval_harness/common_evidence_presentation.py` giữ policy canonical heading-only
và hash; `common_baseline_workflow.py` nối cùng policy cho4methods, giữ raw/final
context riêng. `canonical_chunk_bridge.py` kiểm expanded metric text khớp policy
và giữ native part IDs. `rag_engine/workflow/engine.py` chỉ có callback opt-in
sau selection, không import eval hoặc bật ở web mặc định. Tests ở package eval;
protocol ở `docs/evaluation/`, snapshot v3 ở `tmp/t110/`, không commit artifacts.
[Decision/receipt](../operations/common-heading-presentation-20261011.md).

## Failure diagnostics T112 (10/10/2026)

`rag_engine/providers/diagnostics.py` giữ output-attempt instrumentation, allowlist
và hash/path sanitization; `providers/telemetry.py` giữ request-local metrics.
`workflow/diagnostics.py` giữ private context snapshot trước generation/verification/
repair; engine điều phối, không lưu raw exception hay snapshot vào public response.
`eval_harness/development_quality_check.py` serialize snapshot vào JSONL output
của runner; API chỉ expose metadata an toàn qua trace. Tests ở các package tương
ứng, artifacts `tmp/t112/` ignored. [Contract/receipt](../operations/workflow-failure-diagnostics-20261010.md).

## Independent coverage feasibility T103

`rag_engine/retrieval/coverage_verification.py` giữ one-requirement verifier/
strict span refs; chưa nối online runtime. `eval_harness/coverage_dataset.py`
kiểm source-bound controlled annotations, `coverage_calibration.py` giữ frozen
scoring/gate/receipts/resume. Dataset protocol ở `docs/evaluation/`; không gọi
gold hoặc thay active benchmark. CLI và `apps/modal_qwen/evaluate-coverage.ps1`
chỉ nối public API/auth/cleanup. Tests ở từng package, artifacts `tmp/t103/`.

## Span-reference experiment T102

`rag_engine/retrieval/span_support.py` annotate whole-text spans, validate IDs
và derive nguyên văn; reuse T101 AND selector, không đổi citation/retrieval units.
`eval_harness/saved_requirement_support.py` có public opt-in span_references;
CLI/Modal launcher chỉ nối API/config/cleanup. Tests ở package tương ứng,
generated receipts/reports tại `tmp/t102/` không commit.

## Rerank T98 (06/10/2026)

`rag_engine/retrieval/evidence_reranking.py` giữ question-only ranking/coverage
policy; BookRAG gọi opt-in sau selection. `eval_harness/saved_evidence_reranking.py`
giữ saved paired ablation/checkpoint/scoring, CLI chỉ gọi public API.
`apps/modal_qwen/rerank-evidence.ps1` chỉ nối credential/CLI/cleanup GPU;
artifact tại `tmp/t98/`, không commit output/cache. Tests ở hai package tương ứng.

## Dọn workspace T96 (06/10/2026)

Cache/test tmp, bản render và helper xử lý một lần đã được dọn theo
[receipt T96](../operations/workspace-cleanup-20261006.md).
Hồ sơ QC từ T88–T95 và release ZIP/backup được giữ tại
`output/archives/workspace-artifact-history-20261006/` (local/ignored).
JSON snapshot giữ nguyên byte và đường dẫn lịch sử; manifest T96 ánh xạ vị trí mới.
Kết quả retrieval/answer/judge còn dùng cho báo cáo giữ nguyên folder trong `tmp/`.
`tmp/pdfs/tectonic/bin/tectonic.exe` là compiler còn dùng, không phải rác.
Verifier bộ 300 ở `scripts/maintenance/verify_gold300_merge.py`; nó kiểm schema,
mapping/hash và tái dựng byte nguồn, không gọi LLM và không chấm tính đúng pháp lý.
Mục cần người dùng xử lý nằm trong `_delete-manually-20261006/README.md`, gồm cả
đường dẫn gốc bị Access denied nên không thể chuyển vào folder này.

## Benchmark gộp T95 (06/10/2026)

Dataset active duy nhất là `data/benchmarks/gold-300-candidates-v1.json`:
pilot200 v2 1–200, v8 201–250, scenario v9 251–300. Ba file riêng được
xóa theo yêu cầu sau kiểm tra; metadata gộp/provenance/ID mapping/verification
ở `docs/operations/gold-300-merge-20261006.*`. Lock v8 chuyển nguyên byte
vào archive T94. [Danh mục hiện hành](../../data/benchmarks/README.md).
Phần T94 bên dưới mô tả snapshot trước gộp, không phải danh mục active nữa.

## Benchmark hiện hành và lịch sử (T94 — 06/10/2026)

`data/benchmarks/` giữ ba candidate pilot200 v2/gold50 v8/scenario50 v9,
schema/standards, framework, approval lock v8 và development-v1 đang dùng bởi
CLI/test. [Danh mục](../../data/benchmarks/README.md) giải thích từng file.
Hồ sơ correction/audit và nguồn dataset của kết quả cũ được giữ nguyên byte
tại `output/archives/benchmark-history-20261006/` (local/ignored), mapping/hash
ở `docs/operations/benchmark-cleanup-20261006.manifest.json`. Kế hoạch lịch
trình giảng viên được chuyển về `tasks/thesis-schedule-history-20260907.md`.
Không có alias tự động từ gold cũ sang mới; chạy mới dùng output folder mới.

## Phân phối prototype v0.1.0

Code/config/test/tài liệu và corpus canonical nằm trong Git. Serving bundle và
dữ liệu regression dẫn xuất được đóng gói thành GitHub release asset có SHA-256;
model, cache, report và bản thảo `output/pdf/` giữ cục bộ. `scratch/` và `.Codex/`
là dữ liệu cá nhân bị ignore. Xem
[hướng dẫn release](../operations/github-release-v0.1.0.md).

## Layout hiện hành sau ADR-0043/0050/0051 (03/10/2026)

| Capability | Vị trí |
| --- | --- |
| Import/validate bundle, planner, dense/PPR/Skyline/family selection và encoder local | `packages/rag_engine/src/edu_law_rag/retrieval/bookrag/` |
| Hybrid dense/BM25/RRF core | `packages/rag_engine/src/edu_law_rag/retrieval/hybrid.py` |
| Flat index validation | `packages/rag_engine/src/edu_law_rag/retrieval/standard/validation.py` |
| Adaptive LLM router/dispatch hai retriever, Clarification/generation/verifier | `packages/rag_engine/src/edu_law_rag/workflow/` |
| Internal generation coverage theo requested document, local validation trước verifier | `packages/rag_engine/src/edu_law_rag/workflow/document_coverage.py` |
| Qwen query-time remote settings/client/factory; DeepSeek offline client giữ riêng | `packages/rag_engine/src/edu_law_rag/providers/` |
| Modal remote-v1 host contracts/profile/gateway/vLLM lifecycle (T81) | `packages/rag_engine/src/edu_law_rag/serving/` |
| Host contract/transport/cancellation tests offline | `packages/rag_engine/tests/serving/` |
| Modal SDK/image/L4/Volume/Secret deployment wiring | `apps/modal_qwen/main.py` |
| Windows DPAPI token → process environment → warm/smoke/API launcher | `apps/modal_qwen/client.ps1` |
| Windows DPAPI → public paired retrieval evaluation CLI | `apps/modal_qwen/evaluate-retrieval.ps1` |
| BookRAG-only/Adaptive/Hybrid-only retrieval checkpoint, scoring and comparison | `packages/eval_harness/src/edu_law_eval/retrieval_comparison.py` |
| Offline rescore saved contexts, source/hash checks, no model call | `packages/eval_harness/src/edu_law_eval/saved_retrieval.py` |
| Isolated deployment SDK dependency pin | `configs/llm/modal-requirements.txt` |
| SDK virtualenv lâu dài (ignored, Modal 1.6.0 đã cài) | `apps/modal_qwen/.venv/` |
| Token host mã hóa Windows current-user DPAPI (private, ignored) | `apps/modal_qwen/.credentials/remote-token.dpapi` |
| Baseline Hybrid/v4.2 để tái lập offline | `packages/eval_harness/src/edu_law_eval/legacy_retrieval/` |
| Adapter workflow/route lịch sử, không bind API | `packages/eval_harness/src/edu_law_eval/legacy_workflow/` |
| Index BookRAG hiện hành, giữ source/provenance/status | `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/` |
| Model local pinned (không commit) | `data/model_cache/bookrag-aiteamvn-dea33aa1/` |

Host GPU cũ đã gỡ. Contract client ở `docs/specs/remote-llm-inference-v1.md`;
Modal đã deploy/readiness/provider smoke theo ADR-0051; các gate còn lại xem
[báo cáo live](../operations/modal-qwen-verification.md);
[runbook](../operations/modal-qwen.md). Lịch sử ở `docs/archive/colab/`, artifact/snapshot tự xóa ở
`tmp/_delete-manually-colab-20261003/`.

`apps/modal_qwen/` là folder Modal ổn định. Môi trường SDK thử nghiệm
`tmp/t81/modal-cli/` đã xóa trong T96; SDK hiện hành là `apps/modal_qwen/.venv/`. Runbook hướng dẫn
tạo CLI virtualenv lâu dài trong app riêng; không move/copy business logic.
Evidence tạm hiện ở RAM theo lượt workflow; checkpoint dưới tmp chỉ là thiết
kế opt-in trong plan, chưa tạo capability/folder mới.

Runtime không đọc `D:/BookRAG`; evaluation adapter dùng chung Hybrid core, không
copy logic/import ngược evaluation trong runtime. `data/processed/` v4.2 là artifact
lịch sử/baseline, không được
xóa như cache. Snapshot migration chỉ ở `tmp/bookrag-integration-20261001/before/`.


Tài liệu này mô tả nơi một file **đang dùng** phải được đặt. Cấu trúc đầy đủ của
hệ thống tương lai nằm trong Specification; không tạo trước các thư mục rỗng chỉ
để giống sơ đồ đích.

## Nguyên tắc

Evaluation native-baseline boundary nằm trong `packages/eval_harness`:
`baseline_inventory.py` sở hữu read-only artifact/source audit;
`native_baselines.py` sở hữu CLI-serial public runtime loading với injected
encoder (từ 16/10: chỉ HybridRAG/GraphRAG; từ 10/11 user bỏ GraphRAG, `B3_GRAPH` chỉ còn để tái lập
lịch sử; thư viện `standard_rag` dùng chung là bản
tái tạo trong checkout ngoài `D:\base_line_KLTN\hybrid_RAG`, không nằm trong repo). Không copy retriever hoặc import evaluation ngược vào web/runtime.
`canonical_chunk_bridge.py` sở hữu metadata/visible-fragment bridge bảo toàn native
text và metric unit; `common_baseline_workflow.py` nối context-preparer vào workflow
chung; `baseline_comparison.py` sở hữu serial runner/freeze/paired artifacts,
`common_answer_judgment.py` tái dùng judge-input builder cho PRE/POST riêng.
`rag_engine/workflow/evidence_selection.py` định nghĩa optional `EvidencePreparer`;
engine mặc định không dùng override. Test theo package; artifact ở `tmp/t115/`,
không ghi vào checkout baseline bên ngoài. [Contract](../operations/baseline-common-workflow-20261011.md).

1. Tổ chức theo capability/package, không theo loại file chung chung.
2. Business logic có API rõ ràng nằm trong package; CLI và app chỉ wiring.
3. Test đi cùng package sở hữu hành vi đó.
4. Dữ liệu nguồn, dữ liệu dẫn xuất, cache và model artifact có vòng đời khác
   nhau nên không trộn chung.
5. Một khái niệm chỉ có một implementation đang hoạt động. Mã cũ đã được package
   thay thế phải xóa, không để hai pipeline song song.

## Cấu trúc hiện tại

Experiment Graph v5 (ADR-0023) đặt trong capability `graph/entities/`:
`gradient_contracts.py` sở hữu raw-input validation;
`gradient_preflight.py` kiểm nguồn legacy và ghi diagnostic audit;
`gradient_selection.py` sở hữu sigmoid/gradient prefix;
`gradient_state.py` sở hữu state/identity/merge transaction;
`gradient_vectors.py`, `gradient_backend.py`, `gradient_models.py` tách cosine,
model boundary và runtime local; `gradient_extraction.py` giữ prompt/parser;
`gradient_journal.py` giữ immutable call cache; `gradient_run.py` chạy extraction.
CLI mỏng `cli/gradient_commands.py` đăng ký trong dispatcher hiện có.
Test tương ứng tại `packages/rag_engine/tests/graph/entities/test_gradient_*.py`.
Contract ở `docs/specs/gradient-er-v5-contract.md`, audit dẫn xuất ở
`data/reports/graph-v5-input-audit.json`. Phần review/publication trong
`graph/publication/gradient_candidate.py`, `gradient_ownership.py`,
`gradient_isolate.py`, `gradient_isolate_review.py`, `gradient_publish.py`;
module isolate relation review tạo candidate và override hash-bound sau vòng
phản biện độc lập. Artifact sạch ở `data/processed/*-v5.json`, config matched
ở `configs/graph/traversal-v5.yaml` và `configs/retrieval/*-v5.yaml`. Không có
package phiên bản mới hoặc placeholder; code mới có marker
`BOOKRAG_V5_EXPERIMENT`.

Các module sửa lỗi ADR-0019 nằm đúng capability: `edu_law_data/source_order.py`
kiểm tra migration chỉ thêm thứ tự nguồn; `graph/publication/review_patch.py`
sở hữu rejection/hash contract và `correction_release.py` điều phối publication.
Không có script sửa JSON một lần chứa business logic.

Sửa lỗi trích xuất Tree theo trang PDF (26/10/2026): `edu_law_data/source_corrections.py` + lệnh
`edu-law data correct-clean-tree`; bản ghi sửa ở `data/interim_markdown/tree_audit/source-corrections-*.json`, kết quả
`data/processed/clean-tree-v1-2.json` và báo cáo trong `data/reports/`. Benchmark v2.1: `edu_law_eval/benchmark_corrections.py`
+ `data/benchmarks/v2-authoring/corrections-v2.1.json`.

Artifact sửa lỗi: `clean-tree-v1-1.json`, `clean-graph-v4-2.json`,
`entity-tree-mapping-v4-2.json` và `review-correction-v4-2.manifest.json` trong
`data/processed/`; bản gốc cùng mọi phiên bản trước giữ nguyên byte/hash tại
`output/archives/legacy-processed/` (ADR-0028), không còn nằm trong `data/processed/`.
Redirect v4.1
được tái sử dụng vì không đổi danh tính entity. Index riêng `data/indexes/standard-v1-1/`.

### Rà soát trước Giai đoạn 4 (2026-09-14)

Ba package đang có trách nhiệm tách biệt: `data_pipeline` xuất bản Clean Tree,
`rag_engine` sở hữu provider/retrieval/graph, `eval_harness` chạy kiểm tra development
và chứa scorer retrieval/answer độc lập với runtime verifier.
Không có module source nào được xác nhận là không dùng: mọi module Python hiện có
đều được tham chiếu bởi code hoặc test; `gradient_preflight.py` và
`correction_release.py` còn là các entry point vận hành được ghi trong README.
Config/artifact v1–v4.2 giữ làm baseline, provenance hoặc đối chứng; Graph/Mapping
v5 đã publish kỹ thuật nhưng chỉ là nhánh thử nghiệm, chưa thay baseline v4.2
trong Adaptive workflow. Không coi file dẫn xuất trong `data/processed/`,
`data/graph_extraction/` hay `data/reports/` là cache để dọn.

T31–T38 đã thêm capability workflow vào `packages/rag_engine/src/edu_law_rag/`
theo từng task, với test phản chiếu dưới `packages/rag_engine/tests/`. State,
Clarification, Routing, General, evidence focus, grounded answer và verifier đặt
trong `workflow/`, không đặt trong CLI, `graph/` hoặc `retrieval/`; CLI chỉ nối
API công khai. Provider FPT của Graph và query-time đều nằm trong `providers/`;
runtime workflow chọn ngân sách output compact chỉ sau khi evidence được thu hẹp
an toàn. ADR-0030 chỉ còn giá trị lịch sử; adapter và script local không còn thuộc
repo, cache model query-time local được loại khỏi cấu hình hiện hành. Report route FPT T34 là artifact lịch sử sau
ADR-0026, không suy ra gold từ kiểm thử fake-provider.

T45–T49 thêm `packages/query_api/src/edu_law_api/` giữ HTTP contract và test;
`apps/api/main.py` chỉ nối runtime. `apps/web/` là Next.js demo (cấu trúc UI: `apps/web/README.md`) với typed client,
UI và Playwright E2E. Frontend không chứa credential và chỉ gọi API cùng origin
qua loopback rewrite. Xem [API contract](../specs/adaptive-workflow-api-v1.md).

`providers/chat.py` khóa `DeepSeekChatSettings` và `DeepSeekOpenAIChatClient`
cho Graph extraction/review và judge offline vào model `deepseek-flash`;
query-time dùng `providers/remote.py` + `query_factory.py` theo ADR-0050.
`providers/workflow.py` giữ async adapter/fake dùng chung. Adapter
chuyển client đồng bộ sang worker thread, không sửa validation của Graph.
`providers/telemetry.py` chỉ ghi latency/token metadata theo request, không giữ
prompt/response. `workflow/evidence_selection.py` tách candidate retrieval khỏi
answer context và chọn fast/deep theo policy xác định; đây là business logic của
workflow, không nằm trong API/UI.
T36–T37 phải dùng `coveredNodeIds`
và provenance của Tree để kiểm citation; `Evidence.text` dạng aggregate tự nó
không chứng minh support hay applicability.

```text
edu-law-chatbot/
├── configs/
│   ├── data/                       # allowlist/cấu hình pipeline dữ liệu
│   ├── evaluation/                 # rubric/config development evaluation
│   ├── retrieval/                  # cấu hình retrieval đã khóa
│   └── graph/                      # cấu hình extraction/build entity graph
├── data/
│   ├── main_data/
│   │   ├── canonical/              # ba nguồn canonical bất biến
│   │   └── extraction_support/     # representation hỗ trợ, không tăng corpus
│   ├── interim_markdown/           # output dẫn xuất, local/ignored
│   ├── processed/                  # chỉ bộ Tree v1.1, Graph/mapping v4.2 và v5
│   ├── graph_extraction/           # candidate/review/provenance và _archive
│   ├── reports/                    # report v4.2/v5, route hiện hành, gold QC
│   └── indexes/                    # vector index/manifest dẫn xuất, local/ignored
├── docs/
│   ├── architecture/               # quy chuẩn và sơ đồ kiến trúc
│   ├── decisions/                  # ADR đã chấp thuận
│   ├── ideas/                      # giả thuyết nghiên cứu
│   ├── intent/                     # mục tiêu và phạm vi
│   ├── specs/                      # yêu cầu/contract đích
│   └── status/                     # snapshot triển khai có thể thay đổi
├── packages/
│   ├── data_pipeline/
│   │   ├── src/edu_law_data/       # implementation
│   │   └── tests/                  # unit/integration test của package
│   ├── rag_engine/
│   │   ├── src/edu_law_rag/
│   │   │   ├── providers/          # adapter LLM/provider, không chứa graph policy
│   │   │   ├── retrieval/          # contract, source, ranking, Standard/Hierarchical
│   │   │   ├── graph/              # entity, relation, review, publication, quality
│   │   │   ├── workflow/           # adaptive nodes, verifier, runtime wiring
│   │   │   └── cli/                # main và đăng ký command theo capability
│   │   └── tests/                  # phản chiếu providers/retrieval/graph/workflow/cli
│   ├── query_api/
│   │   ├── src/edu_law_api/       # HTTP contract, health, SSE và source allowlist
│   │   └── tests/                 # API contract tests không gọi mạng
│   └── eval_harness/
│       ├── src/edu_law_eval/       # schema, leakage, retrieval/answer scoring
│       └── tests/                  # schema/dataset tests
├── references/
│   └── papers/                     # bài báo tham khảo local, PDF không track Git
├── output/
│   ├── archives/                   # processed/report lịch sử + ZIP, local/ignored
│   └── views/                      # trang xem sinh cục bộ (Tree–Graph–Link), local/ignored
├── tasks/                          # plan và backlog
├── apps/
│   ├── api/                        # ASGI entrypoint mỏng
│   └── web/                        # Next.js App Router demo và browser tests
├── AGENTS.md
├── README.md
└── pyproject.toml
```

## Quy tắc đặt file

| File hoặc hành vi | Vị trí sở hữu |
| --- | --- |
| Inventory, routing, extraction PDF/Markdown, VLM batch | `packages/data_pipeline/` |
| Normalization, segmentation, Tree validator, Qwen audit/review-assistance workflow và clean publisher | `packages/data_pipeline/` |
| Allowlist và tham số pipeline dữ liệu | `configs/data/` |
| Tài liệu gốc đã khóa | `data/main_data/` |
| Markdown, ảnh render, candidate chưa duyệt, audit manifest/report, review suggestions và human review | `data/interim_markdown/` |
| Clean Tree/clean graph/mapping/manifest đã qua gate; isolate/ownership/selective-cleanup publication, quality, unresolved và topology/HTML nhiều lớp | `data/processed/`, `data/reports/` |
| Tree/Graph/mapping/manifest v1–v4.1 đã rút khỏi bộ hiện hành | `output/archives/legacy-processed/` (local/ignored, ADR-0028) |
| Report v1–v4.1 và snapshot route cũ đã rút khỏi bộ hiện hành | `output/archives/legacy-reports/` (local/ignored, ADR-0029) |
| Standard/Hierarchical RAG config, R2 lock, index và report | `configs/retrieval/`, `data/indexes/`, `data/reports/` |
| Provider adapter | `packages/rag_engine/src/edu_law_rag/providers/` |
| Per-call guided schema isolation | `packages/rag_engine/src/edu_law_rag/providers/output_schema.py` |
| Bounded schema correction, literal conversion selection/anchor validation | `packages/rag_engine/src/edu_law_rag/workflow/structured.py`, `literal_context.py`, `verification.py` |
| Adaptive workflow, bounded repair, semantic/deterministic verifier, answer formatting, bounded arithmetic check và runtime wiring | `packages/rag_engine/src/edu_law_rag/workflow/` |

Runtime dense hiện hành dùng `configs/retrieval/standard-v1-3.yaml` và
`data/indexes/standard-v1-3/`; các thư mục `standard-v1*` trước đó là
artifact lịch sử, không bị ghi đè khi đổi embedding (ADR-0041).
| HTTP request/response/SSE/source contract | `packages/query_api/src/edu_law_api/` |
| ASGI entrypoint, giao diện chat/citation/trace | `apps/api/`, `apps/web/` |
| Retrieval contract, ranking, source resolver, Standard và Hierarchical RAG | `packages/rag_engine/src/edu_law_rag/retrieval/` |
| Entity/relation extraction, review, publication, mapping, quality và trực quan hóa | `packages/rag_engine/src/edu_law_rag/graph/` |
| CLI wiring theo capability; không đặt business logic ở đây | `packages/rag_engine/src/edu_law_rag/cli/` |
| Config, checkpoint, candidate/proposal/final review, canonical entity set và redirect của graph | `configs/graph/`, `data/graph_extraction/` |
| Development evaluation, paired pilot, scorer retrieval/answer độc lập và R2 lock verification | `packages/eval_harness/` |
| Quyết định kiến trúc đã chấp thuận | `docs/decisions/` |
| Trạng thái và bước tiếp theo | `docs/status/current.md`, `tasks/` |
| Bài báo dùng cho tổng quan nghiên cứu | `references/papers/` |

Không tạo `helpers.py`, `common.py` hay `utils.py` để gom hành vi không liên
quan. Tên module phải diễn đạt capability như `routing.py`, `inventory.py` hoặc
`citation_verifier.py`.

## Module tương lai

Các capability sau vẫn thuộc thiết kế nhưng chưa có implementation:

- `packages/rag_engine/`: workflow đã có implementation offline; live FPT smoke
  và quyết định áp dụng v5 vẫn là các gate riêng.
- `packages/eval_harness/`: đã có evaluation contract, leakage validator,
  development loader và scorer T50A/T50C trên fixture; T50 report runner, T50B/T50D
  và human calibration vẫn bổ sung theo task.
- `docker/`: chỉ tạo khi có service thực cần môi trường chạy tái lập.

Mỗi thư mục được tạo cùng task đầu tiên sở hữu code/test thật; README placeholder
không phải implementation.

## Kết quả hợp nhất pipeline cũ

Trong đợt dọn 2026-08-17, không có logic in-scope nào cần giữ trong `scripts/`:

| Script cũ | Nơi thay thế hoặc quyết định |
| --- | --- |
| Router/render PDF | `edu_law_data.routing` và `edu_law_data.pipeline` |
| Qwen-VL extraction | `edu_law_data.vlm` và `edu_law_data.vlm_batch` |
| Ghép/sanitize Markdown | `edu_law_data.markdown` và pipeline có provenance |
| DOC→DOCX, quét tự do `data/raw` | Loại bỏ vì ghi cạnh nguồn hoặc vượt allowlist |
| Tạo/validate schema `data/final` cũ | Loại bỏ; clean-data schema mới thuộc T05–T12 |

Do CLI `edu-law data` đã gọi trực tiếp package, toàn bộ script cũ được xóa để
tránh hai implementation có hành vi khác nhau.

## Vòng đời file và chính sách dọn

| Nhóm | Ví dụ | Chính sách |
| --- | --- | --- |
| Nguồn | `data/main_data/` | Giữ, bất biến, track Git |
| Kết quả đang dùng | `data/interim_markdown/` | Giữ local; chỉ tái tạo khi pipeline đã kiểm chứng |
| Artifact Tree–Graph hiện hành | Tree v1.1, Graph/Mapping v4.2; bộ v5 thử nghiệm | Giữ nguyên byte/hash trong `data/processed/`; không dọn như cache |
| Mốc so sánh và R2 lock | Graph/Mapping/manifest/report v1–v4.1 | Giữ nguyên byte/hash ở `output/archives/`; mang archive theo khi tái lập |
| Lịch sử khác | `data/graph_extraction/_archive/` | Giữ kèm inventory/hash; không dùng làm input runtime |
| Code/config/docs/test | `packages/`, `configs/`, `docs/`, `tasks/` | Track Git và review |
| Cache/build metadata | `__pycache__/`, `.pytest_cache/`, `*.egg-info/` | Xóa tự do, không track |
| Tạm thời | `tmp/`, ảnh review sinh lại được | Xóa sau khi kiểm tra, không track |
| Model/run artifact | checkpoint, adapter, log huấn luyện | Lưu ngoài Git, chỉ track manifest/hash |
| Bài báo PDF | `references/papers/*.pdf` | Giữ local/Zotero; chỉ track danh mục |

## Dependency mong muốn

`apps` được phép phụ thuộc vào public contract của `packages`; package không
được import ngược từ app. `rag_engine` có thể dùng clean-data contract nhưng
không được ghi vào nguồn. Evaluation và training gọi API công khai của package,
không copy implementation riêng.

## Bổ sung vận hành T86 (05/10/2026)

`workflow/clarification_grounding.py` chứa contract requirement trên selected
evidence; `eval_harness/.../answer_comparison.py` là API checkpoint/aggregation
full-answer. CLI chỉ gọi package API. `apps/modal_qwen/evaluate-answer.ps1` và
`stop-containers.ps1` chỉ wiring/vận hành, không chứa business retrieval/scoring.
Artifact và source snapshots T86 nằm `tmp/t86/`, không commit.

`eval_harness/.../saved_answer_judgment.py` cung cấp API judge-only trên full
answers đã lưu, tách identity theo actual prompt/canonical citation metadata.
`answer_judge.py` giữ rubric/parser; `development_quality_check.py` cung cấp
builder input chung cho live/saved evaluation. CLI `answer-judge-consistent`
chỉ gọi API package. Checkpoint groups/receipts/lineage ở output riêng trong
`tmp/t86/`; không sửa source answers hoặc khởi Qwen workflow (ADR-0055).
# T99 — thêm classifier host/rerank thật (07/10/2026)

`packages/rag_engine/src/edu_law_rag/reranking/` chứa DTO, token windows,
classifier và authenticated ASGI host; `retrieval/cross_encoder.py` chứa client
và intact evidence reordering. `apps/modal_reranker/` chỉ deployment/operational
wiring, weights ở Modal Volume. Eval oracle/saved contexts thuộc eval_harness;
không import gold vào rag_engine. Output thí nghiệm dưới `tmp/t99/`.

## T100 — Facet family packing (07/10/2026)

`retrieval/bookrag/selection.py` sở hữu policy FUSED/FACET_COVERAGE;
`operators.py::select_from_trace` dùng chung cho production và replay.
`eval_harness/.../saved_facet_selection.py` chỉ orchestration/canonical scoring,
không copy thuật toán chọn căn cứ. CLI `facet-selection-saved` gọi API package.
Tests ở package tương ứng, artifact/hash/checkpoint trong `tmp/t100/`.

## T101 — Requirements/support (07/10/2026)

`retrieval/requirement_support.py` chứa typed planner requirements và support
groups/visible-proof validation; BookRAGRetriever gọi public API này.
`eval_harness/.../saved_requirement_support.py` orchestration/receipts/scoring,
`eval_harness/.../support_confirmation.py` kiểm same-trace input-order và gate
fresh trong public retrieval-comparison; không sửa runtime support policy.
không copy selector. `apps/modal_qwen/evaluate-support.ps1` chỉ auth/environment/
CLI/cleanup wiring. Tests nằm package sở hữu, artifacts local dưới `tmp/t101/`.
