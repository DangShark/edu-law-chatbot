> HISTORICAL / RETIRED 2026-10-03. Không còn áp dụng; xem [archive README](README.md).

# T79H6 — Chuyển host Qwen sang BF16, 03/10/2026

Trạng thái: **CODE_AND_BUNDLE_OFFLINE_VERIFIED_AWAITING_COLAB_BF16_PILOT**.
[ADR-0049](../../decisions/0049-qwen-bf16-default-and-explicit-fp16-override.md)
thay mặc định FP16 của ADR-0048 theo yêu cầu mới. Backend/app/notebook đồng bộ
`bfloat16`, GPU preflight trước tokenizer/weights; FP16 chỉ override chủ động.
Không thay retrieval, corpus, QLoRA, checkpoint, context/reserve hoặc ngrok gates.

## Bằng chứng

| Verification | Kết quả |
| --- | --- |
| RED defaults backend/app/health/A100/notebook, BF16 unsupported | 7 failure / 19 PASS |
| GREEN profile, gồm FP16 override và chạy cell preflight bằng fake GPU | 26 PASS |
| Serving/providers/workflow | 407 PASS |
| Full pytest | 953 PASS, 89,76s; một Starlette/httpx warning cũ |
| Ruff lint packages + apps/api + apps/llm_host + notebook | PASS |
| Ruff format 5 tệp code/notebook thay đổi | PASS; baseline 5 tệp này cũng PASS |
| Format toàn repo | 72 tệp ngoài code sửa H6 cần format, chưa xử lý |
| Strict mypy Python 3.12, explicit-package-bases | 159 source files PASS |
| Random tiny Qwen BF16 CPU, Transformers 5.18.0 + Torch 2.14.0+cpu | Cached greedy parity chunks 1/4/8/16, prompt kế tiếp và finite logits PASS |
| ZIP 14 source/config, 12 Python, internal/sidecar manifest | Equality/hash/syntax/import isolated PASS |
| Notebook | Clean outputs/syntax PASS, upload copy byte-equal với source |

CPU probe không tải weights Qwen 4B, không chạy CUDA và không đánh giá pháp lý.
Các thư viện probe cài riêng ở tmp, không đổi uv lock hoặc .venv. Reference
DeltaNet/conv PyTorch của Transformers chạy đúng ở probe; performance kernel
CUDA vẫn cần kiểm chứng trong phiên Colab thật.

## Bộ upload

- `tmp/t79h6/colab-llm-host.ipynb`
- `tmp/t79h6/colab-qwen-source.zip`
- `tmp/t79h6/colab-qwen-source.manifest.json` (để đối chiếu)

ZIP SHA-256: `36c6f09f3d1718927ac84adfd4fb7e9f059c4ce8e404db9b6a9f4af1dc2a094f`.
Notebook SHA-256: `043840cc1abdce0d1b3b4303f3fb03667b07e90a26d89875b6e21310c65e3a8e`.
Bộ T79H5 và các kết quả FP16 cũ giữ nguyên; trước sửa có snapshot ở
`tmp/t79h6/before/`. Artifact trong tmp không commit.

## Bước Colab còn lại

1. Stop tunnel/host cũ bằng notebook, upload notebook/ZIP H6 và restart runtime.
   ZIP phải ở `/content/colab-qwen-source.zip`.
2. Chọn GPU L4 hoặc A100 40GB, sửa `HOST_GPU` khớp GPU trước chạy preflight;
   giữ `HOST_DTYPE="bfloat16"`, prefill 2048 và context 262144.
3. Readiness: health báo BF16, đúng model/revision/GPU/context/prefill. JSON smoke
   của phiên mới PASS trước ngrok. Nhập token host và ngrok ở hộp kín, không gửi chat.
4. Kích hoạt ngrok như [runbook](colab-qwen-query-time.md), cập nhật URL/token
   private trên máy rồi restart backend; thử Hybrid/Hierarchy và câu lỗi trước đó.
5. Prompt context tăng dần 8k/32k/64k/128k/gần native; toàn bộ output reserve vẫn
   nằm trong 262144. Ghi VRAM, latency, numerical/JSON/OOM/deadline errors. Không
   tự giảm evidence/reserve/dtype; không retry inference. Full 256K fit chưa được đo.

T79F/G/H tổng deadline/cancellation, full-flow quality/latency và live activation
vẫn mở. Notebook/ZIP đúng không thay cho kết quả GPU hoặc chất lượng câu trả lời.
