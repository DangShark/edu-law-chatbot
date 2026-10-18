# T81 — Modal Qwen3.5-4B L4 FP8 (03/10/2026)

## Xác nhận phạm vi 03/10/2026

- ACD/QLoRA: **DEFERRED_BY_USER**, chưa cần động đến. Giữ nguyên T39–43 và
  nhánh 2B/4B; không triển khai decoder, dataset, training hay mở task thí nghiệm
  trong công việc hosting này. Ghi chú nghiên cứu có sẵn phía dưới chỉ để tham khảo.
- Mỗi lượt gọi LLM là request độc lập với messages/budget riêng; không gộp các
  bước thành một cuộc hội thoại tích lũy. Có thể dùng cùng một model/endpoint.
- Folder Modal ổn định là `apps/modal_qwen/`; `tmp/` chỉ dùng kiểm thử/checkpoint
  tạm. SDK lâu dài 1.6.0 đã cài tại `apps/modal_qwen/.venv/` (ignored).

## Phân tích và quyết định

Local backend/retrieval/citation giữ nguyên. Modal chỉ nhận messages đã chọn cho
clarification/router/planner/generator/verifier/repair. GENERAL_LLM tiếp tục từ chối
ngoài corpus theo ADR-0034, không mở chatbot kiến thức tổng quát.

Yêu cầu mới chọn FP8 thay mục tiêu BF16 serving trong ADR-0050. Giữ checkpoint
`Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`; online FP8 W8A8
per-tensor, BF16 cho phần không quantize và KV cache. Không đổi sang Qwen3-4B-FP8.
Model/tokenizer/max-model-len 262144; một generation/GPU, chunked prefill 4096,
eager, text-only, không tự giảm context hoặc fallback model/precision.

Config nguồn có 8 full-attention layer, 4 KV heads, head_dim=256. Cache lý thuyết
`8 * 2 * 4 * 256 * 262144 * 2 / 2**30 = 8 GiB`/sequence (BF16).
Trọng số 4B FP8 danh nghĩa khoảng 3,73 GiB, nhưng embeddings/norm/state/scales/
workspace và loading peak làm tổng cao hơn. Đây là ước lượng, không là phép đo fit.
262144 gồm prompt sau chat template **và** output reserve; transport 2 MB cũng
có thể hạn chế prompt thực tế. Context RAG hiện chọn 36000 byte, không cần nhồi 262K.

Modal ASGI Web Functions trả 303 result-continuation sau 150s; client chỉ cho phép
GET lấy kết quả cùng HTTPS Modal origin/path có query, tối đa bốn lookup và không
reset budget/gửi lại prompt. Deadline host cuối **300s** sau khi 120s/140s đều
timeout ở endpoint full-native: engine-only 127,008s chưa bao gồm preflight đầy đủ.
Phép từ chối vượt một token mất 16,437s; không suy tổng latency từ riêng engine.
Launcher dùng timeout 600s cho cold start, provider mặc định 240s.
Readiness probe 5s không warm dài; launcher Warm/Smoke/Api warm trước. Đo lại qua
endpoint công khai; không đổi precision/context/reserve để làm gate xanh. Request
dài hơn deadline vẫn 504; đã dùng result-continuation chuẩn của Modal để vượt
mốc HTTP 150s có giới hạn. Không cam kết latency vô hạn hay chất lượng
pháp lý từ fixture tổng hợp.

## Context độc lập cho mỗi bước

### Hành vi đã kiểm qua source

`providers/query_factory.py` tạo profile decision/planner/fast/deep; provider là
transport/settings, không giữ lịch sử chat. `RemoteChatClient.complete_json()`
serialize chính messages được truyền vào mỗi lần gọi và cấp `X-Request-ID` mới.
Router, planner, generator và verifier tự dựng messages theo nhiệm vụ của mình.
`workflow/engine.py` giữ `selection.evidence` trong biến local, truyền cùng evidence
cho generator/verifier và giữ provenance trong `VerificationAudit`. Host chuyển
từng request sang vLLM, không tự nối request trước. Profile prefix cache off,
max-num-seqs=1; dedup completed-response cache không phải conversation memory.

