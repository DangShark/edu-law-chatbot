# ADR-0056 — Rerank căn cứ theo câu hỏi, giữ nguyên atomic units

06/10/2026. ACCEPTED cho implementation và development ablation theo user;
chưa promote reranker mặc định. Bổ sung ADR-0054; giữ Adaptive Hybrid/BookRAG.

T97 full-context recall Book/Adaptive đủ 87/87 nhưng @5 thấp hơn Hybrid.
Units khác độ lớn; tăng @5 bằng gom toàn điều không chứng minh ranking tốt hơn.

## Quyết định

Qwen3.5-4B hiện có nhận riêng question + visible evidence, không caseId/gold/
reference/claim labels/retrieval score. Chọn tối đa 10 units trực tiếp hỗ trợ
1–4 ý hỏi; ID, relevance 1–3, facet indices và quote liên tục 10–120 ký tự.
Schema/IDs/quotes được kiểm; quote tồn tại không chứng minh semantic relevance.
Lỗi provider/schema giữ context/thứ tự gốc với FALLBACK rõ, không chọn best-of.
Chẩn đoán live v1/v2 trước chấm score: model trả nhiều annotations cùng ID cho
các ý hỏi và bỏ xuống dòng trong một số quotes. Giữ kiểm quote exact, loại từng
proof có ID/quote/facet không hợp lệ. Gộp các proof hợp lệ cùng unit: union facets,
max relevance (không cộng điểm theo số lần lặp), không nhân đôi unit. Không còn
proof hợp lệ thì fallback toàn response. Rejection/merge counts và raw response
giữ trong receipt; không normalize whitespace hoặc chấp nhận quote bị bịa.

RELEVANCE ưu tiên relevance, giữ thứ tự model khi hòa. FACET_COVERAGE greedy
ưu tiên số ý mới rồi relevance, giữ thứ tự khi hòa. Units không được chọn vẫn
theo thứ tự cũ phía sau. Không cắt/ghép/tóm tắt hoặc đổi retrieval scores/text/
coveredNodeIds/provenance. Giữ đầy đủ điều kiện/điểm trong atomic legal family.

Runtime opt-in `BOOKRAG_EVIDENCE_RERANK_MODE`, mặc định DISABLED; role RERANK riêng
Qwen/non-thinking/output budget 2048, độc lập budgets router/planner/generator.
Rerank riêng
BookRAG sau budget selection. Hybrid giữ nguyên. Không có cross-encoder/model mới.
Không thay router, clarification, citation verifier, corpus, index, QLoRA/ACD.

Saved ablation dùng cùng response cho input giống hệt, freeze source/code,
canonical rebuild/scorer unchanged. START/FINISH receipts trước/sau API; pending
interruption không âm thầm lặp. Hai ablation được báo cùng baseline và failures,
không tuning theo score. Nếu có lợi không mất coverage, đo mới qua router thật.
Context budget là 36.000 UTF-8 bytes. Token-normalized recall chưa triển khai.

Bộ300/T97 đã dùng phát triển: kết quả chỉ là development diagnostics, không
held-out, human-reviewed gold hoặc answer accuracy. Không tự bật mặc định chỉ
vì bộ đã xem tăng điểm. [Task/acceptance](../../tasks/evidence-reranking-plan.md).

07/10/2026 — implementation/measurement COMPLETE, không promote. A saved tăng
nhẹ; B mới đủ 100×3 giảm @5 Book 3,07/Adaptive 2,49 đpt, full recall giữ nguyên.
Audit xác nhận cùng routes/units và 159 messages inputs với A; lựa chọn semantic
của model không ổn định/đủ tin cậy. Hậu kiểm RELEVANCE trên decisions B vẫn cùng
@5 thấp, không đổi mode theo best-of. Mặc định DISABLED tiếp tục áp dụng.
[Kết quả/giới hạn](../operations/evidence-reranking-20261006.md).
