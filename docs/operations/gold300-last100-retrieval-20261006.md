# T97 — Retrieval 100 câu 201–300 sau sửa dữ liệu

06/10/2026. **COMPLETE**. Đo mới bằng Modal Qwen3.5-4B, không rescore kết quả cũ.

## Input và protocol

- Nguồn `data/benchmarks/gold-300-candidates-v1.json`, lấy đúng record 201–300
  (`pilot-201`…`pilot-300`), không sửa nội dung/ID/thứ tự. Snapshot tại
  `tmp/t97/input-201-300.json`; bằng đúng slice nguồn, 100 JSON Schema PASS.
- SHA-256 nguồn: `6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`.
- SHA-256 snapshot: `8b2c4e237b53fe65f738a0a0a67f0a9126044f0af3abddfdb826c654cfb85a19`.
- 87 grounded: 17 DIRECT + 70 SCENARIO_CALCULATION, 169 nhóm claim evidence,
  134 node nguồn resolve được. 13 non-grounded: 2 CLARIFICATION + 11
  INSUFFICIENT_EVIDENCE, không có gold evidence để tính Recall.
- Cả 100 câu chạy đủ ba điều kiện: **261 scored records + 39 non-grounded
  raw status records = 300 latest records**. Non-grounded Recall N/A;
  không âm thầm gán 0/1 hoặc dùng denominator 100 cho recall.
- Book-only gọi planner thật, bypass clarification/router. Hybrid-only dùng
  dense + BM25 + RRF/selection production, bypass router/planner/escalation.
  Adaptive dùng production clarification/router → nhánh được chọn →
  selection/escalation/grounding, dừng ở biên trước generation.
- QuestionContext rỗng như protocol trước; chỉ question đi vào retrieval.
  Labels/reference/claim/evidence groups chỉ dùng sau retrieval để chấm.
- Scorer `2.2-fragment-visible-context`, budget 36.000 UTF-8 text bytes chung.
  Gold node chỉ được credit khi canonical excerpt/fragments thực sự hiện
  trong selected context. Candidate union không tự nhận điểm.
- Không sửa runtime/prompt/router/planner/model/scorer/index/labels trong
  lượt đo; toàn bộ frozen input hashes kiểm lại sau chạy không đổi.

## Kết quả trên 87 câu có gold evidence

| Phương pháp | N grounded | Recall@5 | MRR@5 | Final-context recall | Đủ mọi nhóm căn cứ |
| --- | ---: | ---: | ---: | ---: | ---: |
| HybridRAG-only | 87 | 95.40% | 0.8921 | 98.85% | 86/87 |
| BookRAG-only | 87 | 89.27% | 0.8418 | 100.00% | 87/87 |
| AdaptiveRAG qua router thật | 87 | 89.85% | 0.8561 | 100.00% | 87/87 |

Recall là macro theo câu: mỗi required-claim group phải thỏa một support
option đầy đủ. Recall@5 xét năm evidence units đầu; final-context recall
xét toàn bộ context cuối trong budget; MRR@5 xét rank hit đầu tiên.
Đủ mọi nhóm căn cứ là số câu final-context recall = 1, không phải accuracy
của câu trả lời. Clarification/abstention trên grounded vẫn giữ trong mẫu số.

**Nhận xét:** Adaptive ngang BookRAG về coverage toàn context (87/87), hơn
Hybrid một câu. Adaptive nhỉnh hơn Book về Recall@5/MRR@5, nhưng Hybrid cao
nhất ở hai chỉ số này trên toàn batch. Trên riêng scenario v9, Adaptive có
Recall@5 cao nhất. Lượt đo này chưa chứng minh Adaptive vượt Book về tìm đủ căn cứ.
Hybrid thường dùng unit cấp điều, Book dùng nhiều unit khoản/điểm; top-5 không
tương ứng cùng lượng text. Final-context recall so trên budget text chung.

## Theo hai segment nguồn

### 201–250 — nguồn v8, 37 grounded / 13 non-grounded

