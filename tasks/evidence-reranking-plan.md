# T98 — Rerank căn cứ và ưu tiên bao phủ các ý hỏi

06–07/10/2026. COMPLETE / NEGATIVE_FRESH_CONFIRMATION. Depends T97; user đã yêu cầu triển khai và cho phép
Modal Qwen, dừng GPU sau sử dụng. Giữ Adaptive Hybrid/Book, corpus, QLoRA và ACD.

## Contract và acceptance

- Qwen chỉ nhận question và evidence đã chọn, không labels/reference/gold/caseId.
  Reranker chọn tối đa 10 units liên quan, phân tích 1–4 ý hỏi và trích quote
  nguyên văn cho mỗi unit được ưu tiên; loại proof ID/quote/facet không hợp lệ,
  gộp valid annotations cùng ID bằng union facets/max relevance, không nhân đôi.
  Schema/provider lỗi hoặc không còn valid proof giữ thứ tự cũ. Điều chỉnh parser
  sau lỗi contract v1/v2, trước có score, giữ prompt và không normalize quotes.
- Hai ablation: RELEVANCE, FACET_COVERAGE (greedy bổ sung ý hỏi chưa được phủ).
  Không ghép/cắt/tóm tắt evidence, không đổi score retrieval/provenance hoặc units;
  phần không được ưu tiên vẫn giữ nguyên. Không giảm final-context recall.
- Bước A: chấm lại toàn bộ 261 latest grounded records T97, chỉ rerank nhánh
  Hierarchy; Hybrid giữ nguyên. Input giống hệt nhận cùng response/checkpoint.
  Công khai fallback/errors/cost; không thử prompt theo score hoặc best-of.
- Bước B: opt-in runtime BookRAG nhận cùng reranker; mặc định DISABLED. Sau A,
  nếu có cải thiện Recall@5 không mất coverage, chạy mới 100 câu 201–300 qua ba
  conditions và router thật; đối chiếu routes, bytes, recall và token cost.
  Nếu A không có lợi, giữ disabled và báo kết quả âm, không bật âm thầm.
  Gate trước chấm A v3: ưu tiên FACET_COVERAGE nếu macro @5 tăng ở cả Book và
  Adaptive và full recall không giảm; nếu không thì RELEVANCE với cùng điều kiện;
  nếu cả hai không đạt, không chạy B/bật mặc định. Không chọn mode theo từng case.
- Bộ T97 là development đã xem, không phải held-out. Không tuyên bố answer
  accuracy; precision chưa exhaustive labels, token recall cần protocol riêng.

## Slices và verification

1. [x] Reranker/selector thuần + async provider, tests RED→GREEN: permutation,
   multi-facet, atomic units, unknown/duplicate IDs, quote/schema/provider failure,
   prompt isolation; default disabled và opt-in integration.
2. [x] Saved ablation API/CLI/wrapper: frozen hashes, canonical context rebuild,
   question-only input, checkpoint/resume identity, no original overwrite,
   paired per-case CSV/summary và protected-input verification.
3. [x] `uv run --locked --offline pytest packages/rag_engine/tests
   packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t98/pytest-complete
   -p no:cacheprovider`; ruff ba packages/apps wrapper; mypy rag/eval/query src.
4. [x] Freeze rồi Modal A, kiểm toàn record; dừng GPU bằng stop-containers.ps1
   trong finally và xác nhận inventory rỗng, kể cả nếu run lỗi.
5. [x] B theo gate ở trên, report/ADR/spec/README/status/task. Không sửa policy
   sau freeze theo case/score. Giữ kết quả cũ. Không commit chung local changes.

## Output

`tmp/t98/` cho checkpoints/results; report bền vững trong `docs/operations/`.
Không sửa data benchmark, corpus/index hoặc scorer. Target @5 tăng là hypothesis,
không cam kết số điểm chưa đo.

Checkpoint mới nhất: 992 offline tests PASS (74,37s), ruff PASS, strict mypy 150 source
files PASS, hai wrapper PowerShell syntax PASS. RED missing-module, rồi 10 tests
GREEN; RED integration 3 failures, rồi 13 GREEN; saved RED→4 GREEN. Runtime opt-in
giữ mặc định disabled. Code đã freeze trước live A; 159 Hierarchy records = 87
exact question/evidence inputs, share response cho Book/Adaptive khi giống hệt.

v1 dừng sau 5 FINISH FALLBACK + 1 interrupted START (recorded 56.551 tokens,
usage của interrupted call chưa biết), GPU after=[]. v2 một diagnostic input,
11.541 tokens, xác định repeated proof IDs và hai quotes không exact do newline;
GPU after=[]. Không có score mới được dùng. Parser v3 loại bad proof riêng, gộp
valid IDs/max relevance/union facets, quote exact vẫn strict. Replay offline v2
APPLIED: 9 raw/7 valid/2 rejected/2 merged, nguyên 42 units. 991 full tests PASS
sau fix; bổ sung include-non-grounded opt-in để B ghi đủ 100×3, 13 N/A không chấm.

A v3 COMPLETE: 87 calls/968.072 tokens, 76 applied/11 fallback; Book @5
89,27→90,80%, Adaptive 89,85→90,80%, full=100% giữ nguyên, Hybrid @5=95,40%.
Replay offline 87 receipts và 783 record identities PASS; 24 protected hashes
PASS, containersAfter=[]. Gate chọn FACET_COVERAGE đúng điều kiện đã chốt;
B mới 100×3 qua router bắt đầu 07/10/2026, không tuning sau score A.

B COMPLETE: 300 records/0 ERROR, 87×3 scored + 13×3 N/A. @5 Book 86,21%,
Adaptive 87,36%, Hybrid 95,40%; full 100%/100%/98,85%. Các routes, unit/text sets,
và thứ tự trước rerank trùng T97; khôi phục trên context B xác nhận rerank làm
giảm @5 3,07/2,49 đpt. 159 inputs trùng messages A nhưng decisions đổi; hậu kiểm
RELEVANCE từ decisions B cũng không cứu @5, không chọn lại mode theo score.
534 calls/2.676.017 tokens (rerank 181/2.024.895); wrapper exit=0, GPU after=[].
174 frozen hashes + 24 protected hashes/canonical score/permutation PASS.
Giữ DEFAULT DISABLED; implementation hoàn tất, hypothesis chưa đạt xác nhận
live. [Kết quả/giới hạn](../docs/operations/evidence-reranking-20261006.md).
