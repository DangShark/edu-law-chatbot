# Evaluation Harness

## Baseline lịch sử sau migration BookRAG

`edu_law_eval.legacy_retrieval` giữ Hybrid/Hierarchical-v4.2 để tái lập phép đo.
`legacy_workflow` giữ policy BOTH và bộ chọn evidence 4/12 của workflow lịch sử,
nhưng dùng chung generator/verifier hiện hành, không copy pipeline trả lời.
Hai namespace này không được API runtime import. Quality-check runner hiện gọi
runtime BookRAG và resolver của bundle mới; không còn đọc STANDARD_CONFIG online.
Phân biệt báo cáo candidate development với held-out/gold đã duyệt.


## Scorer T50A/T50C trên fixture/development

`src/edu_law_eval/retrieval_scoring.py` là scorer thuần cho requirement groups
`anyOf`/`allOf`. Recall@5, MRR@5 và Context Precision@5 vẫn chỉ dùng tối đa năm
unit đầu để so sánh công bằng; `finalContextRecall` đo riêng coverage trên toàn bộ
context thật sự gửi generator. `FinalContextUnit.text` phải là
text thực sự gửi generator **sau** khi cắt budget; `coveredExcerpts` chỉ được tính
khi excerpt còn nguyên trong text đó. `score_retrieval_case` trả Recall@5, MRR@5
và fixed-slot Context Precision@5; unit chưa có nhãn relevance làm Precision
`INCOMPLETE`, không biến thành 0. `summarize_retrieval` lấy trung bình theo case.
Đây là protocol group-recall mới, không thay hoặc so trực tiếp với pilot ID-recall
v1–v5 đã lưu.

`src/edu_law_eval/answer_judge.py` nhận một `JudgeInput` đã review, ẩn tên cấu
hình/model sinh và chấm pointwise Citation/Reasoning/Conclusion 0/1. Metadata
citation được đối chiếu với Clean Tree qua `SourceLookup` trước khi gọi judge;
invalid citation buộc Citation=0. Expected non-grounded là `NOT_APPLICABLE`,
grounded không có answer là `NO_ANSWER` với ba điểm 0, còn lỗi provider/JSON sau
hai lần thử là `EVALUATION_FAILED` và làm summary `INCOMPLETE`. PRE_VERIFIER và
POST_VERIFIER luôn tổng hợp riêng. Runtime `CitationVerifier` không phải judge này.

`src/edu_law_eval/judge_provider.py` tạo `DeepSeekChatSettings` riêng cho judge:
API chính thức `deepseek-flash`, non-thinking, `temperature=0`, `max_tokens=2048`.
Có thể truyền settings vào `DeepSeekOpenAIChatClient` rồi truyền provider đó vào `AnswerJudge`;
`judge_config_manifest` chỉ chứa model/decoding/prompt SHA-256, không có API key.
Không có CLI tự động gọi live trong lát này. Unit test dùng fake provider và
HTTP mock, không đọc `.env` hoặc gọi mạng.

Code scorer nằm trong `packages/eval_harness/`, test trong `tests/`. Test/nháp
ghi `tmp/`; báo cáo đánh giá đã khóa về sau ghi `data/reports/` kèm manifest/hash
theo T50. Chưa có gold QA/T59 protocol/T59A human calibration đã khóa, nên các
scorer này **chưa tạo kết quả benchmark cuối**.

## Development quality check 40 câu

Lệnh dưới đây lấy mẫu phân tầng 40 candidate bằng seed cố định, chạy chatbot hiện
hành, chấm Recall@5 trên đúng evidence context cuối và gọi judge độc lập để chấm
Citation/Reasoning/Conclusion cùng Strict 3/3 ở stage `POST_VERIFIER`:

```powershell
uv run edu-law-eval development-quality-check `
  --candidates data/benchmarks/gold-pilot-200-candidates.json `
  --output-dir tmp/development-quality-check-40-seed-20260925 `
  --seed 20260925 `
  --env-file .env `
  --confirm-live-api
