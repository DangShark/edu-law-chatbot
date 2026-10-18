# T85 — Retrieval Hybrid/BookRAG/Adaptive trên scenario-50 v6

Ngày 05/10/2026. **COMPLETE_WITH_LIMITATIONS**: đủ 50 câu cho mỗi biến thể,
150 records, không lỗi dịch vụ/retry; audit scores/hashes/snapshot PASS.
Container Modal đã dừng graceful và kiểm app container list `[]`.
[Protocol khóa trước run](../../tasks/scenario-50-retrieval-evaluation-plan.md).

Review nguồn T90 (06/10/2026): [v6 chưa đủ gold nguyên trạng](gold-v6-source-review-20261006.md).
43 đáp án PASS/7 PARTIAL, C1 kèm claims/bằng chứng 29 PASS/21 cần sửa; các số
dưới đây giữ nguyên theo nhãn v6 cũ, không coi là xác nhận chất lượng pháp lý.

[Phân tích hướng tiếp theo: giữ Adaptive, Book-only và ACD](retrieval-strategy-direction-20261005.md)
là proposal nghiên cứu; chưa đổi kiến trúc hoặc triển khai decoder.

## Input và cách đo

- Dataset nguyên bản `data/benchmarks/gold-scenario-50-candidates-v6.json`:
  SHA-256 `55372c5306080dc7db4bfaa1deb7467658b251f17fc05d60b213857e7684034c`.
  50 SCENARIO_CALCULATION, 118 requirement groups, 58 unique required node IDs;
  cả 50 CANDIDATE_UNREVIEWED, không có split. Không trùng nguyên question với
  pilot 200; điều này không chứng minh không trùng ý/paraphrase hoặc held-out.
- Giữ runtime/prompt/config/index/scorer sau T84 trong toàn run. Không sửa
  heuristic theo dataset mới; lỗi phủ định đã báo trong audit T84 vẫn chưa sửa.
  ACD/QLoRA và corpus bất biến không thay đổi.
- **Hybrid-only**: ép nhánh dense + BM25 + RRF, bỏ clarification/router/planner.
  **BookRAG-only**: ép BookRAG và gọi planner Qwen thật.
  **Adaptive**: clarification → router Qwen thật → nhánh được chọn → selection/
  escalation production. Không chọn nhánh theo gold hoặc lấy kết quả tốt hơn.
- Public runner dùng question và QuestionContext rỗng như run trước. Dữ kiện
  trong question được phân tích; các trường gold providedFacts/applicability/
  sourceSearchPlan/referenceAnswer/requiredClaims không đưa vào runtime.
  Case ID chỉ nằm trong correlation request_id, không điều khiển retrieval.
- Cùng protocol **2.2-fragment-visible-context**, ngân sách **36.000 UTF-8
  text bytes**; metadata không tính vào budget. Chỉ credit nguồn thực sự hiện
  trong selected text, không credit candidate hoặc ARTICLE heading đơn thuần.
- Dừng trước generation/verifier. Clarification vẫn giữ denominator 50 và
  context rỗng có retrieval score 0. Đây không phải phép đo trả lời/pháp lý.

## Kết quả trên toàn bộ 50 câu

| Biến thể | Recall@5 | MRR@5 | Final-context recall | Câu đủ mọi nhóm |
| --- | ---: | ---: | ---: | ---: |
| Hybrid-only | 0,960000 | **0,934000** | 0,980000 | 49/50 |
| BookRAG-only | **0,963333** | 0,880667 | **0,986667** | **49/50** |
| Adaptive qua router thật | 0,633333 | 0,600667 | **0,646667** | **32/50** |

Final-context recall là trung bình tỷ lệ nhóm requirement tìm đủ trên mỗi câu,
khác tỷ lệ câu đủ mọi nhóm. Vì vậy Adaptive 64,67% và 32/50 không mâu thuẫn:
32 câu đủ, 1 câu đủ 1/3 nhóm và 17 câu context rỗng.
Precision@5 vẫn INCOMPLETE do thiếu exhaustive relevance labels.

Paired final-context recall, cùng 50 câu:

