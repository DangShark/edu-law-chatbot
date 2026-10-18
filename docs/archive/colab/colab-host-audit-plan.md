> HISTORICAL / RETIRED 2026-10-03. Không còn áp dụng; xem [archive README](README.md).

# T79H5/T79H6 — Rà soát host Qwen; BF16/native 256K (03/10/2026)

Thuộc T79B/C/H; người dùng yêu cầu audit, lập plan rồi triển khai. GPU hiện tại
L4 24 GB; người dùng cho phép chọn A100 40 GB. Không đọc/sửa `.env`, gọi vendor,
tải weights local hoặc đổi retrieval/corpus/QLoRA. Giữ các edit chưa commit.

## Cập nhật yêu cầu — ưu tiên BF16 (T79H6, 02/10/2026)

Người thực hiện đổi lựa chọn precision từ FP16 sang **BF16**. Profile đích:
`Qwen/Qwen3.5-4B` ở revision đã pin, `dtype=bfloat16`, context native **262144**
tính cả prompt và output reserve; GPU L4 24GB hoặc A100 40GB chọn rõ. Prefill
2048/cache/SDPA, greedy, non-thinking, ngrok và local Adaptive giữ như T79H5.

Config checkpoint pin ghi `text_config.dtype=bfloat16`. BF16 có dải số rộng hơn
FP16 nên phù hợp để ưu tiên thử với checkpoint này, nhưng không mặc định nhanh
hơn hoặc chính xác hơn trong mọi tác vụ. Cả hai là 16-bit: đổi sang BF16 không
tự giảm bộ nhớ weights/KV cache và không bảo đảm full 256K fit L4/A100.
Nguồn: [config checkpoint pin](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/config.json),
[PyTorch numerical range note](https://docs.pytorch.org/docs/stable/amp.html#gradient-scaling).

**Trạng thái 03/10/2026: CODE_AND_BUNDLE_OFFLINE_VERIFIED_AWAITING_COLAB_BF16_PILOT.**
Backend/app/notebook hiện mặc định BF16 theo ADR-0049; bộ upload mới ở `tmp/t79h6/`.
Bộ T79H5 và các kết quả FP16 bên dưới giữ nguyên làm lịch sử.

### Thứ tự triển khai

1. RED tests: default backend/app là `bfloat16`; notebook chọn BF16; GPU không
   hỗ trợ BF16 phải lỗi trước tải weights. Không tự fallback FP16/CPU/T4.
2. GREEN: chuyển default `QwenBackend`, app `COLAB_LLM_DTYPE` và notebook
   `HOST_DTYPE` sang BF16; kiểm `torch.cuda.is_bf16_supported()` trước loading.
   FP16 chỉ là override chủ động để so sánh/tương thích, không fallback tự động.
3. Đồng bộ Intent/Specification/ADR mới nối tiếp ADR-0048, runbook/README/status;
   giữ kết quả và hash artifact FP16 cũ như lịch sử, không ghi lại thành BF16.
4. Verify: focused/full pytest, Ruff/format, strict mypy như các lệnh dưới đây,
   dùng basetemp `tmp/t79h6-*`. Probe tiny random model BF16 cache/greedy riêng;
   tiny CPU test không thay verification Qwen 4B/CUDA.
5. Tạo notebook/ZIP/manifest **mới** ở `tmp/t79h6/`, kiểm byte/hash/syntax/import
   isolated; upload và restart Colab/kernel/local backend để nạp default mới.
6. Live: health phải báo `dtype=bfloat16`, đúng GPU/revision/context/chunk.
   JSON smoke rồi hai nhánh Hybrid/Hierarchy. Thử context tăng dần 8k/32k/64k/
   128k/gần native với đầy đủ output reserve; ghi VRAM/latency/NaN/Inf/OOM/JSON.
   A100 40GB là lựa chọn có thêm VRAM khi đo gần native, chưa phải cam kết fit.

Acceptance: BF16 default và preflight có regression tests, không đổi evidence/
reserve/precision âm thầm; gói mới đúng source; live gates chưa đạt giữ mở T79.

### Kết quả T79H6 — 03/10/2026

- RED: 7 failure / 19 PASS cho mặc định backend/app/health/GPU/notebook và BF16
  unsupported. GREEN profile 26 PASS; giữ test FP16 explicit không cần BF16 support.
- Focused serving/providers/workflow **407 PASS**. Full **953 PASS (89,76s)**;
  một Starlette/httpx deprecation warning đã có. Ruff lint PASS toàn scope,
  format 5 tệp code/notebook sửa PASS; strict mypy **159 source files PASS**.
  Format toàn repository báo 72 tệp không thuộc phần code sửa H6; không sửa lan
  sang các tệp đó. Danh sách và scope check ở `tmp/t79h6/format-verification.json`.
- Random tiny Qwen, Torch 2.14.0+cpu + Transformers 5.18.0: BF16 cached/greedy
  parity chunks 1/4/8/16, prompt kế tiếp trên model resident và full-forward
  finite logits PASS. Không tải checkpoint; không đại diện Qwen 4B/CUDA.
- ZIP 14 source/config + internal manifest, 12 Python files; working-tree
  equality/hash/syntax, isolated import không Torch/ngrok/retrieval PASS.
  SHA-256 `36c6f09f3d1718927ac84adfd4fb7e9f059c4ce8e404db9b6a9f4af1dc2a094f`.
  Notebook upload `tmp/t79h6/colab-llm-host.ipynb` khớp source, không output cũ.
- Chưa chạy Colab BF16/HTTPS/ngrok/full-flow/VRAM/latency/context dài. Không đóng
  live gates của T79. [Báo cáo](colab-bf16-implementation-20261003.md).

### Lệnh verification T79H6

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/serving packages/rag_engine/tests/providers packages/rag_engine/tests/workflow -q --basetemp=tmp/t79h6-focused-final -p no:cacheprovider
uv run --locked --offline pytest -q --basetemp=tmp/t79h6-full -p no:cacheprovider
uv run --locked --offline ruff check packages apps/api apps/llm_host notebooks/colab-llm-host.ipynb
uv run --locked --offline ruff format --check apps/llm_host/main.py packages/rag_engine/src/edu_law_rag/serving/qwen.py packages/rag_engine/tests/serving/test_qwen_profile.py packages/rag_engine/tests/serving/test_qwen_generation.py notebooks/colab-llm-host.ipynb
uv run --locked --offline mypy --python-version 3.12 --explicit-package-bases packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src apps/llm_host
```

## Bằng chứng và phạm vi sửa T79H5 — lịch sử FP16

1. Loader và notebook khóa BF16/L4, khác yêu cầu FP16. Thêm profile FP16 mặc
   định; BF16 chỉ khi chọn rõ; cho phép profile A100, không fallback GPU/dtype.
2. Host mở trần 262144 nhưng `generate` chưa chia prefill; Qwen DeltaNet fallback
   tạo nhiều tensor FP32 theo chiều dài đầu vào. Dùng bounded forward prefill
   với cache và SDPA của đúng Transformers 5.18.0; giữ nguyên prompt/reserve.
   Không dùng generic chunked generate: slice position IDs 2D không hợp Qwen 3D.
3. Notebook kiểm hash T79H2 cũ; ZIP đóng gói ad hoc, HEAD không chứa working tree.
   Tạo API/CLI đóng gói source allowlist và manifest từ working tree, kiểm source
   đã giải nén bằng manifest; thay diagnostic hash cũ bằng hash của gói đang dùng.
4. Client read timeout 180s bằng decode deadline 180s, chưa dành thời gian queue/
   network; factory chưa đọc override timeout. Thêm cấu hình timeout rõ, mặc định
   240s; không retry inference. Thêm attention mask explicit vì pad cũng là EOS.

## Thứ tự và acceptance

`plan -> task -> code -> test -> complete`:

- RED: reproduction profile/loading/generation, packaging/tamper và timeout.
- GREEN: sửa backend/app, client/factory và notebook orchestration; không nới
  JSON/EOS/citation/context gates. Đồng bộ intent/spec/ADR/runbook/layout.
- Verify: focused serving/providers/workflow; full pytest dưới `tmp/`; Ruff và
  strict mypy Python 3.12. ZIP equality/hash/syntax và namespace import isolated.
- Giao notebook + ZIP mới + hướng dẫn restart. Code/offline có thể hoàn tất;
  full 256K VRAM/latency/FP16 stability trên L4/A100 còn cần chạy Colab thật.

## Lệnh verification

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/serving packages/rag_engine/tests/providers packages/rag_engine/tests/workflow -q --basetemp=tmp/t79h5-focused -p no:cacheprovider
uv run --locked --offline pytest -q --basetemp=tmp/t79h5-full -p no:cacheprovider
uv run --locked --offline ruff check packages apps/api apps/llm_host notebooks/colab-llm-host.ipynb
uv run --locked --offline mypy --python-version 3.12 --explicit-package-bases packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src apps/llm_host
```

Baseline serving/providers: 182 PASS; chưa chạy GPU/network.

## Kết quả T79H5 — lịch sử FP16, trước yêu cầu BF16

Implementation/offline verification hoàn tất: focused 401 PASS; full **948 PASS**
(88,90s, một Starlette/httpx deprecation warning đã có); Ruff + format PASS;
strict mypy PASS 159 source files. Tiny random Qwen FP32/FP16 + Transformers 5.18
CPU cache/greedy parity PASS; không phải inference Qwen 4B trên GPU.

ZIP `tmp/t79h5/colab-qwen-source.zip`: 14 source/config + internal manifest;
12 Python files, equality/hash/syntax và isolated import PASS (không import
Torch/ngrok/retrieval). SHA-256
`4c666e9bf709da20f6631e05c6aeb242342ee030123774293acab46f9cbed454`.
Notebook giao `tmp/t79h5/colab-llm-host.ipynb`; clean outputs/syntax PASS,
giữ cờ ngrok True của working copy người dùng. Bản trước audit lưu trong tmp.

Chưa có phiên Colab/trace mới để xác minh FP16 full native. T79 live gates vẫn mở.