| Phương pháp | N grounded | Recall@5 | MRR@5 | Final-context recall |
| --- | ---: | ---: | ---: | ---: |
| HybridRAG-only | 37 | 94.59% | 0.8491 | 100.00% |
| BookRAG-only | 37 | 79.73% | 0.8162 | 100.00% |
| AdaptiveRAG qua router thật | 37 | 79.73% | 0.8027 | 100.00% |

### 251–300 — nguồn scenario v9, 50 grounded

| Phương pháp | N grounded | Recall@5 | MRR@5 | Final-context recall |
| --- | ---: | ---: | ---: | ---: |
| HybridRAG-only | 50 | 96.00% | 0.9240 | 98.00% |
| BookRAG-only | 50 | 96.33% | 0.8607 | 100.00% |
| AdaptiveRAG qua router thật | 50 | 97.33% | 0.8957 | 100.00% |

## Paired final-context recall

| So sánh | Bên trái thắng | Bên phải thắng | Hòa | Delta trái − phải |
| --- | ---: | ---: | ---: | ---: |
| Adaptive − Book | 0 | 0 | 87 | +0.00 điểm % |
| AdaptiveRAG qua router thật − Hybrid | 1 | 0 | 86 | +1.15 điểm % |
| BookRAG-only − Hybrid | 1 | 0 | 86 | +1.15 điểm % |

## Router, status và token usage

Adaptive grounded final routes: `{"HIERARCHICAL_RAG": 72, "HYBRID_RAG": 15}`;
initial routes: `{"HIERARCHICAL_RAG": 72, "HYBRID_RAG": 15}`.
Escalations: 0; router fallback: 0.

| Phương pháp | Grounded status | Calls LLM | Total tokens (batch grounded) | Max prompt/request | Mean context bytes |
| --- | --- | ---: | ---: | ---: | ---: |
| HybridRAG-only | `{"READY": 87}` | 0 | 0 | 0 | 35691 |
| BookRAG-only | `{"READY": 87}` | 87 | 39626 | 384 | 34426 |
| AdaptiveRAG qua router thật | `{"READY": 87}` | 217 | 512409 | 16162 | 34828 |

Total tokens là tổng qua nhiều requests/roles/câu; không phải chiều dài
context của một request. Mỗi role vẫn là request riêng. Token usage complete:
`{"HYBRID_ONLY": true, "BOOKRAG_ONLY": true, "ADAPTIVE": true}`.

Các tổng/calls/token usage complete trong bảng lấy **latest completed attempts**.
Lượt Adaptive `pilot-300` đầu tiên bị `PROVIDER_TIMEOUT` ở routing (~10,48s),
chưa có token usage; giữ nguyên raw error trong journal. Retry đúng lượt lỗi
một lần thành công, không rerun ca điểm thấp. Token của attempt timeout chưa
biết, nên bảng không phải tổng token đầy đủ của mọi attempt hoặc hóa đơn.

## 13 non-grounded — raw retrieval status, không chấm Recall

| Phương pháp | Status (13 câu) | Final route | Calls LLM | Tokens |
| --- | --- | --- | ---: | ---: |
| HybridRAG-only | `{"READY": 13}` | `{"HYBRID_RAG": 13}` | 0 | 0 |
| BookRAG-only | `{"READY": 13}` | `{"HIERARCHICAL_RAG": 13}` | 13 | 5643 |
| AdaptiveRAG qua router thật | `{"READY": 13}` | `{"HIERARCHICAL_RAG": 9, "HYBRID_RAG": 4}` | 36 | 93444 |

Đây là trạng thái tại retrieval boundary, không phải đánh giá đúng/sai của
clarification hay abstention cuối câu trả lời. READY có thể có evidence
liên quan nhưng không chứng minh đủ căn cứ cho một reference bị thiếu nguồn.
Hai câu có gold type CLARIFICATION (`pilot-217`, `pilot-240`) cũng trả READY
ở boundary này. Cần kiểm tra full-answer để đánh giá xử lý thiếu dữ kiện;
không lấy Recall 100% của nhóm grounded làm bằng chứng chatbot an toàn trên cả 100 câu.

