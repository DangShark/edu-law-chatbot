# Kế hoạch triển khai: Adaptive Legal Tree–Graph RAG

## T79 — Qwen query-time trên Colab, DeepSeek xây dữ liệu/judge

Ngày 02/10/2026. Người thực hiện **đã yêu cầu triển khai** và chốt DeepSeek cho
xây dữ liệu/LLM-as-a-judge; toàn bộ query-time LLM dùng Qwen3.5-4B trên Colab Pro/L4.
[Contract](../docs/specs/colab-remote-llm-inference-v1.md),
[ADR-0045 ACCEPTED](../docs/decisions/0045-colab-remote-inference-query-time.md).
Giữ T78G/H, gold/corpus/index và QLoRA offline; không migrate baseline ngoài repo.

### Thứ tự và checkpoint thực tế

| Task | Dependency | Acceptance và trạng thái | Verification |
| --- | --- | --- | --- |
| T79A | Model/Pro/L4 đã chọn | Contract/ADR và revision đã pin; **GPU/context/transport và ngưỡng live còn mở** | Docs chính thức, model metadata; cần live preflight/policy review |
| T79B | A contract | Host BF16 một checkpoint, JSON/capabilities/token budget có code; **chưa chạy L4** | Host auth/schema/body/context/thinking tests offline; còn warm/cold/VRAM |
| T79C | A contract | **Hoàn tất offline** remote settings/client/factory, không vendor fallback | HTTP mock RED/GREEN: auth/redirect/timeout/busy/JSON/truncation; probe đúng revision |
| T79D | C + host contract | **Hoàn tất wiring/offline** router/clarification/generation/verifier/repair | Hybrid fake E2E qua remote adapter, giữ scope/citation/API/SSE; live còn mở |
| T79E | D | **Hoàn tất wiring/offline** planner BookRAG/repair tiếng Việt + CLI chung factory | Planner tests, Hierarchy fake E2E, zero vendor requests qua mock |
| T79F | D,E | Queue 1+2, auth bounds, probe timeout và decode deadline có code; **total workflow deadline/cancellation/dedup/restart recovery còn mở** | Offline host/transport/API regression; không retry generation tự động |
| T79G | F + live gates/ngưỡng | **Chưa chạy** paired fixed-evidence/full flow, quality/latency/VRAM | Manifest/per-case outputs; judge DeepSeek offline opt-in, không tune gold |
| T79H | G đạt gate để activation | Notebook/runbook/layout đã viết; **reproduce Colab sạch và activation chưa hoàn tất** | Offline regression + notebook syntax; cần clean L4 session/live evidence |

### Code và cấu hình

- `providers/remote.py`, `query_factory.py`: một checkpoint, profiles decision/planner
  1.024, fast 8.192, deep 16.384 output token; temperature=0, non-thinking mặc định.
- `workflow/runtime.py` và CLI dùng factory này; `providers/chat.py` DeepSeek offline
  không thay. Planner prompt Việt; Hybrid/BookRAG/local AITeamVN không đổi.
- `serving/` trong rag_engine sở hữu host contract/backend; app mỏng
  `apps/llm_host/main.py`, notebook `notebooks/colab-llm-host.ipynb`.
  Không tạo package rỗng hay copy workflow lên notebook.
- `configs/llm/colab-requirements.txt` là direct-version pins của môi trường host,
  không upgrade Torch/CUDA/uv local. Revision weights/tokenizer cố định.
- Không đọc/sửa `.env`, không tải weights local, không gọi vendor hoặc mở tunnel.
  Backend mới cần REMOTE_LLM_*; key DeepSeek không được dùng thay cấu hình thiếu.

### Verification

```powershell
uv run --locked --offline pytest -q --basetemp=tmp/t79-full-final -p no:cacheprovider
uv run --locked --offline ruff check packages apps/api apps/llm_host
uv run --locked --offline mypy --python-version 3.12 packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src apps/llm_host
```

Đọc [runbook](../docs/operations/colab-qwen-query-time.md) cho notebook và smoke
có opt-in; test offline không gọi mạng. Không đánh dấu T79 hoàn tất khi chưa có
L4 pilot/transport/quality gate. Verification offline: **798 test PASS** (một
dependency warning), Ruff PASS, strict mypy PASS **157 source file**;
notebook syntax kiểm riêng, không chạy weights/GPU.

## T78I — Làm rõ router theo quan hệ bằng chứng, bảo toàn requested scope

Ngày 02/10/2026; tiếp nối T78 theo review đã được người thực hiện yêu cầu triển khai.
Không thay retrieval, corpus/gold, model, public response schema hoặc verifier.

1. **Scope (RED/GREEN):** tách văn bản được yêu cầu tra cứu khỏi cohort/applicability.
   Văn bản nêu rõ trong câu hỏi không bị context/cohort làm mất; không coi năm
   cohort/nhập học là năm quy chế trong danh sách so sánh. Phân tích lại normalized
   context phải giữ nguyên scope. Test cùng câu qua clarification/router/retrieval.
2. **Prompt:** định nghĩa independent lookup so với dependent evidence/multi-hop;
   phân biệt arithmetic một công thức với lựa chọn công thức/ngoại lệ nhiều bước.
   Tình huống cá nhân, nhiều câu, nhiều văn bản không tự quyết định route. Giữ JSON
   route/confidence/reason, fallback 0.6 và temperature=0/non-thinking; không thêm
   classifier từ khóa, ví dụ gold hoặc gọi model thêm trong runtime.
3. **Contract/docs:** đồng bộ intent/spec/README/ADR, bỏ policy hiện hành mặc định
   comparison → Hierarchy và fallback BOTH. Test prompt contract chỉ kiểm cấu trúc,
   không được gọi là độ chính xác LLM. Live development acceptance vẫn ở T78G.

Verification: focused scope/router/dispatch/route-pilot tests (RED trước GREEN),
full `uv run --locked --offline pytest -q --basetemp=tmp/t78i-full -p no:cacheprovider`,
Ruff `packages apps/api`, strict mypy Python 3.12; review diff/no secrets.
Không đọc `.env`, gọi API, đổi data/model hoặc push/merge release trong lát này.
Hoàn tất implementation/offline verification: 745 test PASS, Ruff PASS, strict
mypy PASS 150 source file; RED 10 failure trước fix. Chi tiết tại
[T78I verification](../docs/operations/router-scope-refinement-20261002.md).
Live model classification vẫn mở ở T78G; không suy ra accuracy từ fake tests.

## T78 — Khôi phục Adaptive RAG: LLM router + Hybrid + Hierarchy/BookRAG

Ngày: 02/10/2026. **Yêu cầu đích đã được người thực hiện xác nhận lại.**
Tiếp nối/điều chỉnh T72/T76, không xóa hoặc đóng backlog nghiên cứu/benchmark khác.
**Cập nhật triển khai:** A–F đã thực hiện, core hai nhánh đã verification offline
và startup/smoke local; full 733 tests PASS. G live route acceptance/rerank ablation
và H cleanup lịch sử còn mở, không gọi LLM thật hoặc xóa cache trong lát này.

### Hiện trạng và phạm vi

Trước T78, runtime theo ADR-0042 chỉ có BookRAG, router ép mọi grounded question sang
Hierarchy. Hybrid code còn ở namespace evaluation; index AITeamVN flat còn
`standard-v1-3`. [Biên bản rà flow](../docs/status/adaptive-routing-flow-review-20261002.md)
ghi bằng chứng theo file và verification 7 test + bundle PASS.

BookRAG phải là implementation của **nhánh Hierarchy**, không thay cả Adaptive.
Giữ corpus, Tree/Graph/Mapping, citation verifier, QLoRA offline và LLM provider
hiện tại. Chưa chuyển Colab, chưa sửa baseline repo ngoài workspace, chưa push
release mới. Không tune bằng 200 candidate/gold hoặc benchmark đã khóa.

### Flow đích

```text
Question + context → scope/clarification → LLM router (JSON, temperature=0)
  ├─ HYBRID_RAG → dense AITeamVN + BM25 → RRF → selected evidence
  ├─ HIERARCHICAL_RAG → BookRAG planner/graph/tree → selected evidence
  └─ GENERAL_LLM → từ chối ngoài phạm vi, không gọi model sinh
Hai nhánh grounded → shared generator → shared verifier → answer/repair/abstain
```

Router phải chọn theo **nhu cầu xử lý**, tách khỏi document scope:

- Tra cứu/list/so sánh quy định trực tiếp có thể chọn Hybrid, kể cả cả ba quy chế.
- Áp dụng nhiều điều kiện, ngoại lệ, dẫn chiếu hoặc tính toán nhiều bước vào tình
  huống chọn Hierarchy. Không dùng riêng độ dài, số quy chế, số vế hỏi, số có trong
  câu hoặc từ khóa `so sánh` để ép route.
- JSON sai/độ tin cậy thấp dùng fallback Hierarchy có trace; không ghi đè output
  Hybrid hợp lệ. Hybrid thiếu evidence/coverage có thể nâng **một lần** sang
  Hierarchy, ghi initial/final route và lý do. Generation/format/provider failure
  không được mặc định coi là retrieval failure. Không chạy BOTH thường trực.
- Phạm vi document/cohort vẫn do scope analysis ràng buộc; router/planner không
  được tự thu hẹp nguồn hoặc gán khóa nhập học không được người dùng cung cấp.

### Các lát triển khai có dependency

1. **T78A — Contract/ADR:** tạo ADR-0043 supersede riêng single-retriever policy
   của ADR-0042; đồng bộ Intent, Specification, status và root AGENTS. Phân biệt
   target được chấp thuận với runtime chưa migrate. Acceptance: hai grounded
   routes, scope độc lập routing, fallback/repair giới hạn được ghi rõ.
   Verify: đối chiếu contract/doc links; không đổi corpus, metric hay QLoRA.
2. **T78B — Hybrid core:** promote logic dense/BM25/RRF vào
   `edu_law_rag.retrieval.hybrid`, có tên `HybridRetriever`; baseline dùng adapter
   gọi cùng core, không copy logic và không import ngược eval từ runtime. Verify
   fixture thật Qdrant: document filtering, fusion/dedup, provenance/covered IDs;
   test offline RED trước GREEN. Giữ index AITeamVN v1.3 nếu hash/count hợp lệ;
   không cần embed lại chỉ vì đổi tên nhánh. Phụ thuộc A.
3. **T78C — LLM router:** prompt tiếng Việt/typed JSON chọn ba route hiện có;
   bỏ multi-document bypass ép Hierarchy và bỏ coercion mọi grounded label.
   Verify fake-provider tests: direct/list/compare → Hybrid; tình huống cần
   nhiều tiền đề → Hierarchy; invalid/low confidence → fallback; outside-domain;
   paraphrase/adversarial input và scope preservation. Không hardcode câu/Điều.
   Phụ thuộc A.
4. **T78D — Dispatch/sources:** runtime khởi tạo cả hai retriever; engine dispatch
   theo route, không dùng một retriever cố định. Dùng chung pinned encoder nếu
   contract khớp; serialize encoder access/worker thread để không nhân đôi model
   hoặc block event loop. SourceResolver phải đúng text/page cho cả Điều aggregate
   của Hybrid và leaf evidence BookRAG; không mở rộng source ngầm để chứng minh
   claim. Verify branch-specific fake retrieval + aggregate/leaf citation fixtures
   và runtime resource close. Phụ thuộc B,C.
5. **T78E — Coverage/escalation:** giữ coverage từng document, điều kiện/ngoại lệ
   và final-visible evidence audit. Hybrid retrieval chọn context cân bằng nguồn;
   cap là cấu hình có trace, không dùng 4/12 item tùy ý để che thiếu căn cứ.
   Escalation một lần chỉ khi thiếu retrieval support được nhận diện; semantic
   verifier vẫn fail-closed, repair tối đa hai lượt như code hiện tại. Verify thiếu
   một document, thiếu một vế, retrieval rỗng, semantic failure không đồng nghĩa
   thiếu retrieval và không loop. Phụ thuộc D.
6. **T78F — API/web/eval:** hiện đúng route chạy, original/final route và lý do
   escalation trong trace; enum/schema giữ tương thích API hiện có khi có thể.
   Thay test single-retriever policy bằng test Adaptive thật; test router online
   không chỉ import legacy router. Verify API unit + browser E2E với cả hai nhánh;
   renderer/citation/abstention không đổi chất lượng gate. Phụ thuộc E.
