# ADR-0077 — T116 source/label review được user giao cho AI

Trạng thái: ACCEPTED,12/10/2026. Phạm vi chỉ T116 development calibration.

## Bối cảnh và quyền được giao

User yêu cầu: “tôi cho bạn quyền rà và xác nhận reference/nhãn nhé
hãy hoàn thiện xong T116 cho tôi”. Điều này thay reviewer trực tiếp của T116B2
bằng AI được user ủy quyền và cho phép thực hiện T116C trong cùng task sau freeze.
Không được ghi AI thành HUMAN_REVIEWED hoặc dùng kết quả làm human legal gold.
ADR-0076/thiết kế pilot32 giữ rubric, mẫu và các ngưỡng trước outputs.

## Quyết định

- Rà độc lập source/reference/ba axes trước judge, giữ source hashes/case IDs.
  Ghi reviewerKind=USER_DELEGATED_AI, status=AI_REVIEWED, delegationSha256 của ADR
  này; readiness mặc định vẫn chỉ chấp nhận human. AI path cần explicit opt-in
  và authorization record khớp; humanApprovedCount vẫn0.
- Reference/nhãn frozen là AI-reviewed development labels, không độc lập human
  ground truth. Báo false accept/reject **so nhãn AI được ủy quyền**, không human
  agreement hay chứng nhận chính xác pháp lý. Human audit vẫn cần cho final.
- Chỉ32expected-grounded/8families,16Strictpositive16negative; giữ DeepSeek API
  chính thức/deepseek-flash/temperature0/max2048/prompt hiện hành. Tối đa2attempts
  trên mỗi exact input, dedupe và cap64provider calls; retry chỉ lỗi API/schema,
  không rejudge score thấp. Giữ raw responses, failures, đủ mẫu số.
- Gate StrictFA0/16,FR≤2/16,0evaluation errors không đổi. Axis confusion báo riêng,
  không phát minh axis threshold. GateFAIL/INCOMPLETE không mở final hoặc đổi
  nhãn sau outputs để lấy PASS. Measurement complete không là quality pass.
- Không đổi chatbot, gold300, corpus, embedding/index, T109/defaultOFF, rubric,
  model hoặc .env; không gọi EmpirioLabs/Modal trong calibration.

## Verification và giới hạn

Typed delegation/default deny/input/source/prompt hash drift tests; report
dedupe,failed-count/false-accept-reject/axes/families. Kiểm nguồn canonical và
phép tính độc lập, review provenance trước network; credentials chỉ cấu hình
client hiện có, không in/ghi artifact. Không ghi đè packet B1 hoặc historical runs.

Đây là adaptation do user giao việc review; không âm thầm hạ gate human của
benchmark cuối. Một lượt PASS trên32curated controls không bảo đảm judge chuẩn
toàn miền hoặc Adaptive vượt baseline.
