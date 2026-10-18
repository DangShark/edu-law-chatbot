# T118A — Sources-first presentation, một hypothesis bounded

Ngày 13/10/2026. Người dùng đã duyệt triển khai và bounded live cho đúng một
hypothesis/cap80calls/nojudge/defaultOFF. Không promotion hoặc thay protocol v5.

## Evidence và giả thuyết

V3 controls có căn cứ đúng nhưng sai chủ thể thời hạn, thêm quyền với điều kiện
chưa được cung cấp và clarification thiếu thông tin. Chưa chứng minh presentation
là nguyên nhân. Audit exact duplicate source strings cho thấy generation chỉ
lặp 0–2.979 bytes; không giả định dedup sẽ chữa lỗi suy luận hoặc giảm lớn chi phí.

Thử đúng một biến số: đặt `citedSources` (nếu có), rồi `evidence` trước question,
caller context, pending và draft trong user JSON payload. Model đọc quy định
trước khi đối chiếu tình huống hoặc đáp án. Không thay system prompt, nội dung
hoặc schema để tránh ghép nhiều thay đổi vào cùng delta.

## Invariants và rollout

- Sau parse JSON, payload phải bằng chính payload legacy (kể cả source text,
  quote, thứ tự evidence/claims, metadata, questionParts và missing facts).
- Không tóm tắt, cắt, thêm nguồn, đổi đơn vị retrieval, đảo E-ID hoặc suy ra
  điều kiện/ngoại lệ tự động. Không gold/labels trong online payload.
- Helper thuần chỉ đổi top-level key order, không sửa data. Một policy dùng
  chung clarification grounding, generation/repair và local/holistic verifier.
- Python opt-in `sources_first_presentation=False` mặc định. Không env switch;
  không kết hợp với failed R1/experimental reviewers. Runtime và common methods
  cùng kế thừa policy nếu chủ động chọn trong phép so sánh.
- Public HTTP/output contracts, model/temperature/thinking/output/attempt budgets,
  router, retrieval và corpus/index giữ nguyên. Không gọi literal preservation
  hoặc verifier PASS là legal entailment.

## Verification và phép đo đề xuất

1. RED → GREEN helper và message-order tests; equality/no-mutation/Unicode/
   injection-shaped strings; initial/repair, local/holistic, both-branch/native
   parity; mutation + root/Ruff/mypy.
2. Freeze 8 fixed-context controls: 6 generation/verification và 2 grounded
   clarification; mỗi input chạy LEGACY_ORDER và SOURCES_FIRST một lần, xen kẽ
   order định trước. Bao gồm reproduction và đối chứng mới; nguồn/expected
   obligations được rà, khóa trước model output. Không rà lại gold300.
3. Same question/context/evidence/schema/system/model, chỉ key order khác.
   Generation 2 attempts + local 2 + holistic 2 = tối đa6/profile/case;
   clarification tối đa2/profile/case. Trần toàn bộ **80 physical calls**.
   Temperature0/thinkingOFF, no judge/router/planner/retrieval/whole-case retries.
4. Giữ raw attempts/errors/NOT_RUN, token/time và draft/verifier receipts.
   Technical PASS không đủ; AI source review tách khỏi judge/human accuracy.
   Không chọn best-of hoặc dùng profile thắng riêng từng câu.
5. Chỉ đề xuất confirmation khi không mất source/đúng schema, không regression
   ở controls đúng và giảm lỗi nghĩa trên controls đã khóa; gate này là development
   tolerance, không chứng nhận chất lượng hoặc chứng minh Adaptive thắng.

Nếu giả thuyết không có lợi, giữ OFF và ghi NEGATIVE/INCONCLUSIVE; không tiếp
prompt sweep hoặc thay hình thức presentation trong chính batch. T118 tổng chưa
hoàn tất từ implementation/helper PASS. Batch200/web acceptance tiếp tục bị chặn.
