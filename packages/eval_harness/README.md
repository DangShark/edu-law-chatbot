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
# Chấm bộ held-out đã khóa với errata (chỉ sửa gold, cấm đổi câu hỏi/nhãn): run làm trên bản khóa vẫn hợp lệ,
# report ghi meta.errata; chép judge-journal cũ vào --output để câu không đổi phát lại 0 call
uv run --offline python -m edu_law_eval.capability.cli score --dataset <bộ khóa> --commitment <commitment> --errata <errata-NN.json> --run <dir> --output <dir> [--live --judge-cap N]
# Chạy Adaptive hoặc arm ép nhánh (FORCED_HYBRID, FORCED_HIERARCHICAL); dừng nếu môi trường đổi khóa của profile đóng băng
uv run --offline python -m edu_law_eval.capability.cli run-adaptive --system ADAPTIVE --dataset <bộ khóa> --output <dir> --live --qwen-cap N
# Ghép các run cùng hệ thống (mỗi run một phần bộ đề), 0 call
uv run --offline python -m edu_law_eval.capability.cli merge-runs --dataset <bộ khóa> --run <dir> --run <dir> --output <dir>
```

- `AdaptiveRun.run(workflow, parallel=N)` chạy N câu cùng lúc (mặc định 1); `traces.jsonl` cạnh `records.jsonl` ghi
  router, kế hoạch planner, B4, nguồn dense/BM25 và token mỗi câu (`capability/run_trace.py`, không được chấm).
- `capability/context_replay.py`: `SavedContext` trả lại ngữ cảnh cuối của một run làm `EvidencePreparer`
  (`build_workflow_runtime(evidence_preparer=…)`), để đo lại bước sinh mà không truy xuất lại (F45.12).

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
