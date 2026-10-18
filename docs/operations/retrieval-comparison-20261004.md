# T83 — BookRAG-only và Adaptive qua router, 04/10/2026

## Đính chính sau đối chiếu Hybrid-only

Audit tiếp theo phát hiện wrapper T83 kiểm substring toàn khoản, gây false
negative khi khoản có các source fragments xen giữa các điểm trong toàn điều.
Vì vậy các bảng T83 bên dưới là **snapshot theo wrapper substring**, không so
trực tiếp finalContextRecall với T82. Chấm lại saved contexts theo cùng coverage
T82: Hybrid-only **94,77%**, BookRAG-only **95,10%**, Adaptive **93,67%** (thay vì
92,84% của wrapper); Recall@5/MRR@5 giữ nguyên. Adaptive phủ đủ 166/181 cases
theo coverage này, thay vì 164/181 ở snapshot. Không chạy lại retrieval/model.

Cùng config 36.000 byte nhưng Hybrid tính text, BookRAG tính JSON có metadata;
đó không phải cùng ngân sách text. [Nguyên nhân, per-case audit và hướng sửa](retrieval-hybrid-gap-diagnosis-20261004.md).
Artifact gốc giữ nguyên để tái lập; scorer/production chưa sửa trong lượt audit.

## Phạm vi phép đo

Cùng input `data/benchmarks/gold-pilot-200-candidates.json`, SHA-256
`633ed378e2c014ad480e311983c18a1d4c0ba9475259f8a76e6f56a2b8488df8`.
181 grounded candidates: DIRECT 60, SYNTHESIS_COMPARISON 60,
SCENARIO_CALCULATION 61. 9 CLARIFICATION và 10 INSUFFICIENT_EVIDENCE loại trừ
theo yêu cầu, không có kết luận behavior cho 19 câu này.

Mỗi câu được chạy lần lượt ở hai biến thể, cùng runtime/index/encoder:

1. `BOOKRAG_ONLY`: question → Qwen query planner → BookRAG → selected evidence.
   Bỏ clarification/router để mọi câu đều thử retrieval BookRAG.
2. `ADAPTIVE`: question → production clarification → Qwen router → Hybrid hoặc
   BookRAG → production escalation nếu thiếu evidence/document coverage →
   selected evidence. Giữ route thực tế, không ép theo nhãn benchmark.

Input context rỗng. Chỉ question được đưa vào runtime; không cấp referenceAnswer,
requiredClaims, evidence labels hoặc document scope từ benchmark cho model.
Hai luồng cùng dừng trước generation/verifier/judge; full chatbot `run` vẫn giữ
đường production. Hybrid là dense + BM25 + RRF; hierarchy là BookRAG với planner
Qwen thật. Không sửa policy/ranking/index để tăng điểm trong lượt này.

Qwen3.5-4B trên Modal L4 FP8, native context 262.144, non-thinking;
retrieval context config **36.000 bytes**, không phải 262K tokens. Hybrid tính
UTF-8 text; BookRAG tính JSON text/nodeId/path/provenance theo từng batch family.
Hai nhánh không có cùng ngân sách text hiệu dụng; xem đính chính phía trên.
Encoder AITeamVN/index revision giữ nguyên theo config/runtime hiện hành.
Host min=0, max=1, scaledown_window=60s.

Thứ tự mỗi cặp là BookRAG-only trước, Adaptive sau; encoder/query-embedding cache
của runtime được tái sử dụng. Latency là quan sát vận hành của run này, có cold
start ở call đầu, không phải ablation latency độc lập giữa hai phương pháp.

## Metric và audit

Protocol ghi trong artifact `2.1-group-recall+final-context`; wrapper T83 có thêm
lọc substring cho coverage toàn context (khác input coverage T82, chưa version
riêng; cần sửa contract):

- Recall@5/MRR@5 trên năm retrieval unit đầu của selected context, theo group
  anyOf/allOf của required claims.
  Đây không phải top-5 raw dense seeds: Hybrid units là article aggregates,
  BookRAG units có độ hạt khác trong family context. Không đọc Recall@5 tách
  khỏi finalContextRecall để kết luận chất lượng cả pipeline.
- finalContextRecall trên toàn selected context thực sự chuẩn bị cho generator.
  Wrapper credit child ID khi toàn excerpt là substring liên tục trong selected
  text. Điều này có false negative với source fragments xen các điểm; audit
  phía trên đã xác nhận text vẫn có đủ. Không dùng candidates thay context cuối.
- Macro theo đúng 181 câu mỗi biến thể. Grounded bị hỏi lại/general vẫn score
  zero retrieval. Lỗi provider ghi ERROR, không tự loại khỏi mẫu để báo COMPLETE.
