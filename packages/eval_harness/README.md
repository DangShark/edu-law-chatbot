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
```

## Thành phần khác

| Module | Vai trò |
|---|---|
| `answer_judge.py`, `behavior_judge.py`, `judge_provider.py` | Judge DeepSeek |
| `paired_statistics.py` | So cặp, bootstrap theo cụm |
| `retrieval_scoring.py`, `retrieval_benchmark.py` | Recall theo node hoặc node cha ([ADR-0117](../../docs/decisions/0117-retrieval-recall-only-node-or-ancestor.md)) |
| `scope_probe.py` (`edu-law-eval scope-probe`, `scope-probe-qwen-only`) | Đo bước phạm vi văn bản trên bộ `data/benchmarks/scope-probe-v*.json` (khóa sha256) và v2.3 ([ADR-0122](../../docs/decisions/0122-scope-extraction-regex-and-qwen.md)) |
| `router_reach.py` (`edu-law-eval router-reach`), `router_counterfactual.py` | F29: hạng của Điều gold trong danh sách router (0 call) và phép thử đối chứng bỏ Điều gold khỏi truy xuất ([ADR-0123](../../docs/decisions/0123-router-v10-1a-no-article-rule.md)) |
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
