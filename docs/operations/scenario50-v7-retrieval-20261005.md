# T87 — Retrieval Hybrid/BookRAG/Adaptive trên 50 câu v7

Yêu cầu ngày 05/10/2026. **COMPLETE_WITH_DATASET_LIMITATIONS**.
[Plan và verification](../../tasks/scenario50-v7-retrieval-plan.md).

**Cập nhật 06/10/2026:** [T88 đối chiếu đủ 50 câu với PDF gốc](gold-v7-source-review-20261006.md)
phát hiện lỗi đáp án/điều kiện và claim/support bên cạnh lỗi metadata. V7 chưa
đủ chất lượng làm gold; chỉ 4 câu chưa thấy lỗi C1 nội dung + nhóm căn cứ trọng
yếu, cả 50 cần sửa metadata. Các số dưới đây vẫn là kết quả kỹ thuật đối với
**nhãn v7 cũ**, chưa chứng minh đủ căn cứ pháp lý hoặc xếp hạng sau sửa gold.
Giữ input/output/scores T87 nguyên trạng; chưa rescore/rerun.

## Input và điều kiện chạy

- File gốc: `D:\KLTN\gen_question\data\gold-50-candidates-v7.json`.
  Copy nguyên bytes vào `tmp/t87/input/gold-50-candidates-v7.json`, không sửa
  question/nhãn/reference/quote, không thay file gốc.
- SHA-256: `a626d702f8bd81df9fc798ce9eaac2b941b596b20a49d7b55e06451ccf795862`.
- 50 unique case IDs/questions; 20 DIRECT và 30 SCENARIO_CALCULATION;
  56 unique required nodes đều resolve được về đúng logical document.
  0 câu trùng nguyên văn với pilot200/scenario50-v6; chưa kiểm độc lập theo họ
  tình huống hoặc tương đồng ngữ nghĩa. Tất cả CANDIDATE_UNREVIEWED.
- Chỉ **BOOKRAG_ONLY, ADAPTIVE, HYBRID_ONLY**, 50 câu mỗi loại. Book gọi planner
  Qwen thật; Hybrid dense + BM25 + RRF không gọi LLM; Adaptive qua
  clarification/router/nhánh được chọn và post-retrieval grounding thật.
  Không ROUTER_ONLY diagnostic, không generator/verifier/repair/independent judge.
- Runtime/prompt/config/index/corpus/model giữ nguyên sau T86. 172 frozen input
  hashes và source/input snapshots ở output riêng. QuestionContext rỗng;
  userContext.providedFacts/gold/reference chỉ dùng kiểm dữ liệu/scoring, không
  cấp cho router hoặc retrieval. Dữ kiện đã nêu trong question vẫn được dùng.
- Protocol **2.2-fragment-visible-context**, context budget 36.000 UTF-8 text
  bytes cho mọi variant. Final-context recall tính nhóm required-claim evidence
  đủ nội dung canonical hiện trong selected context. Recall@5/MRR@5 báo riêng;
  candidate union không nhận điểm final. Clarification/không evidence giữ mẫu số;
  service errors làm run INCOMPLETE, tối đa một lượt retry errors.

## Vấn đề dữ liệu — giữ nguyên và báo riêng

Full candidate JSON Schema **FAIL**, không gọi đây là input fully validated:
67 evidence entries có `legalLocation` dạng array, schema repo yêu cầu string.
67 `canonicalPdfPage` đặt 1 nhưng ngoài page range của node canonical. Các path
canonical đều khớp nguồn. Một quote (pilot-272, Điều 35/2022) chưa khớp nguyên
chuỗi canonical excerpt sau chuẩn hóa whitespace; chưa review ngữ nghĩa.

Các vấn đề này được lưu tại `tmp/t87/schema-audit.json` và
`tmp/t87/retrieval-v7/preflight.json`. Run vẫn **retrieval-scorable**: public
scorer dùng required-claim support groups → node IDs và canonical source
excerpts/fragments, không dùng candidate legalLocation/page/path/quote để cấp
coverage. Không sửa schema/labels để phù hợp kết quả. Source node tồn tại không
chứng minh claim/đáp án gold đúng, hoặc nhóm căn cứ đã đầy đủ về pháp lý.

## Kết quả

Đủ **150/150 records**, 50 mỗi loại; 150 attempts, **0 errors/retries**.
Tất cả READY, không bị chặn clarification; READY không đồng nghĩa đã đủ căn cứ.

| Điều kiện | Recall@5 | MRR@5 | Final-context recall | Đủ mọi nhóm căn cứ |
| --- | ---: | ---: | ---: | ---: |
| Hybrid-only | 69,00% | 0,497667 | 74,00% | 35/50 |
| BookRAG-only | 54,00% | 0,390333 | 84,00% | 40/50 |
| Adaptive qua router thật | 58,00% | 0,400333 | 82,00% | 39/50 |

Các recall là macro-average theo câu: số nhóm required-claim căn cứ đáp ứng đủ
chia tổng nhóm cần, sau đó trung bình 50 câu. Full-context xét toàn selected
context trong budget; Recall@5 chỉ xét 5 evidence units đầu. MRR@5 xét vị trí
hit căn cứ liên quan đầu tiên. Precision status INCOMPLETE cả ba do thiếu nhãn
relevance cho các đoạn ngoài gold; không tự gán chúng là negative.

