# Modal Qwen host

## Tạm dừng — 08/10/2026

Modal đã stopped để ngừng compute. Các lệnh deploy/run/serve và launcher bên
dưới bị khóa mặc định trước credentials/network. Giữ code và cache, chưa xóa key.
Chỉ khi người dùng yêu cầu dùng lại: đặt EDU_LAW_MODAL_ENABLED=1 trong process
chạy lệnh và deploy lại; thao tác này có thể phát sinh phí. Không đưa opt-in này
vào cấu hình tự động. [Receipt](../../docs/operations/modal-pause-20261008.md).


T103 coverage feasibility: `evaluate-coverage.ps1 -OutputDir tmp/t103/calibration-v1`.
One requirement/request, Qwen existing support profile4096, labels ở eval;
source refs/schema/EOS strict, default runtime không đổi. Wrapper finally
stop/verify Qwen và reranker kể cả gateFAIL. [Plan](../../tasks/verified-coverage-plan.md).

T103 COMPLETE/GateFAIL:48calls/40.674tokens/no provider-schema errors;
GPU inventories0 lúc13:08VN08/10. Không nối selector/gap retrieval vào runtime.
[Results](../../docs/operations/verified-coverage-20261008.md).

ADR-0061: structured JSON dùng xgrammar disable_any_whitespace=true, ngăn
whitespace loop ngoài strings. Giữ strict JSON/EOS/budgets; test command profile
và exact live regression trước T102 v3. Host đã deploy profile này và live
regression PASS; hai GPU apps đã stop/verify0 lúc01:53VN08/10.
[Decision](../../docs/decisions/0061-compact-structured-decoding.md).

T98 development: `rerank-evidence.ps1 -OutputDir tmp/t98/saved-rerank-v3` chạy
saved-context ablation; tự stop/verify GPU trong finally. `-MaxNewInputs 1` tạo
checkpoint IN_PROGRESS cho diagnostic, chưa phải report đầy đủ. Runtime mặc định
rerank DISABLED. Đo mới qua router bằng `evaluate-retrieval.ps1 -RerankMode
FACET_COVERAGE -IncludeHybrid -IncludeNonGrounded`; phải stop-containers sau run.
Không cần deploy lại host. [Contract](../../docs/decisions/0056-question-grounded-evidence-reranking.md),
[plan](../../tasks/evidence-reranking-plan.md).

T98 COMPLETE: A tăng nhẹ nhưng B chạy mới giảm @5, nên giữ DISABLED. GPU đã
dừng và inventory=0 sau run. [Report](../../docs/operations/evidence-reranking-20261006.md)
phân biệt saved ablation, fresh router, counterfactual audit và chi phí; không
coi gain trên saved context là bằng chứng để bật mặc định.

T84 hiện hành: giữ Adaptive router Hybrid/BookRAG, sửa evidence packing và
generation coverage. Retrieval đủ 181 mỗi variant: Adaptive 97,91%, Book-only
98,73%, Hybrid-only 94,77% final recall; 4/4 answer smoke PASS, 884 tests PASS.
B+ ở smoke cuối 30.879 total tokens/max prompt 17.041; các số T82 bên dưới là
lịch sử. GPU đã dừng sau kiểm chứng. [Kết quả/giới hạn T84](../../docs/operations/evidence-first-adaptive-improvement-20261004.md).
Khởi động lại API local bằng `client.ps1 -Mode Api` để nạp code workflow mới;
không cần deploy lại host Modal cho thay đổi local workflow này.

Thin deployment entrypoint: `main.py`. Business logic/tests ở
`packages/rag_engine/{src/edu_law_rag/serving,tests/serving}`. Không cần local GPU.

Profile: Qwen3.5-4B pinned, L4, FP8 W8A8, BF16 KV, total context 262144.
Đã deploy, READY/provider smoke và synthetic native-capacity PASS:
prompt 262016 + reserve 128, JSON hợp lệ; 381,437s gồm cold start (POST→GET 303).
T82 đã sửa schema/citation và kiểm live hai câu không chọn quy chế cùng C+.
B+ 30.585 total tokens, max prompt 16.865, 6 selected/4 calls; giảm tổng 43,97%
trong phép đo cùng câu. Generator/verifier giữ nguyên excerpt sau khi rút thử
nghiệm span vì dẫn sai nguồn. [Báo cáo/cách chạy T82](../../docs/operations/query-evidence-efficiency-20261004.md).
Quality rộng/full benchmark/cancellation/deadline vẫn chưa chốt chỉ bằng smoke.
Capacity/latency/workflow lịch sử và các gate
còn mở xem [báo cáo live](../../docs/operations/modal-qwen-verification.md).

Endpoint: `https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1`.
Token host lưu mã hóa Windows current-user DPAPI trong `.credentials/` (ignored),
khác credential đăng nhập Modal; không cần sửa `.env` hoặc đưa token vào frontend.

Từ repo root, launcher tự warm, giải mã token chỉ vào process environment và gọi
API package. Cold start có thể vài phút; timeout client launcher 600s, host 300s.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Warm
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Smoke
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Api
```

API local nghe `127.0.0.1:8000`; Ctrl+C dừng launcher/API. GPU scale-to-zero sau
idle 60s, tối đa một container. Client chỉ theo 303 Modal cùng origin/path để
GET kết quả; không gửi lại prompt hoặc forward bearer ra ngoài.
Local health là `http://127.0.0.1:8000/api/v1/health`; READY/provider CONFIGURED
không thay cho inference/quality acceptance. Launcher Smoke/API đã kiểm thực tế.

