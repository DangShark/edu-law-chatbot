# ADR-0048 — Qwen FP16, bounded prefill và source bundle có manifest

> Phần hosting/vận hành đã được ADR-0050 supersede ngày 03/10/2026.
> Bản ghi dưới đây là lịch sử; xem [quyết định hiện hành](0050-retire-colab-host-before-modal.md).

Ngày: 02/10/2026. ACCEPTED theo yêu cầu audit/sửa code của người thực hiện.
Tiếp nối ADR-0045/0047; supersede default BF16, không thay engine/checkpoint/RAG.

## Quyết định

- Default FP16 (`float16`), context native 262144; BF16 chỉ khi chọn rõ và GPU
  hỗ trợ. Profile GPU L4 mặc định; A100 được người thực hiện cho phép trong lượt
  audit này, phải chọn `COLAB_LLM_GPU=A100` trước start, không tự fallback.
- Giữ Transformers 5.18.0 và revision checkpoint/tokenizer đã pin. SDPA được chọn
  rõ. Prefill đầu vào theo khối 2048, chuyển cache qua từng khối, chừa token cuối
  cho `generate`; không cắt prompt/output hoặc thay decoding temperature=0.
- Không dùng generic `generate(prefill_chunk_size=...)` ở bản pin: code generic
  cắt `position_ids[:, start:end]`, còn Qwen ConditionalGeneration chuẩn bị shape
  `[4,batch,sequence]`. Forward từng khối để model suy vị trí từ cache.
- Client read timeout default 240s, host deadline 180s; override rõ qua
  `REMOTE_LLM_TIMEOUT_SECONDS`, `COLAB_LLM_DECODE_SECONDS`. Không retry inference.
- API/CLI source bundle đọc allowlist working tree, ZIP xác định, manifest hash
  từng file trong ZIP và sidecar hash ZIP. Notebook kiểm trước extraction, ghi
  hash của phiên hiện tại, chặn thay source khi module cũ còn cache.

## Verification và giới hạn

Mock/offline tests kiểm profile/token/cache/deadline/transport/package. Probe
random tiny Qwen trên CPU, đúng Transformers 5.18.0 + Torch 2.14.0, so greedy
unchunked/cached với chunk 1/4/8/16 ở FP32/FP16 và prompt mới trên model resident:
PASS. Không phải weights Qwen 4B, CUDA hoặc benchmark chất lượng pháp lý.

Chưa đo full 256K VRAM/latency hoặc numerical stability FP16 trên L4/A100.
Optional DeltaNet/conv CUDA kernels chưa được build/pin; reference PyTorch vẫn
đúng nhưng chậm và cần live profiling. Giữ gates activation/quality của T79;
không coi context khai báo là cam kết mọi prompt 256K chạy được.

Nguồn: [Transformers 5.18 Qwen model](https://github.com/huggingface/transformers/blob/v5.18.0/src/transformers/models/qwen3_5/modeling_qwen3_5.py),
[GenerationMixin 5.18](https://github.com/huggingface/transformers/blob/v5.18.0/src/transformers/generation/utils.py),
[model card Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B).
