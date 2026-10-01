# ADR-0031: Trở lại FPT API cho query-time

Ngày: 23/09/2026. Trạng thái: được người thực hiện chọn; thay thế phần query-time của ADR-0030.

## Bối cảnh

Người thực hiện không tiếp tục chạy Qwen3 Legal 4B Q4_K_M trên RTX 2050 4 GB vì giới hạn VRAM và dung lượng local. Ba baseline cũng cần cùng answer LLM qua API để việc vận hành nhất quán.

## Quyết định

- Clarification, Routing, General LLM, grounded generator, semantic verifier và repair của Adaptive workflow dùng `FptOpenAIChatClient` với `DeepSeek-V4-Flash`, `temperature=0`. `FPT_LLM_API_KEY`, `FPT_LLM_BASE_URL` và `FPT_WORKFLOW_LLM_MODEL` (hoặc `FPT_LLM_MODEL`) phải hợp lệ trước khi runtime sẵn sàng. Không fallback sang local.
- Standard, Hybrid và Graph baseline dùng cùng FPT answer-provider setting; cấu hình `ANSWER_LLM_PROVIDER=llama_cpp` cũ bị từ chối. Graph extraction FPT vẫn là đường độc lập. LLM-as-a-judge tiếp tục giữ cấu hình riêng và `temperature=0`.
- Giữ prompt query-time tiếng Việt, Tree v1.1, Graph/mapping v4.2, retrieval, response schema và citation verifier. QLoRA theo ADR-0020 vẫn là nhánh thí nghiệm offline, không phải runtime demo.
- Artifact model Qwen3/llama.cpp đã tải trong cache được xóa sau khi xác minh migration. Không xóa embedding cache, nguồn corpus hoặc checkpoint của nhánh khác.

## Hệ quả

Không cần llama-server và không chiếm VRAM cho answer LLM; query-time phụ thuộc FPT API, key, mạng và quota. Smoke live chỉ kiểm tra đường gọi/schema, không chứng minh chất lượng benchmark. ADR-0030 được giữ làm lịch sử, không còn là cấu hình vận hành hiện hành.
