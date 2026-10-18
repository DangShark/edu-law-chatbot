# T83 — Paired BookRAG-only và Adaptive qua router thật

Ngày 04/10/2026. Người dùng làm rõ điểm retrieval chính phải thuộc toàn hệ thống
Adaptive Hybrid + Hierarchy/BookRAG theo nhánh router chọn. Bảng T82 là ablation
ép Hybrid, không thay kết quả hệ thống. Không đổi model/corpus/kiến trúc/QLoRA.

## Phạm vi và acceptance

Yêu cầu mới 04/10: chạy cả hai biến thể trên cùng **181/200 grounded cases**.
Người dùng đã cho phép khởi chạy Modal Qwen. 19 behavior cases chỉ ghi danh sách
loại trừ, không chạy. Không gọi generator/verifier/judge.

- `BOOKRAG_ONLY`: bỏ clarification/router, mọi câu vào BookRAG với LLM planner;
  vẫn giữ scope suy ra từ question và context budget production 36.000 bytes.
- `ADAPTIVE`: chính sách production đầy đủ như các acceptance dưới đây.

- Mọi question/context đi qua clarification và LLM router production; không ép
  Hybrid/BookRAG, không lựa chọn nhánh theo nhãn hoặc lấy kết quả tốt hơn.
- Scoring dùng selected evidence cuối sau scope/coverage/context budget và
  escalation thực sự xảy ra. Không dùng candidates thay context generator.
- Lưu initial/final route, escalation, candidate IDs, nguyên selected text/node
  IDs, timing/token, input/config/prompt/source hashes và per-case scores.
- Chấm 181 expected grounded theo group Recall@5/MRR@5/finalContextRecall;
  19 expected behavior cases loại trừ theo yêu cầu. Grounded bị route sai không được loại;
  service failure phải có trạng thái và làm kết luận run chưa hoàn chỉnh.
- Không cấp benchmark labels/referenceAnswer cho router/planner. Không sửa source,
  index, candidateStatus hoặc đáp án để tăng điểm. CANDIDATE_UNREVIEWED vẫn là
  development diagnostic, chưa là human-reviewed gold/baseline winner.
- Metric chính tổng hợp theo case; breakdown từng nhánh chỉ dùng phân tích.

## Bước thực hiện

1. [x] Audit phép đo T82 và runner hiện có; sửa nhãn/phạm vi bảng báo cáo.
2. [x] Khóa protocol retrieval qua router đúng luồng sản phẩm.
3. [x] Retrieval-stage capture public dùng chung production policy, nếu cần đo
   riêng Tầng 2 mà không sinh/verify/judge toàn bộ answer; không copy engine.
4. [x] Tests offline: Hybrid, BookRAG, escalation, route sai/clarification,
   provider error; kiểm selected context và scoring/denominator.
5. [x] Chạy development retrieval qua router thật trên tập cố định; checkpoint,
   manifest/hash, report toàn hệ thống và breakdown; kiểm GPU zero sau run.

## Verification

Đã audit `_run_case` tại `development_quality_check.py`: gọi public
`runtime.workflow.run`, lấy `run.audit.final_evidence`; runner hiện mặc định 40
câu và còn gọi answer/judge. T82 `tmp/t82/evaluate_retrieval.py` gọi thẳng Hybrid,
không router. Chưa chạy live 200 câu trong lượt làm rõ protocol.

Kiểm tài liệu: `git diff --check`; đối chiếu pipeline với `workflow/engine.py`
và scope metric với `retrieval_scoring.py`. Lệnh test/CLI cho capability mới
phải bổ sung vào task/README khi có implementation thật, không ghi lệnh giả.

Lệnh kiểm tra:

```powershell
New-Item -ItemType Directory -Force tmp/t83 | Out-Null
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t83/full-tests -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1
```

Checkpoint `tmp/t83/retrieval-bookrag-adaptive-20261004/`: manifest input/code hashes,
append-only `cases.jsonl` chứa text cuối và attempts, `report.json` tổng hợp.
Resume chỉ nếu hash giữ nguyên; `-RetryErrors` chạy lại lỗi dịch vụ, giữ attempt cũ.

Kết quả: 181/181 mỗi biến thể, 362 lượt, 0 provider errors/0 retries.
BookRAG-only Recall@5/MRR@5/finalContextRecall =
0,585313/0,307274/0,950967; Adaptive = 0,749908/0,659392/0,928407.
Adaptive 112 Hybrid, 64 BookRAG, 5 clarification score 0, 0 escalation.
19 focused và 800 broader tests PASS; Ruff/mypy 141 files PASS.
Offline audit tính lại 362 saved scores khớp, mọi input hashes giữ nguyên,
context ≤36.000 bytes, không generation/verifier calls. GPU đã dừng graceful;
Modal container list `[]` sau run. [Báo cáo](../docs/operations/retrieval-comparison-20261004.md).

Status: **COMPLETE**.
