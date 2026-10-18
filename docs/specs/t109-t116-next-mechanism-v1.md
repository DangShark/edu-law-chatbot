# T109/T116 — đề xuất một vòng đổi cơ chế, không tuning lặp

Trạng thái: **ACCEPTED — user chốt “tôi chốt nhé thực hiện đi”, 13/10/2026**.
Ngày 13/10/2026. Research R1 của ADR0076 đã bắt đầu với tài liệu này;
timebox tối đa hai ngày làm việc. Không đổi default hoặc ngưỡng chất lượng.

**Outcome13/10:** implementation/experiment hoàn tất nhưng T109original8FAIL
(22calls) và T116development32INCOMPLETE (44calls/12witnesserrors). Các batch tiếp
SKIPPED_BY_GATE; hai hypothesis kết thúc, profiles vẫnOFF, quality tasks OPEN.
Không nới contract bên dưới hoặc dùng budget dư. [Receipt](../operations/t109-t116-next-mechanism-20261013.md).

## Bằng chứng quyết định

T109 G3B: model tự bỏ premise thiếu để cho PASS; nhầm hạng ban đầu với hạng
cuối; đưa phép tính suy ra vào FACT. T116 V2 confirmation: một false accept do
đọc ý học phí trong reference thành ý trong answer; một schema error; một
axis mismatch do lẫn omission với citation. Các lỗi không chứng minh corpus
thiếu hoặc transport hỏng. Không thêm lời nhắc vào cùng contract rồi thử lại.

## Một hypothesis T109: nghĩa vụ cố định trước khi chấm bản nháp

1. Sau retrieval, trước generation/review: lập requirements từ **question,
   caller context và selected source**, không xem draft/gold/reference/judge.
   Mỗi requirement có scope được hỏi (quy định, điều kiện áp dụng, kết quả
   ban đầu/cuối/nguyên nhân/quyền nếu có), đầu vào và nguồn cần dùng. Không
   bắt mọi câu phải có phép tính hoặc ngoại lệ không liên quan.
2. Server đóng băng IDs/content/hash requirements cho request; generation và
   review không được xóa hoặc viết lại item để tránh nghĩa vụ khó chứng minh.
   Mapping mỗi ý hỏi phải có item hoặc trạng thái thiếu thông tin rõ ràng.
3. Review chỉ gắn kết luận của draft vào IDs cố định, RULE anchors và INPUT_FACT
   anchors. DERIVED_VALUE/APPLICATION là kết quả áp dụng, không giả làm caller
   fact. Giữ exact arithmetic checker và applicability/citation validation.
4. Requirement thiếu source/đầu vào hoặc application sai không được PASS.
   Không chỉ kiểm một bảng premise do reviewer tự rút ngắn. Hai attempts tối
   đa cho lỗi cấu trúc; semantic FAIL hợp lệ không retry chọn kết quả tốt hơn.

Giới hạn: bước requirements vẫn do Qwen4B sinh, có thể bỏ sót nghĩa vụ. Server
đóng băng chỉ ngăn sửa scope giữa bước, không bảo đảm nghĩa vụ đầy đủ hoặc
legal entailment. Phải đo cả false positives lẫn false abstentions/overchecking.
Không dùng requiredClaims của gold để giúp chatbot online.

## Một hypothesis T116: completeness có witness trong chính answer

1. Dùng checklist required claims thuộc **reference đã được khóa** ở phía
   offline evaluator. Checklist được rà/freeze trước judge; không sinh từ
   đáp án của method, không cung cấp expected scores/nhãn đúng-sai cho judge.
2. Mỗi claim bắt buộc phải trả về PRESENT/ABSENT/CONTRADICTED và witness chỉ
   số start/end trong **candidate answer**. Server giữ danh sách IDs, kiểm đủ
   đúng một kết quả/ID và literal witness ownership; không dùng source/reference
   offsets thay answer offsets. ABSENT không được Conclusion=1.
