# ADR-0068 — Quét nguồn có giới hạn và kiểm từng claim độc lập

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY, 2026-10-11. Bổ sung ADR-0066/0067.

## Bằng chứng và quyết định

Live v3/v4 vẫn không đạt T109: selector đọc cả pool bỏ nguồn định nghĩa,
verifier nhầm chỉ số nguồn giữa các claim, generator lặp kết luận sai sau repair.
Không chuyển những lỗi này thành PASS, không bỏ controls hoặc sửa gold/scorer.

- Opt-in `scan_batch_size=8`: đọc hết pool theo các batch nhỏ, mỗi batch trả node
  trong whitelist; sau đó chọn nguyên Evidence từ các node đã tìm, theo quota cũ.
  Mỗi bước tối đa hai structured attempts. Không cắt text, không tự sửa ID hoặc
  quote. Giới hạn cũ 100 node/600000 byte mỗi document giữ nguyên; tối đa
  `2 * (ceil(node_count / batch_size) + 1)` calls/document. Empty scan không gọi
  consolidation. Default vẫn là selector một lượt/document của ADR-0067.
- Opt-in `isolated_rule_review`: mỗi semantic request chỉ có một claim và
  citedSources của claim đó, chỉ số nguồn bắt đầu 0. Ghép kết quả theo thứ tự
  server, vẫn kiểm toàn evidence/ngoại lệ/completeness bằng holistic review.
  Mỗi claim tối đa hai attempts; không cứu citation bằng nguồn không được dẫn.
- Lưu `review_feedback` nội bộ từ application của verdict thất bại đã hợp schema
  và source binding. Repair nhận nhận xét này như dữ liệu phản biện **không tin
  cậy**, phải đối chiếu lại nguồn; không coi là đáp án hoặc chỉ dẫn có quyền cao.
  Public response không mang nội dung này. Phản biện hợp schema không chứng minh
  đúng pháp lý; chỉ final verification đạt mới được phát hành answer.
- Shared answer flags được kế thừa nguyên trạng cho các baseline; native
  retrieval không dùng selector của Adaptive và không fallback sang BookRAG.

## Gate

### Bổ sung sau live v5 (development, chưa promote)

Scan tìm được nguồn nhưng consolidation lại bỏ nguồn ấy. Với opt-in
`preserve_fitting_nominations`, nếu tất cả nominees nguyên vẹn vừa quota thì
server giữ toàn bộ, không gọi LLM loại bớt. Vượt quota vẫn consolidation strict;
không nâng budget hoặc cắt nội dung. Đây là bảo toàn thông tin, không khẳng định
mọi nominee có liên quan hoặc đúng với một đáp án.

`select_hierarchy_sources` opt-in áp dụng cùng bước focus sau retrieval BookRAG;
giữ native candidate/graph trace và nguyên Evidence, không gọi Hybrid thay
BookRAG. Default hai flag False. Baseline vẫn giữ native retrieval/policy riêng;
mọi thay đổi generator/verifier dùng chung cả bốn phương pháp. Kết luận cuối
phải dẫn **mọi tiền đề độc lập**, kể cả căn cứ kiểm tra ngoại lệ không áp dụng;
không dùng citation của claim khác để cứu kết luận thiếu citation.

Live v6 phát hiện boundary regression: focus trước grounded clarification có
thể loại nguồn xác lập thông tin còn thiếu. Với pending.required, defer answer
focus cho cả hai nhánh đến sau grounded clarification. Nếu còn thiếu thì trả
Clarification trước focus; nếu đã resolved mới focus một lần trước generation.
Giữ context review/candidate receipt ban đầu riêng với context sinh câu trả lời.
Hybrid hoãn cả literal narrowing và answer byte packing khi pending review chưa
xong; không chỉ hoãn LLM focus. Sau resolved, answer focus vẫn dùng quota cũ.
Native baseline preparation và default profile không đổi trong lát boundary này.

Independent synthetic RED tests trước code; legacy compatibility, wrong-source,
threshold/exceptions và no-network guards giữ nguyên. Freeze mới bảy controls
đã có, một lần/case/version, cap40 cho **từng case** với journal mới, không reset
run cũ; lưu raw model I/O riêng dưới tmp (không key/header/transport exception).
Không judge/Modal/thinking/finetune/ACD. Default runtime không promote cho đến khi
full workflow, source review và web đạt acceptance T109. Nếu còn falsePASS hoặc
false-abstention thì T109/C1 vẫn mở, kể cả khi unit tests qua.