Planner có thể gọi request sửa JSON riêng, gồm output sai của chính lần planner
vừa chạy. Generator repair có thể nhận draft/lỗi của lần gần nhất. Đây là dữ liệu
đầu vào có chủ đích của bước sửa, không là history của tất cả role hoặc lượt chat.

### Contract đã chốt cho việc tiếp tục triển khai

| Bước | Đầu vào LLM của request đó | Output giữ tại backend local |
| --- | --- | --- |
| Clarification khi cần | Prompt riêng + câu hỏi + structured user facts | Các slot/facts đã chuẩn hóa |
| Router | Prompt riêng + câu hỏi + facts/scope cần thiết; không toàn bộ evidence | RouteDecision đã validate |
| BookRAG planner khi cần | Prompt riêng + câu hỏi; không history router hoặc toàn corpus | RetrievalPlan đã validate |
| Retrieval local | Dense/BM25/RRF hoặc graph/tree thực hiện local; không mặc định có một LLM call nữa | Candidate IDs/scores và selected Evidence |
| Grounded generation | Prompt riêng + câu hỏi/facts + selected evidence/citation metadata | GroundedDraft |
| Verifier (có thể nhiều call) | Prompt riêng + câu hỏi/facts + selected evidence + draft/claims cần kiểm | Verification result/issues |
| Repair khi cần | Prompt riêng + evidence + draft liên quan gần nhất + feedback có giới hạn | Draft mới để verifier kiểm lại |
| GENERAL_LLM ngoài scope | Hiện không gọi LLM theo ADR-0034 | Refusal xác định, không retrieval/citation |

Không truyền prompt/output nguyên văn của router hoặc planner vào generator nếu
không phải dữ liệu cần cho nhiệm vụ. Chỉ chuyển kết quả typed đã validate. Không
gửi full candidate pool khi generator chỉ cần selected evidence. Không append
toàn bộ message history của các role vào request sau. Việc chọn evidence tiếp tục
tuân thủ coverage/phạm vi/citation; không cắt ngoại lệ hoặc đổi selected evidence
âm thầm chỉ để fit context. Nếu sau này được phép gọi LLM ở General, cũng dùng
messages/request riêng; kế hoạch này không đổi policy refusal hiện hành.

Trần 262144 áp dụng **riêng từng request**, không cộng token router + planner +
generator + verifier để so với một window chung. Với mỗi call:
`tokens(chat_template(messages_for_this_call)) + max_tokens_for_this_call <= 262144`.
Output reserve hiện có: decision/planner 1024, fast 8192, deep 16384; đây không là
quota input. Verifier có thêm draft nên có thể dài hơn generator và vẫn cần guard
riêng. Một request riêng vẫn có thể vượt trần; chia role không tự bảo đảm mọi prompt
fit. Vượt trần báo CONTEXT_LIMIT, không silently truncate/reduce output reserve.

Model weights có thể ở lại GPU để tránh reload. Sequence/KV phục vụ từng call do
engine quản lý; không cần load nhiều bản model hoặc deploy nhiều endpoint chỉ để
tách context. Một generation tại một thời điểm tiếp tục giữ VRAM có giới hạn;
peak VRAM/recovery sau nhiều call vẫn thuộc live verification.

### Evidence tạm: RAM trước, checkpoint tùy chọn

Baseline dùng state **riêng một lượt workflow trong RAM backend local**, đã có
`selection.evidence` và audit. Selected evidence/provenance được giữ ổn định đến
khi verifier/repair kết thúc; `E1..En`, node/document ID và source hashes nhất quán.
Không cần thêm Redis/database hay lưu file cho mỗi câu hỏi để tách context.
State RAM kết thúc theo lifetime của run; không thêm global mutable evidence dùng
chung giữa user/turn. Conversation facts được validate có thể chuyển có chủ đích,
nhưng khác với raw chat log hoặc history của các role.

