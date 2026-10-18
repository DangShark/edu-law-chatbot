# Protocol development EmpirioLabs v2 — audit T110C, chờ duyệt

11/10/2026, Asia/Saigon. Theo ADR-0063 và T115B/C.
**DRAFT_PENDING_USER_REVIEW — LIVE COMPARISON NOT AUTHORIZED.**
Snapshot là khóa kỹ thuật trước outputs, không là phê duyệt gold hoặc bằng chứng
so sánh đã công bằng. Không sửa snapshot v1 hay kết quả T104.

## 1. Mẫu, exposure và mẫu số

- Nguồn `data/benchmarks/gold-300-candidates-v1.json`, toàn nguồn là development
  đã tiếp xúc; không phải held-out. Không đọc scores để chọn/bỏ câu.
- Chính sách T104/T110A: 50 câu, seed20261008, một câu/family; quotas13DIRECT,
  10SYNTHESIS_COMPARISON,22SCENARIO_CALCULATION,2CLARIFICATION,3INSUFFICIENT_EVIDENCE.
  Giữ đúng sample v1: 45 grounded,5 non-grounded,50 families.
- Source SHA-256 `6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`;
  sample SHA-256 `5d5875beb2998b1a63deb954d5a0a652422faa02ed182a376efb8646618adf41`.
- Mỗi method có đủ50 rows, tổng200 method/case pairs; mỗi grounded metric giữ45
  cases/method. Grounded no-answer/error không bị bỏ; năm non-grounded retrieval N/A.
- Final human-reviewed held-out thuộc T111; không tự biến sample này thành gold.

## 2. Corpus, encoder và method identity

Chỉ ba logical document3079/2010,5115/2014,3626/2022; PDF scan2022 vẫn canonical.
AITeamVN/Vietnamese_Embedding, revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,1024 dimensions,L2-normalized,
maxLength2048, không prefix. B3 không dùng dense query encoder.

| Method | Retriever thực | Đơn vị gốc | Tổng unit trong kho |
|---|---|---|---:|
| B1_DENSE | Native Dense | Legal chunk/part | 512 |
| B2_HYBRID | Native Dense + BM25 + RRF | Cùng chunk store B1 | 512 |
| B3_GRAPH | Native entity matching + KG traversal | Chunk store để resolve evidence | 512 |
| ADAPTIVE / Hybrid | Router thật → Qdrant Dense + BM25 + weighted RRF | Toàn Điều | 164 |
| ADAPTIVE / Hierarchy | Router thật → BookRAG | Legal family/group | 726 family trong index |

726 là family catalog trước query, không phải số group cuối hay unit lớn cố định.
Group cuối phụ thuộc selection và evidence thực; không coi các đơn vị là bằng nhau.
HIERARCHY_ONLY là ablation sau, không thay B3 và không có trong runner200pairs.

## 3. Điều kiện COMMON_WORKFLOW đã triển khai offline

- EmpirioLabs `qwen3-5-4b`, temperature0, thinking/web false, timeout240s,
  transport retries0. Không fallback DeepSeek, không deploy/warm Modal.
- Tất cả methods dùng cùng **DEEP_NON_THINKING/max_tokens16384** cho generation,
  verifier và repair. DEEP là budget role, không bật thinking. Decision/planner1024;
  cấu hình các role còn lại fast8192,rerank2048,support4096 nhưng rerank/support tắt.
- Cùng shared clarification/generator/verifier/schema correction và tối đa hai
  semantic repairs hiện hành; tất cả attempts/usage được lưu. GENERAL từ chối
  ngoài corpus; cùng thiếu dữ kiện thì clarification; không ép mọi câu grounded.
- Native forced HYBRID_RAG chỉ là transport grounded chung, không đổi thuật toán
  Dense/Graph thành Hybrid. B3 empty không fallback BookRAG. Adaptive giữ router
  và bounded escalation thật; chi phí thêm phải báo riêng.
- Budget là **36.000 UTF-8 bytes của selected evidence text**, chọn nguyên unit,
  không cắt giữa văn bản. Đây không phải số token hay tổng serialized prompt:
  metadata/schema/system instructions thêm overhead, phải ghi prompt usage thật.
- Native top_k100 thay final top_k5 gốc; B2 candidate breadth `max(20,top_k)` trở
  thành100. Native retrieve global rồi scope filter/document-balanced selection.
- Internal Adaptive Hybrid vẫn candidateLimit20 **mỗi dense/sparse lane/mỗi
  requested document**, weighted RRF dense1/lexical10; fused request top_k100
  không bảo đảm có100 candidates. BookRAG/planner và candidate union giữ hiện hành.
  Không gọi đây là equal-search-budget experiment; đây là giữ retrievers đã cấu
  hình với equal selected-text cap/shared answer pipeline.
- Native text/rank không bị đổi bằng canonical paragraphs. Bridge chỉ cho citation
  và credit đoạn nguồn đã thực sự hiện diện, gồm ancestor legal text nếu có.
