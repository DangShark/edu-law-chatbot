# ADR-0051 — Modal Qwen3.5-4B L4 FP8

- Ngày: 2026-10-03
- Trạng thái: ACCEPTED theo yêu cầu triển khai; live verification còn mở.
- Supersede mục tiêu **precision serving BF16** của ADR-0050 bằng online FP8 W8A8;
  các phần còn lại của ADR-0050/0043/0044/0020 giữ hiệu lực.

Triển khai Modal L4 24GB, checkpoint/tokenizer Qwen3.5-4B cùng revision đã khóa,
native total context 262144. Giữ BF16 residual/KV, text-only, một generation mỗi
GPU. Pin vLLM 0.30.0/Modal SDK 1.6.0; không tự đổi precision/model hoặc giảm context
để startup thành công. Nếu profile không chạy, trả lỗi và đo lại.

Wrapper theo remote v1 giữ auth, READY/model/revision, budget sau chat template,
strict final JSON/finish_reason, sanitized errors, deadline và cancellation.
Dedup chỉ trong một container có TTL; không exactly-once hay workflow-wide deadline.
ASGI deadline ban đầu 120s rồi 140s đều không đủ cho endpoint full-native:
engine-only generation 127,008s nhưng gateway còn full-template preflight
(phép từ chối vượt trần một token mất 16,437s); endpoint 262016 + reserve 128
timeout ở 140,437s. Deadline execution cuối là **300s**, giữ lỗi 504 và các test
cancellation/recovery. Đây là điều chỉnh giới hạn thời gian vận hành dựa trên
phép đo, không đổi model/precision/context hoặc giảm reserve; không suy legal
quality từ fixture. Native model cap không phải SLA latency cho mọi prompt/output.

Cold start có thể vượt mốc 150s. Theo contract Modal, 303 trỏ về chính URL với
query để lấy kết quả đang chạy, không gửi generation mới. Client chỉ nhận 303
từ endpoint HTTPS `*.modal.run`, cùng origin/path, query không rỗng và không
userinfo/fragment; tối đa bốn GET result lookups, giữ một request ID và ngân sách
thời gian còn lại của call. Không gửi lại prompt, không theo redirect khác hay
forward bearer sang origin khác. Launcher app dùng timeout hữu hạn 600s cho cold
start; mặc định provider 240s và host execution deadline 300s vẫn tách riêng.
Readiness probe 5s là kiểm trạng thái, không có tác dụng warm dài; dùng lệnh Warm.

ACD là hướng thí nghiệm decoding riêng, chưa bật online. QLoRA 2B/4B không thay
bằng ACD, không train trong task hosting. GENERAL_LLM vẫn refusal xác định.

## Làm rõ 03/10/2026 theo xác nhận của người dùng

ACD/QLoRA chưa cần động đến; không mở nhánh thí nghiệm trong task này. Mỗi call
clarification/router/planner/generator/verifier/repair có messages và budget riêng,
dùng cùng model/endpoint nhưng không tích lũy lịch sử prompt giữa role. Backend
giữ selected evidence trong RAM của workflow rồi serialize text cần thiết sang
request mới; checkpoint disk chỉ là lựa chọn debug/resume chưa triển khai.

Folder deploy riêng đã có ở `apps/modal_qwen/`; logic/test giữ trong rag_engine
theo AGENTS.md. `tmp/t81/modal-cli/` chỉ là SDK kiểm thử; hướng dẫn vận hành mới
dùng virtualenv ignored `apps/modal_qwen/.venv/`. Đã tạo/cài SDK 1.6.0 và kiểm
deployment import trong T81A. Sau khi người dùng login và cho phép tạo token,
Secret đã tạo và bản local mã hóa Windows DPAPI/ignored; image build đạt.
Deploy đầu bị chặn do thiếu payment method; sau khi người dùng bổ sung Billing,
deploy/L4 READY/provider smoke đã đạt. Live capacity/workflow còn trong báo cáo.
Không đổi profile/GPU/context để né yêu cầu account.

Xem [plan/acceptance](../../tasks/modal-qwen-plan.md),
[runbook](../operations/modal-qwen.md). T81 giữ mở đến live gates; không suy chất
lượng pháp lý hoặc GPU fit từ mock tests. Không commit/chuyển nhánh để trộn thay
đổi T80 đang chưa commit của người dùng.
