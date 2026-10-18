> HISTORICAL / RETIRED 2026-10-03. Không còn áp dụng; xem [archive README](README.md).

# Qwen query-time trên Colab — triển khai và gate activation T79

Ngày: 03/10/2026. **T79H6: BF16/bounded prefill/source manifest.**
[Plan](colab-host-audit-plan.md),
[ADR-0049](../../decisions/0049-qwen-bf16-default-and-explicit-fp16-override.md).
BF16 mặc định; FP16 chỉ override chủ động, không fallback. T79H5 và
[báo cáo FP16](colab-host-audit-20261002.md) là lịch sử giữ nguyên.
JSON smoke của các phiên trước là báo cáo người thực hiện; bản BF16 mới chưa chạy Colab thật.
HTTPS/ngrok + full-flow web chưa được xác minh live trong lượt triển khai này.
Không dùng tài liệu này để tuyên bố Qwen đã đạt chất lượng/latency như DeepSeek.

## Ranh giới đã chốt

- Qwen3.5-4B: clarification, router, BookRAG planner, grounded generation,
  runtime semantic verifier và bounded repair. Cùng checkpoint cho mọi role.
- DeepSeek chính thức: xây dữ liệu/extraction/review và **LLM-as-a-judge offline**.
  Judge đánh giá thực nghiệm khác runtime verifier kiểm từng câu trả lời chat.
- Retrieval Hybrid/BookRAG, AITeamVN và corpus/index ở local. Không tải answer
  weights về RTX 2050, không upload `.env`, corpus hoặc vector index lên Colab.
- Ngoài phạm vi từ chối local. Không fallback vendor, không đổi baseline ngoài repo.

Các lệnh PDF→Tree Qwen-VL/audit lịch sử của data_pipeline chưa được migrate/chạy
trong T79; corpus đã khóa và task này không tái xây Tree. Quyết định giữ DeepSeek
áp dụng graph/entity/relation-building và judge hiện hành, không phải tuyên bố đã
thay mọi consumer VLM lịch sử bằng DeepSeek text model.

## Profile pilot (chưa profiling GPU)

