# Chạy Qwen3 Legal 4B Q4_K_M local bằng llama.cpp

> Lịch sử (ADR-0030), không còn dùng từ 23/09/2026. ADR-0031 từng chuyển workflow
> về FPT; ADR-0035 hiện thay bằng DeepSeek V4.1 Flash qua API chính thức. Các script
> và adapter local đã được gỡ; lệnh bên
> dưới chỉ ghi lại quy trình cũ, không chạy được trên cấu trúc repo hiện hành.

Đây là runbook cho query-time Adaptive workflow. Không dùng các lệnh này để
thay Graph/mapping, chạy QLoRA hay đổi LLM-as-a-judge.

## 1. Chuẩn bị binary và model

Yêu cầu: Windows x64, NVIDIA driver hoạt động, `git`, `uv`, `hf` và tối thiểu
khoảng 25 GB trống trong quá trình chuyển đổi. Từ thư mục gốc repo:

```powershell
& .\scripts\llama_cpp\prepare-qwen3-4b-q4km.ps1
```

Script tải binary llama.cpp CUDA 12.4 đã ghim, checkpoint revision đã ghim,
chuyển sang GGUF BF16 và tạo Q4_K_M. Nó không xóa checkpoint hay GGUF trung gian;
các file lớn nằm dưới `data/model_cache/` và không được commit. Chạy lại sẽ bỏ
qua bước có output hoàn chỉnh.

## 2. Khởi động llama-server

```powershell
& .\scripts\llama_cpp\start-workflow-server.ps1
```

Mặc định server chỉ nghe `127.0.0.1:8080`, dùng context 16.384, một slot, Flash
Attention, KV cache Q8, reasoning `auto` và tự chọn số GPU layer. Không ép
`enable_thinking=false` trong request vì chat template sẽ chèn một cặp
`<think></think>` rỗng trước output, xung đột với grammar JSON. Giữ cửa sổ này
mở. Kiểm tra:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
uv run edu-law-rag workflow-provider-smoke --confirm-local-server
```

Nếu CUDA báo thiếu bộ nhớ, thử giảm offload trước, ví dụ:

```powershell
& .\scripts\llama_cpp\start-workflow-server.ps1 -GpuLayers 24
```

Chỉ khi vẫn thiếu bộ nhớ mới giảm `-ContextSize 8192`; việc này làm giảm ngân
sách prompt và phải được ghi lại khi đo chất lượng. Theo dõi VRAM bằng
`nvidia-smi`. Dừng server bằng `Ctrl+C`.

## 3. Chạy API và web

Mở hai terminal khác sau khi health của llama.cpp trả `status=ok`:

```powershell
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
cd apps/web
npm run dev
```

Code đã có mặc định an toàn nên không cần sửa `.env`. Nếu đổi port, đặt đúng ba
biến không chứa secret theo `.env.example`; alias model phải khớp `--alias` của
launcher. Không bind llama.cpp, FastAPI hoặc Next.js ra LAN/Internet.

## 4. Phạm vi xác minh

Provider smoke chỉ kiểm server sinh đúng một JSON nhỏ. Sau đó cần chạy câu hỏi
development và evaluation đã định, tách kết quả retrieval, answer và verifier.
Không dùng held-out gold để chỉnh prompt/lượng tử và không coi PASS của verifier
cùng model là duyệt pháp lý độc lập.