| So sánh | Chênh lệch điểm phần trăm | Thắng / thua / hòa |
| --- | ---: | ---: |
| BookRAG − Hybrid | +0,6667 | 1 / 0 / 49 |
| Adaptive − Hybrid | **−33,3333** | 1 / 17 / 32 |
| Adaptive − BookRAG | **−34,0000** | 0 / 17 / 33 |

BookRAG nhỉnh hơn Hybrid về final coverage ở đúng một câu; Hybrid MRR tốt hơn.
Không có kết luận Adaptive vượt baseline trên bộ này. Không so trực tiếp độ
chênh với pilot 181 như before/after vì phân phối câu hỏi và dataset khác nhau.

## Adaptive mất điểm ở đâu

Adaptive có **33 READY / 17 CLARIFICATION**. Trong 33 câu đi qua router:
**26 HIERARCHICAL_RAG / 7 HYBRID_RAG**, 0 fallback, 0 escalation và 0 errors.
32/33 READY đủ căn cứ; một câu thiếu là pilot-244. Điểm chính vẫn giữ cả 50 câu.

### 17 câu bị clarification chặn

Cả 17 đều yêu cầu thêm **PROGRAM**. Hybrid và BookRAG ép riêng đều đạt final
recall 1 ở những câu này; trong candidate labels, missingInformation đều rỗng.
Đây là bất đồng giữa gate và candidate benchmark, cần review tính cần thiết
của slot trên nguồn; không biến candidate labels thành phán quyết pháp lý.

Danh sách:
`pilot-202`, `207`, `208`, `210`, `211`, `212`, `214`, `216`, `223`, `224`,
`229`, `233`, `236`, `237`, `238`, `240`, `241` (các ID rút gọn đều có tiền tố
`pilot-`). Question/normalized context/intent flags nằm trong analysis artifact.

| Nhóm intent trong code hiện tại | Số câu chặn | Ý nghĩa |
| --- | ---: | --- |
| regulatoryLookup=false | 9 | Không được shortcut lookup bảo vệ; LLM clarification yêu cầu PROGRAM. Không đơn giản là thiếu một từ khóa duy nhất. |
| regulatoryLookup=true, personalEligibility=true | 8 | Gate đưa tình huống cá nhân sang LLM, nhưng LLM đòi PROGRAM ngay cả khi có thể truy xuất quy định điều kiện liên quan. |

Ví dụ đã đối chiếu trace:

- **pilot-202**: khóa 2011, học kỳ bắt đầu 10 ngày, muốn đổi lớp do trùng lịch.
  Runtime nhận ra admissionYear=2011/document 2010 nhưng hỏi thêm PROGRAM.
- **pilot-233**: question đã nói học cử nhân chính quy, chương trình thiết kế
  8 học kỳ, muốn kiểm tra học kỳ thứ 13; vẫn bị hỏi PROGRAM.
- **pilot-236**: hỏi chuyển ngành khi đã hết chỉ tiêu, đã cung cấp GPA/tín chỉ/
  đầu vào; bị yêu cầu PROGRAM trước khi tìm điều khoản liên quan.

Kết quả xác nhận heuristic/prompt hiện tại chưa xử lý tốt nhiều cách diễn đạt
tình huống ngoài pilot cũ. Chưa đủ bằng chứng để định lượng overfit thống kê hoặc
quy toàn bộ lỗi cho regex; 17 decisions là output LLM clarification được gate
hiện tại giữ lại. Không sửa bằng cách thêm từng case ID/cụm từ vào regex trong run.

### pilot-244: mất căn cứ ở selection cutoff

Question hỏi môn F được đưa vào GPA học kỳ và GPA tích lũy có giống nhau không,
khóa 2023. Gold yêu cầu Điều 42 khoản 3 và khoản 5/2022; ba groups gồm khoản 3,
khoản 5, và đồng thời cả hai.