| Thành phần | Contract |
| --- | --- |
| Model/tokenizer | `Qwen/Qwen3.5-4B`, revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` |
| Host | Transformers 5.18.0, CUDA L4 hoặc A100/BF16, một checkpoint resident, text-only |
| Decoding | Greedy, `do_sample=False`, `num_beams=1`, temperature=0 |
| Thinking | Mặc định tắt mọi role; deep profile chỉ bật opt-in để ablation |
| Output reserve | Decision/planner 1.024; fast 8.192; deep 16.384 token |
| Host context | Native 262.144 token (ADR-0047), gồm toàn template và output reserve |
| Prefill | Khối 2.048 token + incremental cache; toàn bộ prompt được giữ |
| Queue/timeout | Một active + tối đa hai chờ; lock wait 15s, decode deadline 180s |
| Transport | Client connect 10s/read 240s, probe 5s; không redirect/retry generation |

Pilot 32k cũ là budget cấu hình, không phải native context của model; đã thay bằng
262.144 theo model card và config revision pin. **Chưa chứng minh full 256K fit L4**:
giới hạn này không preallocate toàn bộ context, bộ nhớ phụ thuộc prompt thực tế.
Override rõ `COLAB_LLM_CONTEXT_TOKENS` trong 8192–262144 ở host được giữ; notebook
token cell hiện chọn native. Không bật YaRN/1M/4-bit/offload tự động. Nếu OOM thì restart
và chọn profile được kiểm chứng; không âm thầm cắt điều khoản để tiếp tục.
`configs/llm/colab-requirements.txt` pin dependency trực tiếp; full transitive lock,
CUDA/Torch có sẵn và cài sạch Colab còn cần ghi lại sau pilot. Không đổi uv local.

## 1. Source ZIP hiện hành — T79H6

Notebook: [colab-llm-host.ipynb](../../../notebooks/colab-llm-host.ipynb).
Gói mới: [tmp/t79h6/colab-qwen-source.zip](../../../tmp/t79h6/colab-qwen-source.zip),
manifest ngoài ZIP: `tmp/t79h6/colab-qwen-source.manifest.json`.
Notebook upload cùng phiên: `tmp/t79h6/colab-llm-host.ipynb`.
Các ZIP T79H2/H3/H4/H5 trước đó là artifact lịch sử, không có BF16 default hiện hành.

Để đóng gói lại sau khi sửa source, chọn output **mới** trong tmp:

```powershell
uv run --locked --offline python -m edu_law_rag.serving.source_bundle --output tmp/colab-session-new/colab-qwen-source.zip
```

Lệnh lấy exact allowlist **working tree**, không lấy HEAD và không đọc `.env`.
Manifest từng file nằm trong ZIP; sidecar ghi cả SHA-256 của ZIP. Notebook kiểm
manifest/file list/hash trước extraction và in hash của gói đang dùng. Hash này
chứng minh tính nhất quán source/gói, không phải chữ ký của nhà phát hành.
Không `git archive HEAD` khi source còn uncommitted; không upload cả checkout.

## 2. Khởi động trong Colab Pro — L4 hoặc A100

### Chạy bản BF16 T79H6

1. Đóng tunnel và host bằng cell stop. Upload **notebook và ZIP T79H6 mới** vào
   Colab; đặt ZIP tại `/content/colab-qwen-source.zip`. Restart kernel để bỏ Python
   module cũ, không nạp model thứ hai hoặc xóa cache weights.
2. Chọn L4 hiện tại hoặc A100 40GB. Trong cell dependency/preflight, đặt
   `HOST_GPU = "L4"` hoặc `"A100"` đúng GPU đang được cấp. Giữ
   `HOST_DTYPE = "bfloat16"`, `HOST_PREFILL_CHUNK_SIZE = 2048`. Preflight kiểm
   `torch.cuda.is_bf16_supported()` trước loading. Token cell chọn context 262144;
   health phải trả `dtype=bfloat16`, context 262144, prefill 2048 và đúng GPU/revision.
   Nếu muốn đo FP16, tự đổi `HOST_DTYPE="float16"` trước start và ghi rõ profile.
3. Readiness → JSON smoke → ngrok → cập nhật PRIVATE URL/token → restart local
   backend. Notebook working copy giữ ba cờ HTTPS **True** từ phiên người dùng;
   nếu chỉ muốn test host, đặt `ENABLE_DEMO_HTTPS=False` trước Run all. API tunnel
   vẫn yêu cầu xác nhận và JSON smoke của phiên mới, không tự dùng token cũ.
4. Thử lại câu lỗi, kiểm health active `context_tokens` thay vì chỉ native.
   `CONTEXT_LIMIT` là prompt + toàn reserve vượt budget; `OOM` là VRAM thực tế.
   Không tự giảm evidence/reserve/dtype hoặc retry inference.
5. Khi thử gần 256K, chọn A100 và tăng deadline rõ trước start, ví dụ
   `HOST_DECODE_SECONDS = 480`, local `REMOTE_LLM_TIMEOUT_SECONDS=540`. Client
   timeout cần lớn hơn host deadline + queue/network. Đây là cấu hình để đo,
   chưa bảo đảm latency/fit; deadline cooperative không ngắt một CUDA forward.

Host profile env: `COLAB_LLM_GPU`, `COLAB_LLM_DTYPE`,
`COLAB_LLM_PREFILL_CHUNK_SIZE`, `COLAB_LLM_CONTEXT_TOKENS`,
`COLAB_LLM_DECODE_SECONDS`. Notebook đặt các biến từ profile, token chỉ qua getpass.

1. Mở notebook trong Colab; chọn runtime GPU khớp HOST_GPU (L4/A100). Chuẩn bị token host riêng,
   ngẫu nhiên ít nhất 32 ký tự không whitespace; không dùng API key DeepSeek.
   Nhập ở hộp `getpass` của **một cell token duy nhất**, không ghi token trong
   source/output hoặc gửi trong chat. Không còn cell `userdata.get()` ghi đè.
2. Upload `colab-qwen-source.zip` vào `/content` bằng bảng Files của Colab,
   rồi chạy cell đọc/giải nén ZIP, cài dependency và preflight CUDA/GPU/BF16.
   Nếu GPU khác hoặc cài/import lỗi, dừng để kiểm tra, không fallback tự động.
3. Chạy cell token và start. Host tải weights **vào Colab**, chỉ bind
   `127.0.0.1:8010`. Start kiểm host còn sống/cổng bận trước khi nạp weights;
   stdout/stderr unbuffered ghi vào log riêng `host_log_path` trong thư mục source.
   Không tạo host thứ hai; đổi token/cài lại source khi host sống cũng bị chặn.
4. Cell readiness chờ tối đa 900s (mỗi probe có timeout 5s), kiểm process exit
   và authenticated `/health` đúng model/revision. Chỉ retry GET khi transport/
   timeout hoặc HTTP 503; auth/endpoint/JSON/revision lỗi dừng để kiểm tra.
   Timeout không kill/restart host đang tải; chạy lại readiness sau khi kiểm log,
   không chạy start lần hai nếu process còn sống.
5. Chạy JSON smoke trong notebook; smoke kiểm lại health trước **một** inference.
   smoke chỉ chứng minh một inference hợp JSON, không phải legal correctness.
6. Ghi `/health` capabilities: model/tokenizer revision, template hash, engine,
   Torch, GPU/free-total VRAM, dtype/context. Sau pilot ghi dependency lock thực tế
   và peak VRAM/warm-cold timings, không ghi token hoặc nội dung nhạy cảm.

**Run all:** sau khi ZIP đã có, notebook đi tới smoke rồi **giữ host chạy**.
Cell cuối mặc định `STOP_HOST = False`; chỉ đổi thành `True` và chạy riêng cell
đó khi muốn dừng. Chạy lại cả notebook khi host sống bị chặn ở bước source để
không thay source/dependencies/token của phiên đang phục vụ.

Nếu startup lỗi, đọc `host.poll()` (`None` = còn chạy, số = đã thoát) và mở file
`host_log_path` trong bảng Files. Mỗi start có log khác nhau, không ghi đè log cũ.
Không dùng lỗi transport phía client để tự kết luận OOM/sai key hoặc giảm context.
Không gửi credential/log chứa token lên chat. Nếu process đã thoát, sửa nguyên
nhân theo log rồi start lại; nếu kernel mất biến `host` nhưng cổng còn bận, kiểm
tra hoặc restart runtime, không tự kill process không thuộc notebook.

Host start tương đương (notebook đã gọi lệnh, không cần chạy lại):

```text
python -m uvicorn apps.llm_host.main:create_app --factory --host 127.0.0.1 --port 8010 --no-access-log
```

## 3. Kết nối HTTPS ngrok cho phiên demo tương tác — T79H3

Người thực hiện đã có ngrok; chọn [ADR-0046](../../decisions/0046-colab-interactive-demo-https.md)
cho phiên demo tương tác có người giám sát. API tunnel default-off; working notebook hiện giữ cờ True của phiên người dùng.
Gói Pro không tự bảo đảm hosting 24/7 hoặc cho phép mọi hình thức remote access.
Kiểm điều kiện phiên/tài khoản trước khi bật; nếu không phù hợp thì không bật,
chọn notebook-driven experiment/GPU host khác có duyệt. Không keep-alive hoặc
lách giới hạn runtime. Các cờ xác nhận là thao tác của người thực hiện, không phải
chứng minh Google cho phép mọi tunnel.
[Colab FAQ](https://research.google.com/colaboratory/faq.html).

### Trình tự kích hoạt

1. Upload **notebook đã sửa** và ZIP mới T79H6 (đường dẫn ở đầu tài liệu).
   Dừng host cũ trước khi thay source; chỉ nạp một model. Chạy tới readiness và
   `JSON smoke PASS` **trong phiên hiện tại**; output cũ không đủ. Model cache
   Colab vẫn giữ, không tải weights về máy local.
2. Vào [ngrok Traffic Inspector](https://dashboard.ngrok.com/traffic-inspector),
   tắt capture/inspection lưu header/body. Không bật replay inference; nếu không
   xác nhận tắt được thì không tiếp tục. SDK không kiểm tài khoản thay bạn.
3. Đọc phần policy/privacy trong notebook rồi đổi **ba cờ** ở cell “Kết nối HTTPS”:

   ```python
   ENABLE_DEMO_HTTPS = True
   CONFIRM_COLAB_POLICY_AND_PRIVACY = True
   CONFIRM_TRAFFIC_CAPTURE_DISABLED = True
   ```

4. Chạy riêng cell đó. Cell cài **ngrok SDK 1.7.0** từ wheel Linux x86_64 pin hash,
   `--no-deps --only-binary=:all: --require-hashes`; không đổi Torch/CUDA hoặc uv.
   Nhập **authtoken ngrok** từ dashboard vào hộp kín. Authtoken này tạo tunnel,
   **khác token host** đã nhập trước đó; không dán vào source/chat. Source ZIP chỉ
   thêm một module lifecycle và dependency file, không chứa ngrok binary/weights.
5. Cell chỉ GET health: local READY → tạo listener HTTPS → thiếu bearer bị 401 →
   authenticated READY đúng Qwen/revision. Không inference thêm. Sau PASS in
   `REMOTE_LLM_BASE_URL=https://…/v1`; URL không phải secret nhưng không chia sẻ
   public. Module forward cố định tới loopback 8010, không expose frontend/API 8000.
