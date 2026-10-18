# ADR-0049 — Qwen BF16 mặc định, FP16 là override chủ động

> Phần hosting/vận hành đã được ADR-0050 supersede ngày 03/10/2026.
> Bản ghi dưới đây là lịch sử; xem [quyết định hiện hành](0050-retire-colab-host-before-modal.md).

Ngày: 03/10/2026. ACCEPTED theo yêu cầu người thực hiện ưu tiên BF16 và triển khai T79H6.
Supersede precision mặc định của ADR-0048; giữ các quyết định còn lại của ADR đó.

## Quyết định

- Backend, app `COLAB_LLM_DTYPE` và notebook `HOST_DTYPE` mặc định `bfloat16`.
  Kiểm CUDA, GPU đúng profile L4/A100 và `torch.cuda.is_bf16_supported()` trước
  tải tokenizer/weights. Thiếu hỗ trợ BF16 dừng; không tự đổi precision hoặc GPU.
- `float16` vẫn là override người vận hành chọn rõ trước start để so sánh hoặc
  tương thích. Health báo dtype thực nạp; không coi kết quả FP16 là bằng chứng BF16.
- Giữ checkpoint/tokenizer revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`,
  Transformers 5.18.0, context native 262144 gồm prompt sau template + toàn bộ
  output reserve, bounded prefill 2048/cache/SDPA và greedy/non-thinking.
- L4 mặc định; A100 40GB chọn `HOST_GPU="A100"` trước preflight. BF16 không giảm
  dung lượng weights/KV so với FP16; không cam kết full 256K fit hoặc latency.
- Gói upload mới ở `tmp/t79h6/`; notebook/ZIP/manifest phải khớp working tree.
  Giữ bộ T79H5 và kết quả FP16 cũ nguyên trạng. Restart Colab/kernel/backend khi
  thay source, rồi kiểm health/JSON smoke trước mở ngrok của phiên mới.

## Verification và giới hạn

Regression tests chạy backend/app và cell notebook bằng fake GPU/dependency:
BF16 mặc định, unsupported BF16 dừng trước loading, FP16 override không đổi ngầm.
Probe random tiny Qwen BF16 trên CPU kiểm cached/chunked greedy parity và logits
hữu hạn; không đại diện weights Qwen 4B/CUDA hoặc chất lượng câu trả lời.

Colab BF16/live transport, Hybrid/Hierarchy, VRAM/latency/context tăng dần và
numerical stability cần chạy GPU thật; các gate này vẫn mở. Trạng thái và kết quả
verification cụ thể được ghi trong status/plan sau khi chạy.

Nguồn: [config checkpoint pin](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/config.json)
(`text_config.dtype=bfloat16`, `max_position_embeddings=262144`),
[PyTorch BF16 preflight](https://docs.pytorch.org/docs/2.14/generated/torch.cuda.is_bf16_supported.html).
