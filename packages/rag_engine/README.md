# Rag Engine

## Runtime hiện hành — Adaptive Hybrid + BookRAG (02/10/2026)

LLM router chọn Hybrid (dense AITeamVN + BM25 + RRF) hoặc Hierarchy/BookRAG
theo ADR-0043. Hybrid core: `retrieval/hybrid.py`, config `standard-v1-3.yaml`;
BookRAG config: `bookrag-v1.yaml`, bundle `bookrag-aiteamvn-2048-v1`.
Runtime dùng chung pinned local encoder và lock cho hai retriever, không import
evaluation. Theo ADR-0045, toàn bộ query-time LLM dùng Qwen3.5-4B remote,
kể cả planner; DeepSeek chỉ giữ cho data-building/judge offline. Code đã test
offline, chưa activation trên Colab L4. Không fallback thương mại.
Hybrid thiếu evidence/document coverage được nâng một lần có trace; không chạy
BOTH thường trực. Repair tái dùng selected context và giữ verifier fail-closed.
Reranker DISABLED, cần development ablation riêng trước khi bật.

Router prompt: `workflow/routing.py`, theo ADR-0044 chọn dựa trên phụ thuộc
giữa căn cứ: tra cứu độc lập/đối chiếu trực tiếp → Hybrid; multi-hop → Hierarchy.
Không phân loại theo số văn bản, tình huống cá nhân hoặc phép tính đơn giản.
`workflow/question_scope.py` bảo toàn văn bản được yêu cầu dù có cohort/context;
tách requested retrieval scope khỏi applicability. Tests fake/prompt contract
không đo khả năng phân loại của LLM thật; live development acceptance ở T78G.

```powershell
uv run edu-law-rag bookrag-verify
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

CLI `bookrag-import --help` nhập release vào thư mục mới, không ghi đè bundle.
Model cache pinned dùng local weights; CUDA tự được chọn nếu torch của môi trường
chạy hỗ trợ CUDA, ngược lại CPU. RTX 2050 dùng fp16, batch 4. Không đổi CUDA của
môi trường khác. Runtime hiện tại `uv` là torch CPU; smoke CPU được ghi rõ.

Các mục triển khai lịch sử phía dưới không supersede policy ADR-0043 ở đầu file.
Implementation Hybrid core được promote về rag_engine; historical Standard name
là alias ở `edu_law_eval.legacy_retrieval`; Hierarchical-v4.2 vẫn offline;
workflow adapter cũ vào `edu_law_eval.legacy_workflow`. RAG engine không import
ngược evaluation. Test lịch sử vẫn kiểm tra hành vi cũ ở namespace offline,
test BookRAG riêng kiểm tra scope/context/uncached question/PPR/planner mới.

Verification strict type cho Python 3.12 hiện cài:
`uv run mypy --python-version 3.12 packages/rag_engine/src`.
Xem [plan tích hợp](../../tasks/edu-law-bookrag-integration-plan.md) và
[báo cáo vận hành](../../docs/operations/bookrag-integration-20261001.md).


## Qwen remote query-time — T79

`providers/remote.py` + `query_factory.py` giữ settings/client/profiles chung
cho runtime và CLI; `serving/` giữ typed host contract, FastAPI boundary và
BF16/L4 backend. App `apps/llm_host/main.py` và notebook chỉ wiring/setup.
Host environment tách qua `configs/llm/colab-requirements.txt`, không đổi uv local.
Prompt planner/repair Việt; schema/citation/semantic/arithmetic gates giữ nguyên.
Temperature=0/greedy, non-thinking mặc định; deep thinking opt-in để ablation.
Revision/context/output/auth/queue contract và live gate tại
[runbook](../../docs/operations/colab-qwen-query-time.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/providers packages/rag_engine/tests/serving packages/rag_engine/tests/workflow -q --basetemp=tmp/t79-rag-tests -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine apps/llm_host
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src apps/llm_host
```

