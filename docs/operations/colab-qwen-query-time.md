# Qwen query-time trên Colab — triển khai và gate activation T79

Ngày: 02/10/2026. **Code/offline verified; chưa có phiên L4 hoặc endpoint live.**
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
| Host | Transformers 5.18.0, CUDA L4/BF16, một checkpoint resident, text-only |
| Decoding | Greedy, `do_sample=False`, `num_beams=1`, temperature=0 |
| Thinking | Mặc định tắt mọi role; deep profile chỉ bật opt-in để ablation |
| Output reserve | Decision/planner 1.024; fast 8.192; deep 16.384 token |
| Host context | Khởi điểm 32.768 token, gồm toàn template và output reserve |
| Queue/timeout | Một active + tối đa hai chờ; lock wait 15s, decode deadline 180s |
| Transport | Client connect 10s/read 180s, probe 5s; không redirect/retry generation |

32k là budget cấu hình, **không phải chứng minh fit L4**, cũng không phải native
context của model. Không bật YaRN/1M/4-bit/offload tự động. Nếu OOM thì restart
và chọn profile được kiểm chứng; không âm thầm cắt điều khoản để tiếp tục.
`configs/llm/colab-requirements.txt` pin dependency trực tiếp; full transitive lock,
CUDA/Torch có sẵn và cài sạch Colab còn cần ghi lại sau pilot. Không đổi uv local.

## 1. Chuẩn bị source ZIP ở máy local

Notebook: [colab-llm-host.ipynb](../../notebooks/colab-llm-host.ipynb).
ZIP chỉ chứa code host/client và dependency file, không chứa dữ liệu hay secret.
Sau khi các file T79 đã được commit, tại root repository:

```powershell
New-Item -ItemType Directory -Force -Path tmp | Out-Null
git archive --format=zip --output=tmp/colab-qwen-source.zip HEAD packages/rag_engine/src/edu_law_rag/providers packages/rag_engine/src/edu_law_rag/serving apps/llm_host configs/llm
git rev-parse HEAD
Get-FileHash tmp/colab-qwen-source.zip -Algorithm SHA256
```

Ghi commit/source ZIP hash vào biên bản phiên. Không upload cả checkout. Notebook
kiểm đường dẫn/symlink/allowlist và giới hạn kích thước trước giải nén source.

## 2. Khởi động trong Colab Pro/L4

1. Mở notebook trong Colab; chọn runtime GPU L4. Tạo Colab Secret
   `COLAB_LLM_TOKEN` bằng token ngẫu nhiên ít nhất 32 ký tự không whitespace,
   cấp notebook quyền đọc. Không gửi token trong chat hoặc lưu trong cell.
2. Chạy cell upload source ZIP, cài dependency riêng và preflight CUDA/L4/BF16.
   Nếu GPU khác hoặc cài/import lỗi, dừng để kiểm tra, không fallback tự động.
3. Chạy cell secrets và start. Host tải weights **vào Colab**, chỉ bind
   `127.0.0.1:8010`. Không chạy cell start hai lần. Chờ `Application startup complete`.
4. Chạy health/JSON smoke trong notebook. Health kiểm revision/readiness;
   smoke chỉ chứng minh một inference hợp JSON, không phải legal correctness.
5. Ghi `/health` capabilities: model/tokenizer revision, template hash, engine,
   Torch, GPU/free-total VRAM, dtype/context. Sau pilot ghi dependency lock thực tế
   và peak VRAM/warm-cold timings, không ghi token hoặc nội dung nhạy cảm.

Host start tương đương (notebook đã gọi lệnh, không cần chạy lại):

```text
python -m uvicorn apps.llm_host.main:create_app --factory --host 127.0.0.1 --port 8010 --no-access-log
```

## 3. Gate kết nối từ máy local — CHƯA HOÀN TẤT

Notebook **không tự mở tunnel/ngrok/proxy**. Cần xác nhận phương án kết nối cụ thể
phù hợp điều kiện Colab trước khi expose host. Gói Pro không tự bảo đảm hosting
24/7 hoặc cho phép mọi hình thức remote access. Nếu phương án không phù hợp,
dừng activation và chọn phương án nghiên cứu/host khác với người thực hiện.
[Colab FAQ](https://research.google.com/colaboratory/faq.html).

Transport được duyệt phải dùng HTTPS và forward `/health`, `/v1/chat/completions`
tới loopback host, giữ auth, body limit, không log Authorization hoặc prompt.
Chỉ backend biết URL/token; frontend vẫn gọi local API. Trong cấu hình PRIVATE
của máy local (người dùng tự nhập; không commit):

```dotenv
WORKFLOW_LLM_PROVIDER=QWEN_REMOTE
REMOTE_LLM_BASE_URL=https://YOUR_APPROVED_HOST/v1
REMOTE_LLM_MODEL=Qwen/Qwen3.5-4B
REMOTE_LLM_TOKEN=YOUR_PRIVATE_COLAB_TOKEN
REMOTE_LLM_DEEP_THINKING=0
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

- Auth/schema/body/busy/context/OOM/decode-timeout có error code ở host. Client
  chuyển HTTP/transport/output lỗi sang provider exceptions; API trả lỗi dịch vụ,
  không biến lỗi đó thành kết luận thiếu căn cứ. Không trả raw error body ra UI.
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
- Kết thúc phiên: chạy cell stop, thu hồi token và đóng transport đã được duyệt.
  Notebook không xóa model/data tự động và không có keep-alive lách runtime limit.

Rollback phải là thao tác có chủ đích: dừng API, thử snapshot trước T79 trong
clone/worktree riêng và khôi phục private config tương ứng. Bật lại DeepSeek
query-time cần người thực hiện duyệt riêng; không phải fallback tự động.
Corpus/index không được sửa trong migration nên không cần rollback dữ liệu.

## Verification và việc còn mở

Offline suite kiểm transport/factory/host, tokenizer contract, prompt/planner,
hai nhánh qua mock và API/SSE regression. Lệnh:

```powershell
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

Activation chưa đạt: cài sạch/pin transitive dependencies, GPU/VRAM/context,
transport/policy, restart/recovery, total workflow deadline và paired development
fixed-evidence/full flow. Chốt quality/latency thresholds trước khi đo; judge
DeepSeek ở job riêng có opt-in, không tự đánh giá Qwen như human-approved gold.
Không thay source/index/gold hoặc đóng QLoRA/T78G/H trong task này.

Nguồn kỹ thuật: [Qwen model card](https://huggingface.co/Qwen/Qwen3.5-4B),
[Transformers Qwen3.5](https://huggingface.co/docs/transformers/model_doc/qwen3_5),
[tokenizer v5.18.0 source](https://github.com/huggingface/transformers/blob/v5.18.0/src/transformers/tokenization_utils_base.py).