7. **T78G — Acceptance/rerank:** kiểm hai nhánh với câu development mới/paraphrase
   theo policy, không tối ưu để khớp output gold. Lưu route/retrieval final context/
   citation/latency/token; đánh giá retrieval và answer tách biệt. Ban đầu giữ RRF
   không cross-encoder mới; chỉ bật rerank nếu matched development ablation cho
   thấy lợi ích đủ rõ và đáp ứng latency/VRAM. Không tự tải model/đổi dependency
   lớn trong audit này. Chưa có ablation thì ghi deferred, không gọi là đã tối ưu.
   Phụ thuộc F.
8. **T78H — Cleanup sau verification:** kiểm mọi consumer cũ, lưu manifest/hash
   và lineage báo cáo; chỉ dọn vector/model cache cũ đã xác định không còn consumer.
   Không xóa v1.3/BookRAG mới, BM25 cache, source corpus, gold hay model QLoRA.
   Resolve exact paths, tránh reparse point, ưu tiên backup có thể phục hồi; báo
   dung lượng thực tế. Chỉ đánh dấu complete sau full verification. Phụ thuộc G.

Mỗi lát core nhắm 2–5 file; nếu cần thay nhiều hơn thì chia code, adapter, tests
thành increment riêng. Không gộp toàn migration vào một giant commit.

### Checkpoints/verification

- Sau B,C: Hybrid offline retrieval + router typed output pass; giữ BookRAG scope
  regression. Human checkpoint báo kết quả trước wiring toàn workflow.
- Sau D–F: end-to-end fake providers xác minh dispatch thật, citation aggregate/
  leaf và bounded escalation; route hiển thị không chỉ là đổi tên.
- Hoàn tất: `uv run --locked --offline pytest -q --basetemp=tmp/t78-full-tests -p no:cacheprovider`,
  `uv run --locked --offline ruff check packages apps/api`,
  `uv run --locked --offline mypy --python-version 3.12`,
  `uv run --locked --offline edu-law-rag bookrag-verify`; trong `apps/web` chạy
  `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`, `npm run e2e`.
- Focused tests từng lát dùng paths package tương ứng và basetemp dưới `tmp/`.
  Unit tests không mạng. Live smoke/router quality cần opt-in riêng, không coi
  fake-provider routing test là chứng minh chất lượng phân loại của model thật.
- Runtime/README/API/package docs/repository-layout đồng bộ; audit no secret,
  `git diff --check`; không cập nhật release v0.1.0/tag bất biến.

## T77 — Dọn repository và xuất bản prototype đầu tiên

Ngày: 01/10/2026. Đích: `DangShark/edu-law-chatbot`, phiên bản `v0.1.0`.

1. Rà file tracked/untracked, secret và file lớn; chỉ dọn cache xác định được,
   giữ nguồn, model, artifact nghiên cứu và bản thảo khóa luận.
2. Bổ sung ignore cho scratch/agent state/output cá nhân; sửa hướng dẫn runtime
   theo ADR-0042. Code/config/test/tài liệu thuộc Git; bundle và dữ liệu dẫn xuất
   phân phối bằng release asset có SHA-256, model tải theo revision đã khóa.
3. Chạy pytest/Ruff/mypy, kiểm tra web và BookRAG bundle; xác minh từ bản export
   sạch với asset, không phụ thuộc thư mục `D:/BookRAG` hoặc credential local.
4. Commit theo nhóm dữ liệu, RAG/evaluation, API/web và release documentation;
   kiểm diff đã stage, không thêm `.env`, cache, model hay output sinh tự động.
5. Fetch remote, fast-forward main, push các commit và tag; xuất bản release asset
   nếu GitHub authentication cho phép. Không force-push.

**Complete 01/10/2026:** bốn commit theo lát cắt đã push lên main; tag `v0.1.0`
trỏ tới `bd5bedc`. Release trong repo private dưới dạng prerelease/prototype, có hai ZIP
và checksum; remote SHA/asset digest đã kiểm chứng. T77 hoàn tất, không thay
trạng thái held-out evaluation hoặc phê duyệt gold.

## T75 — Chuyển toàn bộ dense embedding sang AITeamVN/Vietnamese_Embedding

1. Khóa contract model từ artifact Hugging Face chính thức và kết quả thử
   nghiệm đã được người thực hiện chọn: model
   `AITeamVN/Vietnamese_Embedding`, revision
   `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, 1.024 chiều, L2-normalized,
   không query/passage prefix, max sequence length 2.048. Giữ cosine trên
   vector chuẩn hóa (cùng thứ tự với dot product của model).
2. Viết regression test trước cho contract không-prefix/max-sequence-length,
   dimension/manifest mismatch và runtime config version mới. Không gọi mạng
   trong unit test, không đọc `.env`.
3. Tạo config/index runtime mới `standard-v1-3`; cập nhật Adaptive Hybrid
   và Hierarchical consumer sang cùng dense contract. Giữ config/index/báo cáo
   lịch sử nguyên trạng để tái lập.
4. Chuyển Standard baseline sang cùng model/revision/dimension/prefix/max length;
   Hybrid tiếp tục dùng chung exact dense index của Standard và rebuild BM25
   binding. KG-RAG thuần graph không dùng embedding nên không thay kiến trúc.
5. Chuyển model embedding của pipeline Gradient ER v5 sang cùng contract;
   cache key tự thay đổi theo config. Không rebuild/publish lại Graph v5 trong
   lát này và không viết lại provenance artifact đã sinh.
6. Dựng index thật, chạy smoke retrieval repo chính + Standard + Hybrid,
   focused/full test, Ruff/mypy. Chỉ sau khi các consumer mới chạy được mới
   xóa đúng cache `bqbbao6/vietnamese-legal-embedding`; không xóa cả cache root,
   model mới, corpus, index/báo cáo lịch sử.
7. Ghi ADR-0041, cập nhật Intent/Specification/README/status/todo và manifest
   reproducibility. Việc chọn model dựa trên thử nghiệm của người thực
   hiện; lát migration không tự tuyên bố benchmark superiority mới.

**Thứ tự phụ thuộc:** contract/ADR → RED tests → code/config → index thật
→ smoke/full verification → xóa cache model cũ → docs/status complete.

**Không thuộc lát này:** đổi corpus/chunk/gold, thêm dense fallback cho
KG-RAG, tune BM25/RRF/router, ghi đè artifact thí nghiệm lịch sử hoặc coi
smoke retrieval là kết quả benchmark.

Hoàn tất 30/09/2026: dựng main 164 Article point và baseline 512 vector;
Hybrid bind đúng chunk digest; smoke câu học cải thiện đúng ba quy chế top 3.
Main/Standard/Hybrid/Graph test lần lượt 693/35/21/67 pass; lint/type pass
theo toolchain repo. Cache cũ/tải hỏng ~6,07 GiB đã xóa. ADR-0041.

## T72 — Đổi nhánh Standard thành Hybrid và sửa sai lệch quality-check

1. Đổi contract query-time của Adaptive workflow từ `STANDARD_RAG`/
   `STANDARD_ONLY` sang `HYBRID_RAG`/`HYBRID_ONLY` vì nhánh này thực tế dùng
   Dense + BM25 + weighted RRF. Runtime/API/web chỉ xuất tên mới; parser vẫn
   nhận tên cũ ở model output và artifact lịch sử rồi chuẩn hóa về tên mới.
   Không đổi tên package/index/config lịch sử hoặc sửa byte báo cáo đã sinh.
2. RED/GREEN lỗi evidence focus: một clause khớp cụm từ ở article hạng thấp
   không được thay thế và làm mất article đúng hạng cao. Focus chỉ được làm
   evidence chính xác nổi bật hơn trong cùng ngân sách, không được giảm coverage.
3. RED/GREEN lỗi citation aggregate: citation node con đã nằm trong
   `coveredNodeIds` của article aggregate phải được coi là hiện diện; vẫn kiểm
   document, page, evidence label và source metadata, không suy diễn entailment.
4. RED/GREEN độ bền provider: output JSON/schema lỗi được retry có giới hạn ở
   agent sinh câu trả lời; lỗi cuối phải giữ route, candidate/selected evidence
   và telemetry đã có thay vì trả trace rỗng.
5. Giữ Recall@5 làm metric retrieval công bằng và bổ sung full-context coverage
   riêng cho context thật sự đưa vào LLM. Không đổi gold/candidate, không cộng
   điểm giả định và không gọi API live trong verification offline.
6. Cập nhật ADR/Intent/Specification/API docs/status và UI cùng contract; chạy
   focused RED/GREEN, full pytest ba package, Ruff, mypy và web test/typecheck/
   lint/build. Chỉ chạy lại quality-check live khi người dùng chủ động xác nhận.

**Thứ tự phụ thuộc:** contract/ADR → focus → citation judge → provider/trace →
metric/report → docs và full verification. Mỗi lát phải xanh trước lát tiếp theo.

**Không thuộc lát này:** thay corpus, Tree/Graph/mapping/index, chỉnh câu gold,
tăng tỷ lệ câu xuyên văn bản để làm đẹp điểm, hoặc thay tham số thinking/context
khi chưa có A/B sau các bug fix.

Hoàn tất 25/09/2026: route mới serialize `HYBRID_RAG`/`HYBRID_ONLY` và đọc tương
thích nhãn cũ; focus không nâng clause từ Article hạng thấp hoặc xóa context;
aggregate citation dùng provenance cấu trúc; generator retry giới hạn và giữ trace;
report thêm `finalContextRecall` riêng, không thay Recall@5. Full repo 665 test pass,
Ruff/mypy và web test/typecheck/lint/build pass. Không gọi live API.

## T71 — Cân bằng accuracy, latency và token bằng evidence selection thích nghi

1. Giữ retrieval candidate pool rộng của T70 để không làm giảm recall, nhưng tách rõ
   `candidate evidence`, `selected answer context` và `cited evidence`. Thêm selector
   xác định, theo từng document và từng vế hỏi; không dùng một top-k chung cho mọi câu.
2. Phân loại mức suy luận độc lập với số document: câu tra cứu trực tiếp dùng fast path
   non-thinking ở `temperature=0`; câu nhiều vế, phép tính, ngoại lệ hoặc fallback dùng
   deep path thinking `high`. Fast path thất bại kiểm chứng phải tự nâng lên deep path.
3. Generator/verifier chỉ nhận selected context. Candidate pool vẫn được giữ trong audit
   nội bộ và trace; selector phải bảo đảm coverage mọi document bắt buộc, giữ candidate
   có tín hiệu từ nhiều retriever và mở rộng ngân sách cho câu rủi ro cao.
4. Bổ sung telemetry không chứa prompt/secret: latency theo stage, số candidate/selected/
   cited evidence, số provider call và usage token khi API trả metadata. Web phải hiển thị
   ba số evidence riêng thay vì nhãn `Evidence` mơ hồ.
5. RED/GREEN theo từng lát: selector/reasoning policy, workflow escalation, provider usage,
   API/web contract. Chạy focused tests, full pytest, Ruff, mypy, web test/build và live
   A/B đúng câu tra cứu mẫu; không sửa corpus, Tree, Graph, mapping hoặc benchmark.

Hoàn tất 24/09/2026: thêm selector 4/12 evidence mỗi document, fast non-thinking
và deep thinking `high`, tự nâng `FAST_TO_DEEP`, telemetry request-local và trace/UI
tách candidate/selected/cited. Focused 184 test và full repo 650 test pass; Ruff,
mypy, web test/typecheck/lint/build pass. Ba live run câu trực tiếp đều đúng và
`PASS` trong 3,59–4,28 giây với 101 → 3 → 3 evidence, 3 call, 9.093 token. Live
câu liệt kê ba quy chế dùng DEEP, repair rồi `PASS`; xem ADR-0037 và status để biết
chi tiết/giới hạn phép đo.

## T70 — Evidence-first workflow, không dùng top-5 làm trần trả lời

1. Khóa scope bằng parser xác định: nhận mọi năm corpus được nêu, dạng liệt kê
   `2010, 2014 và 2022`, viết tắt `QC`, số quyết định; vẫn ưu tiên cohort/admission
   và không biến năm đang học thành năm tuyển sinh. Scope nguồn là dữ liệu bất biến,
   router chỉ chọn chiến lược retrieval và không được thu hẹp nó.
2. Tách relevance order khỏi structural/context order. Mọi facet fusion dùng thứ
   hạng relevance thực, không dùng vị trí tuple đã sắp theo cấu trúc văn bản.
3. Bỏ trần top-5 khỏi runtime answering: retrieval độc lập từng văn bản bằng cả
   Standard và Hierarchical với candidate limit 100, deduplicate và bảo đảm scope.
   Focus chỉ thay parent/reorder, không xóa evidence còn lại. Recall@5 tiếp tục là
   metric evaluation riêng, không điều khiển context sinh câu trả lời.
4. Khi draft không có claim, verifier phải đánh giá rõ evidence có đủ trả lời hay
   không; nếu đủ thì chạy tối đa hai repair, nếu thực sự thiếu mới abstain. Verifier
   holistic phải rà từng evidence, mâu thuẫn và applicability; đưa ID nguồn bị bỏ
   sót vào feedback thay vì chỉ trả một boolean chung.
5. RED/GREEN theo từng lát; audit scope 200 candidate, workflow/full test, Ruff,
   mypy và live reproduction `pilot-008`. Không đưa câu hỏi, node hoặc đáp án gold
   vào production rule/prompt; không sửa corpus, Tree, Graph, mapping hay benchmark.

Hoàn tất 24/09/2026: multi-document dùng `BOTH` theo từng văn bản, candidate limit
100 và context nhóm theo document/relevance. Generator/verifier dùng provider
thinking `high` 65.536 token tách khỏi Clarification/Router non-thinking 8.192;
vẫn JSON mode và gửi `temperature=0` (DeepSeek không áp dụng temperature trong
thinking mode). Audit holistic + hai repair fail closed. Full repo 642 test pass,
Ruff pass, mypy 97 source pass. Live `pilot-008` lấy 118 evidence; draft đầu bị
bác và bản repair cuối trả đủ các nhóm chính, final `PASS`. Latency lượt accuracy-
first là 277,08 giây trước khi tách decision/reasoning provider; tối ưu latency là
lát riêng và không được phục hồi top-5 hoặc tắt audit. Xem ADR-0036.

## T69 — Ngăn evidence focus làm sai thứ hạng retrieval

1. Viết regression test tái hiện hai lỗi tổng quát: cụm mô tả phạm vi văn bản/năm
   bị hiểu nhầm là heading nội dung, và clause ngoài top-5 bị nâng lên thay thế
   evidence đã xếp hạng.
2. Giới hạn focus trong ngân sách evidence cuối; loại tín hiệu chỉ mang nghĩa phạm
   vi văn bản khỏi tập phrase dùng để chọn clause. Không hardcode Điều, node ID,
   câu hỏi gold hoặc đáp án.
3. Chạy focused workflow tests, full repo, Ruff/mypy và live API reproduction sau
   khi khởi động lại runtime; không đổi index, corpus, Tree, Graph hay mapping.

Hoàn tất 24/09/2026: focus chỉ được phép sắp xếp lại năm evidence cuối và không còn
coi cụm chỉ nhận diện phạm vi như “quy chế đào tạo/năm/văn bản” là heading nội dung.
Hai regression test dùng dữ liệu tổng quát, không chứa câu hỏi thật, Điều 42 hay đáp
án 60%. Full repo 628 test pass; Ruff và mypy pass. Live API trả `ANSWER`, dẫn đúng
Điều 42 trang 41; không rebuild hoặc sửa bất kỳ artifact dữ liệu nào.

## T68 — Chuyển toàn bộ LLM API từ FPT sang DeepSeek chính thức

1. Khóa contract DeepSeek chính thức bằng test: chỉ nhận
   `https://api.deepseek.com`, model API `deepseek-flash`, key
   `DEEPSEEK_API_KEY`, `temperature=0`, non-thinking và JSON mode; lỗi cấu hình
   phải dừng trước network, mọi `finish_reason` không phải `stop` phải fail closed.