Runtime thiếu remote config fail trước network; key DeepSeek không thay thế
Colab token. Local API health CONFIGURED không chứng minh GPU host còn sống;
CLI `workflow-provider-smoke --confirm-live-api` probe rồi inference (opt-in).
Route dev report yêu cầu `--output` JSON mới dưới tmp/ hoặc data/reports/.
Không có live model/GPU verification trong mock tests.

## Giai đoạn 4 — lịch sử DeepSeek workflow, superseded query-time bởi ADR-0045

`providers/chat.py` giữ `DeepSeekChatSettings` và
`DeepSeekOpenAIChatClient` giữ cho Graph extraction/review và LLM judge offline;
trước T79 còn dùng query-time. Provider khóa API chính thức `https://api.deepseek.com`, model
`deepseek-flash` (DeepSeek‑V4.1‑Flash), JSON mode theo ADR-0035/ADR-0036.
Clarification/Router dùng non-thinking ở `temperature=0`; Grounded Generator và
Verifier chọn mức suy luận theo ADR-0037: fast path dùng non-thinking ở
`temperature=0`, deep path dùng thinking `high`; fast verification thất bại tự
nâng lên deep repair. Client báo lỗi timeout/rate-limit/envelope và không đưa
credential hay nội dung provider vào thông báo lỗi. Runtime xác minh cấu hình
trước khi nạp index; startup không gọi DeepSeek. Một smoke live riêng kiểm tra
khả năng truy cập API.

`providers/workflow.py` định nghĩa `AsyncJsonChatProvider`,
`AsyncChatAdapter` (đưa lời gọi client đồng bộ sang worker thread) và
`FakeJsonChatProvider` có kịch bản phản hồi/lỗi xác định cho test workflow.
Adapter từ chối JSON sai cú pháp hoặc không phải object bằng `INVALID_JSON`;
schema của từng agent vẫn phải được kiểm riêng ở T33–T37.
Toàn bộ chỉ dẫn tự nhiên gửi tới LLM query-time dùng tiếng Việt; tên trường JSON
và enum tiếng Anh là contract kỹ thuật. Không dùng benchmark gold để quyết định
model/lượng tử/prompt. Test offline:

```powershell
uv run --no-sync pytest packages/rag_engine/tests/providers -q --basetemp=tmp/t31-provider-tests -p no:cacheprovider
```

`workflow/` sở hữu typed state/response union, Clarification, Routing,
từ chối ngoài phạm vi xác định, grounded sections/claims/citations, verifier và
engine tối đa hai repair có kiểm chứng lại.
Question analysis giới hạn document trước retrieval: mốc học lịch sử 2011 chọn
nguồn 2010 nhưng không suy thành năm tuyển sinh; khóa viết `QH-2022` hoặc
`QH2022` chọn đúng văn bản 2022; câu tra cứu quy chế không có mốc
lấy cả ba văn bản và trả lời có điều kiện. Hybrid (Dense + BM25 + weighted RRF)
xử lý một hoặc nhiều document. LLM chọn một retriever; phạm vi nhiều văn bản
không tự ép Hierarchy. Document được nêu rõ để tra cứu không bị cohort thu hẹp.
Các policy triển khai cũ được giữ ở đoạn dưới chỉ để giải thích adapter evaluation
legacy, không mô tả runtime T78/T78I (không BOTH, không bỏ Router vì scope nhiều
văn bản, không áp dụng cap 4/12 evidence). Runtime dùng retriever được LLM chọn;
scope nhiều văn bản và cohort được bảo toàn theo ADR-0044 ở đầu file.

