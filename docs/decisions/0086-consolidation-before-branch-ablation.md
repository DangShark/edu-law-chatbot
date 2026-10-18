# ADR-0086 — Củng cố thống nhất trước phép đo đóng góp hai nhánh

ACCEPTED, 14/10/2026. User duyệt: giữ Hybrid + Hierarchy và LLM router, tạm dừng
mở rộng tính năng; hoàn tất một đợt củng cố thống nhất rồi đo phân rã đóng góp.
Đây là thay đổi thứ tự công việc, không phải bằng chứng Adaptive đã thắng.

## Bối cảnh

[T117/C2](../operations/t117-c2-diagnostic-20261014.md) chưa chứng minh Adaptive
vượt Hybrid; shared clarification/source/generation/verifier failures còn chi phối.
T113C chỉ hoàn tất phạm vi offline của riêng nó. Review tiếp theo tái hiện sự
khác nhau về source/page contract giữa các bước và unbounded evidence-ID integer
conversion ở generation. Root2.376PASS không chứng minh hết lỗi liên bước.

## Quyết định

- Thực hiện **T113D → T121A → báo cáo quyết định**, theo
  [task plan](../../tasks/adaptive-consolidation-ablation-plan.md). T113D là một
  đợt củng cố source/ID/error contracts, defaults/docs và reproducibility; không
  mở thêm reviewer, retriever, prompt experiment hoặc nâng model để che lỗi.
- Giữ kiến trúc ADR0043/0044, EmpirioLabs Qwen4B, official DeepSeek judge/temp0,
  AITeamVN và corpus/Tree/Graph/Mapping/index. Không fine-tune/ACD/Modal.
- T121A tách native Hybrid baseline, forced internal Hybrid, forced Hierarchy và
  Adaptive router thật trong cùng shared answer profile. B3_GRAPH không thay
  forced Hierarchy. Không dùng gold/reference để route hoặc chọn evidence online.
- T118/T119/T120 và hypothesis T109/T116 mới tạm dừng; quality tasks vẫn OPEN.
  Không coi hoàn tất các nghiên cứu này là điều kiện bắt buộc để đo diagnostic.
  Thay đổi tiếp theo chỉ chọn sau ablation, một hypothesis có đối chứng mỗi lần.
- Phạm vi/chuỗi offline đã được duyệt, tự tiếp nối khi dependency đạt. Batch
  mới cần protocol, sample/order/roles/caps/stops/statistics/review và freeze mới
  được chốt trước live; không tái dùng quyền/cap/reservation T117 đã kết thúc.
  Chuẩn bị protocol/harness không cần hỏi lại từng slice. Chưa cấp cap số học mới
  hoặc quyền đổi gate trong ADR này; chỉ hỏi các lựa chọn/quyền còn thiếu thật.

## Hệ quả và giới hạn

Ưu tiên ước lượng7–10ngày làm việc cho consolidation/ablation/report, kiểm tiến
độ sau2ngày; không là lời hứa điểm số hoặc lý do bỏ verification. Quá timebox
phải ghi blocker/đổi phạm vi minh bạch, không nối vô hạn bugfix/prompt sweep.

Supersede riêng thứ tự “thử semantic clarification/packaging tiếp ngay sau T113C”
trong các mục kế hoạch cũ. ADR0085 và mọi freeze/raw/score/label/failure T117 vẫn
nguyên lịch sử. T111/gold300 user-approved không mở rà lại; dữ liệu đã dùng là
DEVELOPMENT_REUSED. Judge provisional không tự thành quality certification.

Mốc mới thành công khi tạo được phiên bản kỹ thuật có thể đo, báo cáo đóng góp
có đủ mẫu số và quyết định tiếp tục/pivot/stop có bằng chứng; không buộc Adaptive
thắng hoặc gọi một ablation diagnostic là final comparison với mọi baseline.
