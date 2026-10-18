# ADR-0072 — Source-first local verification có lý do cho flags

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY, 11/10/2026. T109G thuộc T109C3-C,
user yêu cầu tiếp tục hoàn thiện T109. Không promote web bằng diagnostic.

## Bằng chứng và quyết định

T109E/F: local reviewer có đủ nguyên văn nhưng đọc sai phạm vi/ngưỡng và cho
flags không có lý do. Holistic audit đã khôi phục chỉ báo ngoại lệ nhưng không
được cứu local FAIL. Không chứng minh nguyên nhân chỉ là prompt hoặc model.

- Thử Python opt-in `source_first_rule_review=True`, yêu cầu existing isolated
  server-owned rule review. Default False; không tự bật web/env hoặc thinking.
- Giữ một call/claim và tối đa hai structured attempts. Input vẫn một claim,
  chỉ nguồn đã dẫn và nguyên facts; đổi thứ tự đọc nguồn trước claim. Output
  giữ source indices/requirements/application/verdicts, yêu cầu `checkReasons`
  cho complete/applicable/granular: flag true có reason null, flag false cần
  lý do cụ thể 1–80 ký tự. Schema order đi từ source premise tới verdict.
- Application là giải thích kiểm chứng ngắn, không chuỗi suy nghĩ, tối đa300
  ký tự trong opt-in này. Server ghép application với các lý do FAIL (tổng vẫn
  dưới600) thành private repair feedback theo contract hiện có. Không tự đổi
  supported/flags theo lý do hay bỏ gate. Mọi lý do model vẫn không tin cậy.
- Quan hệ flag/reason phải nằm trong cả transmitted JSON Schema lẫn server
  validation, không chỉ mô tả trong prompt. G3v1 dừng sau2calls vì schema nullable
  chưa diễn đạt ràng buộc này; giữ nguyên output/error. Independent wire-schema
  RED trước sửa. G3v2 cũng dừng2calls với malformed envelope/field bounds. Do
  effective schema không visible trong initial prompt và correction chỉ nhắc
  base schema, thêm chính effective schema vào system instructions của opt-in,
  giữ qua correction. Independent RED trước sửa; confirmation versioned trên
  cùng7controls, tổng v1/v2/v3 tối đa40calls. Không đổi nullable/false reasons,
  parser, verdicts hoặc thay failure lịch sử bằng kết quả mới. Nếu v3 fail thì
  giữ default OFF và không tiếp prompt/schema tuning trong lượt này.
- Chấp nhận áp dụng quy tắc vào facts/giả định; không đòi nguồn viết sẵn tình
  huống. Không suy ngược điều kiện cần/đủ, thay dấu ngưỡng hoặc dùng thiếu thông
  tin trong truy vấn so sánh chung để đánh sai applicability. Metadata đúng
  không chứng minh nội dung đúng; premise paraphrase không là quote đã xác minh.

## Lát triển khai và verification

G1: independent synthetic RED cho schema/order/flag-reason consistency, local
source isolation, error bounds, legacy và feedback; implementation verifier.
G2: wiring opt-in runtime/common baselines sau G1, parity/test/Ruff/mypy/root.
G3: freeze source-audited fixed-context positive/negative controls trước live
EmpirioLabs, temperature0/thinkingOFF, bounded attempts, không whole-case retry.
Phân biệt stage correctness với answer correctness; lưu failures/tokens/latency.
G4 chỉ sau controls đạt: frozen full workflows và web/SSE theo acceptance T109.

Không gold IDs/đáp án trong runtime/prompt; không đổi corpus/retrieval/gold/scorer,
judge/Modal/finetune/ACD. Nếu controls vẫn fail, giữ opt-in OFF/readiness mở và
ghi đúng lỗi; không tiếp tục random retry/prompt tuning để chọn kết quả đẹp.
