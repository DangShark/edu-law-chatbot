# T136 — Controls chung cho typed clarification

16/10/2026. **APPROVED / RUNNER_VERIFIED / PRE_LIVE_FREEZE.**
User yêu cầu “thực hiện T136 đi”, duyệt envelope cụ thể bên dưới đã gửi trước đó.
Thực hiện xuyên suốt kiểm runner → freeze → live/audit → reconcile/đóng hồ sơ.
Không dùng reservation hoặc budget T134 đã đóng; không tự mở T137.
Pre-live verification:3170rootPASS/1existingwarning,61focusedPASS,
RuffPASS/mypy270PASS/BookRAGPASS, independent runner review không có blocker.
Gate và source controls không đổi. Đây là snapshot protocol trước live;
trạng thái sau batch ghi receipt/report mới, không sửa protocol đã freeze.

## Mục tiêu và đối chứng

Kiểm một can thiệp private wire trong [T135](../specs/t135-typed-clarification-wire-v1.md).
Ba cấu hình dùng cùng common LEGACY answer pipeline, Qwen3.5-4B EmpirioLabs,
temperature0/thinkingOFF/webOFF, không retrieval/planner live:

- LEGACY: source_reference_clarification=false,typed_clarification=false.
- SOURCE_REFERENCE_V1: source_reference_clarification=true,typed_clarification=false.
- TYPED_CLARIFICATION_V1: cả hai trusted options=true.

Source-bound release ON ở cả ba. Generator/verifier/repair/source/arithmetic
guards, role budgets, pending/router và public response contract giữ nguyên.
Source-reference-only là ablation cần thiết vì T121B đã FAIL quality; không
gán lợi ích cho typed mode nếu chỉ phần source catalog tạo được chênh lệch.

## Controls và nguồn

Source builder hiện có `question_bound_protocol.build_fixed_control_contexts`
đã chuẩn bị24cases/12families/2formats(NATIVE,FAMILY)=48frames. Mỗi frame chạy
ba cấu hình=144workflows; formats của cùng câu không là hai quan sát độc lập.
Inputs kế thừa recipe `t130c-controls-v1.json` đã AI source-reviewed và exposed;
không held-out, không chỉnh gold300. Source packet chuẩn bị tại
`tmp/t136/preparation-20261015/source-packet.json`,SHA256
`a654bbf00e3a6f361f2f1ba1624da1fc05b5d8506f6cb0855daccaa88b31f8db`.
30source-review rows và hashrecipe/nativechunks/T128manifest/citationTree lưu kèm.
Đây là preparation artifact, chưa là live freeze/reservation.

Trước freeze runner: kiểm lại source hashes; khóa question/expected/forbidden và
material conditions cho từng control. Ghi rõ caveat “học phần B” có thể hiểu là
tên học phần; không đổi nhãn sau output hoặc dùng ca mơ hồ để tuyên bố superiority.
Không âm thầm bỏ gpa-missing-input vì schema slot LEGACY có giới hạn: đây là
challenge ngoài lớp lỗi wire nhắm tới, vẫn giữ trong mẫu số/kiểm không suy giảm.
Nguồn đầy đủ không có nghĩa generator chắc chắn suy luận đúng.

## Envelope đã duyệt, chưa tiêu thụ

144workflow ×32calls/workflow = **tối đa4.608physicalQwen calls**,0DeepSeekjudge.
Đây là ceiling, không phải số call phải dùng. Max2attempts/structured output,
bounded repair cũ; không thêm semantic reviewer hoặc retry cả case.
Deadline8giờ cho batch; không resume/reset/carry từ bất kỳ batch nào khác.
Role output budgets decision1024/fast8192/deep16384; timeout240s giữ hiện hành.

Freeze mới phải lưu sample/frames/order và profile options, authored input/source
hashes, schema/prompt/model/budgets/protocol/approval. Seed dự kiến20261015;
shuffle48frames và cân bằng6permutations của3profiles (8frames/permutation),
khóa trước call đầu. T136 identity/reservation mới phải độc quyền; unknown
identity hoặc freeze drift phải bị từ chối trước inference. Không mượn runner
T134 với source đã thay đổi, không đổi source-parity guard để chạy được.

## Audit và điểm dừng

Mỗi output gồm question/currentcontext/selectedsources, pending+grounded
clarification decision, draft/PRE/POST/verification/errors. Primary trực tiếp
đọc nguồn và output, ghi sourceCorrect/unsupportedRelease/reason (completeness
được đánh giá trong sourceCorrect và giải thích trong reason) qua
bound-file audit có freeze/slot/output hashes; tối đa900s/slot. Chưa có audit
không gọi slot kế. Đây là USER_DELEGATED_AI review, không human certification.

Confirmed candidate unsupported public release, source/code/model drift,
hạ tầng fatal, cap/deadline hoặc audit timeout/binding failure dừng ngay theo
protocol; còn lại ghi outcome ERROR/incomplete/regression và tiếp tục đến
điểm dừng đã định. Baseline unsupported phải được ghi nhưng không tự coi là
candidate fatal. Không đổi prompt/schema/source/labels/gates khi đang run.
Giữ mọi NOT_RUN và tính unsupported/errors trên **toàn outputs đã quan sát**,
kể cả unpaired slot; paired gain chỉ tính frames đã đủ3audits. Không tái diễn
paired-only counter bug đã ghi ở T134.

## Quality gate đã chốt trước live

Chỉ PASS_DEVELOPMENT_ONLY khi đủ144audited workflows/48frames; candidate có
0confirmed unsupported public release,0public ERROR,0paired regression so với
**mỗi** đối chứng; tăng ít nhất4source-correct frames trên ít nhất2families
so với mỗi đối chứng. Không lấy số ASK/ANSWER hoặc parser PASS thay sourceCorrect.
Phải kiểm genuine missing facts/false release, hỏi lại thừa/từ chối sai,
giữ điều kiện/ngoại lệ, áp dụng facts, phép tính và completeness theo question.
Không hạ quality bar chỉ vì can thiệp nhắm một phần lỗi; ghi giới hạn của nó.

Raw gate/counts, per-family paired outcomes, all-observed safety và partial
frames phải được replay/check bằng public package owners trước chốt receipt.
Candidate FAIL giữ OFF và đóng cycle; không thêm profile/prompt sweep.
PASS cũng không tự promote runtime hoặc mở T137: báo phép đo development và
chuẩn bị protocol phân rã riêng trên cùng pipeline.

## T132B/T116 disposition cho lần kiểm này

Official DeepSeek/temp0 hiện chưa qualified: T116D confirmation có false accept
và evaluation error; T132C source audit tiếp tục tìm falsePASS. Không mở judge
profile mới hoặc rejudge chọn lọc. T136 dùng source adjudication từng output,
0judgecalls; T116 quality vẫn OPEN. T137 nếu dùng điểm judge phải giữ nhãn
provisional và phạm vi source adjudication đã khóa, trừ khi qualification riêng
đạt trước đó. Không gọi source-reviewed controls là legal certification.