Câu có 2–4 vế hỏi tường minh (`?`, `;` với từ hỏi/yêu cầu, hoặc danh sách đánh số)
truy xuất thêm từng vế qua retriever đã chọn, vẫn giữ truy vấn toàn câu và
hợp nhất theo RRF với tối đa 100 candidate mỗi văn bản/truy vấn. Với scope nhiều
văn bản, phải giữ coverage từng văn bản nếu có nguồn; không tự bịa nguồn còn thiếu.
`BOTH` áp dụng cả hai retriever cho từng vế. Câu một ý,
vế mơ hồ hoặc hơn bốn vế chỉ dùng toàn câu. Đây là heuristic tìm thêm bằng
chứng, không bảo đảm mọi cách diễn đạt hay điều khoản đều được tìm thấy;
không thêm văn bản ngoài scope và không bỏ citation verifier.
Câu tra cứu quy chế rõ ràng không phụ thuộc chương trình bỏ qua lời gọi
Clarification; scope nhiều văn bản đã rõ chọn Hierarchical theo policy mà không
gọi Router. Khi tìm được Khoản khớp cụm hỏi, workflow đưa Khoản đó lên đầu và
thay parent tương ứng nhưng vẫn giữ mọi evidence khác; focus không được giảm recall.
Generator, coverage gate và semantic citation verifier vẫn chạy như cũ. Đây là
giảm số lượt gọi/kích thước prompt, không cam kết latency cố định.
Theo ADR-0037, runtime vẫn retrieval tối đa 100 candidate theo từng văn bản nhưng
chọn answer context cân bằng theo document: mặc định 4 evidence/document ở fast
path và 12 ở deep path. Đây không phải top-k evaluation: candidate pool vẫn giữ
trong audit, còn trace tách `candidate`/`selected`/`cited`. Serialized prompt có
guard 2.000.000 ký tự chỉ để từ chối input bệnh lý trước network. Verifier có audit
trên selected context và tối đa hai repair; fast path thất bại sẽ mở rộng context,
dùng thinking `high` và kiểm lại, không hạ gate.
`runtime.py` nối index Hybrid `standard-v1-3` + Graph v4.2
với DeepSeek workflow provider; không tự
chuyển sang Graph v5 khi manifest v5 chỉ đạt publish kỹ thuật. Năm response type
được API công bố ở [contract](../../../docs/specs/adaptive-workflow-api-v1.md).
Verifier deterministic chỉ đảm bảo citation label/node/metadata; semantic PASS
là judgment của cùng LLM, không phải phê duyệt độc lập hoặc gold.

Theo [ADR-0033](../../../docs/decisions/0033-prompt-va-can-cu-doc-duoc-cho-sinh-vien.md)
và [ADR-0034](../../../docs/decisions/0034-section-cau-hoi-va-tu-choi-ngoai-pham-vi.md),
grounded `ANSWER` được định dạng sau khi verifier `PASS`: giữ nguyên thứ tự và
nội dung các claim, kể cả phép tính; thân đáp án chỉ gắn nhãn `[E#]`. Tên quy chế
kèm năm lấy từ metadata khóa; Điều/Khoản/Điểm và trang PDF nằm trong citation
card. Câu 2–4 vế tường minh dùng section `Q1..Qn`; thiếu căn cứ cục bộ không xóa
section đã được xác minh, còn mọi section đều thiếu thì trả `ABSTENTION`.
General route trả từ chối cố định, không gọi provider/retrieval/verifier.
Clarification và Abstention không bị ép theo khung grounded. Trước semantic verifier,
`workflow/arithmetic.py` kiểm biểu thức số học có giới hạn bằng số chính xác,
đầu vào đã xuất hiện, kết quả và việc làm tròn có căn cứ; lỗi đi qua tối đa hai
repair. Kiểm này không tự chứng minh công thức/loại tín chỉ/quy chế áp dụng đúng.
Khi nguồn được dẫn đặt ngưỡng phần trăm, `100` là hằng số đổi đơn vị được phép
cho phép tính ngưỡng chính xác; ngưỡng và tổng tín chỉ vẫn phải có trong câu hỏi
hoặc chính nguồn dẫn. Generator nhận ánh xạ node–đoạn trích cho các Khoản/Điểm
có thể dẫn; semantic verifier kiểm từng claim theo đoạn trích của node thực sự
được dẫn, không lấy nội dung ở Điểm lân cận trong cùng Điều để hợp thức hóa
citation. Một lượt repair nhận cả `previousSections`, evidence, mã lỗi theo số
claim và hướng dẫn sửa; bản nháp không được coi là bằng chứng. Phép tính có
nhãn nhưng gộp trong văn xuôi bị trả về repair, không bỏ qua kiểm số học.
Prompt generator/verifier cho phép suy luận từ nhiều căn cứ cùng dữ kiện tình
huống, giữ điều kiện cần/đủ và quyền đề nghị khác quyền tự động được chấp thuận.
Verifier không chấm văn phong. PASS của cùng LLM chưa phải đánh giá pháp lý độc lập.

