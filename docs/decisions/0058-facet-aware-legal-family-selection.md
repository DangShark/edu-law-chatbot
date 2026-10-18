# ADR-0058 — Chọn tập legal families theo planner facets

07/10/2026. ACCEPTED cho development theo user; chưa promote.
[T100](../../tasks/facet-evidence-selection-plan.md).

T98/T99 rerank bị loại khỏi hướng cải tiến sau kết quả âm. Giữ code/artifacts
lịch sử default disabled, không dùng trong thí nghiệm này. Thử chọn nguyên
families theo marginal rank-coverage gain trên per-subquery rankings, tại
packing trước generation. FUSED default; FACET_COVERAGE opt-in, không model mới.
Không gộp units thành toàn điều, không biến presence trong ranking thành xác
nhận legal support. Atomic group/budget/source provenance giữ nguyên.

Policy/gates/fallback được khóa trước score trong T100. Shared public replay
API tái dựng production selection từ trace, bắt buộc FUSED exact equality.
Adaptive replay giữ router thật của nguồn; fresh cần gate riêng. Selector
không thấy gold/IDs benchmark/answers và không thêm regex câu hỏi.

T100 chỉ kiểm coverage selection. Iterative gap retrieval/ACD/QLoRA không
triển khai cùng slice. Corpus/index/Graph/Tree/Mapping được giữ bất biến.

T100 đã hoàn tất saved development experiment: gate FAIL, @5 Book/Adaptive
giảm2,87điểm%, full giữ nguyên. Giữ FUSED mặc định, chưa promote; fresh và
gap-retrieval skipped theo gate, không tune sau score.
[Kết quả](../operations/facet-evidence-selection-20261007.md).