- Precision không đầy đủ vì candidate thiếu nhãn relevance toàn diện. Đây là
  **CANDIDATE_UNREVIEWED development diagnostic**, không phải human-reviewed
  legal accuracy, answer quality hoặc kết luận thắng các baseline khác.

Artifact tại `tmp/t83/retrieval-bookrag-adaptive-20261004/`:
`manifest.json` khóa benchmark/config/index/bundle/prompt/source hashes;
`cases.jsonl` append-only lưu attempts, question, trace/route/escalation,
candidates, nguyên evidence text/IDs, scoring context và per-case score;
`report.json` tổng hợp bản mới nhất của mỗi case/variant và paired deltas.
Scoring không gọi LLM judge. Chạy lại cùng code/input sẽ resume; `-RetryErrors`
chỉ retry lỗi, giữ attempt cũ trong journal.

## Verification

19 focused tests PASS; **800 tests** rag_engine/eval_harness/query_api PASS.
Ruff hai package PASS; mypy Python 3.12 **141 source files PASS**.
Tests bao phủ routing hai nhánh, forced BookRAG bỏ router, escalation, early
clarification/general, provider errors, excerpt coverage, denominator và
checkpoint/retry/input-hash guard. Lần full test đầu lỗi setup do parent tmp chưa
được tạo; đã tạo parent và chạy lại toàn bộ, không thay assertion hoặc bỏ test.

