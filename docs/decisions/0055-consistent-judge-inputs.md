# ADR-0055 — Chấm nhất quán cho cùng judge input

Ngày 05/10/2026. ACCEPTED trong phạm vi kiểm chứng T86; bổ sung ADR-0054.

Trong full-answer v2, hai điều kiện có cùng answer/citations/retrieved context
nhận điểm C/R/K trái nhau từ independent judge. Raw scores vẫn là quan sát thật,
nhưng không đủ cơ sở để gán khác biệt đó cho retrieval hoặc router.

## Quyết định

Giữ nguyên run v2 và source snapshot. Sau khi hoàn tất/audit/cleanup GPU, bổ sung
lượt judge-only riêng cho toàn bộ saved answer records. Mỗi full judge-visible
input khác biệt được chấm một lần; input giống nhau được gán cùng JudgeResult,
giữ metadata caseId/stage/variant của mỗi record. Identity bao gồm system/user
prompt, reference/gold/retrieved text/context/answer/citations và metadata nguồn
canonical thực tế. Không grouping chỉ theo answer, không so gần đúng, không chọn
best-of hoặc chấm lại riêng phương pháp đang thua.

Giữ model, rubric/prompt/settings/reference và context policy của v2. Không gọi
generator/router/retrieval, không sửa câu trả lời hoặc ranking. Local source lookup
không tạo Qwen workflow. Batch checkpoint khóa lineage/hash và evaluator riêng;
service/schema retry có giới hạn theo input, không theo method. NO_ANSWER và
EVALUATION_FAILED giữ nguyên nghĩa; mẫu số đầy đủ và failures báo INCOMPLETE.

Checkpoint ghi START trước external API và FINISH cho response/error. Khi resume,
durable receipts được replay qua cùng parser; request đang chờ lúc gián đoạn vẫn
chiếm một trong hai attempts. Cached result phải khớp receipt. Không tự gắn cache
cũ với manifest mới sau mất manifest; không ghi artifact vào link/hardlink/reparse
hoặc path tạm không phải regular file. Các lỗi này có test tái hiện và review độc lập.

Báo raw-v2 và consistency-v3 riêng. Dedupe kiểm soát sự thiếu nhất quán trên input
giống nhau, không bảo đảm semantic correctness giữa các input khác nhau và không
thay human review. Candidate datasets vẫn CANDIDATE_UNREVIEWED/development.
Adaptive/QLoRA/ACD/corpus/index/query-time model không thay đổi.

[Plan và verification T86E](../../tasks/evidence-grounded-clarification-evaluation-plan.md).
