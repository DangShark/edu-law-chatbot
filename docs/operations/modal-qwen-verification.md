# T81 — Evidence offline và live (03/10/2026)

## Live sau Billing — hosting/capacity đạt, workflow quality chưa đạt

Người dùng đã thêm payment method và cho phép tiếp tục deploy. Endpoint:
`https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1`.
[Dashboard](https://modal.com/apps/buihaidang112299/main/deployed/edu-law-qwen35-4b),
App `ap-WkAAZ6yL8ZLyGh4QfFYJbU`. Secret/token DPAPI đã tạo từ checkpoint trước,
không xoay hoặc in token; agent không đọc/sửa `.env` và không commit.

### Runtime/image và GPU thực tế

- Registry image pinned có `/usr/bin/python3` **3.12.3**/pip **26.2.1**, không có
  `python`. CPU sandbox read-only xác nhận; setup commands alias interpreter hiện
  có, build guard import FastAPI/httpx/Pydantic và vLLM **0.30.0** đạt.
- Cloud import `/root/main.py` từng lỗi `parents[2]`; regression RED→GREEN hai case
  local/cloud, chỉ `modal.is_local()` mới đọc repo/upload serving namespace.
  Bad deployment đã stopped trước retry; không upload corpus hoặc credentials.
- L4 thực tế **23034 MiB**, driver **580.95.05**; Cutlass FP8 online per-tensor.
  Pinned source chọn dynamic-per-token FP8 activation trên Cutlass: W8A8;
  phần không quantize/KV giữ BF16. Model load **4,77 GiB**.
- KV cache **14,48 GiB**, capacity **470810 tokens**, profiler concurrency
  full-native **1,80x**; scheduler/gateway vẫn một generation tại một thời điểm.
- 250 mẫu `nvidia-smi` cách khoảng một giây trong ladder/guards/workflow startup:
  lớn nhất **20746 MiB**, GPU utilization lớn nhất **100%**. Đây là sampled maximum,
  không phải continuous hardware peak hoặc phép đo loading peak. Không thấy OOM.
- Cold warm đầu **321,062s** gồm download/init; lần startup tiếp theo engine
  profile/cache/warmup **114,59s**. Probe 5s không thay cho warm. Engine-only
  full-native generation **127,008s**, JSON `{"ok":true}`, finish `stop`, output 6.

### Capacity qua endpoint và nguyên nhân điều chỉnh deadline

Fixture filler ASCII, hash/calibration actual engine chat template; **không phải**
long-document recall hoặc legal quality. Prompt tokens chính xác bằng usage cho
các lượt thành công. Cùng model/revision/FP8/L4, reserve 128 không tự giảm:

| Tổng prompt + reserve | Prompt | Reserve | Endpoint 140s | Thời gian |
| --- | --- | --- | --- | --- |
| 8192 | 8064 | 128 | 200, JSON/stop/output 6 | 5,782s |
| 32768 | 32640 | 128 | 200, JSON/stop/output 6 | 8,593s |
| 65536 | 65408 | 128 | 200, JSON/stop/output 6 | 20,047s |
| 131072 | 130944 | 128 | 200, JSON/stop/output 6 | 47,110s |
| 262144 | 262016 | 128 | **504 DEADLINE_EXCEEDED** | 140,437s |

Endpoint 120s trước đó cũng timeout ở 120,359s. Phép vượt trần một token bị từ
chối ở preflight mất **16,437s**; engine-only generation không bao gồm preflight
gateway. Không kết luận thiếu VRAM hoặc giảm context để che lỗi thời gian.
Deadline cuối **300s** cùng bounded result-continuation theo
[Modal HTTP timeout contract](https://modal.com/docs/guide/webhook-timeouts):
303 chỉ GET kết quả cùng HTTPS Modal origin/path có query; tối đa bốn lookup,
giữ request ID/thời gian còn lại, không POST lại prompt/forward bearer ra ngoài.
Launcher timeout hữu hạn 600s để bao gồm cold start; provider mặc định vẫn 240s.
Public full-native profile 300s **PASS qua actual RemoteChatClient**:
prompt **262016** + reserve **128**, output **6**, usage total **262022**,
JSON/finish-stop guards đạt; tổng elapsed **381,437s gồm cold start**. HTTP đầu
303 ở **249,766s**, sau đó 200 ở **381,422s**; chỉ **một POST + một GET** và cùng
request ID. Query continuation value/auth headers không ghi artifact; chỉ ghi
query-key names. Modal log execution **132,0s** ở lượt này, không là SLA cho mọi
payload. Không OOM, không giảm context/output reserve. Các mốc 8K–128K ở bảng trên
cũng đã PASS; đây là capacity fixture, không legal quality/long-document recall.

### Service guards và verification

- Public provider smoke từ package PASS: JSON hợp lệ, output 6; READY/model/
  revision đúng. Health `gpu_verification=PENDING_LIVE` là trường tĩnh thận trọng,
  không thay cho báo cáo phép đo này hoặc legal-quality acceptance.
- Live bad auth **401**, wrong revision **422**, total 262145 **422 CONTEXT_LIMIT**;
  short recovery sau timeout **200**, completed dedup **200**, ID conflict **409**.
  Concurrent short request khi long request đang chạy **429 BUSY**. KV usage sau
  các lượt completed/recovery về **0%** trong logs; không có history tích lũy.
- Live disconnect trên fixture 128K: request đầu còn chạy, concurrent short 429;
  hủy HTTP task/đóng stream, short request mới **200/JSON đúng sau 1,860s**. KV
  usage về 0%; chỉ chứng minh host/transport recovery trong fixture này, không
  chứng minh workflow-wide cancellation của adapter thread.
- Stable launcher `Smoke` PASS sau profile cuối; launcher `Api` warm/startup
  thực tế PASS và `/api/v1/health` 200, dataset/index READY, provider CONFIGURED.
  Local health không là remote inference/quality proof. API verification đã
  dừng bằng Ctrl+C, Qdrant/runtime đóng; không để backend helper chạy nền.
- Final schema/EOS/truncation/cancellation unit guards giữ nguyên. 11 case 303
  mới: hợp lệ chỉ POST→GET cùng ID, từ chối cross-origin/path/scheme/port/userinfo/
  fragment/non-Modal, bounded loop và remaining-time budget; RED 3 failures→GREEN.
- Sau deadline 300s: **52 serving/continuation PASS**, Ruff toàn packages/app PASS,
  strict mypy **157 source files PASS**. Full final **852 PASS (99,24s)**;
  lần trước đổi 140→300 cũng 852 PASS (109,39s). SDK1.6.0/uv lock/diff whitespace đạt.
- Operational runners/artifacts trong ignored `tmp/t81/`; stable app/launcher ở
  `apps/modal_qwen/`, unit tests ở package. Raw auth headers/token không ghi report.
- Kiểm cuối: app **deployed/tasks 0**, container list **[]** sau idle scale-to-zero.
  Secret/Volume/endpoint giữ nguyên; log helper và API local kiểm thử đã dừng.
  GPU sẽ cold start khi gọi lại. Doc links (9 files), gitignore private artifacts
  và `git diff --check` PASS; không commit/revert các thay đổi có sẵn.

### Operational workflow — route/transport đạt, output quality chưa đạt

Ba development smoke qua runtime/package thật, local pinned encoder/index và
endpoint profile 140s. **Không human-reviewed gold**, không tune bằng held-out:

| Case | Route/selected evidence | Kết quả thực tế | Thời gian |
| --- | --- | --- | --- |
| Đăng ký học phần theo quy chế 2022 | Hybrid, 14 selected/28 candidate | ABSTENTION; `CLAIM_COUNT_MISMATCH` qua hai repair vẫn FAIL | 402,156s |
| Cảnh báo → học lại cải thiện → xét tốt nghiệp | Hierarchy, 34 selected/121 candidate; planner/local retrieval chạy | `PROVIDER_OUTPUT_ERROR` khi parse output generation | 45,109s |
| Thời tiết Hà Nội | General, không retrieval/citation | Refusal đúng scope, verifier NOT_REQUIRED | 6,032s |

Hybrid chạy 7 provider calls riêng, aggregate prompt **146122**/completion
**5446** tokens; tổng telemetry nhiều call không phải một context window.
Generation/verifier/repair vẫn fail closed, không trả draft chưa được kiểm.
General có hai call clarification/router rồi refusal xác định, **không** có
generation General riêng. Hierarchy host trả JSON/stop nhưng domain schema local
chưa đạt; chưa lưu raw draft/validation detail nên chưa quy kết nguyên nhân cuối.
Deadline 300s không được coi là đã sửa các lỗi output/semantic này.

Follow-up cần capture request-local draft/verification/validation diagnostics
không credential, repro và kiểm contract của Qwen 4B cho từng role; giữ nguyên
claim-count/citation/abstention gates. Không hạ threshold hoặc chấp nhận thiếu
claims để làm smoke xanh. Chưa xác minh successful grounded answer hoặc accuracy.

Hosting/readiness/FP8/native-capacity/service recovery đã đạt trong scope các
fixture trên. **Chưa đóng T81**: workflow-wide deadline và successful grounded
output/quality gates còn mở. ACD/QLoRA
**DEFERRED_BY_USER**; không training, không đổi Adaptive/corpus/index/threshold.
Không coi automated verifier hoặc smoke là human-reviewed legal correctness.

Chi phí chỉ ước tính theo [bảng giá Modal kiểm lại 03/10/2026](https://modal.com/pricing):
L4 $0,000222/s; profile 4 physical cores + 32 GiB tối thiểu khoảng $0,00034544/s
(~$1,2436/giờ allocated), chưa Volume/egress/overage. Cold start và idle 60s có tính
phí; min0/max1 tự dừng GPU khi nhàn rỗi. Chưa lấy hóa đơn/account usage thực tế.

Sources runtime: [Modal existing image](https://modal.com/docs/guide/existing-images),
[vLLM pinned Dockerfile](https://github.com/vllm-project/vllm/blob/v0.30.0/docker/Dockerfile),
[FP8 per-tensor implementation](https://github.com/vllm-project/vllm/blob/v0.30.0/vllm/model_executor/layers/quantization/online/fp8.py).

## Checkpoints lịch sử trước live deployment

Scope bản offline ban đầu: host Modal Qwen mới, không deploy/training/GPU calls;
user chưa setup Modal tại checkpoint đó. Tiến độ live mới ghi riêng phía dưới.
Không đọc/sửa `.env`; không commit hoặc ghi đè thay đổi T80 đang chưa commit.

## T81 live preparation — Deploy bị chặn bởi Billing

Sau khi người dùng đăng nhập và cho phép tạo token/deploy:

- App/Secret list read-only exit 0: login VERIFIED.
- Tạo named Secret `edu-law-qwen-host` qua SDK public `Secret.objects.create`,
  không overwrite Secret có sẵn. Token mới 32 random bytes, không in/ghi `.env`.
- Bản local mã hóa Windows current-user DPAPI tại
  `apps/modal_qwen/.credentials/remote-token.dpapi`; gitignore và roundtrip PASS.
- Image base `im-5WVp4f8xeEP41wVWP5eSWp` build thành công (125,51s); image bỏ
  entrypoint `im-lIOarMKRbncJfeoutoISsv` và image env
  `im-H5tDoskSuXmRZ2N7yVrUB6` build thành công. Giữ nguyên registry digest.
- Deploy exit 1: **Please add a payment method to use L4 GPU functions.**
- Kiểm sau lỗi: app `ap-9SJryj9rLV7rqdNZkTNQlN` trạng thái stopped, tasks 0;
  container list rỗng. Chưa có endpoint/GPU model load hoặc live inference.
- Volume `edu-law-qwen35-hf-cache` đã được tạo theo deployment definition; giữ
  lại cho lần deploy tiếp theo. Không xóa Secret/Volume hoặc tạo lại token.
- Đã chuẩn bị live warm/smoke runner ignored trong `tmp/t81/`, chỉ gọi package
  public APIs và nhận token trong environment từ DPAPI; chưa thực thi vì không
  có endpoint. Không dùng readiness/smoke giả để đóng live gates.

Trạng thái **PENDING_MODAL_BILLING**; người dùng cần thêm payment method theo
[runbook](modal-qwen.md), sau đó deploy lại cùng profile/Secret. ACD/QLoRA không đổi.
Các mục `Token missing`/chưa tạo Secret bên dưới là checkpoints lịch sử.

## T81A — Context isolation và môi trường lâu dài

Cập nhật authentication sau T81A: người dùng đã hoàn tất setup; app/secret list
exit 0, đều rỗng. Login xác minh được, chưa có named Secret hoặc deployment.
Các dòng `Token missing` bên dưới ghi lần kiểm trước khi người dùng đăng nhập.

Theo yêu cầu bắt đầu thực hiện plan, bổ sung **7 test cases**:

- `tests/providers/test_remote_isolation.py`: cùng client/endpoint gửi đúng
  messages riêng từng call, không giữ output/history, request ID khác nhau.
- `tests/workflow/test_context_isolation.py`: Hybrid/Hierarchy × tuần tự/đồng thời
  trên cùng workflow với hai câu hỏi/facts/evidence riêng; capture HTTP router,
  planner, generation, verifier và một repair. Assert selected evidence/provenance
  không lẫn candidate bị loại; không gửi history nguyên văn giữa role. Draft/
  feedback của repair và citedSources của verifier thuộc đúng lượt. Reserve
  decision/planner 1024, fast 8192, deep repair/verifier 16384, call IDs duy nhất.
- `tests/serving/test_modal_host.py`: generator ở đúng trần total-context được
  nhận; verifier có thêm draft vượt trần bị từ chối riêng; lượt tiếp theo vẫn chạy.
  Kiểm cả reserve 8192/16384, không cộng budget giữa các role, không tự giảm reserve.
  Token counts là fake để kiểm guard, không là bằng chứng tokenizer/GPU fit.

Runtime hiện có đã đáp ứng isolation nên không sửa production logic hoặc thêm
checkpoint/global state. Assertion dùng facts và evidence synthetic, không là
đánh giá legal quality. Hierarchy retriever trong test dùng planner thật với
evidence fixture; không thay cho kiểm index/BookRAG live.

Verification mới:

- **308 focused PASS**, provider/workflow/serving/query API.
- **838 full PASS (99,73s)**; sau khi tăng assertion facts, **4 workflow isolation
  PASS**. Ruff toàn packages/app PASS; strict mypy bốn package **157 files PASS**.
- Negative control: monkeypatch client cố tình nối messages cũ bị test phát hiện.
  Chỉ sửa object trong process kiểm thử, không sửa production source; script
  reproducer ignored tại `tmp/t81/check_isolation_mutation.py`.
- `uv lock --check --offline` PASS. SDK **1.6.0** cài tại
  `apps/modal_qwen/.venv/`; deployment definitions import và gitignore PASS.
- Kiểm read-only `modal app list --json` bằng SDK mới trả **Token missing** (exit 1).
  `modal profile current` trả `default` không chứng minh đã đăng nhập. Không đọc
  token config hoặc `.env`, không deploy/khởi động GPU/tạo cloud resources.

T81A **OFFLINE_COMPLETE**, T81 **PENDING_MODAL_SETUP/LIVE**. Thực hiện đăng nhập/
Secret theo [runbook](modal-qwen.md); ACD/QLoRA vẫn **DEFERRED_BY_USER**.

## Đã xác minh trước T81A

- Public checkpoint config: model/tokenizer revision
  `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, native 262144,
  8 full-attention layers, 4 KV heads, head_dim 256; EOS 248044/248046.
- vLLM release 0.30.0 (22/09/2026); Docker Hub tag digest
  `sha256:8a69ffad015f138d7170c4ddc429e230a3bc1c1719f67e14324749df200a4b90`.
- SDK Modal 1.6.0 installed isolated `tmp/t81/modal-cli`; importing deployment file
  validates decorators/image/Volume/Secret references locally, không resolve/deploy.
- RED module import fail trước code; RED EOS regression fail trước stop-token fix.
- **36 host tests PASS**: client thật qua in-process ASGI; auth, revision/model,
  exact budget boundary, truncation/final JSON, EOS request and literal preservation,
  deadline/disconnect cancellation, concurrent busy, TTL/capacity/dedup/conflict,
  internal tokenization/template parity, full-native tokenize envelope, sanitized errors.
- **300 focused tests PASS** (host/provider/workflow/query API), trước test EOS cuối.
- Full initial **830 PASS (105,93s)** trước test EOS cuối; **full final 831 PASS
  (85,22s)** sau sửa union EOS và literal-preservation regression.
- Ruff toàn `packages` + Modal entrypoint PASS; strict mypy Python 3.12 toàn
  bốn package **157 source files PASS**. `uv lock --check --offline` và data CLI PASS.
- Mutation trong **bản copy tmp** đổi `>` thành `>=` trên total-context guard:
  exact-limit acceptance test FAIL như mong đợi, vượt trần test PASS. Không sửa
  source thật hoặc làm yếu test/gate.
- Cloud namespace import PASS: standalone serving không import retrieval hoặc
  dependency embedding/graph. Relative document links và `git diff --check` PASS.

Dependency warning hiện có: Starlette deprecated HTTPX TestClient; không bỏ test
hoặc đổi dependencies runtime trong task hosting để che warning này.

## Chưa xác minh tại checkpoint offline

Image build/startup trên L4, online quantization kernels, full-native GPU memory,
EOS/JSON thực tế từ model, cold/warm latency, platform deadline, billing, vLLM GPU
cancellation/recovery, Hybrid/Hierarchy live output/quality và workflow-wide deadline.
Không gọi host/training; không có endpoint URL. ACD/QLoRA **DEFERRED_BY_USER**.
T81 chưa hoàn tất; bước tiếp theo là [setup/deploy/live gates](modal-qwen.md).

Sources: [pinned model config](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/config.json),
[tokenizer](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer_config.json),
[vLLM release](https://github.com/vllm-project/vllm/releases/tag/v0.30.0),
[Modal SDK](https://pypi.org/project/modal/1.6.0/),
[tokenize protocol](https://github.com/vllm-project/vllm/blob/v0.30.0/vllm/entrypoints/serve/tokenize/protocol.py),
[chat completion protocol](https://github.com/vllm-project/vllm/blob/v0.30.0/vllm/entrypoints/openai/chat_completion/protocol.py).
