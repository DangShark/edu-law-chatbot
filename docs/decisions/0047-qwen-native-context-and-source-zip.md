# ADR-0047 — Native context Qwen và source ZIP đồng bộ

> Phần hosting/vận hành đã được ADR-0050 supersede ngày 03/10/2026.
> Bản ghi dưới đây là lịch sử; xem [quyết định hiện hành](0050-retire-colab-host-before-modal.md).

Ngày: 02/10/2026. ACCEPTED theo yêu cầu sửa context/ZIP; tiếp nối ADR-0045/0046.

## Bằng chứng

Workflow live từ local tới Colab cho câu hỏi quy đổi điểm 2010: clarification
6,33s, routing 2,69s, Hybrid retrieval 0,27s/10 evidence, generation 0,44s nhận
HTTP 422 `CONTEXT_LIMIT`. Đây không phải đánh giá chất lượng đáp án hay gold.
Model card [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) công bố native
262.144 token; `text_config.max_position_embeddings` ở
[revision pin](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/config.json)
đã kiểm tra cũng là 262144. App/backend/notebook trước đó đặt pilot 32768.
ZIP root tmp chứa qwen.py cũ; ZIP T79H3 khớp code trước lượt sửa này.

## Quyết định

- Backend/app/notebook mặc định dùng native 262144, không YaRN/1M. Host chấp nhận
  override rõ `COLAB_LLM_CONTEXT_TOKENS` trong 8192–262144. Health phân biệt
  `context_tokens` đang cấu hình và `native_context_tokens` của checkpoint.
- Đếm đúng prompt sau tokenizer/chat template cộng **toàn bộ** output reserve;
  không tự giảm output, cắt evidence hay retry generation để né lỗi context.
- Đây là trần logic, không preallocate 256K và **không chứng minh full 256K fit
  L4**. OOM vẫn NOT_READY/503, phải restart/chọn profile được đo; giữ deadline,
  temperature=0, JSON/thinking/EOS/truncation và verifier fail-closed.
- HTTP 422 với bounded envelope `error.code=CONTEXT_LIMIT` thành typed error;
  workflow trả `PROVIDER_CONTEXT_LIMIT` với thông báo rõ. Không thêm field API,
  không đưa URL/token/raw host error vào response hoặc log; không đổi frontend.
- Source ZIP hiện hành ở `tmp/colab-qwen-source.zip`, lấy file allowlist **working
  tree**, không HEAD cũ; manifest ghi hash từng file và ZIP. Người dùng upload lại
  notebook/ZIP và restart Colab host/kernel; local backend restart để nạp client mới.
- Dọn tmp chỉ ở các pytest/cache đã kiểm kê; giữ report, release, backup và
  thư mục không rõ hoặc không truy cập được. Không sửa corpus/index/gold/.env.

## Giới hạn verification

Mock tests không chứng minh tốc độ/chất lượng/VRAM thật. Agent không thể thay code
trong host Colab đang chạy chỉ bằng sửa file local. Full-flow sau upload và L4
long-context profiling vẫn mở tại T79; không tuyên bố migration hoàn tất.