Nếu sau này cần debug/resume: checkpoint **opt-in**, dự kiến
`tmp/workflow_context/<server_generated_workflow_id>/evidence.json`, tách file
candidate metadata khỏi selected evidence. Ghi schema version, question hash,
index/model revisions, selected text hash, canonical provenance và phase. Chỉ ID
do backend tạo/validate được tham gia path; atomic write, directory allowlist,
TTL/byte cap/cleanup và restore hash validation phải có task/test trước implementation.
Không ghi credential, không sửa corpus, không coi checkpoint là legal gold.
Chưa tạo checkpoint folder/capability trong lượt update plan này.

Lưu RAM/file không làm LLM tự thấy dữ liệu. Generator/verifier phải nhận **text
evidence thực sự** trong request mới; không gửi chỉ path/ID và giả định Modal đọc
được ổ đĩa Windows. Giữ bản evidence ở local để tái dùng, không nạp hai bản model
và không để LLM quyết định nơi lưu/truy cập file.

### T81A — Chứng minh context không tích lũy giữa các call (offline complete)

- **Depends:** offline host hiện có; không phụ thuộc ACD/QLoRA hoặc live Modal.
- **Scope:** thêm test cho provider/workflow boundaries, không đổi kiến trúc RAG.
- **Acceptance:** capture hai request khác nhau trên cùng client/endpoint, chứng
  minh request sau chỉ chứa messages được cấp riêng; mock workflow kiểm prompt
  từng role, selected-evidence handoff và một repair có giới hạn. Kiểm hai workflow
  cùng process không lẫn câu hỏi/evidence. Không dùng workflow_id làm chung
  X-Request-ID cho tất cả role: mỗi call có ID riêng để tránh dedup conflict.
- **Budget acceptance:** test biên riêng cho generator và verifier (có draft),
  call IDs riêng, không cộng tokens giữa role và không giảm reserve khi vượt trần.
- **Verify:** focused provider/workflow/serving tests + Ruff/strict mypy theo lệnh
  T81; live tuần tự nhiều role kiểm sequence memory/recovery sau khi setup Modal.
- **Likely files:** các test dưới `packages/rag_engine/tests/{providers,workflow,serving}/`.
- **Status:** OFFLINE_COMPLETE (03/10/2026). Thêm 7 test cases: cùng client không
  giữ history; Hybrid/Hierarchy × tuần tự/đồng thời trên cùng workflow, actual HTTP
  payload/request IDs/output reserves, selected evidence và một repair; fast/deep
  generator/verifier budget độc lập và recovery. Focused 308 PASS, Ruff và strict
  mypy 157 files PASS. Negative control mô phỏng client nối history bị test phát
  hiện bằng monkeypatch chỉ trong process kiểm thử; không đổi production source.
  Runtime hiện có đã đáp ứng isolation, không thêm global state/checkpoint.
  Sequence memory/recovery trên GPU vẫn chờ live gate.

## Folder Modal và môi trường CLI

| Thành phần | Vị trí | Trạng thái |
| --- | --- | --- |
| Entrypoint deploy và README | `apps/modal_qwen/` | Đã có, là folder riêng ổn định |
| Logic host | `packages/rag_engine/src/edu_law_rag/serving/` | Đã có, theo AGENTS.md |
| Host tests | `packages/rag_engine/tests/serving/` | Đã có |
| SDK pin | `configs/llm/modal-requirements.txt` | Đã có |
| SDK virtualenv lâu dài | `apps/modal_qwen/.venv/` | Đã tạo/cài 1.6.0, import deployment PASS; ignored |
| SDK dùng để kiểm ở lượt trước | `tmp/t81/modal-cli/` | Có sẵn, tạm; không phải code host |
| Test artifacts | `tmp/t81/` | Tạm, không commit |
| Weight cache khi chạy cloud | Modal Volume `edu-law-qwen35-hf-cache` | Đã tạo/cache checkpoint pinned, không nằm trong tmp Windows |

