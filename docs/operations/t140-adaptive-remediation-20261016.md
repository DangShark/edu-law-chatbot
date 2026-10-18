# T140 — Khắc phục điểm nghẽn Adaptive (16/10/2026)

Quyết định: [ADR-0098](../decisions/0098-adaptive-bottleneck-remediation.md) ·
Kế hoạch: [T140](../../tasks/t140-adaptive-remediation-plan.md).
Mọi số dưới đây là **development split** (`data/benchmarks/t140-split-v1.json`),
chưa phải held-out; 285/300 câu từng qua pipeline cũ.

## 1. Chẩn đoán (T138 raw, 0 call mới)

- 35/100 câu bị pre-gate clarification đánh `required`; 0/35 được thả
  (24 ERROR schema ở `clarification_grounding`, 11 CLARIFICATION). 65/65 câu
  còn lại READY. Cả 35 câu đều đã nêu quy chế/khóa áp dụng.
- Hybrid nội bộ `ARTICLE_ONLY` + RRF 1:10 (chọn với MiniLM, ADR-0008) kém B2.
- Hierarchy đủ căn cứ (FCR 1,0) nhưng MRR thấp; router không escalate.

## 2. Thay đổi (profile mới, mặc định OFF cho tới khi gate)

| Thành phần | Profile | Kết quả gate dev |
|---|---|---|
| Clarification | `APPLICABILITY_V1` | 35/35 câu bị chặn ở T138 không còn gọi LLM; dev 125/125 READY |
| Hybrid | `FAMILY_V1` (d1:l1, c50) | grid 21 biến thể, 0 LLM: R@5 .9173/MRR .9229/FCR .9990 vs ARTICLE .9007/.8856/.9657 |
| Hierarchy order | `RELEVANCE_V1` | **Không promote**: replay 82 câu .8618/.7754 vs LEGACY .8659/.7866 |
| Router | `V2` (Hybrid-first) | dev125 MRR .9229 vs router LEGACY .8716 |
| Đáp án | `COMPACT_V2` | đang đo (mục 4) |

## 3. Retrieval live trên dev (441 Qwen call, không dừng sớm)

100 câu trùng T138 (native baseline lấy từ run T138 đã hash). Theo user chốt
16/10, baseline khóa luận chỉ gồm HybridRAG-only, GraphRAG-only, BookRAG-only;
B1 Dense (standard_RAG) không còn là phương pháp so sánh nên bỏ khỏi bảng:

| Phương pháp | Recall@5 | MRR@5 | Final-context recall | READY |
|---|---:|---:|---:|---:|
| **Adaptive T140** | **0,9133** | 0,9137 | **0,9988** | 100 |
| Adaptive T140, router LEGACY | 0,9092 | 0,8837 | 0,9988 | 100 |
| BookRAG-only (nhánh ép) | 0,9071 | 0,8500 | 0,9962 | 100 |
| HybridRAG-only native (B2) | 0,8962 | **0,9200** | 0,9829 | 100 |
| GraphRAG-only native (B3) | 0,4467 | 0,3437 | 0,6475 | 97 |
| Adaptive T138 (cũ) | 0,5692 | 0,5703 | 0,6438 | 65 |

Paired bootstrap Adaptive T140 − B2 (10.000 lần, seed 20261016, CI95% mô tả):
Recall@5 +0,017 [−0,022; +0,058]; MRR@5 −0,006 [−0,056; +0,043]; FCR +0,016
[0,000; +0,038]. **Chưa có ưu thế có ý nghĩa thống kê**; Adaptive không còn thua.

Giới hạn cần nêu trong khóa luận: router V2 chọn Hybrid cho 125/125 câu dev, nên
phần cải thiện đến từ nhánh Hybrid FAMILY và việc bỏ cổng clarification sai,
không đến từ việc chọn nhánh. So từng câu, Hybrid FAMILY thắng Hierarchy 25 câu,
thua 5, hòa 52 (oracle chọn nhánh chỉ thêm 0,003–0,011).

## 4. Đáp án (đang chạy)

`tmp/t140/dev-answer-v1/`: COMPACT_V2 vs LEGACY trên 141 câu dev (gồm 16 câu
behavior), judge DeepSeek. Kết quả sẽ bổ sung tại đây.

## 5. Tái tạo phụ thuộc native (T140R, user duyệt 16/10)

| Kiểm tra | Kết quả |
|---|---|
| `chunks.jsonl`, `manifest.json` | Khớp byte hash receipt T115 (ghép từ fixture pytest còn sót của Graph_RAG) |
| `vectors.npy` | Encode lại AITeamVN; khác byte; 10.000 điểm dense lệch ≤2,65e-6, top-100 cùng thứ tự 100/100 |
| Chunker tái tạo | 512/512 ID/text/embedding_text/token_count; 506/512 bản ghi đầy đủ |
| Test baseline | hybrid_RAG 31/31, Graph_RAG 67/67 |
| Parity native, 0 LLM | HybridRAG 100/100, GraphRAG 97/97 câu cùng thứ tự top-k, Δscore 0 |

