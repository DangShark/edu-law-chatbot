# T117/C2 — ghi nhận trong batch, chưa là kết luận toàn tập

**Batch đã kết thúc14/10.** Đây là checkpoint lịch sử trong run; số đếm từng
snapshot bên dưới không thay cho kết quả cuối. Xem
[báo cáo C2 hoàn tất](t117-c2-diagnostic-20261014.md):200rows/360stages/fixed12,
63quote-check-failing attempts (2node-binding failures tách riêng) và mộtHTTP503
riêng ở fixed verifier; đã hiệu chỉnh taxonomy trong auditv2, không đổi scores.

14/10/2026. Development v6 đang chạy dưới overlay355inputs. Ghi nhận từ saved
artifacts, không đổi code/config/scorer hoặc retry workflow để sửa kết quả.

## Các giả thuyết cần đối chiếu khi tổng hợp

- `pilot-012`: một số draft trả phạm vi Điều1 trong khi question hỏi khóa áp dụng.
  Một draft có ba mốc nhưng thiếu cơ chế đặc biệt của Điều51/2022. Source labels
  được rà trước automated judge, method blind, identity gắn exact input.
- `pilot-215`: ba output ERROR và một CLARIFICATION trong bốn methods. Lỗi tập
  trung `clarification_grounding`, trước generation. Có payload đã chứa nguyên
  Điều25; việc finalContext/metricContext trống sau early exit không tự chứng
  minh retriever không tìm thấy source. Primary scorer giữ nguyên; báo raw
  retrieval/presented-context/final-context availability riêng để định vị tầng lỗi.
- Calls114–129 của case215: tất cả `responseText` đều parse được bằng json.loads
  thành object; trong trace vẫn có responseCode INVALID_JSON/INVALID_SCHEMA.
  Không diễn giải INVALID_JSON trong trace thành lỗi cú pháp JSON nếu chưa replay
  đúng role validator. Các khả năng gồm schema/field bounds/source binding/domain
  checks; cần giữ taxonomy rõ và quote/source cụ thể khi kết luận nguyên nhân.
- Offline replay đúng SourceBoundClarificationDecision ở case215:
  calls116/117/120/128 báo `Clarification requirement quote is not visible`,
  call129 báo `Release quote is not visible`; cả5quote exact=False nhưng
  whitespace-normalized=True trong chính evidence tương ứng. Call121 là model
  validation value_error; call125 schema/source binding PASS nhưng hỏi ngành
  không cần cho ý nguyên tắc. Không quy tất cả5lỗi do format thành suy luận pháp
  lý sai; quote vượt format và missing-slot semantics là hai vấn đề riêng.
- Lời hỏi thêm ngành/chương trình ở case215 không cần cho việc trả nguyên tắc
  bảo lưu/thẩm quyền trong Điều25. Đây là nội dung AI review đối chiếu source,
  không lấy verifier PASS/FAIL làm nhãn chuẩn.
- `pilot-078`: đã rà độc lập hai first drafts C/R/K=1/1/1 theo nguồn30(2)(c);
  metric Recall@5/final-context recall đều1 ở các lượt đó nhưng POST là ABSTENTION.
  Verifier báo UNCOVERED_RELEVANT_EVIDENCE cho Điều30(1) (GDQP-AN), Điều41(17)
  (nghỉ học tạm thời chung) hoặc Điều52(7) (đã hết thời gian đào tạo tối đa).
  Câu hỏi chỉ hỏi học tiếp GDTC sau tạm hoãn đã được chấp thuận, không cho facts
  hết thời gian đào tạo. Kiểm nguy cơ nhầm cùng chủ đề thành căn cứ bắt buộc phải
  dẫn. Đây là source-reviewed false rejection ở phạm vi những draft đã rà;
  không suy ra mọi gate đều sai. Cũng có draft dẫn Điều13 để nói không có quy định,
  nguồn30(2)(c) phản bác kết luận đó; chặn draft ấy có căn cứ.

Follow-up kỹ thuật T113C sau C2: canonical whitespace witness/diagnostics;
giữ số/chữ phủ định/node/document/page và source span, không sửa snapshot đang đo.

Replay mở rộng tại snapshot khoảng710calls: trong103response của role grounding,
48 bị source validator từ chối nhưng toàn bộ quote của response khớp sau gộp
whitespace;20 còn sai source ở dạng khác,8 không qua schema,27 qua schema/source.
Đây là đếm **attempt**, không phải48workflow có thể cứu. Replay chỉ validator
schema/source, chưa thay callback kiểm inputQuote/pending/canonical sibling và
chưa kiểm nghĩa; vì vậy không giả định sửa whitespace sẽ làm mọi attempt PASS.
Final report sẽ chạy lại trên journal đầy đủ và ghi rõ mẫu số tương ứng.

Các sai nghĩa đã rà: case068 gán nhầm điều kiện2014/2022 cho nhau dù citation có
nguồn phản bác; case114 có draft dùng chênh lệch khối lượng đăng ký học kỳ2tín chỉ
để trả ngưỡng thiết kế chương trình15tín chỉ. Đây là lỗi áp dụng/ánh xạ thuộc tính,
không thể sửa chỉ bằng tăng recall hoặc nới validation. Không dùng caseID trong
production; chúng chỉ là witness của taxonomy tổng quát.

Artifacts: `tmp/t117/v6-development-20261014/{cases,attempts,judge-inputs}.jsonl`;
AI source labels đang ghi ở `source-labels-in-progress.json`. Chưa có điểm
DeepSeek ở thời điểm ghi các nhận xét này; không suy độ phổ biến hoặc superiority.