Không gom/copy business logic vào một folder Modal thứ hai: deployment wiring
thuộc app riêng, logic và test thuộc package theo quy tắc repo. SDK virtualenv có
thể tái tạo từ requirements; việc chuyển nơi quản lý CLI không đổi model/context
hoặc nơi GPU thực sự chạy. [Runbook](../docs/operations/modal-qwen.md) dùng đường
dẫn virtualenv ổn định mới; không xóa/move SDK tạm đã có.

## Các lát cắt và acceptance

1. **Plan/spec:** ADR-0051, contract host, runbook và cập nhật T81/Intent/Spec.
2. **Offline host:** typed input; auth trước đọc body; 2 MB input/output; revision/
   model lock; full-template token count + reserve; strict final JSON/stop; bounded
   concurrency; request deadline/disconnect cancellation; dedup hash/TTL trong một
   container (không tuyên bố exactly-once qua restart/replica).
3. **Modal entrypoint:** image vLLM 0.30.0, SDK 1.6.0; L4, tối đa một container,
   scale-to-zero, cache Volume, Secret riêng. Không upload `.env`, corpus hoặc repo
   cả cây; chỉ host module và constants độc lập.
4. **Verification offline:** RED test trước host implementation, host/provider/
   workflow/API tests, full pytest, Ruff, strict mypy; validate Modal decorator bằng
   SDK riêng tại `apps/modal_qwen/.venv/`, không GPU/network unit test. T81A là
   characterization của runtime đã đúng; history mutation chứng minh test bắt lỗi.
5. **Live gate — IN_PROGRESS:** login/Secret/Billing/deploy/READY/provider smoke
   đã đạt. Tiếp tục kiểm
   Hybrid/Hierarchy/General, revision/EOS/JSON/error/busy/recovery; đo GPU/peak VRAM,
   prompt+reserve/context ladder 8K/32K/64K/128K/262144 và latency/cost. Native 262K
   và FP8 chỉ được đánh dấu VERIFIED sau actual model test. Không tự chạy training.

SDK lâu dài đã có; `modal app list --json` ngày 03/10/2026 báo **Token missing**.
Chưa có account credential nên không thực hiện deploy hoặc tạo cloud resources.

Cập nhật sau khi người dùng hoàn tất `modal setup`: app/secret list exit 0,
danh sách rỗng. Authentication đã đạt, bước tiếp theo là Secret/deploy/warm;
không dùng lần kiểm `Token missing` trước đó làm trạng thái hiện hành.

Người dùng tiếp tục cho phép tạo Secret và deploy: token mới đã tạo và mã hóa
Windows current-user DPAPI, `.credentials/` ignored; Secret cloud tạo thành công.
Build image pinned trên Modal PASS. Deploy L4 exit 1 vì **thiếu payment method**;
app tự stopped/tasks 0, chưa có container/endpoint ở checkpoint này.
Chỉ cần bổ sung Billing rồi deploy lại; không xoay token hoặc đổi serving profile.

Cập nhật sau Billing: đã deploy endpoint trong runbook; L4 READY/provider smoke
PASS. Context 8K–128K PASS; full-native 120s/140s timeout và engine-only 127,008s.
Deadline cuối 300s cùng client bounded 303 result lookup; actual public native,
workflow/quality/cancellation gates ghi ở báo cáo, không dùng checkpoint Billing
làm trạng thái hiện tại. Launcher ổn định trong `apps/modal_qwen/client.ps1`.