Thư viện nằm ở `D:\base_line_KLTN\hybrid_RAG\standard_rag\` (hồ sơ
`RECONSTRUCTION.md`); receipt `tmp/t140/native-restore-v1/receipt.json`,
`tmp/t140/native-parity-v1/report.json`. Prompt generator native là bản tái tạo.

## 6. So sánh retrieval 100 câu (T140S, user chốt 17/10)

Bộ 100 câu T138 (thuộc development split). Mọi baseline dùng Qwen3.5-4B, cùng encoder
AITeamVN. Không sinh đáp án, 0 judge. Adaptive T140 và B2/B3 dùng lại kết quả đã
chạy (B2/B3 đã được tái lập bằng gate T140R); BookRAG-only native chạy mới từ
`D:\base_line_KLTN\BookRAG` (retriever paper-style, planner prompt native, client Qwen;
100 Qwen call, 1 ERROR planner `ProviderResponseError` tính 0 trong mẫu số; 705 query
vector encode thêm, 25 lấy từ cache). Gate replay 69 câu đã lưu: context hiển thị
69/69, byte 69/69, ranked 68/69 (khác thứ tự ở vị trí 113/168, ngoài phần được chọn).

| Phương pháp | Recall@5 | MRR@5 | Final-context recall | Trạng thái |
|---|---:|---:|---:|---|
| **Adaptive T140** | **0,9133** | 0,9137 | **0,9988** | 100 READY |
| HybridRAG-only native | 0,8962 | **0,9200** | 0,9829 | 100 READY |
| GraphRAG-only native | 0,4467 | 0,3437 | 0,6475 | 97 READY, 3 ABSTENTION |
| BookRAG-only native (đơn vị node native) | 0,4612 | 0,2470 | 0,8804 | 99 READY, 1 ERROR |
| BookRAG-only native, gộp theo family (chẩn đoán) | 0,7025 | 0,3893 | 0,8804 | như trên |
| Nhánh BookRAG nội bộ của Adaptive (tham khảo) | 0,9071 | 0,8500 | 0,9962 | 100 READY |
| Adaptive T138 (trước khắc phục) | 0,5692 | 0,5703 | 0,6438 | 65 READY |

Paired bootstrap Adaptive T140 − baseline (10.000 lần, CI95%):

| So với | ΔRecall@5 | ΔMRR@5 | ΔFCR |
|---|---|---|---|
| HybridRAG native | +0,017 [−0,022; +0,058] | −0,006 [−0,056; +0,043] | +0,016 [0,000; +0,038] |
| GraphRAG native | +0,467 [+0,374; +0,561] | +0,570 [+0,486; +0,654] | +0,351 [+0,263; +0,441] |
| BookRAG native | +0,452 [+0,365; +0,540] | +0,667 [+0,610; +0,721] | +0,118 [+0,063; +0,178] |

Đọc kết quả: BookRAG native tìm được phần lớn căn cứ trong 36 KB (FCR 0,88) nhưng
thứ tự context native theo phủ văn bản/family, không theo độ liên quan, nên Recall@5/
MRR thấp (ví dụ pilot-012: FCR 1,0 nhưng không có căn cứ trong 5 đơn vị đầu). Với
HybridRAG native, Adaptive cao hơn ở Recall@5/FCR nhưng chênh lệch chưa có ý nghĩa
thống kê ở Recall@5/MRR. Receipt: `tmp/t140/retrieval-compare-v1/`.

## 7. Còn chặn

- Mục dưới là trạng thái trước T140R, giữ làm lịch sử; retrieval native đã chạy
  lại được. Answer baseline còn chờ quyết định adapter Qwen (generator tái tạo theo
  README gốc khóa DeepSeek).
- Native answer baselines (T140G): `D:\base_line_KLTN\standard_RAG` đã bị xóa và
  không còn bản sao, nhưng HybridRAG native phụ thuộc trực tiếp vào nó: pyproject
  khai `vnu-standard-rag-baseline` editable `../standard_RAG`; `hybrid_rag` import
  `standard_rag.{models,config,build,embeddings,index,generator,retriever,runtime}`;
  dense index `standard_RAG/artifacts/index-vietnamese-embedding` là chunk store/
  vector dùng chung cho cả HybridRAG lẫn GraphRAG (`shared_index_dir`). Vì vậy cả
  HybridRAG-only và GraphRAG-only native hiện không chạy được (retrieval held-out
  lẫn answer). Generator native của Graph_RAG còn khóa DeepSeek; BookRAG native chỉ
  là pilot 20 Điều. Cần quyết định của user.
- Held-out một lần (T140H) sau khi các điểm trên được giải quyết.
