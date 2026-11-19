# Evaluation Harness (`edu_law_eval`)

## Bộ chấm chung capability-v1 (ADR-0121)

`edu_law_eval.capability` chấm Adaptive và bốn baseline (ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG, RAPTOR) bằng
cùng một cách, trên bộ capability-v1 đã khóa (nằm ngoài repo).

- Hệ thống chỉ xuất thư mục run `capability-run-v1` (`run-manifest.json` + `records.jsonl`).
- Chỉ số chính là judge ADR-0119 (citation, reasoning, conclusion 0/1; Overall = trung bình), profile
  `REQUIRED_CLAIMS_V1` (prompt LEGACY cộng danh sách claim REQUIRED).
- T9 chấm bằng `MeaningJudge` (`T9_MEANING_SYSTEM`): câu trả lời mang nghĩa không đủ căn cứ thì 1, ngược lại 0.
- Trích dẫn được tách từ văn bản người dùng thấy bằng một parser chung cho mọi hệ thống; mọi Điều được nhắc phải có
  trong ngữ cảnh đã đưa cho LLM.
- Chỉ số phụ: recall căn cứ bắt buộc trong ngữ cảnh cuối, độ đúng nhánh của router (chỉ Adaptive).

Chi tiết và giới hạn: [spec](../../docs/specs/capability-v1-scoring-spec.md).

```bash
# Kiểm một run theo contract, 0 call
uv run --offline python -m edu_law_eval.capability.cli validate --dataset <bộ khóa> --run <dir> ...
# Chấm; không có --live thì chỉ phát lại journal judge
uv run --offline python -m edu_law_eval.capability.cli score --dataset <bộ khóa> --run <dir> ... --output <dir> [--live --judge-cap N]
# Chạy Adaptive hoặc arm ép nhánh (FORCED_HYBRID, FORCED_HIERARCHICAL); dừng nếu môi trường đổi khóa của profile đóng băng
uv run --offline python -m edu_law_eval.capability.cli run-adaptive --system ADAPTIVE --dataset <bộ khóa> --output <dir> --live --qwen-cap N
# Ghép các run cùng hệ thống (mỗi run một phần bộ đề), 0 call
uv run --offline python -m edu_law_eval.capability.cli merge-runs --dataset <bộ khóa> --run <dir> --run <dir> --output <dir>

# Chỉ truy xuất ép Hierarchical (không sinh, không judge; ~6–7 call Qwen/câu), F49.2a
uv run python -m edu_law_eval.capability.cli probe-hierarchical --dataset <bộ khóa> --commitment <commitment> --case-ids <subset> --output <dir> --live --qwen-cap 850 --parallel 4
```

- `AdaptiveRun.run(workflow, parallel=N)` chạy N câu cùng lúc (mặc định 1); `traces.jsonl` cạnh `records.jsonl` ghi
  router, kế hoạch planner, B4, nguồn dense/BM25 và token mỗi câu (`capability/run_trace.py`, không được chấm).
- `capability/context_replay.py`: `SavedContext` trả lại ngữ cảnh cuối của một run làm `EvidencePreparer`
  (`build_workflow_runtime(evidence_preparer=…)`), để đo lại bước sinh mà không truy xuất lại (F45.12).
- `capability/retrieval_probe.py` (F49.2a): lượt chỉ truy xuất qua `AdaptiveWorkflow.retrieve(bookrag_only=True)`;
  `probe.jsonl` ghi ngữ cảnh trả lời, recall căn cứ (luật của bộ chấm) và gói Hier trước khi cắt theo nguồn từng đơn vị;
  `packs.jsonl` giữ nguyên gói đó. `capability/pack_replay.py` cắt lại gói đã lưu (ngân sách, B4) với 0 call;
  phát lại với cấu hình phục vụ phải ra đúng ngữ cảnh của probe (`matches_probe`).
  `capability/selection_replay.py` (`cli replay-evidence-set`) chạy lại riêng bước Qwen chọn căn cứ trên gói đã
  lưu (1 call/câu) rồi cắt và chấm như trên. Thí nghiệm B1 (dành chỗ cho walk) và B2′ (`QWEN_V3_BUDGET`/`RANK`)
  đã đo bằng các công cụ này, không đạt và đã gỡ (F49.2c/d, 19/11).

## Thành phần khác

| Module | Vai trò |
|---|---|
| `answer_judge.py`, `behavior_judge.py`, `judge_provider.py` | Judge DeepSeek |
| `paired_statistics.py` | So cặp, bootstrap theo cụm |
| `retrieval_scoring.py`, `retrieval_benchmark.py` | Recall theo node hoặc node cha ([ADR-0117](../../docs/decisions/0117-retrieval-recall-only-node-or-ancestor.md)) |
| `t140_dev_answer.py`, `t140_dev_retrieval.py` | Hàm dùng chung mà adapter capability gọi |
| `legacy_workflow/`, `legacy_retrieval/` | Engine/retriever đời đầu, chỉ làm fixture cho test lõi của `rag_engine` |
| `cli.py` (`edu-law-eval`) và các module còn lại | Hạ tầng đánh giá đời trước (protocol, pilot, so sánh baseline) mà CLI và test còn dùng |

Harness của từng thí nghiệm phát triển (T140–T167) và chuỗi dựng benchmark v2.x đã gỡ khỏi bản này; chúng còn trong tag
Git `dev-history-20261113`.

## Kiểm tra

```bash
uv run pytest packages/eval_harness/tests -q
uv run ruff check packages/eval_harness
uv run mypy
```
