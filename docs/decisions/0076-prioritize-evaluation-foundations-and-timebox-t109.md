# ADR-0076 — Ưu tiên nền đánh giá, timebox nghiên cứu T109

Trạng thái: ACCEPTED, 12/10/2026. User duyệt hướng ưu tiên task độc lập và chỉ
nghiên cứu T109 có thời hạn. Không thay threshold/acceptance hoặc xóa task cũ.

## Bằng chứng

T109 integrated controls chưa đạt:2local false positives,1output failure,
3NOT_RUN. Deterministic/schema tests không chứng minh entailment. Tiếp tục
tuning cùng prompt không có bằng chứng sẽ đạt; T110/T111/T116 preparation/T125
có việc độc lập hữu ích, không cần T109 profile đã promote.

## Quyết định

- Ưu tiên T110E technical consolidation: protocol mới giữ mẫu/units/scorer/
  common heading policy và source hashes; nêu rõ provider/default profile,
  approval còn thiếu. Không mở T117 từ việc freeze offline thành công.
- T116A offline: công cụ chuẩn bị judge calibration review packet từ saved
  JudgeInputs, blinded IDs, nhãn ba axes do người rà nhập; gate human reference,
  source review và thresholds trước live. Judge vẫn DeepSeek official
  deepseek-flash/temperature0; không gọi judge hoặc sửa rubric trong lượt này.
- T111: chỉ QC/review hỗ trợ, user phê duyệt gold; T125: outline/evidence ledger
  trước kết quả. Không tự biên soạn lại gold hoặc nói kết quả dev là held-out.
- T109 giữ OPEN/defaultOFF; tối đa hai ngày làm việc cho MỘT hypothesis mới:
  tách xác định phạm vi/nghĩa vụ cần chứng minh khỏi chấm support/entailment.
  Không deploy/chuyển runtime trước contract/code/control gates. Hết timebox
  mà negative/output gates còn lỗi thì dừng hướng này và báo giới hạn; không
  mở vòng prompt/rerank/model sweep mới để chạy đua deadline.

T110 thống kê/budget adaptations và T116 tolerance được ghi trước outputs;
duyệt thứ tự làm việc không tự là phê duyệt các tham số chưa được trình rõ,
human labels hoặc quyền live DeepSeek. Chỉ chuẩn bị offline khi các lựa chọn
đó còn thiếu. T117–T124 vẫn theo dependencies/gates trong plan hiện hành.

## Verification và hậu quả

Giữ v1/v2/v3 và receipts lỗi nguyên byte; new freeze không overwrite hoặc
mark APPROVED. Test no-network/no-env/immutable artifacts/labels không vào
judge inputs, bounds và readiness. T116 runtime độc lập chatbot, không dùng
judge chọn answer online hoặc verdict verifier làm human truth. Một nguồn
calibration là failure controls đã dùng debug phải ghi development exposure,
family correlation/coverage và không tuyên bố calibration toàn miền.

Giữ Hybrid/Hierarchy/clarification/verifier, Qwen query-time và DeepSeek offline;
không finetune/ACD/Modal, không đổi corpus/encoder/index/gold/scorer hoặc .env.