2. Thay provider/settings FPT tại query-time, Graph extraction/review và
   LLM-as-a-judge bằng adapter DeepSeek dùng chung. Không fallback sang biến FPT,
   không đọc/ghi `.env`, không đổi prompt, retrieval, Tree/Graph/mapping hay API
   response contract.
3. Cập nhật các config Graph đang vận hành sang provider `DEEPSEEK_API` và model
   `deepseek-flash`; giữ nguyên artifact/báo cáo/ADR lịch sử để bảo toàn provenance.
4. Cập nhật `.env.example`, README/spec/intent/status và ADR mới thay quyết định
   provider hiện hành. Chạy focused tests theo từng lát, rồi full pytest, Ruff và
   mypy. Live smoke chỉ chạy khi key DeepSeek đã được người dùng cấu hình và có
   xác nhận gọi API.

Hoàn tất 24/09/2026: toàn bộ runtime chính và ba baseline đã dùng API DeepSeek
chính thức; repo chính đạt 626 test, Ruff và mypy 108 file nguồn; Standard/Hybrid/
Graph đạt 33/21/67 test. Artifact FPT lịch sử giữ nguyên provenance. Chưa gọi live
API và không đọc/sửa `.env` chứa secret.


## T67 — Chuẩn hóa ba luồng trả lời và câu hỏi nhiều vế

1. Đổi hành vi `GENERAL_LLM/OUTSIDE_DOMAIN` thành từ chối xác định, không gọi
   model, không retrieval/citation; giữ response union hiện hành để tương thích.
2. Thêm hợp đồng section nội bộ cho các câu hỏi con `Q1..Qn`; giữ dữ kiện chung,
   truy xuất câu đầy đủ và từng vế, sinh/kiểm chứng đúng thứ tự. Tình huống được
   cung cấp chỉ là test hành vi, không đi vào prompt hay luật production.
3. Renderer chỉ gắn `[E#]`, không lặp Điều/Khoản trong answer; chuẩn hóa tên ba
   văn bản kèm năm từ metadata khóa. Section thiếu nguồn không xóa section đã có
   căn cứ; toàn bộ thiếu mới trả `ABSTENTION`.
4. Cập nhật nhãn giao diện, contract/docs và test Python/TypeScript/E2E. Giữ
   DeepSeek-V4-Flash, `temperature=0`, một repair, retrieval/Tree/Graph/gold.


## T66 — Prompt tiếng Việt và trình bày căn cứ cho sinh viên

1. Rà hợp đồng đầu vào/đầu ra của năm agent; thiết kế prompt theo nhiệm vụ:
   xác định phạm vi, chọn retrieval, áp dụng quy tắc vào dữ kiện, kiểm chứng.
   Không dùng đáp án gold để viết ví dụ hoặc điều kiện riêng cho một câu hỏi.
2. Cải tiến generator/verifier đồng bộ: chấp nhận suy luận từ nhiều căn cứ và
   dữ kiện người dùng, giữ điều kiện/ngoại lệ, phân biệt thiếu căn cứ với phủ định;
   chỉ xuất kết luận và giải thích ngắn đủ kiểm tra. Schema JSON giữ nguyên.
3. Gửi bản nháp trước đó vào repair để mã lỗi theo số claim có nghĩa. Renderer
   giữ thứ tự claim/phép tính, thêm Điều/Khoản/Điểm và văn bản cạnh từng claim
   từ metadata đã xác minh. Không thêm lượt LLM để viết lại văn phong.
4. Kiểm thử payload, repair, multi-source citations và phép tính; chạy kiểm tra
   workflow/API và quality gates của package. Smoke FPT với fixture độc lập trên
   nhiều loại câu; báo rõ smoke không phải chứng minh chất lượng benchmark.

Hoàn tất 23/09/2026; kết quả kiểm chứng và giới hạn ở `docs/status/current.md`
và ADR-0033. Không thay retrieval/corpus/gold hoặc model/provider.


## T65A — Gỡ giới hạn local/OOM khỏi query-time FPT (23/09/2026)

1. Rà toàn bộ query-time để tách giới hạn model local khỏi giới hạn retrieval,
   API safety và schema; không đọc `.env` hoặc thay Tree/Graph/index.
2. Viết test tái hiện việc evidence trên 10.000 ký tự bị cắt mất document,
   prompt trên 100.000 ký tự bị từ chối và runtime chỉ cấp 2.048 output token.
3. Bỏ evidence trim và compact provider, dùng một FPT provider với 8.192 output
   token; nâng prompt guard lên 400.000 ký tự nhưng vẫn fail trước network ở input
   bệnh lý. Giữ `topK=5`, verifier và one-repair.
4. Chạy workflow/provider/API tests, full repo, Ruff và mypy; cập nhật ADR/spec,
   README/status. Live smoke chỉ chạy nếu cần đo, không dùng để thay test chất lượng.

Hoàn tất 23/09: bỏ trim evidence 10.000 ký tự và compact provider 1.024/2.048;
runtime dùng 8.192 output token, prompt guard 400.000 ký tự. Test tái hiện chứng
minh ba evidence tổng 21.000 ký tự vẫn giữ đủ ba văn bản. Full repo 615 test
pass (1 warning phụ thuộc), Ruff pass và mypy 96 source files pass. Không gọi live
API trong lát này; cần khởi động lại API đang chạy để nạp runtime mới.

## T65 — Trở về DeepSeek-V4-Flash qua FPT API (23/09/2026)

1. Khóa regression test cho runtime/CLI FPT và cấu hình ba baseline; không cho phép stale local provider âm thầm chạy.
2. Nối query-time vào FPT adapter hiện có, giữ prompt tiếng Việt, retriever và verifier; đổi CLI smoke sang xác nhận live API.
3. Cập nhật baseline Standard/Hybrid/Graph qua shared answer settings FPT, launcher và tài liệu; không đổi mô hình embedding hoặc graph extraction.
4. Chạy offline tests, lint/type và smoke live khi cấu hình hợp lệ. Sau đó kiểm tra đường dẫn/tiến trình, xóa chỉ model và công cụ llama.cpp đã tải trong hai repo.
5. Ghi ADR mới supersede ADR-0030, cập nhật spec/status/README; không đánh dấu hoàn tất nếu chưa xác minh.

Kết quả 23/09: migration code/doc và smoke live thành công; full test repo chính
614 pass, Standard/Hybrid/Graph baseline 33/21/67 pass. Sáu thư mục cache local
đã xác định (~30,9 GiB) nhưng lệnh xóa bị môi trường thực thi chặn trước khi
chạy. T65 còn mở cho bước xóa/xác minh sau xóa; `.env` baseline phải có key FPT
hợp lệ. Không chạm `.env`, corpus, embedding cache hoặc artifact retrieval.

## T64 — Chuyển query-time LLM sang Qwen3 Legal 4B Q4_K_M qua llama.cpp (21/09/2026)

Mục tiêu là thay backend FPT của Adaptive workflow bằng
`luanngo/Qwen3-4B-VietNamese-Legal-Chat` chạy local qua API OpenAI-compatible
của llama.cpp. Phạm vi gồm Clarification, Routing, General, grounded generator
và runtime verifier; LLM-as-a-judge của evaluation là cấu hình độc lập và không
đổi trong task này. Tree v1.1, Graph/mapping v4.2, retriever và HTTP response
contract giữ nguyên.

1. Viết test RED cho settings loopback, model alias cố định, request JSON có
   `temperature=0`, `response_format=json_object`, lỗi timeout/HTTP/output và
   runtime dùng provider local trước khi nạp artifact.
2. Thêm adapter llama.cpp riêng trong `providers/`, nối runtime/CLI qua provider
   boundary; không sửa adapter FPT của pipeline Graph và không fallback âm thầm.
3. Việt hóa toàn bộ chỉ dẫn gửi tới LLM query-time, gồm Clarification, Routing,
   General, grounded generation, semantic verifier, repair và provider smoke;
   giữ tên trường JSON kỹ thuật theo schema hiện hành.
4. Thêm script PowerShell có validation để tải/chuyển model BF16 sang GGUF rồi
   lượng tử `Q4_K_M`, và launcher bind `127.0.0.1` cho RTX 2050 4 GB. Khởi điểm
   context 16.384, KV Q8, Flash Attention, một slot; cho phép hạ GPU layers nếu
   thiếu VRAM mà không đổi workflow.
5. Chạy focused/full pytest, Ruff, mypy; nếu binary/model chuẩn bị thành công,
   chạy health + structured provider smoke local. Cập nhật ADR, README, API
   contract, repository layout và status; ghi rõ giới hạn chất lượng 4-bit và
   không coi smoke là benchmark.

Hoàn tất 21/09: Binary llama.cpp CUDA (tag b11065) và checkpoint
`luanngo/Qwen3-4B-VietNamese-Legal-Chat` (revision `a3f03d36ff...`) đã tải và
lượng tử Q4_K_M (2,38 GB, SHA-256 `b9212e27...`). Khởi động llama-server tại
`127.0.0.1:8080` với context 16.384, KV Q8, Flash Attention; VRAM thực tế đo bằng
`nvidia-smi` là ~2,37 GB / 4 GB trên RTX 2050. Toàn bộ prompt query-time được
Việt hóa 100%. Live API qua FastAPI: đơn văn bản 3626/2022 trả trong 14,41s với
citation `Điều 21, Khoản 5`, PASS; đa văn bản trả trong 33,46s với đầy đủ 3 quy chế
2010/2014/2022, PASS. Full test 627 passed (1 warning Starlette), Ruff passed,
mypy 126 source files passed.