Checkpoint cuối: **HOSTING_CAPACITY_VERIFIED_WORKFLOW_QUALITY_NOT_PASSED**.
Full-native qua actual client PASS (262016 prompt + 128 reserve, JSON/output 6,
381,437s gồm cold start; một POST + một GET). Disconnect/recovery 1,860s, stable
Smoke và API startup/health PASS. Full **852 PASS (99,24s)**, Ruff/strict mypy PASS.
Hybrid/Hierarchy dispatch/retrieval chạy thật nhưng quality chưa đạt: claim-count
mismatch dù repair và generation schema error; General refusal đúng scope.
Giữ T81 mở cho role-output diagnostics/quality và workflow-wide deadline; không
hạ guard hoặc coi smoke/automated verifier là human legal correctness.

## Ghi chú nghiên cứu — DEFERRED_BY_USER, không thuộc công việc hiện tại

Paper ACD (EMNLP 2024) là inference-time decoding, không training. Eq. (2)/(3):
`alpha = H(no_context) / (H(no_context) + H(context))`;
`z = z_no_context + alpha * (z_context - z_no_context)`.
Hai forward streams dùng cùng generated prefix nhưng hai KV states; cần logits
đầy đủ trước sampling, không thể tái hiện bằng prompt hay hai câu trả lời API.
Prototype bằng Transformers worker riêng trên Modal; giữ JSON/EOS/verifier.
Paper dùng QA ngắn tiếng Anh; chưa chứng minh trên Qwen/Vietnamese legal QA.
Entropy thấp không chứng minh đúng quy chế và nhánh no-context có thể ưu tiên
kiến thức tham số sai phạm vi. Kiểm abstention, scope và citation bắt buộc.

So sánh greedy/CAD/ACD với fixed evidence clean/noisy/missing; khóa revision,
precision, tokenizer, prompt, prefix, seed và source hashes. Chỉ development để
chọn config; held-out benchmark không dùng tuning. Ghi answer/citation/context,
JSON validity, correctness/faithfulness/abstention, latency/token/peak VRAM; automated
judge không là human gold. ACD hai stream không được giả định fit 262K/L4.

QLoRA 2B/4B theo ADR-0020/T39–43 vẫn độc lập: training 4-bit NF4 + BF16 compute,
pilot sequence 2K–4K, microbatch 1, checkpointing/accumulation và locked splits;
không dùng FP8 serving recipe để training hoặc hứa train 262K trên L4. Cần dataset/
license/leakage audit và compute budget trước job. Có thể xét Base/SFT × greedy/ACD
sau hai pilot; không biến ACD thành dependency demo.

## Verification commands

Kết quả offline trước T81A: 36 host tests/full 831 PASS. Sau T81A thêm 7 case:
focused 308/full 838 PASS; Ruff/strict mypy 157 source files PASS. Assertion facts
bổ sung đã chạy 4 workflow isolation case PASS. SDK/image definitions và namespace
import PASS; mutation bắt lỗi biên/history, môi trường SDK lâu dài đã tạo.
Chi tiết trong [báo cáo T81](../docs/operations/modal-qwen-verification.md).
Live gates còn mở; T81 chưa hoàn tất.

```powershell
New-Item -ItemType Directory -Force tmp/t81 | Out-Null
uv run --locked --offline pytest packages/rag_engine/tests/serving packages/rag_engine/tests/providers packages/rag_engine/tests/workflow packages/query_api/tests -q --basetemp=tmp/t81/focused -p no:cacheprovider
uv run --locked --offline pytest -q --basetemp=tmp/t81/full -p no:cacheprovider
uv run --locked --offline ruff check packages apps/modal_qwen
uv run --locked --offline mypy --python-version 3.12 packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Sources: [Qwen pinned config](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/config.json),
[vLLM online FP8](https://docs.vllm.ai/en/stable/features/quantization/online/),
[Qwen recipe](https://github.com/vllm-project/recipes/blob/main/Qwen/Qwen3.5.md),
[Modal Web Functions](https://modal.com/docs/guide/webhooks),
[HTTP timeout](https://modal.com/docs/guide/webhook-timeouts),
[pricing](https://modal.com/pricing), [ACD paper](https://aclanthology.org/2024.findings-emnlp.136.pdf).