Ví dụ tổng quát không phụ thuộc tình huống nằm trong bốn system prompt `_SYSTEM`
của `workflow/{clarification,routing,grounded,verification}.py`; General không
dùng prompt vì là từ chối xác định. Phần JSON
user message được dựng trong từng method, không phải ví dụ cố định cho một câu.
`workflow/answer_format.py` gắn nhãn nguồn bằng code, không gọi thêm LLM.
Test offline: `uv run --no-sync pytest packages/rag_engine/tests/workflow -q`.

Sau khi cấu hình DeepSeek như `.env.example`, chạy smoke live (có gọi API):

```powershell
uv run edu-law-rag workflow-provider-smoke --confirm-live-api
```

Lệnh này gọi đúng một request nhỏ và không ghi raw model output vào terminal.

Sau smoke và khi người vận hành chấp thuận tối đa 18 lượt gọi mỗi run, báo cáo
T34 trên tập development đã review được tạo bằng:

```powershell
uv run edu-law-rag workflow-route-dev-report --confirm-18-live-calls
```

Runner kiểm hash/count/split, không đưa `expectedRoute` vào prompt và ghi
confusion/report ở `data/reports/workflow-route-dev-v1.json`. Không dùng pilot
gold hoặc route đúng làm quyết định runtime.
Run live 2026-09-14 từng đạt 18/18 expected route (Standard 12/12, Hierarchical
4/4, General 2/2; bốn case không có nhãn route được bỏ qua). Dataset SHA-256
`e07be417f5450d00c35ac1a3fcdf0ee5c6ab8bdfe3e9b740ff364072004ea819`;
report SHA-256
`e5e7cf09453eb186e826cdc25aede757eb6a3505e733de9577758063bf5971f3`.
Đây là **development sau điều chỉnh policy tại thời điểm đó**, không phải held-out
benchmark hay chứng cứ router sẽ đạt 100% trên câu hỏi mới. ADR-0026 ngày 16/09
đã đổi policy cho câu không nêu thời gian, nên report 18/18 chỉ còn là artifact
lịch sử; cần T58A rà lại nhãn trước khi chạy/báo cáo lại. Hai report 5/18 và 14/18 trước
sửa được giữ tại `output/archives/legacy-reports/workflow-route-dev-v1-pre-null-fix.json`
và `output/archives/legacy-reports/workflow-route-dev-v1-pre-policy.json` để audit.

## Graph v5 — extraction runtime và lõi ER riêng (ADR-0023)

Các file mới có marker `BOOKRAG_V5_EXPERIMENT`; chỉ nhánh experiment dùng chúng.
Contract chi tiết: `docs/specs/gradient-er-v5-contract.md`.

| Module trong `src/edu_law_rag/graph/entities/` | Trách nhiệm |
|---|---|
| `gradient_contracts.py` | `validate_raw_input(tree_bytes=..., raw_bytes=...)`: kiểm đầy đủ raw source unit/mention/endpoint/quote và trả manifest hash-bound, vẫn UNREVIEWED |
| `gradient_preflight.py` | `audit_legacy_sources(...)` và `write_legacy_input_audit(root)`: báo nguồn cũ cần re-extraction; không xuất graph |
| `gradient_selection.py` | sigmoid score và `select_gradient_prefix(...)`; NEW/LLM_SELECT cùng trace prefix, không merge hoặc gọi model |
| `gradient_state.py` | transaction theo source unit, scope/alias, merge proposal, evidence union và flat redirect |
| `gradient_vectors.py`, `gradient_backend.py`, `gradient_models.py` | cosine, adapter typed cho LLM/model, runtime revision-pinned và inference cache |
| `gradient_extraction.py`, `gradient_journal.py`, `gradient_run.py` | raw prompt/parser, immutable call journal và extraction runner có resume |