Không đọc/ghi `.env`; local settings có mặc định loopback an toàn và `.env.example`
chỉ minh họa override không chứa secret. Model/binary/GGUF nằm trong
`data/model_cache/` đã bị Git bỏ qua.

## T63 — Dọn báo cáo lịch sử khỏi `data/reports` (17/09/2026)

Tiếp nối T62, chỉ chuyển 35 file **ở gốc** `data/reports/` thuộc Tree/Graph
v1–v4.1, pilot R2 cũ và snapshot workflow trước sửa. Giữ 17 file hiện hành:
quality/topology v4.2/v5, pilot so sánh v4.2/v5, input audit v5, route dev mới
và báo cáo gold do người biên soạn quản lý. Chuyển thêm 3 pilot đã ở
`_archive/cleanup-2026-08-30/` sang archive ngoài `data`, giữ nguyên cấu
trúc con; giữ `bookrag-v5/`. Không đụng `data/benchmarks`.

1. RED: kiểm layout và hai R2 lock. Sao lưu 38 file sang ZIP và thư mục
   `output/archives/legacy-reports/`, đối chiếu SHA-256 trước/sau. Không sửa
   nội dung hoặc hash lock/report.
2. Chuyển đúng 35 file khỏi gốc reports. Sửa test/đường dẫn tiêu thụ lịch sử
   để đọc archive, giữ config/manifest hash-bound bất biến. Lệnh tái lập lịch
   sử có thể cần truyền path archive hoặc khôi phục đúng file về path cũ.
3. GREEN: full pytest, Ruff/mypy nếu source đổi, kiểm lại R2 lock, report v4.2/v5
   và inventory 17+35; ghi vị trí/restore trong data map, architecture, status
   và ADR. Archive local/ignored, không commit dữ liệu lớn.

Không xóa trực tiếp report vì chúng còn là provenance, và không coi các báo
cáo gold, v4.2/v5 hay snapshot so sánh matched là file rác.

Hoàn tất 17/09: `data/reports/` còn 17 file gốc và `bookrag-v5/` (1 file).
35 file gốc + 3 file `_archive` cũ nằm trong `output/archives/legacy-reports/`;
38/38 hash khớp ZIP hoàn chỉnh. R2 lock v1/v2 và CLI compare mặc định PASS,
full pytest 587 passed (1 warning), Ruff và mypy 122 source passed. Nội dung
report/config/lock không đổi; xem ADR-0029 và `data/README.md`.

## T62 — Di dời artifact Tree/Graph/mapping lịch sử khỏi `data/processed` (17/09/2026)

Người thực hiện yêu cầu `data/processed` chỉ giữ Tree v1.1, Graph/mapping v4.2
và bộ v5. Lần xóa thử 22 file cũ làm 58/577 test thất bại vì pipeline lịch sử
còn tham chiếu trực tiếp; đã khôi phục 22/22 hash và 577 test đạt. Không đổi
byte/hash của artifact hiện hành, corpus hoặc gold.

1. Lưu bản cũ ở `output/archives/legacy-processed/` từ ZIP đã kiểm 22/22
   SHA-256; test layout/khả năng đọc nguồn lịch sử. Không dùng nguồn v1.1
   thay cho Tree cũ vì điều đó đổi nghĩa/hash thí nghiệm.
2. Chuyển các tham chiếu code/config/test *lịch sử* sang archive theo tên file
   chính xác; giữ runtime v4.2/v5 và manifest hiện hành. Kiểm từng nhóm
   pipeline dữ liệu, graph extraction/publication, retrieval/eval. Không skip
   hoặc xóa test để lấy màu xanh.
3. Chỉ khi mọi consumer đạt test, gỡ 22 bản gốc khỏi `data/processed`; kiểm
   đúng allowlist 10 file còn lại, full pytest/Ruff/mypy, quality/runtime smoke
   offline và hash của bộ giữ lại. Ghi quy tắc restore/deprecation vào ADR,
   README, repository layout và status. Archive ở ngoài `data`, không commit
   artifact sinh tự động.

Rủi ro: manifest/report lịch sử có đường dẫn nguồn hash-bound, nên nếu test
cho thấy đổi đường dẫn làm sai provenance thì dừng và giữ bản gốc thay vì sửa
manifest cho qua hoặc âm thầm vô hiệu pipeline.

Hoàn tất 17/09: 22/22 hash khớp ZIP, `data/processed` còn đúng 10 file.
Config hash-lock không đổi; đường dẫn lịch sử được chuyển ở code/test hoặc
fallback retrieval có allowlist. Full pytest 583 passed (1 warning), Ruff và
mypy 122 source passed. Quality v4.1/v4.2/v5 PASS; loader hierarchy v1,
v4.1, v4.2, v5 nạp offline. Xem ADR-0028 và `data/README.md` để khôi phục.

## T34G — Rà overfit và tổng quát hóa câu nhiều ý (17/09/2026)

T34F là bug fix có một live success, chưa chứng minh mọi cách hỏi. Review code
thấy prompt dùng con số đúng ca báo lỗi (`120 * 5 / 100 = 6`) và retrieval facets
chỉ bật khi có 2–4 dấu hỏi trong một văn bản. Không hard-code kết luận pháp lý
hay đọc gold ở runtime, nhưng hai heuristic trên cần mở rộng có kiểm soát.

1. RED/GREEN prompt: thay ví dụ số cụ thể bằng quy tắc phần trăm ký hiệu, vẫn
   yêu cầu tổng và tỷ lệ xuất hiện trong câu hỏi/nguồn dẫn. Sửa đoạn prompt bị
   nối sai câu. Kiểm validator trên nhiều tổng/ngưỡng khác nhau, không chỉ 120/5.
2. RED/GREEN truy vấn: tách các vế hỏi tường minh theo dấu hỏi, chấm phẩy và
   danh sách đánh số; không tách số thập phân/GPA. Giới hạn số facet và giữ
   nguyên full query; không tự diễn giải các câu kể thành câu hỏi. Hợp nhất
   evidence trong `topK` và giữ document coverage khi hỏi xuyên văn bản.
   Kiểm bằng fake retriever trên chủ đề khác tốt nghiệp, một và nhiều quy chế,
   câu đơn không tăng lượt retrieval.
3. Chạy full pytest/Ruff/mypy, smoke không dùng câu chính để tune; ghi rõ giới
   hạn: query decomposition heuristic không bảo đảm recall mọi cách diễn đạt,
   semantic PASS vẫn là judgment cùng model, benchmark do người dùng khóa sau.
   Không sửa gold/corpus/Graph/API shape.

## T34F — Câu nhiều ý QH-2022 bị từ chối sai (17/09/2026)

Triệu chứng: câu tốt nghiệp có `QH-2022` nhận `ABSTENTION` dù Điều 46–47
3626/2022 chứa căn cứ. Rà PDF canonical trang 48–50 xác nhận Điều 46(1)(đ)
yêu cầu ngoại ngữ, Điều 47(10) cho hoàn thành trong 3 năm sau khi phải ngừng
học, Điều 47(5)(a)/(7) quy định hạng Xuất sắc và hạ một hạng khi khối lượng
học phần phải học lại vượt 5%. Không sửa gold candidate hoặc lấy gold làm dữ
liệu runtime.

Lát 1: thêm RED/GREEN cho biến thể `QH-2022` ở question-scope, bảo đảm chọn
duy nhất 3626/2022 và không suy năm học thành năm tuyển sinh. Lát 2: đo/kiểm
retrieval trên câu nhiều vế; top-5 hiện không chứa Điều 47 ngay cả khi lọc
3626/2022. Thiết kế retrieval nhiều truy vấn con từ chính các mệnh đề hỏi,
giữ một ngân sách evidence cuối có giới hạn và citation/semantic verifier như
cũ; thêm test fake retriever chứng minh giữ nguồn cho mọi vế và câu đơn không
đổi. Lát 3: chạy workflow/API regression, full tests/lint/type check và live
FPT smoke được người dùng cho phép; kiểm trace, citation và kết luận với PDF.
Nếu verifier còn từ chối dù evidence đủ, báo rõ mã lỗi trong trace, không biến
`FAIL` thành `PASS` hoặc gắn nhãn thiếu corpus cho lỗi sinh/kiểm tra.

## T34C–T34D — Format câu trả lời và kiểm phép tính (16/09/2026)

Đầu vào tham khảo là mẫu “Tiêu chuẩn trả lời câu hỏi pháp luật / quy chế đào tạo”
do người thực hiện cung cấp. Áp dụng nguyên tắc đúng phiên bản/đối tượng, từng
nhận định có citation và phép tính có đầu vào–biểu thức–kết quả; không áp dụng
khung sáu mục bắt buộc cho mọi câu, không thêm câu “không phát sinh phép tính”
vào câu hỏi phi số liệu, và không mở rộng ngoài ba quy chế ĐHQGHN. Không đổi
response union/API, route, corpus, model hoặc benchmark/gold.

Thứ tự lát cắt: (1) renderer xác định cho grounded `ANSWER` sau khi claims đã
qua verifier, giữ text claim và gắn nhãn citation từ metadata tin cậy; câu một
văn bản và nhiều văn bản có tiêu đề phù hợp, mục tính toán chỉ khi có phép tính.
(2) validator số học tách biệt dùng phép tính Decimal/Fraction, chỉ chấp nhận
biểu thức cộng–trừ–nhân–chia có giới hạn và kiểm kết quả/làm tròn, không dùng
`eval`. Tích hợp vào deterministic verifier trước lời gọi semantic LLM; lỗi
số học hoặc thiếu phép tính ở câu yêu cầu tính với đủ dữ kiện đi qua tối đa một
repair hiện có, lần hai abstain. (3) prompt ngắn chỉ dẫn tách đúng loại tín chỉ,
không lấy công thức/ngưỡng của quy chế khác, không tự giả định đầu vào; chạy
fake-provider regression, full suite, rồi live smoke opt-in cho hai trường hợp
trực tiếp và tính tín chỉ. Chỉ ghi số liệu/metadata, không log key.

Rủi ro: kiểm số học không chứng minh dữ liệu đầu vào, công thức hay văn bản áp
dụng đúng; semantic verifier và đánh giá độc lập sau này vẫn cần. Nếu expression
không nằm trong grammar an toàn hoặc phép chia/làm tròn thiếu căn cứ, không
đưa ra một con số được coi là đã kiểm chứng.

## Graph v5 — kế hoạch mới ngày 08/09/2026

Mục tiêu: xây riêng `data/processed/clean-graph-v5.json` và
`data/processed/entity-tree-mapping-v5.json` với Gradient-based ER lấy cảm hứng
từ BookRAG. Không ghi đè v4.2 hoặc đổi baseline mặc định. ADR-0023 đã ghi nhận
lựa chọn model và gradient được người thực hiện xác nhận:

- Embedding: `namnguyenba2003/Vietnamese_Law_Embedding_finetuned_v3_256dims`.
- Reranker: `AITeamVN/Vietnamese_Reranker` (không dùng Qwen reranker).
- LLM: `DeepSeek-V4-Flash` qua FPT Marketplace (không dùng GLM-5.2).
- Gradient: `current >= previous * g`, `g = 0.6`; cập nhật `previous` theo
  candidate vừa chọn. Sửa lỗi tác giả thành so sánh hai độ dài; chọn hết→NEW.
  Bug fix có marker/comment/test riêng, không gọi là tái lập nguyên bản.

Thứ tự: **T61A đầu vào/contract → T61B lõi ER → T61C runtime → T61D review và
publication → T61E kiểm chứng retrieval**. Ngày 13/09, các bước kỹ thuật T61A–E
đã chạy trên 1.513 Tree node và xuất Graph v5 sạch. Paired development matched
trả `REVIEW_REQUIRED` (Recall@5 v5 0,7500 so với v4.2 1,0000); đây là mốc
hoàn tất xây artifact/kiểm chứng, **không phải** quyết định thay baseline R2.

1. Khóa nguồn trước ER, thứ tự xử lý và hash. Kiểm tra extraction report có giữ
   đủ mention, description, origin node và relation endpoint hay không. Không
   mặc định nguồn identity v4 là raw mention. Thiếu thì báo cần re-extraction.
