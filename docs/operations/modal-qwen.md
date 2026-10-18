# Vận hành Modal Qwen3.5-4B L4 FP8

## 08/10/2026 — Modal tạm dừng theo yêu cầu người dùng (T105)

Dừng vì chi phí; Qwen và reranker đều stopped/tasks0, container inventory[].
Giữ source/Secrets/Volumes, không tự chọn provider thay thế. Query-time Qwen
remote hiện không khả dụng. Deploy và billable launchers mặc định bị khóa;
chỉ bật lại có chủ ý bằng EDU_LAW_MODAL_ENABLED=1 sau yêu cầu mới của user.
[Receipt / cách dùng lại](modal-pause-20261008.md).


Ngày 03/10/2026. Host đã deploy, READY và provider smoke PASS. Kết quả capacity,
latency/workflow và gate còn mở ở [báo cáo live](modal-qwen-verification.md).
Synthetic native capacity đã PASS: prompt 262016 + reserve 128, JSON/stop đúng,
381,437s gồm cold start qua một POST + một GET result lookup. Workflow quality
chưa đạt claim-count/generation schema; không coi deployment là demo sẵn sàng.
[Plan T81](../../tasks/modal-qwen-plan.md), [ADR-0051](../decisions/0051-modal-qwen-l4-fp8.md).

## Profile và luồng sử dụng

