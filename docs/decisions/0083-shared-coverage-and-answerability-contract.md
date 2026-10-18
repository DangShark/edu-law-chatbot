# ADR-0083 — coverage bookkeeping và quyết định giải phóng clarification

IMPLEMENTED_WITH_QUALITY_LIMITS,13/10/2026. User yêu cầu “ok hãy sửa đi” sau receipt
smoke v5. Đây là sửa shared answer contract, không approval chạy lại frozen v5,
không đóng T109/T116 hoặc mở development200 khi gate cũ FAIL.

1. Runtime chuẩn dùng server-owned document coverage đã có: LLM khai báo status/
   missingInformation; server tính claimIndices từ citation ownership đã resolve.
   Tách lựa chọn này khỏi development_source_review/R1. Không bỏ kiểm nguồn,
   văn bản bắt buộc, trạng thái thiếu evidence hoặc semantic support.
2. Personal final-outcome có pending chưa giải quyết không được giải phóng chỉ
   bằng required=false/answerableConditionally boolean. Release có loại
   DECISIVE_FACT/IRRELEVANT_PENDING/CONDITIONAL_CASES, reason và source refs/quote
   literal; DECISIVE_FACT còn có inputQuote literal trong caller question.
   Known supplied slots/rule lookup/explicit case-listing không bị forced ask.
3. Conditional release truyền constraint qua generation và repair/verifier;
   server không nhận sectionANSWERED thay choCONDITIONAL. Không dùng citation
   hoặc lý do khớp literal làm proof semantic đúng; verifier vẫn kiểm nghĩa.
4. Shared runtime/common baselines cùng profile mới; direct constructors có
   legacy options phục vụ replay/controls. Default R1/experimental semantic
   flags giữ OFF; model/temp/thinking/role budgets/retrieval/data không đổi.

Giới hạn: proof anchors và section status là guard cấu trúc, không giải quyết
mọi lỗi suy luận của Qwen4B. Lỗi holistic output được replay/phân loại riêng,
không thêm attempts/thinking/prompt sweep để lấy PASS. Test independent positive/
negative cases, both branches/native parity, mutation/root/Ruff/mypy trước bàn giao.
Mọi live control cần freeze mới/cap riêng, không reset hoặc ghi đè v5/R1 receipts.

Người dùng sau đó duyệt bốn controls/128calls/32 mỗi câu/nojudge. Implementation
root2210PASS/RuffPASS/mypy219PASS, mutation caught. Live21calls: technical4/4PASS;
source review còn semantic failures nên không mở development200 hoặc đóng
quality gates. [Receipt](../operations/shared-answer-contract-v3-20261013.md).