2. Cài ER tuần tự: vector top-k → rerank → chọn prefix theo độ giảm điểm →
   NEW/LLM selection → merge được chọn và cập nhật representation/index;
   exact identity/alias shortcut được xử lý riêng, singleton không tự merge.
   Lưu trace từng bước, redirect và union evidence; failure không là NEW.
3. Kiểm model revision, chiều embedding/truncation/normalization thực tế và miền
   score reranker; không suy dimension từ tên hoặc dùng raw logit như xác suất.
   Dự kiến embedding/reranker local, DeepSeek qua FPT; kiểm device/dtype/batch
   phù hợp GPU 4 GB, không tự đổi model. Nối provider rồi smoke nhỏ trước full;
   checkpoint/resume khóa input/config/model/order hashes, không tái dùng cache
   sai cấu hình. Không gọi mạng trong unit test.
4. Xử lý endpoint relation theo lineage hợp lệ hoặc re-extraction, review các
   candidate và merge; giữ nguyên quote/provenance. Sinh graph, mapping, redirect,
   unresolved report và manifest đồng bộ sau khi các gate đạt.
5. Audit coverage/hash/evidence/endpoint/ownership/redirect; chạy paired
   development với query-time config matched giữ nguyên ngoài artifact v5.
   Đây là kiểm chứng phát triển, không phải gold và không tự phê duyệt R2.

Đánh dấu code mới bằng module docstring `BOOKRAG_V5_EXPERIMENT` và link ADR-0023;
không nhân bản package theo version. Dự kiến đặt logic trong
`graph/entities/gradient_resolution.py`, adapter trong capability provider,
publication trong `graph/publication/`; test phản chiếu cùng cấu trúc. Chỉ tạo
file khi có logic thật. README sẽ có bảng đường dẫn → bước thuật toán để dễ xem.
Thay đổi layout sẽ được cập nhật cùng lát code, không thêm placeholder trước.

T61A kết luận phải re-extract từ Tree v1.1: audit hash-bound có 1.513 target node,
nguồn entity v4 phụ thuộc canonical và thiếu description; relation dùng endpoint
canonical. Không đảo ngược merge hoặc đổi hash để nhận input cũ. Chi tiết nguồn
và policy tại `docs/specs/gradient-er-v5-contract.md`.
Bước T61B2/B3 và T61C đã hoàn tất kỹ thuật; chi tiết kết quả/giới hạn hiện tại
ở `tasks/todo.md` và `docs/status/current.md`.

Checkpoint trước full run: T61A/B có test offline đạt; model adapter smoke đạt,
config/revision/hash/ngân sách được khóa và có live opt-in. Checkpoint trước
publication: không failure, đủ review và provenance; không tự nâng approval.
Hai JSON đích đã xuất riêng v5 sau các gate; runtime live dùng opt-in và không
hiển thị credential. Phần ghi chép checkpoint ở trên là lịch sử trước full run.

## Tiến độ reranker — 08/09/2026

Theo ADR-0022 và xác nhận của người thực hiện, giữ Standard v1.1 disabled và dùng
`hierarchical-v4-2-matched.yaml` với token overlap bằng 0 cho bước freeze tiếp theo.
Pilot trên 16 grounded dev giữ Recall@5 0.7708/1.0000; matched repeat cùng signature.
Chỉ lát reranker của T59 đã thực hiện. T58/T58A, protocol đầy đủ và gate/phê duyệt
T57 vẫn còn; chưa bắt đầu candidate/gold. Phân tích chênh lệch reranker bên dưới
là bối cảnh lịch sử đã được giải quyết bằng cặp matched này.

## Phạm vi và kế hoạch metric — chốt hai tầng ngày 07/09/2026

Người thực hiện chọn **chỉ Tầng 2 — Hiểu câu hỏi/retrieval và Tầng 3 — Sinh/kiểm
tra câu trả lời**, theo mục 4/5 của
`data/benchmarks/edu-law-evaluation-framework-v1.md` và ADR-0021. Phần này thay các
đề xuất rộng hơn về đánh giá trong review 06/09 bên dưới. Phạm vi đã xác nhận;
config, gold annotation, ngân sách mẫu, lịch và phê duyệt R2/B1 vẫn chưa tự được duyệt.

### Metric nào, dữ liệu nào, task nào?

| Nhóm | Metric chính | Phụ/chẩn đoán | Gold/tập chấm | Triển khai/chạy |
|---|---|---|---|---|
| Tầng 2: phân tích câu hỏi | Route Macro-F1; Slot micro-F1 | Route Accuracy, confusion/support; Slot Exact Match; Clarification P/R/F1 | Expected route theo policy; closed slot/value và missing slots có review | T58A → T50B → T54 |
| Tầng 2: retrieval | Recall@5 theo evidence requirement groups | MRR@5; Context Precision@5 nếu đủ labels; document coverage; median/p95 latency | 130 expected grounded; exact node/quote và nhóm alternatives khóa trước run | T58 → T50A → T52/T54 |
| Tầng 3: answer | Citation Accuracy; Reasoning Accuracy; Conclusion Accuracy | Strict Answer Success = AND ba score; error taxonomy | Reference answer + gold evidence + output + actual context, judge được human-calibrate | T58 → T50C → T59A → T52/T53/T54 |
| Tầng 3: verifier | Verifier F1, positive = answer có lỗi | Precision/Recall; FAR/FRR; independent Repair Success Rate | Held-out valid/invalid challenge set; nhãn lỗi/repair eligibility độc lập verifier | T50D + T60 → T54 |

Công thức và tình huống biên nằm tại framework mục 4/5/9/10, không tạo thêm một
bộ generic faithfulness/correctness judge trùng ba answer score. Chi tiết phải
được khóa trong protocol T59, cài đặt và kiểm bằng fixture tính tay; việc ghi
tên metric ở đây không có nghĩa `eval_harness` đã hỗ trợ chúng.

### Phân tích và cải tiến so với framework gốc

1. **Route không có mẫu số 150 mặc định.** Giữ 150 câu nhưng mục tiêu route có
   135 nhãn (130 grounded + 5 general); clarification/abstention không bị ép route.
   Route gold theo policy/rationale, không đổi theo retriever thắng trên test.
   Slot micro-F1 cần annotation đầy đủ cả case không có slot để bắt hallucination.
2. **Recall phải có nghĩa vụ bằng chứng rõ ràng.** Một group được thỏa bởi một
   phương án đầy đủ; acceptable ID không thay mọi required group. Top-5 đếm unit
   cuối, coverage phải còn trong context thực dùng, không suy bằng prefix ID.
3. **Context Precision@5 giữ mẫu số 5**, nhưng chỉ là precision theo unit, không
   phải tỷ lệ token hữu ích trong một Điều dài. UNJUDGED không tự là irrelevant;
   cần relevance review hoặc khai báo NOT_EVALUATED cho metric phụ trước final run.
   Đã chọn chấm nhưng còn thiếu relevance label phải ghi INCOMPLETE.
4. **Ba answer score tách riêng.** Expected non-grounded là N/A; expected grounded
   nhưng không trả lời/generation fail là 0, không biến thành N/A để tăng accuracy.
   Judge failure phải giải quyết hoặc để report incomplete, không tự gán điểm.
5. **Verifier cần gold độc lập.** FAR = FN/(TP+FN), FRR = FP/(TN+FP). Repair thành
   công phải được đối chiếu lại nguồn/rubric, không lấy verifier tự PASS làm gold.
   So output trước/sau verifier, không trộn stage hoặc coi abstain là sửa answer đúng.
6. **Đúng phạm vi hai tầng.** Không lập gold riêng hoặc công bố Legal Data/Tree
   Accuracy, Entity/Relation F1, Mapping Accuracy, Behavior Accuracy hay E2E Success.
   T57 kiểm baseline; T38/T49 kiểm workflow/browser vẫn giữ như gate kỹ thuật.

### Ba thí nghiệm còn lại được hiểu thế nào?

- **A/T52:** B1 dense-only, B2 dense+lexical, B3 Entity Graph-guided và Ours
  adaptive routed trên cùng grounded IDs và cùng output stage; báo retrieval +
  ba answer score. B2/B3 phải có config/algorithm được T59 khóa; S0/H1 tùy chọn.
- **B/T53:** `(2B,4B) × (Base,SFT)`, fixed context/hash; chấm ba answer score trước
  repair, latency/compute là metadata phụ. Không bỏ QLoRA vì giới hạn metric.
- **C/T54:** route/slot/clarification và retrieval/answer của Ours trên từng subset;
  verifier F1/FAR/FRR/repair trên challenge riêng. C vẫn dùng workflow thật nhưng
  **không còn metric tổng Tầng 4**. Ours và B1/B2/B3 so paired để phân tích workflow.

### Lát triển khai scorer T50A/T50C — 18/09/2026

- Đặt scorer và contract thuần trong `packages/eval_harness/src/edu_law_eval/`,
  không ghép vào runtime `CitationVerifier` hoặc sửa pilot Recall theo ID đã phát hành.
  Test nằm trong `packages/eval_harness/tests/`; README của package ghi API và
  phạm vi sử dụng. Report development/final về sau thuộc `data/reports/` và phải
  có manifest/hash; test/nháp ghi vào `tmp/`, không ghi đè report cũ.
- T50A: chấm top-5 unit context cuối theo requirement group `anyOf`/`allOf`,
  exact/explicit text coverage, relevance/MRR và P@5 với `UNJUDGED`. Dùng fixture
  tính tay trước; không đọc benchmark test để hiệu chỉnh.
- T50C: chấm từng answer bằng ba score 0/1, kiểm citation metadata độc lập trước
  judge, tách N/A/no-answer/evaluation-failed và PRE/POST. Adapter FPT dùng
  `DeepSeek-V4-Flash`, gửi `temperature=0` cho mọi call/retry; fake provider trong
  unit test, không gọi live. Lưu model, decoding và prompt hash, không lưu key.
- Thứ tự: contract/test RED → scorer retrieval GREEN → judge contract/test RED →
  adapter/aggregation GREEN → test/lint/type check → cập nhật status/todo. T50
  runtime/report wiring và T59A human calibration vẫn chờ gold/protocol đã khóa.

Kết quả lát code: T50A/T50C scorer trên fixture/development đã triển khai và
kiểm bằng 52 test của `eval_harness`, Ruff, mypy và full suite 608 test (một
warning Starlette). Hai task tổng vẫn mở để nhận gold/protocol khóa và nối report
T50; chưa chạy API judge live hoặc tạo điểm benchmark cuối.

### Thứ tự khả thi và đầu ra kiểm chứng

```text
T58 (gold QA) → T58A (semantic labels) → T59 (protocol/rubric)
F05 + T59 → T57 (gate kỹ thuật + phê duyệt R2 hiện hành)
T57 + T58A + T59 → T15–T17 → T18 (B1) → T60 (verifier challenge)
T58/T58A + T59 → T50A/T50B/T50C/T50D (scorer độc lập trên dev)
T50C + T50D → T59A (human calibration + khóa judge)
T18 + T38 + T50A–T50D + T59A → T50 (runtime/report integration)
T50 → T52; T50 + T51 + T42/T43 → T53
T50 + T52 + T60 → T54 → T55 (báo cáo chỉ metric Tầng 2/3)
```

Gate protocol T59 đi trước authoring; calibration T59A đi trước **chạy test**,
không chặn vô lý việc soạn gold trong khi generator/verifier còn phát triển.
Development fixtures và held-out verifier variants không được lẫn question family.

Ngân sách annotation đề xuất: giữ 150 QA case; semantic labels gắn trên chính
các case đó; 20 cặp verifier valid/invalid (40 fixture) là bộ riêng; tối thiểu
20 dev output calibration và 30 final output human audit. Đây là mốc khởi điểm
cần xác nhận nguồn lực, không phải cỡ mẫu đủ chứng minh mọi lỗi. T59 phải ước tính
generation/judge calls theo condition/stage; không tự thêm S0/H1/ensemble judge.
Phần thời gian bỏ metric Tầng 1/4 ưu tiên cho kiểm gold, calibration và viết báo cáo.

## Kết luận review và kế hoạch còn lại — 06/09/2026

**Đánh giá:** kiến trúc và nền retrieval đã có, nhưng kế hoạch cũ chưa đủ để bảo
đảm chatbot trả lời đúng hoặc kịp nộp báo cáo. Các mục lịch sử phía dưới mô tả việc
đã làm, không phải bằng chứng gold/end-to-end. Bỏ 9B và deadline 20/11/2026 đã được
người thực hiện yêu cầu (ADR-0020); lịch và backlog bổ sung dưới đây là **đề xuất
chờ xác nhận**, không thay cho phê duyệt checkpoint hay cho phép chạy live.