3. Citation chỉ kiểm các material claims thật sự đã nêu; omission đơn thuần
   thuộc Conclusion. Reasoning kiểm phép tính/áp dụng hiện có, không yêu cầu
   chain-of-thought ẩn hoặc phép tính không cần thiết.
4. Giữ ba score/reason và Strict AND; JSON duplicate keys, thiếu reason hoặc
   witness không hợp lệ là lỗi chấm, không suy score từ payload bị từ chối.
   Witness đúng chữ không tự chứng minh đúng nghĩa; judge vẫn phải đánh giá
   support/applicability. Không ép score theo keyword trong câu benchmark.

Giữ DeepSeek official `deepseek-flash`, temperature0/thinkingdisabled/max2048.
Profile mới opt-in, LEGACY/V2 snapshots/default nguyên. Nếu schema/prompt cần
đổi budget output hoặc provider không hỗ trợ, dừng để ghi thay đổi contract,
không tăng ngầm hoặc nhận output không hợp lệ.

## Controls, budget và gate đề nghị duyệt

- T109: toàn8control G3B cũ giữ nguyên expected verdicts; thêm8control từ
  các family khác, scope/paraphrase/số biến đổi, sources/labels freeze trước
  bất kỳ live output mới. First8 PASS mới chạy fresh8; mỗi batch cap40 calls,
  tổng80. Cùng Qwen4B EmpirioLabs/temp0/thinkingOFF/webOFF. Không sửa expected
  labels theo output; schema attempts≤2, no case retry/best-of.
- T109 local gate: không false accept trên negatives, mọi positive đúng scope,
  không output errors/NOT_RUN. Budget exhausted là INCOMPLETE, không bỏ mẫu.
  Sau hai batch PASS: chạy acceptance workflow/web/SSE hiện hành, cap40 calls
  riêng; giữ cả lỗi. Gate này còn phải PASS mới đóng T109/C1. Tổng T109≤120.
- T116: chấm toàn32development cũ và32confirmation cũ, giữ labels/reference;
  same gate FA0/16, FR≤2/16,0errors từng batch. Nếu cảhai PASS, thêm32controls
  từ8families khác, được rà/freeze trước output, same16positive16negative.
  Max2attempts/input, tổng≤192calls; batch sau chỉ khi batch trước PASS.
  Các controls cũ là development, không gọi fresh/held-out.
- Đủ offline tests/hash audits/source bindings mới live. Giữ tất cả START,
  FINISH, attempts, lỗi và mẫu số. Không chuyển judge hoặc verifier sang model
  khác, không prompt sweep, selective rejudge, relabel hoặc đổi gate.

Đề xuất này **không cấp thêm budget bằng cách dùng phần dư của lượt cũ**.
Không hứa hai hypotheses đạt hoặc Adaptive thắng. Một lượt FAIL/INCOMPLETE
hoặc hết timebox thì kết thúc hướng, giữ OFF và báo rõ chưa đạt.

## Sau khi đạt, hoặc khi không đạt

Nếu T109/T116 cùng đạt: review/freeze protocol version mới pin đúng verifier/
judge profile và checklist contract, giữ source/sample50/scorer/context36000/
statistics v4. Không chạy profile mới dưới manifest v4 cũ. T115 live parity
qua cùng workflow của bốn methods rồi T117/fixed-evidence diagnostic mới mở.

Nếu không đạt: không tiếp tục kéo dài T109/T116 bằng prompt lặt vặt. Giữ task
quality chưa hoàn tất; trình user lựa chọn diagnostic-only với profile hiện
hữu và adjudication ngoài automated score. Việc chạy diagnostic trước readiness
là **thay đổi protocol/dependency cần duyệt riêng**, không lối bỏ gate ngầm.
Kết quả ấy không là ready web release hoặc bằng chứng superiority đã xác nhận.

Không finetune/ACD/Modal, không thay Hybrid/BookRAG/encoder/corpus/Tree/Graph/
Mapping, không đưa gold vào query-time, không sửa `.env`.