## Các câu grounded chưa đủ mọi nhóm căn cứ

- **HybridRAG-only:** pilot-294.
- **BookRAG-only:** không có.
- **AdaptiveRAG qua router thật:** không có.

### Chẩn đoán pilot-294

Câu hỏi về điểm F khi tính GPA học kỳ và tích lũy cần Điều 42/2022 khoản 3 và 5
theo annotation hiện hành (ba claim groups). Hybrid có Điều 42 trong candidate
pool nhưng không giữ trong selected context: 11 units/35.785 bytes, recall 0.
Đây là mất căn cứ ở bước selection/packing, không phải hoàn toàn không tìm ra candidate.
Book và Adaptive dùng nhánh Book giữ khoản 5 ở vị trí 12, khoản 3 ở vị trí 37
trong 61 units/31.279 bytes; Recall@5 = 0 nhưng final-context recall = 1.
Ví dụ này cho thấy cần báo cả coverage cuối và vị trí của căn cứ.
[Per-case diagnostic](../../tmp/t97/retrieval-201-300-20261006/pilot-294-diagnosis.json).

## Verification, cleanup và giới hạn

- Grounded attempts: 262; non-grounded attempts: 39.
- Tổng 301 attempts → 300 latest records; một service retry có raw receipt.
- Đủ đúng 100 case IDs × 3 conditions; không lỗi còn tồn tại. Tái chấm
  độc lập bằng public scorer từ 261 saved scoring contexts khớp nguyên score.
- Dựng lại cả 261 scoring contexts từ saved Evidence và nguồn canonical bằng
  public `visible_context`, khớp nguyên context/score; không chỉ tin coveredNodeIds
  hoặc self-visible flags đã lưu. Bốn operational script hashes giữ nguyên.
- Frozen input/runtime hashes và full-source hash không đổi. Chỉ ghi docs/
  task/artifact; không tuning dựa trên kết quả mới.
- Không gọi generation/verifier/repair/answer judge. Modal graceful stop
  hoàn tất, inventory sau dừng rỗng (`gpu-cleanup.json`).
- Precision status: `{"HYBRID_ONLY": "INCOMPLETE", "BOOKRAG_ONLY": "INCOMPLETE", "ADAPTIVE": "INCOMPLETE"}`.
  Thiếu exhaustive relevance labels thì không tự coi đoạn ngoài gold là negative.
- Đây là coverage trên candidate annotations đã sửa, không phải legal
  correctness/full-answer accuracy hoặc independent held-out. Hai bộ đã
  có lịch sử kiểm tra/sửa; không suy overfit hoặc hết overfit từ một lượt đo.
- Không so delta trực tiếp với score v7/v6 cũ: questions/claims/evidence
  annotations và denominator đã thay đổi. Xếp hạng chỉ áp dụng run hiện tại.

## Tái lập và artifacts

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_qwen/evaluate-retrieval.ps1 -Candidates tmp/t97/input-201-300.json -OutputDir tmp/t97/retrieval-201-300-20261006 -IncludeHybrid
```

Lệnh trên resume checkpoint cùng hash; dùng output folder mới nếu muốn một
replicate độc lập. Có live Modal và phải dừng sau chạy. Non-grounded dùng
thin task wrapper gọi public `workflow.retrieve`; không thêm business logic.

- [Raw grounded cases](../../tmp/t97/retrieval-201-300-20261006/cases.jsonl)
- [Raw non-grounded cases](../../tmp/t97/nongrounded-cases.jsonl)
- [Comparison CSV — đủ 300 rows](../../tmp/t97/retrieval-201-300-20261006/comparison.csv)
- [Manifest/runtime hashes](../../tmp/t97/retrieval-201-300-20261006/manifest.json)
- [Analysis/segments/paired](../../tmp/t97/retrieval-201-300-20261006/analysis.json)
- [GPU cleanup](../../tmp/t97/gpu-cleanup.json)
- [Durable verification](gold300-last100-retrieval-20261006.verification.json)
- [Plan](../../tasks/gold300-last100-retrieval-plan.md)
