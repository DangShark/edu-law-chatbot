# ADR-0045 — Qwen query-time trên Colab, DeepSeek offline

> Phần hosting/vận hành đã được ADR-0050 supersede ngày 03/10/2026.
> Bản ghi dưới đây là lịch sử; xem [quyết định hiện hành](0050-retire-colab-host-before-modal.md).

Ngày: 02/10/2026. **ACCEPTED cho contract và triển khai code** theo xác nhận của
người thực hiện. Activation live vẫn chờ phiên L4 và gate kết nối/đánh giá.

## Bối cảnh và quyết định

Người thực hiện chốt `Qwen/Qwen3.5-4B` trên Colab Pro/L4 cho toàn bộ LLM
trong lượt chat. **DeepSeek chính thức (`deepseek-flash`) giữ cho xây dữ liệu,
extraction/review và LLM-as-a-judge ở job offline**, không chạy trong lượt chat.
Không tự sửa baseline ngoài workspace này hoặc thay thí nghiệm QLoRA ADR-0020.

- Giữ local Adaptive: LLM router chọn Hybrid dense/BM25/RRF hoặc Hierarchy/BookRAG;
  không đổi corpus, Tree/Graph/Mapping, embedding AITeamVN hoặc citation gates.
- Remote client/factory riêng trong rag_engine, không biến client DeepSeek khóa
  host/model thành client đa host. Không fallback thương mại khi Colab tắt.
- Cùng checkpoint cho clarification/router/planner, generation, semantic verifier
  và bounded repair. GENERAL_LLM vẫn từ chối local ngoài phạm vi.
- Pin weights/tokenizer `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`.
  Pilot text-only: Transformers 5.18.0, BF16, một bản weights trên L4, concurrency=1.
  Dependency host tách khỏi uv local. Full transitive lock và cài sạch Colab chưa
  được xác minh; không gọi direct-version pins là môi trường đã tái lập trên GPU.
- Greedy `do_sample=False`, temperature=0 theo yêu cầu dự án. Mặc định non-thinking
  cho mọi role; deep thinking chỉ opt-in để ablation, không tự gửi high/max.
  Giữ fast/deep workflow và các quality gate, không coi tắt thinking là parity.
- Pilot context 32.768 token là **cấu hình ban đầu chưa profiling L4**, không phải
  giới hạn native hoặc cam kết fit. Host đếm toàn template + output reserve;
  vượt budget báo lỗi, không cắt evidence âm thầm hay hạ precision tự động.
- Loopback host có bearer auth/body/schema/queue bounds, không tools, không đọc
  path từ request. Output final phải JSON; thinking không trả UI/history.
  Auth/context/OOM/timeout là lỗi dịch vụ, không phải thiếu bằng chứng pháp lý.

## Phần supersede và phần giữ nguyên

ADR này supersede **query-time provider/profile** của ADR-0035/0037 và FPT planner
online của ADR-0042. Policy offline DeepSeek, selected evidence, routing ADR-0043/44,
verifier/repair và QLoRA vẫn giữ. Không xóa clients có consumer offline/lịch sử.

## Gate vận hành chưa đóng

Host/notebook/client đã có implementation và test mock; **chưa tải weights hoặc
chạy inference thật trên L4 trong phiên thực hiện này**. Chưa chọn/mở tunnel.
Theo [Colab FAQ](https://research.google.com/colaboratory/faq.html), gói trả phí
không đồng nghĩa quyền hosting 24/7 hay mọi hình thức remote access đều hợp lệ.
Cần xác minh phương án kết nối cụ thể trước khi mở endpoint bên ngoài.

Sau đó probe GPU/model, đo warm/cold, VRAM/context, fixed-evidence và full-flow
quality/latency với judge DeepSeek độc lập (opt-in). Chốt ngưỡng trước khi xem kết quả;
không tune gold. Workflow deadline/cancellation/in-flight dedup và restart recovery
còn gate T79F. Không automatic retry generation khi client timeout.

Contract: [Remote inference v1](../archive/colab/colab-remote-llm-inference-v1.md).
Vận hành: [runbook](../archive/colab/colab-qwen-query-time.md).
Nguồn: [Qwen model card](https://huggingface.co/Qwen/Qwen3.5-4B),
[Transformers Qwen3.5](https://huggingface.co/docs/transformers/model_doc/qwen3_5).