Marker `BOOKRAG_V5_BUGFIX` chỉ chỗ sửa so sánh hai độ dài. Singleton sau điểm cắt
vẫn yêu cầu LLM chọn theo code tác giả, không tự merge. Input unit giữ origin node
và thứ tự Tree; quote không được tự sửa. Tham chiếu response/config hash vẫn cần
runner kiểm file tương ứng; validator không tự cấp semantic approval.

Chạy lại audit offline (chỉ đọc ba input cố định, không đọc `.env` hoặc gọi mạng):

```powershell
uv run python -c "from pathlib import Path; from edu_law_rag.graph.entities.gradient_preflight import write_legacy_input_audit; print(write_legacy_input_audit(Path.cwd()).status)"
uv run pytest packages/rag_engine/tests/graph/entities/test_gradient_contracts.py packages/rag_engine/tests/graph/entities/test_gradient_selection.py -q --basetemp=tmp/gradient-focused-tests -p no:cacheprovider
uv run ruff check packages/rag_engine
uv run mypy packages/rag_engine/src
```

Input audit: Tree v1.1, `entity-full-v4.json`,
`relation-full-v4-workload-aware-sequential.json`; output
`data/reports/graph-v5-input-audit.json`. Writer không ghi đè report khác byte.
Report hiện yêu cầu re-extraction toàn bộ 1.513 source unit, không phải 1.513
API call bắt buộc: T61C có thể batch nhưng không bỏ coverage. Các artifact
`relation-full-v5.json` lịch sử không thuộc experiment Graph v5 này.

Cài runtime tùy chọn trước khi mở process dài:

```powershell
uv sync --extra graph-v5
uv run edu-law-rag gradient-v5-preflight
uv run --extra graph-v5 edu-law-rag gradient-v5-model-smoke --allow-model-download
uv run edu-law-rag gradient-v5-extract --allow-live --limit 6 --workers 4
uv run edu-law-rag gradient-v5-extract --allow-live --workers 8
```

`--allow-live` chỉ dùng sau khi người vận hành cho phép chi phí DeepSeek. CLI nạp
credentials tại runtime, không hiển thị nội dung. Call journal/raw units ở
`data/graph_extraction/bookrag-v5/bookrag-v5-raw-node-v2/`; smoke v1 giữ riêng.
Chỉ khi đủ coverage/quote/endpoint mới có `bookrag-v5/raw-extraction.json` và
`raw-input-manifest.json`. Không gọi API lại cho response cache hợp lệ.
Inference cache Gradient vẫn ở `data/model_cache/graph-v5-v2/` nhưng config
được version theo hash. Embedding AITeamVN dùng Hugging Face cache chung;
reranker weight giữ trong `graph-v5-v2/weights`; tất cả đều không commit.
Windows có thể khóa CLI exe khi đang chạy: không sync/reinstall project trong
lúc đó; dùng `uv run --no-sync` cho kiểm tra không cần thay dependency và sync
lại khi process kết thúc. Không dừng lượt chạy để thay dependency ngoài phạm vi.

Graph v5 hiện đã có publication clean tại `data/processed/clean-graph-v5.json`
(manifest `graph-build-v5.manifest.json`), độc lập với v4.2. Trình tự bắt buộc
là candidate ER → second-pass review proxy/hash-bound → ownership closure →
isolate disposition, gồm phản biện relation độc lập → precision review phân
tầng ≥95% → `--confirm-publication`. Vòng isolate relation dùng
`gradient-v5-isolate-relation-review --allow-live`, rồi
`gradient-v5-finalize-isolate-relation-review --review-overrides ... --confirm-review`;
`gradient-v5-finalize-isolate-review` nhận override isolate đã khóa. Không dùng
`--retry-failures` ở lượt relation review đầu tiên; cờ đó chỉ chọn batch đã lỗi.
Các cạnh `REGULATES` được chấm sai trong mẫu precision, nếu có, bị loại khỏi
Graph/Mapping xuất bản và thêm vào unresolved; manifest ghi
`precisionRejectedRelationIds` cùng hash nguồn trước correction. Đây là correction
xác định, không tạo cạnh thay thế hoặc biến proxy thành duyệt độc lập. Các
model/revision nằm trong contract, không tự fallback; baseline v4.2 không đổi.
Audit độc lập:

```powershell
uv run edu-law-rag audit-graph-quality `
  --clean-tree data/processed/clean-tree-v1-1.json `
  --graph data/processed/clean-graph-v5.json `
  --mapping data/processed/entity-tree-mapping-v5.json `
  --manifest data/processed/graph-build-v5.manifest.json `
  --output data/reports/processed-artifact-quality-v5.json
```

Kết quả hiện `PASS` trên 1.513
Tree node, 3.001 entity/3.651 relation; review vẫn là proxy, không phải duyệt
ngữ nghĩa độc lập. Config matched v5 chưa được chọn làm R2 mặc định vì paired
development giảm Recall@5 so với v4.2.

## Reranker cho cặp matched (ADR-0022)

`configs/retrieval/hierarchical-v4-2-v1-3-matched.yaml` dùng `tokenOverlapWeight: 0.0`
để bỏ hẳn rerank, giữ raw fusion score và không ghi trace `RERANK`. Cặp Standard
`standard-v1-3.yaml` vẫn disabled. Trọng số dương giữ hành vi cũ; config lịch sử
và v4.2 lịch sử không đổi. Comparative selector và structural ordering vẫn giữ;
matched reranker không phải ablation riêng của graph. Lệnh pilot ở README eval_harness.

## Bộ sửa lỗi review hiện hành (ADR-0019)

- Tree `data/processed/clean-tree-v1-1.json`; Graph/Mapping `*-v4-2.json`.
- Config runtime `configs/retrieval/hierarchical-v4-2-v1-3.yaml` và
  `standard-v1-3.yaml`; cặp v4.2/v1.2 cũ giữ cho tái lập.
- `sourceFragments` giữ thứ tự nguồn; resolver Điều trả aggregate cùng retrieval.
  `coveredNodeIds` cho biết node chứa trong evidence, không chứng minh câu trả lời đúng.
- Ba relation sai bị bác có audit `data/graph_extraction/review-correction-v4-2.json`.
  Không thêm quan hệ thay thế. Redirect v4.1 giữ nguyên vì entity identity không đổi.
- Bản v4.1 và các lệnh lịch sử bên dưới vẫn được giữ để so sánh; dùng config mới
  khi chạy bản sửa lỗi. Không ghi đè output/index cũ.
- Artifact v4.1/Tree gốc hiện ở `output/archives/legacy-processed/`, không còn
  trong `data/processed/`; config/R2 lock lịch sử giữ nguyên hash (ADR-0028).

```powershell
uv run python -c "from pathlib import Path; from edu_law_rag.graph.publication.correction_release import publish_review_correction; publish_review_correction(Path.cwd())"
uv run edu-law-rag build-index --config configs/retrieval/standard-v1-3.yaml
```

Publisher chỉ chấp nhận source hash đã review, chứng minh mọi trường node cũ giữ
nguyên (ngoài bổ sung fragment), và không ghi đè output khác byte. Candidate tạm
nằm dưới `tmp/review-correction/`. Chỉ manifest được ghi cuối cùng mới đánh dấu
bộ publication hoàn chỉnh. Review này là assistant review có phạm vi, không phải
kiểm chứng ngữ nghĩa toàn bộ graph hoặc phê duyệt R2 mới.

Package sở hữu các contract và implementation retrieval của hệ thống. Package chỉ
đọc clean Tree đã publish; không ghi hoặc sửa dữ liệu nguồn.

Source được tổ chức theo capability: `providers/`, `retrieval/`, `graph/` và
`cli/`. Bên trong `graph/` là `entities/`, `relations/`, `review/`, `publication/`
và `quality/`; test phản chiếu cùng cấu trúc. Graph v4.2 vẫn là baseline retrieval
hiện hành; Graph v5 là experiment riêng, chưa được chọn làm R2 mặc định. Hậu tố
phiên bản của nhánh baseline còn ở schema, config, manifest và artifact để giữ
khả năng đối chiếu kết quả cũ; marker `gradient_*` tách code Graph v5 theo ADR-0023.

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

Graph contract định nghĩa bốn entity, sáu relation và serialization. Mọi
candidate entity/relation thật phải do LLM sinh từ T25–T26 và bắt đầu `UNREVIEWED`.

## Entity Extraction — closed coverage

Pipeline hiện hành dùng `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính
thức của DeepSeek và cấu hình
`configs/graph/entity-extraction-v4.yaml`. Lệnh chuẩn không mang hậu tố phiên bản;
phiên bản vẫn được ghi trong config, schema, manifest và artifact.


