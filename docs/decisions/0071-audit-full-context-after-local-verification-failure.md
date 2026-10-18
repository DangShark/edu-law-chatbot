# ADR-0071 — Giữ audit toàn context sau local verification FAIL

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY, 11/10/2026. Lát T109F/F1 của
T109C3-C, tiếp nối source audit T109E; user yêu cầu tiếp tục kế hoạch.

## Bằng chứng và quyết định

T109E đã giữ căn cứ ngoại lệ nhưng isolated review có global flags FAIL nên
bỏ qua holistic audit. Repair nhận phản biện local mà không nhận chỉ báo nguồn
ngoại lệ chưa được dùng. Đây là lỗi orchestration, không chứng minh verifier
hay model suy luận đúng. Independent synthetic RED: 12 FAIL / 3 PASS.

- Chỉ profile `isolated_rule_review=True` đã opt-in được thay đổi: sau local
  output hợp schema, chạy holistic audit trên nguyên context dù local FAIL.
  Giữ mọi local issues; holistic PASS không cứu local FAIL. Legacy batch giữ
  fail-fast. Deterministic failure và invalid local output vẫn dừng trước audit.
- Holistic vẫn kiểm nguồn đúng thứ tự/identity và citation linkage thật, tối đa
  hai structured attempts như cũ. Invalid output vẫn là provider error, không
  chuyển thành thiếu căn cứ pháp lý. Không thêm vòng retry toàn case.
- Chỉ báo các EId chưa được phản ánh đi vào private `review_feedback`, coi là
  phản biện không tin cậy, yêu cầu đối chiếu nguyên văn chứ không là đáp án.
  Giữ giới hạn 80 entries / 900 characters; không bỏ local feedback để nhét
  warning. Không đưa private feedback vào public response.
- Không đổi corpus, retrieval, router, generator prompt, model, schema, gold,
  scorer, thresholds hay `.env`. Common verifier áp dụng cùng development
  profile cho các phương pháp; default web vẫn legacy. Thinking vẫn OFF.

## Plan / verification / promotion

F1: independent RED, implementation tối thiểu, bounds/integration/mutation,
Ruff/mypy/root trước live. F2: freeze fixed-context controls rồi diagnostic
EmpirioLabs non-thinking/temperature0; giữ raw inputs/outputs, mọi failures,
tokens và latency, không judge/Modal/finetune/ACD. Không dùng đáp án chuẩn trong
prompt và không thay input sau khi thấy kết quả. Chạy full workflows chỉ sau
source review có ích, vẫn cap40/case theo ADR-0068.

T109F không tự đóng T109/C1. F1 chỉ sửa mất phản hồi do early exit; lỗi hiểu
ngưỡng, áp dụng điều kiện, source nomination và clarification còn cần chẩn đoán
riêng. Không promote web/baselines chỉ vì schema, source linkage hoặc tests PASS.
