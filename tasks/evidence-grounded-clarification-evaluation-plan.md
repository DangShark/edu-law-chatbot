# T86 — Clarification có căn cứ, router ablation và retrieval/answer

Ngày 05/10/2026. COMPLETE_WITH_LIMITATIONS; implementation/live/audit hoàn tất.
Depends: T84/T85, ADR-0053, Modal T81. Giữ Adaptive Hybrid/Book, QLoRA, corpus,
index/embedding, Qwen FP8, verifier; ACD ngoài lát này.

## Protocol khóa trước run

Pilot `gold-pilot-200-candidates.json`: đúng 181 grounded; scenario
`gold-scenario-50-candidates-v6.json`: đủ 50. Dữ liệu dưới `data/benchmarks/`.

- Retrieval: BOOKRAG_ONLY, HYBRID_ONLY, ADAPTIVE production và ROUTER_ONLY
  diagnostic bỏ clarification nhưng giữ router/selection/escalation thật.
  Diagnostic không thay điểm hệ thống; sai route/clarification giữ mẫu số.
- Scorer 2.2 visible-fragment/group recall giữ nguyên; 36.000 UTF-8 text bytes.
  Gold/reference/case IDs không tham gia query, route, ranking hoặc selection.
- Answer: 50 × ba retrieval conditions, baseline ép nhánh nhưng giữ clarification,
  generator greedy/non-thinking/schema, source/verifier và repair giống Adaptive.
  Không lấy baseline retrieval-bypass làm full chatbot; không oracle winner.
- Judge DeepSeek độc lập theo adapter hiện hành nếu cấu hình hợp lệ: Citation,
  Reasoning, Conclusion và Strict 3/3, tách runtime verifier PASS. Candidate
  chưa human-reviewed: development/automated judgment, không legal accuracy.
- Lưu lỗi/no-answer/retries và mẫu số đầy đủ, tokens/calls/latency/context/paired
  per-case evidence. Judge/service failures không loại để tăng điểm.
- Khóa dataset/source/config/model hashes; checkpoint resume chỉ cùng inputs.
  Không tuning giữa run; bug mới cần run/version riêng.
- Artifact `tmp/t86/`, report `docs/operations/`. Modal đã được phép; stop GPU
  trong finally và xác nhận CLI container list sau live.

## Task slices

### T86A — Source-grounded pending clarification

- [x] RED tests tình huống tổng quát: slot không liên quan, known slot, conditional
  answer, slot thật sự cần, invalid evidence/quote; không thêm phrase regex.
- [x] Pre-gate chỉ đề xuất pending; router/retrieval chạy trước khi chặn. Giữ
  required khi slot ảnh hưởng kết luận, có excerpt thật và không thể trả hữu ích
  theo điều kiện. Schema/grounding errors fail closed; GENERAL/source guards giữ.
- Verify: focused clarification/workflow tests; ADR/spec/package README sync.

### T86B — Budgeted candidate union

- [x] RED test family ngoài merged cutoff được xét khi còn budget; nguyên clause/
  points, dedup, scope và document reservation không đổi.
- [x] Bỏ merged union[:family_limit]; per-query limit và số subqueries vẫn bounded.
  Không tăng context, không nhét toàn corpus; trace selected/deferred/bytes.
- Verify: BookRAG/packing tests, candidate-only không credit final context.

### T86C — Eval boundaries

- [x] Public retrieval/CLI ROUTER_ONLY; manifests/summary đúng diagnostic.
- [x] Public full workflow forced grounded branch với gate/verifier tương đương.
  Answer runner checkpoint, source-grounded retrieval score, independent judge.
- [x] Fake tests cho branch/gates, no-answer/failure, checkpoint mismatch, summary.
- Verify: pytest rag_engine/eval_harness/query_api; Ruff; mypy Python 3.12.

### T86D — Live + audit

- [x] Preflight counts/schema/config/source snapshot/hash.
- [x] 4 × 181 + 4 × 50 = 924 retrieval records; paired router benefit/clarification/
  candidate/packing misses; so T84/T85 cùng protocol.
- [x] 3 × 50 = 150 full answers: answer/citations/evidence/verifier/repair/judge.
  Không workflow/judge errors; 116 ANSWER và 34 ABSTENTION. Raw-v2 giữ nguyên.
- [x] Rescore saved contexts/audit hashes offline: 924 retrieval + 150 answer
  contexts, 171 frozen input hashes; audit PASS. Báo cáo đang bổ sung consistency-v3.