6. Tự cập nhật cấu hình private trên máy local như dưới rồi **restart backend**.
   Không đưa biến `REMOTE_LLM_*` vào `NEXT_PUBLIC_*`/browser; frontend chỉ gọi API
   local. Sau đó chạy provider smoke và hai terminal API/web ở mục 4.

ngrok terminate TLS tại gateway, nên prompt/evidence/header đi qua bên thứ ba;
**không phải mã hóa end-to-end đến Qwen**. Tắt capture không chứng minh provider
không quan sát/lưu metadata. Chỉ dùng câu hỏi giả định/không nhạy cảm trong demo;
nếu credential đã capture/lộ thì thu hồi/đổi token. Code không ghi secret ra log,
nhưng không bảo đảm thay cho chính sách ngrok/Colab.
[ngrok SDK](https://ngrok.github.io/ngrok-python/),
[Traffic Inspector](https://github.com/ngrok/ngrok-docs/blob/main/share-localhost/inspection.mdx).

Trong cấu hình PRIVATE của máy local (người dùng tự nhập; không commit):

```dotenv
WORKFLOW_LLM_PROVIDER=QWEN_REMOTE
REMOTE_LLM_BASE_URL=https://YOUR_NGROK_HOST/v1
REMOTE_LLM_MODEL=Qwen/Qwen3.5-4B
REMOTE_LLM_TOKEN=YOUR_PRIVATE_COLAB_TOKEN
REMOTE_LLM_DEEP_THINKING=0
REMOTE_LLM_TIMEOUT_SECONDS=240
```

Giữ `DEEPSEEK_*` cho xây dữ liệu/judge. Token Colab là token tự quản, **không phải
API key DeepSeek**. Thiếu remote config không tự dùng key vendor. HTTP chỉ dành
loopback test với `REMOTE_LLM_ALLOW_LOOPBACK=1`, không bật cho endpoint bên ngoài.
Role budgets override qua `REMOTE_LLM_DECISION_MAX_TOKENS`, `FAST_MAX_TOKENS`,
`DEEP_MAX_TOKENS`, `PLANNER_MAX_TOKENS` (đều có prefix `REMOTE_LLM_`).

## 4. Smoke và chạy web sau khi endpoint đã sẵn sàng

```powershell
uv run edu-law-rag workflow-provider-smoke --confirm-live-api
uv run edu-law-rag workflow-route-dev-report --confirm-18-live-calls --output tmp/colab-router-dev-20261002.json
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

CLI smoke probe trước một inference; tên flag `--confirm-live-api` được giữ nhưng
đích là host Qwen, không vendor. Route report dùng bộ development, không gold;
`--output` phải là JSON mới trong `tmp/` hoặc `data/reports/`, không ghi đè report cũ.
Chỉ chạy các lệnh live khi người thực hiện sẵn sàng dùng phiên GPU thật.

Terminal thứ hai:

```powershell
cd apps/web
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`. Lệnh API/web **không đổi**. Backend health
`CONFIGURED` chỉ nói runtime/config hợp lệ, không chứng minh Colab đang sống;
dùng authenticated probe/smoke để kiểm remote. `.env` chưa được agent đọc/sửa.

## Lỗi và vận hành

- T79H2 sửa trường hợp JSON đúng bị từ chối vì đuôi `<|im_end|>`. Ở revision
  đang pin, [tokenizer](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer_config.json)
  dùng chat EOS `<|im_end|>` (248046), còn [model text config](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/config.json)
  dùng `<|endoftext|>` (248044). Backend lấy union EOS từ metadata runtime, truyền
  vào `generate` và kiểm stop bằng cùng tập; chỉ loại terminal token trước decode.
  Không hardcode token ID trong runtime, không replace token trong JSON string,
  không đổi parser để chấp nhận Markdown/prose/JSON hỏng. Thinking delimiter giữ
  nguyên tới bước kiểm final; hết output/decode timeout vẫn không thành success.
- Auth/schema/body/busy/context/OOM/decode-timeout có error code ở host. Client
  chuyển HTTP/transport/output lỗi sang provider exceptions; API trả lỗi dịch vụ,
  không biến lỗi đó thành kết luận thiếu căn cứ. Không trả raw error body ra UI.
  T79H4 phân biệt 422/CONTEXT_LIMIT thành PROVIDER_CONTEXT_LIMIT; không tự retry
  generation hoặc giảm evidence/output. Chỉ nhận bounded envelope mã xác định.
- `finish_reason=length`, JSON sai hoặc thinking chưa kết thúc không được nhận
  như answer hoàn chỉnh. Schema/citation/semantic/arithmetic gates vẫn chạy local.
- JSON response mode của host là **validation**, chưa grammar-constrained decoding.
  Không hứa model luôn sinh đúng schema; bounded repair và fail-closed vẫn cần thiết.
- Không retry sau timeout tự động: server có thể còn chạy. Decode deadline là
  cooperative, không interrupt ngay một GPU prefill đang thực thi. Request ID chỉ
  để correlation, **chưa phải idempotency/dedup**. Tổng workflow deadline,
  cancellation/dedup và recovery integration còn T79F.
- Colab disconnect/restart: dừng gửi yêu cầu, restart host, probe lại; endpoint/token
  đổi thì cập nhật private config và restart local API. Không fallback DeepSeek.
- Đóng riêng HTTPS: `CLOSE_DEMO_HTTPS=True`, chạy riêng cell close; model vẫn resident.
  Kết thúc toàn phiên: đặt `STOP_HOST = True`, chạy riêng cell stop; cell đóng
  listener sở hữu **trước** host/token. Nếu đóng tunnel lỗi, giữ owner và host/token,
  không tự tạo thêm hoặc disconnect tất cả ngrok. Kiểm dashboard/restart runtime
  và thu hồi token nếu không xác nhận được closure. Nếu chờ dừng host hết 30s, giữ
  token để kiểm tra, không force-kill hoặc xóa credential khi host có thể còn sống.
  Notebook không xóa model/data tự động và không có keep-alive lách runtime limit.

Rollback phải là thao tác có chủ đích: dừng API, thử snapshot trước T79 trong
clone/worktree riêng và khôi phục private config tương ứng. Bật lại DeepSeek
query-time cần người thực hiện duyệt riêng; không phải fallback tự động.
Corpus/index không được sửa trong migration nên không cần rollback dữ liệu.

### Lịch sử hotfix T79H2 — dùng gói T79H6 ở mục 1 cho phiên mới

1. Dừng host cũ bằng cell stop; chờ process thoát trước khi thay source. Không
   nạp model thêm trong notebook kernel để debug; host chạy Python process mới.
2. Upload **ZIP hiện hành trong `tmp/t79h6/`**, cùng basename `colab-qwen-source.zip`,
   vào `/content/colab-qwen-source.zip` thay ZIP cũ. Upload/mở lại notebook local
   đã sửa nếu muốn dùng orchestration cập nhật; Colab không tự đồng bộ file local.
3. Chạy source ZIP → dependency/preflight → token → start → readiness → JSON smoke.
   Không có thay đổi Torch/CUDA/Transformers/model weights trong hotfix này.
   Cell HTTP diagnostic được giữ nhưng mặc định `RUN_JSON_DIAGNOSTIC = False`;
   khi bật True/chạy riêng sẽ gửi thêm một smoke. Stop mặc định `False`.
4. Chỉ coi smoke đạt khi output **lần chạy mới** có `JSON smoke PASS`. Notebook
   giữ các output chẩn đoán do người thực hiện lưu; output cũ không chứng minh
   hotfix hiện tại đã chạy. Model cache không bị xóa, không cần tải weights về máy local.

Root cause có bằng chứng live do người thực hiện cung cấp: process mới import
Qwen thành công; raw smoke non-thinking là `{"ok":true}<|im_end|>\n` và parser
trả `INVALID_FINAL_JSON`. Sau đó người thực hiện báo notebook chạy hết thành công;
ghi nhận JSON smoke theo báo cáo, không phải phép đo độc lập legal/full-flow.

## Verification và việc còn mở

Offline suite kiểm transport/factory/host, tokenizer contract, prompt/planner,
hai nhánh qua mock và API/SSE regression. Lệnh:

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/serving/test_colab_notebook.py -q --basetemp=tmp/t79h1-notebook -p no:cacheprovider
uv run --locked --offline pytest packages/rag_engine/tests/serving/test_qwen_generation.py -q --basetemp=tmp/t79h2-generation -p no:cacheprovider
uv run --locked --offline pytest -q --basetemp=tmp/t79-full-final -p no:cacheprovider
uv run --locked --offline ruff check packages apps/api apps/llm_host
uv run --locked --offline mypy --python-version 3.12 packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src apps/llm_host
```

Snapshot 02/10/2026 sau review host: **798 pytest PASS** (80,04s), một Starlette/httpx deprecation warning;
Ruff PASS; strict mypy Python 3.12 PASS **157 source file**. Notebook JSON/cell
syntax được kiểm tra riêng, chưa chạy cell tải weights hoặc inference thật.
Source ZIP đã audit allowlist: 12 file, 43.347 byte giải nén; import host/client
trong subprocess Python `-I -S` chỉ thêm source ZIP và third-party dependencies
PASS, không import root initializer/retrieval của checkout local. Đây là kiểm
đóng gói code, không thay kiểm cài dependency hoặc CUDA/Transformers trên Colab.
Không có model weights, vendor call hay live legal evaluation trong test offline.

T79H1 (02/10/2026) cập nhật **notebook orchestration**, không đổi host source hoặc
ZIP: RED 20 failure trước fix; 28 notebook tests PASS sau fix, gồm fake Run all từ
token → start → readiness → smoke → stop mặc định. Full suite bản cuối **826 PASS**
(75,11s, một dependency warning), Ruff cả notebook/packages/apps PASS, notebook
format/JSON/Python syntax/clean outputs PASS; mypy 157 source file PASS.
Output trước sửa lưu tại `tmp/t79h1-notebook-backup/colab-llm-host-before-fix.ipynb`
(ignored), không bị coi là kết quả runtime hiện tại. **Upload lại notebook đã sửa
lên Colab web**; bản trên Colab không tự thay bằng file local. Nếu session cũ còn
host chạy, dừng host cũ hoặc kiểm tra/restart runtime trước khi chạy phiên mới.
Startup/model loading và inference trên GPU thật vẫn phải do pilot xác minh.

T79H2: RED 7 failure trước EOS fix; 20 generation tests và 2 diagnostic tests
PASS; focused serving/providers/workflow 302 PASS; full **848 PASS** (98,43s,
một Starlette/httpx warning), Ruff/format PASS, mypy 157 source file PASS.
Mutation đảo guard chat EOS bị 3 tests bắt; đã khôi phục byte nguồn. ZIP mới
kiểm allowlist/12 file/source-byte equality/Python syntax PASS. Không có inference
GPU, vendor call hoặc legal evaluation trong verification này.

Activation chưa đạt: cài sạch/pin transitive dependencies, GPU/VRAM/context,
transport/policy, restart/recovery, total workflow deadline và paired development
fixed-evidence/full flow. Chốt quality/latency thresholds trước khi đo; judge
DeepSeek ở job riêng có opt-in, không tự đánh giá Qwen như human-approved gold.
Không thay source/index/gold hoặc đóng QLoRA/T78G/H trong task này.

### T79H3 — kết quả implementation/offline (02/10/2026)

Tests module connection RED ở bước chưa có module; notebook RED 7 failure trước
wiring. Full bản cuối **890 pytest PASS** (93,15s; một Starlette/httpx warning đã có),
Ruff packages/apps/notebook + format PASS; strict mypy Python 3.12 PASS 158 source
file. Mutation đảo anonymous-auth guard bị 13 tests bắt, đã khôi phục nguồn.
ZIP 14 file/52.714 byte đúng allowlist và byte source, không chứa secret/model.
Import 12 Python file của ZIP trong subprocess isolated PASS, không import
Torch/ngrok; 2 file còn lại là dependency requirements. Review thêm cờ smoke cũ:
RED 2 tests → reset khi start/readiness, phiên mới phải smoke lại trước HTTPS.
Không mở ngrok, gọi GPU/vendor hoặc gửi question thật trong verification này.

Dependency ngrok 1.7.0 là SDK chính thức, license MIT OR Apache-2.0; PyPI khai báo
Python >=3.12, không `Requires-Dist`. Wheel Linux x86_64 pin SHA trong requirement;
OSV package query không trả advisory tại thời điểm kiểm tra, **không phải audit
đầy đủ Rust/transitive hoặc bảo đảm không có lỗ hổng**. SDK/network/account quota
và policy/capture thật cần kiểm trên Colab; không gọi offline test là live parity.

Transport có code default-off; **chưa có URL/token Colab để verify từ máy local**.
Người thực hiện chạy activation mục 3–4, thử cả Hybrid/Hierarchy rồi ghi model,
revision, source ZIP hash, latency/errors; không ghi credential. Gate T79F/G/H
về total deadline/recovery/quality/latency vẫn mở, không báo migration hoàn tất.

Nguồn kỹ thuật: [Qwen model card](https://huggingface.co/Qwen/Qwen3.5-4B),
[Transformers Qwen3.5](https://huggingface.co/docs/transformers/model_doc/qwen3_5),
[tokenizer v5.18.0 source](https://github.com/huggingface/transformers/blob/v5.18.0/src/transformers/tokenization_utils_base.py).