```

Lệnh có gọi API thật và checkpoint từng case vào `case-results.jsonl`; chạy lại cùng
thư mục sẽ bỏ qua case đã hoàn tất. `sample-manifest.json` lưu seed, hash nguồn và
độ phủ; `report.json` và `summary.md` là kết quả tổng hợp. Vì nguồn vẫn là
`CANDIDATE_UNREVIEWED`, output chỉ là chẩn đoán development, không được gọi là
benchmark cuối hoặc tự đổi trạng thái candidate. Context Precision@5 để
`INCOMPLETE` khi chưa có nhãn relevance cho các unit không thuộc gold.

Nếu report có `EVALUATION_FAILED`, chấm lại đúng answer/context đã checkpoint mà
không gọi lại chatbot:

```powershell
uv run edu-law-eval retry-development-quality-judges `
  --output-dir tmp/development-quality-check-40-seed-20260925 `
  --env-file .env `
  --confirm-live-api
```

Lượt retry dùng tối đa ba attempt mỗi case và ghi `judgeRetry` vào `report.json`.

Nếu judge báo `INPUT_TOO_LARGE`, phải chấm lại **toàn bộ answer outputs** bằng cùng
policy context giới hạn, không chỉ chấm lại các case lỗi:

```powershell
uv run edu-law-eval rejudge-development-quality-answers `
  --output-dir tmp/development-quality-check-40-seed-20260925 `
  --env-file .env `
  --confirm-live-api
```

Policy `FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE` giữ final top-5 dùng cho retrieval và
thêm mọi unit mà answer thực sự trích dẫn để deterministic citation validation không
đánh sai citation ngoài top-5. Report ghi tên policy, lý do và số context unit từng case.

Các lần chạy v1–v4.1 cần `output/archives/legacy-processed/` (local/ignored).
Config/R2 lock lịch sử không đổi hash; đường dẫn artifact truyền qua CLI phải
trỏ đến archive. Xem ADR-0028 và `data/README.md`.
Report v1–v4.1 đã chuyển đến `output/archives/legacy-reports/` (ADR-0029).
CLI mặc định đọc report lịch sử từ đây và ghi kết quả chạy lại vào `tmp/`;
không ghi đè snapshot đã khóa.

## Pilot matched reranker trước benchmark (ADR-0022)

```powershell
$env:HF_HUB_OFFLINE='1'
uv run edu-law-eval hierarchical-pilot `
  --standard-config configs/retrieval/standard-v1-3.yaml `
  --development-manifest data/benchmarks/development-v1-1.manifest.json `
  --hierarchical-config configs/retrieval/hierarchical-v4-2-v1-3-matched.yaml `
  --graph data/processed/clean-graph-v4-2.json `
  --mapping data/processed/entity-tree-mapping-v4-2.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/review-correction-v4-2.json `
  --output tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched.json
```

Dùng model cache/index đã có, không gọi LLM API. Lần repeat đổi output thành
`tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched-repeat.json`; control dùng
config `hierarchical-v4-2-v1-3.yaml` và output
`tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-control.json`. So sánh bằng:

```powershell
uv run edu-law-eval compare-hierarchical-pilots `
  --baseline tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-control.json `
  --candidate tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched.json `
  --output tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-comparison.json
```

Không dùng các lệnh này để phê duyệt R2. Khi thư mục pytest mặc định bị Windows
khóa, dùng `--basetemp=tmp/matched-reranker-tests -p no:cacheprovider`; các test
publication yêu cầu output dưới vùng `tmp/` được phép, không dùng thư mục tùy ý.

## Graph v5 matched development (ADR-0023)

Giữ nguyên Standard/index/Tree và các tham số matched v4.2; chỉ đổi binding
Graph/Mapping/Redirect sang v5:

```powershell
uv run edu-law-eval hierarchical-pilot `
  --standard-config configs/retrieval/standard-v1-3.yaml `
  --development-manifest data/benchmarks/development-v1-1.manifest.json `
  --hierarchical-config configs/retrieval/hierarchical-v5-v1-3-matched.yaml `
  --graph data/processed/clean-graph-v5.json `
  --mapping data/processed/entity-tree-mapping-v5.json `
  --redirects data/processed/entity-redirects-v5.json `
  --isolate-audit data/graph_extraction/bookrag-v5/er-runs/a905a8c1afba79f1/review/ownership/f807898714829003/isolate/final-review.json `
  --output tmp/hierarchical-rag-pilot-v5-embedding-v1-3-matched.json
uv run edu-law-eval compare-hierarchical-pilots `
  --baseline tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3-matched.json `
  --candidate tmp/hierarchical-rag-pilot-v5-embedding-v1-3-matched.json `
  --output tmp/hierarchical-rag-pilot-v4-2-v5-embedding-v1-3-comparison.json