Lệnh tái lập:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1
```

[Task/acceptance và lệnh offline](../../tasks/router-aware-retrieval-evaluation-plan.md).

## Kết quả live — snapshot với wrapper substring T83

**COMPLETE: 181/181 câu mỗi biến thể, 362 lượt, 0 lỗi dịch vụ, 0 retries.**
Đã tính lại toàn bộ 362 scores từ saved scoring context bằng scorer public;
per-case scores và summary/paired deltas khớp hoàn toàn. Tất cả input/code/index
hashes không đổi; selected text/IDs đúng thứ tự evidence capture; mọi context
≤36.000 bytes; không có generation/verifier calls.

| Phương pháp | N | Recall@5 | MRR@5 | finalContextRecall | Cases phủ đủ mọi group |
| --- | ---: | ---: | ---: | ---: | ---: |
| BookRAG-only, planner Qwen thật | 181 | 0,585313 | 0,307274 | **0,950967** | 168/181 |
| Adaptive qua router production | 181 | **0,749908** | **0,659392** | 0,928407 | 164/181 |

Adaptive hơn 16,4595 điểm phần trăm Recall@5 và 35,2118 điểm phần trăm MRR@5;
BookRAG-only hơn **2,2560 điểm phần trăm** độ phủ toàn context. Paired trên 181 câu:

| Metric | Adaptive cao hơn | BookRAG cao hơn | Bằng nhau |
| --- | ---: | ---: | ---: |
| Recall@5 | 39 | 3 | 139 |
| MRR@5 | 98 | 7 | 76 |
| finalContextRecall | 5 | 10 | 166 |

Điểm Adaptive chính là macro trên **cả 181 câu**, bao gồm 5 câu clarification
score 0. Không lấy trung bình đều của hai nhánh để thay điểm hệ thống.

| Luồng cuối của Adaptive | N | Recall@5 | MRR@5 | finalContextRecall |
| --- | ---: | ---: | ---: | ---: |
| Hybrid | 112 | 0,915179 | 0,865179 | 0,958705 |
| BookRAG | 64 | 0,519271 | 0,350781 | 0,947917 |
| Clarification, chưa tới router/retrieval | 5 | 0 | 0 | 0 |

Initial/final route counts giống nhau; **0 escalation**, 0 GENERAL_LLM.
BookRAG-only là nhánh bị ép để làm baseline, không phải router đã chọn 181 lần.
Breakdown này thuộc các tập câu router thực sự chọn, không phải thử cùng tập câu
ở hai nhánh rồi lấy điểm tốt hơn hoặc đo route accuracy bằng caseType.

| Loại câu | N | BookRAG finalContextRecall | Adaptive finalContextRecall |
| --- | ---: | ---: | ---: |
| DIRECT | 60 | 1,000000 | 1,000000 |
| SYNTHESIS_COMPARISON | 60 | 0,885417 | 0,834028 |
| SCENARIO_CALCULATION | 61 | 0,967213 | 0,950820 |

Nhóm tổng hợp/so sánh là điểm yếu chính trong phép đo độ phủ. 5 câu Adaptive
dừng ở clarification: `pilot-016`, `pilot-132`, `pilot-146`, `pilot-184`,
`pilot-186`; lần lượt hỏi thêm SUBJECT; PROGRAM; PROGRAM;
SUBJECT/PROGRAM/COHORT/ADMISSION_YEAR/PERIOD;
PROGRAM/COHORT/ADMISSION_YEAR/PERIOD. Benchmark xếp các câu này là grounded.
BookRAG-only phủ đủ ở 4/5 câu đó; riêng `pilot-132` cả hai không phủ.
Hybrid-only T82 phủ đủ ở cả 5 câu. Audit tiếp theo xác nhận 112 Hybrid contexts
của Adaptive giống Hybrid-only; các trường hợp `pilot-011`/`pilot-153` bị wrapper
trừ nhầm, không phải thiếu text. Nên ưu tiên clarification và selection/packing
BookRAG, đồng thời kiểm coverage theo từng vế hỏi. Không dùng gold groups làm tín hiệu
runtime hoặc chỉnh policy giữa hai lượt đo.

## Context, token và vận hành

| Quan sát trong retrieval run | BookRAG-only | Adaptive |
| --- | ---: | ---: |
| Tổng LLM calls | 181 | 337 |
| Tổng tokens cộng dồn 181 câu | 77.771 | 292.150 |
| Prompt lớn nhất một call | 380 tokens | 1.166 tokens |
| Selected text trung bình/câu | 9.571,72 bytes | 25.344,40 bytes |
| Selected units trung bình/câu | 36,36 | 20,03 |
| Median latency quan sát | 8,664s | 6,217s |

Usage đầy đủ cho mọi call. Calls ở đây là provider completion calls, không phải
số HTTP request preflight/redirect. Tokens chỉ gồm clarification/router/planner;
**không có token generation/verifier** và không dùng chúng để suy token toàn
chatbot. Selected text bytes chưa gồm JSON/metadata/citableSources khi sinh đáp
án; chưa phải tokenizer measurement của full generator prompt. Means tính trên
cả 181 câu, gồm context rỗng của 5 clarification ở Adaptive. Latency phụ thuộc
thứ tự/cache; BookRAG call đầu gồm cold start 265,317s nên không kết luận tốc độ
hai phương pháp bằng mean này.

Artifact kiểm lại: [summary](../../tmp/t83/retrieval-bookrag-adaptive-20261004/report.json),
[per-case/attempts](../../tmp/t83/retrieval-bookrag-adaptive-20261004/cases.jsonl),
[manifest](../../tmp/t83/retrieval-bookrag-adaptive-20261004/manifest.json),
[offline audit và breakdown](../../tmp/t83/retrieval-bookrag-adaptive-20261004/audit.json).
Các artifacts sinh tự động ở tmp và không commit. Báo cáo này thay trạng thái
chưa chạy T83 trong báo cáo T82; bảng Hybrid-only T82 vẫn là ablation riêng.

Đã dừng container L4 `ta-01M434DKVNX45EACKGVHMNMEDR` bằng Modal graceful stop
sau khi hoàn tất inference; kiểm `modal container list --json` trả **`[]`**.
App vẫn được deploy, min=0; request thử chatbot tiếp theo sẽ khởi động lại model.
Không gọi health/warm sau khi xác nhận zero.

## Ví dụ audit per-case

Các ví dụ dưới đây đã hoàn tất cả hai lượt; số là finalContextRecall, không phải
điểm câu trả lời hay xác nhận tính đúng pháp lý.

| Case | BookRAG-only | Adaptive | Trace quan sát |
| --- | ---: | ---: | --- |
| pilot-012: phạm vi khóa tuyển sinh của ba quy chế | 0 | 0 | Adaptive chọn BookRAG; cả hai có 37 selected units nhưng không phủ group tham chiếu |
| pilot-016: rút môn ở tuần 5 theo quy chế 2010 | 1 | 0 | Adaptive clarification yêu cầu SUBJECT và dừng trước router/retrieval |
| pilot-060: mô tả chính quy/vừa làm vừa học qua ba bản | 0,666667 | 0 | Adaptive chọn Hybrid; 11 units đủ document scope nên không escalation, nhưng thiếu group tham chiếu |
| pilot-064: thời hạn công bố kế hoạch/thời khóa biểu | 0 | 1 | BookRAG 39 units vẫn miss; Adaptive chọn Hybrid, 10 units phủ đủ group |

Điều kiện escalation hiện kiểm tra thiếu candidates/evidence hoặc document
coverage, không kiểm tra phủ đủ từng claim/provision. Vì vậy không có escalation
không đồng nghĩa với retrieval đã đủ bằng chứng. Đếm số selected units cũng không
thay được evidence-group recall. Những nhận xét này mô tả runtime đã đo; chưa
chỉnh policy hoặc dùng benchmark labels để điều khiển retrieval trong run.