| Biến thể | Final recall | Căn cứ và trace |
| --- | ---: | --- |
| BookRAG-only | 1/3 | Khoản 5 được chọn; khoản 3 có trong ranked candidates ở vị trí 37/43 nhưng không vào 24 family đưa cho selector. |
| Adaptive / BookRAG | 1/3 | Cùng planner/ranking/context với BookRAG-only ở câu này. |
| Hybrid-only | 0 | ARTICLE 42 có trong candidates nhưng ở vị trí 16/27; selected context không chứa Điều 42. |

BookRAG selected text **19.713 bytes**, còn dư so với 36.000; vì thế ở câu này
không thể quy việc mất khoản 3 cho text budget. Cutoff `family_limit=24` diễn ra
trước selector (`operators.py`), nên atomic packing không cứu được family đã
bị loại. ARTICLE 42 bổ sung chỉ là heading 163 bytes, không thay cả điều.
Hybrid dùng 35.785 bytes; Article 42 không được chọn trong context sau budget.
Đây là finding để cải tiến sau phép đo, không phải lý do sửa scorer/gold.

## Usage và thời gian

| Chỉ số | Hybrid-only | BookRAG-only | Adaptive |
| --- | ---: | ---: | ---: |
| LLM calls | 0 | 50 | 81 |
| Total LLM tokens | 0 | 22.441 | 67.779 |
| Prompt tokens lớn nhất mỗi call | 0 | 356 | 1.140 |
| Mean selected text bytes | 35.693,14 | 25.552,06 | 18.056,74 |
| Median latency | 0,205 s | 10,068 s | 11,402 s |
| P95 latency (nearest rank) | 0,234 s | 14,726 s | 18,553 s |

Adaptive gồm 22 clarification calls, 33 router calls và 26 planner calls.
Usage hoàn chỉnh cho tất cả calls; tổng **131 calls / 90.220 tokens**. Không
gọi generator/verifier, nên không suy ra token/latency của toàn chatbot.
Context trung bình Adaptive thấp một phần vì 17 câu không retrieval, không phải
bằng chứng tối ưu context tốt hơn baseline.

Run tuần tự theo Book → Adaptive → Hybrid, dùng cache/encoder chung; Book call
đầu có cold start tổng 278,639 s. Median/P95 trên là quan sát của run này, không
phải load test hoặc so sánh latency độc lập với thứ tự/cold/warm cache.

## Verification và artifacts

- 39 focused runner/scorer/three-variant/fragment tests PASS trước live.
- Đủ 150 records/150 latest keys, 50 mỗi variant; 0 errors/retries.
- Offline tái tạo scoringContext từ saved evidence + canonical sources và tính
  lại từng score bằng public scorer: **150/150 khớp**, report tổng hợp khớp.
- **169 input hashes khớp**, 164 source/config files snapshot khớp pre-run hashes;
  budget/byte counts và stages đúng, không có generation calls.
- Container `ta-01M43YVQKKXK0GSHE8QPC129YR` đã gửi graceful stop; CLI inventory
  riêng app `ap-WkAAZ6yL8ZLyGh4QfFYJbU` xác nhận `[]`. Endpoint còn deployed,
  min containers=0; gọi lại endpoint có thể khởi container mới.

Artifacts dưới `tmp/t85/retrieval-scenario50-v6-20261005/`:
`manifest.json`, `preflight-manifest.json`, `preflight.json`, `source-snapshot/`,
`cases.jsonl`, `report.json`, `audit.json`, `analysis.json`, `comparison.csv`,
`pilot-244-diagnosis.json`, `gpu-cleanup.json`.

Launcher operational: `tmp/t85/run-retrieval.ps1`, gọi public CLI bằng token DPAPI
không in credential/đọc dotenv. Audit: `uv run --locked --offline python
tmp/t85/audit.py`. Không resume thư mục này nếu code/input hashes đã đổi.

**Giới hạn:** candidate chưa được duyệt; chưa chấm answer/citation/legal accuracy,
chưa đo Graph baseline hoặc chứng minh tổng quát hóa/held-out. Bộ mới bộc lộ rõ
lỗi gate; việc xem/chẩn đoán kết quả ở đây phải được ghi nhận nếu dùng lại bộ này
để chọn phương án sửa về sau.