Hiện hành: Clean Tree v1.1 có 1.513 node; Graph v4.2 có 1.664 entity/2.574 relation;
index có 164 Điều. F01–F05 đã qua 313 test/Ruff/mypy và paired development pilot.
Recall@5 Standard/Hierarchical là 0,7708/1,0000 trên **16 câu grounded trong bộ 22
câu development**. Đây là kết quả trên dữ liệu đã dùng phát triển; không phải độ
chính xác trả lời, semantic quality của toàn graph hoặc kết quả trên 150 câu test.

Những khoảng trống cần xử lý trước khi tuyên bố chất lượng:

1. **T57 — nguồn và baseline mới:** kiểm chứng mẫu PDF/Tree/quan hệ theo nguồn;
   phân biệt human review với LLM/assistant review. Lock R2-v2 cũ gắn Graph v4.1,
   không thay được lock mới sau sửa evidence. F03 hiện kiểm đường dẫn, chưa phải
   đầy đủ kiểm hash nội dung/index trước runtime.
2. **T58 — gold QA contract:** schema T13 hiện có nhãn/evidence ID nhưng chưa có
   reference answer, user context, quote và nhóm căn cứ thay thế. Cần contract và
   validator trước khi soạn 150 câu; candidate/silver chưa phải gold.
3. **T59/T50 — protocol và scorer sớm:** thống nhất metric Tầng 2/3 với A/B/C;
   chấm riêng Citation Score, Reasoning Score, Conclusion Score; calibration
   judge/reviewer trước final run. Không chờ API/web xong mới viết metric harness.
4. **So sánh công bằng:** Standard hiện `reranker: DISABLED`, Hierarchical dùng
   token-overlap final rerank. Spec 8.2 yêu cầu cùng reranker, nên cần chốt protocol
   trên dev: matched rerank để tuân spec, hoặc ADR sửa thành so sánh toàn pipeline.
   Không quy mọi chênh lệch cho graph khi còn khác fusion/rerank/expansion.
5. **Runtime/citation:** generator phải gắn claim tới đúng Điều/Khoản/Điểm trong
   evidence thực sự; verifier kiểm support chứ không chỉ kiểm ID tồn tại. Clarify
   cả chủ thể/chương trình/văn bản khi thiếu thông tin có thể làm đổi kết luận,
   không biến mọi câu thành câu hỏi khóa/năm.
6. **Tiến độ:** làm vertical slice Standard QA và pilot QLoRA trong tháng 9;
   viết báo cáo từ tuần đầu, không dồn ba thí nghiệm và viết vào hai ngày cuối.

Thứ tự nền của review 06/09 (chi tiết mới hơn xem sơ đồ metric 07/09 ở trên):

```text
F05 → T57 (audit + lock + người thực hiện duyệt R2 hiện hành)
T13 → T58 (gold schema) → T59 (protocol/rubric) → T50A (scorer dev)
T59 → T57 (chốt protocol trước freeze; audit nguồn có thể làm sớm)
T57 + T58 + T59 → T15–T17 → T18 (B1)
T31/T32 → T36/T37 → T33–T35/T38 → T45/T46 → T48/T49
T39/T40 → T41 (pilot sớm) → T42/T43 → T53
T18 + T38 + T50A → T50 → T51–T54 → T55
T55A (viết từ đầu) → T55B (bản đầy đủ) → T55C (phản hồi) → T55
```

Các nhánh có thể xen kẽ theo dependency, không đợi xong cả benchmark mới viết
runtime. Không dùng test benchmark để chọn prompt/router/model/checkpoint.

## Đợt sửa sau review — 06/09/2026

Người thực hiện đã yêu cầu lập plan và sửa năm vấn đề review. Bổ sung vào kế hoạch
hiện có, không bỏ các task sản phẩm/benchmark còn mở.

1. **F01:** Lưu thứ tự các mảnh nguồn khi parse; ghép evidence theo nguồn và đồng
   nhất phạm vi nội dung/trang của SourceResolver. Không sửa nội dung pháp lý.
2. **F02:** Chấm exact evidence thay vì suy luận từ prefix ID; chỉ tính coverage của
   aggregate khi có danh sách node thực sự được bao phủ. Acceptable evidence phục vụ
   relevance, không tự thay thế mọi required evidence trong câu hỏi nhiều ý.
3. **F03:** Chặn pilot trộn Graph/Mapping/Tree/config trước khi mở index hoặc encoder.
4. **F04:** Bác có chọn lọc ba cạnh DEFINED_IN sai đã xác minh; xuất Graph/Mapping mới
   với review audit ghi rõ assistant review, không giả danh human review.
5. **F05:** Xuất bộ artifact sửa lỗi riêng, kiểm tra hash/link, rebuild index và pilot
   nếu môi trường cho phép; kết quả cũ giữ nguyên và không đại diện code mới.

Thứ tự: F01 → F02/F03 → F04 → F05. Test hồi quy chạy trước fix; full pytest, Ruff,
Mypy và kiểm tra artifact sau cùng. Không gọi API LLM, không đọc `.env`, không ghi
đè Clean Tree/Graph v4.1/index/báo cáo lịch sử. Không tự duyệt benchmark/R2 mới.
Rủi ro chính là đổi hash dây chuyền: giữ ID/nội dung/review node cũ, chỉ bổ sung
thông tin thứ tự; mọi artifact mới phải trỏ cùng Tree mới.

## Kiểm soát tài liệu

| Trường | Giá trị |
|---|---|
| Trạng thái | Phạm vi nền/model và hai tầng đánh giá đã xác nhận; protocol implementation/lịch/gate còn mở |
| Tên đề tài | Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng |
| Đặc tả | `docs/specs/adaptive-legal-tree-graph-rag-spec.md` v0.18.0 |
| Ngày cập nhật | 2026-09-07 |
| Thời gian còn lại | 07/09–20/11/2026: 75 ngày lịch; gồm cả viết và sửa báo cáo |
| Task chi tiết | `tasks/todo.md` |
| Gate còn mở | T57/T59/T59A: baseline, protocol, judge; lịch/nguồn lực cần xác nhận |

## Tổng quan

“Truy vấn” trong đề tài gồm cả truy xuất đúng tài liệu/đoạn bằng chứng và trả lời
hỏi–đáp dựa trên bằng chứng đó. Corpus chỉ có ba quy chế 3079/2010, 5115/2014 và
3626/2022.

Phương pháp RAG thích ứng giữ nguyên thiết kế đã thống nhất:

```text
Clarification
    → Routing
        → STANDARD_RAG
        → HIERARCHICAL_RAG (Legal Tree–Graph)
        → GENERAL_LLM
    → Grounded Answer & Citation Verification cho hai nhánh RAG
```

Dự án đồng thời fine-tune Qwen 3.5 Base 2B và 4B bằng QLoRA để đánh giá
offline. Demo dùng LLM API, không phụ thuộc checkpoint fine-tune.

## Nguyên tắc

- Dữ liệu sạch, provenance và citation canonical là nền tảng không được cắt.
- Standard và Hierarchical RAG dùng cùng clean corpus/content representation.
- Entity/relationship retrieval luôn ánh xạ về tree node cung cấp evidence.
- Workflow có typed state, edge rõ và repair tối đa một lần.
- General LLM chỉ cho câu rõ ràng ngoài miền, không retrieval/citation ĐHQGHN.
- Câu trong phạm vi thiếu evidence phải abstain, không chuyển General LLM.
- Development set dùng để tune; benchmark test khoảng 150 câu chỉ dùng đánh giá.
- Chỉ evaluation contract và development set 20–30 câu đi trước retrieval; benchmark
  đầy đủ được biên soạn sau R2, khi Standard/Hierarchical config đã khóa.
- Thí nghiệm retrieval và thí nghiệm model tách nhau để quy nguyên nhân.
- Mỗi task hoàn thành trong một phiên tập trung và chạm tối đa khoảng năm file.

## Quyết định kiến trúc

1. **Corpus khóa:** đúng ba canonical document; text 3626 chỉ hỗ trợ extraction.
2. **Cây phân cấp:** Document→DocumentPart→Chapter→Section→Article→Clause→Point,
   chỉ lưu cạnh `CONTAINS`; toán tử parent/children/siblings được suy ra.
3. **Entity graph giới hạn:** bốn entity và sáu relation theo ADR-0013,
   JSON/NetworkX, không Neo4j trong MVP.
4. **Standard RAG:** dense + lexical retrieval, RRF/fusion và optional reranker.
5. **Hierarchical RAG:** entity graph traversal, entity–tree mapping, tree expansion
   và hợp nhất candidate trước final rerank.
6. **Adaptive workflow:** Clarification và Router chọn ba nhánh có giới hạn.
7. **Grounded verifier:** claim/citation/evidence/applicability; repair một lần.
8. **General LLM tách biệt:** answer mode/notice riêng, citations rỗng.
9. **QLoRA offline:** 2B/4B Base/SFT trên fixed evidence context.
10. **Demo API:** provider adapter có validation; checkpoint SFT không là dependency.
11. **Benchmark test-only:** khóa bằng hash và kiểm leakage.
12. **Kết quả âm hợp lệ:** không đổi benchmark/rubric để che kết quả.
13. **Thứ tự thực hiện:** T12 → T19 → T13–T14 → T20–T23 → T24–T30
    → T30A–T30N/F01–F05 → khóa và phê duyệt R2 hiện hành → T15–T18.
    Benchmark chưa được biên soạn; bổ sung T57–T59 theo review ở đầu tài liệu.
14. **LLM extraction graph:** toàn bộ candidate entity/relation ở T25–T26 do LLM
    sinh; deterministic validator và human-review gate vẫn bắt buộc theo ADR-0007.
15. **Graph review/publish:** LLM vòng hai chỉ đề xuất; final decision và override
    được reviewer proxy xác nhận, khóa bằng hash. Chỉ candidate `APPROVED` với
    evidence/endpoint hợp lệ được publish theo ADR-0011.
16. **Tổ chức source:** `rag_engine` là modular monolith theo capability; Graph v4.2
    là implementation canonical, còn phiên bản cũ chỉ được giữ ở artifact/config và
    Git history theo ADR-0018.

## Sơ đồ phụ thuộc nền (lịch sử; phần còn lại xem sơ đồ đầu tài liệu)

```text
T01–T04  Phạm vi, repo, baseline pipeline
    │
    ▼
T05–T12  Ba PDF → clean nodes → hierarchy tree → quality gate
    │
    ▼
T19       Retrieval contracts
    │
    ▼
T13–T14   Evaluation contract + development set 20–30 câu
    │
    ├──────────────────────────────► T39–T43 QLoRA/SFT branch
    ▼
T20–T23   Standard RAG + source resolver
    │
    ▼
T24–T30   Entity graph + mapping + Hierarchical RAG
    │
    ▼
T30A–T30N Graph-quality v4.1 + khóa kỹ thuật R2-v2 (xong, chờ phê duyệt)
    │
    ├──────────────► T15–T18 Benchmark khoảng 150 câu + lock B1
    ▼
T31–T38   Provider + Clarification + Routing + verifier
    │
    ▼
T45–T49   API + web + browser E2E
    │
    └──────────────┬──────────────────────────┐
                   ▼                          ▼
        Locked benchmark + runtime    Qwen Base/SFT artifacts
                   └──────────┬───────────────┘
                              ▼
                           T50–T55
                           Experiments + thesis + defense
```

## Lát cắt dọc

### A — Một văn bản từ PDF tới evidence

Canonical PDF đi qua extraction, normalization, segmentation và tree validation;
một clean node mở được đúng trang nguồn và có thể được index/retrieve.

### B — Một câu hỏi Standard RAG có citation

Dense/lexical candidate được fusion/rerank, trả `Evidence`, sinh answer và citation
có thể mở source detail mà chưa cần graph/workflow đầy đủ.

### C — Một câu hỏi Hierarchical Tree–Graph

Query entity → graph traversal → entity–tree mapping → tree expansion → hybrid
candidate → rerank. Mọi evidence cuối có trace giải thích được.

### D — Một workflow thích ứng hoàn chỉnh

Clarification/Router chọn Standard, Hierarchical hoặc General; grounded verifier
chỉ xử lý hai nhánh RAG và abstain khi evidence không đủ.

### E — Một so sánh model cố định evidence

Cùng một evidence context được đưa cho Qwen 2B/4B Base và SFT; kết quả ghi
manifest/hash/compute và không phụ thuộc retrieval khác nhau.

### F — Demo và báo cáo

