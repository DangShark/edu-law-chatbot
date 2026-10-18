# T99 — Cải thiện retrieval bằng Vietnamese_Reranker

07/10/2026. COMPLETE / NEGATIVE_SAVED. User yêu cầu lập kế hoạch rồi thực hiện; live Modal được
cho phép trong phạm vi thí nghiệm này. [ADR-0057](../docs/decisions/0057-vietnamese-cross-encoder-reranking.md).

## Mục tiêu và ranh giới

Kiểm tra liệu AITeamVN/Vietnamese_Reranker cải thiện thứ tự căn cứ của Adaptive
qua router thật. T98 Qwen listwise vẫn DISABLED. Giữ ba logical documents,
index/embedding/gold/scorer 2.2, router/clarification/citation verifier, QLoRA và ACD.
Không regex theo benchmark, không đổi units hoặc gom toàn điều để tăng @5.
Bộ 300 đã được dùng phát triển; không coi việc chia lại là held-out.

## Các bước và verification

1. [x] **Offline diagnostic:** API eval chẩn đoán khả năng phủ gold bằng tối đa
   năm units trong saved context T97, cùng canonical scorer. Tìm có giới hạn
   5.000 subsets/case; đạt full-context coverage thì optimum đã được chứng minh;
   nếu hết giới hạn, báo lower/upper bounds, không gọi đó là exact oracle. Báo
   các nhóm thiếu, độ dài/unit và hash nguồn; tests cho all-of/any-of, evidence
   phân tán, dedup và giới hạn tìm kiếm. Không network/model.
2. [x] **Contract + host:** thêm scorer pairwise độc lập trong rag_engine và
   app thật `apps/modal_reranker/`. Pin model revision
   `f536976248403314225d7fdfdbc87f0e9516a54e`; classifier float32/eval/inference_mode,
   CUDA L4, batch 2. Query tối đa 256 tokens, pair tối đa 2304 kể special tokens,
   passage window tối đa 2048, overlap 256, aggregate MAX (không cộng điểm theo
   số cửa sổ). Không truncate query/evidence âm thầm. Score mọi cửa sổ hoặc trả
   lỗi rõ; text dùng cho generation luôn nguyên vẹn. Auth dùng Secret host đã
   có, không in token; min=0/max=1/idle=60s. Tests fake tokenizer/backend/client,
   auth, bounds, finite scores, model identity, coverage tail và permutation.
3. [x] **Saved paired ablation:** trước API rebuild đủ 261 T97 contexts/scores;
   freeze source/code/host contract. Sáu điều kiện = ba methods × ORIGINAL/
   VIETNAMESE_RERANKER. Exact model inputs dùng chung receipt; START/FINISH
   fsync, interruption không retry theo score. Giữ fallback trong denominator.
   Báo @5/MRR/full, paired wins/losses/CI, score-window/token/latency. Synthetic
   host smoke + repeated identical input trước toàn batch. Stop/verify GPU finally.
4. [x] **Runtime + fresh confirmation:** scorer opt-in sau selection/escalation
   trước clarification grounding/generation, dùng cùng question gốc cho cả hai
   nhánh. DEFAULT DISABLED; không cùng bật T98. Freeze code trước batch mới.
   Gate trước xem scores: saved Adaptive @5 > ORIGINAL, Book >= ORIGINAL,
   full-context recall không giảm từng case, không unresolved host failures.
   Nếu không đạt gate: bỏ qua lượt live mới, ghi NEGATIVE_SAVED, giữ off.
   Nếu đạt: đo mới đủ 100 câu 201–300 × ba methods, 87 grounded chấm/13 N/A,
   qua router thật. Lưu inputEvidenceIds/scores để rebuild counterfactual trên
   chính context mới; báo route/coverage changes riêng. Stop cả hai apps finally.
5. [x] **Kết luận + quality gates:** focused tests, toàn rag/eval/query tests,
   ruff, strict mypy Python3.12, PowerShell parse, canonical score/hash/permutation
   audit, container inventory zero. Cập nhật report/status/task/README/layout.
   Implementation/experiment COMPLETE không có nghĩa thắng baseline hoặc promote.

## Sau gate fresh (conditional, không thực hiện nếu kết quả âm)

Gate saved không đạt: fresh B và các phase answer/budget **SKIPPED_BY_GATE**,
không đánh dấu các phép đo đó đã chạy. A đủ522records/174requests/zero failures;
@5 Book89,27→72,22%, Adaptive89,85→76,25%, Hybrid95,40→94,25%; full giữ nguyên.
1.036 tests, lint/types/parse và164hash/522canonical/permutation checks PASS.
Smoke và A đã verify cả hai GPU apps zero. Default vẫn DISABLED.
[Report và nguyên nhân](../docs/operations/vietnamese-reranker-20261007.md).

Nếu fresh tái hiện lợi ích mà không mất coverage: lập checkpoint riêng cho
rerank-before-budget-selection và curve 8/16/24/36 KB, atomic legal families và
dependencies không bị cắt. Không tự chọn budget hoặc weights theo từng gold case.
Sau đó full-answer comparison trên fixed evidence, cùng Qwen/prompt/decoding/judge.
Đây là giai đoạn phụ thuộc bằng chứng, không thay đổi đồng thời trong T99 đầu.
Held-out mới/human review cần input riêng; không bịa dữ liệu mới hoặc tự nâng
candidate approval. ACD là ablation generation về sau.

## Lệnh

```powershell
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t99/pytest -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api apps/modal_reranker
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Mọi benchmark output/cache/checkpoint trong `tmp/t99/`; weights trong Modal Volume.
Không commit/reset/stash working tree có nhiều thay đổi sẵn. CLI chỉ gọi API package.
