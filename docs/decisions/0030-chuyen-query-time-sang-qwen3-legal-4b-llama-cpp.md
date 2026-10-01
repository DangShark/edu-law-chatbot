# ADR-0030: Chuyển query-time sang Qwen3 Legal 4B Q4_K_M qua llama.cpp

## Trạng thái

Được người thực hiện chọn ngày 21/09/2026. Quyết định này thay phần model
query-time của ADR-0024; không thay provider của Graph extraction, cấu hình
LLM-as-a-judge hay thí nghiệm QLoRA offline ADR-0020.

## Bối cảnh

Adaptive workflow đang gọi DeepSeek-V4-Flash qua FPT cho các node cần LLM.
Người thực hiện muốn chạy router và sinh câu trả lời hoàn toàn local trên RTX
2050 4 GB bằng `luanngo/Qwen3-4B-VietNamese-Legal-Chat`. Model card cho biết
checkpoint là Qwen3 4B đã fine-tune cho suy luận pháp lý tiếng Việt và không có
thinking mode. llama.cpp chỉ nạp model GGUF, cung cấp endpoint
`/v1/chat/completions`, chat template và chế độ JSON có ràng buộc.

## Quyết định

1. Dùng checkpoint Hugging Face revision
   `a3f03d36ff333fc59407b196fc3b43bf1daf5ac7`, chuyển sang GGUF BF16 rồi lượng
   tử `Q4_K_M`. Runtime llama.cpp ghim tag `b11065`; binary, source chuyển đổi,
   checkpoint và GGUF nằm trong `data/model_cache/` đã Git-ignore.
2. `providers/llama_cpp.py` là adapter query-time. Nó chỉ chấp nhận loopback
   HTTP `/v1`, alias model cố định, `temperature=0`, seed cố định, không API key,
   không fallback sang FPT. Request dùng `response_format=json_object`. Không
   gửi `enable_thinking=false` hoặc `reasoning_effort=none`: chat template của
   checkpoint diễn giải cấu hình này bằng cách chèn cặp `<think></think>` rỗng,
   xung đột với grammar JSON của llama.cpp. Server để reasoning `auto`; grammar
   JSON và checkpoint non-thinking kiểm soát output.
3. Clarification, Routing, General, grounded generator và semantic verifier dùng
   cùng backend local. Adapter FPT trong `providers/chat.py` tiếp tục phục vụ
   Graph extraction; judge evaluation vẫn giữ cấu hình riêng cho tới quyết định
   khác.
4. Mọi chỉ dẫn tự nhiên gửi tới LLM query-time dùng tiếng Việt. Tên trường JSON
   và enum tiếng Anh được giữ vì là contract kỹ thuật đã có test/API consumer.
5. Launcher mặc định bind `127.0.0.1:8080`, context 16.384, output tối đa 2.048,
   một slot, Flash Attention, KV cache Q8 và reasoning `auto`. GPU layers dùng `auto`; nếu thiếu
   VRAM, giảm số layer để phần còn lại chạy CPU thay vì đổi model hay RAG.
6. Tree v1.1, Graph/mapping v4.2, Standard/Hierarchical retriever, response union,
   citation verifier và one-repair policy không đổi. Không dùng held-out gold để
   chọn model, lượng tử hoặc prompt.

## Hệ quả

Workflow không còn phụ thuộc API/key FPT ở query-time và tránh độ trễ gateway,
nhưng tốc độ/chất lượng phụ thuộc phần cứng local. Q4_K_M tiết kiệm bộ nhớ và có
thể giảm chất lượng so với BF16; một smoke đúng schema không chứng minh độ đúng
pháp lý hoặc chất lượng benchmark. Context 16.384 đã nạp được trên RTX 2050 4 GB
với GGUF hiện tại; giảm GPU layers làm tăng độ trễ nhưng không đổi contract. Server và API
chỉ dùng loopback vì demo chưa có authentication/rate limiting.

Nguồn kỹ thuật: [model card](https://huggingface.co/luanngo/Qwen3-4B-VietNamese-Legal-Chat),
[llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md),
[GGUF và chuyển đổi](https://github.com/ggml-org/llama.cpp/blob/master/docs/models.md),
[quantization](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md).