Đăng nhập/tạo Secret/deploy/smoke/cost/stop: [runbook](../../docs/operations/modal-qwen.md).
Verification: [T81 plan](../../tasks/modal-qwen-plan.md).

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/serving -q --basetemp=tmp/t81/host -p no:cacheprovider
uv run --locked --offline pytest packages/rag_engine/tests/providers/test_remote_isolation.py packages/rag_engine/tests/workflow/test_context_isolation.py packages/rag_engine/tests/serving/test_modal_host.py -q --basetemp=tmp/t81/isolation -p no:cacheprovider
uv run --locked --offline pytest packages/rag_engine/tests/providers/test_modal_continuation.py -q --basetemp=tmp/t81/continuation -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine apps/modal_qwen
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src
```

SDK Modal isolated, requirements ở `configs/llm/modal-requirements.txt`; không thêm
vLLM/CUDA vào local retrieval environment. Chỉ upload host source, không `.env`.

Folder `apps/modal_qwen/` là app deploy riêng ổn định. SDK 1.6.0 đã cài trong
virtualenv ignored tại `apps/modal_qwen/.venv/` và đã kiểm import deployment.
`tmp/t81/modal-cli/` chỉ là SDK kiểm thử cũ; runbook dùng môi trường ổn định mới.
Logic/test ở rag_engine theo AGENTS.md, không copy sang folder app thứ hai.

Mỗi role gọi request riêng với context riêng; cùng model/endpoint không nối
history. Backend giữ selected evidence trong RAM rồi đưa text vào generation/
verification. T81A đã kiểm payload HTTP, hai workflow tuần tự/đồng thời và repair
offline. ACD/QLoRA DEFERRED_BY_USER. Login/Secret/Billing/image/deploy đã đạt;
không tạo lại Secret. Lệnh dưới chỉ dùng để đăng nhập lại khi cần:

```powershell
apps/modal_qwen/.venv/Scripts/python.exe -m modal setup
```
# Paired retrieval evaluation

T84 đo đủ ba variant với scorer 2.2. Dùng output mới cho code hiện tại:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1 -OutputDir tmp/t84/retrieval-current -IncludeHybrid
```

Run đã kiểm 04/10 ở `tmp/t84/retrieval-improved-v2-20261004/`, đủ 543 records,
Adaptive qua router 97,91%, Book-only 98,73%, Hybrid-only 94,77% final recall.
Không resume artifact cũ sau đổi code: hash guard sẽ từ chối. Tham số OutputDir
mặc định vẫn là folder T83 lịch sử, nên luôn truyền folder mới khi chạy hiện tại.
Lệnh live khởi GPU và có chi phí; dừng container sau khi kiểm xong theo runbook.

Adaptive nhận câu hỏi qua router thật. Hybrid-only là baseline bỏ router và
planner; BookRAG-only gọi planner thật. Các roles vẫn là request riêng. Xem
[T84](../../tasks/evidence-first-adaptive-improvement-plan.md).

Chạy `powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1`
từ repo để đo BookRAG-only và Adaptive trên 181 grounded cases. Đây là live,
có sử dụng GPU Modal. Launcher dùng token DPAPI như `client.ps1`, chỉ gọi API công
khai `edu-law-eval retrieval-comparison`. Thêm `-RetryErrors` để retry lỗi dịch vụ.
Chi tiết protocol/verification: [T83](../../tasks/router-aware-retrieval-evaluation-plan.md).

# T86 evaluation và cleanup

`evaluate-retrieval.ps1` hỗ trợ `-Candidates`, `-IncludeHybrid`,
`-IncludeRouterOnly`; `evaluate-answer.ps1` gọi full-answer comparison với ba
nhánh/guard chung và independent judge. Credentials được nạp nội bộ, không in.
Chạy `stop-containers.ps1 -ReportPath tmp/t86/gpu-cleanup.json` sau evaluation;
script graceful-stop đúng app và xác nhận inventory rỗng. CLI/schema/pytest/lint/
types ở [plan T86](../../tasks/evidence-grounded-clarification-evaluation-plan.md).

Lượt `edu-law-eval answer-judge-consistent` dùng saved answers và independent
judge API, không gọi endpoint Qwen/Modal. Có thể giữ GPU dừng trong toàn lượt này;
source v2 và output v3 phải riêng, không sửa source/ranking giữa lượt đo. Lệnh và
checkpoint contract ở [eval_harness README](../../packages/eval_harness/README.md).

## T101 requirements/support experiment

T102 đã hoàn tất `evaluate-support.ps1 -SpanReferences -OutputDir tmp/t102/saved-v3`,
sau đó `-SpanReferences -Fresh -OutputDir tmp/t102/fresh-v3`. Source refs thay
chép text; cùng model, ADR-0061 cập nhật serving decoder. Default support vẫn
DISABLED do gain chưa chắc chắn/support thiếu căn cứ. Cleanup cả hai apps
trong finally. [Plan](../../tasks/span-support-plan.md),
[report](../../docs/operations/span-support-20261007.md).
Run mới cần output directory mới, không ghi đè artifacts đã hoàn tất.

`evaluate-support.ps1 -OutputDir tmp/t101/saved-v2` calls the saved-context
requirements/support evaluation through public package APIs. It sets separate
PLANNER2048/SUPPORT4096 token budgets, loads the existing DPAPI token internally,
and keeps retrieval/rerank runtime flags at baseline for this saved ablation.
It does not deploy another model. Both Qwen and classifier containers are
stopped/verified in `finally`; receipt paths are in the output folder.
See [T101](../../tasks/requirement-support-plan.md) for gates and limitations.

Use `-Fresh -OutputDir tmp/t101/fresh-v1` for the gated confirmation: actual
router/new-planner retrieval, all100 inputs and a same-trace FUSED comparison.
It keeps errors, never retries for a better result, and uses the same cleanup.

