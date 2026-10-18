> HISTORICAL / RETIRED 2026-10-03. Không còn áp dụng; xem [archive README](README.md).

# Rà soát host Qwen Colab/ngrok — 02/10/2026

## Kết quả

T79H5 sửa profile FP16, prefill có cache, timeout và source bundle/notebook.
Giữ code đang có và các edit chưa commit. Không đọc `.env`, tải answer weights
local, gọi vendor, mở ngrok hoặc đổi corpus/index/RAG/QLoRA. Gate Colab thật còn mở.
Không có traceback Colab mới trong lượt này; kết luận là lỗi/rủi ro đã chứng minh
từ code và test, không quy mọi lỗi live cũ thành OOM hoặc lỗi ngrok.

## Các điểm đã rà soát

`apps/llm_host/main.py`; toàn bộ `serving/{qwen,app,contracts,demo_connection}.py`;
`providers/{remote,query_factory,workflow,chat,telemetry}.py`; notebook và hai
requirement host/transport; runtime/CLI, router/clarification/generation/verifier/
repair và error mapping API; tests providers/serving/workflow; source ZIP hiện tại,
ADR-0045–0047, Intent, Spec, Status và acceptance T79. `.env` không thuộc audit.

| Vấn đề | Bằng chứng | Sửa |
| --- | --- | --- |
| Yêu cầu FP16 nhưng chạy BF16 | Loader `torch.bfloat16`, notebook BF16 assert, health hardcode | FP16 default; BF16 explicit; GPU L4/A100 explicit |
| Context 262144 chỉ là trần logic | Prompt nguyên khối; DeltaNet reference upcast nhiều tensor FP32 | Prefill bounded, cache incremental, SDPA; không bỏ token |
| Generic chunk không hợp Qwen position IDs | Transformers 5.18 cắt 2D, Qwen chuẩn bị 3D | Forward prefix từng khối, giữ token cuối cho generate |
| Client timeout cạnh tranh host deadline | Cả hai 180s, queue còn có thể chờ 15s | Read timeout 240s, factory nhận override trước tạo clients |
| Không có attention mask explicit | Pad của Qwen có thể là EOS, generate không suy padding chắc chắn | Mask toàn 1 cho một prompt không padding |
| Gói upload dễ lỗi thời | Hash T79H2 trong notebook; working tree khác HEAD | CLI deterministic allowlist + manifest; notebook verify trước extract |
| Kernel có thể giữ client/module cũ | Python imports cache sau thay file | Yêu cầu restart kernel trước source update |

Lỗi EOS/strict JSON và CONTEXT_LIMIT đã được sửa trong working tree trước lượt
audit này: giữ fix, bổ sung regression và đóng gói source hiện tại. Không gán các
lỗi đó cho ngrok hay tự giảm evidence khi không có trace mới.

## Plan và verification

[Plan T79H5](colab-host-audit-plan.md). Baseline 182 tests PASS.
RED profile 20 failure; RED missing prefill/bundle module; RED timeout 6 failure;
RED notebook tamper/stale hash 2 failure. GREEN focused 401 PASS.

Probe bổ sung dùng tiny random Qwen ConditionalGeneration hybrid linear/full
attention trên CPU với đúng Transformers 5.18.0, FP32/FP16: cached prefix ở chunk
1/4/8/16 cho cùng chuỗi greedy; prompt kế tiếp trên cùng model cũng PASS.
Artifact `tmp/t79h5/prefill-probe.json`; không phải GPU/4B/long-context quality.
Thư viện thử nằm trong `tmp/t79h5/transformers-probe`, không đổi uv/.venv local.

Full regression cuối **948 PASS** (88,90s, một dependency warning đã có);
Ruff/format PASS, strict mypy PASS 159 files. Source ZIP + manifest ở
`tmp/t79h5/colab-qwen-source.zip`, SHA-256
`4c666e9bf709da20f6631e05c6aeb242342ee030123774293acab46f9cbed454`.
14 source/config + internal manifest, source equality/syntax/isolated import và
notebook clean-output/syntax PASS. Notebook giao `tmp/t79h5/colab-llm-host.ipynb`.

## Còn phải đo trên Colab

- FP16 weights Qwen 4B, CUDA/Torch/driver, dependency freeze và GPU thực tế.
- Context tăng dần 8k/32k/64k/128k/gần native, prompt + toàn reserve không vượt
  262144. Kiểm OOM/timeout và JSON; text lặp không chứng minh khả năng hiểu 256K.
- Optional `causal_conv1d`/`flash-linear-attention` chưa pin/build theo CUDA; không
  cài tùy tiện wheel khác Torch. Reference fallback có thể chậm với prompt dài.
- Full workflow Hybrid/Hierarchy, bounded repair, latency, quality và restart.
  Tổng workflow deadline/cancellation/dedup còn T79F, không được coi đã giải quyết.

Nếu mục tiêu là thử full 256K, chọn A100 40GB rồi đo; đây là lựa chọn có thêm
VRAM, không phải kết quả xác nhận fit. L4 vẫn hỗ trợ profile FP16/native nhưng
khả năng chạy phụ thuộc input/output/activation/cache thực tế.
