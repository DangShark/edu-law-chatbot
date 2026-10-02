# Quy chuẩn tổ chức repository

## Phân phối prototype v0.1.0

Code/config/test/tài liệu và corpus canonical nằm trong Git. Serving bundle và
dữ liệu regression dẫn xuất được đóng gói thành GitHub release asset có SHA-256;
model, cache, report và bản thảo `output/pdf/` giữ cục bộ. `scratch/` và `.Codex/`
là dữ liệu cá nhân bị ignore. Xem
[hướng dẫn release](../operations/github-release-v0.1.0.md).

## Layout hiện hành sau ADR-0043 (02/10/2026)

| Capability | Vị trí |
| --- | --- |
| Import/validate bundle, planner, dense/PPR/Skyline/family selection và encoder local | `packages/rag_engine/src/edu_law_rag/retrieval/bookrag/` |
| Hybrid dense/BM25/RRF core | `packages/rag_engine/src/edu_law_rag/retrieval/hybrid.py` |
| Flat index validation | `packages/rag_engine/src/edu_law_rag/retrieval/standard/validation.py` |
| Adaptive LLM router/dispatch hai retriever, Clarification/generation/verifier | `packages/rag_engine/src/edu_law_rag/workflow/` |
| Qwen query-time remote settings/client/factory; DeepSeek offline client giữ riêng | `packages/rag_engine/src/edu_law_rag/providers/` |
| Inference host contract/auth/context/backend (không chứa retrieval) | `packages/rag_engine/src/edu_law_rag/serving/` + package tests |
| Colab host entrypoint và setup notebook mỏng | `apps/llm_host/main.py`, `notebooks/colab-llm-host.ipynb` |
| Host direct dependency pins và runbook, không nâng uv local | `configs/llm/colab-requirements.txt`, `docs/operations/colab-qwen-query-time.md` |
| Baseline Hybrid/v4.2 để tái lập offline | `packages/eval_harness/src/edu_law_eval/legacy_retrieval/` |
| Adapter workflow/route lịch sử, không bind API | `packages/eval_harness/src/edu_law_eval/legacy_workflow/` |
| Index BookRAG hiện hành, giữ source/provenance/status | `data/indexes/bookrag-aiteamvn-2048-v1/` |
| Model local pinned (không commit) | `data/model_cache/bookrag-aiteamvn-dea33aa1/` |

Runtime không đọc `D:/BookRAG`; evaluation adapter dùng chung Hybrid core, không
copy logic/import ngược evaluation trong runtime. `data/processed/` v4.2 là artifact
lịch sử/baseline, không được
xóa như cache. Snapshot migration chỉ ở `tmp/bookrag-integration-20261001/before/`.


Tài liệu này mô tả nơi một file **đang dùng** phải được đặt. Cấu trúc đầy đủ của
hệ thống tương lai nằm trong Specification; không tạo trước các thư mục rỗng chỉ
để giống sơ đồ đích.

## Nguyên tắc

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
`apps/api/main.py` chỉ nối runtime. `apps/web/` là Next.js demo với typed client,
UI và Playwright E2E. Frontend không chứa credential và chỉ gọi API cùng origin
qua loopback rewrite. Xem [API contract](../specs/adaptive-workflow-api-v1.md).

`providers/chat.py` khóa `DeepSeekChatSettings` và `DeepSeekOpenAIChatClient`
cho Graph extraction/review và judge offline vào model `deepseek-flash`;
query-time dùng `providers/remote.py` + `query_factory.py` theo ADR-0045.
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
│   ├── llm/                        # direct dependency pins của host Colab riêng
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
│   │   │   ├── serving/            # Qwen inference host contract/auth/backend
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
│   └── archives/                   # processed/report lịch sử + ZIP, local/ignored
├── tasks/                          # plan và backlog
├── notebooks/                      # setup Colab mỏng, không copy business logic
├── apps/
│   ├── api/                        # ASGI entrypoint mỏng
│   ├── llm_host/                   # entrypoint GPU host, không chứa retrieval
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
- `packages/sft_training/`: chuẩn bị dữ liệu và QLoRA Qwen 2B/4B.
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
