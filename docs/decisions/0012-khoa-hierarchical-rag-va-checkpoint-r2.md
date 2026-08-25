# ADR-0012: Khóa Hierarchical RAG và Checkpoint R2

## Trạng thái

Đã chấp thuận.

## Ngày

2026-08-25

## Bối cảnh

T27–T28 đã publish clean graph/mapping và bounded graph traversal. Trước khi biên
soạn benchmark test, T29–T30 phải chứng minh Tree–Graph retrieval tạo evidence thật,
có trace và không dùng benchmark để chọn cấu hình. Pilot cũng cần tách relevance
rank khỏi structural context order để so sánh Standard–Hierarchical đúng nghĩa.

## Quyết định

1. Hierarchical Retriever dùng Standard candidates làm pool ban đầu, typed entity
   resolution, graph traversal tối đa 1 hop/20 entity, Tree expansion tối đa 20 node,
   rồi weighted RRF và token-overlap final rerank.
2. Query resolver chỉ dùng alias của entity `APPROVED`, token overlap có ngưỡng và
   hai nhóm thuật ngữ tương đương được công khai trong code: “rút môn học/rút học
   phần” và “bằng kép/chương trình thứ hai/học cùng lúc hai chương trình”. Rule chỉ
   chọn entity đã duyệt, không tạo entity hay quan hệ mới.
3. Candidate Standard dùng pool 10; trọng số RRF Standard/Graph/Tree lần lượt là
   `1,0/2,0/0,5`; token-overlap weight `0,15`; final tối đa 20 candidate và trả theo
   `request.topK`.
4. `PARENT`, `CHILDREN`, `SIBLINGS` suy duy nhất từ Clean Tree;
   `REFERENCED_NODES` chỉ đi qua relation `REFERS_TO` đã duyệt. Khi child/parent
   chiếu về chính article aggregate nguồn, candidate đó bị bỏ để không tự cộng điểm.
5. Top-k được chọn theo relevance score rồi mới sắp theo thứ tự document/cấu trúc.
   Báo cáo tách MRR relevance để so sánh và MRR context để audit RET-HIER-007.
6. Runner chỉ chấp nhận split `DEVELOPMENT`. Result signature khóa Clean Tree,
   development data/manifest, Standard/Hierarchical/traversal/tree config, graph,
   mapping, index manifest, dependency version và implementation liên quan; latency
   không nằm trong chữ ký.
7. Review proxy mẫu tại `docs/status/r2-pilot-review.md` được chấp nhận trước khi
   khóa. Benchmark test không được dùng để thay đổi các cấu hình đã khóa tại R2.

## Kết quả

Report cuối trên 16 grounded development case đạt:

- Standard Recall@5 `0,7708`, Hierarchical Recall@5 `1,0000`;
- Standard relevance MRR `0,4885`, Hierarchical relevance MRR `0,7417`;
- 5 ca `STANDARD_MISS_RECOVERED`, 0 regression và 0 partial/both miss;
- mọi evidence thuộc Clean Tree, có trace; 0 child self-echo;
- hai lần chạy liên tiếp giữ result signature
  `290522e6cd3d1af4f81b6698a94ff2332aef4b303d00fce5a11319e1c9983072`.

## Hệ quả

- T15–T18 có thể bắt đầu biên soạn benchmark theo sampling/rubric đã định nhưng
  không được tune retrieval/graph bằng output benchmark.
- Kết quả pilot không chứng minh chất lượng answer/citation đầu-cuối; T36–T37 và
  thí nghiệm cuối vẫn phải đánh giá các chỉ số đó.
- Nếu bất kỳ hash bị khóa nào thay đổi, R2 bị vô hiệu và pilot/review phải chạy lại.
