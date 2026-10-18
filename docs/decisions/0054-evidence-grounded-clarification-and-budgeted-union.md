# ADR-0054 — Kiểm clarification trên căn cứ và chọn trong toàn candidate union

Ngày 05/10/2026. ACCEPTED theo yêu cầu triển khai của người dùng. Bổ sung ADR-0053;
giữ Adaptive Hybrid/BookRAG, QLoRA và corpus ba bản.

T85 có 17 câu bị hỏi PROGRAM trước retrieval; trên 33 READY final recall bằng
Book-only ở từng câu. Một căn cứ khác đã vào candidate union nhưng bị cutoff24.

## Quyết định

Pre-clarification giữ nhiệm vụ nhận diện context và đề xuất pending; required
không chặn retrieval ngay. LLM router chọn nhánh, retrieval/selection/escalation
theo production. Khi pending required và có evidence, một gate có schema xác nhận
slot ảnh hưởng kết luận đang hỏi, không thể trả hữu ích theo điều kiện, và dẫn
evidenceId/nodeId/quote nhìn thấy. Known slot, malformed schema hoặc ungrounded
requirement fail closed. Không evidence thì abstention, không dùng ký ức model
để tạo requirement. Không thêm regex/case-specific routing/packing. Existing
intent rules là tín hiệu pre-gate; generalization chưa được chứng minh.

Merged BookRAG union được gửi đầy đủ cho atomic budget selector. Per-subquery
family limit/số subqueries vẫn bounded; scope/provenance/36.000 text bytes giữ.
Candidates không phải bằng chứng generator và không nhận điểm final context.

ROUTER_ONLY là diagnostic bỏ clarification; không thay Adaptive production score.
Full-answer fixed branches giữ clarification, router domain GENERAL refusal,
generator/verifier/repair; chỉ override grounded retrieval choice và không
escalate fixed Hybrid sang Book. Chi phí router guard được báo trong baseline.

Đo lại pilot181/scenario50; full answer50 trên ba conditions. Candidate/automated
judge không thành human-reviewed accuracy. Source/config hashes khóa trước run;
bug sau freeze cần artifact mới, không tuning theo score. ACD/QLoRA không đổi.

[Plan/acceptance](../../tasks/evidence-grounded-clarification-evaluation-plan.md).
