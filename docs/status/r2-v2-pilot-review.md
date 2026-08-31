# Review Checkpoint R2-v2 — Graph v4.1 và Hierarchical RAG

## Kết luận

R2-v2 **đạt quality gate kỹ thuật** và đủ điều kiện trình người thực hiện khóa
luận duyệt. Candidate v4.1 giữ Recall@5 bằng v4 và baseline R2-v1 (`1,0000`), không có ca
regression về evidence completeness và phục hồi 5/5 ca Standard RAG bỏ sót.

Việc duyệt cuối của người thực hiện vẫn là gate riêng trước T15–T18; tài liệu này
không tự thay thế quyết định đó.

## Artifact được review

- Graph cuối: `data/processed/clean-graph-v4-1.json`.
- Mapping cuối: `data/processed/entity-tree-mapping-v4-1.json`.
- Redirect cuối: `data/graph_extraction/entity-redirects-v4-1.json`.
- Publication manifest: `data/processed/selective-isolate-cleanup-v4-1.manifest.json`.
- Isolate cleanup plan: `data/graph_extraction/selective-isolate-cleanup-plan-v4-1.json`.
- Quality report: `data/reports/processed-artifact-quality-v4-1.json`.
- Topology/HTML: `data/reports/clean-graph-v4-1-topology.json` và
  `data/reports/clean-graph-v4-1-visualization.html`.
- Pilot: `data/reports/hierarchical-rag-pilot-v4-1.json`.
- So sánh v4–v4.1: `data/reports/hierarchical-rag-pilot-v4-v4-1-comparison.json`.

## Quality gate Tree–Graph

- Clean Tree: 1.513 node, 3 root/component tài liệu, 0 orphan, 0 cycle, 0 isolate.
- Clean Graph v4.1: 1.664 entity và 2.577 relation.
- Ownership: 1.250/1.250 `PROVISION` có đúng một `MAPPED_TO` nhất quán tài liệu.
- Mapping và manifest: nhất quán, hash-bound; quality report `PASS`.
- Full view: 3 isolate; giant component chiếm `99,82%`; topology được đánh giá
  `CONVERGENT`.
- Semantic view: 209 isolate, trong đó 206 là structural-only. Ba full isolate còn
  lại đều là `LEGAL_CONCEPT` được giữ retrieval-only có lý do. Không thêm
  mention/co-occurrence edge chỉ để làm đẹp topology.

## Kết quả paired pilot

Development set có 16 câu, `topK = 5`:

| Chỉ số | Standard | Hierarchical v4.1 |
|---|---:|---:|
| Recall@5 | 0,7708 | **1,0000** |
| Relevance MRR | 0,4885 | **0,6406** |
| Context MRR | 0,4885 | 0,4156 |
| Median latency | 101,3 ms | 194,4 ms |

So với Graph v4:

- Recall@5 delta: `0,0000`; 0 regression case.
- Relevance MRR delta: `0,0000`.
- Hai lần chạy v4.1 độc lập giữ cùng result signature
  `7a200d029d358c6e063bb586d478e447c4d06a14821c417c45fba67b50f0611d`.
- Relation contribution quan sát được: `DEFINED_IN = 17`, `REGULATES = 122`;
  2 câu có ambiguity trace, không tie-break âm thầm.

Pilot được chạy lại ngày 31/08/2026 sau refactor cấu trúc package theo ADR-0018.
Implementation hash đổi do module/file canonical đổi vị trí; Recall, MRR, evidence
theo từng case và contribution count giữ nguyên, còn latency không thuộc signature.

## Giải thích MRR thấp hơn R2-v1

Graph v4 có coverage lớn hơn nhiều, vì vậy một số câu trực tiếp nhận thêm seed và
đường mở rộng hợp lệ trước node yêu cầu. Điều này làm relevance rank trung bình
thấp hơn v1 dù tất cả required evidence vẫn nằm trong top-5. Đây là trade-off đã
quan sát được, không phải mất evidence.

Không tối ưu graph bằng cách xóa entity/relation hợp lệ để nâng MRR. Hai sửa retrieval
được giữ lại vì có quy tắc tổng quát và được kiểm chứng trên development set:

1. Resolver tách heading ngắn từ tên `PROVISION` có mẫu Điều/Khoản/Điểm, giúp câu
   hỏi “Khóa học” tìm đúng Điều 17 thay vì phụ thuộc alias được LLM sinh.
2. Với câu hỏi nêu rõ từ hai năm corpus trở lên, final selection bảo toàn coverage
   theo document/year và ưu tiên candidate Standard đã có căn cứ. Policy không
   kích hoạt cho câu hỏi một năm hoặc câu hỏi không nêu năm.

## Review provenance và khả năng giải thích

- Entity/relation semantic được LLM tạo candidate, qua second-pass review và
  reviewer proxy trước publish.
- 399 isolate được phân loại đủ; 178 semantic relation repair được publish, 221 ca
  giữ `JUSTIFIED_RETRIEVAL_ONLY`.
- 10 thiếu sót structural ownership được phát hiện bởi quality gate, trích xuất lại
  bằng DeepSeek-V4-Flash, review vòng hai 10/10 và publish thành `MAPPED_TO`.
- Traversal chỉ dùng năm relation semantic; `MAPPED_TO` chỉ phục vụ ownership,
  mapping và provenance, không làm cầu semantic.
- Bảy full isolate cuối được tái phân xử theo ADR-0017: giữ 3, gộp 1, retire 2 và
  nối 1 bằng `REGULATES` đã qua extraction/review. Một `DEFINED_IN` bị reviewer bác
  được giữ nguyên trạng thái retrieval-only thay vì ép publish.

## Quyết định đề xuất

Khóa R2-v2 theo artifact/config hiện tại và không tune bằng benchmark test. Chỉ mở
lại R2 khi thay Tree, Graph, mapping, redirects, isolate audit, retrieval config hoặc
implementation hash; khi đó phải chạy lại paired pilot và review.

Khóa kỹ thuật nằm tại `configs/retrieval/r2-lock-v2.json` với trạng thái
`READY_FOR_USER_APPROVAL`. Chỉ đổi trạng thái checkpoint sau khi người thực hiện
phê duyệt rõ ràng; tài liệu review này không tự đánh dấu phê duyệt thay người dùng.