```

Repeat chỉ đổi tên output thành `hierarchical-rag-pilot-v5-matched-repeat.json`;
hai run có cùng result signature. Trên 16 grounded dev, Recall@5 v5 = 0,7500,
v4.2 matched = 1,0000; comparison `REVIEW_REQUIRED` với 5 hồi quy. Đây là
đánh giá truy hồi development, không phải gold QA hay phê duyệt R2 mặc định.

## Chạy bộ sửa lỗi review v4.2

```powershell
uv run edu-law-eval hierarchical-pilot `
  --standard-config configs/retrieval/standard-v1-3.yaml `
  --development-manifest data/benchmarks/development-v1-1.manifest.json `
  --hierarchical-config configs/retrieval/hierarchical-v4-2-v1-3.yaml `
  --graph data/processed/clean-graph-v4-2.json `
  --mapping data/processed/entity-tree-mapping-v4-2.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/review-correction-v4-2.json `
  --output tmp/hierarchical-rag-pilot-v4-2-embedding-v1-3.json
```

Manifest development v1.1 chỉ đổi liên kết Tree sau migration đã chứng minh ID và
local text giữ nguyên; 22 câu và nhãn review vẫn là bộ development cũ, không có
benchmark mới. `--isolate-audit` trong lệnh này khóa review correction thay cho
isolate plan lịch sử; không ngụ ý review toàn bộ graph.

Metric hiện hành: exact required evidence hoặc `coveredNodeIds` do retriever đưa
vào text; không tính node con bất kỳ là đủ evidence của node cha. Acceptable
evidence được tính relevance/MRR, không tự thay các required evidence của Recall.
Đây là retrieval coverage, không phải Citation/Reasoning/Conclusion Score của
câu trả lời. Không so trực tiếp metric mới với các report dùng prefix matching
mà bỏ qua thay đổi giao thức. Config Graph/Mapping/Tree/redirect không khớp sẽ
bị chặn trước khi mở Qdrant/encoder.

Package định nghĩa schema development/benchmark/SFT và kiểm tra leakage giữa các
split. Development set được phép dùng để chọn cấu hình; benchmark sau khi khóa chỉ
được dùng cho final evaluation.

T20 dùng pilot so sánh chunk/dense/lexical/fusion trên development set. T22 chạy
direct retrieval report trên Qdrant index đã khóa; cả hai report dẫn xuất nằm trong
`data/reports/` và không được dùng benchmark test.

T30 chạy paired pilot Standard–Hierarchical và chỉ chấp nhận split `DEVELOPMENT`:

```powershell
uv run edu-law-eval hierarchical-pilot
```

Report tách Recall@K, relevance MRR và structural-context MRR; mỗi evidence giữ
node/trang/retrieval trace. Result signature khóa config, graph/mapping, index
manifest, dependency và implementation nhưng loại latency để rerun có thể so sánh.
Review mẫu R2 nằm tại `docs/status/r2-pilot-review.md`.

R2-v2 chạy trên Graph v4.1 và khóa cả redirect/selective cleanup plan trong result
signature:

```powershell
uv run edu-law-eval hierarchical-pilot `
  --hierarchical-config configs/retrieval/hierarchical-v4-1.yaml `
  --graph output/archives/legacy-processed/clean-graph-v4-1.json `
  --mapping output/archives/legacy-processed/entity-tree-mapping-v4-1.json `
  --redirects data/graph_extraction/entity-redirects-v4-1.json `
  --isolate-audit data/graph_extraction/selective-isolate-cleanup-plan-v4-1.json `
  --output tmp/legacy-reports/hierarchical-rag-pilot-v4-1.json
uv run edu-law-eval compare-hierarchical-pilots
```

Hai lần chạy v4 phải giữ cùng result signature; latency được báo nhưng không thuộc
signature. Review nằm tại `docs/status/r2-v2-pilot-review.md`, còn khóa kỹ thuật
`configs/retrieval/r2-lock-v2.json` giữ trạng thái `READY_FOR_USER_APPROVAL` cho
tới khi người thực hiện phê duyệt.

## Kiểm tra

```powershell
uv run pytest packages/eval_harness/tests -q
uv run ruff check packages/eval_harness
uv run mypy packages/eval_harness/src
```