API/web dùng chính workflow đã đánh giá; báo cáo tái lập ba thí nghiệm retrieval,
model và các component của adaptive workflow, chỉ metric Tầng 2/3.

## Giai đoạn và checkpoint

### Giai đoạn 0 — Phạm vi và nền tảng (`T01–T04`)

- Đồng bộ intent/spec/ADR/plan theo tên đề tài nhưng giữ phương pháp cũ.
- Dọn repo/README/AGENTS và ghi baseline pipeline hiện có.

**Checkpoint F0:** tài liệu thống nhất, code/test có checkpoint Git, pipeline hiện
tại có test/lint/typecheck xanh và không lộ secret.

### Giai đoạn 1 — Corpus sạch và hierarchy tree (`T05–T12`)

- Clean schema/golden fixture, inventory và extraction/VLM.
- Normalization, segmentation, stable ID và deterministic validation.
- Qwen text LLM phát hiện ca đáng ngờ sau candidate Tree; finding có bằng chứng được
  human review trước quality gate/publish.
- Sinh `review-suggestions.json` bằng một lượt adjudication độc lập để gom bằng
  chứng, gợi ý quyết định và hàng đợi rủi ro; artifact này không có quyền sửa
  `human-review.json` hoặc mở quality gate.
- Publish clean dataset và tree artifact có quality gate.

**Checkpoint F1:** đúng ba document, 3626 không duplicate, không pending/failed,
mọi node/tree path truy vết được tới canonical page.

### Giai đoạn 2A — Retrieval contract (`T19`)

- Khóa `RetrievalRequest`, `Evidence`, trace và `Retriever` protocol dùng chung
  cho Standard/Hierarchical mà chưa phụ thuộc backend.

**Checkpoint C1:** fake Standard/Hierarchical retriever cùng đạt contract tests và
public types qua mypy strict.

### Giai đoạn 2B — Evaluation contract và development set (`T13–T14`)

- Benchmark schema, sampling/rubric, leakage validator và development set nhỏ
  khoảng 20–30 câu.
- Chưa biên soạn hoặc chạy benchmark test khoảng 150 câu ở giai đoạn này.

**Checkpoint D1:** development set được review, đủ nhóm route/evidence cần cho
pilot và được tách khỏi benchmark/SFT.

### Giai đoạn 2C — Standard RAG (`T20–T23`)

- Retrieval contracts, pilot embedding/reranker, index idempotent.
- Dense+lexical/RRF baseline và source resolver.

**Checkpoint R1:** direct cases lấy đúng node top-k và citation/source detail phân
giải được; Standard config được khóa làm đối chứng.

### Giai đoạn 3 — Entity graph và Hierarchical RAG (`T24–T30`)

- T24–T30 đã hoàn tất và khóa theo ADR-0012: clean graph/mapping đi qua bounded
  traversal, Tree expansion, hybrid fusion và final rerank có trace.
- Paired pilot development đạt Hierarchical Recall@5 `1,0000` so với Standard
  `0,7708`; review mẫu đã chấp nhận, benchmark chưa được dùng để tune.

**Checkpoint R2 — đạt:** mọi hierarchical evidence có supporting tree node và trace;
hop/node limit được thực thi; lỗi pilot được phân tích và config/hash đã khóa.

### Giai đoạn 3A — Cải thiện chất lượng Tree–Graph v4.1 (`T30A–T30N`, hoàn tất kỹ thuật)

Audit read-only ngày 27/08/2026 xác nhận Clean Tree có 1.513 node thuộc đúng ba
component văn bản, không orphan, cycle, node cô lập hoặc mapping dangling. Vì vậy
không rebuild/sửa nội dung Tree nếu không xuất hiện lỗi evidence mới; Tree chỉ cần
quality gate tái lập và lớp provenance để trực quan hóa.

Điểm cần cải thiện nằm ở Entity Graph và entity resolution:

- 111/854 entity có degree 0, gồm 106 `LEGAL_CONCEPT` và 5 `PROVISION`;
- khi bỏ `MAPPED_TO`, 565 entity không có cạnh ngữ nghĩa; 454 `PROVISION` chỉ có
  kết nối cấu trúc tới `DOCUMENT`;
- 106/220 `LEGAL_CONCEPT` chưa có `DEFINED_IN`, trong khi nhiều điều khoản đang
  quy định quyền/nghĩa vụ/điều kiện về khái niệm chứ không định nghĩa khái niệm;
- có 248 phrase canonical/alias trỏ tới nhiều entity trong resolver hiện tại,
  gồm 40 phrase trỏ tới nhiều `LEGAL_CONCEPT`; tie hiện có thể phụ thuộc entity ID;
- sáu `PROVISION` không có `MAPPED_TO`: hai provision thật bị extraction bỏ sót,
  một provision có candidate evidence sai và ba entity là nhắc tới document cũ
  nhưng bị phân loại thành `PROVISION`.

Hướng v2 đề xuất:

1. Giữ `DEFINED_IN` nghiêm ngặt và bổ sung `REGULATES` theo hướng
   `PROVISION → LEGAL_CONCEPT` chỉ khi evidence trực tiếp đặt ra quyền, nghĩa vụ,
   điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả pháp lý.
2. Dùng LLM tạo toàn bộ candidate semantic relation v2; rule chỉ validate. Review
   LLM vòng hai và reviewer proxy vẫn là gate trước publish.
3. Hợp nhất `LEGAL_CONCEPT` đồng nghĩa bằng canonical existing ID, lưu redirect và
   gộp evidence; không dùng cạnh `SAME_AS` để che duplicate.
4. `SUPPORTED_BY` chỉ là cạnh provenance ảo suy từ `entity-tree-mapping.json`,
   không phải relation pháp lý và không được tính vào semantic connectivity.
5. Entity chưa có semantic relation vẫn được giữ làm `RETRIEVAL_ONLY` với lý do,
   không bị xóa khỏi catalog và không được dùng để mở rộng graph tùy ý.
6. Báo riêng full/semantic/grounding connectivity; không tối ưu giant component
   bằng `MAPPED_TO`, provenance hoặc co-occurrence edge.
7. Coverage repair dùng closed disposition, để LLM tạo candidate và review vòng
   hai; publisher chỉ cộng relation `APPROVED` vào Graph v2 và bắt buộc ownership
   `PROVISION → DOCUMENT` đúng một-một theo nguồn.

**Checkpoint GQ0 — đạt ngày 27/08/2026:** người thực hiện đã duyệt ontology/lớp
graph, task và quality gate. T30A đã khóa baseline hash-bound; ADR/spec được cập
nhật ở T30B trước khi gọi LLM từ T30C.

**Checkpoint GQ1 — đạt ngày 27/08/2026:** T30D đã review đủ 253 identity case,
reconcile hai nhóm redirect xung đột, không merge ba cụm khác phạm vi và reject ba
document mention bị gán nhầm `PROVISION`. Canonical set có 839 entity, 12 redirect
đã flatten và gộp evidence. Năm phrase còn mơ hồ đều được khai báo tường minh;
resolver chỉ nhận cả nhóm khi đủ ngân sách kết quả, không cắt lấy một entity theo
thứ tự ID.

**Checkpoint GQ2 — đạt:** Tree/mapping vẫn toàn vẹn; mọi isolate được phân loại;
relation mới đạt precision review; graph/resolver không có ambiguity âm thầm hoặc
regression top-5 trên development set.

**Graph v3 repair — hoàn tất ngày 27/08/2026:** 30/30 coverage context được xử lý,
8 relation mới qua review, quality audit `PASS`; full isolate giảm 22→17 nhưng 320
semantic isolate được giữ trung thực. Trực quan hóa Full/Semantic/Grounding không
dùng cạnh provenance để làm đẹp semantic metric. T30G và paired pilot T30I vẫn là
gate tiếp theo trước benchmark.

**Graph v4 closed coverage — đã duyệt ngày 28/08/2026:** thực hiện T30J–T30M trước
T30G/T30I. Entity extraction chạy hai pass, chia context theo nhóm target Tree node
nhỏ và bắt buộc đúng một disposition/target. Sau canonical review, sáu relation
được trích xuất/review lại và Graph/Mapping v4 được full rebuild; Graph v3 giữ làm
baseline. Isolate còn lại phải được phân loại có chọn lọc, với gate
`unclassifiedIsolateCount = 0`, không ép tổng isolate về 0.

**Graph v4 final — hoàn tất kỹ thuật ngày 30/08/2026:** Relation v4 đạt 405/405,
2.388/2.406 candidate được duyệt và precision sample đạt 100%. Selective isolate
audit phân loại đủ 399 case; 178 relation repair cùng 10 ownership edge đã qua
LLM/review được publish. Graph final có 1.667 entity/2.576 relation, mapping phủ
1.250/1.250 `PROVISION`, quality `PASS`; 7 full isolate còn lại đều có disposition
`JUSTIFIED_RETRIEVAL_ONLY` và giant component đạt 99,58%.

**Graph v4.1 selective cleanup — hoàn tất ngày 30/08/2026:** bảy full isolate được
tái phân xử theo ADR-0017. Hai relation được DeepSeek-V4-Flash đề xuất; review vòng hai
duyệt một `REGULATES` và bác một `DEFINED_IN`. Publisher giữ 3 retrieval-only, gộp 1,
retire 2 và thêm 1 relation, tạo Graph 1.664 entity/2.577 relation cùng mapping/redirect
đồng bộ. Quality `PASS`, còn 3 full isolate/209 semantic isolate và giant component
99,82%. Paired pilot hai lần giữ cùng signature, Recall@5 `1,0000`, không regression
so với v4.

**Checkpoint R2-v2 — sẵn sàng phê duyệt ngày 30/08/2026:** paired pilot Graph v4.1
final đạt Hierarchical Recall@5 `1,0000`, không regression top-5 và có cùng result
signature qua hai lần chạy. Artifact/config/hash đã được khóa kỹ thuật trong
`r2-lock-v2.json` ở trạng thái `READY_FOR_USER_APPROVAL`. Chưa bắt đầu T15–T18
cho tới khi người thực hiện phê duyệt checkpoint.

**Lưu ý 06/09:** R2-v2 ở trên là hồ sơ lịch sử v4.1. Sau F01–F05, phải khóa và
duyệt bộ v4.2; không chỉ duyệt lại hồ sơ cũ để mở benchmark. Quality `PASS`,
precision sample lịch sử hoặc review proxy không đồng nghĩa full human audit.

### Giai đoạn 3B — Biên soạn và khóa benchmark (`T15–T18`)

- Giữ nguyên sampling/rubric đã định ở T13, biên soạn/review khoảng 150 trường hợp.
- Không dùng benchmark để thay đổi content representation, retrieval, graph,
  traversal hoặc prompt/config đã khóa tại R2.

**Checkpoint B1:** manifest/hash benchmark khóa, route/evidence/citation rubric đủ,
không overlap development/SFT và chưa chạy final evaluation.

### Giai đoạn 4 — Adaptive workflow (`T31–T38`)

- Provider adapter/fake provider; query-time tạm dùng `DeepSeek-V4-Flash` qua FPT
  theo ADR-0024, không dùng Qwen 2B/4B ở runtime này.
- Clarification, Routing, General LLM, grounded generator/verifier.
- Bounded state graph và integration test các hành vi.

**Checkpoint A1:** Standard, Hierarchical, General, Clarification và Abstention đi
đúng edge; General không citation; repair không quá một lần.

### Giai đoạn 5 — QLoRA Qwen (`T39–T43`; T44 đã hủy)

- Chuẩn bị/validation SFT dataset có license và leakage check.
- Pilot 2B để chốt compute/config.
- Train 2B và 4B, lưu adapter checksum/run manifest ngoài Git.

**Checkpoint M1:** đủ hai adapter/run manifest, config so sánh được và fixed-context
generation sẵn sàng.

### Giai đoạn 6 — API và web (`T45–T49`)

- Health/answers/source/SSE API.
- Typed web client, chat/citation/source/trace/error states.
- Browser E2E và live-provider smoke opt-in.

**Checkpoint P1:** luồng bảo vệ chạy trên Chromium bằng fake provider, sau đó smoke
test live provider có kiểm soát.

### Giai đoạn 7 — Đánh giá và hoàn thiện (`T50–T55`)

- Scorer T50A–T50D, calibration T59A, verifier fixtures T60 và fixed contexts.
- Thí nghiệm A B1/B2/B3/Ours theo ADR-0025.
- Thí nghiệm B `(2B,4B)×(Base,SFT)`.
- Thí nghiệm C component Tầng 2/3 của Ours + verifier; không có E2E Success metric.
- Phân tích lỗi, tài liệu tái lập và diễn tập bảo vệ.