V4 bỏ trần tám entity/Điều bằng hai pass độc lập `PROVISION` và `CONCEPT`. Mỗi
`ARTICLE`/`CLAUSE`/`POINT` là một target và phải nhận đúng một disposition:
`PROPOSED_ENTITY`, `COVERED_BY_EXISTING_ENTITY`, `NO_ENTITY_REQUIRED` hoặc
`ENTITY_REVIEW`. Context có thể chia một Điều dài thành nhiều request nhưng không
được bỏ target. Smoke lấy một context khó của mỗi văn bản cho từng pass.

```powershell
uv run edu-law-rag prepare-entity-batch
uv run edu-law-rag extract-entity-smoke --env-file .env --confirm-live-api
uv run edu-law-rag extract-entities --env-file .env --confirm-live-api
uv run edu-law-rag retry-entity-failures --env-file .env --confirm-live-api
uv run edu-law-rag consolidate-entities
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

Pipeline hiện hành chỉ nhận canonical entity catalog và dùng
`configs/graph/relation-extraction-v4.yaml`; relation context v1 không còn là đường
chạy của package. Các artifact v1–v3 vẫn được giữ để so sánh kết quả khóa luận.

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

Đường chạy hiện hành review entity/relation của Graph v4 bằng batch có checkpoint.
Lệnh live chỉ chạy khi có opt-in; proposal không có quyền tự publish:

```powershell
uv run edu-law-rag review-graph-candidates --config configs/graph/graph-review-v4.yaml --env-file .env --confirm-live-api
```

Sau khi proposal hoàn tất 100% và không còn failure, reviewer xác nhận final
manifest. File override riêng phải khớp SHA-256 của proposal report; publication
còn bị chặn bởi precision gate của `REGULATES`:

```powershell
uv run edu-law-rag finalize-graph-review --config configs/graph/graph-review-v4.yaml --confirm-review
uv run edu-law-rag prepare-regulates-precision-sample --config configs/graph/graph-review-v4.yaml
uv run edu-law-rag finalize-regulates-precision-review --config configs/graph/graph-review-v4.yaml --confirm-review
uv run edu-law-rag build-clean-graph --config configs/graph/graph-review-v4.yaml
```

Builder kiểm hash nguồn, exact decision coverage, evidence nguyên văn, relation
policy và endpoint được duyệt. Precision dưới 95% làm `build-clean-graph` dừng.
Artifact extraction/review vẫn giữ `UNREVIEWED` cho đến khi qua gate; chỉ Graph đã
publish chứa bản sao `APPROVED` dùng cho retrieval.

Graph/Mapping v1–v3 và các config tương ứng được giữ làm bằng chứng so sánh của khóa
luận, nhưng publisher source v1–v3 đã bị loại theo ADR-0018. Không dùng các config
lịch sử đó để tạo lại Graph bằng CLI hiện hành. Graph v4.1 là kết quả cuối sau bước
selective isolate cleanup; đường dẫn và hash của nó được khóa trong R2-v2.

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
`output/archives/legacy-reports/processed-artifact-quality-v1.json`. Báo cáo
phân biệt Tree leaf với
orphan/isolate; tách Graph full connectivity, semantic connectivity (loại
`MAPPED_TO`) và entity chỉ có structural edge; đồng thời kiểm alias collision,
mapping/evidence, hash và manifest count. Chạy lại cùng input phải giữ nguyên byte
và SHA-256. Baseline ngày 27/08/2026 đạt `PASS`: 1.513 Tree node, 854 entity, 869
relation; 111 full isolate, 565 semantic isolate và 454 structural-only entity.

Graph v4.1 được audit bằng selective cleanup manifest cuối:

```powershell
uv run edu-law-rag audit-graph-quality `
  --graph output/archives/legacy-processed/clean-graph-v4-1.json `
  --mapping output/archives/legacy-processed/entity-tree-mapping-v4-1.json `
  --manifest output/archives/legacy-processed/selective-isolate-cleanup-v4-1.manifest.json `
  --output tmp/legacy-reports/processed-artifact-quality-v4-1.json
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
  --graph output/archives/legacy-processed/clean-graph-v4-1.json `
  --clean-tree output/archives/legacy-processed/clean-tree.json `
  --mapping output/archives/legacy-processed/entity-tree-mapping-v4-1.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --report tmp/legacy-reports/clean-graph-v4-1-topology.json `
  --html tmp/legacy-reports/clean-graph-v4-1-visualization.html
```

