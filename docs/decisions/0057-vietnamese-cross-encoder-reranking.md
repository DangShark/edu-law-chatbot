# ADR-0057 — Vietnamese cross-encoder reranking trên Modal

07/10/2026. ACCEPTED cho implementation/development theo user; chưa promote.
Bổ sung ADR-0056, không bật lại T98. [Plan T99](../../tasks/vietnamese-reranker-improvement-plan.md).

T98 listwise Qwen không tái hiện lợi ích @5 dù full-context coverage giữ nguyên.
Thử AITeamVN/Vietnamese_Reranker riêng: question–evidence classification logits,
không sinh facets/quotes/đáp án, không gold/reference/caseId/retrieval scores.
Pin revision f536976248403314225d7fdfdbc87f0e9516a54e, float32, batch2; giới hạn
huấn luyện 2304/pair, query256, passage2048 (special tokens tính trong pair).
Passage dài chia token windows overlap256; MAX raw logit về unit gốc, không
cộng theo số windows. MAX có length bias cần báo, không chứng minh đủ căn cứ.
Query quá dài hoặc request vượt limits trả lỗi rõ, không silently truncate.

Classifier host độc lập GPU L4, authenticated HTTP, min0/max1/idle60; cache weights
Volume. Client kiểm model/revision/policy và toàn bộ ID/score/window counts, lỗi
host giữ nguyên thứ tự với FALLBACK rõ. Không retry chọn điểm tốt nhất. Runtime
opt-in sau final selection/escalation cho cả Hybrid/BookRAG; default DISABLED.
T98 và cross-encoder không được cùng bật. Toàn bộ units/text/source/score nguyên.

Offline oracle diagnostic bounded báo exact khi tìm đạt upper bound hoặc duyệt
hết; hết giới hạn báo bounds. Saved paired sáu điều kiện, rồi gate fresh đã khóa
trong plan. Adaptive nhận question qua router thật, không lấy route/gold để chọn
nhánh. Baseline + reranker là ablation riêng, không sửa baseline gốc. T99 chưa
thay candidate selection/budget/router hoặc generator/QLoRA/ACD.

Nguồn chính thức đã kiểm ngày 07/10:
- https://huggingface.co/AITeamVN/Vietnamese_Reranker
- https://huggingface.co/AITeamVN/Vietnamese_Reranker/raw/main/config.json
- https://modal.com/docs/guide/webhooks
- https://modal.com/docs/guide/scale
- https://huggingface.co/docs/transformers/main_classes/tokenizer

Model card có metadata embedding không nhất quán; loader dựa trên config
XLMRobertaForSequenceClassification và example AutoModelForSequenceClassification.
Không dùng Accuracy@5 Legal Zalo của tác giả như group Recall@5 corpus này.

Kết quả T99: saved A giảm @5 Book/Adaptive, không lỗi host và không mất full coverage.
Giữ DEFAULT DISABLED; fresh SKIPPED_BY_GATE. Implementation accepted không đồng
nghĩa chất lượng được chấp nhận để promote.
[Report](../operations/vietnamese-reranker-20261007.md).