- Production web/default routing/budgets không đổi theo override comparison.

## 4. Audit kích thước và cảnh báo source availability

Audit offline cùng source hashes, không gọi encoder/query-time/judge.

| Kho unit | Median UTF-8 bytes | P95 | Max |
|---|---:|---:|---:|
| Native512 | 622 | 1.846,60 | 2.273 |
| Adaptive164 articles | 1.879,50 | 5.863,25 | 8.827 |
| BookRAG726 canonical families | 303 | 1.638 | 5.211 |

Family table dùng `resolve_group` canonical text, không gồm prefix hierarchy dùng
để ranking. Group cuối có thể khác. Không có unit đơn nào trong ba catalog này
vượt36000; điều đó không bảo đảm tổng context/prompt của mỗi query giống nhau.

**Cảnh báo chưa giải quyết để mở phép đo chính:** toàn kho native sau bridge fix
vẫn không đạt đủ full-node visibility cho `pilot-005` trong sample50. Trên toàn
268 grounded development, thêm `pilot-001` và `pilot-009` có cùng hạn chế.
Kiểm text của cả document cho thấy những fragments không hiện trong chunk body
chỉ là tiêu đề Điều42/2010,Điều22/2022,Điều41/2014,Điều44/2022.
Không kết luận thiếu nội dung quy định hoặc sai đáp án: các body fragments còn lại
có trong kho. Source address/title metadata không được tự tính là retrieved text.

Trước fix, bridge còn bỏ ancestor fragments đã hiện trong chunk: frozen50 có3
cases chưa đủ, development268 có7. Sửa bằng ancestry + full-visible checks làm
còn1 và3, không sửa text, gold, scorer hoặc bỏ cases. Đây là **all-store source
availability diagnostic**, không là retrieval Recall@5 hoặc upper bound chính xác.

Không so điểm @5 như thể unit granularity bằng nhau; không tuyên bố Adaptive
thắng từ source/header bookkeeping. Cần user duyệt xử lý source/annotation đồng
nhất hoặc một common coverage view versioned trước live. Không tự thêm title vào
baseline text/vector, đổi scorer, sửa gold hay drop các cases này.
[Audit và gate T110C](../operations/development-unit-audit-20261011.md).

## 5. Metric, stages và judge

- Giữ scorer `2.2-fragment-visible-context`, Recall@5 macro chính, MRR@5 phụ.
  Native chunk IDs là ranking units; chỉ canonical excerpts/fragments thực sự
  visible được credit. Part giữ riêng; không dedup theo node làm mất part.
- Báo final-context recall + selected bytes/unit counts riêng. Raw candidate
  coverage không phải selected context. Không bật precision khi relevance labels
  chưa đủ. Không thay scorer/gold/unit policy sau khi xem answer scores.
- POST_VERIFIER là answer stage chính; PRE_VERIFIER diagnostic riêng, không chọn
  stage tốt hơn cho từng method. Hai stage có đúng evidence tương ứng.
- Judge official DeepSeek `deepseek-flash`,temperature0,max_tokens2048;
  rubric/prompt hash khóa, blind method, exact-input dedupe theo ADR-0055.
  Judgment tách khỏi generation; failure là INCOMPLETE, không gán model score
  hoặc bỏ khỏi eligible sets. Hiệu chuẩn T116 còn cần human review, chưa chạy.

## 6. Paired analysis và giới hạn kết luận

Giữ đề xuất v1 để user duyệt: Adaptive−baseline theo question family, bootstrap
10000replicates,seed20261010, cùng sampled families cho mọi methods; CI95% và
Bonferroni-adjusted percentile CI99,1667% cho6 primary contrasts
(3baselines × Recall@5/Strict). Bootstrap là xấp xỉ, chưa triển khai T124.
Subgroups là diagnostic khóa trước scores, không chọn hypothesis hậu kiểm.

Point-estimate win cần cả hai delta dương so từng baseline. Superiority cần
reviewed protocol, mới/held-out human gold, calibrated judge, đủ paired outputs
và uncertainty analysis. Dev snapshot/availability/mapping hoặc judge PASS không
chứng minh legal truth hay vượt baseline.

## 7. Snapshot và live gate

Freeze vào `tmp/t110/protocol-v2`, không ghi đè v1; source/sample/protocol/scorer/
judge prompt và commonWorkflowProfile khóa bằng freezer hiện có. Status vẫn
DEVELOPMENT_PROTOCOL_PENDING_REVIEW; `unitAuditStatus=PENDING_T115` là nhãn gate
bảo thủ của freezer, không phủ nhận technical audit trong report này.

User cần duyệt source/header treatment, khác granularity/search budgets và
statistical contrasts trước operator attestation `--protocol-reviewed`.
`--confirm-live-api` là opt-in trả phí riêng; snapshot không thay consent đó.
T109 role-schema/dev workflow/web receipts và T116 calibration vẫn chưa đủ;
chưa mở T117 hoặc chạy200pairs/judge trong lượt freeze này.