| Thành phần | Cấu hình |
| --- | --- |
| Model/tokenizer | Qwen/Qwen3.5-4B, revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` |
| GPU | Một L4 24GB; tối đa một container |
| Weights/activations | Online FP8 per-tensor W8A8, BF16 cho phần không quantize |
| KV cache | BF16 (`auto` với dtype BF16), không tự chuyển FP8 KV |
| Context tổng | 262144 token sau chat template + toàn max_tokens |
| Scheduler | Một sequence, chunked prefill 4096, eager, text-only, prefix cache off |
| Decode | temperature=0, non-thinking, JSON object; stop trên model/tokenizer EOS 248044/248046 |
| Deadline | Execution host 300s; Modal 303 sau 150s → GET kết quả cùng request |
| Scaling | min=0/max=1, idle 60s; health có thể khởi động GPU và bị cold timeout |
| Transport | 2 MB input/output; health chỉ probe, không sinh token |
| Dedup | Tối đa 32 completed responses, TTL 120s, chỉ trong container đang sống |
| Pins | SDK Modal 1.6.0; vLLM image v0.30.0 khóa bằng SHA-256 trong entrypoint |

`Backend local → messages → Modal wrapper → vLLM loopback → JSON → verifier local`.
Các role query-time đã dùng remote factory; không cần đổi retrieval/index/router.
GENERAL_LLM vẫn refusal theo scope hiện có. Deep thinking hiện bị host từ chối;
giữ `REMOTE_LLM_DEEP_THINKING=0` đến acceptance riêng.

Mỗi role dựng request/messages riêng, không chia sẻ một history tích lũy. Dùng
chung endpoint/model hoặc HTTP client không tự nối context giữa các call.
Retrieval local giữ selected evidence trong RAM của workflow; generator/verifier
nhận text/citation cần thiết trong request mới. Lưu file tạm chỉ là lựa chọn
debug/resume; model trên Modal không tự đọc file Windows qua path/ID.
Trần context và output reserve được kiểm **riêng từng call**, kể cả verifier có
thêm draft và repair. Ranh giới/test bổ sung T81A ở [plan](../../tasks/modal-qwen-plan.md).

Capacity 262K cần actual model/endpoint test, không suy từ config. Cache BF16 full attention lý thuyết
8 GiB/sequence; còn trọng số/residual/linear-attention state/workspace/loading peak.
FP8 inference không có nghĩa tất cả tensor trong model đều 8-bit. Token budget đủ
không bảo đảm latency <300s cho mọi prompt/output. Nếu không fit hoặc quá chậm,
ghi FAIL profile; không
lén đổi GPU/precision/truncate. RAG không cần sử dụng toàn bộ window cho mỗi câu.

## 1. Đăng nhập Modal — người dùng thực hiện

Từ `D:\edu-law-chatbot`, tạo SDK virtualenv dùng lâu dài **trong folder Modal riêng**:

```powershell
uv venv --python 3.12 apps/modal_qwen/.venv
uv pip install --python apps/modal_qwen/.venv/Scripts/python.exe -r configs/llm/modal-requirements.txt
apps/modal_qwen/.venv/Scripts/python.exe -m modal setup
```

`apps/modal_qwen/` đã có code deploy/README. `.venv/` đã được tạo và cài SDK 1.6.0;
import deployment definitions PASS, được gitignore. Hai lệnh `uv` phía trên dùng
khi cần tái tạo môi trường; hiện chỉ cần chạy `modal setup`. SDK kiểm offline cũ
nằm trong `tmp/t81/modal-cli/`, không phải vị trí code host. Không cần move/copy
model hoặc corpus. Kiểm read-only `modal app list --json` ngày 03/10/2026 trả
`Token missing`: chưa đăng nhập và chưa deploy/khởi động GPU.

Cập nhật cùng ngày: người dùng đã hoàn tất `modal setup`; app/secret list exit 0
với danh sách rỗng. Login đã xác minh, không cần đăng nhập lại. Secret/deploy/warm
vẫn chưa thực hiện tại thời điểm kiểm này.

Hoàn tất đăng nhập trong trình duyệt. Không gửi Modal token qua chat.
Trong Modal Dashboard → Secrets, tạo `edu-law-qwen-host`, trường
`REMOTE_LLM_TOKEN` là token ngẫu nhiên riêng đủ dài (khuyến nghị 32 bytes).
Token này dùng cho host và local client, **khác** credential đăng nhập Modal.
Model public nên không yêu cầu Hugging Face key. Không upload `.env` lên Modal.

Theo xác nhận tiếp theo của người dùng, Secret `edu-law-qwen-host` đã được tạo
bằng token mới 32 random bytes. Bản local mã hóa bằng Windows current-user DPAPI
nằm ở `apps/modal_qwen/.credentials/remote-token.dpapi`, được gitignore; không
ghi token vào `.env` hoặc command arguments. DPAPI roundtrip đã kiểm trong RAM.
Không tạo lại/ghi đè Secret để tránh làm lệch token giữa host và client.

Để đưa token đã tạo vào **environment của terminal backend**, không in giá trị:

```powershell
$protectedToken = [System.IO.File]::ReadAllText('D:\edu-law-chatbot\apps\modal_qwen\.credentials\remote-token.dpapi')
$secureToken = ConvertTo-SecureString -String $protectedToken
$tokenCredential = New-Object System.Net.NetworkCredential('', $secureToken)
$env:REMOTE_LLM_TOKEN = $tokenCredential.Password
$env:WORKFLOW_LLM_PROVIDER = 'QWEN_REMOTE'
```

Bản mã này dùng tài khoản Windows hiện tại; giữ file ngoài Git. Đặt base URL sau
khi deploy như mục tiếp theo. Không cần hiển thị token để chạy backend/client.

## 2. Deploy và warm host

```powershell
$env:PYTHONUTF8 = '1'
apps/modal_qwen/.venv/Scripts/python.exe -m modal deploy apps/modal_qwen/main.py
```

Lệnh tạo App `edu-law-qwen35-4b`, Volume `edu-law-qwen35-hf-cache` và in URL của
`serve`. Image chỉ copy `serving/`, không copy repo/corpus/credentials. Deployment/
cold-start/image build có thể phát sinh compute; xem billing dashboard.
Kiểm Modal logs cho model revision, L4, quantization, cache capacity và startup
thành công. Server bind nội bộ `127.0.0.1:8001`; public route chỉ wrapper có auth.

Lần deploy 03/10/2026: build image pinned thành công, sau đó Modal trả
`Please add a payment method to use L4 GPU functions.` Deploy exit 1; app
`ap-9SJryj9rLV7rqdNZkTNQlN` stopped/tasks 0 và container list rỗng. Không có URL
hoặc GPU smoke. Trong Modal Settings → Usage & Billing → Manage payment details,
người dùng thêm payment method rồi chạy lại lệnh deploy phía trên. Không tạo lại
token/Secret và không đổi GPU/model/context.
[Hướng dẫn Billing chính thức](https://modal.com/docs/guide/billing).

Cập nhật sau khi người dùng thêm Billing: deploy đã thành công tại
`https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run`.
Entrypoint có registry setup guard: alias `python` tới `/usr/bin/python3` có sẵn,
kiểm Python 3.12/FastAPI/httpx/Pydantic/vLLM trước build. Chỉ local deployment
client đọc đường dẫn repo và `add_local_dir`; cloud import `/root/main.py` không
đọc local paths. Regression cloud/local import RED→GREEN, host tests 40 PASS.
`PYTHONUTF8=1` tránh Windows stdout lỗi khi SDK in Unicode. GPU READY/smoke đã đạt.

### Chạy bằng token DPAPI đã cấu hình

Không phải nhập hoặc in token; launcher giữ token trong environment của process
con, warm `/health`, rồi gọi CLI/provider/API công khai của package:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Warm
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Smoke
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/client.ps1 -Mode Api
```

Launcher timeout 600s cho cold start; provider mặc định 240s nếu không override.
Readiness probe 5s vẫn chỉ kiểm trạng thái. Client generation xử lý 303 Modal
result-continuation bằng tối đa bốn GET cùng HTTPS origin/path có query, giữ
request ID và thời gian còn lại, không gửi lại prompt. Redirect khác bị từ chối.
Host deadline 300s chỉ tính execution gateway, không bao gồm toàn thời gian cold
start/platform queue hoặc toàn workflow. `.credentials/` chỉ giải mã được bằng
tài khoản Windows đã tạo; không commit/copy token sang frontend.

Đặt URL/token **trong backend local** bằng cấu hình hiện có, người dùng tự nhập:

```dotenv
WORKFLOW_LLM_PROVIDER=QWEN_REMOTE
REMOTE_LLM_BASE_URL=https://<url-serve-modal>/v1
REMOTE_LLM_TOKEN=<cùng-token-trong-Modal-Secret>
REMOTE_LLM_MODEL=Qwen/Qwen3.5-4B
REMOTE_LLM_DEEP_THINKING=0
```

Không đặt chúng trong frontend. Agent không đọc/sửa `.env`. Probe của client là
5s; cold start thường không đủ thời gian. Warm `/health` sau deploy rồi mới smoke.
Nếu dùng env của terminal, có thể warm như sau (không in token):

```powershell
$healthUri = $env:REMOTE_LLM_BASE_URL.TrimEnd('/') -replace '/v1$', '/health'
Invoke-RestMethod -Uri $healthUri -Headers @{Authorization = "Bearer $env:REMOTE_LLM_TOKEN"} -TimeoutSec 1500
```

Terminal phải đã có hai biến đó; cấu hình trong `.env` không tự thành PowerShell
environment. Một kết quả `READY` chỉ xác nhận engine sẵn sàng, không chứng minh
full-context VRAM hoặc chất lượng. Khi scale-to-zero, warm lại nếu probe timeout.
Không polling liên tục `/health`: điều đó có thể giữ GPU chạy và tốn phí.

## 3. Live smoke và acceptance

```powershell
uv run edu-law-rag workflow-provider-smoke --confirm-live-api
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Chạy development cases cho Hybrid, Hierarchy, clarification, refusal ngoài scope,
generation/verifier/repair. Ghi model/revision/precision/token counts, exact context,
answer/citations/error, latency và source hashes. Refusal không gọi LLM cho câu
ngoài scope. Không báo smoke một role là quality acceptance của toàn workflow.

Context ladder 8K/32K/64K/128K/262144 phải tính **total prompt + output reserve**;
262144 prompt riêng cộng 1024 output là vượt trần. Dùng input test có provenance,
không benchmark held-out để tuning. Đo peak VRAM sau load/prefill/generation,
thời gian cold/warm, TTFT/decode và JSON/citation/abstention. Kết quả actual model
ghi trong báo cáo; fixture filler không là phép đánh giá chất lượng pháp lý.

429=`BUSY`; 422 `CONTEXT_LIMIT` trở thành provider context error; 504 là deadline;
503 là engine/startup/service lỗi; 502 là output/envelope lỗi. Không đổi chúng
thành `INSUFFICIENT_EVIDENCE`. Không tự retry generation. Body/messages không
điều khiển file path, subprocess arguments, model hoặc network destination.
Disconnect/deadline đóng internal HTTP request; cancellation thực tế của vLLM/GPU
cần kiểm live qua logs/VRAM. Host cancellation không giải quyết toàn bộ workflow
deadline/cancellation khi local adapter đang chạy trong thread (T81 live/follow-up).

Nếu 262K vượt synchronous deadline, cần job/polling contract hoặc đánh giá Modal
Servers trước khi hỗ trợ yêu cầu đó; không tăng timeout client rồi tuyên bố đã giải
quyết. Nếu cần FP8 KV để giảm VRAM, thêm profile được đánh giá chất lượng/calibration
riêng, không đổi mặc định âm thầm.

## Chi phí và dừng

Giá L4 tại thời điểm tra cứu: `$0.000222/s` (~`$0.7992/GPU-hour`), chưa gồm CPU/RAM.
Profile 4 physical cores + 32 GiB RAM theo bảng giá tương ứng khoảng `$1.2436/hour`
nếu allocated liên tục (chỉ ước tính, không hóa đơn), gồm cold-start/idle window.
Một GPU L4 liên tục 24h riêng GPU đã khoảng `$19.18`; scale-to-zero tiết kiệm khi
không gọi. Volume còn được tính phí theo chính sách hiện hành.

Dừng App trong Dashboard hoặc CLI sau khi thử nghiệm; không xóa Volume để giữ cache:

```powershell
apps/modal_qwen/.venv/Scripts/python.exe -m modal app list
apps/modal_qwen/.venv/Scripts/python.exe -m modal app stop <app-id-edu-law-qwen35-4b>
```

## ACD và QLoRA — DEFERRED_BY_USER

Theo xác nhận 03/10/2026, chưa cần động đến ACD/QLoRA. Không triển khai decoder,
training hoặc chỉnh task QLoRA 2B/4B trong công việc Modal hiện tại. Ghi chú có
sẵn trong [plan](../../tasks/modal-qwen-plan.md) chỉ tham khảo, không là lịch triển khai.

Sources: [Modal Web Functions](https://modal.com/docs/guide/webhooks),
[images](https://modal.com/docs/guide/images), [timeout](https://modal.com/docs/guide/webhook-timeouts),
[pricing](https://modal.com/pricing), [vLLM FP8](https://docs.vllm.ai/en/stable/features/quantization/online/),
[Qwen recipe](https://github.com/vllm-project/recipes/blob/main/Qwen/Qwen3.5.md),
[ACD](https://aclanthology.org/2024.findings-emnlp.136.pdf).