- [x] Tắt Modal, xác nhận container list rỗng, cập nhật task/status/report.
  Qwen GPU dừng 20:52:23; cleanup sau judge-only 20:58:05 xác nhận rỗng.

## Tiêu chí kết thúc và rủi ro

### T86E — Judge nhất quán trên input giống hệt nhau

Phát hiện trong lượt full-answer v2: Book/Adaptive của pilot-201 có cùng answer,
citations và judge context nhưng judge cho điểm khác nhau. Giữ nguyên lượt đo gốc;
không chọn chấm lại riêng baseline thua hoặc lấy điểm tốt nhất qua nhiều lần.

- [x] Test tái hiện bằng input synthetic, không mạng/benchmark: 6 RED do helper
  chưa tồn tại; chỉ thêm test trong lúc runtime/source của v2 đang khóa.
- [x] Bản evaluator tách biệt dưới `tmp/t86/evaluator-staging/packages/`:
  Synthetic reproduction và guard/CLI tests; staged full suite cuối
  **968 tests PASS**, Ruff/mypy staged PASS, prompt parity với frozen evaluator
  trên saved records. Chỉ promote bốn module sau v2 audit, không đổi source giữa run.
- [x] Review độc lập tìm/sửa durable receipt replay, interrupted attempt budget,
  link/nonregular output và orphan checkpoint manifest; cached score phải khớp
  receipt qua parser gốc. 48 focused tests PASS; mutation CLI guard bị tests bắt.
- [x] Hoàn tất 150 v2, audit frozen source/context/citations và retry lỗi retrieval
  có giới hạn trước khi thay evaluator. Dừng Modal và xác nhận inventory rỗng.
- [x] Tách identity theo toàn bộ prompt thực tế và canonical citation metadata.
  Chấm mỗi input khác biệt đúng một lần trong batch; input giống nhau dùng cùng
  kết quả, giữ caseId/stage và thứ tự. NO_ANSWER/failed không biến thành pass.
- [x] Runner judge-only dùng answer/context đã lưu, local source lookup, cùng
  model/prompt/settings/reference; không tạo workflow hoặc gọi Qwen/Modal.
  Artifact mới `tmp/t86/answer-scenario50-consistent-judge-v3/`, khóa hash lineage
  của manifest/journal v2, dataset/source/config và evaluator mới. Checkpoint
  theo input identity; bounded retry schema/service ở cấp input, không theo method.
  START fsync trước API, FINISH lưu response/error; resume replay receipt thay vì
  gọi lại thành công đã nhận. Request gián đoạn chiếm một trong tối đa hai attempts.
  Từ chối checkpoint thiếu manifest hoặc artifact link/nonregular/unsafe temp path.
- [x] Đo lại tất cả input khác biệt của đủ 150 records, map scores về đủ 50 mỗi
  variant. Báo cả raw-v2 và consistency-v3; không ghi đè điểm hoặc artifact cũ.
- Verify: focused RED→GREEN, pytest rag_engine/eval_harness/query_api, Ruff/mypy;
  audit identity/result mapping, denominators, lineage và không có Qwen calls.

**COMPLETE_WITH_LIMITATIONS**: 100 identities/78 judge API attempts, 150 mapped
records; all variants COMPLETE, lineage/unchanged source fields/same-input scores
audit PASS. Root 968 tests PASS, Ruff PASS, mypy 148 files PASS. Strict-v3
Book/Adaptive/Hybrid = 66%/66%/64%; không kết luận Adaptive vượt trội. 34 abstain
đã có đủ retrieval, cần xử lý arithmetic/repair trong lượt tiếp theo. Báo cáo:
[T86 kết quả cuối](../docs/operations/evidence-grounded-evaluation-20261005.md).

Đây là kiểm soát phương sai đánh giá, không chứng minh judge đúng ngữ nghĩa;
cần human review riêng. Không thay retrieval/generator/rubric dựa trên điểm.
[Quyết định](../docs/decisions/0055-consistent-judge-inputs.md).

Hoàn thành phép đo, không đặt acceptance là Adaptive phải thắng. Giữ clarification
thật sự cần, budget và fail-closed source/citation. Không gọi routing accuracy khi
chưa reviewed route labels; báo retrieval/cost theo branch thật.
Post-gate thêm call/evidence prompt ở pending cases; expanded union có thể thêm
nhiễu nên cần answer eval. Regex cũ vẫn là tín hiệu pre-gate; không thêm regex mới.
Cả hai datasets đã xem là development, cần reviewed independent test về sau.
Live/config/judge failures phải giữ artifact, báo cụ thể và cleanup GPU.