**Checkpoint E1:** mọi số liệu truy vết tới artifact hash; báo cáo kết quả âm trung
thực; demo có phương án provider/offline dự phòng.

## Lịch còn lại tới 20/11/2026 — đề xuất cần xác nhận nguồn lực

Giả định **14 giờ tập trung/tuần ngoài giờ làm**, chưa được người thực hiện xác
nhận: ví dụ ba tối × 2 giờ + cuối tuần 8 giờ. Tổng năng lực khoảng 150 giờ;
xếp 128 giờ việc chủ động, giữ khoảng 22 giờ dự phòng. Bảng là ngân sách mục tiêu,
không phải ước lượng đã đo. Review 150 câu có thể cần riêng 20–30 giờ; nếu phải
soạn tay từ đầu hoặc thiếu reviewer/compute thì ngân sách này có thể không đủ.

| Tuần | Triển khai/kiểm chứng (giờ) | Viết báo cáo (giờ) | Đầu ra dự kiến |
|---|---|---|---|
| 07–13/09 | Gate/lock mới, gold QA + semantic schema/protocol, provider/state (10) | Đề cương, mục tiêu, giới hạn hai tầng (2) | T57–T59/T58A có quyết định/gate; không tự coi đã duyệt |
| 14–20/09 | Scorer retrieval/semantic trên dev, direct batch, SFT data, generator (10) | Dữ liệu và phương pháp (2) | T50A/T50B có fixture; SFT pilot sẵn sàng |
| 21–27/09 | Review batch tiếp, Standard QA/verifier smoke, pilot 2B + 4B feasibility (10) | Pipeline và sơ đồ hệ thống (2) | Vertical slice QA; biết rủi ro compute trước tháng 10 |
| 28/09–04/10 | Hoàn tất/review 150 câu, B1; clarification/router (10) | Thiết kế benchmark và rubric (2) | B1 nếu đủ human review, không nâng silver thành gold |
| 05–11/10 | Workflow/API, scorer answer/verifier, challenge T60, train xen kẽ (9) | Chương thiết kế/phương pháp (3) | A1; T50C/T50D và nhãn verifier sẵn sàng |
| 12–18/10 | Web/E2E, hai adapter, calibration T59A, harness/fixed context (9) | Thiết lập thí nghiệm (3) | P1/M1; judge đủ điều kiện khóa, bốn condition |
| 19–25/10 | Dry run trên dev, sửa lỗi, đóng băng code/config (8) | Hoàn thiện chương 1–3 và bảng trống (4) | Code freeze 25/10; không tune bằng test |
| 26/10–01/11 | Chạy A/B/C, kiểm completeness, audit kết quả (8) | Ghi kết quả và phân tích lỗi (4) | Result freeze 01/11, lưu manifest/hash |
| 02–08/11 | Tái lập mẫu, kiểm bảng/số liệu (3) | Ghép và hoàn thiện bản đầy đủ (9) | Gửi bản đầy đủ cho giảng viên trước/hết 08/11 |
| 09–15/11 | Demo fallback và diễn tập (2) | Nhận phản hồi 09–13/11, sửa báo cáo (10) | Bản gần cuối; không thêm feature |
| 16–20/11 | Kiểm gói bàn giao/demo (2) | Rà citation/format, bản cuối và nộp (6) | Chốt 19/11; nộp 20/11 |
| **Tổng** | **81 giờ** | **47 giờ** | **128 giờ chủ động + khoảng 22 giờ dự phòng** |

Các task scorer mới là phân rã công việc T50, không phải sáu thí nghiệm mới. Tuy
nhiên semantic annotation/verifier challenge/calibration cần đo thời gian thực ở
T59; tổng 128 giờ là ngân sách mục tiêu chưa tái ước lượng, không cam kết đã đủ.

Nếu chỉ có 8–10 giờ/tuần, không nên cam
kết toàn bộ phạm vi này đúng hạn; cần thương lượng nguồn lực/cắt phần tùy chọn.

Training có thể chạy ngoài giờ, nhưng setup, theo dõi, lỗi và đánh giá vẫn tính
vào ngân sách. Không tự bỏ 2B/4B, provenance, benchmark, verifier hoặc A/B/C để
giữ ngày. Nếu trượt milestone một tuần, báo lại ngay, giảm UI polish/streaming,
trial và thí nghiệm phụ trước; chưa đủ thì xin quyết định phạm vi.

## Công việc tuần tự và xen kẽ

### Bắt buộc tuần tự

- Clean schema → clean dataset → tree/index.
- Tree/graph contracts → mapping → traversal/expansion.
- Retriever contracts → workflow → API → frontend.
- Evaluation schema → development set nhỏ → Standard/Hierarchical pilot.
- Khóa retrieval/graph config tại R2 → biên soạn/review → khóa benchmark → final evaluation.
- SFT data → 2B pilot + kiểm khả thi 4B → final 2B/4B runs.

### Có thể xen kẽ

- Chuẩn bị sampling/rubric ở T13–T14; biên soạn benchmark đầy đủ sau R2.
- SFT preparation/training sau leakage contract, song song runtime development.
- Frontend static states sau khi public response union được khóa.
- Viết đề cương/cơ sở lý thuyết ngay; thêm methods/figures khi contract ổn định.

## Verification strategy

- Unit/golden tests cho data, tree, graph, routing, citation và metrics.
- Contract tests cho hai retriever và mọi provider adapter.
- Fake LLM cho workflow/API/browser test xác định.
- Qdrant collection tạm và graph JSON fixture cho integration tests.
- Live provider là opt-in, không thay unit/integration tests.
- Mọi run lưu dataset/index/benchmark/prompt/model/config hash và seed.

## Definition of Done

- Acceptance criteria và verification của task đạt.
- Focused tests, lint/type/build liên quan đều xanh.
- Không sửa nguồn, mất provenance, lộ secret hoặc commit checkpoint/cache.
- Không thêm refactor/tính năng ngoài task.
- Contract/tài liệu công khai được cập nhật cùng thay đổi.
- Checkpoint lớn được người thực hiện duyệt trước giai đoạn phụ thuộc.

## Cut line quản lý rủi ro

### Bắt buộc

- Ba-document clean corpus/tree/provenance.
- Standard RAG và Hierarchical Tree–Graph RAG.
- Clarification/Router/General/Grounded verifier có giới hạn.
- Benchmark và ba thí nghiệm A/B/C.
- QLoRA final 2B/4B với run manifest.
- API/web tối thiểu hoặc giao diện demo tương đương.

### Có thể đơn giản hóa

- Toàn bộ candidate entity/relation ở T25–T26 do LLM sinh từ clean Tree có giới
  hạn; alias normalization/deduplication chỉ xử lý candidate, không tự tạo graph.
- LLM không tự sửa Tree hoặc phê duyệt graph; schema, evidence và human review
  quyết định candidate nào được dùng cho retrieval.
- Graph một hop mặc định; không Neo4j.
- Rule-based router fallback nếu LLM router không ổn định.
- Dataset SFT nhỏ hơn và ít hyperparameter trial hơn sau pilot.
- Bỏ UI polish, streaming nâng cao hoặc PDF preview đẹp.

### Sau MVP

- Corpus thứ tư, ontology rộng, Neo4j, authentication, persistence và deployment
  production.

## Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| OCR/page map hoặc phân đoạn Tree sai | Golden fixture, deterministic validator, Qwen audit có evidence, human review và chặn publish khi failed/unresolved. |
| Graph relation sai | Allowlist, supporting node, confidence/review, hop limit. |
| Hierarchical không hơn Standard | Pilot fail-fast, phân tích theo nhóm, báo âm trung thực. |
| Router/agent không ổn định | Typed schema, fake provider, fallback, bounded graph. |
| General gây hiểu nhầm | Notice bắt buộc, citations rỗng, benchmark riêng. |
| QLoRA vượt compute | Pilot 2B, cap dataset, ít trial, log compute. |
| SFT/benchmark leakage | Tách manifest/hash và validator overlap. |
| Benchmark biên soạn sau implementation gây confirmation bias | Định trước sampling/rubric, khóa config tại R2, review nguồn 100% và cấm tune bằng test. |
| Provider lỗi lúc bảo vệ | Timeout, fake/offline scenario và kịch bản dự phòng. |
| Scope phình | ADR-0001/0002/0003, allowlist và cut line. |

## Quy tắc thay đổi phạm vi

Mọi đề xuất mới phải nêu requirement/RQ phục vụ, task bị thay thế, ảnh hưởng tới
biến thí nghiệm và checkpoint. Nếu chưa rõ, đưa vào “Sau MVP”, không triển khai.

## Migration embedding 25/09/2026

ADR-0038 thay cấu hình embedding cho các lần chạy mới bằng
`bqbbao6/vietnamese-legal-embedding` revision
`8c751e8ca9395c98ad06d5afaed6281b73e29f9f`. Runtime dùng index
`standard-v1-2`; Standard/Hybrid baseline dùng cùng model và preprocessing.
KG-RAG baseline vẫn thuần graph. Mọi bảng retrieval sau migration phải được chạy lại
với manifest v1.2, không ghép số liệu cũ và mới trong cùng một cấu hình thí nghiệm.

## T73 — Sửa retrieval Tree–Graph v4.2 sau đối chiếu BookRAG (27/09/2026)

Người thực hiện đã yêu cầu lập kế hoạch rồi triển khai các lỗi trong
`tmp/bookrag-v4-2-review/review.md`. Giữ nguyên corpus, Tree v1.1, Graph/mapping
v4.2, redirect, ontology, embedding, config ngân sách và artifact lịch sử.

1. T73A: test RED rồi sửa phrase boundary, ngữ cảnh alias ký hiệu và location
   alias chưa đủ cụ thể; scope entity trước khi chọn seed, giữ ambiguity trong scope.
2. T73B: giữ relevance order của source khi map Tree → entity, không lấy ancestor
   DOCUMENT làm seed; scope seed/edge/graph mapping trước budget; neighbor dùng
   relevance câu hỏi trước tie-break ID. Không tăng hop/node limit.
3. T73C: expansion dành quota cho Article mới thực sự dùng làm evidence;
   projection/dedup/filter trước quota; ưu tiên approved reference và sibling gần
   nguồn. Raw Tree expansion vẫn giữ contract cho caller cũ.
4. T73D: focused/full offline tests, Ruff/mypy; paired development pilot trên
   index cache hiện có, report mới trong tmp, so sánh cùng artifact trước/sau;
   audit hash, README/spec/status và ghi đúng giới hạn của phép đo.

Mỗi lát chạy test trước khi qua lát tiếp. Không tune theo gold/test QA, không dùng
case ID/Điều/câu hỏi benchmark trong production. Synthetic fixtures kiểm quota,
scope, ambiguity, trace và deterministic order; probe 40 câu chỉ là diagnostic.
Không gọi LLM/VLM/judge live. Cải thiện score không là điều kiện để sửa lại nhãn hoặc
hạ verification: nếu pilot regression thì phân tích nguyên nhân và báo trung thực.

## T74 — Tạo BookRAG Legal Index mới từ Markdown (DRAFT, 27/09/2026)

Tiếp nối review và T73 theo yêu cầu người thực hiện: dùng repo gốc `D:/BookRAG`
để tạo Tree/Graph/mapping phù hợp quy chế, rồi khảo sát retrieval cho bundle mới.
**Luồng: phân tích → kế hoạch → người thực hiện xem xét → thực hiện.**
Chưa có ủy quyền triển khai từ bản kế hoạch chưa được xem xét; không chạy API
hoặc đổi artifact/runtime trong giai đoạn này.

Kế hoạch chi tiết, phân tích nguồn code/paper, contract, 14 task có acceptance,
dependency và verification nằm tại
[bookrag-legal-index-plan.md](bookrag-legal-index-plan.md).

Hướng đề xuất: worktree BookRAG riêng; input MD có provenance → legal Tree và
BookRAG tree/crosswalk → LLM extraction theo ontology hiện hành → advanced ER
có guards và test upstream → directed relation store + GT-Link → review/export.
Primary dự kiến DeepSeek FPT; GLM chỉ cân nhắc sau pilot. Giữ v4.2 làm baseline;
so sánh matched-condition BFS/RRF, vector entity lookup, scoped PageRank và
Skyline trước khi chọn default. Không ép graph liên thông, không tự mở ontology.

Checkpoint: duyệt kế hoạch/pilot cap; Tree/provider offline; pilot và dự toán
full-run; full review/ablation; chấp thuận publication/default. Full live cost
và model backend sẽ được chốt theo dữ liệu pilot, không mặc định unlimited.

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
