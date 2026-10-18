# ADR-0046 — HTTPS ngrok cho phiên demo Colab tương tác

> Phần hosting/vận hành đã được ADR-0050 supersede ngày 03/10/2026.
> Bản ghi dưới đây là lịch sử; xem [quyết định hiện hành](0050-retire-colab-host-before-modal.md).

Ngày: 02/10/2026. **ACCEPTED cho implementation opt-in** theo yêu cầu kết nối
web demo và xác nhận người thực hiện đã có ngrok. Live activation có điều kiện.
Tiếp nối ADR-0045; chỉ thay phần phương án transport chưa chọn, không đổi RAG/LLM.

## Bối cảnh và quyết định

Web/backend/retrieval chạy local; Qwen trên Colab đã đạt JSON smoke theo báo cáo
người thực hiện. Host loopback không thể được máy local truy cập trực tiếp.
Dùng [ngrok Python SDK](https://ngrok.github.io/ngrok-python/) cho một listener
HTTPS tới `127.0.0.1:8010` trong phiên demo nghiên cứu có người giám sát.
SDK/dependency transport tách khỏi uv và Torch của host; không host production.

- Mặc định tắt: Run all không cài SDK, nhập authtoken hay mở endpoint.
- Chỉ bật sau local readiness/JSON smoke và xác nhận policy/privacy. Bearer token
  host riêng với authtoken ngrok; nhập kín, không ghi notebook/config/log/frontend.
- Kiểm local health trước forward; sau forward kiểm public health thiếu token bị
  401 và authenticated READY đúng checkpoint pin. Không inference trong bước này.
- Chỉ nhận HTTPS origin ngrok hợp lệ; không redirect mang credential, không nhận
  URL từ question/evidence, không vendor fallback. SDK error được sanitized.
- Giữ listener sở hữu khi validation thất bại để đóng chủ động; không disconnect
  tất cả listener. Stop đóng listener trước host/token; không tự retry generation.
- Thiếu auth/health/model, hết phiên hoặc tunnel lỗi là lỗi dịch vụ, không phải
  thiếu căn cứ pháp lý. Không thêm keep-alive/cách vượt giới hạn runtime.

## Gate và hệ quả

[Colab FAQ](https://research.google.com/colaboratory/faq.html) không bảo đảm quyền
web hosting 24/7; Pro không xóa mọi giới hạn. Người thực hiện phải kiểm điều kiện
phiên/tài khoản và chỉ dùng demo tương tác gắn với notebook. Nếu hình thức không
phù hợp, không bật; xin duyệt GPU host khác hoặc notebook-driven experiment.
Checkbox xác nhận không phải kết luận pháp lý rằng mọi tunnel đều được cho phép.

ngrok terminate TLS tại gateway: đây không phải mã hóa end-to-end tới model.
Prompt/evidence/header đi qua bên thứ ba. Tắt Traffic Inspector/capture tại
[dashboard](https://dashboard.ngrok.com/traffic-inspector) trước phiên; SDK không
tự xác minh cấu hình capture tài khoản. Không gửi dữ liệu cá nhân/nhạy cảm trong
demo; không khẳng định provider không thấy/lưu traffic. Nếu token bị capture/lộ,
thu hồi/đổi token. Không bật replay inference hoặc log request/response payload.

Không chọn SSH/remote proxy, public frontend hoặc dịch vụ chạy nền liên tục.
Phương án GPU host production có SLA tốt hơn nhưng ngoài lát cắt đã yêu cầu.
Local API/web command không đổi, chỉ private remote URL/token cần được người dùng
nhập và restart backend. Full-flow legal accuracy/latency/recovery vẫn mở ở T79.