Hai artifact cục bộ là `clean-graph-v4-1-topology.json` và
`clean-graph-v4-1-visualization.html`. HTML không gọi mạng; có tìm kiếm, lọc,
pan/zoom, participation status, redirect và chuyển `FULL`/`SEMANTIC`/`GROUNDING`.
Grounding sinh `PARENT_OF`/`SUPPORTED_BY` ảo từ Tree/mapping; hai cạnh này không
được ghi vào clean graph, dùng traversal hoặc tính vào semantic convergence. Nhãn
hội tụ chỉ là heuristic topology, không thay thế đánh giá độ đúng pháp lý.
Topology v4.1 có 4 component, 3 isolate và giant component 99,82%, được đánh giá
`CONVERGENT`.

Tương tự đối với Graph v4.2 và Graph v5:

```powershell
uv run edu-law-rag visualize-graph `
  --graph data/processed/clean-graph-v4-2.json `
  --clean-tree data/processed/clean-tree-v1-1.json `
  --mapping data/processed/entity-tree-mapping-v4-2.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --report data/reports/clean-graph-v4-2-topology.json `
  --html data/reports/clean-graph-v4-2-visualization.html

uv run edu-law-rag visualize-graph `
  --graph data/processed/clean-graph-v5.json `
  --clean-tree data/processed/clean-tree-v1-1.json `
  --mapping data/processed/entity-tree-mapping-v5.json `
  --redirects data/processed/entity-redirects-v5.json `
  --report data/reports/clean-graph-v5-topology.json `
  --html data/reports/clean-graph-v5-visualization.html
```

## Retrieval Tree–Graph v4.2 sau review BookRAG (T73)

Resolver lọc document trước seed limit và ambiguity, dùng word boundary Unicode,
và yêu cầu ngữ cảnh cho alias ký hiệu/locator ngắn. Traversal lọc cả endpoint lẫn
supporting evidence của cạnh trước quota; neighbor ưu tiên relevance câu hỏi.
Tree mapping giữ relevance source và không chọn DOCUMENT làm seed.

`TreeExpander.expand(..., article_only=True, document_ids=(...))` dành quota cho
Article mới sau projection/filter/dedup, ưu tiên approved references và sibling
gần nguồn. Runtime dùng mode này; caller bỏ keyword vẫn nhận raw Tree nodes.
Reference lookup bị giới hạn tối đa 20 entity và báo truncation; quota output
vẫn lấy từ config. Trace giữ raw mapping/provenance. Không sửa artifact v4.2.
Xem [ADR-0040](../../docs/decisions/0040-sua-scope-va-quota-tree-graph-v4-2.md).

## Kiểm tra

```powershell
uv run pytest packages/rag_engine/tests -q
uv run ruff check packages/rag_engine
uv run mypy packages/rag_engine/src
```