**Book cao nhất về coverage toàn context; Hybrid tốt hơn ở top-5/rank.**
Adaptive không vượt Book trên v7. Final recall dưới 100% dù dùng nguyên runtime
đã cho 100% trên scenario50-v6; bộ này khác câu hỏi/nhãn/phân bố, không suy mức
overfit hoặc năng lực trả lời pháp lý chỉ từ chênh lệch điểm giữa hai datasets.

### Router, clarification và paired comparison

Adaptive: **42 Book routes / 8 Hybrid routes**, 0 router fallback, 0 escalation.
17 post-retrieval clarification-grounding calls đều không chặn cuối. Không ép
Adaptive thành Book-only hoặc dùng gold chọn nhánh tốt nhất.

| Paired final-context recall (50 câu) | Bên trái thắng | Bên phải thắng | Hòa | Delta trái − phải |
| --- | ---: | ---: | ---: | ---: |
| Adaptive vs Book | 0 | 1 | 49 | −2 điểm phần trăm |
| Adaptive vs Hybrid | 6 | 1 | 43 | +8 điểm phần trăm |
| Book vs Hybrid | 7 | 1 | 42 | +10 điểm phần trăm |

Adaptive và Book có cùng final recall 49 câu. Khác biệt duy nhất pilot-278
(câu hỏi học phí học lại): router chọn Hybrid; Adaptive/Hybrid recall 0 trong
khi Book 1. Đây là retrieval miss theo nhãn v7; không là nhãn routing gold
hoặc xác nhận pháp lý rằng đáp án/reference đúng. Không sửa router theo case này.

Theo loại câu, final recall DIRECT (20 câu) = 82,50% cho cả ba;
SCENARIO_CALCULATION (30 câu): Book 85,00%, Adaptive 81,67%, Hybrid 68,33%.
Phân loại từ dataset không phải nhãn độ khó hoặc chất lượng được duyệt độc lập.

### Các ca thiếu căn cứ

- Book: pilot-257/265/272/276/280/281/282/287/291/298.
- Adaptive: cùng Book, thêm pilot-278.
- Hybrid: pilot-252/253/257/259/265/271/272/274/276/278/281/282/287/291/298.

Missing claim groups/options và retrieval diagnostics đã lưu trong
`analysis.json`; selected text/node IDs/visible fragments có trong journal.
Giữ cả partial và zero recall trong mẫu số. Chưa review ngữ nghĩa của gold hoặc
phân tích/sửa từng miss trong T87.

### Chi phí query-time retrieval

| Điều kiện | Qwen calls | Total tokens quan sát | Max prompt một call | Median stage |
| --- | ---: | ---: | ---: | ---: |
| Book | 50 | 21.685 | 347 | 8,84 s |
| Adaptive | 134 | 336.367 | 16.249 | 16,14 s |
| Hybrid | 0 | 0 | 0 | 0,19 s |

Adaptive có 50 routing, 42 planning, 25 pre-clarification và 17 grounding calls.
Grounding dùng 239.875 tokens (**71,31%** total); gate sửa chặn nhầm nhưng còn
đắt. Total là cộng nhiều calls/câu, không context dùng chung. Usage đầy đủ cho
mọi observed calls; không tính billing GPU/cold-start hoặc dùng latency này làm
controlled throughput benchmark. Book và Adaptive max selected text 36.000 bytes,
Hybrid 35.998 bytes. Cold start engine làm request đầu chờ; không phát thêm
smoke query hoặc model call ngoài retrieval.

## Audit, tái lập và artifacts

Offline audit **PASS**: tính lại 150 saved scores/contexts bằng public scorer,
172 input hashes/snapshots khớp manifest/preflight, text budget không vượt,
summary khớp journal, original input vẫn byte-identical. Không có stage
generation/verification/repair/judge; audit không gọi mạng. Full schema vẫn
FAIL theo phần vấn đề dữ liệu, không được biến thành PASS nhờ metric audit.
144 runtime/config/index hashes so T86 giữ nguyên (`t86-runtime-parity.json`);
không tuning runtime/prompt/config/labels theo v7.

Chạy bằng CLI public trong [plan T87](../../tasks/scenario50-v7-retrieval-plan.md).
Verification source hiện hành kế thừa T86 968 tests/Ruff/mypy đã pass; không sửa
business logic nên không chạy lại suite hoặc viết test mô phỏng implementation.

`tmp/t87/retrieval-v7/` chứa `manifest.json`, `preflight-manifest.json`,
`preflight.json`, `source-snapshot/`, `cases.jsonl`, `report.json`,
`comparison.csv`, `analysis.json`, `audit.json`, `t86-runtime-parity.json`.
`tmp/t87/run-status.json`, `run.stdout.log`, `run.stderr.log` ghi vận hành.

## Giới hạn và kết thúc

Đây là phép đo retrieval theo nhãn candidate v7, không phải answer/legal accuracy,
không xác nhận held-out human-reviewed. Precision chưa đủ nhãn relevance. Không
chỉnh code/prompt/ranking/gold theo điểm v7; chưa xử lý các findings T86 về
arithmetic/repair/parent evidence. Không dùng việc tăng context hoặc lấy oracle
nhánh tốt nhất. Latency/cost theo sequential run, không là tải concurrency kiểm soát.

Driver finally graceful-stop container `ta-01M46G6JM6FBC2YTYN1AMTDXQR` của app
`edu-law-qwen35-4b`. Proof `tmp/t87/gpu-cleanup.json` tại
`2026-10-05T17:28:46.6921160Z` xác nhận `containersAfter: []`; CLI inventory
kiểm lại cũng `[]`. App vẫn deployed, có thể tự khởi container khi request mới.
Không gọi endpoint readiness/inference sau cleanup.
